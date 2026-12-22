import json
from typing import Any

import httpx

from config import get_settings


class OllamaUnavailableError(RuntimeError):
    pass


def _base_url() -> str:
    return get_settings().ollama_host.rstrip("/")


def check_ollama() -> dict[str, Any]:
    try:
        response = httpx.get(f"{_base_url()}/api/tags", timeout=5)
        response.raise_for_status()
        data = response.json()
        models = [item.get("name") for item in data.get("models", [])]
        return {
            "available": True,
            "host": _base_url(),
            "models": models,
            "configured_model": get_settings().ollama_model,
        }
    except Exception as exc:
        return {
            "available": False,
            "host": _base_url(),
            "models": [],
            "configured_model": get_settings().ollama_model,
            "error": str(exc),
        }


def generate(prompt: str, system: str, temperature: float = 0.2) -> str:
    try:
        response = httpx.post(
            f"{_base_url()}/api/generate",
            json={
                "model": get_settings().ollama_model,
                "prompt": prompt,
                "system": system,
                "stream": False,
                "options": {
                    "temperature": temperature,
                    "top_p": 0.9,
                },
            },
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        text = data.get("response")
        if not text:
            raise OllamaUnavailableError("Ollama returned an empty response")
        return text.strip()
    except httpx.HTTPError as exc:
        raise OllamaUnavailableError(f"Could not connect to local Ollama: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise OllamaUnavailableError("Ollama returned invalid JSON") from exc
