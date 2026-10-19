"""Accès SQLite aux données.

Toutes les requêtes qui concernent des données utilisateur filtrent par user_id,
afin qu'un utilisateur ne puisse jamais lire ou modifier les données d'un autre.
Toutes les valeurs sont transmises par paramètres (aucune concaténation de saisie).
Les tris sont choisis dans une liste blanche.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Iterable, Sequence

from database.connection import connect
from services.models import Account, Budget, Goal, PlannedTransaction, Transaction, User, UserCategory
from services.preferences import Preferences

ACCOUNT_KINDS = ("checking", "savings", "cash", "card")
ACCOUNT_KIND_LABELS = {
    "checking": "Compte courant",
    "savings": "Épargne",
    "cash": "Espèces",
    "card": "Carte",
}
STATUS_LABELS = {"confirmed": "Confirmée", "pending": "En attente"}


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
        account_id=row["account_id"],
        transfer_account_id=row["transfer_account_id"],
        payment_method=row["payment_method"],
        status=row["status"],
        notes=row["notes"],
        counterparty=row["counterparty"],
        is_recurring=bool(row["is_recurring"]),
        recurrence=row["recurrence"],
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


def _account(row: sqlite3.Row) -> Account:
    return Account(
        id=row["id"],
        user_id=row["user_id"],
        name=row["name"],
        kind=row["kind"],
        initial_balance_cents=row["initial_balance_cents"],
        archived=bool(row["archived"]),
    )


def _preferences(row: sqlite3.Row) -> Preferences:
    return Preferences(
        user_id=row["user_id"],
        theme_mode=row["theme_mode"],
        theme_preset=row["theme_preset"],
        primary_color=row["primary_color"],
        currency=row["currency"],
        onboarding_done=bool(row["onboarding_done"]),
        budget_alert_pct=row["budget_alert_pct"],
        expense_alert_pct=row["expense_alert_pct"],
        ai_style=row["ai_style"],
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
        user_id = cursor.lastrowid
        conn.execute(
            "INSERT OR IGNORE INTO user_preferences (user_id, onboarding_done) VALUES (?, ?)",
            (user_id, 1 if is_demo else 0),
        )
        conn.execute(
            "INSERT OR IGNORE INTO accounts (user_id, name, kind, initial_balance_cents) VALUES (?, 'Compte principal', 'checking', 0)",
            (user_id,),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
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
    """Supprime toutes les données financières d'un utilisateur, sans supprimer son compte."""
    with connect() as conn:
        conn.execute("DELETE FROM transaction_tags WHERE transaction_id IN (SELECT id FROM transactions WHERE user_id = ?)", (user_id,))
        for table in ("transactions", "planned_transactions", "budgets", "financial_goals",
                      "conversation_history", "tags", "user_categories", "accounts"):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        conn.execute(
            "INSERT INTO accounts (user_id, name, kind, initial_balance_cents) VALUES (?, 'Compte principal', 'checking', 0)",
            (user_id,),
        )


# --- Préférences ----------------------------------------------------------

