"""Objectifs financiers : montant cible, épargne déjà réalisée et rythme nécessaire."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from components import layout
from components.session import require_user
from components.theme import resolve_theme
from components.widgets import demo_notice
from database import repositories as repo
from services import finance_engine as fe
from services.formatting import format_date, format_percent
from services.money import format_mad

user = require_user()
resolve_theme(user)
today = date.today()

layout.section("Objectifs", "Préparez vos projets : montant cible, épargne réalisée et effort mensuel.")
if user.is_demo:
    demo_notice()

goals = repo.list_goals(user.id)
progress = [fe.goal_progress(goal, today) for goal in goals]
total_target = sum(item.target_cents for item in progress)
total_saved = sum(item.saved_cents for item in progress)
monthly_needed = sum(
    item.monthly_needed_cents for item in progress if item.status == fe.GOAL_STATUS_IN_PROGRESS
)

header_col, action_col, help_col = st.columns([4, 1.6, 1], vertical_alignment="bottom")
with header_col:
    if progress:
        layout.kpi_grid([
            {"label": "Objectifs suivis", "value": str(len(progress)), "hint": "Projets en cours et atteints", "icon": "target"},
            {
                "label": "Épargne réalisée", "value": format_mad(total_saved),
                "hint": f"{format_percent(total_saved / total_target * 100 if total_target else 0)} du total cible",
                "tone": "positive", "icon": "coins",
            },
            {"label": "Montant cible total", "value": format_mad(total_target), "icon": "chart"},
            {
                "label": "Effort mensuel nécessaire", "value": format_mad(monthly_needed),
                "hint": "Somme des objectifs en cours", "tone": "warning" if monthly_needed else "positive",
                "icon": "calendar",
            },
        ])
with action_col:
    with st.popover("Créer un objectif", icon=":material/add:", width="stretch"):
        with st.form("goal_form", clear_on_submit=True):
            name = st.text_input(
                "Nom de l'objectif", max_chars=80,
                placeholder="ex. Voyage, apport, fonds d'urgence", key="goal_name",
            )
            target = st.text_input("Montant cible (MAD)", placeholder="ex. 5000", key="goal_target")
            saved = st.text_input("Déjà épargné (MAD)", value="0", placeholder="ex. 0", key="goal_saved")
            deadline = st.date_input(
                "Échéance", value=today + timedelta(days=180), min_value=today + timedelta(days=1),
                format="DD/MM/YYYY", key="goal_deadline",
            )
            if st.form_submit_button("Créer l'objectif", type="primary", icon=":material/check:"):
                try:
                    clean_name, target_cents, saved_cents, clean_deadline = fe.validate_goal_input(
                        name, target, saved, deadline, today=today
                    )
                except fe.ValidationError as exc:
                    st.error(str(exc))
                else:
                    repo.add_goal(user.id, clean_name, target_cents, saved_cents, clean_deadline)
                    st.toast(f"Objectif « {clean_name} » créé.", icon=":material/check_circle:")
                    st.rerun()
with help_col:
    layout.help_popover(
        "Objectifs",
        "Un objectif associe un montant cible et une échéance. L'application calcule le montant "
        "à mettre de côté chaque mois pour l'atteindre.\n\n"
        "Mettez à jour l'épargne réalisée au fil du temps : la progression est recalculée "
        "immédiatement. Un objectif dont l'échéance est passée apparaît en alerte.",
    )

if not progress:
    layout.empty_state(
        "Aucun objectif pour le moment",
        "Créez un objectif pour savoir combien mettre de côté chaque mois et suivre votre progression.",
        "target",
    )
    st.stop()

layout.section("Vos objectifs", "Progression, échéance et montant mensuel nécessaire")
columns = st.columns(2)
for index, item in enumerate(progress):
    with columns[index % 2]:
        with st.container(border=True):
            badge = (
                ("Atteint", "positive") if item.status == fe.GOAL_STATUS_REACHED
                else ("En retard", "negative") if item.status == fe.GOAL_STATUS_OVERDUE
                else ("En cours", "accent")
            )
            title_col, badge_col = st.columns([3, 1])
            title_col.markdown(f"**{item.name}**")
            badge_col.markdown(
                f'<div class="sb-right">{layout.badge(*badge)}</div>', unsafe_allow_html=True
            )
            st.progress(min(item.progress_pct / 100, 1.0))
            st.caption(
                f"{format_mad(item.saved_cents)} épargnés sur {format_mad(item.target_cents)} · "
                f"reste {format_mad(item.remaining_cents)}"
            )
            st.markdown(
                f'<div class="sb-muted">Échéance : {format_date(item.deadline)}'
                + (
                    f" · {item.months_left} mois restant(s)"
                    if item.status == fe.GOAL_STATUS_IN_PROGRESS else ""
                )
                + f" · {format_percent(item.progress_pct)}</div>",
                unsafe_allow_html=True,
            )
            if item.status == fe.GOAL_STATUS_IN_PROGRESS:
                st.markdown(
                    f"Mettez de côté **{format_mad(item.monthly_needed_cents)} par mois** "
                    f"jusqu'au {format_date(item.deadline)}."
                )
            elif item.status == fe.GOAL_STATUS_REACHED:
                layout.notice("success", "Objectif atteint", "Félicitations, le montant cible est réuni.")
            else:
                layout.notice(
                    "warning", "Échéance passée",
                    f"Il reste {format_mad(item.remaining_cents)} à épargner. "
                    "Vous pouvez reporter l'échéance en recréant l'objectif.",
                )

            with st.expander("Mettre à jour ou supprimer"):
                new_saved = st.text_input(
                    "Montant épargné (MAD)",
                    value=f"{item.saved_cents / 100:.2f}".replace(".", ","),
                    key=f"goal_saved_{item.goal_id}",
                )
                if st.button(
                    "Enregistrer l'épargne", key=f"goal_save_{item.goal_id}",
                    icon=":material/check:", type="primary",
                ):
                    try:
                        cents = fe.validate_saved_amount(new_saved, item.target_cents)
                    except fe.ValidationError as exc:
                        st.error(str(exc))
                    else:
                        repo.update_goal_saved(user.id, item.goal_id, cents)
                        st.toast("Épargne mise à jour.", icon=":material/check_circle:")
                        st.rerun()
                confirm = st.checkbox(
                    "Je confirme la suppression de cet objectif", key=f"goal_confirm_{item.goal_id}"
                )
                if st.button(
                    "Supprimer l'objectif", disabled=not confirm,
                    key=f"goal_delete_{item.goal_id}", icon=":material/delete:",
                ):
                    repo.delete_goal(user.id, item.goal_id)
                    st.toast("Objectif supprimé.", icon=":material/delete:")
                    st.rerun()
