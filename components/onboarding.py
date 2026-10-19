"""Parcours d'accueil en cinq étapes, toutes facultatives sauf la confirmation du profil."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import streamlit as st

from components import layout
from components.icons import icon
from components.transaction_form import transaction_form
from database import repositories as repo
from services import finance_engine as fe
from services.categories import PROFILE_LABELS, expense_categories, profile_label
from services.finance_engine import EXPENSE
from services.models import User
from services.money import MoneyError, parse_amount
from services.preferences import Preferences
from services.theme import (
    MODE_LABELS, PRESET_LABELS, PRESETS, build_theme, is_valid_hex, normalize_hex,
)

STEP_KEY = "sb_onboarding_step"
TOTAL_STEPS = 5
STEPS = ("Profil", "Apparence", "Devise & compte", "Première transaction", "Premier repère")


def _stepper(step: int) -> None:
    items = []
    for index, label in enumerate(STEPS, start=1):
        css = "done" if index < step else "current" if index == step else ""
        items.append(f'<div class="sb-step {css}">{index}. {label}</div>')
    st.markdown(f'<div class="sb-stepper">{"".join(items)}</div>', unsafe_allow_html=True)


def _goto(step: int) -> None:
    st.session_state[STEP_KEY] = max(0, min(TOTAL_STEPS - 1, step))
    st.rerun()


def _finish(user: User) -> None:
    repo.complete_onboarding(user.id)
    st.session_state.pop(STEP_KEY, None)
    st.rerun()


def render_onboarding(user: User, prefs: Preferences) -> None:
    step = int(st.session_state.get(STEP_KEY, 0))
    st.markdown(
        '<div style="max-width:860px;margin:1.4rem auto 0">'
        '<div class="sb-brand"><div class="sb-brand-mark">SB</div>'
        '<div class="sb-brand-name">SmartBudget <span>AI</span></div></div>'
        f'<div class="sb-page-head"><h1>Bienvenue, {user.name.split()[0]}</h1>'
        "<p>Quelques réglages rapides pour adapter l'application à votre situation. "
        "Vous pourrez tout modifier plus tard dans les paramètres.</p></div></div>",
        unsafe_allow_html=True,
    )
    st.markdown('<div style="max-width:860px;margin:0 auto">', unsafe_allow_html=True)
    _stepper(step)

    if step == 0:
        st.markdown("#### Votre profil financier")
        st.caption("Il détermine les catégories, les indicateurs et les couleurs de l'interface. "
                   "Changer de profil ne supprime aucune donnée.")
        profile = st.segmented_control(
            "Profil", list(PROFILE_LABELS), default=user.profile,
            format_func=PROFILE_LABELS.get, key="onb_profile",
        ) or user.profile
        theme_preview = build_theme(profile, prefs.theme_mode, prefs.theme_preset, prefs.primary_color)
        st.markdown(
            f'<div class="sb-panel" style="margin-top:.7rem">'
            f'<div class="sb-muted">Aperçu de votre espace</div>'
            f'<div style="display:flex;gap:.45rem;margin-top:.5rem">'
            + "".join(f'<span class="sb-swatch" style="background:{color};width:40px;height:34px"></span>'
                      for color in (theme_preview.primary, theme_preview.secondary, theme_preview.tint))
            + '</div><div class="sb-muted" style="margin-top:.6rem">'
            + profile_label(profile) + " · " + PROFILE_LABELS[profile] + "</div></div>",
            unsafe_allow_html=True,
        )
        if st.button("Continuer", type="primary", icon=":material/arrow_forward:", key="onb_next_0"):
            repo.update_user(user.id, user.name, profile)
            _goto(1)

    elif step == 1:
        st.markdown("#### Apparence")
        st.caption("Choisissez un mode et une palette. La couleur principale peut être personnalisée.")
        mode = st.segmented_control(
            "Mode", ["light", "dark"], default=prefs.theme_mode,
            format_func=MODE_LABELS.get, key="onb_mode",
        ) or prefs.theme_mode
        preset = st.selectbox(
            "Palette", list(PRESETS), index=list(PRESETS).index(prefs.theme_preset),
            format_func=PRESET_LABELS.get, key="onb_preset",
        )
        custom = st.color_picker("Couleur principale personnalisée", value=prefs.primary_color or "#2563EB")
        use_custom = st.checkbox("Utiliser cette couleur personnalisée", value=bool(prefs.primary_color))
        preview = build_theme(user.profile, mode, preset, normalize_hex(custom) if use_custom else "")
        st.markdown(
            '<div class="sb-panel"><div class="sb-muted">Aperçu</div>'
            f'<div style="display:flex;gap:.45rem;margin-top:.5rem">'
            + "".join(f'<span class="sb-swatch" style="background:{color};width:40px;height:34px"></span>'
                      for color in preview.chart_sequence[:5])
            + "</div>"
            f'<div style="margin-top:.7rem"><span class="sb-badge accent">Exemple d\'indicateur</span> '
            f'<span class="sb-muted">· {MODE_LABELS[mode]} · {PRESET_LABELS[preset]}</span></div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Continuer", type="primary", icon=":material/arrow_forward:", key="onb_next_1"):
            repo.save_preferences(user.id, {
                "theme_mode": mode, "theme_preset": preset,
                "primary_color": normalize_hex(custom) if use_custom else "",
            })
            _goto(2)

    elif step == 2:
        st.markdown("#### Devise et premier compte")
        st.caption("La devise modifie l'affichage. Le prototype n'effectue aucune conversion de change.")
        currency = st.selectbox("Devise d'affichage", ["MAD", "EUR", "USD", "GBP"], index=0, key="onb_currency")
        accounts = repo.list_accounts(user.id)
        st.markdown("**Vos comptes**")
        for account in accounts:
            st.markdown(f"- {account.name} · {repo.ACCOUNT_KIND_LABELS.get(account.kind, account.kind)}")
        with st.form("onb_account_form"):
            st.markdown("**Ajouter un compte (facultatif)**")
            col_name, col_kind = st.columns(2)
            name = col_name.text_input("Nom du compte", placeholder="ex. Compte épargne", key="onb_account_name")
            kind = col_kind.selectbox(
                "Type", list(repo.ACCOUNT_KINDS), format_func=repo.ACCOUNT_KIND_LABELS.get,
                key="onb_account_kind",
            )
            initial = st.text_input("Solde initial (MAD)", value="0", key="onb_account_initial")
            add_account = st.form_submit_button("Ajouter ce compte", icon=":material/add:")
        if add_account:
            if not name.strip():
                st.error("Donnez un nom au compte.")
            else:
                try:
                    cents = parse_amount(initial) if initial.strip() else 0
                    if cents < 0:
                        raise MoneyError("Le solde initial ne peut pas être négatif.")
                    repo.add_account(user.id, name.strip(), kind, cents)
                except (MoneyError, sqlite3.IntegrityError) as exc:
                    message = "Un compte porte déjà ce nom." if isinstance(exc, sqlite3.IntegrityError) else str(exc)
                    st.error(message)
                else:
                    st.toast("Compte ajouté.", icon=":material/check_circle:")
                    st.rerun()
        if st.button("Continuer", type="primary", icon=":material/arrow_forward:", key="onb_next_2"):
            repo.save_preferences(user.id, {"currency": currency})
            _goto(3)

    elif step == 3:
        st.markdown("#### Première transaction")
        st.caption("Enregistrez une opération réelle. Vous pourrez aussi passer cette étape.")
        transaction_form(user, key="onboarding", compact=True)
        if st.button("Continuer", type="primary", icon=":material/arrow_forward:", key="onb_next_3"):
            _goto(4)

    else:
        st.markdown("#### Premier repère")
        st.caption("Créez un budget ou un objectif pour donner un cap à votre suivi.")
        choice = st.radio(
            "Que voulez-vous créer ?", ["Un budget mensuel", "Un objectif d'épargne", "Plus tard"],
            horizontal=True, key="onb_repère",
        )
        if choice == "Un budget mensuel":
            with st.form("onb_budget_form"):
                category = st.selectbox("Catégorie", expense_categories(user.profile), key="onb_budget_cat")
                amount = st.text_input("Montant mensuel (MAD)", placeholder="ex. 800", key="onb_budget_amount")
                if st.form_submit_button("Créer le budget", type="primary", icon=":material/check:"):
                    try:
                        clean_category, cents = fe.validate_budget_input(category, amount)
                    except fe.ValidationError as exc:
                        st.error(str(exc))
                    else:
                        repo.upsert_budget(user.id, clean_category, fe.month_key(date.today()), cents)
                        st.toast("Budget créé.", icon=":material/check_circle:")
        elif choice == "Un objectif d'épargne":
            with st.form("onb_goal_form"):
                name = st.text_input("Nom de l'objectif", placeholder="ex. Fonds d'urgence", key="onb_goal_name")
                target = st.text_input("Montant cible (MAD)", placeholder="ex. 5000", key="onb_goal_target")
                deadline = st.date_input(
                    "Échéance", value=date.today() + timedelta(days=180),
                    min_value=date.today() + timedelta(days=1), format="DD/MM/YYYY", key="onb_goal_deadline",
                )
                if st.form_submit_button("Créer l'objectif", type="primary", icon=":material/check:"):
                    try:
                        clean_name, target_cents, saved_cents, clean_deadline = fe.validate_goal_input(
                            name, target, "0", deadline
                        )
                    except fe.ValidationError as exc:
                        st.error(str(exc))
                    else:
                        repo.add_goal(user.id, clean_name, target_cents, saved_cents, clean_deadline)
                        st.toast("Objectif créé.", icon=":material/check_circle:")
        st.markdown("<div style='height:.7rem'></div>", unsafe_allow_html=True)
        if st.button("Terminer la configuration", type="primary", icon=":material/done_all:", key="onb_finish"):
            _finish(user)

    st.markdown("<div style='height:.5rem'></div>", unsafe_allow_html=True)
    nav_left, nav_mid, nav_right = st.columns([1, 2, 1])
    with nav_left:
        if step > 0 and st.button("Précédent", icon=":material/arrow_back:", key="onb_back"):
            _goto(step - 1)
    with nav_right:
        if step < TOTAL_STEPS - 1:
            if st.button("Passer", key="onb_skip_step"):
                _goto(step + 1)
        else:
            if st.button("Tout passer", key="onb_skip_all"):
                _finish(user)
    st.markdown("</div>", unsafe_allow_html=True)
