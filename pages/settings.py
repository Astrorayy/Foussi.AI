"""Paramètres : profil, apparence, comptes, catégories, alertes, assistant, sécurité et données.

Toutes les préférences sont enregistrées en base (table user_preferences) et
restaurées à la connexion suivante. Le thème ne modifie aucune donnée financière.
"""

from __future__ import annotations

import importlib.util
import sqlite3
from datetime import date

import streamlit as st

from components import layout
from components.session import log_out, require_user
from components.theme import resolve_theme
from components.widgets import demo_notice
from database import repositories as repo
from database.demo_data import reset_demo_account
from services import auth
from services import finance_engine as fe
from services.categories import PROFILE_LABELS, expense_categories, income_categories
from services.config import load_ai_settings
from services.csv_io import to_excel_bytes, transactions_frame
from services.money import MoneyError, format_mad, parse_amount
from services.preferences import AI_STYLE_LABELS, AI_STYLES, PreferencesError, validate_preferences
from services.theme import (
    CURRENCIES, CURRENCY_LABELS, MODE_LABELS, PRESET_LABELS, PRESETS, build_theme, is_valid_hex,
)

user = require_user()
current_theme = resolve_theme(user)
prefs = repo.get_preferences(user.id)
today = date.today()

head_col, help_col = st.columns([5, 1], vertical_alignment="bottom")
with head_col:
    layout.section("Paramètres", "Profil, apparence, comptes, catégories, alertes, assistant et données.")
with help_col:
    layout.help_popover(
        "Paramètres",
        "Chaque onglet enregistre ses réglages séparément avec son propre bouton. "
        "Les préférences sont restaurées automatiquement à la prochaine connexion.\n\n"
        "Changer de profil, de thème ou de devise ne modifie jamais vos transactions ni vos calculs.",
    )
if user.is_demo:
    demo_notice()

tab_profile, tab_theme, tab_accounts, tab_categories, tab_alerts, tab_data = st.tabs([
    "Profil", "Apparence", "Comptes", "Catégories", "Alertes et assistant", "Sécurité et données",
])

# --- Profil ---------------------------------------------------------------
with tab_profile:
    with st.form("profile_form"):
        name = st.text_input("Nom affiché", value=user.name, max_chars=80)
        profile = st.selectbox(
            "Profil financier", list(PROFILE_LABELS),
            index=list(PROFILE_LABELS).index(user.profile), format_func=PROFILE_LABELS.get,
        )
        currency = st.selectbox(
            "Devise d'affichage", list(CURRENCIES),
            index=list(CURRENCIES).index(prefs.currency), format_func=CURRENCY_LABELS.get,
        )
        st.caption(
            "La devise change uniquement le libellé affiché : aucune conversion de change n'est "
            "effectuée et les montants enregistrés restent identiques."
        )
        confirm_profile = st.checkbox(
            "Je confirme le changement de profil (catégories, indicateurs et couleurs seront adaptés, "
            "aucune donnée ne sera supprimée)",
        )
        if st.form_submit_button("Enregistrer", type="primary", icon=":material/check:"):
            if not name.strip():
                st.error("Le nom affiché ne peut pas être vide.")
            elif profile != user.profile and not confirm_profile:
                st.error("Cochez la confirmation pour changer de profil.")
            else:
                repo.update_user(user.id, name.strip(), profile)
                repo.save_preferences(user.id, validate_preferences(currency=currency))
                st.toast("Profil enregistré.", icon=":material/check_circle:")
                st.rerun()

