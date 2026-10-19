"""Moteur financier : calculs déterministes sur des montants en centimes.

Règles appliquées :
- Une période est définie par deux dates incluses (début et fin).
- Le solde actuel ne prend en compte que les opérations enregistrées jusqu'à la date de référence.
- Les calculs ne lisent ni n'écrivent jamais la base : ils travaillent sur des listes d'objets.
"""

from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Sequence

from services.models import Budget, Goal, PlannedTransaction, Transaction
from services.money import MoneyError, parse_amount, require_positive

INCOME = "income"
EXPENSE = "expense"
TRANSFER = "transfer"
TRANSACTION_TYPES = (INCOME, EXPENSE, TRANSFER)
TRANSFER_CATEGORY = "Transfert"

MAX_CATEGORY_LENGTH = 60
MAX_DESCRIPTION_LENGTH = 200
MAX_NOTES_LENGTH = 500
MAX_COUNTERPARTY_LENGTH = 80
MAX_GOAL_NAME_LENGTH = 80
BUDGET_WARNING_RATE = 80.0
GOAL_STATUS_REACHED = "reached"
GOAL_STATUS_OVERDUE = "overdue"
GOAL_STATUS_IN_PROGRESS = "in_progress"

PAYMENT_METHODS = (
    "Carte bancaire", "Espèces", "Virement", "Prélèvement", "Chèque", "Mobile", "Autre",
)
TRANSACTION_STATUSES = ("confirmed", "pending")
RECURRENCES = ("", "Hebdomadaire", "Mensuelle", "Trimestrielle", "Annuelle")


class ValidationError(ValueError):
    """Donnée saisie invalide. Le message est destiné à l'utilisateur."""


@dataclass(frozen=True)
class Period:
    start: date
    end: date

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError("La fin de la période précède son début.")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end


def month_period(day: date) -> Period:
    last = monthrange(day.year, day.month)[1]
    return Period(day.replace(day=1), day.replace(day=last))


def month_key(day: date) -> str:
    return day.strftime("%Y-%m")


def shift_months(day: date, months: int) -> date:
    """Premier jour du mois décalé de `months` mois."""
    index = day.year * 12 + (day.month - 1) + months
    year, month0 = divmod(index, 12)
    return date(year, month0 + 1, 1)


def previous_period(period: Period) -> Period:
    """Période de comparaison : mois précédent pour un mois calendaire, sinon même durée juste avant."""
    if period.start.day == 1 and period.days <= 31:
        previous_start = shift_months(period.start, -1)
        last_day = month_period(previous_start).end
        previous_end = min(previous_start + timedelta(days=period.days - 1), last_day)
        return Period(previous_start, previous_end)
    end = period.start - timedelta(days=1)
    return Period(end - timedelta(days=period.days - 1), end)


def signed_amount(transaction: Transaction) -> int:
    """Effet sur le solde global. Un transfert entre comptes est neutre."""
    if transaction.type == TRANSFER:
        return 0
    return transaction.amount_cents if transaction.type == INCOME else -transaction.amount_cents


def signed_amount_for_account(transaction: Transaction, account_id: int) -> int:
    """Effet d'une opération sur un compte donné, transferts inclus."""
    if transaction.type == TRANSFER:
        if transaction.account_id == account_id:
            return -transaction.amount_cents
        if transaction.transfer_account_id == account_id:
            return transaction.amount_cents
        return 0
    if transaction.account_id not in (None, account_id):
        return 0
    return signed_amount(transaction)


def validate_transaction_input(
    tx_type: str,
    amount_value: object,
    category: str | None,
    occurred_on: date,
    description: str = "",
    *,
    today: date | None = None,
) -> tuple[str, int, str, date, str]:
    """Valide une transaction enregistrée. Une transaction réelle ne peut pas être future."""
    today = today or date.today()
    if tx_type not in TRANSACTION_TYPES:
        raise ValidationError("Choisissez un type : revenu, dépense ou transfert.")
    amount_cents = _positive_amount(amount_value)
    if tx_type == TRANSFER:
        category = TRANSFER_CATEGORY
    else:
        category = _category(category)
    if not isinstance(occurred_on, date):
        raise ValidationError("Indiquez une date valide.")
    if occurred_on > today:
        raise ValidationError(
            "Une transaction enregistrée ne peut pas être datée dans le futur. "
            "Utilisez les opérations planifiées pour les flux à venir."
        )
    return tx_type, amount_cents, category, occurred_on, _description(description)


