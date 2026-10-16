"""Objectifs financiers : montant cible, épargne déjà réalisée et rythme nécessaire."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from components.metric_cards import POSITIVE, metric_card
from components.session import require_user
from components.widgets import demo_notice, empty_state, page_header, section_title
from database import repositories as repo
from services import finance_engine as fe
from services.formatting import format_date, format_percent
from services.money import format_mad

user = require_user()
today = date.today()
page_header("Objectifs", "Préparez vos grands projets : chaque objectif indique l'épargne nécessaire.")
if user.is_demo:
    demo_notice()

goals = repo.list_goals(user.id)
progress = [fe.goal_progress(goal, today) for goal in goals]

total_target = sum(p.target_cents for p in progress)
total_saved = sum(p.saved_cents for p in progress)
if progress:
    cards = st.columns(3)
    with cards[0]:
        metric_card("Objectifs suivis", str(len(progress)))
    with cards[1]:
        metric_card("Épargne réalisée", format_mad(total_saved),
                    format_percent(total_saved / total_target * 100 if total_target else 0) + " du total cible", POSITIVE)
    with cards[2]:
        metric_card("Montant cible total", format_mad(total_target))

with st.expander("＋ Créer un objectif", expanded=not goals):
    with st.form("goal_form", clear_on_submit=True):
        name = st.text_input("Nom de l'objectif", max_chars=80, placeholder="ex. Voyage, apport, fonds d'urgence")
        col_target, col_saved = st.columns(2)
        target = col_target.text_input("Montant cible (MAD)", placeholder="ex. 5000")
        saved = col_saved.text_input("Déjà épargné (MAD)", value="0", placeholder="ex. 0")
        deadline = st.date_input(
            "Échéance",
            value=today + timedelta(days=180),
            min_value=today + timedelta(days=1),
            format="DD/MM/YYYY",
        )
        if st.form_submit_button("Créer l'objectif", type="primary"):
            try:
                clean_name, target_cents, saved_cents, clean_deadline = fe.validate_goal_input(
                    name, target, saved, deadline, today=today
                )
            except fe.ValidationError as exc:
                st.error(str(exc))
            else:
                repo.add_goal(user.id, clean_name, target_cents, saved_cents, clean_deadline)
                st.toast(f"Objectif « {clean_name} » créé.", icon="🎯")
                st.rerun()

if not progress:
    empty_state(
        "Aucun objectif pour le moment",
        "Créez un objectif pour savoir combien mettre de côté chaque mois pour l'atteindre.",
    )

section_title("Vos objectifs")
for item in progress:
    with st.container(border=True):
        left, right = st.columns([3, 2])
        left.markdown(f"**{item.name}**")
        left.caption(f"Échéance : {format_date(item.deadline)}" + (
            f" · {item.months_left} mois restant(s)" if item.status == fe.GOAL_STATUS_IN_PROGRESS else ""))
        right.markdown(f"<div class='sb-right'>{format_percent(item.progress_pct)}</div>", unsafe_allow_html=True)
        st.progress(min(item.progress_pct / 100, 1.0))
        st.caption(
            f"{format_mad(item.saved_cents)} épargnés sur {format_mad(item.target_cents)} · "
            f"reste {format_mad(item.remaining_cents)}"
        )
        if item.status == fe.GOAL_STATUS_IN_PROGRESS:
            st.markdown(
                f"Pour y arriver, mettez de côté **{format_mad(item.monthly_needed_cents)} par mois** "
                f"jusqu'au {format_date(item.deadline)}."
            )
        elif item.status == fe.GOAL_STATUS_REACHED:
            st.success("Objectif atteint. Bravo !")
        else:
            st.warning(f"L'échéance est passée. Il reste {format_mad(item.remaining_cents)} à épargner.")

        with st.expander("Mettre à jour ou supprimer"):
            new_saved = st.text_input(
                "Montant épargné (MAD)",
                value=f"{item.saved_cents / 100:.2f}".replace(".", ","),
                key=f"goal_saved_{item.goal_id}",
            )
            if st.button("Enregistrer l'épargne", key=f"goal_save_{item.goal_id}"):
                try:
                    cents = fe.validate_saved_amount(new_saved, item.target_cents)
                except fe.ValidationError as exc:
                    st.error(str(exc))
                else:
                    repo.update_goal_saved(user.id, item.goal_id, cents)
                    st.toast("Épargne mise à jour.", icon="✅")
                    st.rerun()
            confirm = st.checkbox("Je confirme la suppression de cet objectif", key=f"goal_confirm_{item.goal_id}")
            if st.button("Supprimer l'objectif", disabled=not confirm, key=f"goal_delete_{item.goal_id}"):
                repo.delete_goal(user.id, item.goal_id)
                st.toast("Objectif supprimé.", icon="🗑️")
                st.rerun()
