"""Accès SQLite aux données.

Toutes les requêtes qui concernent des données utilisateur filtrent par user_id,
afin qu'un utilisateur ne puisse jamais lire ou modifier les données d'un autre.
Toutes les valeurs sont transmises par paramètres (aucune concaténation de saisie).
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Sequence

from database.connection import connect
from services.models import Budget, Goal, PlannedTransaction, Transaction, User


class DuplicateEmailError(ValueError):
    """Une adresse e-mail est déjà utilisée."""


def _day(value: str) -> date:
    return date.fromisoformat(value)


def _user(row: sqlite3.Row) -> User:
    return User(
        id=row["id"],
        email=row["email"],
        name=row["name"],
        profile=row["profile"],
        is_demo=bool(row["is_demo"]),
    )


def _transaction(row: sqlite3.Row) -> Transaction:
    return Transaction(
        id=row["id"],
        user_id=row["user_id"],
        type=row["type"],
        amount_cents=row["amount_cents"],
        category=row["category"],
        occurred_on=_day(row["occurred_on"]),
        description=row["description"],
    )


def _planned(row: sqlite3.Row) -> PlannedTransaction:
    return PlannedTransaction(
        id=row["id"],
        user_id=row["user_id"],
        type=row["type"],
        amount_cents=row["amount_cents"],
        category=row["category"],
        planned_on=_day(row["planned_on"]),
        description=row["description"],
        status=row["status"],
    )


def _budget(row: sqlite3.Row) -> Budget:
    return Budget(
        id=row["id"],
        user_id=row["user_id"],
        category=row["category"],
        month=row["month"],
        planned_cents=row["planned_cents"],
    )


def _goal(row: sqlite3.Row) -> Goal:
    return Goal(
        id=row["id"],
        user_id=row["user_id"],
        name=row["name"],
        target_cents=row["target_cents"],
        saved_cents=row["saved_cents"],
        deadline=_day(row["deadline"]),
    )


# --- Utilisateurs ---------------------------------------------------------

def create_user(email: str, name: str, profile: str, password_hash: str | None, is_demo: bool = False) -> User:
    with connect() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO users (email, name, profile, password_hash, is_demo) VALUES (?, ?, ?, ?, ?)",
                (email, name, profile, password_hash, int(is_demo)),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateEmailError("Un compte existe déjà avec cette adresse e-mail.") from exc
        row = conn.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _user(row)


def find_user_by_email(email: str) -> tuple[User, str | None] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if row is None:
        return None
    return _user(row), row["password_hash"]


def get_user(user_id: int) -> User | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user(row) if row else None


def get_password_hash(user_id: int) -> str | None:
    with connect() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["password_hash"] if row else None


def update_user(user_id: int, name: str, profile: str) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE users SET name = ?, profile = ? WHERE id = ?", (name, profile, user_id)
        )
    return cursor.rowcount > 0


def update_password_hash(user_id: int, password_hash: str) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id)
        )
    return cursor.rowcount > 0


def delete_user_data(user_id: int) -> None:
    """Supprime toutes les données d'un utilisateur, sans supprimer son compte."""
    with connect() as conn:
        for table in ("transactions", "planned_transactions", "budgets", "financial_goals", "conversation_history"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))


# --- Transactions ---------------------------------------------------------

_TX_COLUMNS = "id, user_id, type, amount_cents, category, occurred_on, description"


def add_transaction(
    user_id: int, tx_type: str, amount_cents: int, category: str, occurred_on: date, description: str = ""
) -> int:
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO transactions (user_id, type, amount_cents, category, occurred_on, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, tx_type, amount_cents, category, occurred_on.isoformat(), description),
        )
    return cursor.lastrowid


def update_transaction(
    user_id: int, tx_id: int, tx_type: str, amount_cents: int, category: str,
    occurred_on: date, description: str = "",
) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE transactions SET type = ?, amount_cents = ?, category = ?, occurred_on = ?, description = ? "
            "WHERE id = ? AND user_id = ?",
            (tx_type, amount_cents, category, occurred_on.isoformat(), description, tx_id, user_id),
        )
    return cursor.rowcount > 0


def get_transaction(user_id: int, tx_id: int) -> Transaction | None:
    with connect() as conn:
        row = conn.execute(
            f"SELECT {_TX_COLUMNS} FROM transactions WHERE id = ? AND user_id = ?", (tx_id, user_id)
        ).fetchone()
    return _transaction(row) if row else None


def delete_transaction(user_id: int, tx_id: int) -> bool:
    with connect() as conn:
        cursor = conn.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (tx_id, user_id))
    return cursor.rowcount > 0


