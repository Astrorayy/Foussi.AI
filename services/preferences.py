"""Préférences utilisateur : thème, devise, alertes, assistant, onboarding."""

from __future__ import annotations

from dataclasses import dataclass, replace

from services.theme import (
    CURRENCIES,
    MODES,
    PRESETS,
    ThemeError,
    is_valid_hex,
    normalize_hex,
    validate_currency,
    validate_mode,
    validate_preset,
)

AI_STYLES = ("concise", "balanced", "detailed")
AI_STYLE_LABELS = {
    "concise": "Concis — l'essentiel en quelques lignes",
    "balanced": "Équilibré — explications et actions",
    "detailed": "Détaillé — analyse complète",
}


class PreferencesError(ValueError):
    """Préférence invalide, message destiné à l'utilisateur."""


@dataclass(frozen=True)
class Preferences:
    user_id: int
    theme_mode: str = "light"
    theme_preset: str = "profile"
    primary_color: str = ""
    currency: str = "MAD"
    onboarding_done: bool = False
    budget_alert_pct: int = 80
    expense_alert_pct: int = 20
    ai_style: str = "balanced"

    def with_changes(self, **changes) -> "Preferences":
        return replace(self, **changes)


def validate_preferences(
    *,
    theme_mode: str | None = None,
    theme_preset: str | None = None,
    primary_color: str | None = None,
    currency: str | None = None,
    budget_alert_pct: int | None = None,
    expense_alert_pct: int | None = None,
    ai_style: str | None = None,
) -> dict:
    """Valide et normalise les champs fournis. Lève PreferencesError si invalide."""
    values: dict = {}
    try:
        if theme_mode is not None:
            values["theme_mode"] = validate_mode(theme_mode)
        if theme_preset is not None:
            values["theme_preset"] = validate_preset(theme_preset)
        if primary_color is not None:
            color = primary_color.strip()
            if color and not is_valid_hex(color):
                raise ThemeError("Couleur invalide : utilisez un code hexadécimal du type #2563EB.")
            values["primary_color"] = normalize_hex(color) if color else ""
        if currency is not None:
            values["currency"] = validate_currency(currency)
    except ThemeError as exc:
        raise PreferencesError(str(exc)) from exc

    if budget_alert_pct is not None:
        pct = int(budget_alert_pct)
        if not 30 <= pct <= 100:
            raise PreferencesError("Le seuil d'alerte budget doit être compris entre 30 % et 100 %.")
        values["budget_alert_pct"] = pct
    if expense_alert_pct is not None:
        pct = int(expense_alert_pct)
        if not 0 <= pct <= 100:
            raise PreferencesError("Le seuil d'alerte des dépenses doit être compris entre 0 % et 100 %.")
        values["expense_alert_pct"] = pct
    if ai_style is not None:
        if ai_style not in AI_STYLES:
            raise PreferencesError("Style de réponse de l'assistant inconnu.")
        values["ai_style"] = ai_style
    return values


def default_preferences(user_id: int) -> Preferences:
    return Preferences(user_id=user_id)


# Ré-exports pratiques pour les pages.
__all__ = [
    "AI_STYLES", "AI_STYLE_LABELS", "CURRENCIES", "MODES", "PRESETS",
    "Preferences", "PreferencesError", "default_preferences", "validate_preferences",
]
