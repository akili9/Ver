"""CT/MR NIfTI volumes → 2D axial slices (KiTS23, Medical Segmentation Decathlon).

Pipeline:
  1. ``scripts/prepare_volumes.py`` reads each NIfTI image/label pair, reorients it to
     RAS (so axial is always the last axis regardless of dataset), applies the
     organ's CT window, and writes per-slice ``case_<id>_slice_<n>.npz`` files.
  2. ``SliceNPZDataset`` reads those slices with a patient-level train/val split,
     mirroring ``BraTSHDF5Dataset`` so the training loop is shared.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch.utils.data import Dataset

from neuro.data.dataset import _resize_hw

NIFTI_SUFFIXES = (".nii", ".nii.gz")
SLICE_NAME = re.compile(r"^case_(?P<case>.+)_slice_(?P<slice>\d+)$")


def is_nifti(name: str) -> bool:
    return name.lower().endswith(NIFTI_SUFFIXES)


def ct_window(hu: np.ndarray, window: tuple[float, float]) -> np.ndarray:
    """Clip Hounsfield units to ``window`` and scale to [0, 1]."""
    lo, hi = window
    out = np.clip(hu.astype(np.float32), lo, hi)
    return (out - lo) / max(hi - lo, 1e-6)


def zscore(image: np.ndarray) -> np.ndarray:
    nonzero = image[image != 0]
    if nonzero.size == 0:
        return image.astype(np.float32)
    std = float(nonzero.std()) or 1.0
    return ((image - nonzero.mean()) / std).astype(np.float32)


def normalize_slice(pixels: np.ndarray, window: tuple[float, float] | None) -> np.ndarray:
    """Organ-aware intensity normalization for one 2D slice: CT window, else z-score."""
    return ct_window(pixels, window) if window is not None else zscore(pixels)


def prepare_window(prepare_cfg: dict) -> tuple[float, float] | None:
    """``prepare.ct_window`` as floats, or None for MRI organs (z-score)."""
    window = prepare_cfg.get("ct_window")
    return (float(window[0]), float(window[1])) if window else None


def load_nifti_canonical(path: Path) -> np.ndarray:
    """Load a NIfTI volume reoriented to RAS so axial slices are ``vol[..., k]``."""
    import nibabel as nib

    img = nib.as_closest_canonical(nib.load(str(path)))
    data = np.asarray(img.dataobj)
    if data.ndim == 4:  # multi-channel volume: keep the first channel
        data = data[..., 0]
    if data.ndim != 3:
        raise ValueError(f"{path.name}: expected a 3D volume, got shape {data.shape}")
    return data


def axial_slice(volume: np.ndarray, index: int) -> np.ndarray:
    """Axial slice rotated so anterior is up for display (training uses the same)."""
    return np.rot90(volume[..., index]).copy()


def find_volume_pairs(root: Path) -> list[tuple[str, Path, Path]]:
    """Return ``(case_id, image, label)`` for KiTS23 or MSD directory layouts."""
    root = root.resolve()
    pairs: list[tuple[str, Path, Path]] = []

    # KiTS19/23: <root>/**/case_00000/imaging.nii.gz + segmentation.nii.gz
    for img in sorted(root.rglob("imaging.nii.gz")):
        seg = img.parent / "segmentation.nii.gz"
        if seg.is_file():
            pairs.append((img.parent.name.removeprefix("case_"), img, seg))
    if pairs:
        return pairs

    # MSD: <root>/**/imagesTr/liver_0.nii.gz + labelsTr/liver_0.nii.gz
    for images_dir in sorted(root.rglob("imagesTr")):
        labels_dir = images_dir.parent / "labelsTr"
        for img in sorted(images_dir.iterdir()):
            # MSD tarballs ship macOS "._" resource forks alongside real files.
            if img.name.startswith(".") or not is_nifti(img.name):
                continue
            seg = labels_dir / img.name
            if seg.is_file():
                case = img.name.split(".")[0]
                pairs.append((case, img, seg))
    return pairs


def load_npz_slice(path: Path) -> tuple[np.ndarray, np.ndarray | None]:
    """Return image (C,H,W) float32 and optional mask (H,W) int64."""
    with np.load(path) as data:
        image = np.asarray(data["image"], dtype=np.float32)
        mask = np.asarray(data["mask"], dtype=np.int64) if "mask" in data else None
    if image.ndim == 2:
        image = image[None]
    return image, mask


def fit_channels(image: np.ndarray, channels: int) -> np.ndarray:
    c = image.shape[0]
    if c < channels:
        pad = np.zeros((channels - c, *image.shape[1:]), dtype=np.float32)
        return np.concatenate([image, pad], axis=0)
    return image[:channels]


class SliceNPZDataset(Dataset):
    """2D slices produced by ``scripts/prepare_volumes.py``."""

    def __init__(
        self,
        root: str | Path,
        *,
        split: str = "train",
        val_fraction: float = 0.2,
        seed: int = 42,
        max_patients: int | None = None,
        image_size: int = 128,
        in_channels: int = 1,
        num_classes: int | None = None,
        transform: Any | None = None,
        **_: Any,
    ) -> None:
        self.root = Path(root)
        self.image_size = image_size
        self.in_channels = in_channels
        self.num_classes = num_classes
        self.transform = transform

        by_case: dict[str, list[Path]] = {}
        for path in sorted(self.root.rglob("case_*_slice_*.npz")):
            m = SLICE_NAME.fullmatch(path.stem)
            if m:
                by_case.setdefault(m["case"], []).append(path)
        if not by_case:
            raise FileNotFoundError(
                f"No case_*_slice_*.npz files under {self.root}. "
                "Run scripts/prepare_volumes.py --organ <organ> first."
            )

        case_ids = sorted(by_case)
        rng = np.random.default_rng(seed)
        rng.shuffle(case_ids)
        if max_patients is not None:
            case_ids = case_ids[: max(1, int(max_patients))]

        n_val = max(1, round(len(case_ids) * val_fraction)) if len(case_ids) > 1 else 0
        val_ids = case_ids[:n_val]
        train_ids = case_ids[n_val:] or case_ids
        chosen = train_ids if split == "train" else (val_ids or case_ids[-1:])

        self.paths = [p for cid in sorted(chosen) for p in by_case[cid]]

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor | str]:
        path = self.paths[index]
        image, mask = load_npz_slice(path)
        if mask is None:
            raise ValueError(f"{path}: training slice has no mask")
        if self.num_classes is not None:
            mask = np.where(mask < self.num_classes, mask, 0)
        image = fit_channels(image, self.in_channels)
        if self.image_size:
            image, mask = _resize_hw(image, mask, self.image_size)
        sample = {
            "image": torch.from_numpy(np.ascontiguousarray(image)),
            "mask": torch.from_numpy(np.ascontiguousarray(mask)).long(),
            "path": str(path),
        }
        if self.transform is not None:
            sample = self.transform(sample)
        return sample
