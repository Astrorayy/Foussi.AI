"""Formulaire d'ajout et de modification d'une transaction.

Champs adaptés au profil : comptes, mode de paiement, statut, notes, tags,
récurrence et tiers (client/fournisseur) pour les activités professionnelles.
"""

from __future__ import annotations

from datetime import date
from typing import Callable

import streamlit as st

from database import repositories as repo
from services import categories
from services.finance_engine import (
    EXPENSE,
    INCOME,
    PAYMENT_METHODS,
    RECURRENCES,
    TRANSFER,
    ValidationError,
    clean_details,
    validate_transaction_input,
)
from services.models import Transaction, User
from services.money import format_mad

TYPE_LABELS = {INCOME: "Revenu", EXPENSE: "Dépense", TRANSFER: "Transfert"}
TYPE_ICONS = {INCOME: ":material/south_west:", EXPENSE: ":material/north_east:", TRANSFER: ":material/swap_horiz:"}
STATUS_OPTIONS = {"confirmed": "Confirmée", "pending": "En attente"}


def _amount_text(existing: Transaction | None) -> str:
    if existing is None:
        return ""
    return f"{existing.amount_cents / 100:.2f}".replace(".", ",")


def _user_categories(user: User, kind: str) -> list[str]:
    extras = [c.name for c in repo.list_custom_categories(user.id, kind)]
    base = categories.income_categories(user.profile) if kind == INCOME else categories.expense_categories(user.profile)
    return list(dict.fromkeys([*base, *extras]))


