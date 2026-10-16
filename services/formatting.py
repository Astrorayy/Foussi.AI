"""Formatage des dates et pourcentages en français."""

from __future__ import annotations

from datetime import date

from services.money import NBSP

MONTHS_SHORT_FR = ("janv.", "févr.", "mars", "avr.", "mai", "juin",
                   "juil.", "août", "sept.", "oct.", "nov.", "déc.")
MONTHS_LONG_FR = ("janvier", "février", "mars", "avril", "mai", "juin",
                  "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def format_date(day: date) -> str:
    return day.strftime("%d/%m/%Y")


def format_month_short(day: date) -> str:
    return f"{MONTHS_SHORT_FR[day.month - 1]} {day.year}"


def format_month_long(day: date) -> str:
    return f"{MONTHS_LONG_FR[day.month - 1].capitalize()} {day.year}"


def format_percent(value: float | None, *, decimals: int = 0, signed: bool = False) -> str:
    if value is None:
        return "—"
    text = f"{value:+.{decimals}f}" if signed else f"{value:.{decimals}f}"
    return text.replace(".", ",") + NBSP + "%"
