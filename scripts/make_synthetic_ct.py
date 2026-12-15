"""Write a tiny synthetic MSD-style CT pack (NIfTI) for CPU smoke tests.

  python scripts/make_synthetic_ct.py --organ liver
  python scripts/prepare_volumes.py --organ liver --raw-root data/liver/synthetic
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neuro.config import load_config
from neuro.organs import get_organ


def make_case(seed: int, num_classes: int, size: int, depth: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    hu = rng.normal(-900, 40, size=(size, size, depth)).astype(np.float32)  # air
    label = np.zeros((size, size, depth), dtype=np.uint8)
    xx, yy, zz = np.meshgrid(
        np.arange(size), np.arange(size), np.arange(depth), indexing="ij"
    )
    c = size / 2
    body = ((xx - c) / (size * 0.45)) ** 2 + ((yy - c) / (size * 0.35)) ** 2 < 1
    hu[body] = rng.normal(40, 15, size=int(body.sum()))  # soft tissue

    def blob(cx: float, cy: float, cz: float, r: float) -> np.ndarray:
        return ((xx - cx) ** 2 + (yy - cy) ** 2 + ((zz - cz) * 2) ** 2) < r**2

    organ = blob(c + rng.uniform(-6, 6), c + rng.uniform(-6, 6), depth / 2, size * 0.2)
    lesion = blob(c + rng.uniform(-4, 4), c + rng.uniform(-4, 4), depth / 2, size * 0.07)
    if num_classes == 2:  # lung: dark parenchyma, single tumor class
        hu[organ] = rng.normal(-800, 40, size=int(organ.sum()))
        hu[lesion] = rng.normal(30, 15, size=int(lesion.sum()))
        label[lesion] = 1
    else:
        hu[organ] = rng.normal(90, 15, size=int(organ.sum()))
        label[organ] = 1
        hu[lesion] = rng.normal(20, 15, size=int(lesion.sum()))
        label[lesion] = 2
        if num_classes > 3:  # kidney cyst
            cyst = blob(c + 10, c - 10, depth / 2, size * 0.04)
            hu[cyst] = rng.normal(5, 5, size=int(cyst.sum()))
            label[cyst] = 3
    return hu, label


def main() -> int:
    import nibabel as nib

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--organ", required=True, choices=["kidney", "liver", "lung"])  # CT organs only
    p.add_argument("--cases", type=int, default=6)
    p.add_argument("--size", type=int, default=96)
    p.add_argument("--depth", type=int, default=24)
    args = p.parse_args()

    organ = get_organ(args.organ)
    num_classes = int(load_config(organ.config_path)["data"]["num_classes"])
    out = ROOT / "data" / args.organ / "synthetic"
    (out / "imagesTr").mkdir(parents=True, exist_ok=True)
    (out / "labelsTr").mkdir(parents=True, exist_ok=True)
    for i in range(args.cases):
        hu, label = make_case(i, num_classes, args.size, args.depth)
        name = f"{args.organ}_{i}.nii.gz"
        nib.save(nib.Nifti1Image(hu, np.eye(4)), out / "imagesTr" / name)
        nib.save(nib.Nifti1Image(label, np.eye(4)), out / "labelsTr" / name)
    print(f"Wrote {args.cases} synthetic {args.organ} CT cases to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
