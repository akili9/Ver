"""Export sample slices for the non-brain organs as static website demos.

Picks slices from each organ's *held-out* (validation) patients, so the samples are
never part of training, and writes per case:

  frontend/public/demos/<organ>/<id>/scan.png      grayscale slice
  frontend/public/demos/<organ>/<id>/label.png     expert reference mask (organ colors)
  frontend/public/demos/<organ>/<id>/overlay.png   scan + mask
  frontend/public/demos/<organ>/<id>/sample.npz    the slice itself, uploadable to /predict

plus ``frontend/public/demos/index.json`` listing every demo, brain (BraTS) included.

  python scripts/prepare_volumes.py --organ liver   # first, for each organ
  python scripts/export_organ_demos.py
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neuro.config import load_config
from neuro.data import build_dataset
from neuro.organs import OrganSpec, get_organ

DEMOS = ROOT / "frontend" / "public" / "demos"
LICENSES = {"MSD": "CC-BY-SA 4.0, Medical Segmentation Decathlon (medicaldecathlon.com)"}

# kind: "finding" = slice with the largest finding; "clear" = organ present, no finding;
# "largest" = slice with the largest labeled area (anatomy-only organs).
PLAN: dict[str, list[dict[str, str]]] = {
    "liver": [
        {"id": "tumor", "kind": "finding", "title": "Liver tumor example"},
        {"id": "clear", "kind": "clear", "title": "Liver, no tumor on this slice"},
    ],
    "lung": [
        {"id": "nodule", "kind": "finding", "title": "Lung tumor example"},
        {"id": "clear", "kind": "clear", "title": "Lung, no tumor on this slice"},
    ],
    "heart": [
        {"id": "atrium-a", "kind": "largest", "title": "Left atrium example A"},
        {"id": "atrium-b", "kind": "largest", "title": "Left atrium example B"},
    ],
}


def place(mask: np.ndarray) -> str:
    ys, xs = np.nonzero(mask)
    x, y = xs.mean() / mask.shape[1], ys.mean() / mask.shape[0]
    horiz = "left of center" if x < 0.4 else "right of center" if x > 0.6 else "near the center"
    vert = "upper" if y < 0.4 else "lower" if y > 0.6 else "middle"
    return f"in the {vert} part of the displayed image, {horiz}"


def slice_no(path: Path) -> int:
    return int(path.stem.split("_slice_")[1])


def pick(
    paths: list[Path], spec: OrganSpec, kind: str, used_cases: set[str], anchor: Path | None
) -> Path:
    """``anchor``: previous pick; "clear" slices prefer its patient and nearby slices."""
    findings = spec.finding_class_ids()
    best, best_score = None, -1.0
    for path in paths:
        case = path.stem.split("_slice_")[0]
        if kind == "largest" and case in used_cases:
            continue  # spread anatomy examples across patients
        mask = np.load(path)["mask"]
        finding_px = int(np.isin(mask, findings).sum()) if findings else 0
        labeled_px = int((mask > 0).sum())
        if kind == "finding":
            score = finding_px
        elif kind == "clear":
            if finding_px or not findings:
                score = -1
            else:
                # Most organ visible; for tumor-only labels (lung) every empty slice scores
                # 1, and the tiebreak favors the anchor patient's neighboring slices.
                score = labeled_px + 1.0
                if anchor is not None and case == anchor.stem.split("_slice_")[0]:
                    score += 1.0 / (1 + abs(slice_no(path) - slice_no(anchor)))
        else:
            score = labeled_px
        if score > best_score:
            best, best_score = path, score
    if best is None or best_score <= 0:
        raise RuntimeError(f"No '{kind}' slice found for {spec.key}")
    used_cases.add(best.stem.split("_slice_")[0])
    return best


def export_case(spec: OrganSpec, plan: dict[str, str], path: Path) -> dict:
    data = np.load(path)
    image = data["image"][0].astype(np.float32)
    mask = data["mask"].astype(np.int64)
    if image.min() < 0 or image.max() > 1:  # z-scored MRI → stretch for display
        lo, hi = np.percentile(image, (1, 99))
        image = (image - lo) / max(hi - lo, 1e-6)
    gray = (np.clip(image, 0, 1) * 255).astype(np.uint8)
    scan = np.stack([gray] * 3, axis=-1)

    label = np.zeros_like(scan)
    for cls, color in spec.class_colors().items():
        label[mask == cls] = color
    overlay = scan.copy()
    region = mask > 0
    overlay[region] = (scan[region] * 0.55 + label[region] * 0.45).astype(np.uint8)

    folder = DEMOS / spec.key / plan["id"]
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray(scan).save(folder / "scan.png", optimize=True)
    Image.fromarray(label).save(folder / "label.png", optimize=True)
    Image.fromarray(overlay).save(folder / "overlay.png", optimize=True)
    sample_name = f"{spec.key}_{path.stem}.npz"
    shutil.copyfile(path, folder / sample_name)

    names = {i + 1: c.name.lower() for i, c in enumerate(spec.classes)}
    findings = spec.finding_class_ids()
    finding_mask = np.isin(mask, findings) if findings else np.zeros_like(region)
    present = [names[c] for c in sorted(int(v) for v in np.unique(mask) if v > 0)]
    h, w = mask.shape
    if finding_mask.any():
        summary = "The expert reference label marks tumor tissue on this slice."
        where = f"The labeled tumor sits {place(finding_mask)}."
    elif findings:
        summary = (
            f"The {spec.display_name.lower()} is visible, but no tumor pixels are labeled on "
            "this slice. A clear single slice does not mean the whole scan is clear."
        )
        where = (
            f"The labeled {', '.join(present)} sits {place(region)}; nothing is marked as tumor."
            if region.any()
            else "Nothing is labeled on this slice."
        )
    else:
        summary = (
            f"The expert reference label outlines the {', '.join(present)}. This is normal "
            "anatomy, not a lesion."
        )
        where = f"The outlined {', '.join(present)} sits {place(region)}."
    modality = "CT, windowed" if spec.modality == "CT" else "MRI, z-score normalized"
    case_id = path.stem.split("_slice_")[0].removeprefix("case_")
    tumor_part = f"{int(finding_mask.sum()):,} tumor pixels · " if findings else ""
    nerdy = (
        f"{h} × {w} pixels · 1 {modality} channel · {int(region.sum()):,} labeled pixels "
        f"({region.mean() * 100:.1f}%) · {tumor_part}"
        f"held-out patient {case_id}, slice {slice_no(path)}."
    )
    base = f"/demos/{spec.key}/{plan['id']}"
    return {
        "id": f"{spec.key}-{plan['id']}",
        "organ": spec.key,
        "title": plan["title"],
        "source": sample_name,
        "summary": summary,
        "where": where,
        "nerdy": nerdy,
        "has_tumor": bool(finding_mask.any()),
        "source_dataset": spec.dataset,
        "license": LICENSES["MSD"],
        "label_semantics": "Expert dataset reference mask; not an AI prediction.",
        "images": {
            "scan": f"{base}/scan.png",
            "label": f"{base}/label.png",
            "overlay": f"{base}/overlay.png",
        },
        "sample_file": f"{base}/{sample_name}",
    }


def brain_entries() -> list[dict]:
    manifest = DEMOS / "manifest.json"
    if not manifest.is_file():
        return []
    out = []
    for case in json.loads(manifest.read_text()):
        out.append(
            {
                **{k: case[k] for k in ("id", "title", "source", "summary", "where", "nerdy")},
                "organ": "brain",
                "has_tumor": case["has_tumor"],
                "source_dataset": case.get("source_dataset", "BraTS 2020"),
                "label_semantics": case.get("label_semantics", ""),
                "images": {k: f"/demos/{case['id']}/{v}" for k, v in case["images"].items()},
            }
        )
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--organs", nargs="+", default=list(PLAN), choices=list(PLAN))
    args = p.parse_args()

    index = brain_entries()
    for key in args.organs:
        spec = get_organ(key)
        cfg = load_config(spec.config_path)
        val = build_dataset(cfg, "val", ROOT / cfg["data"]["root"])
        used: set[str] = set()
        path = None
        for plan in PLAN[key]:
            path = pick(list(val.paths), spec, plan["kind"], used, anchor=path)
            index.append(export_case(spec, plan, path))
            print(f"Exported {key}/{plan['id']}: {path.name}")

    (DEMOS / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {len(index)} demos to {DEMOS / 'index.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
