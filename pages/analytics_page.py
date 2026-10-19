"""Analyses financières : tendances, comparaisons et prévision simple.

Tous les graphiques sont calculés à partir des opérations enregistrées.
"""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from components import charts, layout
from components.session import require_user
from components.theme import resolve_theme
from components.widgets import demo_notice, period_label, period_selector
from database import repositories as repo
from services import finance_engine as fe
from services import forecasting as fc
from services.categories import profile_label
from services.formatting import format_date, format_percent
from services.money import format_mad

user = require_user()
theme = resolve_theme(user)
today = date.today()

layout.section("Analyses", "Tendances, répartition, épargne et comparaison de périodes.")
if user.is_demo:
    demo_notice()

control_col, help_col = st.columns([4, 1], vertical_alignment="bottom")
with control_col:
    period = period_selector(today)
with help_col:
    layout.help_popover(
        "Analyses",
        "La période choisie s'applique aux cartes, à la répartition et aux tendances. "
        "Les courbes mensuelles couvrent toujours les douze derniers mois pour donner du recul.\n\n"
        "La comparaison met en regard la période sélectionnée et la précédente de même durée. "
        "La prévision simple reprend le moteur de la page Prévisions avec un horizon de 30 jours.",
    )

transactions = repo.list_transactions(user.id)
if not transactions:
    layout.empty_state(
        "Aucune donnée à analyser",
        "Enregistrez des opérations pour voir apparaître tendances, répartition et comparaisons.",
        "chart",
    )
    st.stop()

previous = fe.previous_period(period)
now = fe.totals(transactions, period)
before = fe.totals(transactions, previous)
costs = fe.totals_by_category(transactions, fe.EXPENSE, period)
daily_average = now.expense_cents // max(1, period.days)
savings_rate = now.savings_rate

layout.kpi_grid([
    {
        "label": "Revenus", "value": format_mad(now.income_cents), "hint": period_label(period),
        "tone": "positive" if now.income_cents >= before.income_cents else "negative", "icon": "arrow-up",
    },
    {
        "label": "Dépenses", "value": format_mad(now.expense_cents), "hint": period_label(period),
        "tone": "negative" if now.expense_cents > before.expense_cents else "positive", "icon": "arrow-down",
    },
    {
        "label": "Taux d'épargne",
        "value": format_percent(savings_rate) if savings_rate is not None else "—",
        "hint": "Épargne divisée par les revenus",
        "tone": "positive" if savings_rate is not None and savings_rate >= 10 else "warning",
        "icon": "coins",
    },
    {
        "label": "Dépense moyenne par jour", "value": format_mad(daily_average),
        "hint": f"Sur {period.days} jour(s)", "icon": "chart",
    },
])

layout.section("Revenus et dépenses par mois", "Douze derniers mois")
trend_start = fe.shift_months(today.replace(day=1), -11)
months = fe.monthly_totals(transactions, fe.Period(trend_start, today))
if any(month.income_cents or month.expense_cents for month in months):
    st.plotly_chart(
        charts.income_expense_trend(months, theme), width="stretch", config=charts.CHART_CONFIG
    )
else:
    layout.empty_state("Pas encore d'historique", "Les totaux mensuels apparaîtront ici.", "trend")

left, right = st.columns(2)
with left:
    layout.section("Répartition des dépenses", period_label(period))
    if costs:
        st.plotly_chart(
            charts.expense_donut(costs, now.expense_cents, theme),
            width="stretch", config=charts.CHART_CONFIG,
        )
    else:
        layout.empty_state("Aucune dépense", "Aucune dépense enregistrée sur cette période.", "chart")
with right:
    layout.section("Évolution de l'épargne", "Épargne cumulée, mois par mois")
    st.plotly_chart(
        charts.savings_evolution(months, theme), width="stretch", config=charts.CHART_CONFIG
    )

layout.section(
    "Comparaison des périodes",
    f"{period_label(period)} contre {period_label(previous)}",
)
changes = fe.category_changes(transactions, period, previous)
if any(change.current_cents or change.previous_cents for change in changes):
    st.plotly_chart(
        charts.category_comparison(changes, theme), width="stretch", config=charts.CHART_CONFIG
    )
    increase = max(changes, key=lambda change: change.delta_cents)
    decrease = min(changes, key=lambda change: change.delta_cents)
    facts = []
    if increase.delta_cents > 0:
        facts.append(
            f"La plus forte hausse concerne « {increase.category} » "
            f"({format_mad(increase.delta_cents, sign=True)})."
        )
    if decrease.delta_cents < 0:
        facts.append(
            f"La plus forte baisse concerne « {decrease.category} » "
            f"({format_mad(decrease.delta_cents, sign=True)})."
        )
    if facts:
        layout.notice("info", "Faits marquants", " ".join(facts))
else:
    layout.empty_state(
        "Pas de comparaison", "Aucune dépense suffisante sur l'une des deux périodes.", "chart"
    )

layout.section("Tendance des dépenses", "Dépenses quotidiennes et moyenne glissante sur 7 jours")
daily_points = []
day = period.start
expenses_by_day: dict[date, int] = {}
for transaction in transactions:
    if transaction.type == fe.EXPENSE and period.contains(transaction.occurred_on):
        expenses_by_day[transaction.occurred_on] = (
            expenses_by_day.get(transaction.occurred_on, 0) + transaction.amount_cents
        )
while day <= period.end:
    daily_points.append((day, expenses_by_day.get(day, 0)))
    day += timedelta(days=1)
if any(value for _, value in daily_points):
    st.plotly_chart(
        charts.spending_trend(daily_points, theme), width="stretch", config=charts.CHART_CONFIG
    )
else:
    layout.empty_state("Aucune dépense sur la période", "La tendance apparaîtra dès la première dépense.", "trend")

layout.section("Prévision financière simple", "Horizon de 30 jours, à partir du moteur de prévisions")
pending = repo.list_planned(user.id)
forecast = fc.forecast_balance(transactions, pending, today, 30)
layout.kpi_grid([
    {"label": "Solde actuel", "value": format_mad(forecast.current_balance_cents), "hint": f"Au {format_date(today)}", "icon": "wallet"},
    {
        "label": "Solde estimé à 30 jours", "value": format_mad(forecast.end_balance_cents),
        "hint": f"Fiabilité : {fc.CONFIDENCE_LABELS[forecast.confidence]}",
        "tone": "positive" if forecast.end_balance_cents >= forecast.current_balance_cents else "negative",
        "icon": "trend",
    },
    {
        "label": "Point le plus bas", "value": format_mad(forecast.min_balance_cents),
        "hint": f"Le {format_date(forecast.min_balance_date)}",
        "tone": "negative" if forecast.min_balance_cents < 0 else "neutral", "icon": "alert",
    },
])
st.plotly_chart(
    charts.forecast_chart(forecast, None, theme), width="stretch", config=charts.CHART_CONFIG
)
with st.expander("Hypothèses de cette prévision", expanded=False):
    for item in forecast.assumptions:
        st.markdown(f"- {item}")
    st.caption(
        f"Profil {profile_label(user.profile)} · projections indicatives, sans garantie de résultat."
    )
