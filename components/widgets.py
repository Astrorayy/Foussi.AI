"""Éléments d'interface réutilisables : en-têtes, sélecteur de période, états vides, alertes."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from html import escape

import streamlit as st

from services.analytics import Alert
from services.finance_engine import Period, month_period, shift_months
from services.formatting import format_date

PERIOD_KEY = "sb_period"
CUSTOM_PERIOD = "Personnalisée"
PERIOD_OPTIONS = ["Ce mois", "Mois précédent", "30 derniers jours", "3 derniers mois", CUSTOM_PERIOD]


def resolve_period(
    choice: str, today: date, custom_start: date | None = None, custom_end: date | None = None
) -> Period:
    if choice == "Mois précédent":
        return month_period(shift_months(today, -1))
    if choice == "30 derniers jours":
        return Period(today - timedelta(days=29), today)
    if choice == "3 derniers mois":
        return Period(shift_months(today, -2), today)
    if choice == CUSTOM_PERIOD and custom_start and custom_end:
        return Period(min(custom_start, custom_end), max(custom_start, custom_end))
    return Period(today.replace(day=1), today)


def period_selector(today: date | None = None) -> Period:
    today = today or date.today()
    col_choice, col_start, col_end = st.columns([2, 2, 2])
    choice = col_choice.selectbox("Période", PERIOD_OPTIONS, key=PERIOD_KEY)
    if choice == CUSTOM_PERIOD:
        start = col_start.date_input(
            "Du", value=today.replace(day=1), max_value=today, format="DD/MM/YYYY", key="sb_period_start"
        )
        end = col_end.date_input(
            "Au", value=today, max_value=today, format="DD/MM/YYYY", key="sb_period_end"
        )
        return resolve_period(choice, today, start, end)
    period = resolve_period(choice, today)
    col_start.markdown(
        f'<div class="sb-muted" style="padding-top:2rem">Du {format_date(period.start)} '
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
    subtitle_html = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="sb-header"><h1>{escape(title)}</h1>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def section_title(title: str, subtitle: str | None = None) -> None:
    subtitle_html = f"<p>{escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="sb-section"><h3>{escape(title)}</h3>{subtitle_html}</div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, text: str) -> None:
    st.markdown(
        f'<div class="sb-empty"><strong>{escape(title)}</strong>{escape(text)}</div>',
        unsafe_allow_html=True,
    )


def alert_block(alerts: list[Alert]) -> None:
    for alert in alerts:
        st.markdown(
            f'<div class="sb-alert {alert.level}"><strong>{escape(alert.title)}</strong>'
            f"{escape(alert.message)}</div>",
            unsafe_allow_html=True,
        )


def demo_notice() -> None:
    st.markdown(
        '<div class="sb-alert info"><strong>Données de démonstration</strong>'
        "Ces opérations sont fictives. Créez un compte personnel pour suivre vos propres finances.</div>",
        unsafe_allow_html=True,
    )
