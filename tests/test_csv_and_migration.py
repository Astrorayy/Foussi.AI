"""Import / export CSV et migration non destructive d'une base de version 1."""

from __future__ import annotations

import sqlite3

from database import repositories as repo
from database.connection import init_db
from database.migrations import SCHEMA_VERSION
from services.csv_io import parse_transactions_csv, to_excel_bytes, transactions_frame


def test_parse_valid_csv_with_french_formats(today):
    data = (
        "date;montant;type;categorie;description;tags\n"
        "2026-10-01;6 500,00;revenu;Salaire;Paie;\n"
        "05/10/2026;-450,50;;Alimentation;Courses;maison, semaine\n"
    ).encode("utf-8")
    result = parse_transactions_csv(data, "individual", today=today)
    assert result.errors == []
    assert [(r["type"], r["amount_cents"]) for r in result.rows] == [("income", 650_000), ("expense", 45_050)]
    assert result.rows[1]["tags"] == ["maison", "semaine"]


def test_parse_reports_line_errors_without_stopping(today):
    data = (
        "Date,Amount,Type\n"
        "2026-10-01,100,income\n"
        "pas-une-date,10,expense\n"
        "2026-10-02,abc,expense\n"
        "2026-10-03,12.345,expense\n"
        "2026-10-04,20,inconnu\n"
        "2030-01-01,20,expense\n"
    ).encode("cp1252")
    result = parse_transactions_csv(data, "student", today=today)
    assert result.ok_count == 1
    assert [e.line for e in result.errors] == [3, 4, 5, 6, 7]


def test_parse_missing_columns():
    result = parse_transactions_csv(b"libelle;valeur\nx;1\n", "student")
    assert result.ok_count == 0 and "manquantes" in result.errors[0].message


def test_bulk_import_and_export_roundtrip(db, today):
    user = repo.create_user("csv@test.ma", "C", "student", "x")
    epargne = repo.add_account(user.id, "Épargne", "savings")
    data = "date;montant;type;categorie;compte;statut\n2026-10-01;100;revenu;Bourse;épargne;en attente\n".encode()
    result = parse_transactions_csv(data, "student", today=today, known_accounts=["Épargne"])
    assert repo.bulk_add_transactions(user.id, result.rows) == 1
    tx = repo.list_transactions(user.id)[0]
    assert (tx.account_id, tx.status, tx.amount_cents) == (epargne, "pending", 10_000)
    frame = transactions_frame([tx], {}, {epargne: "Épargne"})
    assert frame.loc[0, "montant"] == "100.00" and frame.loc[0, "compte"] == "Épargne"
    assert to_excel_bytes(frame)[:2] == b"PK"


V1_SCHEMA = """
CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  name TEXT NOT NULL, profile TEXT NOT NULL, password_hash TEXT, is_demo INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE transactions (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
  type TEXT NOT NULL CHECK (type IN ('income', 'expense')), amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
  category TEXT NOT NULL, occurred_on TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL DEFAULT (datetime('now')));
INSERT INTO users (id, email, name, profile, created_at) VALUES (7, 'old@test.ma', 'Ancien', 'student', '2026-01-01 10:00:00');
INSERT INTO transactions (id, user_id, type, amount_cents, category, occurred_on, description)
  VALUES (41, 7, 'income', 120000, 'Bourse', '2026-09-01', 'Bourse'), (42, 7, 'expense', 3500, 'Transport', '2026-09-03', 'Bus');
"""


def test_migration_preserves_v1_data_and_is_idempotent(tmp_path, monkeypatch):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(V1_SCHEMA)
    conn.close()
    monkeypatch.setenv("SMARTBUDGET_DB_PATH", str(path))

    init_db()
    init_db()

    txs = repo.list_transactions(7)
    assert sorted((t.id, t.amount_cents, t.category) for t in txs) == [(41, 120000, "Bourse"), (42, 3500, "Transport")]
    account = repo.list_accounts(7)[0]
    assert account.name == "Compte principal" and all(t.account_id == account.id for t in txs)
    assert all(t.status == "confirmed" for t in txs)
    assert repo.get_preferences(7).onboarding_done is True
    with sqlite3.connect(path) as check:
        assert check.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert check.execute("PRAGMA foreign_key_check").fetchall() == []
    repo.add_transaction(7, "transfer", 100, "Transfert", txs[0].occurred_on,
                         account_id=account.id, transfer_account_id=repo.add_account(7, "Épargne", "savings"))
    assert len(repo.list_transactions(7)) == 3