def get_preferences(user_id: int) -> Preferences:
    with connect() as conn:
        conn.execute("INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)", (user_id,))
        row = conn.execute("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    return _preferences(row)


def save_preferences(user_id: int, values: dict) -> Preferences:
    """Enregistre uniquement les colonnes autorisées."""
    allowed = {
        "theme_mode", "theme_preset", "primary_color", "currency",
        "budget_alert_pct", "expense_alert_pct", "ai_style",
    }
    clean = {key: value for key, value in values.items() if key in allowed}
    with connect() as conn:
        conn.execute("INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)", (user_id,))
        if clean:
            assignments = ", ".join(f"{key} = ?" for key in clean)
            conn.execute(
                f"UPDATE user_preferences SET {assignments}, updated_at = datetime('now') WHERE user_id = ?",
                (*clean.values(), user_id),
            )
        row = conn.execute("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    return _preferences(row)


def complete_onboarding(user_id: int) -> None:
    with connect() as conn:
        conn.execute("INSERT OR IGNORE INTO user_preferences (user_id) VALUES (?)", (user_id,))
        conn.execute(
            "UPDATE user_preferences SET onboarding_done = 1, updated_at = datetime('now') WHERE user_id = ?",
            (user_id,),
        )


# --- Comptes --------------------------------------------------------------

def ensure_default_account(user_id: int) -> int:
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM accounts WHERE user_id = ? AND archived = 0 ORDER BY id LIMIT 1", (user_id,)
        ).fetchone()
        if row:
            return row["id"]
        cursor = conn.execute(
            "INSERT INTO accounts (user_id, name, kind, initial_balance_cents) VALUES (?, 'Compte principal', 'checking', 0)",
            (user_id,),
        )
    return cursor.lastrowid


def list_accounts(user_id: int, include_archived: bool = False) -> list[Account]:
    sql = "SELECT * FROM accounts WHERE user_id = ?"
    if not include_archived:
        sql += " AND archived = 0"
    sql += " ORDER BY archived, id"
    with connect() as conn:
        rows = conn.execute(sql, (user_id,)).fetchall()
    return [_account(row) for row in rows]


def get_account(user_id: int, account_id: int) -> Account | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM accounts WHERE id = ? AND user_id = ?", (account_id, user_id)
        ).fetchone()
    return _account(row) if row else None


def add_account(user_id: int, name: str, kind: str, initial_balance_cents: int = 0) -> int:
    if kind not in ACCOUNT_KINDS:
        raise ValueError("Type de compte invalide.")
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO accounts (user_id, name, kind, initial_balance_cents) VALUES (?, ?, ?, ?)",
            (user_id, name, kind, int(initial_balance_cents)),
        )
    return cursor.lastrowid


def update_account(user_id: int, account_id: int, name: str, kind: str) -> bool:
    if kind not in ACCOUNT_KINDS:
        raise ValueError("Type de compte invalide.")
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE accounts SET name = ?, kind = ? WHERE id = ? AND user_id = ?",
            (name, kind, account_id, user_id),
        )
    return cursor.rowcount > 0


def archive_account(user_id: int, account_id: int, archived: bool = True) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE accounts SET archived = ? WHERE id = ? AND user_id = ?",
            (int(archived), account_id, user_id),
        )
    return cursor.rowcount > 0


def account_transaction_count(user_id: int, account_id: int) -> int:
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM transactions WHERE user_id = ? AND (account_id = ? OR transfer_account_id = ?)",
            (user_id, account_id, account_id),
        ).fetchone()
    return row["n"]


# --- Transactions ---------------------------------------------------------

_TX_COLUMNS = (
    "id, user_id, type, amount_cents, category, occurred_on, description, "
    "account_id, transfer_account_id, payment_method, status, notes, counterparty, "
    "is_recurring, recurrence"
)

_SORT_SQL = {
    "date_desc": "occurred_on DESC, id DESC",
    "date_asc": "occurred_on ASC, id ASC",
    "amount_desc": "amount_cents DESC, occurred_on DESC",
    "amount_asc": "amount_cents ASC, occurred_on DESC",
    "category": "category COLLATE NOCASE ASC, occurred_on DESC",
    "description": "description COLLATE NOCASE ASC, occurred_on DESC",
}


def add_transaction(
    user_id: int,
    tx_type: str,
    amount_cents: int,
    category: str,
    occurred_on: date,
    description: str = "",
    *,
    account_id: int | None = None,
    transfer_account_id: int | None = None,
    payment_method: str = "",
    status: str = "confirmed",
    notes: str = "",
    counterparty: str = "",
    is_recurring: bool = False,
    recurrence: str = "",
    tags: Sequence[str] = (),
) -> int:
    if account_id is None:
        account_id = ensure_default_account(user_id)
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO transactions (user_id, type, amount_cents, category, occurred_on, description, "
            "account_id, transfer_account_id, payment_method, status, notes, counterparty, is_recurring, recurrence) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, tx_type, amount_cents, category, occurred_on.isoformat(), description,
             account_id, transfer_account_id, payment_method, status, notes, counterparty,
             int(is_recurring), recurrence),
        )
        tx_id = cursor.lastrowid
    if tags:
        set_transaction_tags(user_id, tx_id, tags)
    return tx_id


