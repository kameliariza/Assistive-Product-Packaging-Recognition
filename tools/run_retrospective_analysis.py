from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable


DEFAULT_FAST = (
    "evaluation_per_image/"
    "MAIN_FAST_PADDLEOCR_QWEN25_FIXED25B_FIXED25B_BPV_EVAL.csv"
)
DEFAULT_DEEP = (
    "evaluation_per_image/"
    "MAIN_DEEP_PADDLEOCR_QWEN25VL_FIXED25B_FIXED25B_BPV_EVAL.csv"
)
DEFAULT_V5 = "evaluation_per_image/MAIN_QWEN25VL_SMART_GATED_V5.csv"
DEFAULT_V6 = "evaluation_per_image/MAIN_QWEN25VL_SMART_GATED_V6.csv"


def normalized_text(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().strip()
    text = re.sub(r"[_/\\-]+", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def normalized_id(value: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return normalized_text(value) in {"1", "true", "yes", "ya", "y"}


def as_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: str | Path, rows: list[dict[str, Any]]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def binomial_cdf(k: int, n: int, probability: float) -> float:
    return sum(
        math.comb(n, i)
        * probability**i
        * (1.0 - probability) ** (n - i)
        for i in range(0, k + 1)
    )


def binomial_survival(k: int, n: int, probability: float) -> float:
    return sum(
        math.comb(n, i)
        * probability**i
        * (1.0 - probability) ** (n - i)
        for i in range(k, n + 1)
    )


def clopper_pearson(
    successes: int,
    trials: int,
    alpha: float = 0.05,
) -> tuple[float | None, float | None]:
    """Two-sided exact binomial interval computed by monotone bisection."""
    if trials <= 0:
        return None, None
    if not 0 <= successes <= trials:
        raise ValueError("successes harus berada antara 0 dan trials.")

    if successes == 0:
        lower = 0.0
    else:
        lo, hi = 0.0, 1.0
        target = alpha / 2.0
        for _ in range(100):
            mid = (lo + hi) / 2.0
            if binomial_survival(successes, trials, mid) < target:
                lo = mid
            else:
                hi = mid
        lower = (lo + hi) / 2.0

    if successes == trials:
        upper = 1.0
    else:
        lo, hi = 0.0, 1.0
        target = alpha / 2.0
        for _ in range(100):
            mid = (lo + hi) / 2.0
            if binomial_cdf(successes, trials, mid) > target:
                lo = mid
            else:
                hi = mid
        upper = (lo + hi) / 2.0
    return lower, upper


def product_group_key(row: dict[str, Any]) -> str:
    label_parts = [
        normalized_text(row.get("gt_brand")),
        normalized_text(row.get("gt_product_name")),
        normalized_text(row.get("gt_variant")),
    ]
    if any(label_parts):
        return "label:" + "|".join(label_parts)
    product_id = normalized_id(row.get("product_id"))
    if product_id:
        return "id:" + product_id
    return "image:" + normalized_text(row.get("image_name"))


def make_product_disjoint_split(
    rows: list[dict[str, Any]],
    *,
    test_fraction: float,
    seed: int,
) -> tuple[dict[str, str], dict[str, str]]:
    if not 0.0 < test_fraction < 1.0:
        raise ValueError("test_fraction harus di antara 0 dan 1.")

    groups: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        image_name = str(row.get("image_name", "")).strip()
        if not image_name:
            raise ValueError("Semua baris wajib memiliki image_name.")
        groups[product_group_key(row)].append(image_name)

    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    target = round(len(rows) * test_fraction)
    test_keys: set[str] = set()
    test_count = 0
    for key in keys:
        if test_count >= target:
            break
        test_keys.add(key)
        test_count += len(groups[key])

    split_by_image: dict[str, str] = {}
    group_by_image: dict[str, str] = {}
    for key, image_names in groups.items():
        split = "retrospective_test" if key in test_keys else "development"
        for image_name in image_names:
            split_by_image[image_name] = split
            group_by_image[image_name] = key
    return split_by_image, group_by_image


def validate_aligned(
    reference: list[dict[str, Any]],
    candidates: dict[str, list[dict[str, Any]]],
) -> None:
    expected = {str(row.get("image_name", "")) for row in reference}
    if len(expected) != len(reference):
        raise ValueError("image_name pada referensi tidak unik.")
    for label, rows in candidates.items():
        observed = {str(row.get("image_name", "")) for row in rows}
        if len(observed) != len(rows):
            raise ValueError(f"image_name pada {label} tidak unik.")
        if observed != expected:
            missing = sorted(expected - observed)[:5]
            extra = sorted(observed - expected)[:5]
            raise ValueError(
                f"Image set {label} tidak sejajar. missing={missing}, extra={extra}"
            )


def eligible(row: dict[str, Any]) -> bool:
    return bool(
        str(row.get("gt_brand", "")).strip()
        or str(row.get("gt_product_name", "")).strip()
    )


def median_field(rows: Iterable[dict[str, Any]], field: str) -> float | None:
    values = [as_float(row.get(field)) for row in rows]
    clean = [value for value in values if value is not None]
    return statistics.median(clean) if clean else None


def percent(numerator: int, denominator: int) -> float | None:
    return numerator / denominator * 100.0 if denominator else None


def rounded(value: float | None, digits: int = 3) -> float | str:
    return round(value, digits) if value is not None else ""


def route_metrics(
    rows: list[dict[str, Any]],
    *,
    route: str,
    split: str,
) -> dict[str, Any]:
    evaluated = [row for row in rows if eligible(row)]
    correct = sum(
        as_bool(row.get("brand_or_product_match_bpv25b_eval")) for row in evaluated
    )
    lower, upper = clopper_pearson(correct, len(evaluated))
    return {
        "route": route,
        "split": split,
        "n_total": len(rows),
        "eligible_n": len(evaluated),
        "correct_n": correct,
        "accuracy_pct": rounded(percent(correct, len(evaluated)), 2),
        "accuracy_ci95_low_pct": rounded(
            lower * 100.0 if lower is not None else None, 2
        ),
        "accuracy_ci95_high_pct": rounded(
            upper * 100.0 if upper is not None else None, 2
        ),
        "median_total_latency_s": rounded(median_field(rows, "t_total_s"), 3),
    }


def policy_metrics(
    rows: list[dict[str, Any]],
    *,
    policy: str,
    prefix: str,
    split: str,
) -> dict[str, Any]:
    evaluated = [row for row in rows if eligible(row)]
    spoken = [
        row
        for row in evaluated
        if str(row.get(f"{prefix}_spoken_level", "")).strip()
        == "brand_or_product"
    ]
    correct = sum(
        as_bool(row.get("brand_or_product_match_bpv25b_eval")) for row in spoken
    )
    wrong = len(spoken) - correct
    lower, upper = clopper_pearson(correct, len(spoken))
    return {
        "policy": policy,
        "split": split,
        "n_total": len(rows),
        "eligible_n": len(evaluated),
        "spoken_n": len(spoken),
        "coverage_pct": rounded(percent(len(spoken), len(evaluated)), 2),
        "request_new_view_n": len(evaluated) - len(spoken),
        "spoken_correct_n": correct,
        "wrong_spoken_n": wrong,
        "wrong_spoken_pct_of_eligible": rounded(percent(wrong, len(evaluated)), 2),
        "spoken_precision_pct": rounded(percent(correct, len(spoken)), 2),
        "precision_ci95_low_pct": rounded(
            lower * 100.0 if lower is not None else None, 2
        ),
        "precision_ci95_high_pct": rounded(
            upper * 100.0 if upper is not None else None, 2
        ),
        "fast_chosen_n": sum(
            str(row.get(f"{prefix}_chosen_source", "")).strip() == "fast"
            for row in rows
        ),
        "deep_chosen_n": sum(
            str(row.get(f"{prefix}_chosen_source", "")).strip() == "deep"
            for row in rows
        ),
        "median_total_latency_s": rounded(median_field(rows, "t_total_s"), 3),
        "median_total_latency_s_spoken": rounded(
            median_field(spoken, "t_total_s"), 3
        ),
    }


class KnowledgeBaseIndex:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.ids: set[str] = set()
        self.labels: dict[tuple[str, str], set[str]] = defaultdict(set)
        for row in rows:
            for field in ("product_id", "bpom"):
                value = normalized_id(row.get(field))
                if value:
                    self.ids.add(value)
            brand = normalized_text(row.get("brand"))
            product = normalized_text(row.get("product_name"))
            variant = normalized_text(row.get("variant_candidate"))
            if brand and product:
                self.labels[(brand, product)].add(variant)

    def classify(self, row: dict[str, Any]) -> dict[str, Any]:
        gt_ids = {
            normalized_id(row.get("product_id")),
            normalized_id(row.get("gt_bpom")),
        } - {""}
        id_match = bool(gt_ids & self.ids)

        brand = normalized_text(row.get("gt_brand"))
        product = normalized_text(row.get("gt_product_name"))
        variant = normalized_text(row.get("gt_variant"))
        variants = self.labels.get((brand, product), set())
        label_match = bool(variants) and (not variant or variant in variants)

        if id_match:
            status = "seen_exact_id"
        elif label_match:
            status = "seen_exact_label"
        else:
            status = "unseen_exact_sku"
        return {
            "kb_status": status,
            "kb_seen_exact_id": id_match,
            "kb_seen_exact_label": label_match,
            "kb_seen_any": id_match or label_match,
        }


def subset_rows(
    rows: list[dict[str, Any]],
    split_by_image: dict[str, str],
    split: str,
) -> list[dict[str, Any]]:
    if split == "all":
        return rows
    return [
        row
        for row in rows
        if split_by_image[str(row.get("image_name", ""))] == split
    ]


def split_balance_rows(
    reference: list[dict[str, Any]],
    split_by_image: dict[str, str],
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for dimension in ("gt_view", "gt_quality"):
        categories = sorted({str(row.get(dimension, "")).strip() for row in reference})
        for split in ("all", "development", "retrospective_test"):
            rows = subset_rows(reference, split_by_image, split)
            counts = Counter(str(row.get(dimension, "")).strip() for row in rows)
            for category in categories:
                output.append(
                    {
                        "dimension": dimension,
                        "category": category or "(empty)",
                        "split": split,
                        "count": counts[category],
                        "pct_within_split": rounded(
                            percent(counts[category], len(rows)), 2
                        ),
                    }
                )
    return output


def kb_summary_rows(
    route_rows: dict[str, list[dict[str, Any]]],
    policy_rows: dict[str, tuple[list[dict[str, Any]], str]],
    status_by_image: dict[str, str],
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    statuses = ("seen_exact_id", "seen_exact_label", "unseen_exact_sku")

    for route, rows in route_rows.items():
        for status in statuses:
            selected = [
                row
                for row in rows
                if status_by_image[str(row.get("image_name", ""))] == status
                and eligible(row)
            ]
            correct = sum(
                as_bool(row.get("brand_or_product_match_bpv25b_eval"))
                for row in selected
            )
            lower, upper = clopper_pearson(correct, len(selected))
            output.append(
                {
                    "system": route,
                    "system_type": "always_answer_route",
                    "kb_status": status,
                    "eligible_n": len(selected),
                    "evaluated_or_spoken_n": len(selected),
                    "correct_n": correct,
                    "metric_name": "brand_or_product_accuracy",
                    "metric_pct": rounded(percent(correct, len(selected)), 2),
                    "metric_ci95_low_pct": rounded(
                        lower * 100.0 if lower is not None else None, 2
                    ),
                    "metric_ci95_high_pct": rounded(
                        upper * 100.0 if upper is not None else None, 2
                    ),
                    "coverage_pct": 100.0 if selected else "",
                }
            )

    for policy, (rows, prefix) in policy_rows.items():
        for status in statuses:
            selected = [
                row
                for row in rows
                if status_by_image[str(row.get("image_name", ""))] == status
                and eligible(row)
            ]
            spoken = [
                row
                for row in selected
                if str(row.get(f"{prefix}_spoken_level", "")).strip()
                == "brand_or_product"
            ]
            correct = sum(
                as_bool(row.get("brand_or_product_match_bpv25b_eval"))
                for row in spoken
            )
            lower, upper = clopper_pearson(correct, len(spoken))
            output.append(
                {
                    "system": policy,
                    "system_type": "selective_policy",
                    "kb_status": status,
                    "eligible_n": len(selected),
                    "evaluated_or_spoken_n": len(spoken),
                    "correct_n": correct,
                    "metric_name": "spoken_precision",
                    "metric_pct": rounded(percent(correct, len(spoken)), 2),
                    "metric_ci95_low_pct": rounded(
                        lower * 100.0 if lower is not None else None, 2
                    ),
                    "metric_ci95_high_pct": rounded(
                        upper * 100.0 if upper is not None else None, 2
                    ),
                    "coverage_pct": rounded(percent(len(spoken), len(selected)), 2),
                }
            )
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run a retrospective product-disjoint split, exact-KB leakage audit, "
            "and exact binomial confidence intervals."
        )
    )
    parser.add_argument("--fast", default=DEFAULT_FAST)
    parser.add_argument("--deep", default=DEFAULT_DEEP)
    parser.add_argument("--v5", default=DEFAULT_V5)
    parser.add_argument("--v6", default=DEFAULT_V6)
    parser.add_argument("--kb", required=True)
    parser.add_argument("--output-dir", default="results/retrospective_analysis")
    parser.add_argument("--test-fraction", type=float, default=0.30)
    parser.add_argument("--seed", type=int, default=42)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    paths = {
        "fast": Path(args.fast),
        "deep": Path(args.deep),
        "v5": Path(args.v5),
        "v6": Path(args.v6),
        "kb": Path(args.kb),
    }
    datasets = {name: read_csv(path) for name, path in paths.items() if name != "kb"}
    kb_rows = read_csv(paths["kb"])
    reference = datasets["deep"]
    validate_aligned(
        reference,
        {name: rows for name, rows in datasets.items() if name != "deep"},
    )

    split_by_image, group_by_image = make_product_disjoint_split(
        reference,
        test_fraction=args.test_fraction,
        seed=args.seed,
    )
    kb_index = KnowledgeBaseIndex(kb_rows)
    kb_flags = {
        str(row["image_name"]): kb_index.classify(row) for row in reference
    }

    manifest: list[dict[str, Any]] = []
    for row in sorted(reference, key=lambda item: str(item.get("image_name", ""))):
        image_name = str(row.get("image_name", ""))
        manifest.append(
            {
                "image_name": image_name,
                "split": split_by_image[image_name],
                "product_group_key": group_by_image[image_name],
                "product_id": row.get("product_id", ""),
                "gt_brand": row.get("gt_brand", ""),
                "gt_product_name": row.get("gt_product_name", ""),
                "gt_variant": row.get("gt_variant", ""),
                "gt_bpom": row.get("gt_bpom", ""),
                "gt_view": row.get("gt_view", ""),
                "gt_quality": row.get("gt_quality", ""),
                **kb_flags[image_name],
            }
        )

    policy_summary: list[dict[str, Any]] = []
    route_summary: list[dict[str, Any]] = []
    for split in ("all", "development", "retrospective_test"):
        policy_summary.extend(
            [
                policy_metrics(
                    subset_rows(datasets["v5"], split_by_image, split),
                    policy="BSP / SMART-GATED V5",
                    prefix="smart_v5",
                    split=split,
                ),
                policy_metrics(
                    subset_rows(datasets["v6"], split_by_image, split),
                    policy="SSP / SMART-GATED V6",
                    prefix="smart_v6",
                    split=split,
                ),
            ]
        )
        route_summary.extend(
            [
                route_metrics(
                    subset_rows(datasets["fast"], split_by_image, split),
                    route="FAST",
                    split=split,
                ),
                route_metrics(
                    subset_rows(datasets["deep"], split_by_image, split),
                    route="DEEP",
                    split=split,
                ),
            ]
        )

    test_fast = subset_rows(datasets["fast"], split_by_image, "retrospective_test")
    test_deep = subset_rows(datasets["deep"], split_by_image, "retrospective_test")
    test_v5 = subset_rows(datasets["v5"], split_by_image, "retrospective_test")
    test_v6 = subset_rows(datasets["v6"], split_by_image, "retrospective_test")
    status_by_image = {
        image_name: str(flags["kb_status"]) for image_name, flags in kb_flags.items()
    }
    kb_summary = kb_summary_rows(
        {"FAST": test_fast, "DEEP": test_deep},
        {
            "BSP / SMART-GATED V5": (test_v5, "smart_v5"),
            "SSP / SMART-GATED V6": (test_v6, "smart_v6"),
        },
        status_by_image,
    )

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "PRODUCT_DISJOINT_SPLIT_MANIFEST.csv", manifest)
    write_csv(
        output_dir / "PRODUCT_DISJOINT_SPLIT_BALANCE.csv",
        split_balance_rows(reference, split_by_image),
    )
    write_csv(output_dir / "POLICY_SPLIT_SUMMARY.csv", policy_summary)
    write_csv(output_dir / "ROUTE_SPLIT_SUMMARY.csv", route_summary)
    write_csv(output_dir / "KB_LEAKAGE_TEST_SUMMARY.csv", kb_summary)

    metadata = {
        "analysis_label": "retrospective_product_disjoint_fixed_policy_evaluation",
        "warning": (
            "All 349 images influenced historical rule/threshold development. "
            "The retrospective_test subset is product-disjoint but not genuinely "
            "untouched. Do not describe it as a prospective held-out test set."
        ),
        "seed": args.seed,
        "test_fraction_target": args.test_fraction,
        "n_images": len(reference),
        "n_product_groups": len(set(group_by_image.values())),
        "n_development": sum(
            split == "development" for split in split_by_image.values()
        ),
        "n_retrospective_test": sum(
            split == "retrospective_test" for split in split_by_image.values()
        ),
        "kb_rows": len(kb_rows),
        "input_files": {
            name: {
                "path": str(path.as_posix()),
                "sha256": sha256(path),
            }
            for name, path in paths.items()
        },
        "kb_seen_definition": {
            "seen_exact_id": "GT product_id or BPOM identifier exactly matches KB.",
            "seen_exact_label": (
                "Normalized GT brand/product and, when present, variant exactly "
                "match a KB entry."
            ),
            "unseen_exact_sku": "Neither exact identifier nor exact label matched.",
        },
        "policy_mapping": {
            "BSP": "SMART-GATED V5",
            "SSP": "SMART-GATED V6",
        },
        "confidence_interval": "Two-sided 95% Clopper-Pearson exact binomial.",
    }
    (output_dir / "ANALYSIS_METADATA.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    payload = {
        "metadata": metadata,
        "policy_summary": policy_summary,
        "route_summary": route_summary,
        "kb_summary": kb_summary,
        "split_balance": split_balance_rows(reference, split_by_image),
        "manifest": manifest,
    }
    (output_dir / "ANALYSIS_PAYLOAD.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("[OK] Retrospective analysis completed")
    print(f"Images: {len(reference)}")
    print(f"Product groups: {metadata['n_product_groups']}")
    print(
        "Split: "
        f"development={metadata['n_development']}, "
        f"retrospective_test={metadata['n_retrospective_test']}"
    )
    print(f"KB rows: {len(kb_rows)}")
    print(f"Output: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
