"""Prévisions de solde et de trésorerie, simulations en lecture seule.

Hypothèses (détaillées dans docs/hypotheses_previsions.md) :
1. Solde actuel : opérations enregistrées jusqu'à la date de référence. Fait.
2. Dépenses courantes : moyenne quotidienne des dépenses enregistrées sur les 30 derniers jours,
   appliquée chaque jour de l'horizon. Exige au moins 7 jours d'historique.
3. Opérations planifiées au statut « planned » : appliquées à leur date ; si la date est passée,
   elles sont ramenées au lendemain.
4. Revenus non planifiés : non prévus.
5. Simulations : elles ajoutent des flux ou modifient les dépenses courantes, sans jamais
   modifier les données enregistrées.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable, Sequence

from services import finance_engine as fe
from services.categories import SALES_CATEGORIES
from services.formatting import format_date
from services.models import PlannedTransaction, Transaction
from services.money import format_mad

HISTORY_WINDOW_DAYS = 30
MIN_HISTORY_DAYS = 7
FULL_CONFIDENCE_DAYS = 30
SOURCE_PLANNED = "planned"
SOURCE_SCENARIO = "scenario"
KIND_OBSERVED = "observed"
KIND_PROJECTED = "projected"
CONFIDENCE_HIGH = "high"
CONFIDENCE_MEDIUM = "medium"
CONFIDENCE_LOW = "low"
CONFIDENCE_LABELS = {
    CONFIDENCE_HIGH: "Élevée",
    CONFIDENCE_MEDIUM: "Moyenne",
    CONFIDENCE_LOW: "Faible",
}


@dataclass(frozen=True)
class Flow:
    on: date
    signed_cents: int
    label: str
    source: str = SOURCE_PLANNED


@dataclass(frozen=True)
class BalancePoint:
    day: date
    balance_cents: int
    kind: str


@dataclass(frozen=True)
class ForecastResult:
    as_of: date
    horizon_days: int
    current_balance_cents: int
    end_balance_cents: int
    min_balance_cents: int
    min_balance_date: date
    first_negative_date: date | None
    planned_income_cents: int
    planned_expense_cents: int
    daily_expense_cents: int
    history_days: int
    confidence: str
    points: tuple[BalancePoint, ...]
    flows: tuple[Flow, ...]
    assumptions: tuple[str, ...]


@dataclass(frozen=True)
class Scenario:
    label: str
    extra_flows: tuple[Flow, ...] = ()
    daily_expense_delta_cents: int = 0
    removed_planned_ids: frozenset[int] = frozenset()


@dataclass(frozen=True)
class ScenarioResult:
    label: str
    baseline: ForecastResult
    scenario: ForecastResult

    @property
    def end_delta_cents(self) -> int:
        return self.scenario.end_balance_cents - self.baseline.end_balance_cents

    @property
    def min_delta_cents(self) -> int:
        return self.scenario.min_balance_cents - self.baseline.min_balance_cents


@dataclass(frozen=True)
class CashFlowReport:
    as_of: date
    horizon_days: int
    cash_cents: int
    projected_cash_cents: int
    lowest_cash_cents: int
    lowest_cash_date: date
    risk_date: date | None
    receivables_cents: int
    payables_cents: int
    overdue_receivables_cents: int
    overdue_payables_cents: int
    revenue_30d_cents: int
    expenses_30d_cents: int

    @property
    def profit_30d_cents(self) -> int:
        return self.revenue_30d_cents - self.expenses_30d_cents


def _history_days(transactions: Sequence[Transaction], as_of: date) -> int:
    if not transactions:
        return 0
    first = min(t.occurred_on for t in transactions)
    return max(0, min(HISTORY_WINDOW_DAYS, (as_of - first).days + 1))


def _window_start(as_of: date) -> date:
    return as_of - timedelta(days=HISTORY_WINDOW_DAYS - 1)


def _round_div(total: int, days: int) -> int:
    return int((Decimal(total) / Decimal(days)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def estimate_daily_expense(transactions: Sequence[Transaction], as_of: date) -> tuple[int, int]:
    """Retourne (dépense courante moyenne par jour en centimes, jours d'historique utilisés)."""
    days = _history_days(transactions, as_of)
    if days < MIN_HISTORY_DAYS:
        return 0, days
    start = _window_start(as_of)
    total = sum(
        t.amount_cents for t in transactions
        if t.type == fe.EXPENSE and start <= t.occurred_on <= as_of
    )
    return _round_div(total, days), days


def category_daily_expense(transactions: Sequence[Transaction], category: str, as_of: date) -> int:
    days = _history_days(transactions, as_of)
    if days < MIN_HISTORY_DAYS:
        return 0
    start = _window_start(as_of)
    total = sum(
        t.amount_cents for t in transactions
        if t.type == fe.EXPENSE and t.category == category and start <= t.occurred_on <= as_of
    )
    return _round_div(total, days)


def _confidence(history_days: int) -> str:
    if history_days >= FULL_CONFIDENCE_DAYS:
        return CONFIDENCE_HIGH
    if history_days >= MIN_HISTORY_DAYS:
        return CONFIDENCE_MEDIUM
    return CONFIDENCE_LOW


def _planned_flows(planned: Iterable[PlannedTransaction], as_of: date, horizon_end: date) -> list[Flow]:
    first_day = as_of + timedelta(days=1)
    flows = []
    for item in planned:
        if item.status != "planned":
            continue
        on = max(item.planned_on, first_day)
        if on > horizon_end:
            continue
        signed = item.amount_cents if item.type == fe.INCOME else -item.amount_cents
        flows.append(Flow(on, signed, item.description or item.category, SOURCE_PLANNED))
    return flows


def _observed_points(transactions: Sequence[Transaction], as_of: date, current: int) -> list[BalancePoint]:
    if not transactions:
        return []
    start = _window_start(as_of)
    net: dict[date, int] = defaultdict(int)
    for transaction in transactions:
        if start <= transaction.occurred_on <= as_of:
            net[transaction.occurred_on] += fe.signed_amount(transaction)
    running = current - sum(net.values())
    points = []
    day = start
    while day <= as_of:
        running += net.get(day, 0)
        points.append(BalancePoint(day, running, KIND_OBSERVED))
        day += timedelta(days=1)
    return points


def _project(current: int, daily: int, flows: Sequence[Flow], as_of: date, horizon_days: int):
    horizon_end = as_of + timedelta(days=horizon_days)
    by_day: dict[date, int] = defaultdict(int)
    for flow in flows:
        by_day[flow.on] += flow.signed_cents
    points = [BalancePoint(as_of, current, KIND_PROJECTED)]
    balance = current
    min_balance, min_date = current, as_of
    first_negative = as_of if current < 0 else None
    day = as_of + timedelta(days=1)
    while day <= horizon_end:
        balance += by_day.get(day, 0) - daily
        points.append(BalancePoint(day, balance, KIND_PROJECTED))
        if balance < min_balance:
            min_balance, min_date = balance, day
        if balance < 0 and first_negative is None:
            first_negative = day
        day += timedelta(days=1)
    return points, balance, min_balance, min_date, first_negative


def _assumptions(
    as_of: date, current: int, daily: int, history_days: int,
    horizon_days: int, scenario: Scenario,
) -> tuple[str, ...]:
    items = [
        f"Solde actuel : revenus moins dépenses enregistrés jusqu'au {format_date(as_of)} "
        f"({format_mad(current)}). Fait.",
    ]
    if history_days < MIN_HISTORY_DAYS:
        items.append(
            "Historique insuffisant (moins de 7 jours) : aucune dépense courante n'est estimée. "
            "La projection ne contient que les opérations planifiées."
        )
    else:
        items.append(
            f"Hypothèse : dépenses courantes de {format_mad(daily)} par jour, "
            f"moyenne calculée sur {history_days} jours d'historique."
        )
    items.append("Opérations planifiées appliquées à leur date ; une opération en retard est ramenée à demain.")
    items.append("Les revenus non planifiés ne sont pas pris en compte.")
    items.append(
        f"Horizon de {horizon_days} jours. Projection indicative : elle ne couvre ni les imprévus, "
        "ni les variations saisonnières, ni les frais bancaires."
    )
    if scenario.daily_expense_delta_cents:
        items.append(
            f"Scénario : dépenses courantes modifiées de {format_mad(scenario.daily_expense_delta_cents, sign=True)} par jour."
        )
    if scenario.extra_flows:
        items.append("Scénario : opérations simulées ajoutées, non enregistrées.")
    return tuple(items)


def forecast_balance(
    transactions: Sequence[Transaction],
    planned: Sequence[PlannedTransaction],
    as_of: date,
    horizon_days: int = 30,
    scenario: Scenario | None = None,
) -> ForecastResult:
    if horizon_days < 1:
        raise ValueError("L'horizon doit être d'au moins un jour.")
    scenario = scenario or Scenario(label="Référence")
    current = fe.current_balance(transactions, as_of)
    base_daily, history_days = estimate_daily_expense(transactions, as_of)
    daily = max(0, base_daily + scenario.daily_expense_delta_cents)
    horizon_end = as_of + timedelta(days=horizon_days)

    kept = [p for p in planned if p.id not in scenario.removed_planned_ids]
    flows = _planned_flows(kept, as_of, horizon_end)
    flows += [f for f in scenario.extra_flows if as_of < f.on <= horizon_end]
    flows.sort(key=lambda f: f.on)

    projected, end, min_balance, min_date, first_negative = _project(
        current, daily, flows, as_of, horizon_days
    )
    observed = _observed_points(transactions, as_of, current)
    planned_flows = [f for f in flows if f.source == SOURCE_PLANNED]

    return ForecastResult(
        as_of=as_of,
        horizon_days=horizon_days,
        current_balance_cents=current,
        end_balance_cents=end,
        min_balance_cents=min_balance,
        min_balance_date=min_date,
        first_negative_date=first_negative,
        planned_income_cents=sum(f.signed_cents for f in planned_flows if f.signed_cents > 0),
        planned_expense_cents=-sum(f.signed_cents for f in planned_flows if f.signed_cents < 0),
        daily_expense_cents=daily,
        history_days=history_days,
        confidence=_confidence(history_days),
        points=tuple(observed + projected),
        flows=tuple(flows),
        assumptions=_assumptions(as_of, current, daily, history_days, horizon_days, scenario),
    )


def simulate(
    transactions: Sequence[Transaction],
    planned: Sequence[PlannedTransaction],
    as_of: date,
    horizon_days: int,
    scenario: Scenario,
) -> ScenarioResult:
    """Compare la projection de référence et la projection avec scénario. Aucune donnée n'est modifiée."""
    baseline = forecast_balance(transactions, planned, as_of, horizon_days)
    modified = forecast_balance(transactions, planned, as_of, horizon_days, scenario)
    return ScenarioResult(scenario.label, baseline, modified)


def purchase_scenario(amount_cents: int, on: date, label: str = "Achat simulé") -> Scenario:
    return Scenario(label, (Flow(on, -amount_cents, label, SOURCE_SCENARIO),))


def extra_income_scenario(amount_cents: int, on: date, label: str = "Revenu supplémentaire simulé") -> Scenario:
    return Scenario(label, (Flow(on, amount_cents, label, SOURCE_SCENARIO),))


def supplier_payment_scenario(amount_cents: int, on: date, label: str = "Paiement fournisseur simulé") -> Scenario:
    return Scenario(label, (Flow(on, -amount_cents, label, SOURCE_SCENARIO),))


def reduce_category_scenario(
    transactions: Sequence[Transaction], category: str, as_of: date, reduction_pct: int
) -> Scenario:
    daily_category = category_daily_expense(transactions, category, as_of)
    delta = -_round_div(daily_category * reduction_pct, 100)
    label = f"Réduction de {reduction_pct} % sur « {category} »"
    return Scenario(label, (), delta)


def delay_receivable_scenario(planned_item: PlannedTransaction, new_date: date) -> Scenario:
    label = f"Encaissement décalé au {format_date(new_date)}"
    flow = Flow(new_date, planned_item.amount_cents, planned_item.description or planned_item.category, SOURCE_SCENARIO)
    return Scenario(label, (flow,), 0, frozenset({planned_item.id}))


def analyze_cash_flow(
    transactions: Sequence[Transaction],
    planned: Sequence[PlannedTransaction],
    as_of: date,
    horizon_days: int = 30,
) -> CashFlowReport:
    """Trésorerie prévisionnelle d'une activité professionnelle.

    Chiffre d'affaires, charges et bénéfice sont calculés sur les 30 derniers jours enregistrés.
    La trésorerie est le solde des liquidités. Les deux notions ne sont jamais confondues.
    """
    forecast = forecast_balance(transactions, planned, as_of, horizon_days)
    start = _window_start(as_of)
    recent = [t for t in transactions if start <= t.occurred_on <= as_of]
    revenue = sum(
        t.amount_cents for t in recent
        if t.type == fe.INCOME and t.category in SALES_CATEGORIES
    )
    expenses = sum(t.amount_cents for t in recent if t.type == fe.EXPENSE)
    pending = fe.pending_planned(planned)
    overdue_in = sum(p.amount_cents for p in pending if p.type == fe.INCOME and p.planned_on <= as_of)
    overdue_out = sum(p.amount_cents for p in pending if p.type == fe.EXPENSE and p.planned_on <= as_of)
    return CashFlowReport(
        as_of=as_of,
        horizon_days=horizon_days,
        cash_cents=forecast.current_balance_cents,
        projected_cash_cents=forecast.end_balance_cents,
        lowest_cash_cents=forecast.min_balance_cents,
        lowest_cash_date=forecast.min_balance_date,
        risk_date=forecast.first_negative_date,
        receivables_cents=forecast.planned_income_cents,
        payables_cents=forecast.planned_expense_cents,
        overdue_receivables_cents=overdue_in,
        overdue_payables_cents=overdue_out,
        revenue_30d_cents=revenue,
        expenses_30d_cents=expenses,
    )
