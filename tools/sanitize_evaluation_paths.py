from __future__ import annotations

import argparse
import csv
from pathlib import Path


def sanitize_csv(path: Path) -> int:
    with path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        rows = list(reader)
        fieldnames = reader.fieldnames or []

    if "image_path" not in fieldnames and "image_copy_path" not in fieldnames:
        return 0

    changed = 0
    for row in rows:
        image_name = str(row.get("image_name", "") or "").strip()
        portable_path = f"images/{image_name}" if image_name else ""
        if "image_path" in row and row["image_path"] != portable_path:
            row["image_path"] = portable_path
            changed += 1
        if "image_copy_path" in row and row["image_copy_path"]:
            row["image_copy_path"] = ""
            changed += 1

    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Replace local image paths with portable GitHub-safe references."
    )
    parser.add_argument("directory", nargs="?", default="evaluation_per_image")
    args = parser.parse_args()

    directory = Path(args.directory)
    total = 0
    for path in sorted(directory.glob("*.csv")):
        changed = sanitize_csv(path)
        total += changed
        print(f"{path.name}: {changed} path values changed")
    print(f"Total path values changed: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