# --- Apparence ------------------------------------------------------------
with tab_theme:
    left, right = st.columns([3, 2])
    with left:
        mode = st.segmented_control(
            "Mode d'affichage", list(MODE_LABELS), default=prefs.theme_mode,
            format_func=MODE_LABELS.get, key="set_mode",
        ) or prefs.theme_mode
        preset = st.selectbox(
            "Thème prédéfini", list(PRESETS), index=list(PRESETS).index(prefs.theme_preset),
            format_func=PRESET_LABELS.get, key="set_preset",
        )
        st.caption("« Couleurs du profil » applique la palette officielle de votre profil.")
        use_custom = st.checkbox(
            "Personnaliser la couleur principale", value=bool(prefs.primary_color), key="set_use_custom"
        )
        custom = st.color_picker(
            "Couleur principale", value=prefs.primary_color or current_theme.primary,
            key="set_custom", disabled=not use_custom,
        )
    preview = build_theme(user.profile, mode, preset, custom if use_custom and is_valid_hex(custom) else "")
    with right:
        st.markdown(
            f'<div style="background:{preview.bg};border:1px solid {preview.border};border-radius:14px;padding:1rem">'
            f'<div style="color:{preview.muted};font-size:.75rem;font-weight:600">APERÇU</div>'
            f'<div style="background:{preview.surface};border:1px solid {preview.border};border-left:3px solid {preview.primary};'
            f'border-radius:10px;padding:.7rem;margin-top:.5rem">'
            f'<div style="color:{preview.muted};font-size:.75rem">Solde actuel</div>'
            f'<div style="color:{preview.text};font-weight:700;font-size:1.2rem">12 480,00 {prefs.currency}</div>'
            f'<div style="color:{preview.success};font-size:.75rem">+4 % par rapport au mois dernier</div></div>'
            f'<div style="margin-top:.6rem;display:flex;gap:.4rem;align-items:center">'
            f'<span style="background:{preview.primary};color:{preview.on_primary};border-radius:8px;padding:.3rem .7rem;font-size:.78rem;font-weight:600">Bouton</span>'
            f'<span style="background:{preview.tint};color:{preview.primary};border-radius:999px;padding:.15rem .6rem;font-size:.72rem;font-weight:700">Badge</span>'
            f'</div>{layout.swatches(preview.chart_sequence[:6])}</div>',
            unsafe_allow_html=True,
        )
        st.caption("Exemple fictif destiné à l'aperçu du thème.")
    if st.button("Appliquer le thème", type="primary", icon=":material/palette:", key="set_theme_save"):
        try:
            values = validate_preferences(
                theme_mode=mode, theme_preset=preset, primary_color=custom if use_custom else "",
            )
        except PreferencesError as exc:
            st.error(str(exc))
        else:
            repo.save_preferences(user.id, values)
            st.toast("Thème enregistré.", icon=":material/check_circle:")
            st.rerun()

# --- Comptes --------------------------------------------------------------
with tab_accounts:
    accounts = repo.list_accounts(user.id, include_archived=True)
    balances = fe.account_balances(accounts, repo.list_transactions(user.id), today)
    rows = [
        [
            {"text": account.name, "strong": True},
            {"text": repo.ACCOUNT_KIND_LABELS.get(account.kind, account.kind)},
            {"text": format_mad(account.initial_balance_cents), "num": True},
            {"text": format_mad(balances.get(account.id, 0)), "num": True, "strong": True},
            {"badge": ("Archivé", "neutral") if account.archived else ("Actif", "positive")},
        ]
        for account in accounts
    ]
    layout.table(
        ["Compte", "Type", "Solde initial", "Solde actuel", "Statut"], rows,
        aligns=["", "", "right", "right", ""], min_width=560,
        footer="Solde actuel = solde initial + revenus − dépenses ± transferts.",
    )
    add_col, edit_col = st.columns(2)
    with add_col:
        with st.form("account_add_form", clear_on_submit=True):
            st.markdown("**Ajouter un compte**")
            account_name = st.text_input("Nom", max_chars=60, placeholder="ex. Épargne")
            kind = st.selectbox("Type", list(repo.ACCOUNT_KINDS), format_func=repo.ACCOUNT_KIND_LABELS.get)
            initial = st.text_input("Solde initial", value="0")
            if st.form_submit_button("Ajouter", icon=":material/add:"):
                try:
                    cents = parse_amount(initial) if initial.strip() else 0
                    if not account_name.strip():
                        raise MoneyError("Donnez un nom au compte.")
                    repo.add_account(user.id, account_name.strip(), kind, cents)
                except MoneyError as exc:
                    st.error(str(exc))
                except sqlite3.IntegrityError:
                    st.error("Un compte porte déjà ce nom.")
                else:
                    st.toast("Compte ajouté.", icon=":material/check_circle:")
                    st.rerun()
    with edit_col:
        if accounts:
            st.markdown("**Modifier ou archiver**")
            labels = {account.id: account.name for account in accounts}
            selected_id = st.selectbox("Compte", list(labels), format_func=labels.get, key="acc_select")
            selected = next(account for account in accounts if account.id == selected_id)
            new_name = st.text_input("Nouveau nom", value=selected.name, key=f"acc_name_{selected_id}")
            new_kind = st.selectbox(
                "Type", list(repo.ACCOUNT_KINDS), index=list(repo.ACCOUNT_KINDS).index(selected.kind),
                format_func=repo.ACCOUNT_KIND_LABELS.get, key=f"acc_kind_{selected_id}",
            )
            col_save, col_archive = st.columns(2)
            if col_save.button("Enregistrer", key="acc_save", icon=":material/check:", width="stretch"):
                try:
                    if not new_name.strip():
                        raise ValueError("Le nom est vide.")
                    repo.update_account(user.id, selected_id, new_name.strip(), new_kind)
                except sqlite3.IntegrityError:
                    st.error("Un compte porte déjà ce nom.")
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.toast("Compte modifié.", icon=":material/check_circle:")
                    st.rerun()
            active_count = sum(1 for account in accounts if not account.archived)
            label = "Réactiver" if selected.archived else "Archiver"
            if col_archive.button(label, key="acc_archive", icon=":material/archive:", width="stretch"):
                if not selected.archived and active_count <= 1:
                    st.error("Gardez au moins un compte actif.")
                else:
                    repo.archive_account(user.id, selected_id, not selected.archived)
                    st.toast("Compte mis à jour.", icon=":material/check_circle:")
                    st.rerun()
            st.caption("L'archivage masque le compte des formulaires sans supprimer ses opérations.")

