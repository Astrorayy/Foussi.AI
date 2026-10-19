"""Prévisions : solde ou trésorerie projetés, opérations planifiées et scénarios.

Toutes les projections sont des estimations calculées à partir des données
enregistrées et des opérations planifiées. Aucune donnée n'est modifiée par les
simulations.
"""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from components import charts, layout
from components.metric_cards import NEGATIVE, NEUTRAL, POSITIVE
from components.session import require_user
from components.theme import resolve_theme
from components.widgets import demo_notice
from database import repositories as repo
from services import finance_engine as fe
from services import forecasting as fc
from services.categories import BUSINESS, expense_categories, income_categories
from services.formatting import format_date
from services.money import MoneyError, format_mad, parse_amount

SCENARIOS = [
    "Acheter un produit ou un équipement",
    "Recevoir un revenu supplémentaire",
    "Réduire une catégorie de dépenses",
    "Retarder un encaissement client",
    "Ajouter un paiement fournisseur",
]
HORIZONS = [30, 60, 90]

user = require_user()
theme = resolve_theme(user)
today = date.today()
is_business = user.profile == BUSINESS

layout.section("Prévisions", "Estimation de votre solde à venir : des projections, pas des certitudes.")
if user.is_demo:
    demo_notice()

transactions = repo.list_transactions(user.id)
pending = repo.list_planned(user.id)

horizon_col, help_col = st.columns([4, 1], vertical_alignment="bottom")
horizon = horizon_col.selectbox(
    "Horizon de projection", HORIZONS, index=0,
    format_func=lambda days: f"{days} prochains jours", key="fc_horizon",
)
with help_col:
    layout.help_popover(
        "Prévisions",
        "La projection part du solde actuel, retire la dépense moyenne quotidienne estimée "
        "sur vos derniers mois, puis ajoute ou retire les opérations planifiées.\n\n"
        "Le point le plus bas indique la pire position estimée sur l'horizon. Le simulateur "
        "teste une décision sans modifier vos données : seul l'ajout à la planification "
        "enregistre une opération future.",
    )

if not transactions and not pending:
    layout.empty_state(
        "Pas encore de données à projeter",
        "Enregistrez vos opérations passées et planifiez vos factures ou encaissements à venir.",
        "trend",
    )
    st.stop()

forecast = fc.forecast_balance(transactions, pending, today, horizon)

layout.kpi_grid([
    {
        "label": "Trésorerie actuelle" if is_business else "Solde actuel",
        "value": format_mad(forecast.current_balance_cents),
        "hint": f"Au {format_date(today)}", "icon": "wallet",
    },
    {
        "label": f"Prévu à J+{horizon}", "value": format_mad(forecast.end_balance_cents),
        "hint": "Estimation",
        "tone": POSITIVE if forecast.end_balance_cents >= forecast.current_balance_cents else NEGATIVE,
        "icon": "trend",
    },
    {
        "label": "Point le plus bas", "value": format_mad(forecast.min_balance_cents),
        "hint": f"Le {format_date(forecast.min_balance_date)}",
        "tone": NEGATIVE if forecast.min_balance_cents < 0 else NEUTRAL, "icon": "alert",
    },
    {
        "label": "Risque de solde négatif",
        "value": format_date(forecast.first_negative_date) if forecast.first_negative_date else "Aucun",
        "hint": f"Sur {horizon} jours (estimation)" if not forecast.first_negative_date else "Date estimée",
        "tone": NEGATIVE if forecast.first_negative_date else POSITIVE, "icon": "shield",
    },
])
st.caption(
    f"Fiabilité de l'estimation : {fc.CONFIDENCE_LABELS[forecast.confidence]} "
    f"({forecast.history_days} jour(s) d'historique)"
)

layout.section("Évolution du solde", "Historique observé, projection et opérations planifiées")
st.plotly_chart(
    charts.forecast_chart(forecast, None, theme), width="stretch", config=charts.CHART_CONFIG
)
with st.expander("Hypothèses de la projection", expanded=False):
    for item in forecast.assumptions:
        st.markdown(f"- {item}")
    st.caption("Hypothèses calculées par le moteur. Aucune garantie de résultat.")

