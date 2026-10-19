-- Schéma SmartBudget AI (SQLite) — version 2.
-- Montants stockés en centimes (entiers). Dates ISO AAAA-MM-JJ.
-- Toutes les données sont rattachées à un utilisateur (user_id).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    email           TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    name            TEXT    NOT NULL,
    profile         TEXT    NOT NULL CHECK (profile IN ('student', 'individual', 'business')),
    password_hash   TEXT,
    is_demo         INTEGER NOT NULL DEFAULT 0 CHECK (is_demo IN (0, 1)),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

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
CREATE INDEX IF NOT EXISTS idx_accounts_user ON accounts (user_id, archived);

CREATE TABLE IF NOT EXISTS transactions (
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
CREATE INDEX IF NOT EXISTS idx_transactions_user_date ON transactions (user_id, occurred_on);
-- L'index (user_id, account_id) est créé par database/migrations.py, après l'ajout éventuel de la colonne.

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

CREATE TABLE IF NOT EXISTS planned_transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    type            TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    amount_cents    INTEGER NOT NULL CHECK (amount_cents > 0),
    category        TEXT    NOT NULL,
    planned_on      TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    status          TEXT    NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'done', 'cancelled')),
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_planned_user_date ON planned_transactions (user_id, planned_on);

CREATE TABLE IF NOT EXISTS budgets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    category        TEXT    NOT NULL,
    month           TEXT    NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    planned_cents   INTEGER NOT NULL CHECK (planned_cents > 0),
    UNIQUE (user_id, category, month)
);

CREATE TABLE IF NOT EXISTS financial_goals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name            TEXT    NOT NULL,
    target_cents    INTEGER NOT NULL CHECK (target_cents > 0),
    saved_cents     INTEGER NOT NULL DEFAULT 0 CHECK (saved_cents >= 0),
    deadline        TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS conversation_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    role            TEXT    NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT    NOT NULL,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_conversation_user ON conversation_history (user_id, id);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id            INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    theme_mode         TEXT    NOT NULL DEFAULT 'light' CHECK (theme_mode IN ('light', 'dark')),
    theme_preset       TEXT    NOT NULL DEFAULT 'profile',
    primary_color      TEXT    NOT NULL DEFAULT '',
    currency           TEXT    NOT NULL DEFAULT 'MAD',
    onboarding_done    INTEGER NOT NULL DEFAULT 0 CHECK (onboarding_done IN (0, 1)),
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