# --- Catégories -----------------------------------------------------------
with tab_categories:
    base_col, custom_col = st.columns(2)
    with base_col:
        st.markdown("**Catégories du profil**")
        st.caption("Catégories standards, non modifiables.")
        st.markdown("Revenus : " + ", ".join(income_categories(user.profile)))
        st.markdown("Dépenses : " + ", ".join(expense_categories(user.profile)))
    with custom_col:
        st.markdown("**Catégories personnalisées**")
        with st.form("category_form", clear_on_submit=True):
            cat_name = st.text_input("Nom", max_chars=60, placeholder="ex. Abonnements")
            cat_kind = st.radio(
                "Type", ["expense", "income"], horizontal=True,
                format_func=lambda value: "Dépense" if value == "expense" else "Revenu",
            )
            if st.form_submit_button("Ajouter la catégorie", icon=":material/add:"):
                existing = income_categories(user.profile) if cat_kind == "income" else expense_categories(user.profile)
                if cat_name.strip() in existing:
                    st.error("Cette catégorie existe déjà.")
                else:
                    try:
                        repo.add_custom_category(user.id, cat_name, cat_kind)
                    except sqlite3.IntegrityError:
                        st.error("Cette catégorie existe déjà.")
                    except ValueError as exc:
                        st.error(str(exc))
                    else:
                        st.toast("Catégorie ajoutée.", icon=":material/check_circle:")
                        st.rerun()
        customs = repo.list_custom_categories(user.id)
        if not customs:
            st.caption("Aucune catégorie personnalisée.")
        for item in customs:
            name_col, kind_col, del_col = st.columns([3, 1.4, 1])
            name_col.markdown(f"**{item.name}**")
            kind_col.markdown(layout.badge("Revenu" if item.kind == "income" else "Dépense",
                                           "positive" if item.kind == "income" else "negative"),
                              unsafe_allow_html=True)
            if del_col.button("Supprimer", key=f"cat_del_{item.id}", icon=":material/delete:"):
                if repo.category_in_use(user.id, item.name):
                    st.error(f"« {item.name} » est utilisée par des opérations ou des budgets.")
                else:
                    repo.delete_custom_category(user.id, item.id)
                    st.toast("Catégorie supprimée.", icon=":material/delete:")
                    st.rerun()

