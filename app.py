"""SmartBudget AI : point d'entrée de l'application Streamlit.

Lancement : streamlit run app.py

L'application applique ici trois choses avant d'afficher une page :
1. le thème du profil (couleurs, mode clair/sombre) ;
2. la devise d'affichage choisie par l'utilisateur ;
3. le parcours d'accueil si l'utilisateur ne l'a pas encore terminé.
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from components.auth_view import render_login
from components.onboarding import render_onboarding
from components.session import current_user
from components.sidebar import render_brand, render_user_footer
from components.theme import inject_css
from database import repositories as repo
from database.connection import init_db
from services.currency import set_active_currency
from services.theme import build_theme

ASSETS = Path(__file__).parent / "assets"

st.set_page_config(
    page_title="SmartBudget AI",
    page_icon=str(ASSETS / "icon.svg"),
    layout="wide",
    initial_sidebar_state="expanded",
)


def _pages() -> dict[str, list[st.Page]]:
    return {
        "Pilotage": [
            st.Page("pages/dashboard.py", title="Tableau de bord", icon=":material/dashboard:", default=True),
            st.Page("pages/transactions.py", title="Transactions", icon=":material/receipt_long:"),
        ],
        "Planification": [
            st.Page("pages/budgets.py", title="Budgets", icon=":material/savings:"),
            st.Page("pages/goals.py", title="Objectifs", icon=":material/flag:"),
            st.Page("pages/forecasts.py", title="Prévisions", icon=":material/trending_up:"),
        ],
        "Analyse": [
            st.Page("pages/analytics_page.py", title="Analyses", icon=":material/query_stats:"),
        ],
        "Assistance": [
            st.Page("pages/ai_assistant.py", title="Assistant IA", icon=":material/smart_toy:"),
            st.Page("pages/help.py", title="Guide d'utilisation", icon=":material/menu_book:"),
        ],
        "Compte": [
            st.Page("pages/settings.py", title="Paramètres", icon=":material/settings:"),
        ],
    }


def main() -> None:
    init_db()
    user = current_user()
    prefs = repo.get_preferences(user.id) if user is not None else None

    theme = build_theme(
        user.profile if user else "student",
        prefs.theme_mode if prefs else "light",
        prefs.theme_preset if prefs else "profile",
        prefs.primary_color if prefs else "",
    )
    inject_css(theme)
    set_active_currency(prefs.currency if prefs else "MAD")

    if user is None:
        login = st.navigation(
            [st.Page(render_login, title="Connexion", default=True, icon=":material/lock:")],
            position="hidden",
        )
        login.run()
        st.stop()

    if not prefs.onboarding_done:
        render_onboarding(user, prefs)
        st.stop()

    render_brand()
    navigation = st.navigation(_pages(), position="sidebar")
    render_user_footer(user, prefs)
    navigation.run()


main()
