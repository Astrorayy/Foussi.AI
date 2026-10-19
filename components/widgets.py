"""Éléments d'interface partagés : période, en-têtes, états vides, alertes.

Les fonctions conservent leurs noms historiques et délèguent au design system
(`components.layout`) pour rester compatibles avec les pages existantes.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import streamlit as st

from components import layout
from services.analytics import Alert
from services.finance_engine import Period, month_period, shift_months
from services.formatting import format_date

PERIOD_KEY = "sb_period"
CUSTOM_PERIOD = "Personnalisée"
PERIOD_OPTIONS = [
    "Ce mois", "Aujourd'hui", "Cette semaine", "Mois précédent", "30 derniers jours",
    "3 derniers mois", "Cette année", CUSTOM_PERIOD,
]


def resolve_period(
    choice: str, today: date, custom_start: date | None = None, custom_end: date | None = None
) -> Period:
    if choice == "Aujourd'hui":
        return Period(today, today)
    if choice == "Mois précédent":
        return month_period(shift_months(today, -1))
    if choice == "30 derniers jours":
        return Period(today - timedelta(days=29), today)
    if choice == "3 derniers mois":
        return Period(shift_months(today, -2), today)
    if choice == "Cette semaine":
        return Period(today - timedelta(days=today.weekday()), today)
    if choice == "Cette année":
        return Period(today.replace(month=1, day=1), today)
    if choice == CUSTOM_PERIOD and custom_start and custom_end:
        return Period(min(custom_start, custom_end), max(custom_start, custom_end))
    return Period(today.replace(day=1), today)


def period_label(period: Period) -> str:
    if period.start == period.end:
        return format_date(period.start)
    return f"Du {format_date(period.start)} au {format_date(period.end)}"


def period_selector(today: date | None = None, key: str = PERIOD_KEY) -> Period:
    today = today or date.today()
    col_choice, col_start, col_end = st.columns([2, 2, 2], vertical_alignment="bottom")
    choice = col_choice.selectbox("Période", PERIOD_OPTIONS, key=key)
    if choice == CUSTOM_PERIOD:
        start = col_start.date_input(
            "Du", value=today.replace(day=1), max_value=today, format="DD/MM/YYYY",
            key=f"{key}_start",
        )
        end = col_end.date_input(
            "Au", value=today, max_value=today, format="DD/MM/YYYY", key=f"{key}_end"
        )
        return resolve_period(choice, today, start, end)
    period = resolve_period(choice, today)
    col_start.markdown(
        f'<div class="sb-muted" style="padding-bottom:.55rem">Du {format_date(period.start)} '
        f"au {format_date(period.end)}</div>",
        unsafe_allow_html=True,
    )
    return period


def greeting(name: str, now: datetime | None = None) -> str:
    hour = (now or datetime.now()).hour
    salutation = "Bonjour" if hour < 18 else "Bonsoir"
    first_name = name.split()[0] if name.strip() else ""
    return f"{salutation}, {first_name}" if first_name else salutation


def page_header(title: str, subtitle: str | None = None) -> None:
    layout.page_head(title, subtitle)


def section_title(title: str, subtitle: str | None = None) -> None:
    layout.section(title, subtitle)


def empty_state(title: str, text: str) -> None:
    layout.empty_state(title, text, "info")


def alert_block(alerts: list[Alert]) -> None:
    for alert in alerts:
        layout.notice(alert.level, alert.title, alert.message)


def demo_notice() -> None:
    layout.notice(
        "info",
        "Données de démonstration",
        "Ces opérations sont fictives. Créez un compte personnel pour suivre vos propres finances.",
    )
