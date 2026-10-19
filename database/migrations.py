"""Migrations SQLite idempotentes, sans perte de données.

La version 1 correspond au schéma initial (transactions sans comptes ni tags).
La version 2 ajoute les comptes, les préférences, les catégories personnalisées,
les tags et les champs détaillés des transactions. Les transactions existantes
sont réaffectées au compte principal créé pour chaque utilisateur.

La migration reconstruit la table `transactions` (SQLite ne permet pas de modifier
une contrainte CHECK). L'opération est faite dans une transaction et les
identifiants sont conservés.
"""

from __future__ import annotations

import sqlite3
from datetime import date

SCHEMA_VERSION = 2

_NEW_TX_COLUMNS = (
    "account_id",
    "transfer_account_id",
    "payment_method",
    "status",
    "notes",
    "counterparty",
    "is_recurring",
    "recurrence",
)

_NEW_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS accounts (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id               INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name                  TEXT    NOT NULL,
    kind                  TEXT    NOT NULL DEFAULT 'checking'
                          CHECK (kind IN ('checking', 'savings', 'cash', 'card')),
    initial_balance_cents INTEGER NOT NULL DEFAULT 0,
    archived              INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    created_at            TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, name)
);
CREATE TABLE IF NOT EXISTS tags (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name     TEXT    NOT NULL,
    UNIQUE (user_id, name)
);
CREATE TABLE IF NOT EXISTS transaction_tags (
    transaction_id INTEGER NOT NULL REFERENCES transactions (id) ON DELETE CASCADE,
    tag_id         INTEGER NOT NULL REFERENCES tags (id) ON DELETE CASCADE,
    PRIMARY KEY (transaction_id, tag_id)
);
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id            INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    theme_mode         TEXT    NOT NULL DEFAULT 'light',
    theme_preset       TEXT    NOT NULL DEFAULT 'profile',
    primary_color      TEXT    NOT NULL DEFAULT '',
    currency           TEXT    NOT NULL DEFAULT 'MAD',
    onboarding_done    INTEGER NOT NULL DEFAULT 0,
    budget_alert_pct   INTEGER NOT NULL DEFAULT 80,
    expense_alert_pct  INTEGER NOT NULL DEFAULT 20,
    ai_style           TEXT    NOT NULL DEFAULT 'balanced',
    updated_at         TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS user_categories (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name     TEXT    NOT NULL,
    kind     TEXT    NOT NULL CHECK (kind IN ('income', 'expense')),
    UNIQUE (user_id, name, kind)
);
"""

_TX_TABLE_SQL = """
CREATE TABLE transactions_v2 (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    type                TEXT    NOT NULL CHECK (type IN ('income', 'expense', 'transfer')),
    amount_cents        INTEGER NOT NULL CHECK (amount_cents > 0),
    category            TEXT    NOT NULL,
    occurred_on         TEXT    NOT NULL,
    description         TEXT    NOT NULL DEFAULT '',
    account_id          INTEGER REFERENCES accounts (id) ON DELETE SET NULL,
    transfer_account_id INTEGER REFERENCES accounts (id) ON DELETE SET NULL,
    payment_method      TEXT    NOT NULL DEFAULT '',
    status              TEXT    NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed', 'pending')),
    notes               TEXT    NOT NULL DEFAULT '',
    counterparty        TEXT    NOT NULL DEFAULT '',
    is_recurring        INTEGER NOT NULL DEFAULT 0 CHECK (is_recurring IN (0, 1)),
    recurrence          TEXT    NOT NULL DEFAULT '',
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    CHECK (type <> 'transfer' OR (
        transfer_account_id IS NOT NULL AND account_id IS NOT NULL AND transfer_account_id <> account_id
    ))
);
"""


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def migrate(conn: sqlite3.Connection) -> int:
    """Applique les migrations nécessaires. Retourne la version finale."""
    conn.executescript(_NEW_TABLE_SQL)
    version = conn.execute("PRAGMA user_version").fetchone()[0]

    if _table_exists(conn, "transactions"):
        columns = _columns(conn, "transactions")
        if not set(_NEW_TX_COLUMNS).issubset(columns):
            _rebuild_transactions(conn, columns)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_user_date ON transactions (user_id, occurred_on)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_transactions_user_account ON transactions (user_id, account_id)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_accounts_user ON accounts (user_id, archived)")

    _create_default_accounts(conn)
    _ensure_preferences(conn)

    if version < SCHEMA_VERSION:
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        version = SCHEMA_VERSION
    conn.commit()
    return version


def _rebuild_transactions(conn: sqlite3.Connection, existing: set[str]) -> None:
    """Recrée la table transactions avec les nouveaux champs, en conservant les données."""
    transfer_account = "transfer_account_id" if "transfer_account_id" in existing else "NULL"
    payment = "payment_method" if "payment_method" in existing else "''"
    status = "status" if "status" in existing else "'confirmed'"
    notes = "notes" if "notes" in existing else "''"
    counterparty = "counterparty" if "counterparty" in existing else "''"
    recurring = "is_recurring" if "is_recurring" in existing else "0"
    recurrence = "recurrence" if "recurrence" in existing else "''"
    account = "account_id" if "account_id" in existing else "NULL"

    previous_fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute("DROP TABLE IF EXISTS transactions_v2")
        conn.executescript(_TX_TABLE_SQL)
        conn.execute(
            f"""
            INSERT INTO transactions_v2 (
                id, user_id, type, amount_cents, category, occurred_on, description,
                account_id, transfer_account_id, payment_method, status, notes,
                counterparty, is_recurring, recurrence, created_at
            )
            SELECT id, user_id, type, amount_cents, category, occurred_on, description,
                   {account}, {transfer_account}, {payment}, {status}, {notes},
                   {counterparty}, {recurring}, {recurrence}, created_at
            FROM transactions
            """
        )
        conn.execute("DROP TABLE transactions")
        conn.execute("ALTER TABLE transactions_v2 RENAME TO transactions")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS transaction_tags (
                transaction_id INTEGER NOT NULL REFERENCES transactions (id) ON DELETE CASCADE,
                tag_id         INTEGER NOT NULL REFERENCES tags (id) ON DELETE CASCADE,
                PRIMARY KEY (transaction_id, tag_id)
            )
            """
        )
    finally:
        if previous_fk:
            conn.execute("PRAGMA foreign_keys = ON")


