from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from .config import Settings
from .ollama import OllamaClient
from .prompts import build_text_prompt, build_vision_prompt


PARENT_OR_MANUFACTURER = {
    "nestle",
    "nestlé",
    "indofood",
    "wingsfood",
    "wings food",
    "wings",
    "unilever",
    "santos",
    "kapal api group",
    "darya varia",
    "darya-varia",
    "ultrajaya",
    "mayora",
}

GENERIC_VARIANTS = {
    "",
    "original",
    "jelly",
    "jeli",
    "nata de coco",
    "nata de coco jelly",
    "nata de coco and jelly",
    "nata de coco & jelly",
    "coco jelly",
    "coco & jelly",
    "coco and jelly",
    "minuman jeli",
    "susu",
    "coffee",
    "kopi",
    "teh",
    "candy",
    "kopi bubuk",
    "kopi bubuk instan",
}


def normalize(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[_/\\-]+", " ", text)
    return re.sub(r"\s+", " ", text)


def clean_field(value: Any) -> str:
    text = str(value or "").strip()
    if normalize(text) in {"", "none", "null", "nan", "tidak ada", "n/a"}:
        return ""
    return text


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return normalize(value) in {"1", "true", "yes", "ya", "y"}


def confidence(result: dict[str, Any]) -> float:
    values: list[float] = []
    for key in (
        "confidence",
        "confidence_brand",
        "confidence_product_name",
        "confidence_variant",
    ):
        try:
            values.append(float(result.get(key, 0.0) or 0.0))
        except (TypeError, ValueError):
            continue
    return max(values, default=0.0)


def is_parent_or_manufacturer(value: Any) -> bool:
    return normalize(value) in PARENT_OR_MANUFACTURER


def is_generic_variant(value: Any) -> bool:
    return normalize(value) in GENERIC_VARIANTS


def is_suspicious_identity(value: Any) -> bool:
    text = clean_field(value)
    norm = normalize(text)
    if not text:
        return False
    if len(text.split()) > 8 or sum(ch.isdigit() for ch in text) >= 4:
        return True
    noise = ("bpom", "komposisi", "diproduksi", "kode produksi", "netto")
    return any(token in norm for token in noise) and len(text.split()) > 2


def normalize_result(result: dict[str, Any], source: str) -> dict[str, Any]:
    normalized = dict(result)
    for key in ("brand", "product_name", "variant", "info", "reason"):
        normalized[key] = clean_field(normalized.get(key, ""))
    normalized["is_product_packaging"] = as_bool(
        normalized.get("is_product_packaging", True)
    )
    for key in (
        "confidence",
        "confidence_brand",
        "confidence_product_name",
        "confidence_variant",
    ):
        try:
            normalized[key] = float(normalized.get(key, 0.0) or 0.0)
        except (TypeError, ValueError):
            normalized[key] = 0.0
    normalized["source"] = source
    return normalized


def vlm_needed_reason(
    result: dict[str, Any],
    *,
    accept_confidence: float,
    call_for_empty_variant: bool,
) -> str:
    identity = clean_field(result.get("brand")) or clean_field(result.get("product_name"))
    if not identity:
        return "product_empty_after_qwen"
    if is_suspicious_identity(identity):
        return "product_suspicious_after_qwen"
    if is_parent_or_manufacturer(identity):
        return "parent_brand_selected_after_qwen"
    if call_for_empty_variant and is_generic_variant(result.get("variant")):
        return "variant_empty_or_generic_after_qwen"
    if confidence(result) < accept_confidence:
        return "final_confidence_below_qwen_accept"
    return ""


def merge_visual(text_result: dict[str, Any], visual_result: dict[str, Any]) -> dict[str, Any]:
    """Conservatively fill weak text fields from visual evidence."""
    merged = dict(text_result)
    visual_brand = clean_field(visual_result.get("brand"))
    visual_product = clean_field(visual_result.get("product_name"))
    visual_variant = clean_field(visual_result.get("variant"))

    if visual_brand and (
        not clean_field(merged.get("brand"))
        or is_parent_or_manufacturer(merged.get("brand"))
    ):
        merged["brand"] = visual_brand
        merged["brand_source"] = "qwen2.5vl:3b"

    if visual_product and not clean_field(merged.get("product_name")):
        merged["product_name"] = visual_product
        merged["product_name_source"] = "qwen2.5vl:3b"

    if visual_variant and (
        not clean_field(merged.get("variant"))
        or is_generic_variant(merged.get("variant"))
    ):
        merged["variant"] = visual_variant
        merged["variant_source"] = "qwen2.5vl:3b"

    if clean_field(visual_result.get("info")) and not clean_field(merged.get("info")):
        merged["info"] = clean_field(visual_result.get("info"))

    merged["vlm_result"] = visual_result
    merged["vlm_confidence"] = confidence(visual_result)
    merged["source"] = "qwen2.5:3b+qwen2.5vl:3b"
    return merged


def encode_image(path: str | Path, *, max_side: int, jpeg_quality: int) -> str:
    """Apply the original max-side/JPEG settings and return Ollama base64."""
    image_path = Path(path)
    with Image.open(image_path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=jpeg_quality)
    return base64.b64encode(output.getvalue()).decode("ascii")


class Fixed26Pipeline:
    """Rewritten core of the FIXED26 FAST and DEEP routes."""

    def __init__(
        self,
        settings: Settings,
        client: OllamaClient | None = None,
    ) -> None:
        self.settings = settings
        self.client = client or OllamaClient(settings.ollama)

    def extract_text(self, ocr_text: str) -> dict[str, Any]:
        if not str(ocr_text or "").strip():
            return normalize_result(
                {
                    "is_product_packaging": False,
                    "reason": "Teks OCR kosong atau tidak valid.",
                },
                "local_llm_empty",
            )
        raw = self.client.generate(
            model=self.settings.ollama.text_model,
            prompt=build_text_prompt(ocr_text),
            timeout=self.settings.ollama.text_timeout_seconds,
        )
        return normalize_result(raw, self.settings.ollama.text_model)

    def extract_visual(
        self,
        image_path: str | Path,
        *,
        ocr_text: str = "",
        visual_hint: str = "",
    ) -> dict[str, Any]:
        encoded = encode_image(
            image_path,
            max_side=self.settings.image.max_side,
            jpeg_quality=self.settings.image.jpeg_quality,
        )
        raw = self.client.generate(
            model=self.settings.ollama.vision_model,
            prompt=build_vision_prompt(ocr_text, visual_hint),
            timeout=self.settings.ollama.vision_timeout_seconds,
            images=[encoded],
        )
        return normalize_result(raw, self.settings.ollama.vision_model)

    def run(
        self,
        *,
        ocr_text: str,
        image_path: str | Path | None = None,
        mode: str | None = None,
        visual_hint: str = "",
    ) -> dict[str, Any]:
        selected_mode = normalize(mode or self.settings.routing.mode)
        if selected_mode not in {"fast", "deep"}:
            raise ValueError("Mode harus 'fast' atau 'deep'.")

        result = self.extract_text(ocr_text)
        result["route"] = selected_mode.upper()
        result["text_model"] = self.settings.ollama.text_model
        result["vlm_called"] = False

        if selected_mode == "fast":
            result["vlm_needed_reason"] = ""
            return result

        reason = vlm_needed_reason(
            result,
            accept_confidence=self.settings.routing.qwen_accept_confidence,
            call_for_empty_variant=self.settings.routing.call_vlm_for_empty_variant,
        )
        result["vlm_needed_reason"] = reason
        if not reason or image_path is None:
            return result

        visual = self.extract_visual(
            image_path,
            ocr_text=ocr_text,
            visual_hint=visual_hint,
        )
        result = merge_visual(result, visual)
        result["route"] = "DEEP"
        result["text_model"] = self.settings.ollama.text_model
        result["vision_model"] = self.settings.ollama.vision_model
        result["vlm_called"] = True
        result["vlm_needed_reason"] = reason
        return result
