"""Système de thèmes : palettes par profil, presets, mode clair/sombre.

Module pur (sans Streamlit ni base de données) : il transforme des préférences
en une palette de couleurs utilisable par le CSS et les graphiques.
Le thème ne touche jamais aux calculs financiers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

PROFILE_LABELS: Final = {
    "student": "Étudiant",
    "individual": "Particulier",
    "business": "Entreprise",
}

# Palettes imposées pour chaque profil : (principale, secondaire, fond clair)
PROFILE_SEEDS: Final[dict[str, tuple[str, str, str]]] = {
    "student": ("#2563EB", "#06B6D4", "#E0F2FE"),
    "individual": ("#15803D", "#0F766E", "#DCFCE7"),
    "business": ("#7C3AED", "#475569", "#EDE9FE"),
}

# Autres thèmes proposés dans les paramètres.
PRESETS: Final[dict[str, tuple[str, str, str]]] = {
    "profile": ("#2563EB", "#06B6D4", "#E0F2FE"),
    "ocean": ("#0E7490", "#0891B2", "#CFFAFE"),
    "forest": ("#166534", "#4D7C0F", "#DCFCE7"),
    "sunset": ("#B45309", "#EA580C", "#FFEDD5"),
    "berry": ("#9D174D", "#DB2777", "#FCE7F3"),
    "slate": ("#334155", "#0EA5E9", "#E2E8F0"),
}

PRESET_LABELS: Final[dict[str, str]] = {
    "profile": "Couleurs du profil",
    "ocean": "Océan",
    "forest": "Forêt",
    "sunset": "Ambre",
    "berry": "Prune",
    "slate": "Ardoise",
}

MODES: Final = ("light", "dark")
MODE_LABELS: Final = {"light": "Clair", "dark": "Sombre"}
CURRENCIES: Final = ("MAD", "EUR", "USD", "GBP")
CURRENCY_LABELS: Final = {
    "MAD": "Dirham marocain (MAD)",
    "EUR": "Euro (EUR)",
    "USD": "Dollar américain (USD)",
    "GBP": "Livre sterling (GBP)",
}

DARK_BG = "#0B1220"
DARK_SURFACE = "#111A2B"
LIGHT_BG = "#F4F6FA"
LIGHT_SURFACE = "#FFFFFF"


class ThemeError(ValueError):
    """Préférence de thème invalide."""


@dataclass(frozen=True)
class Theme:
    mode: str
    preset: str
    primary: str
    secondary: str
    tint: str
    on_primary: str
    bg: str
    surface: str
    surface_alt: str
    border: str
    text: str
    muted: str
    success: str
    danger: str
    warning: str
    grid: str
    sidebar_bg: str
    shadow: str
    chart_sequence: tuple[str, ...]
    accent_text: str = ""

    @property
    def accent(self) -> str:
        """Couleur d'accent pour du texte : éclaircie en mode sombre pour rester lisible."""
        return self.accent_text or self.primary

    @property
    def is_dark(self) -> bool:
        return self.mode == "dark"

    def css_variables(self) -> str:
        pairs = {
            "--sb-primary": self.primary,
            "--sb-secondary": self.secondary,
            "--sb-tint": self.tint,
            "--sb-on-primary": self.on_primary,
            "--sb-bg": self.bg,
            "--sb-surface": self.surface,
            "--sb-surface-alt": self.surface_alt,
            "--sb-border": self.border,
            "--sb-text": self.text,
            "--sb-muted": self.muted,
            "--sb-success": self.success,
            "--sb-danger": self.danger,
            "--sb-warning": self.warning,
            "--sb-grid": self.grid,
            "--sb-sidebar": self.sidebar_bg,
            "--sb-shadow": self.shadow,
            "--sb-accent": self.accent,
        }
        return "".join(f"{key}:{value};" for key, value in pairs.items())


# --- Couleurs -------------------------------------------------------------

def is_valid_hex(value: str | None) -> bool:
    return bool(value and HEX_RE.match(value.strip()))


def normalize_hex(value: str) -> str:
    if not is_valid_hex(value):
        raise ThemeError("Couleur invalide : utilisez un code hexadécimal du type #2563EB.")
    return value.strip().upper()


