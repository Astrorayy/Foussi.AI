"""Transactions : tableau complet, filtres avancés, import/export et gestion.

Les filtres modifient réellement les requêtes. Les totaux affichés portent sur
l'ensemble des opérations filtrées, pas seulement sur la page visible.
"""

from __future__ import annotations

import importlib.util
from datetime import date

import streamlit as st

from components import layout
from components.session import require_user
from components.theme import resolve_theme
from components.transaction_form import transaction_form
from components.widgets import (
    CUSTOM_PERIOD, PERIOD_OPTIONS, demo_notice, period_label, resolve_period,
)
from database import repositories as repo
from services import categories
from services.csv_io import parse_transactions_csv, to_excel_bytes, transactions_frame
from services.finance_engine import EXPENSE, INCOME, PAYMENT_METHODS, TRANSFER
from services.formatting import format_date
from services.money import format_mad

TYPE_FILTERS = {"Tous les types": None, "Revenus": INCOME, "Dépenses": EXPENSE, "Transferts": TRANSFER}
STATUS_FILTERS = {"Tous les statuts": None, "Confirmée": "confirmed", "En attente": "pending"}
SORT_OPTIONS = {
    "Date (récent d'abord)": "date_desc",
    "Date (ancien d'abord)": "date_asc",
    "Montant (décroissant)": "amount_desc",
    "Montant (croissant)": "amount_asc",
    "Catégorie (A→Z)": "category",
    "Description (A→Z)": "description",
}
STATUS_LABELS = {"confirmed": ("Confirmée", "positive"), "pending": ("En attente", "warning")}
TYPE_BADGES = {
    INCOME: ("Revenu", "positive"),
    EXPENSE: ("Dépense", "negative"),
    TRANSFER: ("Transfert", "accent"),
}
EDIT_KEY = "tx_edit_id"

user = require_user()
resolve_theme(user)
today = date.today()

layout.section("Transactions", "Ajoutez, filtrez, analysez et exportez toutes vos opérations.")
if user.is_demo:
    demo_notice()

has_excel = importlib.util.find_spec("openpyxl") is not None
accounts = repo.list_accounts(user.id)
if not accounts:
    repo.ensure_default_account(user.id)
    accounts = repo.list_accounts(user.id)
account_names = {account.id: account.name for account in accounts}
custom_names = [item.name for item in repo.list_custom_categories(user.id)]
known_tags = repo.list_tags(user.id)

# --- Barre d'actions -------------------------------------------------------
action_new, action_import, action_help = st.columns([2.2, 2, 1], vertical_alignment="bottom")
with action_new:
    with st.popover("Nouvelle transaction", icon=":material/add:", width="stretch"):
        transaction_form(user, key="tx_page")
with action_import:
    with st.popover("Importer un CSV", icon=":material/upload_file:", width="stretch"):
        st.markdown("**Importer des transactions**")
        st.caption(
            "Colonnes : `date` et `montant` obligatoires, puis `type`, `categorie`, `description`, "
            "`compte`, `mode`, `statut`, `tags`. Séparateur `;` ou `,`."
        )
        uploaded = st.file_uploader("Fichier CSV", type=["csv"], key="tx_import_file")
        if uploaded is not None:
            result = parse_transactions_csv(
                uploaded.getvalue(), user.profile,
                known_accounts=[account.name for account in accounts],
            )
            if result.rows:
                st.success(f"{result.ok_count} ligne(s) prête(s) à importer.")
                st.markdown("\n".join(
                    f"- {row['occurred_on'].isoformat()} · {row['category']} · "
                    f"{format_mad(row['amount_cents'])} · {row['description'] or '—'}"
                    for row in result.rows[:6]
                ))
                if result.ok_count > 6:
                    st.caption(f"… et {result.ok_count - 6} autre(s).")
            if result.errors:
                st.error("; ".join(
                    f"ligne {error.line} : {error.message}" for error in result.errors[:5]
                ))
            if result.truncated:
                st.warning("Le fichier dépasse 1 000 lignes : seules les premières sont analysées.")
            if result.rows and st.button(
                f"Importer {result.ok_count} opération(s)", type="primary",
                icon=":material/check:", key="tx_import_confirm",
            ):
                inserted = repo.bulk_add_transactions(user.id, result.rows)
                st.toast(f"{inserted} transaction(s) importée(s).", icon=":material/check_circle:")
                st.rerun()