# --- Alertes et assistant --------------------------------------------------
with tab_alerts:
    with st.form("alerts_form"):
        budget_pct = st.slider(
            "Alerte budget : prévenir à partir de (% consommé)", 30, 100, prefs.budget_alert_pct, step=5
        )
        expense_pct = st.slider(
            "Alerte dépenses : hausse par rapport à la période précédente (%)", 0, 100,
            prefs.expense_alert_pct, step=5,
        )
        ai_style = st.selectbox(
            "Style de réponse de l'assistant", list(AI_STYLES),
            index=list(AI_STYLES).index(prefs.ai_style), format_func=AI_STYLE_LABELS.get,
        )
        if st.form_submit_button("Enregistrer", type="primary", icon=":material/check:"):
            try:
                values = validate_preferences(
                    budget_alert_pct=budget_pct, expense_alert_pct=expense_pct, ai_style=ai_style,
                )
            except PreferencesError as exc:
                st.error(str(exc))
            else:
                repo.save_preferences(user.id, values)
                st.toast("Préférences enregistrées.", icon=":material/check_circle:")
                st.rerun()
    settings = load_ai_settings()
    if settings.enabled:
        layout.notice("success", "Assistant connecté", f"Modèle : {settings.model}. La clé n'est jamais affichée.")
    else:
        layout.notice(
            "info", "Assistant en mode démonstration",
            "Ajoutez ANTHROPIC_API_KEY (et éventuellement ANTHROPIC_MODEL) dans le fichier .env, "
            "puis relancez l'application.",
        )

# --- Sécurité et données --------------------------------------------------
with tab_data:
    if not user.is_demo:
        with st.form("password_form", clear_on_submit=True):
            st.markdown("**Mot de passe**")
            current = st.text_input("Mot de passe actuel", type="password")
            new = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
            confirm = st.text_input("Confirmer le nouveau mot de passe", type="password")
            if st.form_submit_button("Modifier le mot de passe", icon=":material/lock:"):
                if new != confirm:
                    st.error("La confirmation ne correspond pas au nouveau mot de passe.")
                else:
                    try:
                        auth.change_password(user.id, current, new)
                    except auth.AuthError as exc:
                        st.error(str(exc))
                    else:
                        st.toast("Mot de passe modifié.", icon=":material/check_circle:")

    st.markdown("**Exporter mes données**")
    transactions = repo.list_transactions(user.id)
    if transactions:
        names = {account.id: account.name for account in repo.list_accounts(user.id, include_archived=True)}
        frame = transactions_frame(
            transactions, repo.tags_for_transactions(user.id, [t.id for t in transactions]), names
        )
        col_csv, col_xlsx, _ = st.columns([1, 1, 2])
        col_csv.download_button(
            "CSV", frame.to_csv(index=False, sep=";").encode("utf-8-sig"),
            file_name="smartbudget_transactions.csv", mime="text/csv",
            icon=":material/download:", width="stretch",
        )
        if importlib.util.find_spec("openpyxl") is not None:
            col_xlsx.download_button(
                "Excel", to_excel_bytes(frame), file_name="smartbudget_transactions.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/download:", width="stretch",
            )
    else:
        st.caption("Aucune transaction à exporter.")

    st.divider()
    if user.is_demo:
        st.markdown("**Réinitialiser la démonstration**")
        confirm_reset = st.checkbox("Je confirme la réinitialisation des données de démonstration")
        if st.button("Réinitialiser les données", disabled=not confirm_reset, icon=":material/restart_alt:"):
            reset_demo_account(user.id, user.profile)
            st.toast("Données de démonstration recréées.", icon=":material/check_circle:")
            st.rerun()
    else:
        st.markdown("**Supprimer mes données financières**")
        st.caption("Efface opérations, comptes, budgets, objectifs, catégories et conversation. Irréversible.")
        confirm_delete = st.checkbox("Je comprends que cette suppression est définitive")
        if st.button(
            "Supprimer toutes mes données", type="primary", disabled=not confirm_delete,
            icon=":material/delete_forever:",
        ):
            repo.delete_user_data(user.id)
            st.toast("Vos données ont été supprimées.", icon=":material/delete:")
            log_out()
            st.rerun()

    st.markdown(
        "- Les clés API ne sont jamais affichées dans l'interface ni dans les journaux.\n"
        "- Les mots de passe sont stockés hachés (PBKDF2-SHA256, sel aléatoire).\n"
        "- Chaque requête filtre les données par utilisateur."
    )