def update_transaction(
    user_id: int,
    tx_id: int,
    tx_type: str,
    amount_cents: int,
    category: str,
    occurred_on: date,
    description: str = "",
    *,
    account_id: int | None = None,
    transfer_account_id: int | None = None,
    payment_method: str = "",
    status: str = "confirmed",
    notes: str = "",
    counterparty: str = "",
    is_recurring: bool = False,
    recurrence: str = "",
    tags: Sequence[str] | None = None,
) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "UPDATE transactions SET type = ?, amount_cents = ?, category = ?, occurred_on = ?, "
            "description = ?, account_id = ?, transfer_account_id = ?, payment_method = ?, status = ?, "
            "notes = ?, counterparty = ?, is_recurring = ?, recurrence = ? "
            "WHERE id = ? AND user_id = ?",
            (tx_type, amount_cents, category, occurred_on.isoformat(), description, account_id,
             transfer_account_id, payment_method, status, notes, counterparty,
             int(is_recurring), recurrence, tx_id, user_id),
        )
    if tags is not None:
        set_transaction_tags(user_id, tx_id, tags)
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


def duplicate_transaction(user_id: int, tx_id: int, on: date | None = None) -> int | None:
    source = get_transaction(user_id, tx_id)
    if source is None:
        return None
    tags = [tag["name"] for tag in get_transaction_tags(user_id, tx_id)]
    return add_transaction(
        user_id, source.type, source.amount_cents, source.category, on or source.occurred_on,
        (source.description + " (copie)").strip(), account_id=source.account_id,
        transfer_account_id=source.transfer_account_id, payment_method=source.payment_method,
        status=source.status, notes=source.notes, counterparty=source.counterparty,
        is_recurring=source.is_recurring, recurrence=source.recurrence, tags=tags,
    )


def _tx_filters(
    user_id: int,
    start: date | None = None,
    end: date | None = None,
    tx_type: str | None = None,
    category: str | None = None,
    search: str | None = None,
    account_id: int | None = None,
    transfer_account_id: int | None = None,
    payment_method: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    min_cents: int | None = None,
    max_cents: int | None = None,
    counterparty: str | None = None,
) -> tuple[str, list]:
    clauses = ["t.user_id = ?"]
    params: list = [user_id]
    if start is not None:
        clauses.append("t.occurred_on >= ?")
        params.append(start.isoformat())
    if end is not None:
        clauses.append("t.occurred_on <= ?")
        params.append(end.isoformat())
    if tx_type:
        clauses.append("t.type = ?")
        params.append(tx_type)
    if category:
        clauses.append("t.category = ?")
        params.append(category)
    if search:
        clauses.append("(LOWER(t.description) LIKE ? OR LOWER(t.category) LIKE ? OR LOWER(t.counterparty) LIKE ? OR LOWER(t.notes) LIKE ?)")
        pattern = f"%{search.lower()}%"
        params.extend([pattern] * 4)
    if account_id is not None:
        clauses.append("(t.account_id = ? OR t.transfer_account_id = ?)")
        params.extend([account_id, account_id])
    if transfer_account_id is not None:
        clauses.append("t.transfer_account_id = ?")
        params.append(transfer_account_id)
    if payment_method is not None:  # "" filtre les opérations sans mode de paiement
        clauses.append("t.payment_method = ?")
        params.append(payment_method)
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if tag:
        clauses.append(
            "EXISTS (SELECT 1 FROM transaction_tags tt JOIN tags g ON g.id = tt.tag_id "
            "WHERE tt.transaction_id = t.id AND g.user_id = t.user_id AND g.name = ?)"
        )
        params.append(tag)
    if min_cents is not None:
        clauses.append("t.amount_cents >= ?")
        params.append(int(min_cents))
    if max_cents is not None:
        clauses.append("t.amount_cents <= ?")
        params.append(int(max_cents))
    if counterparty:
        clauses.append("LOWER(t.counterparty) LIKE ?")
        params.append(f"%{counterparty.lower()}%")
    return " AND ".join(clauses), params


