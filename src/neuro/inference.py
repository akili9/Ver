"""Inference helpers: load checkpoint, run 2D segmentation, encode overlays."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

import numpy as np
import pydicom
import torch
from PIL import Image

from neuro.config import load_config, project_root
from neuro.data.dataset import (
    _load_h5_pair,
    _normalize_per_channel,
    _resize_hw,
)
from neuro.data.volumes import (
    axial_slice,
    fit_channels,
    load_nifti_canonical,
    load_npz_slice,
    normalize_slice,
    prepare_window,
)
from neuro.models import build_model
from neuro.organs import ORGANS, OrganSpec, get_organ

# Brain colors kept for backwards compatibility with scripts that import them.
CLASS_COLORS = ORGANS["brain"].class_colors()


class SegmentationService:
    """Lazy-loaded model for one organ, used by the FastAPI app."""

    def __init__(
        self,
        organ: str | OrganSpec = "brain",
        checkpoint: Path | None = None,
        config_path: Path | None = None,
        device: str | None = None,
    ) -> None:
        root = project_root()
        self.organ = organ if isinstance(organ, OrganSpec) else get_organ(organ)
        self.config_path = config_path or self.organ.config_path
        self.cfg = load_config(self.config_path)
        ckpt_dir = root / self.cfg.get("train", {}).get("checkpoint_dir", "checkpoints")
        self.checkpoint_path = checkpoint or (ckpt_dir / "best.pt")
        self.colors = self.organ.class_colors()
        if device:
            self.cfg["device"] = device

        requested = self.cfg.get("device", "cpu")
        if requested == "cuda" and not torch.cuda.is_available():
            requested = "cpu"
        self.device = torch.device(requested)

        self.model: torch.nn.Module | None = None
        self.meta: dict[str, Any] = {
            "organ": self.organ.key,
            "checkpoint": str(self.checkpoint_path),
            "loaded": False,
            "device": str(self.device),
            "model": self.cfg.get("model", {}),
            "image_size": int(self.cfg["data"]["image_size"]),
            "num_classes": int(self.cfg["data"]["num_classes"]),
        }

    def load(self) -> None:
        if self.model is not None:
            return
        if not self.checkpoint_path.is_file():
            raise FileNotFoundError(
                f"No trained {self.organ.display_name.lower()} model yet "
                f"(missing {self.checkpoint_path}). "
                f"Run: python scripts/train.py --organ {self.organ.key}"
            )
        ckpt = torch.load(self.checkpoint_path, map_location=self.device, weights_only=False)
        if "config" in ckpt and isinstance(ckpt["config"], dict):
            saved = ckpt["config"]
            self.cfg["model"] = saved.get("model", self.cfg["model"])
            if "data" in saved and "num_classes" in saved["data"]:
                self.cfg["data"]["num_classes"] = saved["data"]["num_classes"]
            if "data" in saved and "image_size" in saved["data"]:
                self.cfg["data"]["image_size"] = saved["data"]["image_size"]
            if "prepare" in saved:
                self.cfg["prepare"] = saved["prepare"]

        model = build_model(self.cfg).to(self.device)
        model.load_state_dict(ckpt["model"])
        model.eval()
        self.model = model
        self.meta.update(
            {
                "loaded": True,
                "epoch": ckpt.get("epoch"),
                "val_dice": ckpt.get("val_dice"),
                "image_size": int(self.cfg["data"]["image_size"]),
                "num_classes": int(self.cfg["data"]["num_classes"]),
                "model": self.cfg.get("model", {}),
                "device": str(self.device),
            }
        )

    def preprocess_h5(self, path: Path) -> tuple[torch.Tensor, np.ndarray | None, np.ndarray]:
        """Return (image CHW float tensor, mask HW or None, display RGB uint8)."""
        image, mask = _load_h5_pair(path)
        image = _normalize_per_channel(image)
        c = image.shape[0]
        if c < 4:
            pad = np.zeros((4 - c, image.shape[1], image.shape[2]), dtype=np.float32)
            image = np.concatenate([image, pad], axis=0)
        elif c > 4:
            image = image[:4]

        size = int(self.cfg["data"]["image_size"])
        image, mask = _resize_hw(image, mask, size)

        # Display: average first 3 modalities → grayscale RGB
        vis = image[:3].mean(axis=0)
        vis = vis - vis.min()
        denom = vis.max() - vis.min()
        if denom < 1e-6:
            denom = 1.0
        vis = (vis / denom * 255.0).astype(np.uint8)
        rgb = np.stack([vis, vis, vis], axis=-1)

        tensor = torch.from_numpy(image.copy()).float()
        return tensor, mask, rgb

    def preprocess_dicom(
        self, path: Path
    ) -> tuple[torch.Tensor, np.ndarray, dict[str, str]]:
        """Read one research DICOM image and adapt it to the four-channel model.

        A single DICOM file usually represents one sequence, while this model was
        trained on four registered BraTS sequences. Missing channels are padded so
        the upload can be demonstrated safely, but the result is not equivalent to
        a full multi-sequence clinical study.
        """
        dataset = pydicom.dcmread(path, force=False)
        if not hasattr(dataset, "PixelData"):
            raise ValueError("DICOM image has no pixel data")
        pixels = np.asarray(dataset.pixel_array)
        if pixels.ndim == 3:
            pixels = pixels[pixels.shape[0] // 2]
        if pixels.ndim != 2:
            raise ValueError(f"Expected a 2D DICOM image, got shape {pixels.shape}")

        pixels = pixels.astype(np.float32)
        slope = float(getattr(dataset, "RescaleSlope", 1.0))
        intercept = float(getattr(dataset, "RescaleIntercept", 0.0))
        pixels = pixels * slope + intercept
        metadata = {
            "modality": str(getattr(dataset, "Modality", self.organ.modality)),
            "series_description": str(getattr(dataset, "SeriesDescription", "Unknown")),
            "rows": str(getattr(dataset, "Rows", pixels.shape[0])),
            "columns": str(getattr(dataset, "Columns", pixels.shape[1])),
        }
        if self.cfg["data"].get("format") == "slices_npz":
            # Single-series organs (CT, heart MRI). For CT, the rescale slope and
            # intercept above already map pixels to Hounsfield units.
            tensor, rgb = self._ct_tensor(self._normalize(pixels))
            return tensor, rgb, metadata

        image = pixels[None, ...]
        image = _normalize_per_channel(image)
        image = np.concatenate(
            [image, np.zeros((3, image.shape[1], image.shape[2]), dtype=np.float32)],
            axis=0,
        )
        size = int(self.cfg["data"]["image_size"])
        image, _ = _resize_hw(image, None, size)
        vis = image[0]
        vis = vis - vis.min()
        denom = vis.max() - vis.min()
        if denom < 1e-6:
            denom = 1.0
        rgb = np.stack([(vis / denom * 255.0).astype(np.uint8)] * 3, axis=-1)
        return torch.from_numpy(image.copy()).float(), rgb, metadata

    # ---- NIfTI-trained organs (kidney / liver / lung CT, heart MRI) ------------

    @property
    def in_channels(self) -> int:
        return int(self.cfg["model"].get("in_channels", 1))

    @property
    def window(self) -> tuple[float, float] | None:
        """CT window in HU, or None for MRI organs (z-score)."""
        return prepare_window(self.cfg.get("prepare", {}))

    def _normalize(self, pixels: np.ndarray) -> np.ndarray:
        return normalize_slice(pixels, self.window)

    def _ct_tensor(self, normalized: np.ndarray) -> tuple[torch.Tensor, np.ndarray]:
        """Normalized 2D slice → (model tensor, display RGB)."""
        size = int(self.cfg["data"]["image_size"])
        image = fit_channels(normalized[None].astype(np.float32), self.in_channels)
        image, _ = _resize_hw(image, None, size)
        vis = image[0]
        if self.window is None:  # z-scored MRI: stretch to the slice's own range
            vis = (vis - vis.min()) / max(float(vis.max() - vis.min()), 1e-6)
        gray = (np.clip(vis, 0, 1) * 255.0).astype(np.uint8)
        return torch.from_numpy(image.copy()).float(), np.stack([gray] * 3, axis=-1)

    def predict_npz(self, path: Path) -> dict[str, Any]:
        """A slice written by scripts/prepare_volumes.py (already normalized)."""
        image, mask = load_npz_slice(path)
        tensor, rgb = self._ct_tensor(image[0])
        if mask is not None:
            size = int(self.cfg["data"]["image_size"])
            _, mask = _resize_hw(image[:1], mask, size)
        pred = self.predict_array(tensor)
        result = self._pack_result(rgb, pred, mask, source=str(path))
        result["source_format"] = "Prepared CT slice (.npz)"
        return result

    def predict_nifti(self, path: Path, slice_index: int | None = None) -> dict[str, Any]:
        """A whole CT/MRI volume. Without ``slice_index`` the model scans every axial
        slice and returns the one with the most finding pixels."""
        volume = load_nifti_canonical(path)
        depth = volume.shape[-1]
        if slice_index is not None and not 0 <= slice_index < depth:
            raise ValueError(f"slice_index {slice_index} out of range 0..{depth - 1}")

        def prep(k: int) -> tuple[torch.Tensor, np.ndarray]:
            return self._ct_tensor(self._normalize(axial_slice(volume, k)))

        scanned = slice_index is None
        if scanned:
            # Anatomy-only organs (heart) have no finding class: pick the largest outline.
            findings = self.organ.finding_class_ids() or list(range(1, self.organ.num_classes))
            best_k, best_n = depth // 2, -1
            for start in range(0, depth, 32):
                ks = range(start, min(start + 32, depth))
                preds = self.predict_batch(torch.stack([prep(k)[0] for k in ks]))
                for k, pred in zip(ks, preds):
                    n = int(np.isin(pred, findings).sum())
                    if n > best_n:
                        best_k, best_n = k, n
            slice_index = best_k

        tensor, rgb = prep(slice_index)
        pred = self.predict_array(tensor)
        result = self._pack_result(rgb, pred, None, source=str(path))
        result["source_format"] = f"NIfTI {self.organ.modality} volume"
        result["metadata"] = {
            "slice_index": str(slice_index),
            "num_slices": str(depth),
            "slice_selection": "auto (largest region)" if scanned else "requested",
            "volume_shape": " x ".join(str(d) for d in volume.shape),
        }
        return result

    # ---- shared ------------------------------------------------------------------

    @torch.inference_mode()
    def predict_batch(self, images: torch.Tensor) -> np.ndarray:
        self.load()
        assert self.model is not None
        logits = self.model(images.to(self.device))
        return logits.argmax(dim=1).cpu().numpy().astype(np.int64)

    def predict_array(self, image: torch.Tensor) -> np.ndarray:
        return self.predict_batch(image.unsqueeze(0))[0]

    def predict_h5(self, path: Path) -> dict[str, Any]:
        image, gt_mask, rgb = self.preprocess_h5(path)
        pred = self.predict_array(image)
        return self._pack_result(rgb, pred, gt_mask, source=str(path))

    def predict_dicom(self, path: Path) -> dict[str, Any]:
        image, rgb, metadata = self.preprocess_dicom(path)
        pred = self.predict_array(image)
        result = self._pack_result(rgb, pred, None, source=str(path))
        result["dataset"] = "Research DICOM upload"
        result["source_format"] = "DICOM research image"
        result["metadata"] = metadata
        result["organism_basis"] = (
            "DICOM metadata and upload contract; not inferred from image pixels"
        )
        return result

    def _pack_result(
        self,
        rgb: np.ndarray,
        pred: np.ndarray,
        gt_mask: np.ndarray | None,
        source: str,
    ) -> dict[str, Any]:
        overlay = render_overlay(rgb, pred, colors=self.colors)
        class_counts = {
            str(c): int((pred == c).sum())
            for c in range(int(self.cfg["data"]["num_classes"]))
        }
        result: dict[str, Any] = {
            "source": source,
            "organ": self.organ.key,
            "dataset": self.organ.dataset,
            "organism": "Human (expected)",
            "organism_basis": (
                f"{self.organ.dataset}-compatible file contract; not inferred from image pixels"
            ),
            "finding_pixel_count": int(np.isin(pred, self.organ.finding_class_ids()).sum()),
            "image_size": list(pred.shape),
            "class_pixel_counts": class_counts,
            "image_png_base64": png_b64(rgb),
            "mask_png_base64": png_b64(colorize_mask(pred, self.colors)),
            "overlay_png_base64": png_b64(overlay),
        }
        if gt_mask is not None:
            result["has_ground_truth"] = True
            result["gt_class_pixel_counts"] = {
                str(c): int((gt_mask == c).sum())
                for c in range(int(self.cfg["data"]["num_classes"]))
            }
        else:
            result["has_ground_truth"] = False
        return result


def colorize_mask(
    mask: np.ndarray, colors: dict[int, tuple[int, int, int]] | None = None
) -> np.ndarray:
    h, w = mask.shape
    out = np.zeros((h, w, 3), dtype=np.uint8)
    for cls, color in (colors or CLASS_COLORS).items():
        out[mask == cls] = color
    return out


def render_overlay(
    rgb: np.ndarray,
    mask: np.ndarray,
    alpha: float = 0.45,
    colors: dict[int, tuple[int, int, int]] | None = None,
) -> np.ndarray:
    base = rgb.astype(np.float32)
    color = colorize_mask(mask, colors).astype(np.float32)
    tumor = mask > 0
    out = base.copy()
    out[tumor] = (1 - alpha) * base[tumor] + alpha * color[tumor]
    return out.astype(np.uint8)


def png_b64(arr: np.ndarray) -> str:
    img = Image.fromarray(arr)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


class ServiceRegistry:
    """One lazily created ``SegmentationService`` per organ."""

    def __init__(self, device: str | None = None) -> None:
        self.device = device
        self._services: dict[str, SegmentationService] = {}

    def get(self, organ: str | None) -> SegmentationService:
        spec = get_organ(organ)
        if spec.key not in self._services:
            self._services[spec.key] = SegmentationService(spec, device=self.device)
        return self._services[spec.key]

    def available(self) -> list[dict[str, Any]]:
        out = []
        for key in ORGANS:
            svc = self.get(key)
            out.append(
                {
                    **svc.organ.to_public(),
                    "model_loaded": bool(svc.meta.get("loaded")),
                    "checkpoint_available": svc.checkpoint_path.is_file(),
                    "val_dice": svc.meta.get("val_dice"),
                }
            )
        return out