with action_help:
    layout.help_popover(
        "Transactions",
        "Chaque opération peut avoir un compte, un mode de paiement, un statut, des notes, "
        "des tags et une récurrence. Un transfert déplace de l'argent entre deux comptes "
        "sans compter comme revenu ni comme dépense.\n\n"
        "Les filtres se cumulent : période, type, catégorie, compte, mode de paiement, montant, "
        "statut, tag et recherche libre. Les quatre cartes de synthèse se recalculent sur les "
        "résultats filtrés, pas seulement sur la page affichée.",
    )

# --- Filtres ---------------------------------------------------------------
with st.container(border=True):
    st.markdown("**Filtres**")
    search_col, period_col, type_col, category_col = st.columns([2.4, 1.8, 1.4, 1.8])
    search = search_col.text_input(
        "Rechercher", placeholder="Description, catégorie, tiers ou note", key="txf_search"
    )
    period_choice = period_col.selectbox("Période", PERIOD_OPTIONS, key="txf_period")
    type_label = type_col.selectbox("Type", list(TYPE_FILTERS), key="txf_type")
    category_options = ["Toutes"] + list(dict.fromkeys(
        categories.income_categories(user.profile, custom_names)
        + categories.expense_categories(user.profile, custom_names)
    ))
    category_choice = category_col.selectbox("Catégorie", category_options, key="txf_category")

    if period_choice == CUSTOM_PERIOD:
        start_col, end_col, _ = st.columns([2, 2, 4])
        custom_start = start_col.date_input(
            "Du", value=today.replace(day=1), max_value=today, format="DD/MM/YYYY", key="txf_start"
        )
        custom_end = end_col.date_input(
            "Au", value=today, max_value=today, format="DD/MM/YYYY", key="txf_end"
        )
        period = resolve_period(period_choice, today, custom_start, custom_end)
    else:
        period = resolve_period(period_choice, today)

    with st.expander("Filtres avancés", expanded=False):
        row1 = st.columns(4)
        account_choice = row1[0].selectbox(
            "Compte", ["Tous"] + [account.name for account in accounts], key="txf_account"
        )
        payment_choice = row1[1].selectbox(
            "Mode de paiement", ["Tous", "Non précisé", *PAYMENT_METHODS], key="txf_payment"
        )
        status_choice = row1[2].selectbox("Statut", list(STATUS_FILTERS), key="txf_status")
        tag_choice = row1[3].selectbox("Tag", ["Tous", *known_tags], key="txf_tag")
        row2 = st.columns(4)
        min_text = row2[0].text_input("Montant minimum", placeholder="ex. 50", key="txf_min")
        max_text = row2[1].text_input("Montant maximum", placeholder="ex. 2000", key="txf_max")
        sort_label = row2[2].selectbox("Tri", list(SORT_OPTIONS), key="txf_sort")
        page_size = row2[3].selectbox("Lignes par page", [10, 15, 25, 50], key="txf_size")
        if st.button("Réinitialiser tous les filtres", icon=":material/filter_alt_off:", key="txf_reset"):
            for key in [key for key in list(st.session_state) if key.startswith("txf_")]:
                st.session_state.pop(key, None)
            st.session_state.pop("tx_page", None)
            st.rerun()


