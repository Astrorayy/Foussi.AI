"""Écran d'accueil : connexion, création de compte et démonstration."""

from __future__ import annotations

import streamlit as st

from components.session import log_in
from services import auth
from services.categories import PROFILE_LABELS


def render_login() -> None:
    st.markdown(
        '<div class="sb-login-hero"><h1>SmartBudget <span style="color:#4A6FA5">AI</span></h1>'
        "<p>Comprenez votre argent, anticipez vos fins de mois et décidez plus sereinement.</p></div>",
        unsafe_allow_html=True,
    )
    tab_login, tab_signup, tab_demo = st.tabs(["Connexion", "Créer un compte", "Démonstration"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Adresse e-mail", key="login_email")
            password = st.text_input("Mot de passe", type="password", key="login_password")
            if st.form_submit_button("Se connecter", type="primary"):
                user = auth.authenticate(email, password)
                if user is None:
                    st.error("Adresse e-mail ou mot de passe incorrect.")
                else:
                    log_in(user)
                    st.rerun()

    with tab_signup:
        with st.form("signup_form"):
            name = st.text_input("Prénom ou nom affiché", key="signup_name")
            email = st.text_input("Adresse e-mail", key="signup_email")
            profile = st.selectbox(
                "Votre profil", list(PROFILE_LABELS), format_func=PROFILE_LABELS.get, key="signup_profile"
            )
            password = st.text_input("Mot de passe (8 caractères minimum)", type="password", key="signup_password")
            confirm = st.text_input("Confirmer le mot de passe", type="password", key="signup_confirm")
            if st.form_submit_button("Créer mon compte", type="primary"):
                if password != confirm:
                    st.error("Les deux mots de passe ne correspondent pas.")
                else:
                    try:
                        user = auth.register_user(email, name, profile, password)
                    except auth.AuthError as exc:
                        st.error(str(exc))
                    else:
                        log_in(user)
                        st.rerun()

    with tab_demo:
        st.markdown(
            "Explorez l'application avec des **données fictives**. Ces comptes ne contiennent aucune "
            "information personnelle et sont clairement identifiés dans l'interface."
        )
        columns = st.columns(3)
        for column, (profile_key, label) in zip(columns, PROFILE_LABELS.items()):
            if column.button(f"Démo · {label}", key=f"demo_{profile_key}", width="stretch"):
                log_in(auth.open_demo_account(profile_key))
                st.rerun()
        st.caption(
            "Les comptes de démonstration sont accessibles sans mot de passe. Ne saisissez jamais "
            "de données réelles dans un compte de démonstration."
        )
