"""SmartBudget AI : point d'entrée de l'application Streamlit.

Lancement : streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from components.auth_view import render_login
from components.session import current_user
from components.sidebar import render_brand, render_user_footer
from components.theme import inject_css
from database.connection import init_db

st.set_page_config(
    page_title="SmartBudget AI",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    init_db()
    inject_css()
    user = current_user()
    if user is None:
        login_page = st.navigation([st.Page(render_login, title="Connexion", default=True)], position="hidden")
        login_page.run()
        st.stop()

    render_brand()
    navigation = st.navigation(
        [
            st.Page("pages/dashboard.py", title="Vue d'ensemble", icon=":material/dashboard:", default=True),
            st.Page("pages/transactions.py", title="Transactions", icon=":material/receipt_long:"),
            st.Page("pages/budgets.py", title="Budgets", icon=":material/account_balance_wallet:"),
            st.Page("pages/forecasts.py", title="Prévisions", icon=":material/trending_up:"),
            st.Page("pages/goals.py", title="Objectifs", icon=":material/flag:"),
            st.Page("pages/ai_assistant.py", title="Assistant IA", icon=":material/smart_toy:"),
            st.Page("pages/settings.py", title="Paramètres", icon=":material/settings:"),
        ],
        position="sidebar",
    )
    render_user_footer(user)
    navigation.run()


main()