def _amount_filter(text: str) -> int | None:
    text = (text or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        return int(round(float(text) * 100))
    except ValueError:
        return None


filters = {
    "start": period.start,
    "end": period.end,
    "tx_type": TYPE_FILTERS[type_label],
    "category": None if category_choice == "Toutes" else category_choice,
    "search": search.strip() or None,
    "account_id": next((a.id for a in accounts if a.name == account_choice), None),
    "payment_method": "" if payment_choice == "Non précisé" else (
        None if payment_choice == "Tous" else payment_choice
    ),
    "status": STATUS_FILTERS[status_choice],
    "tag": None if tag_choice == "Tous" else tag_choice,
    "min_cents": _amount_filter(min_text),
    "max_cents": _amount_filter(max_text),
}

fingerprint = repr(filters)
if st.session_state.get("tx_fingerprint") != fingerprint:
    st.session_state["tx_fingerprint"] = fingerprint
    st.session_state["tx_page"] = 1

summary = repo.summarize_transactions(user.id, **filters)
layout.kpi_grid([
    {
        "label": "Revenus (filtrés)", "value": format_mad(summary["income_cents"]),
        "hint": period_label(period), "icon": "arrow-up",
    },
    {
        "label": "Dépenses (filtrées)", "value": format_mad(summary["expense_cents"]),
        "hint": period_label(period), "icon": "arrow-down",
    },
    {
        "label": "Solde net", "value": format_mad(summary["net_cents"], sign=True),
        "hint": "Revenus moins dépenses",
        "tone": "positive" if summary["net_cents"] >= 0 else "negative", "icon": "wallet",
    },
    {
        "label": "Opérations", "value": str(summary["count"]),
        "hint": "Sur l'ensemble des filtres", "icon": "receipt",
    },
])

page_size = st.session_state.get("txf_size", 15)
total = summary["count"]
pages = max(1, (total + page_size - 1) // page_size)
page = min(max(1, int(st.session_state.get("tx_page", 1))), pages)
rows = repo.list_transactions(
    user.id, **filters, sort=SORT_OPTIONS[sort_label],
    limit=page_size, offset=(page - 1) * page_size,
)

if total == 0:
    layout.empty_state(
        "Aucun résultat",
        "Modifiez la période, la recherche ou les filtres avancés pour retrouver vos opérations.",
        "search",
    )
else:
    tags_map = repo.tags_for_transactions(user.id, [row.id for row in rows])
    table_rows = []
    for item in rows:
        label, tone = TYPE_BADGES[item.type]
        status_label, status_tone = STATUS_LABELS.get(item.status, STATUS_LABELS["confirmed"])
        account_label = account_names.get(item.account_id, "—")
        if item.type == TRANSFER and item.transfer_account_id:
            account_label = f"{account_label} → {account_names.get(item.transfer_account_id, '—')}"
        table_rows.append([
            {"text": format_date(item.occurred_on), "mono": True},
            {
                "text": item.description or item.category,
                "sub": item.category if item.description else "",
                "tags": tags_map.get(item.id, []),
            },
            {"badge": (label, tone)},
            {"text": item.category, "mono": True},
            {"text": account_label},
            {"text": item.payment_method or "—"},
            {"badge": (status_label, status_tone)},
            {"amount": (item.amount_cents, item.type), "num": True},
        ])
    layout.table(
        ["Date", "Description", "Type", "Catégorie", "Compte", "Paiement", "Statut", "Montant"],
        table_rows,
        aligns=["", "", "", "", "", "", "", "right"],
        footer=f"{total} opération(s) · page {page} sur {pages}",
        min_width=1000,
    )

    nav_prev, nav_info, nav_next = st.columns([1, 4, 1])
    if nav_prev.button(
        "Précédent", icon=":material/chevron_left:", disabled=page <= 1,
        key="tx_prev", width="stretch",
    ):
        st.session_state["tx_page"] = page - 1
        st.rerun()
    nav_info.markdown(
        f'<div style="text-align:center" class="sb-muted">Page {page} / {pages} · '
        f"{page_size} lignes par page</div>",
        unsafe_allow_html=True,
    )
    if nav_next.button(
        "Suivant", icon=":material/chevron_right:", disabled=page >= pages,
        key="tx_next", width="stretch",
    ):
        st.session_state["tx_page"] = page + 1
        st.rerun()

    # --- Gestion : détails, modification, duplication, suppression --------
    layout.section("Gérer une opération", "Détails complets, duplication ou suppression avec confirmation")
    labels = {
        item.id: f"{format_date(item.occurred_on)} · {item.category} · {format_mad(item.amount_cents)}"
        + (f" · {item.description}" if item.description else "")
        for item in rows
    }
    selected = st.selectbox(
        "Choisir une opération de la page", list(labels), format_func=labels.get, key="tx_selected"
    )
    detail_col, edit_col, dup_col, del_col = st.columns(4)
    with detail_col:
        with st.popover("Consulter les détails", icon=":material/visibility:", width="stretch"):
            item = repo.get_transaction(user.id, selected)
            if item is not None:
                item_tags = [tag["name"] for tag in repo.get_transaction_tags(user.id, item.id)]
                transfer_line = (
                    f"- **Compte crédité** : {account_names.get(item.transfer_account_id, '—')}\n"
                    if item.transfer_account_id else ""
                )
                st.markdown(
                    f"- **Date** : {format_date(item.occurred_on)}\n"
                    f"- **Type** : {TYPE_BADGES[item.type][0]}\n"
                    f"- **Catégorie** : {item.category}\n"
                    f"- **Montant** : {format_mad(item.amount_cents)}\n"
                    f"- **Compte** : {account_names.get(item.account_id, '—')}\n"
                    f"{transfer_line}"
                    f"- **Mode de paiement** : {item.payment_method or '—'}\n"
                    f"- **Statut** : {STATUS_LABELS.get(item.status, STATUS_LABELS['confirmed'])[0]}\n"
                    f"- **Tiers** : {item.counterparty or '—'}\n"
                    f"- **Tags** : {', '.join(item_tags) if item_tags else '—'}\n"
                    f"- **Récurrente** : {'oui · ' + item.recurrence if item.is_recurring else 'non'}\n"
                    f"- **Description** : {item.description or '—'}\n"
                    f"- **Notes** : {item.notes or '—'}"
                )
    with edit_col:
        if st.button("Modifier", icon=":material/edit:", key="tx_edit", width="stretch"):
            st.session_state[EDIT_KEY] = selected
            st.rerun()
    with dup_col:
        if st.button("Dupliquer", icon=":material/content_copy:", key="tx_dup", width="stretch"):
            if repo.duplicate_transaction(user.id, selected):
                st.toast("Opération dupliquée (même date).", icon=":material/check_circle:")
                st.rerun()
    with del_col:
        with st.popover("Supprimer", icon=":material/delete:", width="stretch"):
            st.warning("Cette action est définitive.")
            confirm = st.checkbox("Je confirme la suppression", key="tx_delete_confirm")
            if st.button(
                "Supprimer définitivement", type="primary",
                disabled=not confirm, key="tx_delete",
            ):
                if repo.delete_transaction(user.id, selected):
                    st.session_state.pop(EDIT_KEY, None)
                    st.toast("Opération supprimée.", icon=":material/delete:")
                    st.rerun()

    # --- Export des opérations filtrées -----------------------------------
    export_rows = repo.list_transactions(user.id, **filters, sort=SORT_OPTIONS[sort_label])
    if export_rows:
        export_tags = repo.tags_for_transactions(user.id, [item.id for item in export_rows])
        frame = transactions_frame(export_rows, export_tags, account_names)
        with st.expander(f"Exporter les {len(export_rows)} opération(s) filtrées", expanded=False):
            export_col_csv, export_col_xlsx, _ = st.columns([1.4, 1.4, 2.2])
            export_col_csv.download_button(
                "Télécharger en CSV",
                data=frame.to_csv(index=False, sep=";").encode("utf-8-sig"),
                file_name=f"smartbudget_transactions_{today.isoformat()}.csv",
                mime="text/csv", icon=":material/download:", width="stretch",
            )
            if has_excel:
                export_col_xlsx.download_button(
                    "Télécharger en Excel",
                    data=to_excel_bytes(frame),
                    file_name=f"smartbudget_transactions_{today.isoformat()}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    icon=":material/download:", width="stretch",
                )
            else:
                export_col_xlsx.caption("Excel indisponible : installez `openpyxl`.")

# --- Modification en cours -------------------------------------------------
if EDIT_KEY in st.session_state:
    existing = repo.get_transaction(user.id, st.session_state[EDIT_KEY])
    if existing is None:
        st.session_state.pop(EDIT_KEY, None)
    else:
        with st.container(border=True):
            st.markdown(f"**Modifier l'opération du {format_date(existing.occurred_on)}**")
            transaction_form(
                user, key="tx_page_edit", existing=existing,
                on_saved=lambda: st.session_state.pop(EDIT_KEY, None),
            )
            if st.button("Fermer", key="tx_edit_close", icon=":material/close:"):
                st.session_state.pop(EDIT_KEY, None)
                st.rerun()