def transaction_form(
    user: User,
    *,
    key: str,
    existing: Transaction | None = None,
    on_saved: Callable[[], None] | None = None,
    compact: bool = False,
) -> None:
    today = date.today()
    accounts = repo.list_accounts(user.id)
    if not accounts:
        repo.ensure_default_account(user.id)
        accounts = repo.list_accounts(user.id)
    account_labels = {a.id: f"{a.name}" for a in accounts}
    is_business = user.profile == "business"

    type_key = f"{key}_type"
    default_type = existing.type if existing else EXPENSE
    selected_type = st.segmented_control(
        "Type d'opération",
        [INCOME, EXPENSE, TRANSFER],
        default=default_type,
        format_func=lambda value: TYPE_LABELS[value],
        key=type_key,
        label_visibility="collapsed",
    ) or default_type
    tx_type = selected_type

    income_options = _user_categories(user, INCOME)
    expense_options = _user_categories(user, EXPENSE)
    category_options = income_options if tx_type == INCOME else expense_options
    if existing and existing.category not in category_options:
        category_options = [existing.category, *category_options]

    existing_tags = ""
    if existing:
        existing_tags = ", ".join(tag["name"] for tag in repo.get_transaction_tags(user.id, existing.id))
    default_account_index = 0
    if existing and existing.account_id in account_labels:
        default_account_index = list(account_labels).index(existing.account_id)
    transfer_index = 0
    if existing and existing.transfer_account_id in account_labels:
        transfer_index = list(account_labels).index(existing.transfer_account_id)

    form_key = f"{key}_{existing.id if existing else 'new'}"
    with st.form(f"{form_key}_form", clear_on_submit=existing is None, border=False):
        col_amount, col_date = st.columns(2)
        amount_text = col_amount.text_input(
            "Montant", value=_amount_text(existing), placeholder="0,00",
            key=f"{form_key}_amount", help="Montants en dirhams, deux décimales maximum.",
        )
        occurred_on = col_date.date_input(
            "Date", value=existing.occurred_on if existing else today, max_value=today,
            format="DD/MM/YYYY", key=f"{form_key}_date",
        )

        if tx_type == TRANSFER:
            col_from, col_to = st.columns(2)
            source_id = col_from.selectbox(
                "Compte débité", list(account_labels), format_func=account_labels.get,
                index=default_account_index, key=f"{form_key}_source",
            )
            destination_id = col_to.selectbox(
                "Compte crédité", list(account_labels), format_func=account_labels.get,
                index=min(transfer_index, len(account_labels) - 1), key=f"{form_key}_destination",
            )
            category = None
        else:
            col_category, col_account = st.columns(2)
            default_category = 0
            if existing and existing.category in category_options:
                default_category = category_options.index(existing.category)
            category = col_category.selectbox(
                "Catégorie", category_options, index=default_category, key=f"{form_key}_category"
            )
            account_id = col_account.selectbox(
                "Compte", list(account_labels), format_func=account_labels.get,
                index=default_account_index, key=f"{form_key}_account",
            )
            source_id, destination_id = account_id, None

        description = st.text_input(
            "Description", value=existing.description if existing else "",
            max_chars=200, placeholder="ex. courses, loyer, facture client…",
            key=f"{form_key}_description",
        )

        st.markdown('<div class="sb-muted" style="margin:.2rem 0 .1rem">Détails (facultatif)</div>', unsafe_allow_html=True)
        detail_cols = st.columns(3)
        default_payment = existing.payment_method if existing and existing.payment_method in PAYMENT_METHODS else ""
        payment_options = ["", *PAYMENT_METHODS]
        payment_method = detail_cols[0].selectbox(
            "Mode de paiement", payment_options,
            index=payment_options.index(default_payment) if default_payment else 0,
            format_func=lambda value: value or "Non précisé",
            key=f"{form_key}_payment",
        )
        status_options = list(STATUS_OPTIONS)
        status = detail_cols[1].selectbox(
            "Statut", status_options,
            index=status_options.index(existing.status) if existing and existing.status in status_options else 0,
            format_func=STATUS_OPTIONS.get, key=f"{form_key}_status",
        )
        if is_business and tx_type != TRANSFER:
            counterparty = detail_cols[2].text_input(
                "Client / fournisseur", value=existing.counterparty if existing else "",
                max_chars=80, key=f"{form_key}_counterparty",
            )
        else:
            counterparty = ""

        tags_text = st.text_input(
            "Tags", value=existing_tags,
            placeholder="ex. vacances, urgent, remboursable",
            help="Séparez les tags par des virgules (10 maximum).",
            key=f"{form_key}_tags",
        )
        notes = st.text_area(
            "Notes", value=existing.notes if existing else "", max_chars=500, height=68,
            key=f"{form_key}_notes",
        )
        if not compact:
            col_rec, col_freq = st.columns(2)
            is_recurring = col_rec.checkbox(
                "Transaction récurrente", value=existing.is_recurring if existing else False,
                key=f"{form_key}_recurring",
            )
            recurrence_options = list(RECURRENCES)
            current_recurrence = existing.recurrence if existing and existing.recurrence in recurrence_options else ""
            recurrence = col_freq.selectbox(
                "Fréquence", recurrence_options,
                index=recurrence_options.index(current_recurrence),
                format_func=lambda value: value or "Aucune",
                key=f"{form_key}_recurrence",
            )
        else:
            is_recurring, recurrence = False, ""

        submitted = st.form_submit_button(
            "Mettre à jour" if existing else "Enregistrer",
            type="primary",
            icon=":material/check:",
            width="stretch",
        )

    if not submitted:
        return
    try:
        if tx_type == TRANSFER:
            if source_id == destination_id:
                raise ValidationError("Choisissez deux comptes différents pour un transfert.")
            clean_type, amount_cents, clean_category, occurred_on, description = validate_transaction_input(
                tx_type, amount_text, None, occurred_on, description, today=today
            )
            transfer_target = destination_id
        else:
            clean_type, amount_cents, clean_category, occurred_on, description = validate_transaction_input(
                tx_type, amount_text, category, occurred_on, description, today=today
            )
            transfer_target = None
        details = clean_details(notes, counterparty, payment_method, status, recurrence)
    except ValidationError as exc:
        st.error(str(exc))
        return

    tags = [tag.strip() for tag in tags_text.split(",") if tag.strip()][:10]
    payload = dict(
        account_id=source_id,
        transfer_account_id=transfer_target,
        payment_method=details["payment_method"],
        status=details["status"],
        notes=details["notes"],
        counterparty=details["counterparty"],
        is_recurring=is_recurring,
        recurrence=details["recurrence"] if is_recurring else "",
        tags=tags,
    )
    if existing:
        repo.update_transaction(
            user.id, existing.id, clean_type, amount_cents, clean_category,
            occurred_on, description, **payload,
        )
        message = f"Transaction mise à jour : {format_mad(amount_cents)}."
    else:
        repo.add_transaction(
            user.id, clean_type, amount_cents, clean_category,
            occurred_on, description, **payload,
        )
        message = f"Transaction enregistrée : {format_mad(amount_cents)}."
    st.toast(message, icon=":material/check_circle:")
    if on_saved:
        on_saved()