def list_transactions(
    user_id: int,
    start: date | None = None,
    end: date | None = None,
    tx_type: str | None = None,
    category: str | None = None,
    search: str | None = None,
    *,
    account_id: int | None = None,
    payment_method: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    min_cents: int | None = None,
    max_cents: int | None = None,
    sort: str = "date_desc",
    limit: int | None = None,
    offset: int = 0,
) -> list[Transaction]:
    where, params = _tx_filters(
        user_id, start, end, tx_type, category, search, account_id,
        None, payment_method, status, tag, min_cents, max_cents,
    )
    order = _SORT_SQL.get(sort, _SORT_SQL["date_desc"])
    sql = f"SELECT {_TX_COLUMNS} FROM transactions t WHERE {where} ORDER BY {order}"
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend([int(limit), int(offset)])
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [_transaction(row) for row in rows]


def summarize_transactions(user_id: int, **filters) -> dict[str, int]:
    """Totaux sur l'ensemble des lignes filtrées (pas seulement la page affichée)."""
    allowed = {
        "start", "end", "tx_type", "category", "search", "account_id", "payment_method",
        "status", "tag", "min_cents", "max_cents", "counterparty",
    }
    clean = {key: value for key, value in filters.items() if key in allowed}
    where, params = _tx_filters(user_id, **clean)
    sql = (
        "SELECT COUNT(*) AS n, "
        "COALESCE(SUM(CASE WHEN t.type = 'income' THEN t.amount_cents ELSE 0 END), 0) AS income, "
        "COALESCE(SUM(CASE WHEN t.type = 'expense' THEN t.amount_cents ELSE 0 END), 0) AS expense, "
        "COALESCE(SUM(CASE WHEN t.type = 'income' THEN t.amount_cents WHEN t.type = 'expense' THEN -t.amount_cents ELSE 0 END), 0) AS net "
        f"FROM transactions t WHERE {where}"
    )
    with connect() as conn:
        row = conn.execute(sql, params).fetchone()
    return {
        "count": row["n"],
        "income_cents": row["income"],
        "expense_cents": row["expense"],
        "net_cents": row["net"],
    }


def bulk_add_transactions(user_id: int, rows: Iterable[dict]) -> int:
    """Insertion groupée après import. Tout ou rien : une erreur annule le lot."""
    account_cache = {account.name: account.id for account in list_accounts(user_id)}
    default_account = ensure_default_account(user_id)
    inserted = 0
    with connect() as conn:
        for row in rows:
            account_id = account_cache.get(row.get("account_name") or "", default_account)
            cursor = conn.execute(
                "INSERT INTO transactions (user_id, type, amount_cents, category, occurred_on, description, "
                "account_id, payment_method, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, row["type"], row["amount_cents"], row["category"],
                 row["occurred_on"].isoformat(), row.get("description", ""), account_id,
                 row.get("payment_method", ""), row.get("status", "confirmed")),
            )
            for tag_name in row.get("tags", [])[:10]:
                conn.execute(
                    "INSERT OR IGNORE INTO tags (user_id, name) VALUES (?, ?)", (user_id, tag_name)
                )
                tag_row = conn.execute(
                    "SELECT id FROM tags WHERE user_id = ? AND name = ?", (user_id, tag_name)
                ).fetchone()
                conn.execute(
                    "INSERT OR IGNORE INTO transaction_tags (transaction_id, tag_id) VALUES (?, ?)",
                    (cursor.lastrowid, tag_row["id"]),
                )
            inserted += 1
    return inserted


# --- Tags -----------------------------------------------------------------

