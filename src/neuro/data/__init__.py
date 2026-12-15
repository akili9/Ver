"""Data package."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from neuro.data.dataset import BraTSHDF5Dataset, remap_brats_labels
from neuro.data.volumes import SliceNPZDataset


def build_dataset(cfg: dict[str, Any], split: str, root: Path) -> BraTSHDF5Dataset | SliceNPZDataset:
    """Pick the dataset class from ``data.format`` (default: BraTS HDF5)."""
    data = cfg["data"]
    common = dict(
        split=split,
        val_fraction=float(data["val_fraction"]),
        seed=int(cfg.get("seed", 42)),
        max_patients=data.get("max_patients"),
        image_size=int(data["image_size"]),
    )
    fmt = data.get("format", "brats_h5")
    if fmt == "brats_h5":
        return BraTSHDF5Dataset(root, metadata_csv=data.get("metadata"), **common)
    if fmt == "slices_npz":
        return SliceNPZDataset(
            root,
            in_channels=int(cfg["model"]["in_channels"]),
            num_classes=int(data["num_classes"]),
            **common,
        )
    raise ValueError(f"Unknown data.format '{fmt}'")


__all__ = ["BraTSHDF5Dataset", "SliceNPZDataset", "build_dataset", "remap_brats_labels"]