if is_business:
    layout.section(
        "Trésorerie professionnelle",
        "Chiffre d'affaires, bénéfice et trésorerie sont trois indicateurs distincts",
    )
    report = fc.analyze_cash_flow(transactions, pending, today, horizon)
    layout.kpi_grid([
        {"label": "Chiffre d'affaires (30 j)", "value": format_mad(report.revenue_30d_cents), "hint": "Ventes encaissées enregistrées", "icon": "arrow-up"},
        {
            "label": "Bénéfice estimé (30 j)", "value": format_mad(report.profit_30d_cents),
            "hint": "Chiffre d'affaires moins charges",
            "tone": POSITIVE if report.profit_30d_cents >= 0 else NEGATIVE, "icon": "chart",
        },
        {"label": "Trésorerie actuelle", "value": format_mad(report.cash_cents), "hint": "Liquidités disponibles", "icon": "wallet"},
        {"label": f"Factures clients à recevoir (J+{horizon})", "value": format_mad(report.receivables_cents), "hint": f"En retard : {format_mad(report.overdue_receivables_cents)}", "icon": "calendar"},
        {"label": f"Factures fournisseurs à payer (J+{horizon})", "value": format_mad(report.payables_cents), "hint": f"En retard : {format_mad(report.overdue_payables_cents)}", "icon": "calendar"},
    ])
    if report.risk_date:
        layout.notice(
            "danger", "Risque de trésorerie insuffisante",
            f"Estimation : la trésorerie pourrait devenir négative le {format_date(report.risk_date)}.",
        )

layout.section("Opérations planifiées", "Factures, échéances et encaissements à venir")
col_form, col_list = st.columns([2, 3])
with col_form:
    with st.container(border=True):
        st.markdown("**Planifier une opération**")
        with st.form("planned_form", clear_on_submit=True):
            kind = st.radio(
                "Type", ["expense", "income"],
                format_func=lambda value: "Dépense ou paiement" if value == "expense" else "Revenu ou encaissement",
                horizontal=True, key="planned_kind",
            )
            amount = st.text_input("Montant (MAD)", placeholder="ex. 900", key="planned_amount")
            options = income_categories(user.profile) if kind == "income" else expense_categories(user.profile)
            category = st.selectbox("Catégorie", options, key="planned_category")
            planned_on = st.date_input(
                "Date prévue", value=today + timedelta(days=7), format="DD/MM/YYYY", key="planned_date"
            )
            description = st.text_input(
                "Libellé (facultatif)", max_chars=200, placeholder="ex. facture Client A",
                key="planned_description",
            )
            if st.form_submit_button("Ajouter à la planification", type="primary", icon=":material/add:"):
                try:
                    tx_type, cents, clean_category, on, clean_description = fe.validate_planned_input(
                        kind, amount, category, planned_on, description
                    )
                except fe.ValidationError as exc:
                    st.error(str(exc))
                else:
                    repo.add_planned(user.id, tx_type, cents, clean_category, on, clean_description)
                    st.toast("Opération planifiée.", icon=":material/check_circle:")
                    st.rerun()

with col_list:
    if not pending:
        layout.empty_state(
            "Aucune opération planifiée",
            "Les factures et échéances à venir apparaîtront ici et alimenteront la projection.",
            "calendar",
        )
    for item in pending:
        with st.container(border=True):
            left, right = st.columns([3, 2])
            sign = "+" if item.type == fe.INCOME else "−"
            left.markdown(f"**{item.description or item.category}**")
            left.markdown(
                f'<div class="sb-muted">{format_date(item.planned_on)} · {item.category}</div>',
                unsafe_allow_html=True,
            )
            right.markdown(
                f'<div class="sb-right sb-amount {"pos" if item.type == fe.INCOME else "neg"}">'
                f"{sign}{format_mad(item.amount_cents)}</div>",
                unsafe_allow_html=True,
            )
            done_label = "Marquer comme encaissée" if item.type == fe.INCOME else "Marquer comme payée"
            btn_done, btn_cancel = st.columns(2)
            if btn_done.button(done_label, key=f"done_{item.id}", icon=":material/check:", width="stretch"):
                repo.add_transaction(
                    user.id, item.type, item.amount_cents, item.category,
                    min(item.planned_on, today), item.description,
                )
                repo.set_planned_status(user.id, item.id, "done")
                st.toast("Enregistrée comme opération réelle.", icon=":material/check_circle:")
                st.rerun()
            if btn_cancel.button("Annuler", key=f"cancel_{item.id}", icon=":material/close:", width="stretch"):
                repo.set_planned_status(user.id, item.id, "cancelled")
                st.rerun()

layout.section(
    "Simulateur de scénarios",
    "Testez une décision : la simulation reste temporaire et ne modifie aucune donnée.",
)
scenario_name = st.selectbox("Scénario", SCENARIOS, key="sim_scenario")
scenario = None
error_message = None


