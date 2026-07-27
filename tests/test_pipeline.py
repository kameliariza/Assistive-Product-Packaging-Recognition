from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PIL import Image

from fixed26.config import Settings
from fixed26.pipeline import Fixed26Pipeline, normalize_result, vlm_needed_reason
from fixed26.prompts import build_text_prompt, build_vision_prompt


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs["model"] == "qwen2.5:3b":
            return {
                "is_product_packaging": True,
                "brand": "Nestle",
                "product_name": "",
                "variant": "",
                "confidence": 0.4,
            }
        return {
            "is_product_packaging": True,
            "brand": "NESCAFE",
            "product_name": "Coffee",
            "variant": "Iced Cappuccino",
            "confidence": 0.9,
        }


class PromptTests(unittest.TestCase):
    def test_text_prompt_uses_original_ocr_limit(self):
        prompt = build_text_prompt("x" * 2000)
        self.assertTrue(prompt.endswith("x" * 1800))
        self.assertEqual(prompt.count("x"), 1800)

    def test_visual_prompt_contains_dynamic_context(self):
        prompt = build_vision_prompt("OCR DATA", "front label")
        self.assertIn("Prediksi visual lokal: front label", prompt)
        self.assertIn("OCR yang terbaca:\nOCR DATA", prompt)


class RoutingTests(unittest.TestCase):
    def test_string_false_is_not_treated_as_true(self):
        result = normalize_result(
            {"is_product_packaging": "false"},
            "test",
        )
        self.assertFalse(result["is_product_packaging"])

    def test_fast_never_calls_vlm(self):
        client = FakeClient()
        result = Fixed26Pipeline(Settings(), client=client).run(
            ocr_text="NESCAFE COFFEE",
            mode="fast",
        )
        self.assertEqual(len(client.calls), 1)
        self.assertFalse(result["vlm_called"])
        self.assertEqual(result["route"], "FAST")

    def test_deep_calls_vlm_for_weak_identity(self):
        client = FakeClient()
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "sample.png"
            Image.new("RGB", (20, 10), "white").save(image_path)
            result = Fixed26Pipeline(Settings(), client=client).run(
                ocr_text="NESTLE",
                image_path=image_path,
                mode="deep",
            )
        self.assertEqual(len(client.calls), 2)
        self.assertTrue(result["vlm_called"])
        self.assertEqual(result["brand"], "NESCAFE")
        self.assertEqual(result["variant"], "Iced Cappuccino")
        self.assertIn("images", client.calls[1])

    def test_gate_accepts_strong_specific_result(self):
        reason = vlm_needed_reason(
            {
                "brand": "NESCAFE",
                "product_name": "Coffee",
                "variant": "Iced Cappuccino",
                "confidence": 0.9,
            },
            accept_confidence=0.75,
            call_for_empty_variant=True,
        )
        self.assertEqual(reason, "")


if __name__ == "__main__":
    unittest.main()
