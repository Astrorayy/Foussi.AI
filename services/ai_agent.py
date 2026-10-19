"""Assistant financier : outils Python autorisés et appels contrôlés au modèle de langage.

Principes :
- Le modèle ne calcule jamais de montant. Chaque chiffre vient d'un outil Python.
- Les outils sont en lecture seule : aucune donnée n'est modifiée par l'assistant.
- Seuls les outils listés ci-dessous peuvent être exécutés, quel que soit le message du modèle.
- Sans clé API, un mode démonstration répond avec les mêmes calculs, sans IA générative.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable, Sequence

from database import repositories as repo
from services import finance_engine as fe
from services import forecasting as fc
from services.categories import BUSINESS, expense_categories, profile_label
from services.config import DEFAULT_MODEL
from services.formatting import format_date, format_percent
from services.llm_client import AnthropicClient, LLMError
from services.models import User
from services.money import MoneyError, format_mad, parse_amount, require_positive

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 5
HISTORY_LIMIT = 10
MAX_QUESTION_LENGTH = 500
MAX_TOKENS = 4096  # marge pour la réflexion adaptative des modèles Claude récents
FORECAST_HORIZONS = (30, 60, 90)
DEMO_NOTICE = (
    "_Mode démonstration : aucune clé API n'est configurée. Cette réponse est calculée localement "
    "par l'application. Ajoutez ANTHROPIC_API_KEY dans le fichier .env pour obtenir une explication personnalisée._"
)


class AgentError(Exception):
    """Erreur de l'assistant. Le message est destiné à l'utilisateur."""


@dataclass(frozen=True)
class AgentReply:
    text: str
    mode: str
    tools_used: tuple[str, ...]


@dataclass(frozen=True)
class Snapshot:
    profile: str
    today: date
    transactions: Sequence
    planned: Sequence
    budgets: Sequence
    goals: Sequence
    month: fe.Period


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    schema: dict[str, Any]
    handler: Callable[[Snapshot, dict[str, Any]], dict[str, Any]]
    profiles: frozenset[str] | None = None

    def available_for(self, profile: str) -> bool:
        return self.profiles is None or profile in self.profiles


def _m(cents: int) -> str:
    return format_mad(cents)


def _scope(snap: Snapshot, value: Any) -> fe.Period:
    if value == "30_jours":
        return fe.Period(snap.today - timedelta(days=29), snap.today)
    if value == "3_mois":
        return fe.Period(fe.shift_months(snap.today, -2), snap.today)
    return snap.month


def _get_summary(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    now = fe.totals(snap.transactions, snap.month)
    before = fe.totals(snap.transactions, fe.previous_period(snap.month))
    balance = fe.current_balance(snap.transactions, snap.today)
    forecast = fc.forecast_balance(snap.transactions, snap.planned, snap.today, 30)
    variation = fe.variation_pct(now.expense_cents, before.expense_cents)
    resume = [
        f"Fait : ce mois-ci, revenus de {_m(now.income_cents)} et dépenses de {_m(now.expense_cents)}, "
        f"soit une différence de {_m(now.net_cents)}.",
        f"Fait : solde actuel de {_m(balance)}.",
        f"Estimation : solde prévu dans 30 jours de {_m(forecast.end_balance_cents)}.",
    ]
    if variation is not None:
        resume.append(f"Fait : dépenses {format_percent(variation, signed=True)} par rapport au mois précédent.")
    if not snap.transactions:
        resume.append("Aucune transaction enregistrée : ajoutez vos opérations pour obtenir une analyse.")
    return {"resume": resume, "solde_actuel": _m(balance), "solde_prevu_30_jours": _m(forecast.end_balance_cents)}


def _analyze_expenses(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    period = _scope(snap, args.get("periode"))
    previous = fe.previous_period(period)
    total = fe.totals(snap.transactions, period).expense_cents
    categories = fe.totals_by_category(snap.transactions, fe.EXPENSE, period)
    top = [
        f"{c.category} : {_m(c.amount_cents)} ({format_percent(c.share * 100)})"
        for c in categories[:5]
    ]
    rises = [
        f"{c.category} : +{_m(c.delta_cents)} (contre {_m(c.previous_cents)})"
        for c in fe.category_changes(snap.transactions, period, previous)
        if c.delta_cents > 0
    ][:3]
    resume = []
    if not categories:
        resume.append("Aucune dépense enregistrée sur cette période.")
    else:
        resume.append(f"Fait : dépenses de {_m(total)} sur la période. Principales catégories : " + " ; ".join(top) + ".")
    if rises:
        resume.append("Fait : plus fortes hausses par rapport à la période précédente : " + " ; ".join(rises) + ".")
    return {"resume": resume, "periode": f"du {format_date(period.start)} au {format_date(period.end)}", "categories": top, "hausses": rises}


def _get_budget_status(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    statuses = fe.budget_statuses(snap.budgets, snap.transactions, snap.month)
    if not statuses:
        return {"resume": ["Aucun budget défini pour ce mois. Vous pouvez en créer dans la page Budgets."], "budgets": []}
    lines = []
    for s in statuses:
        line = (
            f"{s.category} : {_m(s.spent_cents)} dépensés sur {_m(s.planned_cents)} "
            f"({format_percent(s.rate)})"
        )
        line += f", dépassement de {_m(-s.remaining_cents)}" if s.level == "over" else f", reste {_m(s.remaining_cents)}"
        lines.append(line)
    return {"resume": [f"Fait : {line}." for line in lines], "budgets": lines}


def _suggest_budget(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    category = str(args.get("categorie") or "").strip()
    if not category:
        return {"erreur": "Précisez la catégorie concernée, par exemple « Loisirs »."}
    average = fe.average_monthly_spending(snap.transactions, category, snap.today, 3)
    resume = [f"Fait : dépense mensuelle moyenne en « {category} » sur les trois derniers mois : {_m(average)}."]
    if average == 0:
        resume.append("Historique insuffisant dans cette catégorie pour proposer un montant.")
    else:
        resume.append(
            f"Recommandation : un budget de {_m(average * 9 // 10)} (environ 10 % sous la moyenne) "
            "demande un effort modéré et reste réaliste."
        )
    existing = next((b for b in snap.budgets if b.category == category), None)
    if existing:
        resume.append(f"Fait : budget actuel pour ce mois : {_m(existing.planned_cents)}.")
    return {"resume": resume, "moyenne_mensuelle": _m(average)}


def _get_goal_status(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    if not snap.goals:
        return {"resume": ["Aucun objectif d'épargne défini. Vous pouvez en créer dans la page Objectifs."]}
    resume = []
    for goal in snap.goals:
        p = fe.goal_progress(goal, snap.today)
        if p.status == fe.GOAL_STATUS_REACHED:
            resume.append(f"Fait : objectif « {p.name} » atteint ({_m(p.saved_cents)}).")
        elif p.status == fe.GOAL_STATUS_OVERDUE:
            resume.append(
                f"Fait : objectif « {p.name} » en retard. Reste {_m(p.remaining_cents)} (échéance {format_date(p.deadline)})."
            )
        else:
            resume.append(
                f"Fait : « {p.name} » : {_m(p.saved_cents)} sur {_m(p.target_cents)} ({format_percent(p.progress_pct)}). "
                f"Épargne nécessaire : {_m(p.monthly_needed_cents)} par mois jusqu'au {format_date(p.deadline)}."
            )
    return {"resume": resume}


def _forecast_balance(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    horizon = _horizon(args.get("horizon_jours"))
    result = fc.forecast_balance(snap.transactions, snap.planned, snap.today, horizon)
    resume = [
        f"Fait : solde actuel de {_m(result.current_balance_cents)}.",
        f"Estimation : solde prévu à {horizon} jours de {_m(result.end_balance_cents)}. "
        f"Point le plus bas : {_m(result.min_balance_cents)} le {format_date(result.min_balance_date)}.",
    ]
    if result.first_negative_date:
        resume.append(f"Risque (estimation) : solde négatif possible à partir du {format_date(result.first_negative_date)}.")
    else:
        resume.append("Aucun solde négatif estimé sur cet horizon (hypothèse).")
    resume.append(f"Fiabilité de l'estimation : {fc.CONFIDENCE_LABELS[result.confidence].lower()}.")
    return {"resume": resume, "hypotheses": list(result.assumptions)}


def _simulate_transaction(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    try:
        amount = require_positive(parse_amount(args.get("montant")))
    except MoneyError as exc:
        return {"erreur": str(exc)}
    try:
        offset = min(max(int(args.get("dans_jours", 1)), 1), 90)
    except (TypeError, ValueError):
        offset = 1
    is_income = str(args.get("sens", "depense")).lower() in ("revenu", "income")
    on = snap.today + timedelta(days=offset)
    horizon = max(30, offset)
    scenario = (
        fc.extra_income_scenario(amount, on) if is_income else fc.purchase_scenario(amount, on)
    )
    result = fc.simulate(snap.transactions, snap.planned, snap.today, horizon, scenario)
    kind = "revenu" if is_income else "dépense"
    resume = [
        f"Simulation (aucune donnée modifiée) : {kind} de {_m(amount)} le {format_date(on)}.",
        f"Estimation : solde prévu à J+{horizon} sans cette opération : {_m(result.baseline.end_balance_cents)} ; "
        f"avec : {_m(result.scenario.end_balance_cents)}.",
    ]
    if result.scenario.first_negative_date and not result.baseline.first_negative_date:
        resume.append(
            f"Attention (estimation) : cette {kind} ferait passer le solde sous zéro le "
            f"{format_date(result.scenario.first_negative_date)}."
        )
    elif result.baseline.first_negative_date:
        resume.append("Le solde pourrait déjà être négatif sans cette opération (estimation).")
    else:
        resume.append("Le solde resterait positif sur cette projection (hypothèse, sans garantie).")
    return {"resume": resume, "hypotheses": list(result.scenario.assumptions)}


def _analyze_cash_flow(snap: Snapshot, args: dict[str, Any]) -> dict[str, Any]:
    report = fc.analyze_cash_flow(snap.transactions, snap.planned, snap.today, 30)
    resume = [
        f"Fait : trésorerie actuelle de {_m(report.cash_cents)}.",
        f"Fait (30 derniers jours) : chiffre d'affaires des ventes de {_m(report.revenue_30d_cents)}, "
        f"charges de {_m(report.expenses_30d_cents)}, bénéfice estimé de {_m(report.profit_30d_cents)}.",
        f"Planifié (30 jours) : à encaisser {_m(report.receivables_cents)} ; à payer {_m(report.payables_cents)}.",
    ]
    if report.overdue_receivables_cents or report.overdue_payables_cents:
        resume.append(
            f"En retard : {_m(report.overdue_receivables_cents)} à encaisser et "
            f"{_m(report.overdue_payables_cents)} à payer."
        )
    resume.append(
        f"Estimation : trésorerie prévue à 30 jours de {_m(report.projected_cash_cents)} ; "
        f"point bas {_m(report.lowest_cash_cents)} le {format_date(report.lowest_cash_date)}."
    )
    if report.risk_date:
        resume.append(f"Risque (estimation) de trésorerie insuffisante à partir du {format_date(report.risk_date)}.")
    return {"resume": resume}


def _horizon(value: Any) -> int:
    try:
        horizon = int(value)
    except (TypeError, ValueError):
        return 30
    return horizon if horizon in FORECAST_HORIZONS else 30


_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "get_financial_summary",
        "Résumé du mois : revenus, dépenses, solde actuel et solde prévu à 30 jours.",
        {"type": "object", "properties": {}},
        _get_summary,
    ),
    ToolSpec(
        "analyze_expenses",
        "Répartition des dépenses par catégorie et hausses par rapport à la période précédente.",
        {"type": "object", "properties": {
            "periode": {"type": "string", "enum": ["mois", "30_jours", "3_mois"]},
        }},
        _analyze_expenses,
    ),
    ToolSpec(
        "get_budget_status",
        "État des budgets du mois : montant prévu, dépensé, reste et dépassements.",
        {"type": "object", "properties": {}},
        _get_budget_status,
    ),
    ToolSpec(
        "suggest_budget",
        "Montant de budget suggéré pour une catégorie, à partir de la moyenne des trois derniers mois.",
        {"type": "object", "properties": {
            "categorie": {"type": "string", "description": "Nom exact de la catégorie."},
        }, "required": ["categorie"]},
        _suggest_budget,
    ),
    ToolSpec(
        "get_goal_status",
        "Progression des objectifs d'épargne et épargne mensuelle nécessaire.",
        {"type": "object", "properties": {}},
        _get_goal_status,
    ),
    ToolSpec(
        "forecast_balance",
        "Prévision du solde à 30, 60 ou 90 jours, avec hypothèses et risque de solde négatif.",
        {"type": "object", "properties": {
            "horizon_jours": {"type": "integer", "enum": list(FORECAST_HORIZONS)},
        }},
        _forecast_balance,
    ),
    ToolSpec(
        "simulate_transaction",
        "Simule l'effet d'une dépense ou d'un revenu sur le solde. Lecture seule : rien n'est enregistré.",
        {"type": "object", "properties": {
            "montant": {"type": "string", "description": "Montant en MAD, par exemple 800 ou 800,50."},
            "sens": {"type": "string", "enum": ["depense", "revenu"]},
            "dans_jours": {"type": "integer", "minimum": 1, "maximum": 90},
        }, "required": ["montant"]},
        _simulate_transaction,
    ),
    ToolSpec(
        "analyze_cash_flow",
        "Trésorerie d'une activité professionnelle : factures à encaser et à payer, chiffre d'affaires, bénéfice et risques.",
        {"type": "object", "properties": {}},
        _analyze_cash_flow,
        profiles=frozenset({BUSINESS}),
    ),
)


def available_tools(profile: str) -> dict[str, ToolSpec]:
    return {tool.name: tool for tool in _TOOLS if tool.available_for(profile)}


def build_snapshot(user: User, today: date) -> Snapshot:
    return Snapshot(
        profile=user.profile,
        today=today,
        transactions=tuple(repo.list_transactions(user.id)),
        planned=tuple(repo.list_planned(user.id, status=None)),
        budgets=tuple(repo.list_budgets(user.id, fe.month_key(today))),
        goals=tuple(repo.list_goals(user.id)),
        month=fe.month_period(today),
    )


def execute_tool(name: str, args: Any, snap: Snapshot, tools: dict[str, ToolSpec]) -> dict[str, Any]:
    tool = tools.get(name)
    if tool is None:
        return {"erreur": "Outil non autorisé pour ce profil."}
    if not isinstance(args, dict):
        args = {}
    try:
        return tool.handler(snap, args)
    except Exception:
        logger.exception("Échec de l'outil %s", name)
        return {"erreur": "Le calcul n'a pas pu être effectué. Vérifiez vos données."}


def _system_prompt(snap: Snapshot, style: str = "balanced") -> str:
    lengths = {
        "concise": "- Réponds en français, simplement, sans jargon, en 80 mots au maximum.",
        "balanced": "- Réponds en français, simplement, sans jargon, en 150 mots au maximum sauf demande de détail.",
        "detailed": "- Réponds en français, simplement, sans jargon, en 250 mots au maximum, en structurant l'analyse.",
    }
    return (
        "Tu es l'assistant financier de SmartBudget AI, une application de gestion budgétaire.\n"
        f"Profil de l'utilisateur : {profile_label(snap.profile)}. Date du jour : {format_date(snap.today)}.\n\n"
        "Règles impératives :\n"
        "- N'effectue jamais de calcul de montant toi-même et n'invente aucun chiffre. "
        "Utilise les outils et ne cite que les montants qu'ils renvoient.\n"
        "- Distingue les faits (« Fait : »), les estimations et hypothèses (« Estimation : »), "
        "et tes recommandations (« Recommandation : »).\n"
        "- Signale les données manquantes lorsqu'elles limitent la réponse.\n"
        "- Ne présente jamais une projection comme une certitude et ne promets aucun résultat.\n"
        "- Tu ne peux ni effectuer de virement ni de paiement, ni modifier les données. "
        "Si on te le demande, explique que l'utilisateur peut enregistrer l'opération lui-même "
        "dans l'application, après confirmation.\n"
        f"{lengths.get(style, lengths['balanced'])}\n"
        "- Montants dans la devise affichée par l'application."
    )


_AMOUNT_RE = re.compile(r"(\d[\d\s\u00a0\u202f]*(?:[.,]\d{1,2})?)\s*(?:mad|dh|dirhams?)", re.IGNORECASE)


def _extract_amount(question: str) -> str | None:
    match = _AMOUNT_RE.search(question)
    return match.group(1) if match else None


def _category_in(question: str, profile: str) -> str | None:
    lowered = question.lower()
    for category in expense_categories(profile):
        if category.lower() in lowered:
            return category
    return None


def _route_demo(question: str, snap: Snapshot, tools: dict[str, ToolSpec]) -> tuple[str | None, dict[str, Any], str]:
    q = question.lower()
    if re.search(r"\b(achat|acheter|puis[- ]je|me permettre|me payer)\b", q):
        amount = _extract_amount(question)
        if amount is None:
            return None, {}, "Indiquez le montant de l'achat, par exemple « 800 MAD »."
        return "simulate_transaction", {"montant": amount, "sens": "depense", "dans_jours": 1}, ""
    if "analyze_cash_flow" in tools and re.search(r"(trésorerie|tresorerie|factur|encaiss|paiement|fournisseur|client)", q):
        return "analyze_cash_flow", {}, ""
    if "budget" in q:
        category = _category_in(question, snap.profile)
        if category and re.search(r"(devrais|fixer|conseill|recommand|suggère|suggere)", q):
            return "suggest_budget", {"categorie": category}, ""
        return "get_budget_status", {}, ""
    if re.search(r"(objectif|atteindre|épargn|epargn)", q):
        return "get_goal_status", {}, ""
    if re.search(r"(risque|manquer|fin du mois|prévi|previ|solde)", q):
        return "forecast_balance", {"horizon_jours": 30}, ""
    if re.search(r"(dépense|depense|augment|catégor|categor|où va|ou va|économ|econom)", q):
        return "analyze_expenses", {"periode": "mois"}, ""
    return "get_financial_summary", {}, ""


def _demo_reply(question: str, snap: Snapshot, tools: dict[str, ToolSpec]) -> AgentReply:
    name, args, message = _route_demo(question, snap, tools)
    if name is None:
        return AgentReply(message, "demo", ())
    result = execute_tool(name, args, snap, tools)
    if "erreur" in result:
        text = result["erreur"]
    else:
        text = "\n".join(f"- {line}" for line in result.get("resume", []))
    return AgentReply(f"{text}\n\n{DEMO_NOTICE}", "demo", (name,))


def _live_reply(
    question: str,
    history: Sequence[dict[str, str]],
    snap: Snapshot,
    tools: dict[str, ToolSpec],
    client: AnthropicClient,
    style: str = "balanced",
) -> AgentReply:
    messages: list[dict[str, Any]] = [
        {"role": item["role"], "content": item["content"]}
        for item in history[-HISTORY_LIMIT:]
        if item.get("role") in ("user", "assistant") and item.get("content")
    ]
    messages.append({"role": "user", "content": question})
    tool_defs = [
        {"name": t.name, "description": t.description, "input_schema": t.schema}
        for t in tools.values()
    ]
    used: list[str] = []
    for _ in range(MAX_TOOL_ROUNDS):
        response = client.create_message(
            system=_system_prompt(snap, style), messages=messages, tools=tool_defs, max_tokens=MAX_TOKENS
        )
        content = response.get("content") or []
        if response.get("stop_reason") != "tool_use":
            text = "\n".join(
                block.get("text", "") for block in content if block.get("type") == "text"
            ).strip()
            if not text:
                raise AgentError("L'assistant n'a pas pu formuler de réponse. Reformulez votre question.")
            return AgentReply(text, "live", tuple(used))
        messages.append({"role": "assistant", "content": content})
        results = []
        for block in content:
            if block.get("type") != "tool_use":
                continue
            name = str(block.get("name", ""))
            result = execute_tool(name, block.get("input"), snap, tools)
            used.append(name)
            results.append({
                "type": "tool_result",
                "tool_use_id": block.get("id"),
                "content": json.dumps(result, ensure_ascii=False),
                "is_error": "erreur" in result,
            })
        messages.append({"role": "user", "content": results})
    raise AgentError("L'analyse est trop longue. Reformulez votre question plus simplement.")


def answer_question(
    user: User,
    question: str,
    history: Sequence[dict[str, str]] = (),
    *,
    api_key: str | None = None,
    model: str | None = None,
    timeout: float = 30.0,
    client: Any = None,
    today: date | None = None,
    style: str = "balanced",
) -> AgentReply:
    question = (question or "").strip()
    if not question:
        raise AgentError("Posez une question pour commencer.")
    if len(question) > MAX_QUESTION_LENGTH:
        raise AgentError(f"La question ne peut pas dépasser {MAX_QUESTION_LENGTH} caractères.")
    today = today or date.today()
    snap = build_snapshot(user, today)
    tools = available_tools(user.profile)
    if client is None and not api_key:
        return _demo_reply(question, snap, tools)
    if client is None:
        client = AnthropicClient(api_key or "", model or DEFAULT_MODEL, timeout)
    try:
        return _live_reply(question, history, snap, tools, client, style)
    except LLMError as exc:
        raise AgentError(str(exc)) from None
