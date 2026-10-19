"""Écran d'accueil : connexion, création de compte et démonstration."""

from __future__ import annotations

import streamlit as st

from components.icons import icon
from components.session import log_in
from services import auth
from services.categories import PROFILE_LABELS

PROFILE_DESCRIPTIONS = {
    "student": "Bourse, job étudiant, budget du mois et objectifs.",
    "individual": "Salaire, charges, épargne et projets personnels.",
    "business": "Ventes, factures, trésorerie et bénéfice.",
}
PROFILE_ICONS = {"student": "graduation", "individual": "user", "business": "building"}


def render_login() -> None:
    st.markdown(
        '<div style="text-align:center;margin:1.2rem 0 1.4rem">'
        '<h1 style="margin:0">SmartBudget <span style="color:var(--sb-primary)">AI</span></h1>'
        '<p class="sb-muted" style="margin-top:.35rem">Comprenez votre argent, anticipez vos fins de mois, décidez sereinement.</p>'
        "</div>",
        unsafe_allow_html=True,
    )

    brand_col, form_col = st.columns([1, 1.05], gap="large")
    with brand_col:
        st.markdown(
            '<div class="sb-auth-brand" style="border-radius:18px;min-height:430px">'
            '<div>'
            '<div class="sb-auth-logo">' + icon("chart", 24) + "</div>"
            "<h1>Votre budget,<br>enfin lisible.</h1>"
            "<p>SmartBudget AI réunit vos opérations, vos budgets, vos prévisions et un assistant "
            "financier dans un seul espace clair.</p>"
            "</div>"
            '<div class="sb-auth-points">'
            "<div>" + icon("check", 15) + " Indicateurs calculés sur vos données réelles</div>"
            "<div>" + icon("check", 15) + " Prévisions et simulations transparentes</div>"
            "<div>" + icon("check", 15) + " Trois profils, trois expériences</div>"
            "<div>" + icon("check", 15) + " Montants en dirhams (MAD)</div>"
            "</div></div>",
            unsafe_allow_html=True,
        )

    with form_col:
        with st.container(border=True):
            tab_login, tab_signup = st.tabs(["Connexion", "Créer un compte"])
            with tab_login:
                st.markdown('<div class="sb-muted" style="margin-bottom:.7rem">Accédez à votre espace personnel.</div>', unsafe_allow_html=True)
                with st.form("login_form"):
                    email = st.text_input("Adresse e-mail", key="login_email", placeholder="vous@exemple.com")
                    password = st.text_input("Mot de passe", type="password", key="login_password")
                    if st.form_submit_button("Se connecter", type="primary", icon=":material/login:", width="stretch"):
                        user = auth.authenticate(email, password)
                        if user is None:
                            st.error("Adresse e-mail ou mot de passe incorrect.")
                        else:
                            log_in(user)
                            st.rerun()

            with tab_signup:
                st.markdown('<div class="sb-muted" style="margin-bottom:.7rem">Quelques informations suffisent pour commencer.</div>', unsafe_allow_html=True)
                with st.form("signup_form"):
                    name = st.text_input("Prénom ou nom affiché", key="signup_name", placeholder="ex. Yasmine")
                    email = st.text_input("Adresse e-mail", key="signup_email", placeholder="vous@exemple.com")
                    profile = st.selectbox(
                        "Profil financier", list(PROFILE_LABELS), format_func=PROFILE_LABELS.get,
                        key="signup_profile",
                    )
                    st.caption(PROFILE_DESCRIPTIONS.get(profile, ""))
                    password = st.text_input("Mot de passe (8 caractères minimum)", type="password", key="signup_password")
                    confirm = st.text_input("Confirmer le mot de passe", type="password", key="signup_confirm")
                    if st.form_submit_button("Créer mon compte", type="primary", icon=":material/arrow_forward:", width="stretch"):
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

    st.markdown('<div style="height:1.1rem"></div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("**Explorer sans créer de compte**")
        st.caption(
            "Trois espaces de démonstration avec des données fictives, clairement identifiées. "
            "Ne saisissez jamais de données personnelles dans ces comptes."
        )
        columns = st.columns(3)
        for column, (profile_key, label) in zip(columns, PROFILE_LABELS.items()):
            with column:
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:.4rem;color:var(--sb-primary);margin-bottom:.2rem">'
                    f'{icon(PROFILE_ICONS[profile_key], 16)}<span class="sb-strong">{label}</span></div>',
                    unsafe_allow_html=True,
                )
                st.caption(PROFILE_DESCRIPTIONS[profile_key])
                if st.button("Ouvrir la démo", key=f"demo_{profile_key}", width="stretch",
                             icon=":material/open_in_new:"):
                    log_in(auth.open_demo_account(profile_key))
                    st.rerun()
