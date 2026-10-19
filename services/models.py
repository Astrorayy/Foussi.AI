"""Objets métier immuables, partagés entre la base, le moteur et l'interface."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class User:
    id: int
    email: str
    name: str
    profile: str
    is_demo: bool = False


@dataclass(frozen=True)
class Transaction:
    id: int
    user_id: int
    type: str
    amount_cents: int
    category: str
    occurred_on: date
    description: str = ""
    account_id: int | None = None
    transfer_account_id: int | None = None
    payment_method: str = ""
    status: str = "confirmed"
    notes: str = ""
    counterparty: str = ""
    is_recurring: bool = False
    recurrence: str = ""


@dataclass(frozen=True)
class Account:
    id: int
    user_id: int
    name: str
    kind: str
    initial_balance_cents: int
    archived: bool = False


@dataclass(frozen=True)
class UserCategory:
    id: int
    user_id: int
    name: str
    kind: str


@dataclass(frozen=True)
class PlannedTransaction:
    id: int
    user_id: int
    type: str
    amount_cents: int
    category: str
    planned_on: date
    description: str = ""
    status: str = "planned"


@dataclass(frozen=True)
class Budget:
    id: int
    user_id: int
    category: str
    month: str
    planned_cents: int


@dataclass(frozen=True)
class Goal:
    id: int
    user_id: int
    name: str
    target_cents: int
    saved_cents: int
    deadline: date
