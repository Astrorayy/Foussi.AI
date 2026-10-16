"""Formulaire réutilisable d'ajout et de modification d'une transaction."""

from __future__ import annotations

from datetime import date
from typing import Callable

import streamlit as st

from database import repositories as repo
from services import categories
from services.finance_engine import EXPENSE, INCOME, ValidationError, validate_transaction_input
from services.models import Transaction, User
from services.money import format_mad

TYPE_LABELS = {INCOME: "Revenu", EXPENSE: "Dépense"}


def _amount_text(existing: Transaction | None) -> str:
    if existing is None:
        return ""
    return f"{existing.amount_cents / 100:.2f}".replace(".", ",")


def transaction_form(
    user: User,
    *,
    key: str,
    existing: Transaction | None = None,
    on_saved: Callable[[], None] | None = None,
) -> None:
    today = date.today()
    form_key = f"{key}_{existing.id if existing else 'new'}"
    options = categories.category_options(user.profile)
    if existing and existing.category not in options:
        options = [existing.category, *options]
    type_options = [INCOME, EXPENSE]
    default_type = existing.type if existing else EXPENSE
    default_category = options.index(existing.category) if existing else 0

    with st.form(f"{form_key}_form", clear_on_submit=existing is None, border=False):
        tx_type = st.radio(
            "Type",
            type_options,
            index=type_options.index(default_type),
            format_func=TYPE_LABELS.get,
            horizontal=True,
            key=f"{form_key}_type",
        )
        col_amount, col_category = st.columns(2)
        amount_text = col_amount.text_input(
            "Montant (MAD)",
            value=_amount_text(existing),
            placeholder="ex. 250 ou 1 250,50",
            key=f"{form_key}_amount",
        )
        category = col_category.selectbox(
            "Catégorie", options, index=default_category, key=f"{form_key}_category"
        )
        col_date, col_description = st.columns(2)
        occurred_on = col_date.date_input(
            "Date",
            value=existing.occurred_on if existing else today,
            max_value=today,
            format="DD/MM/YYYY",
            key=f"{form_key}_date",
        )
        description = col_description.text_input(
            "Description (facultatif)",
            value=existing.description if existing else "",
            max_chars=200,
            placeholder="ex. courses de la semaine",
            key=f"{form_key}_description",
        )
        submitted = st.form_submit_button(
            "Mettre à jour" if existing else "Enregistrer la transaction", type="primary"
        )

    if not submitted:
        return
    try:
        tx_type, amount_cents, category, occurred_on, description = validate_transaction_input(
            tx_type, amount_text, category, occurred_on, description, today=today
        )
    except ValidationError as exc:
        st.error(str(exc))
        return

    if existing:
        repo.update_transaction(user.id, existing.id, tx_type, amount_cents, category, occurred_on, description)
        message = f"Transaction mise à jour : {format_mad(amount_cents)}."
    else:
        repo.add_transaction(user.id, tx_type, amount_cents, category, occurred_on, description)
        message = f"Transaction enregistrée : {format_mad(amount_cents)}."
    st.toast(message, icon="✅")
    if on_saved:
        on_saved()
