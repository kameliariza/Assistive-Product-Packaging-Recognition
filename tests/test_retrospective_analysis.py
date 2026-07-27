from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path


MODULE_PATH = (
    Path(__file__).resolve().parents[1] / "tools" / "run_retrospective_analysis.py"
)
SPEC = importlib.util.spec_from_file_location("retrospective_analysis", MODULE_PATH)
assert SPEC and SPEC.loader
analysis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analysis)


class ConfidenceIntervalTests(unittest.TestCase):
    def test_twenty_of_twenty_exact_interval(self):
        lower, upper = analysis.clopper_pearson(20, 20)
        self.assertAlmostEqual(lower, 0.83157, places=4)
        self.assertEqual(upper, 1.0)

    def test_zero_of_twenty_exact_interval(self):
        lower, upper = analysis.clopper_pearson(0, 20)
        self.assertEqual(lower, 0.0)
        self.assertAlmostEqual(upper, 0.16843, places=4)


class SplitTests(unittest.TestCase):
    def test_product_groups_do_not_cross_splits(self):
        rows = [
            {
                "image_name": "a1.jpg",
                "gt_brand": "A",
                "gt_product_name": "Tea",
                "gt_variant": "Lemon",
            },
            {
                "image_name": "a2.jpg",
                "gt_brand": "A",
                "gt_product_name": "Tea",
                "gt_variant": "Lemon",
            },
            {
                "image_name": "b1.jpg",
                "gt_brand": "B",
                "gt_product_name": "Milk",
                "gt_variant": "",
            },
            {
                "image_name": "c1.jpg",
                "gt_brand": "C",
                "gt_product_name": "Coffee",
                "gt_variant": "Original",
            },
        ]
        split_by_image, group_by_image = analysis.make_product_disjoint_split(
            rows,
            test_fraction=0.5,
            seed=7,
        )
        splits_by_group = {}
        for image_name, group in group_by_image.items():
            splits_by_group.setdefault(group, set()).add(split_by_image[image_name])
        self.assertTrue(all(len(splits) == 1 for splits in splits_by_group.values()))


class KnowledgeBaseTests(unittest.TestCase):
    def test_exact_id_has_priority(self):
        index = analysis.KnowledgeBaseIndex(
            [
                {
                    "product_id": "MD_123",
                    "bpom": "MD 123",
                    "brand": "Brand",
                    "product_name": "Product",
                    "variant_candidate": "Lemon",
                }
            ]
        )
        result = index.classify(
            {
                "product_id": "MD-123",
                "gt_bpom": "",
                "gt_brand": "Different",
                "gt_product_name": "Different",
                "gt_variant": "",
            }
        )
        self.assertEqual(result["kb_status"], "seen_exact_id")

    def test_exact_label_with_variant(self):
        index = analysis.KnowledgeBaseIndex(
            [
                {
                    "product_id": "",
                    "bpom": "",
                    "brand": "Brand",
                    "product_name": "Product",
                    "variant_candidate": "Lemon",
                }
            ]
        )
        result = index.classify(
            {
                "product_id": "",
                "gt_bpom": "",
                "gt_brand": "BRAND",
                "gt_product_name": "Product",
                "gt_variant": "Lemon",
            }
        )
        self.assertEqual(result["kb_status"], "seen_exact_label")


if __name__ == "__main__":
    unittest.main()

