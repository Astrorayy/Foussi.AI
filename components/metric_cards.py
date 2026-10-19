"""Cartes d'indicateurs (compatibilité) : délègue au design system."""

from __future__ import annotations

import streamlit as st

from components.layout import kpi_grid
from services.formatting import format_percent

NEUTRAL = "neutral"
POSITIVE = "positive"
NEGATIVE = "negative"


def metric_card(label: str, value: str, hint: str | None = None, tone: str = NEUTRAL) -> None:
    kpi_grid([{"label": label, "value": value, "hint": hint, "tone": tone, "icon": "wallet"}])


def variation_hint(
    variation: float | None, *, good_when_up: bool, reference: str
) -> tuple[str, str]:
    """Texte et couleur de comparaison avec la période précédente."""
    if variation is None:
        return f"Pas de comparaison avec {reference}", NEUTRAL
    if abs(variation) < 0.5:
        return f"Stable par rapport à {reference}", NEUTRAL
    improved = (variation > 0) == good_when_up
    return f"{format_percent(variation, signed=True)} par rapport à {reference}", (
        POSITIVE if improved else NEGATIVE
    )
