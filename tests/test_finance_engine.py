"""Tests du moteur financier : soldes, périodes, catégories, budgets, objectifs et validations."""

from datetime import date

import pytest

from services import finance_engine as fe
from services.models import Budget, Goal
from tests.conftest import TODAY, make_tx


def test_current_balance_counts_only_recorded_operations_up_to_today():
    txs = [
        make_tx(1, fe.INCOME, "1000", "Bourse", date(2026, 10, 1)),
        make_tx(2, fe.EXPENSE, "250,50", "Logement", date(2026, 10, 5)),
        make_tx(3, fe.EXPENSE, "100", "Transport", date(2026, 10, 16)),
        make_tx(4, fe.INCOME, "999", "Bourse", date(2026, 10, 20)),  # future : exclue
    ]
    assert fe.current_balance(txs, TODAY) == 64950


def test_totals_for_a_period_are_inclusive_at_both_ends():
    txs = [
        make_tx(1, fe.INCOME, "500", "Salaire", date(2026, 10, 1)),
        make_tx(2, fe.EXPENSE, "120", "Alimentation", date(2026, 10, 16)),
        make_tx(3, fe.EXPENSE, "80", "Alimentation", date(2026, 9, 30)),
    ]
    result = fe.totals(txs, fe.month_period(TODAY))
    assert result.income_cents == 50000
    assert result.expense_cents == 12000
    assert result.net_cents == 38000


def test_totals_on_empty_history_are_zero():
    result = fe.totals([], fe.month_period(TODAY))
    assert result.income_cents == 0 and result.expense_cents == 0
    assert result.savings_rate is None
    assert fe.current_balance([], TODAY) == 0


def test_category_shares_sum_to_one_and_are_sorted():
    txs = [
        make_tx(1, fe.EXPENSE, "300", "Logement", date(2026, 10, 2)),
        make_tx(2, fe.EXPENSE, "100", "Loisirs", date(2026, 10, 3)),
    ]
    cats = fe.totals_by_category(txs, fe.EXPENSE, fe.month_period(TODAY))
    assert [c.category for c in cats] == ["Logement", "Loisirs"]
    assert sum(c.share for c in cats) == pytest.approx(1.0)
    assert cats[0].share == pytest.approx(0.75)


def test_previous_period_for_month_to_date_is_same_days_of_previous_month():
    current = fe.Period(date(2026, 10, 1), date(2026, 10, 16))
    assert fe.previous_period(current) == fe.Period(date(2026, 9, 1), date(2026, 9, 16))


def test_previous_period_for_full_month_is_previous_month():
    assert fe.previous_period(fe.month_period(date(2026, 3, 15))) == fe.month_period(date(2026, 2, 10))


def test_previous_period_for_rolling_window_has_same_length():
    current = fe.Period(date(2026, 9, 17), date(2026, 10, 16))
    previous = fe.previous_period(current)
    assert previous.days == current.days
    assert previous.end == date(2026, 9, 16)


def test_variation_is_none_without_reference():
    assert fe.variation_pct(500, 0) is None
    assert fe.variation_pct(150, 100) == pytest.approx(50.0)
    assert fe.variation_pct(50, 100) == pytest.approx(-50.0)


def test_category_changes_show_increases_first():
    txs = [
        make_tx(1, fe.EXPENSE, "400", "Loisirs", date(2026, 10, 4)),
        make_tx(2, fe.EXPENSE, "100", "Loisirs", date(2026, 9, 4)),
        make_tx(3, fe.EXPENSE, "50", "Transport", date(2026, 10, 4)),
        make_tx(4, fe.EXPENSE, "200", "Transport", date(2026, 9, 4)),
    ]
    changes = fe.category_changes(txs, fe.month_period(TODAY), fe.previous_period(fe.month_period(TODAY)))
    assert changes[0].category == "Loisirs"
    assert changes[0].delta_cents == 30000
    assert changes[-1].category == "Transport"


def test_average_monthly_spending_ignores_months_before_history():
    txs = [
        make_tx(1, fe.EXPENSE, "300", "Loisirs", date(2026, 9, 10)),
        make_tx(2, fe.EXPENSE, "100", "Loisirs", date(2026, 8, 3)),
    ]
    # Historique depuis le 3 août : août et septembre sont comptés, juillet non.
    assert fe.average_monthly_spending(txs, "Loisirs", TODAY, 3) == 20000


def test_average_monthly_spending_without_history_is_zero():
    assert fe.average_monthly_spending([], "Loisirs", TODAY) == 0