def set_transaction_tags(user_id: int, tx_id: int, names: Iterable[str]) -> None:
    clean = []
    for name in names:
        tag = " ".join(str(name).split())[:32]
        if tag and tag.lower() not in {item.lower() for item in clean}:
            clean.append(tag)
    clean = clean[:10]
    with connect() as conn:
        owner = conn.execute(
            "SELECT 1 FROM transactions WHERE id = ? AND user_id = ?", (tx_id, user_id)
        ).fetchone()
        if owner is None:
            return
        conn.execute("DELETE FROM transaction_tags WHERE transaction_id = ?", (tx_id,))
        for name in clean:
            conn.execute("INSERT OR IGNORE INTO tags (user_id, name) VALUES (?, ?)", (user_id, name))
            row = conn.execute(
                "SELECT id FROM tags WHERE user_id = ? AND name = ?", (user_id, name)
            ).fetchone()
            conn.execute(
                "INSERT OR IGNORE INTO transaction_tags (transaction_id, tag_id) VALUES (?, ?)",
                (tx_id, row["id"]),
            )


def get_transaction_tags(user_id: int, tx_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT g.id, g.name FROM tags g JOIN transaction_tags tt ON tt.tag_id = g.id "
            "WHERE tt.transaction_id = ? AND g.user_id = ? ORDER BY g.name",
            (tx_id, user_id),
        ).fetchall()
    return [dict(row) for row in rows]


def tags_for_transactions(user_id: int, tx_ids: Sequence[int]) -> dict[int, list[str]]:
    if not tx_ids:
        return {}
    placeholders = ",".join("?" for _ in tx_ids)
    with connect() as conn:
        rows = conn.execute(
            f"SELECT tt.transaction_id, g.name FROM transaction_tags tt "
            f"JOIN tags g ON g.id = tt.tag_id WHERE g.user_id = ? "
            f"AND tt.transaction_id IN ({placeholders}) ORDER BY g.name",
            (user_id, *tx_ids),
        ).fetchall()
    result: dict[int, list[str]] = {}
    for row in rows:
        result.setdefault(row["transaction_id"], []).append(row["name"])
    return result


def list_tags(user_id: int) -> list[str]:
    with connect() as conn:
        rows = conn.execute("SELECT name FROM tags WHERE user_id = ? ORDER BY name", (user_id,)).fetchall()
    return [row["name"] for row in rows]


# --- Catégories personnalisées -------------------------------------------

def list_custom_categories(user_id: int, kind: str | None = None) -> list[UserCategory]:
    sql = "SELECT * FROM user_categories WHERE user_id = ?"
    params: list = [user_id]
    if kind:
        sql += " AND kind = ?"
        params.append(kind)
    sql += " ORDER BY name COLLATE NOCASE"
    with connect() as conn:
        rows = conn.execute(sql, params).fetchall()
    return [UserCategory(row["id"], row["user_id"], row["name"], row["kind"]) for row in rows]


def add_custom_category(user_id: int, name: str, kind: str) -> int:
    if kind not in ("income", "expense"):
        raise ValueError("Type de catégorie invalide.")
    clean = " ".join(name.split())[:60]
    if not clean:
        raise ValueError("Le nom de la catégorie est vide.")
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO user_categories (user_id, name, kind) VALUES (?, ?, ?)",
            (user_id, clean, kind),
        )
    return cursor.lastrowid


def delete_custom_category(user_id: int, category_id: int) -> bool:
    with connect() as conn:
        cursor = conn.execute(
            "DELETE FROM user_categories WHERE id = ? AND user_id = ?", (category_id, user_id)
        )
    return cursor.rowcount > 0


def category_in_use(user_id: int, name: str) -> bool:
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM transactions WHERE user_id = ? AND category = ? "
            "UNION ALL SELECT 1 FROM planned_transactions WHERE user_id = ? AND category = ? "
            "UNION ALL SELECT 1 FROM budgets WHERE user_id = ? AND category = ? LIMIT 1",
            (user_id, name, user_id, name, user_id, name),
        ).fetchone()
    return row is not None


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


def list_budgets_range(user_id: int, start_month: str, end_month: str) -> list[Budget]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, user_id, category, month, planned_cents FROM budgets "
            "WHERE user_id = ? AND month BETWEEN ? AND ? ORDER BY month, category",
            (user_id, start_month, end_month),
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
