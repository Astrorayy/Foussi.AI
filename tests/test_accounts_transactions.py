"""Comptes, transferts, filtres avancés, pagination, tags, duplication et catégories."""

from __future__ import annotations

import sqlite3
from datetime import timedelta

import pytest

from database import repositories as repo
from services import finance_engine as fe


@pytest.fixture
def user(db):
    return repo.create_user("u@test.ma", "U", "individual", "x")


def test_new_user_has_default_account_and_transactions_use_it(user, today):
    accounts = repo.list_accounts(user.id)
    assert [a.name for a in accounts] == ["Compte principal"]
    tx_id = repo.add_transaction(user.id, "expense", 1000, "Alimentation", today)
    assert repo.get_transaction(user.id, tx_id).account_id == accounts[0].id


def test_transfer_is_neutral_globally_but_moves_money_between_accounts(user, today):
    main = repo.ensure_default_account(user.id)
    savings = repo.add_account(user.id, "Épargne", "savings", 50_000)
    repo.add_transaction(user.id, "income", 100_000, "Salaire", today, account_id=main)
    repo.add_transaction(user.id, "transfer", 30_000, "Transfert", today,
                         account_id=main, transfer_account_id=savings)
    txs = repo.list_transactions(user.id)
    assert fe.current_balance(txs, today) == 100_000
    assert fe.totals(txs, fe.month_period(today)).expense_cents == 0
    balances = fe.account_balances(repo.list_accounts(user.id), txs, today)
    assert balances == {main: 70_000, savings: 80_000}
    assert fe.current_balance(txs, today, account_id=savings) == 30_000


def test_transfer_validation(user, today):
    assert fe.validate_transaction_input("transfer", "10", None, today, today=today)[2] == fe.TRANSFER_CATEGORY
    main = repo.ensure_default_account(user.id)
    with pytest.raises(sqlite3.IntegrityError):
        repo.add_transaction(user.id, "transfer", 100, "Transfert", today, account_id=main, transfer_account_id=main)
    with pytest.raises(fe.ValidationError):
        fe.validate_planned_input("transfer", "10", "X", today)


def test_clean_details_validates_status_and_lengths():
    assert fe.clean_details("note", "Client A", "Virement", "pending", "Mensuelle")["status"] == "pending"
    with pytest.raises(fe.ValidationError):
        fe.clean_details(status="annulée")
    with pytest.raises(fe.ValidationError):
        fe.clean_details(notes="x" * 501)
    with pytest.raises(fe.ValidationError):
        fe.clean_details(recurrence="Quotidienne")


@pytest.fixture
def dataset(user, today):
    main = repo.ensure_default_account(user.id)
    card = repo.add_account(user.id, "Carte", "card")
    repo.add_transaction(user.id, "income", 800_000, "Salaire", today - timedelta(days=10),
                         "Salaire octobre", payment_method="Virement", account_id=main)
    repo.add_transaction(user.id, "expense", 45_000, "Alimentation", today - timedelta(days=2),
                         "Courses marché", payment_method="Espèces", account_id=main, tags=["maison"])
    repo.add_transaction(user.id, "expense", 120_000, "Logement", today - timedelta(days=5),
                         "Loyer", payment_method="Virement", status="pending", account_id=card,
                         tags=["fixe", "maison"])
    repo.add_transaction(user.id, "expense", 9_900, "Loisirs", today - timedelta(days=40), "Cinéma",
                         account_id=card)
    return {"main": main, "card": card}


def _descriptions(rows):
    return [t.description for t in rows]


def test_filters_combine_and_really_change_results(user, dataset, today):
    month = dict(start=today.replace(day=1), end=today)
    assert len(repo.list_transactions(user.id, **month)) == 3
    assert _descriptions(repo.list_transactions(user.id, tx_type="expense", **month)) == ["Courses marché", "Loyer"]
    assert _descriptions(repo.list_transactions(user.id, search="loyer")) == ["Loyer"]
    assert _descriptions(repo.list_transactions(user.id, account_id=dataset["card"])) == ["Loyer", "Cinéma"]
    assert _descriptions(repo.list_transactions(user.id, payment_method="Virement", tx_type="expense")) == ["Loyer"]
    assert _descriptions(repo.list_transactions(user.id, payment_method="")) == ["Cinéma"]
    assert _descriptions(repo.list_transactions(user.id, status="pending")) == ["Loyer"]
    assert _descriptions(repo.list_transactions(user.id, tag="maison")) == ["Courses marché", "Loyer"]
    assert _descriptions(repo.list_transactions(user.id, min_cents=40_000, max_cents=200_000)) == ["Courses marché", "Loyer"]
    assert repo.list_transactions(user.id, category="Logement", status="confirmed") == []


