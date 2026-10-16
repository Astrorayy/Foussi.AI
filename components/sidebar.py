"""Éléments de la barre latérale : marque, utilisateur, déconnexion."""

from __future__ import annotations

from html import escape

import streamlit as st

from components.session import log_out
from services.categories import profile_label
from services.models import User


def render_brand() -> None:
    st.sidebar.markdown('<div class="sb-brand">SmartBudget <span>AI</span></div>', unsafe_allow_html=True)


def render_user_footer(user: User) -> None:
    initials = "".join(part[0] for part in user.name.split()[:2]).upper() or "?"
    with st.sidebar:
        st.divider()
        st.markdown(
            f'<div class="sb-user"><div class="sb-avatar">{escape(initials)}</div>'
            f'<div><div class="sb-user-name">{escape(user.name)}</div>'
            f'<div class="sb-user-profile">{escape(profile_label(user.profile))}</div></div></div>',
            unsafe_allow_html=True,
        )
        if user.is_demo:
            st.markdown('<span class="sb-badge">Données de démonstration</span>', unsafe_allow_html=True)
        st.write("")
        if st.button("Se déconnecter", key="sb_logout"):
            log_out()
            st.rerun()
        st.caption("Montants en dirhams (MAD)")
