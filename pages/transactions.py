"""Transactions : ajout, modification, suppression avec confirmation, recherche et filtres."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from components.session import require_user
from components.transaction_form import transaction_form
from components.widgets import demo_notice, empty_state, page_header, period_selector
from database import repositories as repo
from services import categories
from services.finance_engine import EXPENSE, INCOME
from services.formatting import format_date
from services.money import format_mad

EDIT_KEY = "edit_tx_id"
TYPE_FILTERS = {"Tous": None, "Revenus": INCOME, "Dépenses": EXPENSE}

user = require_user()
today = date.today()
page_header("Transactions", "Ajoutez, modifiez et retrouvez toutes vos opérations enregistrées.")
if user.is_demo:
    demo_notice()

edit_id = st.session_state.get(EDIT_KEY)
existing = repo.get_transaction(user.id, edit_id) if edit_id else None
if edit_id and existing is None:
    st.session_state.pop(EDIT_KEY, None)

all_transactions = repo.list_transactions(user.id)
with st.expander(
    "Modifier la transaction" if existing else "＋ Ajouter une transaction",
    expanded=existing is not None or not all_transactions,
):
    transaction_form(
        user,
        key="transactions_page",
        existing=existing,
        on_saved=lambda: st.session_state.pop(EDIT_KEY, None),
    )

period = period_selector(today)
search_col, type_col, category_col = st.columns([3, 2, 2])
search = search_col.text_input("Rechercher", placeholder="Description ou catégorie")
type_label = type_col.selectbox("Type", list(TYPE_FILTERS))
category_choice = category_col.selectbox("Catégorie", ["Toutes"] + categories.category_options(user.profile))

rows = repo.list_transactions(
    user.id,
    start=period.start,
    end=period.end,
    tx_type=TYPE_FILTERS[type_label],
    category=None if category_choice == "Toutes" else category_choice,
    search=search.strip() or None,
)

if not all_transactions:
    empty_state("Aucune transaction pour le moment", "Ajoutez votre premier revenu ou dépense ci-dessus.")
elif not rows:
    empty_state("Aucun résultat", "Modifiez la période ou les filtres pour retrouver vos opérations.")
else:
    total_income = sum(t.amount_cents for t in rows if t.type == INCOME)
    total_expense = sum(t.amount_cents for t in rows if t.type == EXPENSE)
    st.caption(
        f"{len(rows)} opération(s) · revenus {format_mad(total_income)} · dépenses {format_mad(total_expense)}"
    )
    frame = pd.DataFrame([
        {
            "Date": format_date(t.occurred_on),
            "Type": "Revenu" if t.type == INCOME else "Dépense",
            "Catégorie": t.category,
            "Description": t.description or "—",
            "Montant": format_mad(t.amount_cents if t.type == INCOME else -t.amount_cents, sign=True),
        }
        for t in rows
    ])
    st.dataframe(frame, hide_index=True, width="stretch")

    st.markdown("#### Modifier ou supprimer")
    labels = {
        t.id: f"{format_date(t.occurred_on)} · {t.category} · {format_mad(t.amount_cents)}"
        + (f" · {t.description}" if t.description else "")
        for t in rows
    }
    selected = st.selectbox("Choisir une opération", list(labels), format_func=labels.get, key="tx_selected")
    if st.button("Modifier cette opération"):
        st.session_state[EDIT_KEY] = selected
        st.rerun()

    with st.expander("Supprimer cette opération"):
        confirm = st.checkbox("Je confirme la suppression définitive de cette opération", key="tx_confirm")
        if st.button("Supprimer", type="primary", disabled=not confirm, key="tx_delete"):
            if repo.delete_transaction(user.id, selected):
                st.session_state.pop(EDIT_KEY, None)
                st.toast("Opération supprimée.", icon="🗑️")
                st.rerun()