def list_transactions(
    user_id: int,
    start: date | None = None,
    end: date | None = None,
    tx_type: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[Transaction]:
    clauses = ["user_id = ?"]
    params: list = [user_id]
    if start is not None:
        clauses.append("occurred_on >= ?")
        params.append(start.isoformat())
    if end is not None:
        clauses.append("occurred_on <= ?")
        params.append(end.isoformat())
    if tx_type:
        clauses.append("type = ?")
        params.append(tx_type)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if search:
        clauses.append("(LOWER(description) LIKE ? OR LOWER(category) LIKE ?)")
        pattern = f"%{search.lower()}%"
        params.extend([pattern, pattern])
    sql = (
        f"SELECT {_TX_COLUMNS} FROM transactions WHERE {' AND '.join(clauses)} "
        "ORDER BY occurred_on DESC, id DESC"
    )
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_transaction(row) for row in rows]


# --- Opérations planifiées -------------------------------------------------

_PLANNED_COLUMNS = "id, user_id, type, amount_cents, category, planned_on, description, status"


def add_planned(
    user_id: int, tx_type: str, amount_cents: int, category: str, planned_on: date, description: str = ""
) -> int:
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO planned_transactions (user_id, type, amount_cents, category, planned_on, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, tx_type, amount_cents, category, planned_on.isoformat(), description),
        )
    return cursor.lastrowid


def list_planned(user_id: int, status: str | None = "planned") -> list[PlannedTransaction]:
    sql = f"SELECT {_PLANNED_COLUMNS} FROM planned_transactions WHERE user_id = ?"
    params: list = [user_id]
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY planned_on ASC, id ASC"
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_planned(row) for row in rows]


def get_planned(user_id: int, planned_id: int) -> PlannedTransaction | None:
    with connect() as conn:
        row = conn.execute(
            f"SELECT {_PLANNED_COLUMNS} FROM planned_transactions WHERE id = ? AND user_id = ?",
            (planned_id, user_id),
        ).fetchone()
    return _planned(row) if row else None


def set_planned_status(user_id: int, planned_id: int, status: str) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE planned_transactions SET status = ? WHERE id = ? AND user_id = ?",
            (status, planned_id, user_id),
        )
    return cursor.rowcount > 0


# --- Budgets ---------------------------------------------------------------

def upsert_budget(user_id: int, category: str, month: str, planned_cents: int) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO budgets (user_id, category, month, planned_cents) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (user_id, category, month) DO UPDATE SET planned_cents = excluded.planned_cents",
            (user_id, category, month, planned_cents),
        )


def list_budgets(user_id: int, month: str) -> list[Budget]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, user_id, category, month, planned_cents FROM budgets "
            "WHERE user_id = ? AND month = ? ORDER BY category",
            (user_id, month),
        ).fetchall()
    return [_budget(row) for row in rows]


def delete_budget(user_id: int, budget_id: int) -> bool:
    with connect() as conn:
        cursor = conn.execute("DELETE FROM budgets WHERE id = ? AND user_id = ?", (budget_id, user_id))
    return cursor.rowcount > 0


# --- Objectifs -------------------------------------------------------------

def add_goal(user_id: int, name: str, target_cents: int, saved_cents: int, deadline: date) -> int:
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO financial_goals (user_id, name, target_cents, saved_cents, deadline) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, name, target_cents, saved_cents, deadline.isoformat()),
        )
    return cursor.lastrowid


def list_goals(user_id: int) -> list[Goal]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, user_id, name, target_cents, saved_cents, deadline FROM financial_goals "
            "WHERE user_id = ? ORDER BY deadline ASC, id ASC",
            (user_id,),
        ).fetchall()
    return [_goal(row) for row in rows]


def update_goal_saved(user_id: int, goal_id: int, saved_cents: int) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE financial_goals SET saved_cents = ? WHERE id = ? AND user_id = ?",
            (saved_cents, goal_id, user_id),
        )
    return cursor.rowcount > 0


def delete_goal(user_id: int, goal_id: int) -> bool:
    with connect() as conn:
        cursor = conn.execute("DELETE FROM financial_goals WHERE id = ? AND user_id = ?", (goal_id, user_id))
    return cursor.rowcount > 0


# --- Historique de l'assistant --------------------------------------------

def add_message(user_id: int, role: str, content: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO conversation_history (user_id, role, content) VALUES (?, ?, ?)",
            (user_id, role, content),
        )


def list_messages(user_id: int, limit: int = 40) -> list[dict[str, str]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM conversation_history WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in reversed(rows)]


def clear_messages(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM conversation_history WHERE user_id = ?", (user_id,))
