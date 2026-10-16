"""Vue d'ensemble : indicateurs, alertes, recommandations et graphiques principaux."""

from __future__ import annotations

from datetime import date

import streamlit as st

from components import charts
from components.metric_cards import NEGATIVE, NEUTRAL, POSITIVE, metric_card, variation_hint
from components.session import require_user
from components.transaction_form import transaction_form
from components.widgets import (
    alert_block,
    demo_notice,
    empty_state,
    greeting,
    page_header,
    period_selector,
    section_title,
)
from database import repositories as repo
from services import analytics
from services import finance_engine as fe
from services import forecasting as fc
from services.categories import BUSINESS, profile_label
from services.formatting import format_date
from services.money import format_mad

user = require_user()
today = date.today()
is_business = user.profile == BUSINESS

page_header(greeting(user.name), f"Profil {profile_label(user.profile)} · votre situation financière en un coup d'œil")
if user.is_demo:
    demo_notice()

controls, action = st.columns([4, 1])
with controls:
    period = period_selector(today)
with action:
    st.write("")
    with st.popover("＋ Transaction", width="stretch"):
        transaction_form(user, key="dashboard")

transactions = repo.list_transactions(user.id)
planned = repo.list_planned(user.id)
if not transactions and not planned:
    empty_state(
        "Bienvenue sur SmartBudget AI",
        "Ajoutez votre première transaction avec le bouton « ＋ Transaction ». "
        "Vos indicateurs, graphiques et alertes apparaîtront ici.",
    )
    st.stop()

previous = fe.previous_period(period)
now = fe.totals(transactions, period)
before = fe.totals(transactions, previous)
balance = fe.current_balance(transactions, today)
forecast = fc.forecast_balance(transactions, planned, today, 30)
reference = "la période précédente"

income_hint, income_tone = variation_hint(
    fe.variation_pct(now.income_cents, before.income_cents), good_when_up=True, reference=reference
)
expense_hint, expense_tone = variation_hint(
    fe.variation_pct(now.expense_cents, before.expense_cents), good_when_up=False, reference=reference
)
forecast_tone = POSITIVE if forecast.end_balance_cents >= balance else NEGATIVE

cards = st.columns(4)
with cards[0]:
    metric_card(
        "Encaissements" if is_business else "Revenus",
        format_mad(now.income_cents),
        income_hint,
        income_tone,
    )
with cards[1]:
    metric_card(
        "Charges d'exploitation" if is_business else "Dépenses",
        format_mad(now.expense_cents),
        expense_hint,
        expense_tone,
    )
with cards[2]:
    metric_card(
        "Trésorerie actuelle" if is_business else "Solde actuel",
        format_mad(balance),
        f"Au {format_date(today)}",
        NEUTRAL,
    )
with cards[3]:
    metric_card(
        "Trésorerie prévue (30 j)" if is_business else "Solde prévisionnel (30 j)",
        format_mad(forecast.end_balance_cents),
        "Estimation, voir Prévisions",
        forecast_tone,
    )

st.write("")
left, right = st.columns([2, 3])
categories = fe.totals_by_category(transactions, fe.EXPENSE, period)
with left:
    section_title("Où va votre argent", f"Dépenses par catégorie · {period.days} jour(s)")
    if categories:
        st.plotly_chart(charts.expense_donut(categories, now.expense_cents), width="stretch", config=charts.CHART_CONFIG)
    else:
        empty_state("Aucune dépense", "Les dépenses de cette période apparaîtront ici.")
with right:
    section_title("Revenus et dépenses", "Évolution mensuelle sur les 6 derniers mois au plus")
    trend_start = min(period.start, fe.shift_months(period.end, -5))
    months = fe.monthly_totals(transactions, fe.Period(trend_start, period.end))
    if any(m.income_cents or m.expense_cents for m in months):
        st.plotly_chart(charts.income_expense_trend(months), width="stretch", config=charts.CHART_CONFIG)
    else:
        empty_state("Pas encore de tendance", "Enregistrez des opérations sur plusieurs mois pour voir l'évolution.")

month_key = fe.month_key(today)
budget_statuses = fe.budget_statuses(
    repo.list_budgets(user.id, month_key), transactions, fe.month_period(today)
)
goals = [fe.goal_progress(goal, today) for goal in repo.list_goals(user.id)]
alerts = analytics.build_alerts(
    user.profile,
    forecast,
    budget_statuses,
    goals,
    fe.variation_pct(now.expense_cents, before.expense_cents),
)
recommendations = analytics.build_recommendations(user.profile, now, categories, goals, forecast)

section_title("Synthèse", "Faits, estimations et recommandations")
synth_left, synth_right = st.columns(2)
with synth_left:
    alert_block(alerts)
with synth_right:
    with st.container(border=True):
        st.markdown("**Recommandations**")
        for item in recommendations:
            st.markdown(f"- {item}")
        st.caption("Les estimations sont indicatives et ne constituent pas une garantie.")
