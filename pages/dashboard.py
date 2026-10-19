"""Tableau de bord : indicateurs, graphiques, alertes, budgets et objectifs.

Tous les montants proviennent des données enregistrées de l'utilisateur ou,
lorsque c'est explicitement indiqué, d'une estimation du moteur de prévision.
"""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from components import charts, layout
from components.metric_cards import NEGATIVE, NEUTRAL, POSITIVE, variation_hint
from components.session import require_user
from components.theme import resolve_theme
from components.transaction_form import transaction_form
from components.widgets import demo_notice, greeting, period_label, period_selector
from database import repositories as repo
from services import analytics
from services import finance_engine as fe
from services import forecasting as fc
from services.categories import BUSINESS, profile_label
from services.formatting import format_date, format_percent
from services.money import format_mad

user = require_user()
theme = resolve_theme(user)
prefs = repo.get_preferences(user.id)
today = date.today()
is_business = user.profile == BUSINESS

PROFILE_ICONS = {"student": "graduation", "individual": "user", "business": "building"}

layout.hero(
    greeting(user.name),
    f"Profil {profile_label(user.profile)} · votre situation financière en un coup d'œil",
    badge=profile_label(user.profile),
    icon_name=PROFILE_ICONS.get(user.profile, "dashboard"),
)
if user.is_demo:
    demo_notice()

control_col, action_col, help_col = st.columns([4.6, 2.2, 1], vertical_alignment="bottom")
with control_col:
    period = period_selector(today)
with action_col:
    with st.popover("Nouvelle transaction", icon=":material/add:", width="stretch"):
        transaction_form(user, key="dashboard")
with help_col:
    layout.help_popover(
        "Tableau de bord",
        "Les cartes du haut résument la période sélectionnée et votre solde actuel. "
        "Le graphique en anneau montre la répartition de vos dépenses, la courbe compare "
        "revenus et dépenses sur plusieurs mois.\n\n"
        "Les alertes signalent les budgets proches de la limite, les objectifs en retard "
        "ou une hausse inhabituelle des dépenses. Elles reposent uniquement sur vos données.",
    )

