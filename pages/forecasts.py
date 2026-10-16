"""Prévisions : solde ou trésorerie projetés, opérations planifiées et simulateur de scénarios."""

from __future__ import annotations

from datetime import date, timedelta

import streamlit as st

from components import charts
from components.metric_cards import NEGATIVE, NEUTRAL, POSITIVE, metric_card
from components.session import require_user
from components.widgets import alert_block, demo_notice, empty_state, page_header, section_title
from database import repositories as repo
from services import finance_engine as fe
from services import forecasting as fc
from services.analytics import Alert
from services.categories import BUSINESS, expense_categories, income_categories
from services.formatting import format_date
from services.money import format_mad, parse_amount, MoneyError

SCENARIOS = [
    "Acheter un produit",
    "Recevoir un revenu",
    "Réduire une catégorie de dépenses",
    "Retarder un encaissement client",
    "Ajouter un paiement fournisseur",
]
HORIZONS = [30, 60, 90]

user = require_user()
today = date.today()
is_business = user.profile == BUSINESS
page_header(
    "Prévisions",
    "Estimations de votre solde à venir. Ce sont des projections, pas des certitudes.",
)
if user.is_demo:
    demo_notice()

transactions = repo.list_transactions(user.id)
pending = repo.list_planned(user.id)

horizon = st.selectbox("Horizon", HORIZONS, index=0, format_func=lambda d: f"{d} prochains jours", key="fc_horizon")
forecast = fc.forecast_balance(transactions, pending, today, horizon)

if not transactions and not pending:
    empty_state(
        "Pas encore de données à projeter",
        "Enregistrez vos opérations passées et planifiez vos factures ou encaissements à venir.",
    )
else:
    cards = st.columns(4)
    with cards[0]:
        metric_card("Solde actuel" if not is_business else "Trésorerie actuelle",
                    format_mad(forecast.current_balance_cents), f"Au {format_date(today)}", NEUTRAL)
    with cards[1]:
        metric_card(f"Prévu à J+{horizon}", format_mad(forecast.end_balance_cents),
                    "Estimation",
                    POSITIVE if forecast.end_balance_cents >= forecast.current_balance_cents else NEGATIVE)
    with cards[2]:
        metric_card("Point le plus bas", format_mad(forecast.min_balance_cents),
                    f"Le {format_date(forecast.min_balance_date)}",
                    NEGATIVE if forecast.min_balance_cents < 0 else NEUTRAL)
    with cards[3]:
        if forecast.first_negative_date:
            metric_card("Risque détecté", format_date(forecast.first_negative_date),
                        "Solde négatif estimé", NEGATIVE)
        else:
            metric_card("Risque détecté", "Aucun", "Sur cet horizon (estimation)", POSITIVE)

    st.caption(f"Fiabilité de l'estimation : {fc.CONFIDENCE_LABELS[forecast.confidence]} "
               f"({forecast.history_days} jour(s) d'historique)")

    section_title("Évolution du solde", "Historique observé, projection et opérations planifiées")

    st.plotly_chart(charts.forecast_chart(forecast), width="stretch", config=charts.CHART_CONFIG)

    with st.expander("Hypothèses de la projection"):
        for item in forecast.assumptions:
            st.markdown(f"- {item}")

    if is_business:
        section_title("Trésorerie professionnelle", "Chiffre d'affaires, bénéfice et trésorerie sont trois indicateurs distincts")
        report = fc.analyze_cash_flow(transactions, pending, today, horizon)
        flow_cards = st.columns(3)
        with flow_cards[0]:
            metric_card("Chiffre d'affaires (30 j)", format_mad(report.revenue_30d_cents),
                        "Ventes encaissées, enregistrées", NEUTRAL)
        with flow_cards[1]:
            metric_card("Bénéfice estimé (30 j)", format_mad(report.profit_30d_cents),
                        "Chiffre d'affaires moins charges",
                        POSITIVE if report.profit_30d_cents >= 0 else NEGATIVE)
        with flow_cards[2]:
            metric_card("Trésorerie actuelle", format_mad(report.cash_cents),
                        "Liquidités disponibles", NEUTRAL)
        pay_cards = st.columns(2)
        with pay_cards[0]:
            metric_card(f"Factures clients à recevoir (J+{horizon})", format_mad(report.receivables_cents),
                        f"En retard : {format_mad(report.overdue_receivables_cents)}", NEUTRAL)
        with pay_cards[1]:
            metric_card(f"Factures fournisseurs à payer (J+{horizon})", format_mad(report.payables_cents),
                        f"En retard : {format_mad(report.overdue_payables_cents)}", NEUTRAL)
        if report.risk_date:
            alert_block([Alert(
                "danger", "Risque de trésorerie insuffisante",
                f"Estimation : la trésorerie pourrait devenir négative le {format_date(report.risk_date)}.",
            )])

