"""Assistant financier : questions en langage naturel, réponses fondées sur les calculs Python."""

from __future__ import annotations

from datetime import date

import streamlit as st

from components.session import require_user
from components.widgets import demo_notice, page_header, section_title
from database import repositories as repo
from services.ai_agent import AgentError, answer_question
from services.categories import BUSINESS
from services.config import load_ai_settings

PENDING_KEY = "ai_pending_question"

SUGGESTIONS = {
    "student": [
        "Où va mon argent ce mois-ci ?",
        "Comment économiser 500 MAD par mois ?",
        "Puis-je me permettre un achat de 800 MAD ?",
        "Quel budget devrais-je fixer pour mes loisirs ?",
    ],
    "individual": [
        "Où va mon argent ce mois-ci ?",
        "Pourquoi mes dépenses ont-elles augmenté ?",
        "Quel est le risque de manquer d'argent avant la fin du mois ?",
        "Puis-je me permettre un achat de 800 MAD ?",
    ],
    "business": [
        "Quelle est ma trésorerie prévue à 30 jours ?",
        "Quels paiements fournisseurs dois-je anticiper ?",
        "Quel est le risque de trésorerie insuffisante ?",
        "Quel est mon bénéfice estimé sur 30 jours ?",
    ],
}

user = require_user()
today = date.today()
settings = load_ai_settings()

page_header("Assistant IA", "Posez vos questions sur votre budget, vos dépenses et vos projets.")
if user.is_demo:
    demo_notice()

if settings.enabled:
    st.success(f"Assistant connecté au modèle {settings.model}. Les montants sont calculés par l'application.")
else:
    st.info(
        "**Mode démonstration.** Aucune clé API n'est configurée : les réponses sont calculées localement "
        "par des règles simples. Pour activer l'IA, ajoutez `ANTHROPIC_API_KEY` dans le fichier `.env` "
        "puis relancez l'application."
    )

suggestions = SUGGESTIONS.get(user.profile, SUGGESTIONS["student"])
section_title("Questions suggérées")
columns = st.columns(2)
for index, question in enumerate(suggestions):
    if columns[index % 2].button(question, key=f"suggest_{index}", width="stretch"):
        st.session_state[PENDING_KEY] = question

history = repo.list_messages(user.id)
top_bar = st.columns([4, 1])
with top_bar[1]:
    if history and st.button("Effacer", key="ai_clear"):
        repo.clear_messages(user.id)
        st.rerun()

for message in history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Posez votre question (ex. « Où va mon argent ? »)", max_chars=500)
question = prompt or st.session_state.pop(PENDING_KEY, None)
if question:
    repo.add_message(user.id, "user", question)
    with st.spinner("Analyse de vos données…"):
        try:
            reply = answer_question(
                user,
                question,
                history,
                api_key=settings.api_key,
                model=settings.model,
                timeout=settings.timeout,
                today=today,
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
