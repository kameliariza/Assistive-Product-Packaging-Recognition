from __future__ import annotations

from importlib.resources import files


def _read_template(name: str) -> str:
    return files("fixed26").joinpath("templates", name).read_text(encoding="utf-8").strip()


TEXT_PROMPT = _read_template("qwen25_text.txt")
VISION_PROMPT = _read_template("qwen25vl_visual.txt")


def build_text_prompt(ocr_text: str) -> str:
    """Build the exact Qwen2.5 prompt with the original 1,800-char OCR limit."""
    return f"{TEXT_PROMPT}\n\nTeks OCR:\n{str(ocr_text)[:1800]}"


def build_vision_prompt(ocr_text: str = "", visual_hint: str = "") -> str:
    """Build the Qwen2.5-VL prompt with the original dynamic suffixes."""
    prompt = f"{VISION_PROMPT}\n\n"
    if visual_hint:
        prompt += f"Prediksi visual lokal: {visual_hint}\n"
    if ocr_text:
        prompt += f"OCR yang terbaca:\n{str(ocr_text)[:1600]}\n"
    return prompt

