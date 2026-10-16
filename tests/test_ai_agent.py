"""Tests de l'assistant : outils autorisés, mode démonstration, gestion des erreurs API."""

from datetime import date

import pytest

from database import repositories as repo
from database.demo_data import seed_demo_account
from services import ai_agent
from services.llm_client import LLMError
from services.models import User
from tests.conftest import TODAY


class ScriptedClient:
    """Client factice : renvoie une suite de réponses prédéfinies."""

    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []

    def create_message(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)


class FailingClient:
    def __init__(self, error):
        self._error = error

    def create_message(self, **kwargs):
        raise self._error


def _user(db, profile: str) -> User:
    user = repo.create_user(f"{profile}@test.local", "Test", profile, None, is_demo=False)
    repo.add_transaction(user.id, "income", 500000, "Salaire" if profile != "student" else "Bourse", date(2026, 9, 1))
    repo.add_transaction(user.id, "expense", 20000, "Loisirs" if profile != "business" else "Marketing", date(2026, 10, 3))
    return user


def test_cash_flow_tool_is_reserved_to_business_profile():
    assert "analyze_cash_flow" in ai_agent.available_tools("business")
    assert "analyze_cash_flow" not in ai_agent.available_tools("student")
    assert "analyze_cash_flow" not in ai_agent.available_tools("individual")


def test_demo_mode_answers_locally_without_api_key(db):
    user = _user(db, "student")
    reply = ai_agent.answer_question(user, "Où va mon argent ?", today=TODAY)
    assert reply.mode == "demo"
    assert reply.tools_used == ("analyze_expenses",)
    assert "Mode démonstration" in reply.text


def test_purchase_question_uses_simulation_and_asks_for_amount_if_missing(db):
    user = _user(db, "individual")
    reply = ai_agent.answer_question(user, "Puis-je me permettre un achat de 800 MAD ?", today=TODAY)
    assert reply.tools_used == ("simulate_transaction",)
    assert "800" in reply.text

    missing = ai_agent.answer_question(user, "Puis-je me permettre cet achat ?", today=TODAY)
    assert missing.tools_used == ()
    assert "montant" in missing.text


def test_simulation_question_never_writes_to_database(db):
    user = _user(db, "individual")
    before = repo.list_transactions(user.id)
    ai_agent.answer_question(user, "Puis-je me permettre un achat de 800 MAD ?", today=TODAY)
    assert repo.list_transactions(user.id) == before


def test_live_mode_executes_only_allowed_tools_and_returns_text(db):
    user = _user(db, "student")
    client = ScriptedClient([
        {"stop_reason": "tool_use", "content": [
            {"type": "tool_use", "id": "t1", "name": "get_financial_summary", "input": {}},
            {"type": "tool_use", "id": "t2", "name": "delete_all_transactions", "input": {}},
        ]},
        {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Fait : votre solde est positif."}]},
    ])
    reply = ai_agent.answer_question(user, "Résume ma situation", client=client, today=TODAY)
    assert reply.mode == "live"
    assert reply.text == "Fait : votre solde est positif."
    assert reply.tools_used == ("get_financial_summary", "delete_all_transactions")

    tool_results = client.calls[1]["messages"][-1]["content"]
    assert tool_results[1]["is_error"] is True
    assert "non autorisé" in tool_results[1]["content"]
    assert len(repo.list_transactions(user.id)) == 2


def test_system_prompt_forbids_model_calculations_and_actions(db):
    user = _user(db, "student")
    client = ScriptedClient([{"stop_reason": "end_turn", "content": [{"type": "text", "text": "OK"}]}])
    ai_agent.answer_question(user, "Bonjour", client=client, today=TODAY)
    system = client.calls[0]["system"]
    assert "N'effectue jamais de calcul" in system
    assert "ni effectuer de virement ni de paiement" in system


@pytest.mark.parametrize("error_message", [
    "Clé API invalide ou non autorisée. Vérifiez ANTHROPIC_API_KEY dans le fichier .env.",
    "Limite d'utilisation atteinte. Réessayez dans quelques minutes.",
])
def test_api_errors_are_reported_without_crash(db, error_message):
    user = _user(db, "student")
    with pytest.raises(ai_agent.AgentError) as info:
        ai_agent.answer_question(user, "Bonjour", client=FailingClient(LLMError(error_message)), today=TODAY)
    assert str(info.value) == error_message


def test_empty_question_and_overlong_question_are_rejected(db):
    user = _user(db, "student")
    with pytest.raises(ai_agent.AgentError):
        ai_agent.answer_question(user, "   ", today=TODAY)
    with pytest.raises(ai_agent.AgentError):
        ai_agent.answer_question(user, "x" * (ai_agent.MAX_QUESTION_LENGTH + 1), today=TODAY)


def test_user_without_data_gets_a_helpful_demo_answer(db):
    user = repo.create_user("vide@test.local", "Vide", "student", None)
    reply = ai_agent.answer_question(user, "Où va mon argent ?", today=TODAY)
    assert "Aucune" in reply.text or "Fait" in reply.text


def test_demo_account_answers_budget_and_goal_questions(db):
    user = repo.create_user("demo-test@test.local", "Demo", "individual", None, is_demo=True)
    seed_demo_account(user.id, "individual", TODAY)
    budget = ai_agent.answer_question(user, "Quel budget devrais-je fixer pour mes loisirs ?", today=TODAY)
    goals = ai_agent.answer_question(user, "Comment atteindre mon objectif d'épargne ?", today=TODAY)
    assert budget.tools_used == ("suggest_budget",)
    assert goals.tools_used == ("get_goal_status",)
    assert "MAD" in goals.text