def validate_planned_input(
    tx_type: str,
    amount_value: object,
    category: str | None,
    planned_on: date,
    description: str = "",
) -> tuple[str, int, str, date, str]:
    if tx_type not in (INCOME, EXPENSE):
        raise ValidationError("Une opération planifiée est un revenu ou une dépense.")
    amount_cents = _positive_amount(amount_value)
    category = _category(category)
    if not isinstance(planned_on, date):
        raise ValidationError("Indiquez une date valide.")
    return tx_type, amount_cents, category, planned_on, _description(description)


def clean_details(
    notes: str | None = None,
    counterparty: str | None = None,
    payment_method: str | None = None,
    status: str | None = "confirmed",
    recurrence: str | None = "",
) -> dict[str, str]:
    """Normalise les champs détaillés d'une transaction."""
    notes = (notes or "").strip()
    counterparty = (counterparty or "").strip()
    if len(notes) > MAX_NOTES_LENGTH:
        raise ValidationError(f"Les notes ne peuvent pas dépasser {MAX_NOTES_LENGTH} caractères.")
    if len(counterparty) > MAX_COUNTERPARTY_LENGTH:
        raise ValidationError(f"Le tiers ne peut pas dépasser {MAX_COUNTERPARTY_LENGTH} caractères.")
    status = status or "confirmed"
    if status not in TRANSACTION_STATUSES:
        raise ValidationError("Statut de transaction inconnu.")
    recurrence = recurrence or ""
    if recurrence not in RECURRENCES:
        raise ValidationError("Fréquence de récurrence inconnue.")
    return {
        "notes": notes,
        "counterparty": counterparty,
        "payment_method": (payment_method or "").strip()[:40],
        "status": status,
        "recurrence": recurrence,
    }


def validate_budget_input(category: str | None, amount_value: object) -> tuple[str, int]:
    return _category(category), _positive_amount(amount_value)


def validate_goal_input(
    name: str | None,
    target_value: object,
    saved_value: object,
    deadline: date,
    *,
    today: date | None = None,
) -> tuple[str, int, int, date]:
    today = today or date.today()
    name = (name or "").strip()
    if not name:
        raise ValidationError("Donnez un nom à votre objectif.")
    if len(name) > MAX_GOAL_NAME_LENGTH:
        raise ValidationError(f"Le nom ne peut pas dépasser {MAX_GOAL_NAME_LENGTH} caractères.")
    target_cents = _positive_amount(target_value)
    saved_cents = _non_negative_amount(saved_value)
    if saved_cents > target_cents:
        raise ValidationError("Le montant déjà épargné ne peut pas dépasser le montant cible.")
    if not isinstance(deadline, date) or deadline <= today:
        raise ValidationError("L'échéance doit être une date future.")
    return name, target_cents, saved_cents, deadline


def validate_saved_amount(value: object, target_cents: int) -> int:
    saved = _non_negative_amount(value)
    if saved > target_cents:
        raise ValidationError("Le montant épargné ne peut pas dépasser le montant cible.")
    return saved


def _positive_amount(value: object) -> int:
    try:
        return require_positive(parse_amount(value))
    except MoneyError as exc:
        raise ValidationError(str(exc)) from exc


def _non_negative_amount(value: object) -> int:
    try:
        cents = parse_amount(value)
    except MoneyError as exc:
        raise ValidationError(str(exc)) from exc
    if cents < 0:
        raise ValidationError("Le montant ne peut pas être négatif.")
    return cents


def _category(value: str | None) -> str:
    category = (value or "").strip()
    if not category:
        raise ValidationError("Choisissez une catégorie.")
    if len(category) > MAX_CATEGORY_LENGTH:
        raise ValidationError(f"La catégorie ne peut pas dépasser {MAX_CATEGORY_LENGTH} caractères.")
    return category


