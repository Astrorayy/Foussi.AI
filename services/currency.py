"""Devise d'affichage active pour la session courante.

Les montants restent stockés en centimes. La devise est un libellé d'affichage :
aucune conversion de change n'est effectuée dans le prototype.
Le ContextVar isole chaque session Streamlit (exécutée dans son propre thread).
"""

from __future__ import annotations

from contextvars import ContextVar

SUPPORTED_CURRENCIES = ("MAD", "EUR", "USD", "GBP")
DEFAULT_CURRENCY = "MAD"

_active_currency: ContextVar[str] = ContextVar("smartbudget_currency", default=DEFAULT_CURRENCY)


def set_active_currency(code: str | None) -> str:
    normalized = (code or DEFAULT_CURRENCY).upper()
    if normalized not in SUPPORTED_CURRENCIES:
        normalized = DEFAULT_CURRENCY
    _active_currency.set(normalized)
    return normalized


def active_currency() -> str:
    return _active_currency.get()