def _create_default_accounts(conn: sqlite3.Connection) -> None:
    """Chaque utilisateur possède au moins un compte ; les anciennes transactions y sont rattachées."""
    users = conn.execute("SELECT id FROM users").fetchall()
    for (user_id,) in users:
        row = conn.execute(
            "SELECT id FROM accounts WHERE user_id = ? ORDER BY archived, id LIMIT 1", (user_id,)
        ).fetchone()
        if row is None:
            cursor = conn.execute(
                "INSERT INTO accounts (user_id, name, kind, initial_balance_cents) VALUES (?, ?, 'checking', 0)",
                (user_id, "Compte principal"),
            )
            account_id = cursor.lastrowid
        else:
            account_id = row[0]
        conn.execute(
            "UPDATE transactions SET account_id = ? WHERE user_id = ? AND account_id IS NULL AND type <> 'transfer'",
            (account_id, user_id),
        )


def _ensure_preferences(conn: sqlite3.Connection) -> None:
    """Crée les préférences manquantes. Les comptes existants ne voient pas l'onboarding."""
    today = date.today().isoformat()
    conn.execute(
        "INSERT OR IGNORE INTO user_preferences (user_id, onboarding_done, updated_at) "
        "SELECT id, 1, ? FROM users WHERE created_at < ?",
        (today, today),
    )
    conn.execute(
        "INSERT OR IGNORE INTO user_preferences (user_id) SELECT id FROM users"
    )
    conn.execute(
        "UPDATE user_preferences SET onboarding_done = 1 "
        "WHERE user_id IN (SELECT id FROM users WHERE is_demo = 1)"
    )
