"""Assistant financier : questions en langage naturel, réponses fondées sur les calculs Python."""

from __future__ import annotations

from datetime import date

import streamlit as st

from components import layout
from components.session import require_user
from components.theme import resolve_theme
from components.widgets import demo_notice
from database import repositories as repo
from services.ai_agent import AgentError, answer_question
from services.config import load_ai_settings
from services.preferences import AI_STYLE_LABELS

PENDING_KEY = "ai_pending_question"

SUGGESTIONS = {
    "student": [
        "Où est-ce que je dépense le plus ?",
        "Combien puis-je économiser ce mois-ci ?",
        "Est-ce que je respecte mon budget ?",
        "Puis-je me permettre un achat de 800 MAD ?",
        "Comment atteindre mon objectif d'épargne ?",
        "Comment réduire mes dépenses ?",
    ],
    "individual": [
        "Où est-ce que je dépense le plus ?",
        "Pourquoi mes dépenses ont-elles augmenté ce mois-ci ?",
        "Est-ce que je respecte mon budget ?",
        "Quel est le risque de manquer d'argent avant la fin du mois ?",
        "Comment atteindre mon objectif d'épargne ?",
        "Comment réduire mes dépenses ?",
    ],
    "business": [
        "Quelle est ma trésorerie prévue à 30 jours ?",
        "Quels paiements fournisseurs dois-je anticiper ?",
        "Quel est le risque de trésorerie insuffisante ?",
        "Où sont mes charges les plus importantes ?",
        "Est-ce que je respecte mes budgets ?",
        "Comment réduire mes charges ?",
    ],
}


def _api_key(settings) -> str:
    """Clé lue depuis l'environnement, puis depuis les secrets Streamlit (déploiement)."""
    if settings.api_key:
        return settings.api_key
    try:
        return str(st.secrets.get("ANTHROPIC_API_KEY", "") or "")
    except Exception:  # aucun fichier de secrets : comportement normal en local
        return ""


user = require_user()
resolve_theme(user)
prefs = repo.get_preferences(user.id)
today = date.today()
settings = load_ai_settings()
api_key = _api_key(settings)

head_col, clear_col, help_col = st.columns([4, 1.2, 1], vertical_alignment="bottom")
with head_col:
    layout.section("Assistant IA", "Posez vos questions sur votre budget, vos dépenses et vos projets.")
history = repo.list_messages(user.id)
with clear_col:
    if history:
        with st.popover("Effacer", icon=":material/delete_sweep:", width="stretch"):
            st.caption("L'historique de conversation sera supprimé définitivement.")
            if st.button("Confirmer", type="primary", key="ai_clear"):
                repo.clear_messages(user.id)
                st.rerun()
with help_col:
    layout.help_popover(
        "Assistant IA",
        "L'assistant lit vos données uniquement à travers des outils de calcul en lecture seule : "
        "tous les montants cités proviennent du moteur financier de l'application.\n\n"
        "Il ne peut ni créer, ni modifier, ni supprimer une opération. Ses réponses sont des "
        "pistes, pas des conseils garantis.",
    )
if user.is_demo:
    demo_notice()

if api_key:
    layout.notice(
        "success", f"Assistant connecté · modèle {settings.model}",
        f"Style de réponse : {AI_STYLE_LABELS[prefs.ai_style].split(' — ')[0]}. "
        "Les montants sont calculés par l'application, jamais par le modèle.",
        "sparkles",
    )
else:
    layout.notice(
        "info", "Mode démonstration local",
        "Aucune clé API n'est configurée : les réponses sont produites localement par des règles "
        "simples, sans envoi de données. Pour activer Claude, ajoutez ANTHROPIC_API_KEY dans le "
        "fichier .env (ou dans les secrets de déploiement) puis relancez l'application.",
        "bot",
    )

transactions_count = repo.summarize_transactions(user.id)["count"]
layout.kpi_grid([
    {"label": "Opérations analysables", "value": str(transactions_count), "hint": "Données enregistrées", "icon": "receipt"},
    {"label": "Budgets ce mois", "value": str(len(repo.list_budgets(user.id, today.strftime("%Y-%m")))), "hint": "Suivis par l'assistant", "icon": "savings"},
    {"label": "Objectifs", "value": str(len(repo.list_goals(user.id))), "hint": "Progression consultable", "icon": "target"},
])
if transactions_count == 0:
    layout.notice(
        "warning", "Peu de données",
        "Sans opérations enregistrées, l'assistant ne peut pas analyser votre situation. "
        "Il ne fera aucune supposition sur des données absentes.",
    )

if not history:
    layout.section("Questions suggérées", "Cliquez pour poser la question")
    suggestions = SUGGESTIONS.get(user.profile, SUGGESTIONS["student"])
    columns = st.columns(3)
    for index, question in enumerate(suggestions):
        if columns[index % 3].button(
            question, key=f"suggest_{index}", width="stretch", icon=":material/chat_bubble_outline:"
        ):
            st.session_state[PENDING_KEY] = question
            st.rerun()

for message in history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Posez votre question (ex. « Où est-ce que je dépense le plus ? »)", max_chars=500)
question = prompt or st.session_state.pop(PENDING_KEY, None)
if question:
    repo.add_message(user.id, "user", question)
    with st.spinner("Analyse de vos données…"):
        try:
            reply = answer_question(
                user, question, history,
                api_key=api_key or None, model=settings.model,
                timeout=settings.timeout, today=today, style=prefs.ai_style,
            )
            content = reply.text
        except AgentError as exc:
            content = f"Je n'ai pas pu répondre : {exc}"
    repo.add_message(user.id, "assistant", content)
    st.rerun()

st.caption(
    "L'assistant ne modifie jamais vos données et n'effectue aucun paiement ni virement. "
    "Ses réponses sont des estimations et des pistes, non des garanties."
)
