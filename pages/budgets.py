"""Budgets : limites mensuelles par catégorie, alertes et historique."""

from __future__ import annotations

from datetime import date

import streamlit as st

from components import charts, layout
from components.session import require_user
from components.theme import resolve_theme
from components.widgets import demo_notice
from database import repositories as repo
from services import categories
from services import finance_engine as fe
from services.formatting import format_month_long, format_percent
from services.money import format_mad

user = require_user()
theme = resolve_theme(user)
prefs = repo.get_preferences(user.id)
today = date.today()

layout.section("Budgets", "Fixez une limite mensuelle par catégorie, suivez la consommation et anticipez les dépassements.")
if user.is_demo:
    demo_notice()

month_starts = [fe.shift_months(today, -offset) for offset in range(12)]
selector_col, action_col, help_col = st.columns([3, 2, 1], vertical_alignment="bottom")
selected = selector_col.selectbox("Mois", month_starts, format_func=format_month_long, key="budget_month")
period = fe.month_period(selected)
month_key = fe.month_key(selected)

transactions = repo.list_transactions(user.id)
budgets = repo.list_budgets(user.id, month_key)
statuses = fe.budget_statuses(budgets, transactions, period, warning_pct=prefs.budget_alert_pct)

with action_col:
    with st.popover("Définir un budget", icon=":material/add:", width="stretch"):
        with st.form("budget_form", clear_on_submit=True):
            custom_expense = [item.name for item in repo.list_custom_categories(user.id, "expense")]
            category = st.selectbox(
                "Catégorie", categories.expense_categories(user.profile, custom_expense),
                key="budget_category",
            )
            amount = st.text_input("Montant prévu (MAD)", placeholder="ex. 800", key="budget_amount")
            if st.form_submit_button("Enregistrer le budget", type="primary", icon=":material/check:"):
                try:
                    clean_category, cents = fe.validate_budget_input(category, amount)
                except fe.ValidationError as exc:
                    st.error(str(exc))
                else:
                    repo.upsert_budget(user.id, clean_category, month_key, cents)
                    st.toast(f"Budget « {clean_category} » enregistré.", icon=":material/check_circle:")
                    st.rerun()
        if budgets:
            st.divider()
            st.markdown("**Supprimer un budget**")
            options = {budget.id: f"{budget.category} · {format_mad(budget.planned_cents)}" for budget in budgets}
            choice = st.selectbox(
                "Budget à supprimer", list(options), format_func=options.get, key="budget_delete_choice"
            )
            confirm = st.checkbox("Je confirme la suppression", key="budget_delete_confirm")
            if st.button(
                "Supprimer le budget", disabled=not confirm, key="budget_delete_btn",
                icon=":material/delete:",
            ):
                repo.delete_budget(user.id, choice)
                st.toast("Budget supprimé.", icon=":material/delete:")
                st.rerun()
with help_col:
    layout.help_popover(
        "Budgets",
        "Un budget est une limite mensuelle par catégorie de dépense. Les dépenses de la "
        "catégorie sont comparées à la limite : vous êtes alerté lorsque le seuil configuré "
        "dans les paramètres est atteint, puis en cas de dépassement.\n\n"
        "L'historique compare les budgets prévus et les dépenses réelles des six derniers mois.",
    )

if not statuses:
    layout.empty_state(
        "Aucun budget pour ce mois",
        "Définissez une limite par catégorie pour suivre vos dépenses et être alerté avant tout dépassement.",
        "savings",
    )
