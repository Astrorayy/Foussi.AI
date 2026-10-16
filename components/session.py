"""Gestion de la session utilisateur dans Streamlit."""

from __future__ import annotations

import streamlit as st

from database import repositories as repo
from services.models import User

USER_KEY = "user_id"


def current_user() -> User | None:
    user_id = st.session_state.get(USER_KEY)
    if user_id is None:
        return None
    user = repo.get_user(user_id)
    if user is None:
        st.session_state.pop(USER_KEY, None)
    return user


def require_user() -> User:
    user = current_user()
    if user is None:
        st.warning("Votre session a expiré. Reconnectez-vous pour continuer.")
        st.stop()
    return user


def log_in(user: User) -> None:
    st.session_state.clear()
    st.session_state[USER_KEY] = user.id


def log_out() -> None:
    st.session_state.clear()
