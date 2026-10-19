"""Barre latérale : marque, profil utilisateur, thème et déconnexion."""

from __future__ import annotations

from html import escape

import streamlit as st

from components.icons import icon
from components.session import log_out
from services.categories import profile_label
from services.models import User
from services.preferences import Preferences
from services.theme import MODE_LABELS


def render_brand() -> None:
    st.sidebar.markdown(
        '<div class="sb-brand"><div class="sb-brand-mark">SB</div>'
        '<div class="sb-brand-name">SmartBudget <span>AI</span></div></div>',
        unsafe_allow_html=True,
    )


def render_user_footer(user: User, prefs: Preferences) -> None:
    initials = "".join(part[0] for part in user.name.split()[:2]).upper() or "?"
    with st.sidebar:
        st.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="sb-user"><div class="sb-avatar">{escape(initials)}</div>'
            f'<div><div class="sb-user-name">{escape(user.name)}</div>'
            f'<div class="sb-user-profile">{escape(profile_label(user.profile))}</div></div></div>',
            unsafe_allow_html=True,
        )
        if user.is_demo:
            st.markdown('<span class="sb-badge warning">Données de démonstration</span>', unsafe_allow_html=True)
        st.caption(f"{MODE_LABELS[prefs.theme_mode]} · {prefs.currency}")
        if st.button("Se déconnecter", key="sb_logout", icon=":material/logout:", width="stretch"):
            log_out()
            st.rerun()
