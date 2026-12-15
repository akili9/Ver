"""Neuro FastAPI service: health, per-organ model info, and slice prediction."""

from __future__ import annotations

import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from neuro.config import project_root
from neuro.data.dataset import (
    SUPPORTED_HDF5_SUFFIXES,
    is_brats_slice_filename,
    validate_brats_h5,
)
from neuro.data.volumes import NIFTI_SUFFIXES
from neuro.inference import SegmentationService, ServiceRegistry
from neuro.organs import DEFAULT_ORGAN, ORGANS

from api.auth import UserOut, current_user
from api.auth import router as auth_router

ROOT = project_root()
registry = ServiceRegistry()
DICOM_SUFFIXES = {".dcm", ".dicom"}


def upload_suffix(filename: str) -> str:
    name = filename.lower()
    return ".nii.gz" if name.endswith(".nii.gz") else Path(name).suffix


def get_service(organ: str | None) -> SegmentationService:
    try:
        return registry.get(organ)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc.args[0])) from exc


@asynccontextmanager
async def lifespan(_app: FastAPI):
    for key in ORGANS:
        try:
            registry.get(key).load()
        except FileNotFoundError as exc:
            # Allow boot without weights; /predict will error clearly per organ
            print(f"Warning: {exc}")
    yield


app = FastAPI(
    title="Neuro",
    description="2D tumor segmentation API: brain MRI (BraTS), kidney / liver / lung CT",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    device: str
    models_loaded: dict[str, bool] = Field(default_factory=dict)


class ModelResponse(BaseModel):
    organ: str
    name: str
    checkpoint: str
    loaded: bool
    device: str
    image_size: int
    num_classes: int
    in_channels: int
    out_channels: int
    epoch: int | None = None
    val_dice: float | None = None


class PredictResponse(BaseModel):
    source: str
    organ: str = DEFAULT_ORGAN
    dataset: str
    organism: str
    organism_basis: str
    image_size: list[int]
    class_pixel_counts: dict[str, int]
    finding_pixel_count: int = 0
    has_ground_truth: bool
    gt_class_pixel_counts: dict[str, int] | None = None
    image_png_base64: str = Field(description="Grayscale MRI/CT slice as PNG base64")
    mask_png_base64: str = Field(description="Colorized predicted mask PNG base64")
    overlay_png_base64: str = Field(description="Scan + mask overlay PNG base64")
    source_format: str = "BraTS HDF5"
    metadata: dict[str, str] = Field(default_factory=dict)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    loaded: dict[str, bool] = {}
    for key in ORGANS:
        svc = registry.get(key)
        # Pick up checkpoints added after startup (e.g. newly trained liver/lung weights)
        if not svc.meta.get("loaded") and svc.checkpoint_path.is_file():
            try:
                svc.load()
            except Exception as exc:  # corrupt/incompatible file: report as not loaded
                print(f"Warning: could not load {key} model: {exc}")
        loaded[key] = bool(svc.meta.get("loaded"))
    return HealthResponse(
        status="ok",
        model_loaded=loaded[DEFAULT_ORGAN],
        device=str(registry.get(DEFAULT_ORGAN).device),
        models_loaded=loaded,
    )


@app.get("/organs")
def organs() -> list[dict[str, Any]]:
    """Supported organs, their label classes and whether a trained model exists."""
    return registry.available()


@app.get("/model", response_model=ModelResponse)
def model_info(organ: str = Query(DEFAULT_ORGAN)) -> ModelResponse:
    m = get_service(organ).meta
    model_cfg: dict[str, Any] = m.get("model") or {}
    return ModelResponse(
        organ=str(m.get("organ", organ)),
        name=str(model_cfg.get("name", "unet2d")),
        checkpoint=str(m.get("checkpoint", "")),
        loaded=bool(m.get("loaded")),
        device=str(m.get("device", "")),
        image_size=int(m.get("image_size", 0)),
        num_classes=int(m.get("num_classes", 0)),
        in_channels=int(model_cfg.get("in_channels", 4)),
        out_channels=int(model_cfg.get("out_channels", 4)),
        epoch=m.get("epoch"),
        val_dice=m.get("val_dice"),
    )


def run_prediction(
    service: SegmentationService, path: Path, filename: str, slice_index: int | None
) -> dict[str, Any]:
    suffix = upload_suffix(filename)
    if suffix in DICOM_SUFFIXES:
        return service.predict_dicom(path)
    if suffix in SUPPORTED_HDF5_SUFFIXES:
        validate_brats_h5(path, filename=filename)
        return service.predict_h5(path)
    if suffix in NIFTI_SUFFIXES:
        return service.predict_nifti(path, slice_index)
    if suffix == ".npz":
        return service.predict_npz(path)
    raise ValueError(f"Unsupported file extension '{suffix}'")


@app.post("/predict", response_model=PredictResponse)
async def predict(
    file: UploadFile = File(..., description="Scan slice or volume for the chosen organ"),
    organ: str = Form(DEFAULT_ORGAN, description=f"One of: {', '.join(ORGANS)}"),
    slice_index: int | None = Form(None, description="Axial slice for NIfTI volumes"),
    _user: UserOut = Depends(current_user),
) -> PredictResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    service = get_service(organ)
    spec = service.organ
    suffix = upload_suffix(file.filename)
    if suffix not in spec.upload_formats:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file extension '{suffix or '(none)'}' for the "
                f"{spec.display_name.lower()} model. Upload one of: "
                f"{', '.join(spec.upload_formats)}."
            ),
        )
    if suffix in SUPPORTED_HDF5_SUFFIXES and not is_brats_slice_filename(file.filename):
        raise HTTPException(
            status_code=400,
            detail=(
                "Expected a BraTS slice filename like volume_1_slice_10.h5; "
                "the model is trained for human BraTS MRI slices only"
            ),
        )

    try:
        service.load()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Empty upload")

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        tmp.write(raw)
        tmp.flush()
        try:
            result = run_prediction(service, Path(tmp.name), file.filename, slice_index)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=400,
                detail=f"This file could not be read as a supported research scan: {exc}",
            ) from exc

    result["source"] = file.filename
    return PredictResponse(**result)


@app.post("/predict/path", response_model=PredictResponse)
def predict_path(
    path: str = Query(..., description="Server-local path to a scan file"),
    organ: str = Query(DEFAULT_ORGAN),
    slice_index: int | None = Query(None),
    _user: UserOut = Depends(current_user),
) -> PredictResponse:
    """Predict from a server-local file path (dev convenience)."""
    p = Path(path)
    if not p.is_file():
        alt = ROOT / path
        if alt.is_file():
            p = alt
        else:
            raise HTTPException(status_code=404, detail=f"File not found: {path}")
    service = get_service(organ)
    try:
        service.load()
        result = run_prediction(service, p, p.name, slice_index)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Inference failed: {exc}") from exc
    return PredictResponse(**result)
