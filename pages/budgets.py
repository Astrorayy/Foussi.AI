"""Budgets : limites mensuelles par catégorie, consommation et dépassements."""

from __future__ import annotations

from datetime import date

import streamlit as st

from components import charts
from components.metric_cards import metric_card, NEUTRAL, NEGATIVE, POSITIVE
from components.session import require_user
from components.widgets import alert_block, demo_notice, empty_state, page_header, section_title
from database import repositories as repo
from services import categories
from services import finance_engine as fe
from services.analytics import Alert
from services.formatting import format_month_long, format_percent
from services.money import format_mad

user = require_user()
today = date.today()
page_header("Budgets", "Fixez une limite mensuelle par catégorie et suivez votre consommation.")
if user.is_demo:
    demo_notice()

month_starts = [fe.shift_months(today, -offset) for offset in range(12)]
selected = st.selectbox("Mois", month_starts, format_func=format_month_long, key="budget_month")
period = fe.month_period(selected)
month_key = fe.month_key(selected)

budgets = repo.list_budgets(user.id, month_key)
transactions = repo.list_transactions(user.id)
statuses = fe.budget_statuses(budgets, transactions, period)

with st.expander("＋ Définir ou modifier un budget", expanded=not budgets):
    with st.form("budget_form", clear_on_submit=True):
        col_category, col_amount = st.columns(2)
        category = col_category.selectbox("Catégorie", categories.expense_categories(user.profile))
        amount = col_amount.text_input("Montant prévu (MAD)", placeholder="ex. 800")
        if st.form_submit_button("Enregistrer le budget", type="primary"):
            try:
                clean_category, cents = fe.validate_budget_input(category, amount)
            except fe.ValidationError as exc:
                st.error(str(exc))
            else:
                repo.upsert_budget(user.id, clean_category, month_key, cents)
                st.toast(f"Budget « {clean_category} » enregistré.", icon="✅")
                st.rerun()

if not statuses:
    empty_state(
        "Aucun budget pour ce mois",
        "Définissez une limite par catégorie pour suivre vos dépenses et être alerté avant tout dépassement.",
    )
else:
    total_planned = sum(s.planned_cents for s in statuses)
    total_spent = sum(s.spent_cents for s in statuses)
    total_remaining = total_planned - total_spent
    cards = st.columns(3)
    with cards[0]:
        metric_card("Budget total prévu", format_mad(total_planned))
    with cards[1]:
        metric_card("Déjà dépensé", format_mad(total_spent), format_percent(
            total_spent / total_planned * 100 if total_planned else 0) + " du total", NEUTRAL)
    with cards[2]:
        metric_card(
            "Reste à dépenser" if total_remaining >= 0 else "Dépassement global",
            format_mad(abs(total_remaining)),
            None,
            POSITIVE if total_remaining >= 0 else NEGATIVE,
        )

    section_title("Consommation par catégorie")
    for status in statuses:
        with st.container(border=True):
            left, right = st.columns([3, 1])
            left.markdown(f"**{status.category}**")
            right.markdown(
                f"<div class='sb-right'>{format_percent(status.rate)}</div>", unsafe_allow_html=True
            )
            st.progress(min(status.rate / 100, 1.0))
            if status.level == "over":
                st.caption(
                    f"Dépensé {format_mad(status.spent_cents)} sur {format_mad(status.planned_cents)} · "
                    f"dépassement de {format_mad(-status.remaining_cents)}"
                )
            else:
                st.caption(
                    f"Dépensé {format_mad(status.spent_cents)} sur {format_mad(status.planned_cents)} · "
                    f"reste {format_mad(status.remaining_cents)}"
                )

    over = [s for s in statuses if s.level == "over"]
    if over:
        alert_block([
            Alert("danger", f"Budget dépassé : {s.category}",
                  f"Fait : {format_mad(-s.remaining_cents)} au-delà de la limite fixée.")
            for s in over
        ])

    section_title("Prévu contre réel", "Comparaison par catégorie pour le mois sélectionné")
    st.plotly_chart(charts.budget_chart(statuses), width="stretch", config=charts.CHART_CONFIG)

    with st.expander("Supprimer un budget"):
        options = {b.id: b.category for b in budgets}
        choice = st.selectbox("Budget à supprimer", list(options), format_func=options.get, key="budget_delete_choice")
        confirm = st.checkbox("Je confirme la suppression de ce budget", key="budget_delete_confirm")
        if st.button("Supprimer le budget", disabled=not confirm, key="budget_delete_btn"):
            repo.delete_budget(user.id, choice)
            st.toast("Budget supprimé.", icon="🗑️")
            st.rerun()

with st.expander("Suggestions à partir de vos 3 derniers mois"):
    suggestions = []
    for category in categories.expense_categories(user.profile):
        average = fe.average_monthly_spending(transactions, category, today, 3)
        if average > 0 and category not in {b.category for b in budgets}:
            suggestions.append((category, average))
    if not suggestions:
        st.caption("Pas assez d'historique pour proposer des montants.")
    for category, average in sorted(suggestions, key=lambda item: item[1], reverse=True):
        st.markdown(
            f"- **{category}** : vous dépensez en moyenne {format_mad(average)} par mois. "
            f"Un budget d'environ {format_mad(average * 9 // 10)} est un objectif réaliste."
        )
    st.caption("Suggestions indicatives, basées sur vos données. Vous décidez du montant final.")