section_title("Opérations planifiées", "Factures, échéances et encaissements à venir")
col_form, col_list = st.columns([2, 3])
with col_form:
    with st.form("planned_form", clear_on_submit=True):
        kind = st.radio("Type", ["expense", "income"],
                        format_func=lambda v: "Dépense ou paiement" if v == "expense" else "Revenu ou encaissement",
                        horizontal=True, key="planned_kind")
        amount = st.text_input("Montant (MAD)", placeholder="ex. 900")
        options = income_categories(user.profile) if kind == "income" else expense_categories(user.profile)
        category = st.selectbox("Catégorie", options)
        planned_on = st.date_input("Date prévue", value=today + timedelta(days=7), format="DD/MM/YYYY")
        description = st.text_input("Libellé (facultatif)", max_chars=200, placeholder="ex. facture Client A")
        if st.form_submit_button("Ajouter à la planification", type="primary"):
            try:
                tx_type, cents, clean_category, on, clean_description = fe.validate_planned_input(
                    kind, amount, category, planned_on, description)
            except fe.ValidationError as exc:
                st.error(str(exc))
            else:
                repo.add_planned(user.id, tx_type, cents, clean_category, on, clean_description)
                st.toast("Opération planifiée.", icon="📅")
                st.rerun()

with col_list:
    if not pending:
        empty_state("Aucune opération planifiée", "Les factures et échéances à venir apparaîtront ici.")
    for item in pending:
        with st.container(border=True):
            left, right = st.columns([3, 2])
            sign = "+" if item.type == "income" else "−"
            left.markdown(f"**{item.description or item.category}**")
            left.caption(f"{format_date(item.planned_on)} · {item.category}")
            right.markdown(f"<div class='sb-right'>{sign}{format_mad(item.amount_cents)}</div>",
                           unsafe_allow_html=True)
            done_label = "Marquer comme encaissée" if item.type == "income" else "Marquer comme payée"
            btn_done, btn_cancel = st.columns(2)
            if btn_done.button(done_label, key=f"done_{item.id}"):
                repo.add_transaction(user.id, item.type, item.amount_cents, item.category,
                                     min(item.planned_on, today), item.description)
                repo.set_planned_status(user.id, item.id, "done")
                st.toast("Enregistrée comme opération réelle.", icon="✅")
                st.rerun()
            if btn_cancel.button("Annuler", key=f"cancel_{item.id}"):
                repo.set_planned_status(user.id, item.id, "cancelled")
                st.rerun()

section_title("Simulateur de scénarios",
              "Testez l'effet d'une décision. Aucune donnée n'est modifiée : la simulation reste temporaire.")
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
if scenario_name == "Acheter un produit":
    amount_cents = _amount_input("Montant de l'achat (MAD)", "sim_purchase_amount")
    offset = st.slider("Dans combien de jours ?", 1, horizon, 7, key="sim_purchase_day")
    if amount_cents and amount_cents > 0:
        scenario = fc.purchase_scenario(amount_cents, today + timedelta(days=offset), f"Achat de {format_mad(amount_cents)}")
elif scenario_name == "Recevoir un revenu":
    amount_cents = _amount_input("Montant du revenu (MAD)", "sim_income_amount")
    offset = st.slider("Dans combien de jours ?", 1, horizon, 7, key="sim_income_day")
    if amount_cents and amount_cents > 0:
        scenario = fc.extra_income_scenario(amount_cents, today + timedelta(days=offset), f"Revenu de {format_mad(amount_cents)}")
elif scenario_name == "Réduire une catégorie de dépenses":
    category = st.selectbox("Catégorie à réduire", expense_categories(user.profile), key="sim_cat")
    pct = st.slider("Réduction (%)", 5, 100, 10, step=5, key="sim_pct")
    daily = fc.category_daily_expense(transactions, category, today)
    st.caption(f"Dépense moyenne estimée : {format_mad(daily)} par jour pour « {category} ».")
    scenario = fc.reduce_category_scenario(transactions, category, today, pct)
elif scenario_name == "Retarder un encaissement client":
    incomes = [p for p in pending if p.type == "income"]
    if not incomes:
        st.info("Aucun encaissement planifié. Ajoutez-en un dans la section ci-dessus.")
    else:
        choices = {p.id: f"{p.description or p.category} · {format_mad(p.amount_cents)} le {format_date(p.planned_on)}" for p in incomes}
        chosen_id = st.selectbox("Encaissement à décaler", list(choices), format_func=choices.get, key="sim_delay_id")
        new_offset = st.slider("Nouvelle date (jours à partir d'aujourd'hui)", 1, horizon + 30, 20, key="sim_delay_day")
        chosen = next(p for p in incomes if p.id == chosen_id)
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
    cards = st.columns(3)
    with cards[0]:
        metric_card(f"Sans la décision (J+{horizon})", format_mad(result.baseline.end_balance_cents), None, NEUTRAL)
    with cards[1]:
        metric_card(f"Avec la décision (J+{horizon})", format_mad(result.scenario.end_balance_cents),
                    f"Impact : {format_mad(impact, sign=True)}",
                    POSITIVE if impact >= 0 else NEGATIVE)
    with cards[2]:
        risk = result.scenario.first_negative_date
        metric_card("Risque avec la décision", format_date(risk) if risk else "Aucun",
                    "Solde négatif estimé" if risk else "Solde positif estimé",
                    NEGATIVE if risk else POSITIVE)
    st.plotly_chart(charts.forecast_chart(result.baseline, result), width="stretch", config=charts.CHART_CONFIG)
    with st.expander("Hypothèses de la simulation"):
        for item in result.scenario.assumptions:
            st.markdown(f"- {item}")
        st.markdown("- La simulation est temporaire. Pour la conserver, ajoutez l'opération à la planification ci-dessus.")