def test_budget_statuses_detect_warning_and_overrun():
    txs = [
        make_tx(1, fe.EXPENSE, "450", "Loisirs", date(2026, 10, 2)),
        make_tx(2, fe.EXPENSE, "90", "Transport", date(2026, 10, 3)),
        make_tx(3, fe.EXPENSE, "500", "Alimentation", date(2026, 10, 4)),
        make_tx(4, fe.EXPENSE, "600", "Shopping", date(2026, 9, 4)),  # hors période
    ]
    budgets = [
        Budget(1, 1, "Loisirs", "2026-10", 50000),        # 90 % : alerte
        Budget(2, 1, "Transport", "2026-10", 10000),      # 90 % : alerte
        Budget(3, 1, "Alimentation", "2026-10", 40000),   # 125 % : dépassé
        Budget(4, 1, "Shopping", "2026-10", 30000),       # rien dépensé ce mois
    ]
    by_cat = {s.category: s for s in fe.budget_statuses(budgets, txs, fe.month_period(TODAY))}
    assert by_cat["Loisirs"].level == "warning"
    assert by_cat["Alimentation"].level == "over"
    assert by_cat["Alimentation"].remaining_cents == -10000
    assert by_cat["Shopping"].spent_cents == 0 and by_cat["Shopping"].level == "ok"
    assert by_cat["Alimentation"].rate == pytest.approx(125.0)


def test_goal_progress_gives_monthly_amount_needed():
    goal = Goal(1, 1, "Voyage", target_cents=600000, saved_cents=150000, deadline=date(2027, 4, 16))
    progress = fe.goal_progress(goal, TODAY)
    assert progress.status == fe.GOAL_STATUS_IN_PROGRESS
    assert progress.remaining_cents == 450000
    assert progress.months_left == 6
    assert progress.monthly_needed_cents == 75000
    assert progress.progress_pct == pytest.approx(25.0)


def test_goal_monthly_amount_rounds_up_to_centimes():
    goal = Goal(1, 1, "Ordinateur", target_cents=100000, saved_cents=0, deadline=date(2026, 12, 16))
    progress = fe.goal_progress(goal, TODAY)
    assert progress.months_left == 2
    assert progress.monthly_needed_cents == 50000


def test_reached_and_overdue_goals():
    reached = fe.goal_progress(Goal(1, 1, "A", 1000, 1000, date(2027, 1, 1)), TODAY)
    overdue = fe.goal_progress(Goal(2, 1, "B", 1000, 200, date(2026, 6, 1)), TODAY)
    assert reached.status == fe.GOAL_STATUS_REACHED and reached.monthly_needed_cents == 0
    assert overdue.status == fe.GOAL_STATUS_OVERDUE and overdue.monthly_needed_cents == 800


@pytest.mark.parametrize("amount", ["0", "-5", "", "abc", "1,234"])
def test_invalid_transaction_amounts_are_rejected(amount):
    with pytest.raises(fe.ValidationError):
        fe.validate_transaction_input(fe.EXPENSE, amount, "Loisirs", TODAY, today=TODAY)


def test_transaction_cannot_be_recorded_in_the_future():
    with pytest.raises(fe.ValidationError, match="futur"):
        fe.validate_transaction_input(fe.EXPENSE, "10", "Loisirs", date(2026, 10, 17), today=TODAY)


def test_transaction_requires_category_and_valid_type():
    with pytest.raises(fe.ValidationError):
        fe.validate_transaction_input(fe.EXPENSE, "10", "  ", TODAY, today=TODAY)
    with pytest.raises(fe.ValidationError):
        fe.validate_transaction_input("transfert", "10", "Loisirs", TODAY, today=TODAY)


def test_valid_transaction_is_normalized():
    tx_type, cents, category, day, description = fe.validate_transaction_input(
        fe.INCOME, "1 250,5", " Bourse ", TODAY, "  mois de sept  ", today=TODAY
    )
    assert (tx_type, cents, category, day, description) == (fe.INCOME, 125050, "Bourse", TODAY, "mois de sept")


def test_goal_validation_rules():
    with pytest.raises(fe.ValidationError):
        fe.validate_goal_input("", "1000", "0", date(2027, 1, 1), today=TODAY)
    with pytest.raises(fe.ValidationError, match="dépasser"):
        fe.validate_goal_input("Voyage", "1000", "1500", date(2027, 1, 1), today=TODAY)
    with pytest.raises(fe.ValidationError, match="future"):
        fe.validate_goal_input("Voyage", "1000", "0", date(2026, 1, 1), today=TODAY)
    with pytest.raises(fe.ValidationError, match="négatif"):
        fe.validate_goal_input("Voyage", "1000", "-1", date(2027, 1, 1), today=TODAY)