transactions = repo.list_transactions(user.id)
planned = repo.list_planned(user.id)
if not transactions and not planned:
    layout.empty_state(
        "Bienvenue dans votre espace",
        "Enregistrez une première opération : vos indicateurs, graphiques et alertes apparaîtront ici.",
        "wallet",
    )
    with st.container(border=True):
        st.markdown("**Pour démarrer**")
        st.markdown(
            "1. Ajoutez un revenu ou une dépense avec le bouton « Nouvelle transaction ». "
            "Vous pourrez préciser le compte, le mode de paiement et des tags.\n"
            "2. Créez un budget mensuel par catégorie pour suivre vos limites.\n"
            "3. Fixez un objectif d'épargne pour visualiser votre progression."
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

layout.kpi_grid([
    {
        "label": "Encaissements (période)" if is_business else "Revenus (période)",
        "value": format_mad(now.income_cents),
        "hint": income_hint, "tone": income_tone, "icon": "arrow-up",
    },
    {
        "label": "Charges (période)" if is_business else "Dépenses (période)",
        "value": format_mad(now.expense_cents),
        "hint": expense_hint, "tone": expense_tone, "icon": "arrow-down",
    },
    {
        "label": "Trésorerie actuelle" if is_business else "Solde actuel",
        "value": format_mad(balance),
        "hint": f"Au {format_date(today)}", "tone": "positive" if balance >= 0 else "negative",
        "icon": "wallet",
    },
    {
        "label": "Trésorerie prévue (30 j)" if is_business else "Solde prévisionnel (30 j)",
        "value": format_mad(forecast.end_balance_cents),
        "hint": "Estimation — voir Prévisions",
        "tone": forecast_tone, "icon": "trend",
    },
])

month_key = fe.month_key(today)
budget_statuses = fe.budget_statuses(
    repo.list_budgets(user.id, month_key), transactions, fe.month_period(today),
    warning_pct=prefs.budget_alert_pct,
)
budget_planned = sum(item.planned_cents for item in budget_statuses)
budget_spent = sum(item.spent_cents for item in budget_statuses)
budget_remaining = budget_planned - budget_spent
budget_rate = (budget_spent / budget_planned * 100) if budget_planned else 0.0
goals = [fe.goal_progress(goal, today) for goal in repo.list_goals(user.id)]
goals_target = sum(goal.target_cents for goal in goals)
goals_saved = sum(goal.saved_cents for goal in goals)
goals_rate = (goals_saved / goals_target * 100) if goals_target else 0.0
upcoming_income = sum(
    item.amount_cents for item in planned
    if item.type == fe.INCOME and today <= item.planned_on <= today + timedelta(days=30)
)

secondary = [
    {
        "label": "Budget restant ce mois",
        "value": format_mad(budget_remaining) if budget_planned else "Aucun budget",
        "hint": (
            f"{format_percent(budget_rate)} consommé · {len(budget_statuses)} budget(s)"
            if budget_planned else "Créez un budget pour suivre vos limites"
        ),
        "tone": "negative" if budget_planned and budget_remaining < 0 else (
            "warning" if budget_rate >= prefs.budget_alert_pct else "positive"
        ),
        "icon": "savings",
    },
    {
        "label": "Résultat de la période" if is_business else "Épargne de la période",
        "value": format_mad(now.net_cents, sign=True),
        "hint": "Revenus moins dépenses", "tone": "positive" if now.net_cents >= 0 else "negative",
        "icon": "coins",
    },
    {
        "label": "Objectifs",
        "value": format_percent(goals_rate) if goals_target else "Aucun objectif",
        "hint": (
            f"{format_mad(goals_saved)} sur {format_mad(goals_target)}" if goals_target
            else "Fixez un objectif d'épargne"
        ),
        "tone": "positive" if goals_target and goals_rate >= 50 else NEUTRAL,
        "icon": "target",
    },
]
if is_business:
    secondary.append({
        "label": "Encaissements à venir (30 j)",
        "value": format_mad(upcoming_income),
        "hint": "Opérations planifiées de type revenu",
        "tone": NEUTRAL, "icon": "calendar",
    })
layout.kpi_grid(secondary)

left, right = st.columns([2, 3])
with left:
    layout.section("Répartition des dépenses", f"{period_label(period)}")
    costs = fe.totals_by_category(transactions, fe.EXPENSE, period)
    if costs:
        st.plotly_chart(
            charts.expense_donut(costs, now.expense_cents, theme),
            width="stretch", config=charts.CHART_CONFIG,
        )
    else:
        layout.empty_state("Aucune dépense", "Les dépenses de cette période apparaîtront ici.", "chart")
with right:
    layout.section("Revenus et dépenses", "Évolution mensuelle, 6 derniers mois au plus")
    trend_start = min(period.start, fe.shift_months(period.end, -5))
    months = fe.monthly_totals(transactions, fe.Period(trend_start, period.end))
    if any(m.income_cents or m.expense_cents for m in months):
        st.plotly_chart(
            charts.income_expense_trend(months, theme),
            width="stretch", config=charts.CHART_CONFIG,
        )
    else:
        layout.empty_state(
            "Pas encore de tendance",
            "Enregistrez des opérations sur plusieurs mois pour voir l'évolution.",
            "trend",
        )

recent_col, alert_col = st.columns([3, 2])
with recent_col:
    layout.section("Dernières transactions", "Six opérations les plus récentes")
    recent = repo.list_transactions(user.id, limit=6)
    if recent:
        tags = repo.tags_for_transactions(user.id, [item.id for item in recent])
        type_badges = {
            fe.INCOME: ("Revenu", "positive"),
            fe.EXPENSE: ("Dépense", "negative"),
            fe.TRANSFER: ("Transfert", "accent"),
        }
        rows = []
        for item in recent:
            label, tone = type_badges[item.type]
            rows.append([
                {"text": format_date(item.occurred_on), "mono": True},
                {"text": item.description or item.category, "sub": item.category if item.description else "", "tags": tags.get(item.id, [])},
                {"badge": (label, tone)},
                {"amount": (item.amount_cents, item.type), "num": True},
            ])
        layout.table(
            ["Date", "Description", "Type", "Montant"], rows,
            aligns=["", "", "", "right"], min_width=440,
            footer="Ouvrez la page Transactions pour filtrer et gérer vos opérations.",
        )
    else:
        layout.empty_state("Aucune opération", "Vos dernières opérations s'afficheront ici.", "receipt")

with alert_col:
    layout.section("Alertes financières", "Faits et estimations")
    alerts = analytics.build_alerts(
        user.profile, forecast, budget_statuses, goals,
        fe.variation_pct(now.expense_cents, before.expense_cents),
        expense_threshold_pct=prefs.expense_alert_pct,
    )
    for alert in alerts[:4]:
        layout.notice(alert.level, alert.title, alert.message)

budget_col, goal_col = st.columns(2)
with budget_col:
    body = ""
    if budget_statuses:
        items = []
        for status in budget_statuses[:4]:
            tone = "negative" if status.level == "over" else "warning" if status.level == "warning" else ""
            items.append({
                "label": status.category,
                "sub": f"{format_mad(status.spent_cents)} dépensés",
                "value": f"{format_percent(status.rate)} · reste {format_mad(status.remaining_cents)}",
                "percent": status.rate, "tone": tone,
                "badge": (
                    ("Dépassé", "negative") if status.level == "over"
                    else ("Proche", "warning") if status.level == "warning"
                    else ("Maîtrisé", "positive")
                ),
            })
        body = layout.progress_list(items, footer="Budgets du mois en cours")
    else:
        body = (
            '<div class="sb-empty" style="padding:1.2rem"><strong>Aucun budget ce mois</strong>'
            "<p>Créez des limites par catégorie dans la page Budgets.</p></div>"
        )
    layout.panel("Budgets du mois", body, format_date(today))
with goal_col:
    body = ""
    if goals:
        items = []
        for goal in goals[:4]:
            badge = (
                ("Atteint", "positive") if goal.status == "reached"
                else ("En retard", "negative") if goal.status == "overdue"
                else ("En cours", "accent")
            )
            items.append({
                "label": goal.name,
                "sub": f"{format_mad(goal.saved_cents)} sur {format_mad(goal.target_cents)}",
                "value": f"échéance {format_date(goal.deadline)}",
                "percent": goal.progress_pct, "badge": badge,
                "tone": "positive" if goal.status == "reached" else "",
            })
        body = layout.progress_list(items, footer="Progression de vos objectifs")
    else:
        body = (
            '<div class="sb-empty" style="padding:1.2rem"><strong>Aucun objectif</strong>'
            "<p>Définissez un projet d'épargne dans la page Objectifs.</p></div>"
        )
    layout.panel("Objectifs financiers", body)

recommendations = analytics.build_recommendations(user.profile, now, fe.totals_by_category(transactions, fe.EXPENSE, period), goals, forecast)
with st.container(border=True):
    st.markdown("**Recommandations**")
    for item in recommendations:
        st.markdown(f"- {item}")
    st.caption("Conseils indicatifs calculés à partir de vos données. Aucune garantie de résultat.")
