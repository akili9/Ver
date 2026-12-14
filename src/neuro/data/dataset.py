"""BraTS 2020 HDF5 slice dataset (awsaf49/brats2020-training-data)."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import h5py
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset

# Official BraTS labels contiguous class indices for CrossEntropy
BRATS_LABEL_MAP = {0: 0, 1: 1, 2: 2, 4: 3}
SUPPORTED_HDF5_SUFFIXES = {".h5", ".hdf5"}
BRATS_SLICE_NAME = re.compile(r"^volume_[^/]+_slice_[^/]+$", re.IGNORECASE)


def is_brats_slice_filename(filename: str) -> bool:
    """Return whether a name follows the BraTS per-slice naming contract."""
    return bool(BRATS_SLICE_NAME.fullmatch(Path(filename).stem))


def validate_brats_h5(path: Path, *, filename: str | None = None) -> None:
    """Validate the minimum human BraTS contract before model inference.

    A brain image by itself cannot reliably identify the species. Neuro therefore
    uses the dataset contract (BraTS provenance + expected HDF5 structure) and
    rejects an explicit non-human organism tag when one is present.
    """
    if path.suffix.lower() not in SUPPORTED_HDF5_SUFFIXES:
        raise ValueError("Expected a .h5 or .hdf5 file")
    source_name = filename or path.name
    if not is_brats_slice_filename(source_name):
        raise ValueError(
            "Expected a BraTS slice filename like volume_1_slice_10.h5; "
            "the model is trained for human BraTS MRI slices only"
        )

    with h5py.File(path, "r") as handle:
        organism_values = set()
        for key, value in handle.attrs.items():
            if key.lower() not in {"organism", "species", "subject_species"}:
                continue
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="replace")
            organism_values.add(str(value).strip().lower())
        if organism_values and not any(
            value in {"human", "homo sapiens", "homo_sapiens"}
            for value in organism_values
        ):
            raise ValueError(
                "This file is tagged as a non-human organism; "
                "the model only supports human BraTS MRI slices"
            )

        keys = set(handle.keys())
        if not ({"image", "mask"} <= keys or {"images", "masks"} <= keys):
            raise ValueError(
                "This is not a supported BraTS HDF5 slice: expected image/images "
                "and mask/masks datasets"
            )


def remap_brats_labels(mask: np.ndarray) -> np.ndarray:
    """Map BraTS labels {0,1,2,4} to {0,1,2,3}. Unknown labels become background."""
    out = np.zeros_like(mask, dtype=np.int64)
    for src, dst in BRATS_LABEL_MAP.items():
        out[mask == src] = dst
    return out


def find_data_dir(root: Path) -> Path:
    """Locate the directory that contains volume_*_slice_*.h5 files."""
    root = root.resolve()
    if any(root.glob("volume_*_slice_*.h5")):
        return root

    preferred = root / "BraTS2020_training_data" / "content" / "data"
    if preferred.is_dir() and any(preferred.glob("volume_*_slice_*.h5")):
        return preferred

    candidates = sorted(
        p
        for p in root.rglob("volume_*_slice_*.h5")
        if "_synthetic_backup" not in p.parts
    )
    if not candidates:
        raise FileNotFoundError(
            f"No volume_*_slice_*.h5 files under {root}. "
            "Download awsaf49/brats2020-training-data into data/brats2020/."
        )
    return candidates[0].parent


def find_metadata_csv(root: Path) -> Path | None:
    for name in (
        "BraTS20 Training Metadata.csv",
        "BraTS20_Training_Metadata.csv",
        "metadata.csv",
    ):
        direct = root / name
        if direct.is_file():
            return direct
        matches = [
            p for p in root.rglob(name) if "_synthetic_backup" not in p.parts
        ]
        if matches:
            return matches[0]
    return None


def _load_h5_pair(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Return image (C,H,W) float32 and mask (H,W) int64."""
    with h5py.File(path, "r") as f:
        keys = set(f.keys())
        if "image" in keys:
            image = np.asarray(f["image"])
        elif "images" in keys:
            image = np.asarray(f["images"])
        else:
            raise KeyError(f"{path}: expected 'image' key, found {sorted(keys)}")

        if "mask" in keys:
            mask = np.asarray(f["mask"])
        elif "masks" in keys:
            mask = np.asarray(f["masks"])
        else:
            raise KeyError(f"{path}: expected 'mask' key, found {sorted(keys)}")

    # image: (H,W,C) or (C,H,W)
    if image.ndim != 3:
        raise ValueError(f"{path}: image shape {image.shape}, expected 3D")
    if image.shape[0] in (1, 3, 4) and image.shape[-1] not in (1, 3, 4):
        pass  # already CHW-ish
    elif image.shape[-1] in (1, 3, 4):
        image = np.transpose(image, (2, 0, 1))
    else:
        # Prefer channels-last if last dim is smallest
        if image.shape[-1] < image.shape[0]:
            image = np.transpose(image, (2, 0, 1))

    # mask: (H,W), (H,W,C) one-hot, or (C,H,W)
    # awsaf49 HDF5 uses (H,W,3) one-hot without an explicit background channel.
    one_hot = False
    if mask.ndim == 3:
        if mask.shape[-1] <= 4 and mask.shape[0] > 4:
            if mask.max() <= 1:
                empty = mask.sum(axis=-1) == 0
                cls = mask.argmax(axis=-1).astype(np.int64) + 1
                cls[empty] = 0
                mask = cls
                one_hot = True
            else:
                mask = mask[..., 0]
        elif mask.shape[0] <= 4:
            if mask.max() <= 1:
                empty = mask.sum(axis=0) == 0
                cls = mask.argmax(axis=0).astype(np.int64) + 1
                cls[empty] = 0
                mask = cls
                one_hot = True
            else:
                mask = mask[0]
        else:
            mask = mask[..., 0] if mask.shape[-1] < mask.shape[0] else mask[0]

    image = image.astype(np.float32)
    if one_hot:
        mask = mask.astype(np.int64)
    else:
        mask = remap_brats_labels(mask.astype(np.int64))
    return image, mask


