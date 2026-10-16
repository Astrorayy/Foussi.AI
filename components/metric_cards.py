"""Cartes d'indicateurs principaux."""

from __future__ import annotations

from html import escape

import streamlit as st

from services.formatting import format_percent

NEUTRAL = "neutral"
POSITIVE = "positive"
NEGATIVE = "negative"


def metric_card(label: str, value: str, hint: str | None = None, tone: str = NEUTRAL) -> None:
    hint_html = f'<div class="sb-hint {tone}">{escape(hint)}</div>' if hint else ""
    st.markdown(
        f'<div class="sb-card"><div class="sb-label">{escape(label)}</div>'
        f'<div class="sb-value">{escape(value)}</div>{hint_html}</div>',
        unsafe_allow_html=True,
    )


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