else:
    total_planned = sum(status.planned_cents for status in statuses)
    total_spent = sum(status.spent_cents for status in statuses)
    total_remaining = total_planned - total_spent
    total_rate = total_spent / total_planned * 100 if total_planned else 0.0
    overspent = [status for status in statuses if status.level == "over"]
    warning = [status for status in statuses if status.level == "warning"]

    layout.kpi_grid([
        {
            "label": "Budget total prévu", "value": format_mad(total_planned),
            "hint": format_month_long(selected), "icon": "savings",
        },
        {
            "label": "Déjà dépensé", "value": format_mad(total_spent),
            "hint": f"{format_percent(total_rate)} du budget total",
            "tone": "negative" if total_rate > 100 else "warning" if total_rate >= prefs.budget_alert_pct else "positive",
            "icon": "arrow-down",
        },
        {
            "label": "Reste à dépenser" if total_remaining >= 0 else "Dépassement global",
            "value": format_mad(abs(total_remaining)),
            "hint": f"{len(statuses)} budget(s) suivi(s)",
            "tone": "positive" if total_remaining >= 0 else "negative", "icon": "wallet",
        },
        {
            "label": "Statuts",
            "value": f"{len(overspent)} dépassé(s)" if overspent else (
                f"{len(warning)} proche(s)" if warning else "Maîtrisé"
            ),
            "hint": f"Seuil d'alerte : {prefs.budget_alert_pct} %",
            "tone": "negative" if overspent else "warning" if warning else "positive", "icon": "target",
        },
    ])

    for status in overspent:
        layout.notice(
            "danger", f"Budget dépassé : {status.category}",
            f"{format_mad(-status.remaining_cents)} au-delà de la limite de {format_mad(status.planned_cents)}.",
        )
    for status in warning:
        layout.notice(
            "warning", f"Budget proche de la limite : {status.category}",
            f"{format_percent(status.rate)} consommé, il reste {format_mad(status.remaining_cents)}.",
        )

    left, right = st.columns([2, 3])
    with left:
        items = []
        for status in statuses:
            tone = "negative" if status.level == "over" else "warning" if status.level == "warning" else ""
            items.append({
                "label": status.category,
                "sub": f"{format_mad(status.spent_cents)} sur {format_mad(status.planned_cents)}",
                "value": (
                    f"reste {format_mad(status.remaining_cents)}" if status.remaining_cents >= 0
                    else f"dépassement {format_mad(-status.remaining_cents)}"
                ),
                "percent": status.rate, "tone": tone,
                "badge": (
                    ("Dépassé", "negative") if status.level == "over"
                    else ("Proche", "warning") if status.level == "warning"
                    else ("Maîtrisé", "positive")
                ),
            })
        layout.panel("Consommation par catégorie", layout.progress_list(items))
    with right:
        layout.section("Prévu contre réel", "Montants du mois sélectionné")
        st.plotly_chart(
            charts.budget_chart(statuses, theme), width="stretch", config=charts.CHART_CONFIG
        )

    with st.expander("Suggestions à partir de vos 3 derniers mois", expanded=False):
        suggestions = []
        for category in categories.expense_categories(user.profile):
            average = fe.average_monthly_spending(transactions, category, today, 3)
            if average > 0 and category not in {budget.category for budget in budgets}:
                suggestions.append((category, average))
        if not suggestions:
            st.caption("Pas assez d'historique pour proposer des montants.")
        for category, average in sorted(suggestions, key=lambda item: item[1], reverse=True):
            st.markdown(
                f"- **{category}** : vous dépensez en moyenne {format_mad(average)} par mois. "
                f"Un budget d'environ {format_mad(average * 9 // 10)} est un objectif réaliste."
            )
        st.caption("Suggestions indicatives, basées sur vos données. Vous décidez du montant final.")

# --- Historique ------------------------------------------------------------
layout.section("Historique des budgets", "Budgets prévus et dépenses réelles sur six mois")
history_months = [fe.shift_months(today.replace(day=1), -offset) for offset in range(5, -1, -1)]
history = []
for month in history_months:
    key = fe.month_key(month)
    planned = sum(budget.planned_cents for budget in repo.list_budgets(user.id, key))
    spent = fe.totals(transactions, fe.month_period(month)).expense_cents
    if planned or spent:
        history.append({"month": month, "planned_cents": planned, "spent_cents": spent})

if not history:
    st.caption("L'historique apparaîtra dès que vous aurez enregistré un budget ou des dépenses.")
else:
    history_col, table_col = st.columns([3, 2])
    with history_col:
        st.plotly_chart(
            charts.budget_history(history, theme), width="stretch", config=charts.CHART_CONFIG
        )
    with table_col:
        rows = []
        for row in reversed(history):
            delta = row["spent_cents"] - row["planned_cents"]
            rows.append([
                {"text": format_month_long(row["month"]), "strong": True},
                {"text": format_mad(row["planned_cents"]), "num": True},
                {"text": format_mad(row["spent_cents"]), "num": True},
                {
                    "badge": (
                        ("Dépassé", "negative") if delta > 0
                        else ("Respecté", "positive") if row["planned_cents"]
                        else ("Sans budget", "neutral")
                    )
                },
            ])
        layout.table(
            ["Mois", "Prévu", "Dépensé", "Statut"], rows,
            aligns=["", "right", "right", ""], min_width=420, footer="Six derniers mois",
        )
