"""Organ registry: one entry per body part the pipeline can be trained for.

Each organ has its own dataset, modality, label set and checkpoint. A model trained
on brain MRI cannot segment a kidney CT, so organs never share weights; they share
the code path (dataset loader, U-Net, training loop, API, UI).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from neuro.config import project_root


@dataclass(frozen=True)
class OrganClass:
    name: str
    color: tuple[int, int, int]
    # Whether pixels of this class count as a "finding" (tumor / lesion) in the
    # verdict, as opposed to the normal organ outline.
    finding: bool = True


@dataclass(frozen=True)
class OrganSpec:
    key: str
    display_name: str
    modality: str  # "MR" or "CT"
    dataset: str
    config: str  # repo-relative YAML path
    classes: tuple[OrganClass, ...]  # index 0 is background, excluded here
    upload_formats: tuple[str, ...] = field(default_factory=tuple)

    @property
    def config_path(self) -> Path:
        return project_root() / self.config

    @property
    def num_classes(self) -> int:
        return len(self.classes) + 1

    def class_colors(self) -> dict[int, tuple[int, int, int]]:
        return {i + 1: c.color for i, c in enumerate(self.classes)}

    def finding_class_ids(self) -> list[int]:
        return [i + 1 for i, c in enumerate(self.classes) if c.finding]

    def to_public(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "display_name": self.display_name,
            "modality": self.modality,
            "dataset": self.dataset,
            "upload_formats": list(self.upload_formats),
            "classes": [
                {
                    "id": i + 1,
                    "name": c.name,
                    "color": "#%02x%02x%02x" % c.color,
                    "finding": c.finding,
                }
                for i, c in enumerate(self.classes)
            ],
        }


ORGANS: dict[str, OrganSpec] = {
    "brain": OrganSpec(
        key="brain",
        display_name="Brain",
        modality="MR",
        dataset="BraTS 2020",
        config="configs/brats2d_unet.yaml",
        classes=(
            OrganClass("Necrotic / non-enhancing core", (180, 60, 60)),
            OrganClass("Edema", (60, 140, 100)),
            OrganClass("Enhancing tumor", (220, 180, 60)),
        ),
        upload_formats=(".h5", ".hdf5", ".dcm", ".dicom"),
    ),
    "kidney": OrganSpec(
        key="kidney",
        display_name="Kidney",
        modality="CT",
        dataset="KiTS23",
        config="configs/kidney2d_unet.yaml",
        classes=(
            OrganClass("Kidney", (90, 130, 200), finding=False),
            OrganClass("Tumor", (220, 80, 60)),
            OrganClass("Cyst", (220, 180, 60)),
        ),
        upload_formats=(".nii", ".nii.gz", ".npz", ".dcm", ".dicom"),
    ),
    "liver": OrganSpec(
        key="liver",
        display_name="Liver",
        modality="CT",
        dataset="MSD Task03 Liver (LiTS)",
        config="configs/liver2d_unet.yaml",
        classes=(
            OrganClass("Liver", (90, 160, 120), finding=False),
            OrganClass("Tumor", (220, 80, 60)),
        ),
        upload_formats=(".nii", ".nii.gz", ".npz", ".dcm", ".dicom"),
    ),
    "lung": OrganSpec(
        key="lung",
        display_name="Lung",
        modality="CT",
        dataset="MSD Task06 Lung",
        config="configs/lung2d_unet.yaml",
        classes=(OrganClass("Tumor", (220, 80, 60)),),
        upload_formats=(".nii", ".nii.gz", ".npz", ".dcm", ".dicom"),
    ),
    # Anatomy-only: the label outlines a normal structure, there is no lesion class.
    "heart": OrganSpec(
        key="heart",
        display_name="Heart",
        modality="MR",
        dataset="MSD Task02 Heart",
        config="configs/heart2d_unet.yaml",
        classes=(OrganClass("Left atrium", (200, 90, 140), finding=False),),
        upload_formats=(".nii", ".nii.gz", ".npz", ".dcm", ".dicom"),
    ),
}

DEFAULT_ORGAN = "brain"


def get_organ(key: str | None) -> OrganSpec:
    key = (key or DEFAULT_ORGAN).strip().lower()
    if key not in ORGANS:
        raise KeyError(f"Unknown organ '{key}'. Choose one of: {', '.join(ORGANS)}")
    return ORGANS[key]