def _description(value: str | None) -> str:
    description = (value or "").strip()
    if len(description) > MAX_DESCRIPTION_LENGTH:
        raise ValidationError(f"La description ne peut pas dépasser {MAX_DESCRIPTION_LENGTH} caractères.")
    return description


@dataclass(frozen=True)
class Totals:
    income_cents: int
    expense_cents: int

    @property
    def net_cents(self) -> int:
        return self.income_cents - self.expense_cents

    @property
    def savings_rate(self) -> float | None:
        if self.income_cents <= 0:
            return None
        return self.net_cents / self.income_cents * 100


@dataclass(frozen=True)
class CategoryAmount:
    category: str
    amount_cents: int
    share: float


@dataclass(frozen=True)
class MonthTotals:
    month: date
    income_cents: int
    expense_cents: int


@dataclass(frozen=True)
class CategoryChange:
    category: str
    current_cents: int
    previous_cents: int

    @property
    def delta_cents(self) -> int:
        return self.current_cents - self.previous_cents


@dataclass(frozen=True)
class BudgetStatus:
    budget_id: int | None
    category: str
    planned_cents: int
    spent_cents: int
    level: str

    @property
    def remaining_cents(self) -> int:
        return self.planned_cents - self.spent_cents

    @property
    def rate(self) -> float:
        if self.planned_cents <= 0:
            return 0.0
        return self.spent_cents / self.planned_cents * 100


@dataclass(frozen=True)
class GoalProgress:
    goal_id: int
    name: str
    deadline: date
    target_cents: int
    saved_cents: int
    remaining_cents: int
    progress_pct: float
    months_left: int
    monthly_needed_cents: int
    status: str


def totals(transactions: Iterable[Transaction], period: Period) -> Totals:
    income = expense = 0
    for transaction in transactions:
        if not period.contains(transaction.occurred_on):
            continue
        if transaction.type == INCOME:
            income += transaction.amount_cents
        elif transaction.type == EXPENSE:
            expense += transaction.amount_cents
    return Totals(income, expense)


def current_balance(transactions: Iterable[Transaction], as_of: date, account_id: int | None = None) -> int:
    """Solde des opérations enregistrées jusqu'à la date de référence.

    Sans compte précisé, les transferts sont neutres. Avec un compte, les mouvements
    entrants et sortants de ce compte sont pris en compte.
    """
    if account_id is not None:
        return sum(signed_amount_for_account(t, account_id) for t in transactions if t.occurred_on <= as_of)
    return sum(signed_amount(t) for t in transactions if t.occurred_on <= as_of)


def account_balances(
    accounts: Iterable, transactions: Iterable[Transaction], as_of: date | None = None
) -> dict[int, int]:
    """Solde de chaque compte : solde initial + opérations, transferts inclus."""
    as_of = as_of or date.today()
    result = {account.id: account.initial_balance_cents for account in accounts}
    for transaction in transactions:
        if transaction.occurred_on > as_of:
            continue
        if transaction.type == TRANSFER:
            if transaction.account_id in result:
                result[transaction.account_id] -= transaction.amount_cents
            if transaction.transfer_account_id in result:
                result[transaction.transfer_account_id] += transaction.amount_cents
        elif transaction.account_id in result:
            result[transaction.account_id] += signed_amount(transaction)
    return result


def totals_by_category(
    transactions: Iterable[Transaction], tx_type: str, period: Period
) -> list[CategoryAmount]:
    sums: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        if transaction.type == tx_type and period.contains(transaction.occurred_on):
            sums[transaction.category] += transaction.amount_cents
    total = sum(sums.values())
    if total == 0:
        return []
    ranked = sorted(sums.items(), key=lambda item: item[1], reverse=True)
    return [CategoryAmount(name, amount, amount / total) for name, amount in ranked]


def monthly_totals(transactions: Iterable[Transaction], period: Period) -> list[MonthTotals]:
    months: list[date] = []
    cursor = period.start.replace(day=1)
    while cursor <= period.end:
        months.append(cursor)
        cursor = shift_months(cursor, 1)
    buckets = {month: [0, 0] for month in months}
    for transaction in transactions:
        if not period.contains(transaction.occurred_on):
            continue
        key = transaction.occurred_on.replace(day=1)
        if key in buckets and transaction.type in (INCOME, EXPENSE):
            buckets[key][0 if transaction.type == INCOME else 1] += transaction.amount_cents
    return [MonthTotals(month, *buckets[month]) for month in months]


