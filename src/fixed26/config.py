from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class OllamaSettings:
    endpoint: str = "http://127.0.0.1:11434/api/generate"
    text_model: str = "qwen2.5:3b"
    vision_model: str = "qwen2.5vl:3b"
    text_timeout_seconds: float = 90.0
    vision_timeout_seconds: float = 180.0
    temperature: float = 0.0
    num_predict: int = 192


@dataclass(frozen=True)
class ImageSettings:
    max_side: int = 640
    jpeg_quality: int = 75


@dataclass(frozen=True)
class RoutingSettings:
    mode: str = "deep"
    qwen_accept_confidence: float = 0.75
    call_vlm_for_empty_variant: bool = True


@dataclass(frozen=True)
class Settings:
    ollama: OllamaSettings = field(default_factory=OllamaSettings)
    image: ImageSettings = field(default_factory=ImageSettings)
    routing: RoutingSettings = field(default_factory=RoutingSettings)


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name, {})
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"Bagian konfigurasi {name!r} harus berupa mapping YAML.")
    return value


def load_settings(path: str | Path | None = None) -> Settings:
    """Load settings from YAML, or return source-compatible defaults."""
    if path is None:
        return Settings()

    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError(
            "PyYAML diperlukan untuk membaca file konfigurasi. "
            "Jalankan: python -m pip install -r requirements.txt"
        ) from exc

    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError("Root konfigurasi harus berupa mapping YAML.")

    return Settings(
        ollama=OllamaSettings(**_section(data, "ollama")),
        image=ImageSettings(**_section(data, "image")),
        routing=RoutingSettings(**_section(data, "routing")),
    )
