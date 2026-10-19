"""Thèmes par profil, préférences persistées et devise d'affichage."""

from __future__ import annotations

import pytest

from database import repositories as repo
from services.currency import active_currency, set_active_currency
from services.money import format_mad
from services.preferences import PreferencesError, validate_preferences
from services.theme import (
    PROFILE_SEEDS, ThemeError, build_theme, contrast_ratio, is_valid_hex, normalize_hex,
)


@pytest.mark.parametrize(
    "profile, primary, secondary, tint",
    [
        ("student", "#2563EB", "#06B6D4", "#E0F2FE"),
        ("individual", "#15803D", "#0F766E", "#DCFCE7"),
        ("business", "#7C3AED", "#475569", "#EDE9FE"),
    ],
)
def test_profile_palettes_match_specification(profile, primary, secondary, tint):
    theme = build_theme(profile, "light", "profile")
    assert (theme.primary, theme.secondary, theme.tint) == (primary, secondary, tint)
    assert PROFILE_SEEDS[profile] == (primary, secondary, tint)


def test_dark_mode_changes_surfaces_but_keeps_profile_color():
    light = build_theme("business", "light")
    dark = build_theme("business", "dark")
    assert dark.primary == light.primary
    assert dark.bg != light.bg and dark.text != light.text
    assert dark.is_dark and not light.is_dark


def test_functional_colors_are_shared_across_profiles():
    for mode in ("light", "dark"):
        colors = {(build_theme(p, mode).danger, build_theme(p, mode).success, build_theme(p, mode).warning)
                  for p in PROFILE_SEEDS}
        assert len(colors) == 1


def test_custom_primary_color_overrides_palette_and_stays_readable():
    theme = build_theme("student", "light", "profile", "#facc15")
    assert theme.primary == "#FACC15"
    assert contrast_ratio(theme.primary, theme.on_primary) >= 3


def test_preset_and_invalid_values():
    assert build_theme("student", "light", "ocean").primary == "#0E7490"
    with pytest.raises(ThemeError):
        build_theme("student", "violet")
    with pytest.raises(ThemeError):
        build_theme("student", "light", "inconnu")
    assert build_theme("student", "light", "profile", "pas-une-couleur").primary == "#2563EB"
    assert is_valid_hex("#A1b2C3") and not is_valid_hex("A1B2C3")
    with pytest.raises(ThemeError):
        normalize_hex("#12345")


def test_validate_preferences_rejects_bad_input():
    assert validate_preferences(primary_color="#abcdef") == {"primary_color": "#ABCDEF"}
    assert validate_preferences(primary_color="") == {"primary_color": ""}
    for kwargs in ({"theme_mode": "auto"}, {"currency": "JPY"}, {"budget_alert_pct": 10},
                   {"expense_alert_pct": 150}, {"ai_style": "bavard"}, {"primary_color": "rouge"}):
        with pytest.raises(PreferencesError):
            validate_preferences(**kwargs)


def test_preferences_are_persisted_restored_and_isolated(db):
    alice = repo.create_user("alice@test.ma", "Alice", "student", "x")
    bob = repo.create_user("bob@test.ma", "Bob", "business", "x")
    assert repo.get_preferences(alice.id).onboarding_done is False
    repo.save_preferences(alice.id, validate_preferences(
        theme_mode="dark", theme_preset="forest", primary_color="#112233", currency="EUR",
        budget_alert_pct=70, ai_style="concise",
    ))
    restored = repo.get_preferences(alice.id)
    assert (restored.theme_mode, restored.theme_preset, restored.primary_color) == ("dark", "forest", "#112233")
    assert (restored.currency, restored.budget_alert_pct, restored.ai_style) == ("EUR", 70, "concise")
    other = repo.get_preferences(bob.id)
    assert (other.theme_mode, other.currency) == ("light", "MAD")


def test_save_preferences_ignores_unknown_columns(db):
    user = repo.create_user("c@test.ma", "C", "student", "x")
    prefs = repo.save_preferences(user.id, {"theme_mode": "dark", "user_id": 999, "onboarding_done": 1})
    assert prefs.user_id == user.id and prefs.theme_mode == "dark" and prefs.onboarding_done is False


def test_onboarding_completion_and_demo_accounts(db):
    user = repo.create_user("d@test.ma", "D", "student", "x")
    repo.complete_onboarding(user.id)
    assert repo.get_preferences(user.id).onboarding_done is True
    demo = repo.create_user("demo@test.ma", "Demo", "student", None, is_demo=True)
    assert repo.get_preferences(demo.id).onboarding_done is True


def test_theme_changes_never_touch_financial_data(db, today):
    user = repo.create_user("e@test.ma", "E", "student", "x")
    repo.add_transaction(user.id, "expense", 12_345, "Alimentation", today)
    before = repo.summarize_transactions(user.id)
    repo.save_preferences(user.id, validate_preferences(theme_mode="dark", primary_color="#000000"))
    assert repo.summarize_transactions(user.id) == before


def test_currency_is_a_display_label_without_conversion():
    try:
        assert format_mad(123_456).endswith("MAD")
        set_active_currency("EUR")
        assert active_currency() == "EUR"
        assert format_mad(123_456).startswith("1\u202f234,56") and format_mad(123_456).endswith("EUR")
        set_active_currency("XYZ")
        assert active_currency() == "MAD"
    finally:
        set_active_currency("MAD")