def test_sorting_and_pagination(user, dataset):
    by_amount = repo.list_transactions(user.id, sort="amount_desc")
    assert [t.amount_cents for t in by_amount] == [800_000, 120_000, 45_000, 9_900]
    page1 = repo.list_transactions(user.id, sort="amount_asc", limit=2, offset=0)
    page2 = repo.list_transactions(user.id, sort="amount_asc", limit=2, offset=2)
    assert [t.amount_cents for t in page1 + page2] == [9_900, 45_000, 120_000, 800_000]
    assert _descriptions(repo.list_transactions(user.id, sort="description"))[0] == "Cinéma"
    assert repo.list_transactions(user.id, sort="DROP TABLE users") == repo.list_transactions(user.id)


def test_summary_covers_all_filtered_rows_not_only_page(user, dataset, today):
    summary = repo.summarize_transactions(user.id, start=today.replace(day=1), end=today)
    assert summary == {"count": 3, "income_cents": 800_000, "expense_cents": 165_000, "net_cents": 635_000}
    assert repo.summarize_transactions(user.id, tag="maison")["expense_cents"] == 165_000


def test_tags_duplicate_update_and_delete_keep_balance_consistent(user, dataset, today):
    loyer = repo.list_transactions(user.id, search="Loyer")[0]
    assert repo.tags_for_transactions(user.id, [loyer.id]) == {loyer.id: ["fixe", "maison"]}
    copy_id = repo.duplicate_transaction(user.id, loyer.id)
    copy = repo.get_transaction(user.id, copy_id)
    assert copy.amount_cents == loyer.amount_cents and copy.description == "Loyer (copie)"
    assert [t["name"] for t in repo.get_transaction_tags(user.id, copy_id)] == ["fixe", "maison"]

    balance = fe.current_balance(repo.list_transactions(user.id), today)
    repo.update_transaction(user.id, copy_id, "expense", 20_000, "Logement", today, "Charges", tags=["fixe"])
    assert fe.current_balance(repo.list_transactions(user.id), today) == balance + 100_000
    repo.delete_transaction(user.id, copy_id)
    assert fe.current_balance(repo.list_transactions(user.id), today) == balance + 120_000
    assert repo.get_transaction_tags(user.id, copy_id) == []


def test_user_isolation_for_new_features(user, dataset, today):
    intruder = repo.create_user("i@test.ma", "I", "student", "x")
    loyer = repo.list_transactions(user.id, search="Loyer")[0]
    assert repo.duplicate_transaction(intruder.id, loyer.id) is None
    repo.set_transaction_tags(intruder.id, loyer.id, ["piratage"])
    assert "piratage" not in repo.list_tags(user.id)
    assert repo.get_account(intruder.id, dataset["card"]) is None
    assert not repo.archive_account(intruder.id, dataset["card"])
    assert repo.summarize_transactions(intruder.id)["count"] == 0


def test_custom_categories_and_usage_protection(user, today):
    cat_id = repo.add_custom_category(user.id, "  Abonnements  ", "expense")
    assert [c.name for c in repo.list_custom_categories(user.id, "expense")] == ["Abonnements"]
    with pytest.raises(sqlite3.IntegrityError):
        repo.add_custom_category(user.id, "Abonnements", "expense")
    repo.add_transaction(user.id, "expense", 5_000, "Abonnements", today)
    assert repo.category_in_use(user.id, "Abonnements")
    assert not repo.category_in_use(user.id, "Inutilisée")
    assert repo.delete_custom_category(user.id, cat_id)


def test_budget_warning_threshold_is_configurable(user, today):
    repo.add_transaction(user.id, "expense", 70_00, "Alimentation", today)
    repo.upsert_budget(user.id, "Alimentation", fe.month_key(today), 100_00)
    budgets = repo.list_budgets(user.id, fe.month_key(today))
    txs = repo.list_transactions(user.id)
    period = fe.month_period(today)
    assert fe.budget_statuses(budgets, txs, period)[0].level == "ok"
    assert fe.budget_statuses(budgets, txs, period, warning_pct=60)[0].level == "warning"


def test_delete_user_data_recreates_default_account(user, dataset):
    repo.delete_user_data(user.id)
    assert repo.list_transactions(user.id) == []
    assert [a.name for a in repo.list_accounts(user.id, include_archived=True)] == ["Compte principal"]
    assert repo.list_tags(user.id) == []