def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _hex(rgb: tuple[int, int, int]) -> str:
    r, g, b = (max(0, min(255, round(channel))) for channel in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def mix(color_a: str, color_b: str, weight: float) -> str:
    """Mélange color_a vers color_b. weight=0 → a, weight=1 → b."""
    weight = max(0.0, min(1.0, weight))
    a, b = _rgb(color_a), _rgb(color_b)
    return _hex(tuple(a[i] + (b[i] - a[i]) * weight for i in range(3)))


def relative_luminance(hex_color: str) -> float:
    channels = []
    for value in _rgb(hex_color):
        c = value / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(color_a: str, color_b: str) -> float:
    la, lb = relative_luminance(color_a), relative_luminance(color_b)
    lighter, darker = max(la, lb), min(la, lb)
    return (lighter + 0.05) / (darker + 0.05)


def readable_text(background: str) -> str:
    """Choisit un texte lisible (blanc ou bleu nuit) sur un fond donné."""
    return "#FFFFFF" if contrast_ratio(background, "#FFFFFF") >= contrast_ratio(background, "#0B1220") else "#0B1220"


def validate_mode(mode: str) -> str:
    if mode not in MODES:
        raise ThemeError("Mode d'affichage invalide.")
    return mode


def validate_preset(preset: str) -> str:
    if preset not in PRESETS:
        raise ThemeError("Thème prédéfini inconnu.")
    return preset


def validate_currency(currency: str) -> str:
    if currency not in CURRENCIES:
        raise ThemeError("Devise non prise en charge.")
    return currency


def resolve_seed(profile: str, preset: str) -> tuple[str, str, str]:
    if preset != "profile" and preset in PRESETS:
        return PRESETS[preset]
    return PROFILE_SEEDS.get(profile, PROFILE_SEEDS["student"])


def build_theme(
    profile: str,
    mode: str = "light",
    preset: str = "profile",
    primary_color: str = "",
) -> Theme:
    """Palette finale. Une couleur personnalisée valide remplace la couleur principale."""
    mode = validate_mode(mode)
    preset = validate_preset(preset)
    primary, secondary, tint = resolve_seed(profile, preset)
    if is_valid_hex(primary_color):
        primary = normalize_hex(primary_color)
        tint = mix(primary, "#FFFFFF", 0.9)

    if mode == "light":
        bg, surface, surface_alt = LIGHT_BG, LIGHT_SURFACE, "#F9FAFB"
        border, text, muted = "#E3E8F0", "#111827", "#667085"
        grid = "#EDF0F5"
        success, danger, warning = "#067647", "#B42318", "#B54708"
        sidebar_bg = mix(primary, "#FFFFFF", 0.955)
        shadow = "0 1px 2px rgba(16,24,40,.05), 0 1px 3px rgba(16,24,40,.06)"
    else:
        bg, surface, surface_alt = DARK_BG, DARK_SURFACE, "#16213A"
        border, text, muted = "#243049", "#E6EAF2", "#94A3B8"
        grid = "#1E2A40"
        success, danger, warning = "#6CE9A6", "#FDA29B", "#FEC84B"
        sidebar_bg = "#0E1626"
        shadow = "0 1px 2px rgba(0,0,0,.4)"
        tint = mix(primary, DARK_BG, 0.82)

    on_primary = readable_text(primary)
    chart_sequence = (
        primary,
        secondary,
        mix(primary, "#FFFFFF" if mode == "light" else DARK_BG, 0.42),
        mix(secondary, "#FFFFFF" if mode == "light" else DARK_BG, 0.35),
        mix(primary, secondary, 0.5),
        "#B7791F",
        "#9CA3AF",
        mix(primary, "#000000", 0.25),
    )
    return Theme(
        mode=mode,
        preset=preset,
        primary=primary,
        secondary=secondary,
        tint=tint,
        on_primary=on_primary,
        bg=bg,
        surface=surface,
        surface_alt=surface_alt,
        border=border,
        text=text,
        muted=muted,
        success=success,
        danger=danger,
        warning=warning,
        grid=grid,
        sidebar_bg=sidebar_bg,
        shadow=shadow,
        chart_sequence=chart_sequence,
        accent_text=primary if mode == "light" else mix(primary, "#FFFFFF", 0.4),
    )
