"""Tests des prévisions, de la trésorerie et des simulations (lecture seule)."""

import copy
from datetime import date, timedelta

import pytest

from services import forecasting as fc
from services.finance_engine import EXPENSE, INCOME
from services.models import PlannedTransaction
from tests.conftest import TODAY, make_tx


def _history(days: int, daily_mad: str = "30") -> list:
    """Dépenses quotidiennes régulières sur `days` jours, se terminant aujourd'hui."""
    return [
        make_tx(i, EXPENSE, daily_mad, "Alimentation", TODAY - timedelta(days=i))
        for i in range(days)
    ]


def _planned(pid, tx_type, amount, on, status="planned", category="Factures", description=""):
    cents = int(round(float(amount.replace(",", ".")) * 100))
    return PlannedTransaction(pid, 1, tx_type, cents, category, on, description, status)


def test_no_history_means_no_daily_estimate_and_low_confidence():
    result = fc.forecast_balance([], [], TODAY, 30)
    assert result.daily_expense_cents == 0
    assert result.confidence == fc.CONFIDENCE_LOW
    assert result.end_balance_cents == 0
    assert any("Historique insuffisant" in a for a in result.assumptions)


def test_daily_estimate_uses_average_over_history_window():
    txs = _history(30, "30")
    daily, days = fc.estimate_daily_expense(txs, TODAY)
    assert days == 30
    assert daily == 3000  # 30 MAD par jour, en centimes


def test_short_history_does_not_estimate_spending():
    txs = _history(3, "30")
    daily, days = fc.estimate_daily_expense(txs, TODAY)
    assert days == 3 and daily == 0


def test_projection_applies_planned_flows_on_their_dates():
    txs = [make_tx(1, INCOME, "1000", "Bourse", TODAY - timedelta(days=40))]
    planned = [
        _planned(1, INCOME, "500", TODAY + timedelta(days=5), category="Bourse"),
        _planned(2, EXPENSE, "200", TODAY + timedelta(days=10)),
    ]
    result = fc.forecast_balance(txs, planned, TODAY, 30)
    assert result.current_balance_cents == 100000
    assert result.planned_income_cents == 50000
    assert result.planned_expense_cents == 20000
    assert result.end_balance_cents == 100000 + 50000 - 20000


def test_overdue_planned_operation_is_moved_to_tomorrow():
    planned = [_planned(1, EXPENSE, "300", TODAY - timedelta(days=4))]
    result = fc.forecast_balance([], planned, TODAY, 30)
    assert result.flows[0].on == TODAY + timedelta(days=1)
    assert result.end_balance_cents == -30000


def test_done_and_cancelled_planned_operations_are_ignored():
    planned = [
        _planned(1, EXPENSE, "300", TODAY + timedelta(days=2), status="done"),
        _planned(2, EXPENSE, "300", TODAY + timedelta(days=2), status="cancelled"),
    ]
    result = fc.forecast_balance([], planned, TODAY, 30)
    assert result.flows == ()
    assert result.end_balance_cents == 0


def test_first_negative_date_and_minimum_are_reported():
    txs = [make_tx(1, INCOME, "100", "Bourse", TODAY - timedelta(days=40))]
    planned = [_planned(1, EXPENSE, "250", TODAY + timedelta(days=3))]
    result = fc.forecast_balance(txs, planned, TODAY, 30)
    assert result.first_negative_date == TODAY + timedelta(days=3)
    assert result.min_balance_cents == -15000
    assert result.min_balance_date == TODAY + timedelta(days=3)


def test_observed_points_end_at_today_and_match_current_balance():
    txs = _history(10, "10")
    result = fc.forecast_balance(txs, [], TODAY, 30)
    observed = [p for p in result.points if p.kind == fc.KIND_OBSERVED]
    assert observed[-1].day == TODAY
    assert observed[-1].balance_cents == result.current_balance_cents


def test_simulation_does_not_modify_inputs_or_reference_forecast():
    txs = _history(30, "20")
    planned = [_planned(1, INCOME, "400", TODAY + timedelta(days=6), category="Bourse")]
    before_txs = copy.deepcopy(txs)
    before_planned = copy.deepcopy(planned)
    reference = fc.forecast_balance(txs, planned, TODAY, 30)

    fc.simulate(txs, planned, TODAY, 30, fc.purchase_scenario(80000, TODAY + timedelta(days=7)))

    assert txs == before_txs
    assert planned == before_planned
    assert fc.forecast_balance(txs, planned, TODAY, 30) == reference


def test_purchase_scenario_reduces_end_balance_by_its_amount():
    txs = _history(30, "10")
    result = fc.simulate(txs, [], TODAY, 30, fc.purchase_scenario(80000, TODAY + timedelta(days=7)))
    assert result.end_delta_cents == -80000
    assert result.scenario.end_balance_cents == result.baseline.end_balance_cents - 80000


def test_category_reduction_increases_projected_balance():
    txs = _history(30, "30")
    scenario = fc.reduce_category_scenario(txs, "Alimentation", TODAY, 50)
    result = fc.simulate(txs, [], TODAY, 30, scenario)
    assert scenario.daily_expense_delta_cents == -1500
    assert result.end_delta_cents == 30 * 1500


def test_delayed_receivable_is_moved_not_duplicated():
    receivable = _planned(1, INCOME, "4000", TODAY + timedelta(days=5), category="Encaissements clients")
    new_date = TODAY + timedelta(days=25)
    result = fc.simulate([], [receivable], TODAY, 30, fc.delay_receivable_scenario(receivable, new_date))
    assert result.baseline.planned_income_cents == 400000
    assert result.scenario.end_balance_cents == result.baseline.end_balance_cents
    incomes = [f for f in result.scenario.flows if f.signed_cents > 0]
    assert [f.on for f in incomes] == [new_date]


def test_cash_flow_keeps_revenue_profit_and_cash_separate():
    txs = [
        make_tx(1, INCOME, "5000", "Encaissements clients", TODAY - timedelta(days=3)),
        make_tx(2, INCOME, "1000", "Autres revenus", TODAY - timedelta(days=2)),
        make_tx(3, EXPENSE, "2000", "Fournisseurs", TODAY - timedelta(days=1)),
    ]
    planned = [
        _planned(1, INCOME, "3000", TODAY + timedelta(days=4), category="Encaissements clients"),
        _planned(2, EXPENSE, "1500", TODAY + timedelta(days=6), category="Fournisseurs"),
        _planned(3, INCOME, "700", TODAY - timedelta(days=2), category="Encaissements clients"),
    ]
    report = fc.analyze_cash_flow(txs, planned, TODAY, 30)
    assert report.revenue_30d_cents == 500000        # ventes uniquement
    assert report.expenses_30d_cents == 200000
    assert report.profit_30d_cents == 300000         # bénéfice = CA − charges
    assert report.cash_cents == 400000               # trésorerie = liquidités, distincte
    # L'encaissement en retard (700 MAD) est ramené à demain : il entre dans les encaissements prévus.
    assert report.receivables_cents == 370000
    assert report.payables_cents == 150000
    assert report.overdue_receivables_cents == 70000


def test_horizon_must_be_positive():
    with pytest.raises(ValueError):
        fc.forecast_balance([], [], TODAY, 0)
