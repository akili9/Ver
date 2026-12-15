# Neuro

**Segment tumors and organs on MRI and CT: brain, kidney, liver, lung and heart.**

[![Python 3.10–3.12](https://img.shields.io/badge/python-3.10%E2%80%933.12-A8D5BA)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-7FB69A)](https://pytorch.org/)
[![MONAI](https://img.shields.io/badge/MONAI-1.3+-A8D5BA)](https://monai.io/)
[![FastAPI](https://img.shields.io/badge/FastAPI-A8D5BA)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-Apache%202.0-7FB69A)](LICENSE)

> I built Neuro so a computer can help spot tumors on MRI and CT scans, then show a plain-English result in a simple web UI. It started with the brain; the same pipeline now covers kidney, liver, lung and heart.

This repo is my research-to-demo pipeline: train one 2D segmentation model per organ, serve them all from one FastAPI service, and review findings in one frontend. Pick an organ, drop in a scan, get an overlay.

---

## The problem I’m tackling

Scans are packed with information, but **finding and outlining a tumor by hand is slow, tiring, and easy to miss on a busy day**. Specialists already know how to read scans; the bottleneck is time and consistency when every pixel of a lesion may matter for treatment planning. That holds for a glioma on brain MRI as much as a kidney or liver tumor on abdominal CT.

```mermaid
flowchart LR
  subgraph today ["Today without AI assist"]
    Scan[MRI / CT arrives] --> Human[Expert looks through dozens of cuts]
    Human --> Draw[Hand-draw where the tumor is]
    Draw --> Wait[Planning waits on that outline]
  end

  subgraph pain ["What goes wrong"]
    Miss[Subtle spots get missed]
    Vary[Two readers draw different borders]
    Slow[Overnight / high volume piles up]
  end

  Wait -.-> Miss
  Wait -.-> Vary
  Wait -.-> Slow
```

| Pain | In plain language |
|------|-------------------|
| **Scale** | More scans than specialist hours |
| **Consistency** | Outlines differ person to person |
| **Latency** | Waiting on a careful contour delays care planning |
| **Coverage** | Not every site has a specialist for every organ at 2 a.m. |

**What Neuro does about it:** for each organ I train a model to paint “look here” on each 2D cut of a scan, then expose all of them through one API + UI so a human can still decide. The AI is an assistant, not a doctor.

See also [OR comparison](docs/or-comparison.md) and the [case study](docs/case-study.md).

---

## Organs

Every organ gets its **own** model, because a network trained on 4-channel brain MRI can’t read a single-channel abdominal CT. They share everything else: data loader, U-Net, training loop, API and UI. Each organ is one entry in [`src/neuro/organs.py`](src/neuro/organs.py) (classes, colors, upload formats) plus one YAML config.

| Organ | Dataset | Modality | Classes | Config | Checkpoint |
|-------|---------|----------|---------|--------|------------|
| **Brain** | [BraTS 2020](https://www.kaggle.com/datasets/awsaf49/brats2020-training-data) | MRI (4 sequences) | necrotic core, edema, enhancing tumor | `configs/brats2d_unet.yaml` | `checkpoints/best.pt` |
| **Kidney** | [KiTS23](https://github.com/neheller/kits23) | CT | kidney, tumor, cyst | `configs/kidney2d_unet.yaml` | `checkpoints/kidney/best.pt` |
| **Liver** | [MSD Task03](http://medicaldecathlon.com) (LiTS) | CT | liver, tumor | `configs/liver2d_unet.yaml` | `checkpoints/liver/best.pt` |
| **Lung** | [MSD Task06](http://medicaldecathlon.com) | CT | tumor | `configs/lung2d_unet.yaml` | `checkpoints/lung/best.pt` |
| **Heart** | [MSD Task02](http://medicaldecathlon.com) | MRI | left atrium (anatomy, no lesion class) | `configs/heart2d_unet.yaml` | `checkpoints/heart/best.pt` |

The verdict counts only **finding** classes (tumor, cyst, the brain tumor regions), never the normal kidney/liver outline. Heart is anatomy-only: it outlines the left atrium and reports that, not a finding.

---

## Where the data came from

| Organ | Source | What I pulled | License |
|-------|--------|---------------|---------|
| Brain | Kaggle [`awsaf49/brats2020-training-data`](https://www.kaggle.com/datasets/awsaf49/brats2020-training-data) | Per-slice **HDF5** (`volume_*_slice_*.h5`, ~57k slices) via Kaggle API (`scripts/download_brats.py`) | BraTS challenge terms |
| Liver, lung, heart | Medical Segmentation Decathlon, MONAI’s S3 mirror `msd-for-monai.s3-us-west-2.amazonaws.com` | NIfTI volumes (`imagesTr/`, `labelsTr/`) | CC-BY-SA 4.0 |
| Kidney | KiTS23: images from Hugging Face `neheller/KiTS-Challenge-Imaging`, labels from `github.com/neheller/kits23` | NIfTI volumes (`case_*/imaging.nii.gz` + `segmentation.nii.gz`) | CC-BY-NC-SA 4.0 (**non-commercial**) |

Everything lives under `data/` (gitignored). The full CT datasets are 9–30 GB each, so `scripts/download_organ_data.py --cases N` fetches only a sample. For MSD it reads the tar’s headers with HTTP range requests and downloads just the chosen image/label pairs.

**Brain details:** 4 MRI channels (T1, T1ce, T2, FLAIR) + a tumor mask per slice; labels mark core / edema / enhancing regions. Mid-stack slices usually have tumor; top/bottom cuts are often clear. Demo picks are in [TESTS.md](docs/TESTS.md).

---

## How I trained it

A **2D U-Net** (MONAI + PyTorch) per organ maps each cut → a colored map of “normal” vs “suspicious” pixels.

```mermaid
flowchart LR
  H5["Brain: HDF5 slices"] --> Prep["Normalize + resize"]
  NII["CT / MRI: NIfTI volumes"] --> Slice["prepare_volumes.py<br/>CT window or z-score → .npz slices"] --> Prep
  Prep --> UNet["2D U-Net (one per organ)"]
  UNet --> Loss["Compare to expert mask"]
  Loss --> Weights["checkpoints/&lt;organ&gt;/best.pt"]
  Weights --> API["FastAPI + UI"]
```

| Step | What I did |
|------|------------|
| **Model** | MONAI `UNet`: 4 input channels for brain, 1 for every other organ |
| **Intensity** | Brain + heart MRI: z-score. CT: clipped to an organ-specific Hounsfield window (`prepare.ct_window`) and scaled to [0, 1] |
| **Loss** | Cross-entropy for brain; Dice + cross-entropy for the others (the target is a tiny fraction of each slice) |
| **Metric** | Global Dice on a held-out patient split (overlap summed over every val slice, so empty slices can’t inflate it; no slice leakage across patients) |
| **Configs** | `configs/<organ>2d_unet.yaml`, CPU-friendly (64–256 px, small patient subsets) |
| **Scripts** | `scripts/train.py --organ <organ>`, `scripts/evaluate.py --organ <organ>` |
| **Smoke tests** | Synthetic data first (`make_synthetic_brats.py`, `make_synthetic_ct.py`), so the loop worked before real downloads finished |

### Current results (CPU, small samples)

Global Dice on held-out patients, mean over foreground classes:

| Organ | Patients (train / val) | Epochs | Dice | Notes |
|-------|------------------------|--------|------|-------|
| Heart | 16 / 4 | 20 | **0.81** | Full MSD Task02 |
| Liver | 3 / 1 | 20 | **0.42** | Liver outline 0.83, tumor 0.00: finds the organ, not yet the lesions |
| Brain | 6 / 2 | 5 | **0.17** | 64 px, 8-patient subset; edema 0.34, core 0.13, enhancing 0.04 |
| Kidney | 2 / 1 | 20 | **0.08** | Kidney outline 0.23, tumor and cyst 0.00 |
| Lung | 3 / 1 | 30 | **0.00** | Predicts no tumor yet: ~25 tumor slices isn’t enough |

Honest note for demos: only heart is a usable model so far. Liver finds the organ but not its tumors, and brain, kidney and lung are **pipeline proofs**. Tumor classes need far more patients than these samples (and ideally a GPU). Earlier brain numbers (~0.80) came from a batch-averaged Dice that scored empty slices as perfect; the table above uses the corrected metric.

---

## Docs

| Document | What it covers |
|----------|----------------|
| [Technical Architecture](docs/architecture.md) | Pipeline, models, imaging stack, FastAPI serving, metrics |
| [Case Study](docs/case-study.md) | Problem, audience, and product framing |
| [OR comparison](docs/or-comparison.md) | Manual vs AI outline in a normal OR |
| [Development log](docs/dev-log.md) | Sprint notes and milestones |
| [TESTS](docs/TESTS.md) | Which brain `.h5` scans show tumor vs clear |
| [Research DICOM demo](docs/dicom-demo.md) | Supported DICOM upload behavior and limitations |

---

## Tech stack

| Component     | Technology |
|---------------|------------|
| Deep Learning | PyTorch 2.x + MONAI |
| Data          | BraTS 2020 HDF5 slices; KiTS23 + Medical Segmentation Decathlon NIfTI volumes (nibabel) |
| Training      | 2D U-Net per organ, CPU-friendly configs |
| API           | FastAPI |
| Packaging     | [uv](https://docs.astral.sh/uv/) |
| Frontend      | Vite + React (**pnpm**) |

**Python:** `>=3.10,<3.13`. I use **3.12** (PyTorch wheels don’t support 3.13+ yet).

---

## Quick start

### Prerequisites

- Python **3.12** via [uv](https://docs.astral.sh/uv/)
- Brain: BraTS data under `data/brats2020/` (or run `scripts/download_brats.py` with `KAGGLE_API_TOKEN`)
- Other organs: `scripts/download_organ_data.py` (below)

### Environment

```bash
uv venv --python 3.12
source .venv/bin/activate

# If /tmp is small:
# export TMPDIR=$HOME/.cache/uv-tmp UV_CACHE_DIR=$HOME/.cache/uv

uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
uv pip install -e .
```

### Train / evaluate

```bash
# Brain (BraTS HDF5 slices)
python scripts/train.py --organ brain --epochs 5 --max-patients 8
python scripts/evaluate.py --organ brain

# Any other organ: download a sample → slice it → train → evaluate
python scripts/download_organ_data.py --organ liver --cases 5   # drop --cases for the full dataset
python scripts/prepare_volumes.py --organ liver
python scripts/train.py --organ liver --epochs 20
python scripts/evaluate.py --organ liver
```

`--organ` is one of `brain`, `kidney`, `liver`, `lung`, `heart` (default `brain`). To smoke-test a CT organ without downloading anything: `python scripts/make_synthetic_ct.py --organ liver`, then `prepare_volumes.py --organ liver --raw-root data/liver/synthetic`.

### API + UI

```bash
# Terminal A
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

# Terminal B
cd frontend && pnpm install && pnpm dev
```

Open http://localhost:5173, pick an organ, and drop in a scan. The API loads every organ that has a checkpoint at startup.

| Endpoint | What it does |
|----------|--------------|
| `GET /organs` | Organs, their classes/colors, and whether each has a trained model |
| `GET /health` | Service status + `models_loaded` per organ |
| `GET /model?organ=heart` | Checkpoint details for one organ |
| `POST /predict` | Multipart `file` + `organ` (default `brain`) + optional `slice_index` |

| Organ | Upload formats |
|-------|----------------|
| Brain | BraTS `.h5` / `.hdf5` slice, single `.dcm` MR image |
| Kidney, liver, lung, heart | `.nii` / `.nii.gz` volume, prepared `.npz` slice, single `.dcm` image |

Uploading a whole NIfTI volume makes the model scan every slice and return the one with the largest finding (or largest outline, for heart); pass `slice_index` to choose one yourself.

### Sample cases

The UI has reference samples for each organ that work **without the API**: three BraTS slices for brain, and two each for liver, lung and heart, taken from **held-out patients** the models never trained on. Each non-brain sample also offers its slice as a downloadable `.npz`, so you can drop it straight back into the upload box to test the model. Regenerate them with:

```bash
python scripts/export_demo_cases.py      # brain (BraTS)
python scripts/export_organ_demos.py     # liver, lung, heart → frontend/public/demos/index.json
```

Colored areas in samples are the **expert dataset label**, not a model prediction.

### Research DICOM demo

The upload endpoint also accepts a single `.dcm` / `.dicom` image. For brain, Neuro normalizes the MR image and pads the three missing BraTS channels so the 2D model can produce a review overlay. For CT organs it converts pixels to Hounsfield units with the DICOM rescale slope/intercept, then applies the organ’s window. This is a research/demo adapter, not a full clinical DICOM-series workflow: it does not reconstruct a study, identify all MRI sequences, or provide a 3D volume measurement. The result is an AI draft for clinician review, not a diagnosis.

---

## License

Apache 2.0, see [LICENSE](LICENSE). Datasets keep their own licenses (see [Where the data came from](#where-the-data-came-from)).
