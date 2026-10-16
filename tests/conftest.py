"""Configuration commune des tests : chemin du projet et base SQLite temporaire."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import repositories as repo  # noqa: E402
from database.connection import init_db  # noqa: E402
from services.models import Transaction  # noqa: E402

TODAY = date(2026, 10, 16)


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Base SQLite isolée pour chaque test."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("SMARTBUDGET_DB_PATH", str(path))
    init_db()
    return path


@pytest.fixture
def today() -> date:
    return TODAY


def make_tx(
    tx_id: int, tx_type: str, amount_mad: str, category: str, day: date, description: str = "", user_id: int = 1
) -> Transaction:
    """Transaction en mémoire (sans base) pour les tests du moteur."""
    cents = int(round(float(amount_mad.replace(",", ".")) * 100))
    return Transaction(tx_id, user_id, tx_type, cents, category, day, description)
