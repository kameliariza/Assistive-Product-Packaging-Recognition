from __future__ import annotations

import json
import re
from typing import Any

from .config import OllamaSettings


class OllamaError(RuntimeError):
    """Raised when the local Ollama endpoint fails or returns invalid JSON."""


def extract_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON response, tolerating a short non-JSON prefix/suffix."""
    raw = str(text or "").strip()
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not match:
            return {}
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}


class OllamaClient:
    def __init__(
        self,
        settings: OllamaSettings,
        session: Any | None = None,
    ) -> None:
        self.settings = settings
        if session is None:
            try:
                import requests
            except ImportError as exc:
                raise RuntimeError(
                    "requests diperlukan untuk memanggil Ollama. "
                    "Jalankan: python -m pip install -r requirements.txt"
                ) from exc
            session = requests.Session()
        self.session = session

    def generate(
        self,
        *,
        model: str,
        prompt: str,
        timeout: float,
        images: list[str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": float(self.settings.temperature),
                "num_predict": int(self.settings.num_predict),
            },
        }
        if images:
            payload["images"] = images

        try:
            response = self.session.post(
                self.settings.endpoint,
                json=payload,
                timeout=float(timeout),
            )
            response.raise_for_status()
            body = response.json()
        except Exception as exc:
            raise OllamaError(f"Gagal memanggil Ollama: {exc}") from exc

        result = extract_json_object(str(body.get("response", "")))
        if not result:
            preview = str(body.get("response", ""))[:200]
            raise OllamaError(f"Respons model bukan JSON object valid: {preview}")
        return result
