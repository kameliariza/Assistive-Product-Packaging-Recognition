from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from .config import load_settings
from .pipeline import Fixed26Pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the cleaned FIXED26 FAST/DEEP Qwen pipeline."
    )
    parser.add_argument("--config", default="configs/fixed26.yaml")
    parser.add_argument("--mode", choices=("fast", "deep"))
    parser.add_argument("--ocr-text")
    parser.add_argument("--image")
    parser.add_argument("--visual-hint", default="")
    parser.add_argument(
        "--input-csv",
        help="Batch CSV with ocr_text and optional image_path/visual_hint columns.",
    )
    parser.add_argument("--output", help="Output JSON (single) or CSV (batch).")
    return parser


def _run_row(
    pipeline: Fixed26Pipeline,
    row: dict[str, Any],
    *,
    mode: str | None,
) -> dict[str, Any]:
    result = pipeline.run(
        ocr_text=str(row.get("ocr_text", "") or ""),
        image_path=str(row.get("image_path", "") or "") or None,
        visual_hint=str(row.get("visual_hint", "") or ""),
        mode=mode,
    )
    flat = dict(row)
    for key, value in result.items():
        flat[key] = (
            json.dumps(value, ensure_ascii=False)
            if isinstance(value, (dict, list))
            else value
        )
    return flat


def run_batch(
    pipeline: Fixed26Pipeline,
    input_path: str | Path,
    output_path: str | Path,
    *,
    mode: str | None,
) -> None:
    with Path(input_path).open("r", encoding="utf-8-sig", newline="") as source:
        rows = list(csv.DictReader(source))
    if not rows:
        raise ValueError("CSV input kosong.")
    if "ocr_text" not in rows[0]:
        raise ValueError("CSV input wajib memiliki kolom 'ocr_text'.")

    output_rows = [_run_row(pipeline, row, mode=mode) for row in rows]
    fields: list[str] = []
    for row in output_rows:
        for key in row:
            if key not in fields:
                fields.append(key)

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output_rows)


def main() -> int:
    args = build_parser().parse_args()
    settings = load_settings(args.config)
    pipeline = Fixed26Pipeline(settings)

    if args.input_csv:
        if not args.output:
            raise SystemExit("--output wajib untuk mode batch.")
        run_batch(pipeline, args.input_csv, args.output, mode=args.mode)
        print(f"[OK] Hasil batch: {args.output}")
        return 0

    if args.ocr_text is None:
        raise SystemExit("Gunakan --ocr-text atau --input-csv.")
    result = pipeline.run(
        ocr_text=args.ocr_text,
        image_path=args.image,
        visual_hint=args.visual_hint,
        mode=args.mode,
    )
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered + "\n", encoding="utf-8")
        print(f"[OK] Hasil: {destination}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