def _normalize_per_channel(image: np.ndarray) -> np.ndarray:
    out = image.copy()
    for c in range(out.shape[0]):
        ch = out[c]
        nonzero = ch[ch > 0]
        if nonzero.size == 0:
            continue
        mean = nonzero.mean()
        std = nonzero.std()
        if std < 1e-6:
            std = 1.0
        out[c] = (ch - mean) / std
    return out


def _resize_hw(
    image: np.ndarray, mask: np.ndarray | None, size: int
) -> tuple[np.ndarray, np.ndarray | None]:
    """Nearest resize to (size, size) without adding heavy deps beyond torch."""
    img_t = torch.from_numpy(image).unsqueeze(0)  # 1,C,H,W
    img_t = torch.nn.functional.interpolate(
        img_t, size=(size, size), mode="bilinear", align_corners=False
    )
    if mask is None:
        return img_t.squeeze(0).numpy(), None
    msk_t = torch.from_numpy(mask).unsqueeze(0).unsqueeze(0).float()  # 1,1,H,W
    msk_t = torch.nn.functional.interpolate(msk_t, size=(size, size), mode="nearest")
    return img_t.squeeze(0).numpy(), msk_t.squeeze(0).squeeze(0).long().numpy()


class BraTSHDF5Dataset(Dataset):
    """2D BraTS slices from per-slice HDF5 files."""

    def __init__(
        self,
        root: str | Path,
        *,
        split: str = "train",
        val_fraction: float = 0.2,
        seed: int = 42,
        max_patients: int | None = None,
        image_size: int = 128,
        transform: Any | None = None,
        metadata_csv: str | Path | None = None,
    ) -> None:
        self.root = Path(root)
        self.data_dir = find_data_dir(self.root)
        self.image_size = image_size
        self.transform = transform
        self.split = split

        files = sorted(self.data_dir.glob("volume_*_slice_*.h5"))
        if not files:
            raise FileNotFoundError(f"No HDF5 slices in {self.data_dir}")

        # Group by volume / patient id
        by_volume: dict[int, list[Path]] = {}
        for path in files:
            # volume_{id}_slice_{n}.h5
            stem = path.stem  # volume_41_slice_0
            parts = stem.split("_")
            try:
                vol_idx = parts.index("volume")
                volume_id = int(parts[vol_idx + 1])
            except (ValueError, IndexError) as exc:
                raise ValueError(f"Unexpected filename: {path.name}") from exc
            by_volume.setdefault(volume_id, []).append(path)

        volume_ids = sorted(by_volume.keys())
        rng = np.random.default_rng(seed)
        rng.shuffle(volume_ids)

        if max_patients is not None:
            volume_ids = volume_ids[: max(1, int(max_patients))]

        n_val = max(1, int(round(len(volume_ids) * val_fraction))) if len(volume_ids) > 1 else 0
        val_ids = set(volume_ids[:n_val])
        train_ids = set(volume_ids[n_val:]) if n_val < len(volume_ids) else set(volume_ids)

        chosen = train_ids if split == "train" else val_ids
        if not chosen and split == "val":
            # tiny subset: reuse last patient for val
            chosen = {volume_ids[-1]}

        self.paths: list[Path] = []
        for vid in sorted(chosen):
            self.paths.extend(sorted(by_volume[vid]))

        # Optional metadata presence check (not required for indexing)
        meta_path = Path(metadata_csv) if metadata_csv else find_metadata_csv(self.root)
        self.metadata: pd.DataFrame | None = None
        if meta_path and meta_path.is_file():
            self.metadata = pd.read_csv(meta_path)

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, index: int) -> dict[str, torch.Tensor | str]:
        path = self.paths[index]
        image, mask = _load_h5_pair(path)
        image = _normalize_per_channel(image)

        # Ensure 4 channels (pad or crop)
        c = image.shape[0]
        if c < 4:
            pad = np.zeros((4 - c, image.shape[1], image.shape[2]), dtype=np.float32)
            image = np.concatenate([image, pad], axis=0)
        elif c > 4:
            image = image[:4]

        if self.image_size:
            image, mask = _resize_hw(image, mask, self.image_size)

        sample = {
            "image": torch.from_numpy(image.copy()),
            "mask": torch.from_numpy(mask.copy()).long(),
            "path": str(path),
        }
        if self.transform is not None:
            sample = self.transform(sample)
        return sample
