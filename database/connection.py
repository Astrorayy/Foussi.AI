"""Connexion SQLite et initialisation automatique du schéma."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv

from database.migrations import migrate

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def load_dotenv_file() -> None:
    load_dotenv(PROJECT_ROOT / ".env")


load_dotenv_file()


def get_db_path() -> Path:
    raw = os.getenv("SMARTBUDGET_DB_PATH", "").strip()
    path = Path(raw) if raw else PROJECT_ROOT / "data" / "smartbudget.db"
    return path if path.is_absolute() else PROJECT_ROOT / path


def open_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path) if db_path else get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connect(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """Ouvre une connexion, valide la transaction en fin de bloc ou l'annule en cas d'erreur."""
    conn = open_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None) -> None:
    """Crée les tables, applique les migrations. Idempotent et non destructif."""
    conn = open_connection(db_path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        conn.commit()
        migrate(conn)
    finally:
        conn.close()
