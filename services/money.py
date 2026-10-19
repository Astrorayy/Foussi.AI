"""Montants en dirhams (MAD).

Les montants sont stockés et calculés en centimes (entiers) pour éviter les
erreurs d'arrondi des nombres flottants. Les calculs intermédiaires utilisent Decimal.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from services.currency import active_currency

CURRENCY = "MAD"  # devise de référence du stockage
CENTS_PER_UNIT = 100
THIN_SPACE = "\u202f"
NBSP = "\u00a0"
_CENT = Decimal("0.01")


class MoneyError(ValueError):
    """Montant saisi invalide. Le message est destiné à l'utilisateur."""


def parse_amount(value: object) -> int:
    """Convertit une saisie (« 1 250,5 », « 300 ») en centimes."""
    if value is None or isinstance(value, bool):
        raise MoneyError("Veuillez saisir un montant.")
    text = str(value).strip()
    for separator in (" ", NBSP, THIN_SPACE):
        text = text.replace(separator, "")
    text = text.replace(",", ".")
    if not text:
        raise MoneyError("Veuillez saisir un montant.")
    try:
        amount = Decimal(text)
        if not amount.is_finite():
            raise InvalidOperation
        if amount != amount.quantize(_CENT):
            raise MoneyError("Le montant ne peut pas comporter plus de deux décimales.")
    except InvalidOperation as exc:
        raise MoneyError("Le montant doit être un nombre, par exemple 250 ou 1250,50.") from exc
    return int((amount * CENTS_PER_UNIT).to_integral_value(rounding=ROUND_HALF_UP))


def require_positive(cents: int) -> int:
    if cents <= 0:
        raise MoneyError("Le montant doit être supérieur à 0 MAD.")
    return cents


def format_mad(cents: int, *, sign: bool = False, decimals: bool = True, currency: str | None = None) -> str:
    """Formate des centimes dans la devise active, par exemple « 1 234,50 MAD »."""
    cents = int(cents)
    absolute = abs(cents)
    if decimals:
        units, remainder = divmod(absolute, CENTS_PER_UNIT)
        number = f"{units:,}".replace(",", THIN_SPACE) + f",{remainder:02d}"
    else:
        units = (absolute + CENTS_PER_UNIT // 2) // CENTS_PER_UNIT
        number = f"{units:,}".replace(",", THIN_SPACE)
    if cents < 0:
        prefix = "−"
    elif sign and cents > 0:
        prefix = "+"
    else:
        prefix = ""
    label = currency or active_currency()
    return f"{prefix}{number}{NBSP}{label}"


# Nom explicite pour le nouveau code ; format_mad reste l'alias historique.
format_amount = format_mad


def to_decimal_string(cents: int) -> str:
    """Représentation exacte pour les exports, par exemple « 1234.50 »."""
    return str(Decimal(int(cents)).scaleb(-2).quantize(_CENT))
