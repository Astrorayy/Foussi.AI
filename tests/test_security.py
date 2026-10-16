"""Tests de sécurité : isolation des données entre utilisateurs, mots de passe, contraintes SQL."""

import sqlite3
from datetime import date

import pytest

from database import repositories as repo
from database.connection import connect
from services import auth
from tests.conftest import TODAY


def _user(email: str, profile: str = "individual"):
    return auth.register_user(email, "Test", profile, "motdepasse123")


def test_password_is_never_stored_in_clear(db):
    user = _user("a@example.com")
    stored = repo.get_password_hash(user.id)
    assert stored and "motdepasse123" not in stored
    assert stored.startswith("pbkdf2_sha256$")


def test_password_verification(db):
    user = _user("b@example.com")
    assert auth.authenticate("b@example.com", "motdepasse123").id == user.id
    assert auth.authenticate("b@example.com", "mauvais-mot") is None
    assert auth.authenticate("inconnu@example.com", "motdepasse123") is None


def test_email_is_case_insensitive_and_unique(db):
    _user("Carla@Example.com")
    with pytest.raises(auth.AuthError):
        _user("carla@example.com")
    assert auth.authenticate("CARLA@example.com", "motdepasse123") is not None


def test_short_password_and_invalid_email_are_rejected(db):
    with pytest.raises(auth.AuthError):
        auth.register_user("x@example.com", "X", "student", "court")
    with pytest.raises(auth.AuthError):
        auth.register_user("pas-un-email", "X", "student", "motdepasse123")


def test_demo_accounts_cannot_log_in_with_a_password(db):
    demo = auth.open_demo_account("student")
    assert demo.is_demo
    assert auth.authenticate(demo.email, "") is None


def test_transactions_are_isolated_between_users(db):
    alice = _user("alice@example.com")
    bob = _user("bob@example.com")
    tx_id = repo.add_transaction(alice.id, "expense", 1000, "Loisirs", TODAY, "secret")

    assert repo.get_transaction(bob.id, tx_id) is None
    assert all(t.user_id == alice.id for t in repo.list_transactions(alice.id))
    assert repo.list_transactions(bob.id) == []
    assert repo.update_transaction(bob.id, tx_id, "expense", 1, "Loisirs", TODAY, "piraté") is False
    assert repo.delete_transaction(bob.id, tx_id) is False
    assert repo.get_transaction(alice.id, tx_id).description == "secret"


def test_goals_budgets_and_messages_are_isolated(db):
    alice = _user("alice2@example.com")
    bob = _user("bob2@example.com")
    goal_id = repo.add_goal(alice.id, "Voyage", 10000, 0, date(2027, 1, 1))
    repo.upsert_budget(alice.id, "Loisirs", "2026-10", 5000)
    repo.add_message(alice.id, "user", "question privée")

    assert repo.list_goals(bob.id) == []
    assert repo.list_budgets(bob.id, "2026-10") == []
    assert repo.update_goal_saved(bob.id, goal_id, 9999) is False
    assert repo.delete_goal(bob.id, goal_id) is False
    assert repo.list_messages(bob.id) == []


def test_database_rejects_non_positive_amounts(db):
    user = _user("c@example.com")
    with pytest.raises(sqlite3.IntegrityError):
        with connect() as conn:
            conn.execute(
                "INSERT INTO transactions (user_id, type, amount_cents, category, occurred_on) "
                "VALUES (?, 'expense', 0, 'Loisirs', '2026-10-01')",
                (user.id,),
            )


def test_database_rejects_unknown_transaction_type(db):
    user = _user("d@example.com")
    with pytest.raises(sqlite3.IntegrityError):
        with connect() as conn:
            conn.execute(
                "INSERT INTO transactions (user_id, type, amount_cents, category, occurred_on) "
                "VALUES (?, 'transfert', 100, 'Loisirs', '2026-10-01')",
                (user.id,),
            )


def test_deleting_all_user_data_keeps_other_users_intact(db):
    alice = _user("e@example.com")
    bob = _user("f@example.com")
    repo.add_transaction(alice.id, "income", 100, "Bourse", TODAY)
    repo.add_transaction(bob.id, "income", 200, "Bourse", TODAY)
    repo.delete_user_data(alice.id)
    assert repo.list_transactions(alice.id) == []
    assert len(repo.list_transactions(bob.id)) == 1


def test_schema_init_is_idempotent(db):
    from database.connection import init_db

    init_db()
    init_db()
    assert repo.get_user(999) is None