def _amount_input(label: str, key: str) -> int | None:
    raw = st.text_input(label, placeholder="ex. 800", key=key)
    if not raw.strip():
        return None
    try:
        return parse_amount(raw)
    except MoneyError as exc:
        st.session_state["sim_error"] = str(exc)
        return None


st.session_state.pop("sim_error", None)
if scenario_name == "Acheter un produit ou un équipement":
    amount_cents = _amount_input("Montant de l'achat (MAD)", "sim_purchase_amount")
    offset = st.slider("Dans combien de jours ?", 1, horizon, 7, key="sim_purchase_day")
    if amount_cents and amount_cents > 0:
        scenario = fc.purchase_scenario(
            amount_cents, today + timedelta(days=offset), f"Achat de {format_mad(amount_cents)}"
        )
elif scenario_name == "Recevoir un revenu supplémentaire":
    amount_cents = _amount_input("Montant du revenu (MAD)", "sim_income_amount")
    offset = st.slider("Dans combien de jours ?", 1, horizon, 7, key="sim_income_day")
    if amount_cents and amount_cents > 0:
        scenario = fc.extra_income_scenario(
            amount_cents, today + timedelta(days=offset), f"Revenu de {format_mad(amount_cents)}"
        )
elif scenario_name == "Réduire une catégorie de dépenses":
    category = st.selectbox("Catégorie à réduire", expense_categories(user.profile), key="sim_cat")
    pct = st.slider("Réduction (%)", 5, 100, 10, step=5, key="sim_pct")
    daily = fc.category_daily_expense(transactions, category, today)
    st.caption(f"Dépense moyenne estimée : {format_mad(daily)} par jour pour « {category} ».")
    scenario = fc.reduce_category_scenario(transactions, category, today, pct)
elif scenario_name == "Retarder un encaissement client":
    incomes = [item for item in pending if item.type == fe.INCOME]
    if not incomes:
        layout.notice("info", "Aucun encaissement planifié", "Ajoutez-en un dans la section ci-dessus.")
    else:
        choices = {
            item.id: f"{item.description or item.category} · {format_mad(item.amount_cents)} le {format_date(item.planned_on)}"
            for item in incomes
        }
        chosen_id = st.selectbox("Encaissement à décaler", list(choices), format_func=choices.get, key="sim_delay_id")
        new_offset = st.slider("Nouvelle date (jours à partir d'aujourd'hui)", 1, horizon + 30, 20, key="sim_delay_day")
        chosen = next(item for item in incomes if item.id == chosen_id)
        scenario = fc.delay_receivable_scenario(chosen, today + timedelta(days=new_offset))
elif scenario_name == "Ajouter un paiement fournisseur":
    amount_cents = _amount_input("Montant du paiement (MAD)", "sim_supplier_amount")
    offset = st.slider("Dans combien de jours ?", 1, horizon, 5, key="sim_supplier_day")
    if amount_cents and amount_cents > 0:
        scenario = fc.supplier_payment_scenario(amount_cents, today + timedelta(days=offset))

if st.session_state.get("sim_error"):
    st.error(st.session_state["sim_error"])

if scenario is not None:
    result = fc.simulate(transactions, pending, today, horizon, scenario)
    impact = result.end_delta_cents
    layout.kpi_grid([
        {"label": f"Sans la décision (J+{horizon})", "value": format_mad(result.baseline.end_balance_cents), "hint": "Référence", "icon": "wallet"},
        {
            "label": f"Avec la décision (J+{horizon})", "value": format_mad(result.scenario.end_balance_cents),
            "hint": f"Impact : {format_mad(impact, sign=True)}",
            "tone": POSITIVE if impact >= 0 else NEGATIVE, "icon": "trend",
        },
        {
            "label": "Risque avec la décision",
            "value": format_date(result.scenario.first_negative_date) if result.scenario.first_negative_date else "Aucun",
            "hint": "Solde négatif estimé" if result.scenario.first_negative_date else "Solde positif estimé",
            "tone": NEGATIVE if result.scenario.first_negative_date else POSITIVE, "icon": "shield",
        },
    ])
    st.plotly_chart(
        charts.forecast_chart(result.baseline, result, theme),
        width="stretch", config=charts.CHART_CONFIG,
    )
    with st.expander("Hypothèses de la simulation", expanded=False):
        for item in result.scenario.assumptions:
            st.markdown(f"- {item}")
        st.caption(
            "La simulation est temporaire. Pour la conserver, ajoutez l'opération à la planification."
        )
