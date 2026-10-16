"""Paramètres : profil, mot de passe, export des données, réinitialisation et état de l'assistant."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.session import log_out, require_user
from components.widgets import demo_notice, page_header, section_title
from database import repositories as repo
from database.demo_data import reset_demo_account
from services import auth
from services.categories import PROFILE_LABELS
from services.config import load_ai_settings
from services.finance_engine import INCOME
from services.money import to_decimal_string

user = require_user()
page_header("Paramètres", "Votre profil, la sécurité de votre compte et la gestion de vos données.")
if user.is_demo:
    demo_notice()

section_title("Profil", "Le profil adapte les catégories et les indicateurs affichés.")
with st.form("profile_form"):
    name = st.text_input("Nom affiché", value=user.name, max_chars=80)
    profile = st.selectbox(
        "Profil",
        list(PROFILE_LABELS),
        index=list(PROFILE_LABELS).index(user.profile),
        format_func=PROFILE_LABELS.get,
    )
    if st.form_submit_button("Enregistrer le profil", type="primary"):
        if not name.strip():
            st.error("Le nom affiché ne peut pas être vide.")
        else:
            repo.update_user(user.id, name.strip(), profile)
            st.toast("Profil mis à jour.", icon="✅")
            st.rerun()

if not user.is_demo:
    section_title("Mot de passe")
    with st.form("password_form", clear_on_submit=True):
        current = st.text_input("Mot de passe actuel", type="password")
        new = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        confirm = st.text_input("Confirmer le nouveau mot de passe", type="password")
        if st.form_submit_button("Modifier le mot de passe"):
            if new != confirm:
                st.error("La confirmation ne correspond pas au nouveau mot de passe.")
            else:
                try:
                    auth.change_password(user.id, current, new)
                except auth.AuthError as exc:
                    st.error(str(exc))
                else:
                    st.toast("Mot de passe modifié.", icon="🔒")

section_title("Exporter mes données", "Téléchargez vos opérations au format CSV, montants en MAD.")
transactions = repo.list_transactions(user.id)
if transactions:
    export = pd.DataFrame([
        {
            "date": t.occurred_on.isoformat(),
            "type": "revenu" if t.type == INCOME else "depense",
            "categorie": t.category,
            "description": t.description,
            "montant_mad": to_decimal_string(t.amount_cents),
        }
        for t in transactions
    ])
    st.download_button(
        "Télécharger le CSV",
        export.to_csv(index=False).encode("utf-8-sig"),
        file_name="smartbudget_transactions.csv",
        mime="text/csv",
    )
else:
    st.caption("Aucune transaction à exporter.")

if user.is_demo:
    section_title("Réinitialiser la démonstration", "Recrée des données fictives fraîches.")
    confirm_reset = st.checkbox("Je confirme la réinitialisation des données de démonstration")
    if st.button("Réinitialiser les données", disabled=not confirm_reset):
        reset_demo_account(user.id, user.profile)
        st.toast("Données de démonstration recréées.", icon="🔄")
        st.rerun()
else:
    section_title("Supprimer mes données", "Efface toutes vos opérations, budgets et objectifs. Action irréversible.")
    confirm_delete = st.checkbox("Je comprends que cette suppression est définitive")
    if st.button("Supprimer toutes mes données", type="primary", disabled=not confirm_delete):
        repo.delete_user_data(user.id)
        st.toast("Vos données ont été supprimées.", icon="🗑️")
        log_out()
        st.rerun()

section_title("Assistant IA et sécurité")
settings = load_ai_settings()
st.markdown(
    f"- Assistant : {'connecté (' + settings.model + ')' if settings.enabled else 'mode démonstration (aucune clé API configurée)'}\n"
    "- Les clés API ne sont jamais affichées dans l'interface ni dans les journaux.\n"
    "- Les mots de passe sont stockés sous forme hachée (PBKDF2-SHA256, sel aléatoire).\n"
    "- Ce prototype est local : consultez le README avant tout déploiement public."
)
