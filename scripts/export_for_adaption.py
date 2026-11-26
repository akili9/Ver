"""Export BraTS metadata to Adaption Labs Adaptive Data-ready JSONL.

Reads the Kaggle BraTS 2020 metadata CSV and writes a clean JSONL file
optimized for upload to Adaption Labs Adaptive Data. Each line is one
training-ready record with image reference, label, and human-readable
summary fields.

Output columns:
  - slice_path: path to the .h5 file (relative to data root)
  - volume: BraTS volume number
  - slice: slice index within the volume
  - target: 0 = clear (no tumor), 1 = tumor present
  - label_pxl_counts: dict of class -> pixel count (classes 1,2,3)
  - background_ratio: fraction of pixels that are background
  - tumor_pxl_total: total tumor-labeled pixels
  - tumor_pct: percent of pixels labeled as tumor
  - summary: plain-English description (good for Adaptive Data text fields)
  - image_url: placeholder - replace with public URL if hosting slice PNGs

Usage:
    python scripts/export_for_adaption.py \
        --input "data/brats2020/BraTS20 Training Metadata.csv" \
        --output adaption_brats_export.jsonl \
        --max-rows 5000
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to BraTS Training Metadata CSV",
    )
    p.add_argument(
        "--output",
        type=Path,
        default=Path("adaption_brats_export.jsonl"),
        help="Output JSONL path",
    )
    p.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Limit number of rows (useful for trial uploads)",
    )
    p.add_argument(
        "--tumor-only",
        action="store_true",
        help="Export only slices that contain tumor (target == 1)",
    )
    p.add_argument(
        "--clear-only",
        action="store_true",
        help="Export only slices with no tumor (target == 0)",
    )
    return p.parse_args()


def classify_tumor(pct: float) -> str:
    if pct == 0:
        return "clear"
    if pct < 1.0:
        return "trace"
    if pct < 5.0:
        return "small"
    if pct < 15.0:
        return "moderate"
    return "large"


def build_summary(row: dict) -> str:
    vol = row["volume"]
    sl = row["slice"]
    target = int(row["target"])
    pct = float(row["tumor_pct"])
    degree = classify_tumor(pct)

    if target == 0:
        return (
            f"BraTS volume {vol}, slice {sl}: clear brain cut with no "
            f"tumor-labeled pixels. Suitable as a negative reference example."
        )
    return (
        f"BraTS volume {vol}, slice {sl}: {degree} tumor presence "
        f"({pct:.2f}% of pixels labeled). Shows {degree} tumor tissue "
        f"suitable for training segmentation recall."
    )


def main() -> int:
    args = parse_args()

    if not args.input.exists():
        raise SystemExit(f"Input file not found: {args.input}")

    rows_out = 0
    skipped = 0

    with args.input.open(newline="", encoding="utf-8") as f_in, args.output.open(
        "w", encoding="utf-8"
    ) as f_out:
        reader = csv.DictReader(f_in)
        required = {
            "slice_path",
            "target",
            "volume",
            "slice",
            "label0_pxl_cnt",
            "label1_pxl_cnt",
            "label2_pxl_cnt",
            "background_ratio",
        }
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"Missing columns in CSV: {missing}")

        for row in reader:
            target = int(row["target"])

            if args.tumor_only and target != 1:
                skipped += 1
                continue
            if args.clear_only and target != 0:
                skipped += 1
                continue

            label1 = int(row["label1_pxl_cnt"])
            label2 = int(row["label2_pxl_cnt"])
            label3 = int(row.get("label3_pxl_cnt", 0) or 0)
            tumor_total = label1 + label2 + label3
            # total pixels ≈ label0 + tumor_total; background_ratio = label0 / total
            bg_ratio = float(row["background_ratio"])
            total_px = tumor_total / max(1.0 - bg_ratio, 1e-9)
            tumor_pct = (tumor_total / total_px) * 100 if total_px else 0.0

            # Clean up the slice path: strip leading ../input/... prefix
            raw_path = row["slice_path"]
            m = re.search(r"(volume_\d+_slice_\d+\.h5)$", raw_path)
            clean_path = m.group(1) if m else raw_path

            record = {
                "slice_path": clean_path,
                "volume": int(row["volume"]),
                "slice": int(row["slice"]),
                "target": target,
                "label_pxl_counts": {
                    "1": label1,
                    "2": label2,
                    "3": label3,
                },
                "tumor_pxl_total": tumor_total,
                "background_ratio": bg_ratio,
                "tumor_pct": round(tumor_pct, 4),
                "tumor_presence": classify_tumor(tumor_pct),
                "summary": build_summary(
                    {
                        "volume": row["volume"],
                        "slice": row["slice"],
                        "target": target,
                        "tumor_pct": tumor_pct,
                    }
                ),
                "image_url": None,  # populate if you host slice PNGs publicly
            }

            f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
            rows_out += 1

            if args.max_rows and rows_out >= args.max_rows:
                break

    print(f"Wrote {rows_out} records to {args.output} (skipped {skipped})")
    print("Upload this JSONL to Adaption Labs Adaptive Data via the app or SDK.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
