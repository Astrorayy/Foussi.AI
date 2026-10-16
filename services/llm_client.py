"""Client minimal de l'API Anthropic Messages (bibliothèque standard, sans dépendance).

Les erreurs sont converties en messages compréhensibles. La clé API n'apparaît jamais
dans les messages ni dans les journaux.
"""

from __future__ import annotations

import json
import socket
from typing import Any
from urllib import error, request

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"


class LLMError(Exception):
    """Erreur de l'API IA. Le message est destiné à l'utilisateur."""


def _message_for_status(code: int) -> str:
    if code in (401, 403):
        return "Clé API invalide ou non autorisée. Vérifiez ANTHROPIC_API_KEY dans le fichier .env."
    if code == 429:
        return "Limite d'utilisation atteinte. Réessayez dans quelques minutes."
    if code == 400:
        return "Le service IA a refusé la requête. Reformulez votre question."
    if code >= 500:
        return "Le service IA est temporairement indisponible. Réessayez plus tard."
    return "Erreur inattendue du service IA."


class AnthropicClient:
    def __init__(self, api_key: str, model: str, timeout: float = 30.0) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout

    def create_message(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        max_tokens: int = 1024,
    ) -> dict[str, Any]:
        payload = {
            "model": self._model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": messages,
            "tools": tools,
        }
        http_request = request.Request(
            API_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "content-type": "application/json",
                "x-api-key": self._api_key,
                "anthropic-version": API_VERSION,
            },
        )
        try:
            with request.urlopen(http_request, timeout=self._timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            raise LLMError(_message_for_status(exc.code)) from None
        except (TimeoutError, socket.timeout):
            raise LLMError("Le service IA n'a pas répondu à temps. Réessayez.") from None
        except error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise LLMError("Le service IA n'a pas répondu à temps. Réessayez.") from None
            raise LLMError("Connexion au service IA impossible. Vérifiez votre réseau.") from None
        except json.JSONDecodeError:
            raise LLMError("Réponse inattendue du service IA.") from None
