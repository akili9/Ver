"""Convert KiTS23 / MSD NIfTI volumes (CT or MRI) into per-slice .npz files for 2D training.

Examples:
  python scripts/prepare_volumes.py --organ liver
  python scripts/prepare_volumes.py --organ kidney --max-cases 20
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import torch
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neuro.config import load_config
from neuro.data.volumes import (
    axial_slice,
    find_volume_pairs,
    load_nifti_canonical,
    normalize_slice,
    prepare_window,
)
from neuro.organs import ORGANS, get_organ


def resize_pair(image: np.ndarray, mask: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    img = torch.from_numpy(image)[None, None]
    msk = torch.from_numpy(mask.astype(np.float32))[None, None]
    img = torch.nn.functional.interpolate(img, size=(size, size), mode="bilinear", align_corners=False)
    msk = torch.nn.functional.interpolate(msk, size=(size, size), mode="nearest")
    return img[0, 0].numpy(), msk[0, 0].numpy().astype(np.uint8)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--organ", required=True, choices=[k for k in ORGANS if k != "brain"])
    p.add_argument("--config", type=Path, default=None)
    p.add_argument("--raw-root", type=Path, default=None, help="Override prepare.raw_root")
    p.add_argument("--out", type=Path, default=None, help="Override data.root")
    p.add_argument("--max-cases", type=int, default=None)
    args = p.parse_args()

    organ = get_organ(args.organ)
    cfg = load_config(args.config or organ.config_path)
    prep = cfg["prepare"]
    raw_root = args.raw_root or ROOT / prep["raw_root"]
    out_dir = args.out or ROOT / cfg["data"]["root"]
    window = prepare_window(prep)  # None → MRI z-score
    store_size = int(prep.get("store_size", 256))
    bg_keep = float(prep.get("background_keep", 0.1))
    num_classes = int(cfg["data"]["num_classes"])
    rng = np.random.default_rng(int(cfg.get("seed", 42)))

    pairs = find_volume_pairs(raw_root)
    if not pairs:
        print(
            f"No image/label volumes found under {raw_root}.\n"
            "Expected KiTS23 (case_*/imaging.nii.gz + segmentation.nii.gz) or MSD "
            "(imagesTr/*.nii.gz + labelsTr/*.nii.gz). See scripts/download_organ_data.py."
        )
        return 1
    if args.max_cases:
        pairs = pairs[: args.max_cases]

    out_dir.mkdir(parents=True, exist_ok=True)
    kept = labeled = 0
    for case_id, img_path, seg_path in tqdm(pairs, desc=f"prepare {organ.key}"):
        image = load_nifti_canonical(img_path)
        label = load_nifti_canonical(seg_path)
        if image.shape != label.shape:
            print(f"skip {case_id}: image {image.shape} != label {label.shape}")
            continue
        for k in range(image.shape[-1]):
            mask = axial_slice(label, k).astype(np.int64)
            mask[(mask < 0) | (mask >= num_classes)] = 0
            has_label = bool(mask.any())
            if not has_label and rng.random() >= bg_keep:
                continue
            img = normalize_slice(axial_slice(image, k), window)
            img, msk = resize_pair(img, mask, store_size)
            np.savez_compressed(
                out_dir / f"case_{case_id}_slice_{k}.npz",
                image=img[None].astype(np.float16),
                mask=msk,
            )
            kept += 1
            labeled += has_label

    print(f"Wrote {kept} slices ({labeled} with labels) from {len(pairs)} cases to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