def variation_pct(current: int, previous: int) -> float | None:
    """Variation en pourcentage. None si la référence est nulle (pas de comparaison possible)."""
    if previous == 0:
        return None
    return (current - previous) / abs(previous) * 100


def category_changes(
    transactions: Iterable[Transaction], period: Period, previous: Period, tx_type: str = EXPENSE
) -> list[CategoryChange]:
    """Évolution par catégorie entre deux périodes, triée par hausse décroissante."""
    current_map: dict[str, int] = defaultdict(int)
    previous_map: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        if transaction.type != tx_type:
            continue
        if period.contains(transaction.occurred_on):
            current_map[transaction.category] += transaction.amount_cents
        elif previous.contains(transaction.occurred_on):
            previous_map[transaction.category] += transaction.amount_cents
    names = set(current_map) | set(previous_map)
    changes = [CategoryChange(n, current_map.get(n, 0), previous_map.get(n, 0)) for n in names]
    return sorted(changes, key=lambda c: c.delta_cents, reverse=True)


def average_monthly_spending(
    transactions: Sequence[Transaction], category: str, as_of: date, months: int = 3
) -> int:
    """Moyenne mensuelle des dépenses d'une catégorie sur les mois complets précédents.

    Seuls les mois postérieurs à la première transaction sont comptés, pour ne pas
    diviser par des mois sans historique.
    """
    if not transactions:
        return 0
    first_day = min(t.occurred_on for t in transactions)
    current_month = shift_months(as_of, 0)
    total = 0
    counted = 0
    for offset in range(1, months + 1):
        month = shift_months(current_month, -offset)
        period = month_period(month)
        if period.end < first_day:
            continue
        counted += 1
        total += sum(
            t.amount_cents
            for t in transactions
            if t.type == EXPENSE and t.category == category and period.contains(t.occurred_on)
        )
    if counted == 0:
        return 0
    return int((total + counted // 2) // counted)


def budget_statuses(
    budgets: Iterable[Budget],
    transactions: Iterable[Transaction],
    period: Period,
    warning_pct: float = BUDGET_WARNING_RATE,
) -> list[BudgetStatus]:
    spent: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        if transaction.type == EXPENSE and period.contains(transaction.occurred_on):
            spent[transaction.category] += transaction.amount_cents
    statuses = []
    for budget in budgets:
        spent_cents = spent.get(budget.category, 0)
        rate = spent_cents / budget.planned_cents * 100 if budget.planned_cents > 0 else 0.0
        if spent_cents > budget.planned_cents:
            level = "over"
        elif rate >= warning_pct:
            level = "warning"
        else:
            level = "ok"
        statuses.append(BudgetStatus(budget.id, budget.category, budget.planned_cents, spent_cents, level))
    return sorted(statuses, key=lambda s: s.rate, reverse=True)


def months_between(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month)


def goal_progress(goal: Goal, today: date) -> GoalProgress:
    """Progression d'un objectif et épargne mensuelle nécessaire jusqu'à l'échéance."""
    remaining = max(goal.target_cents - goal.saved_cents, 0)
    progress = min(goal.saved_cents / goal.target_cents * 100, 100.0) if goal.target_cents > 0 else 0.0
    if remaining == 0:
        status, months_left, monthly = GOAL_STATUS_REACHED, 0, 0
    elif goal.deadline < today:
        status, months_left, monthly = GOAL_STATUS_OVERDUE, 0, remaining
    else:
        months_left = max(1, months_between(today, goal.deadline))
        monthly = -(-remaining // months_left)
        status = GOAL_STATUS_IN_PROGRESS
    return GoalProgress(
        goal_id=goal.id,
        name=goal.name,
        deadline=goal.deadline,
        target_cents=goal.target_cents,
        saved_cents=goal.saved_cents,
        remaining_cents=remaining,
        progress_pct=progress,
        months_left=months_left,
        monthly_needed_cents=monthly,
        status=status,
    )


def pending_planned(planned: Iterable[PlannedTransaction]) -> list[PlannedTransaction]:
    return [p for p in planned if p.status == "planned"]
