# Neuro

**Segment brain tumors on MRI with deep learning.**

[![Python 3.10–3.12](https://img.shields.io/badge/python-3.10%E2%80%933.12-A8D5BA)](https://www.python.org/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.x-7FB69A)](https://pytorch.org/)
[![MONAI](https://img.shields.io/badge/MONAI-1.3+-A8D5BA)](https://monai.io/)
[![FastAPI](https://img.shields.io/badge/FastAPI-A8D5BA)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-Apache%202.0-7FB69A)](LICENSE)

> I built Neuro so a computer can help spot brain tumors on MRI then show a plain-English result in a simple web UI.

This repo is my research-to-demo pipeline: train a 2D segmentation model on BraTS slices, serve it with FastAPI, and review findings in the frontend.

---

## The problem I’m tackling

Brain MRI is packed with information, but **finding and outlining a tumor by hand is slow, tiring, and easy to miss on a busy day**. Specialists already know how to read scans; the bottleneck is time and consistency when every pixel of a lesion may matter for treatment planning.

```mermaid
flowchart LR
  subgraph today ["Today without AI assist"]
    Scan[MRI arrives] --> Human[Expert looks through dozens of cuts]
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
| **Coverage** | Not every site has a neuro expert at 2 a.m. |

**What Neuro does about it:** I train a model to paint “look here” on each 2D cut of a multi-sequence MRI, then expose that as an API + UI so a human can still decide — the AI is an assistant, not a doctor.

See also [OR comparison](docs/or-comparison.md) and the [case study](docs/case-study.md).

---

## Where the data came from

I use public **BraTS 2020** brain-tumor MRI data, packaged on Kaggle as ready-made 2D slices:

| Item | Detail |
|------|--------|
| **Source** | [awsaf49/brats2020-training-data](https://www.kaggle.com/datasets/awsaf49/brats2020-training-data) on Kaggle |
| **Origin** | BraTS 2020 challenge, multi-institution pre-op MRI (gliomas), expert-approved labels |
| **What I downloaded** | Per-slice **HDF5** files (`volume_*_slice_*.h5`) + metadata CSV |
| **What’s in each file** | 4 MRI channels (T1, T1ce, T2, FLAIR) + a tumor label mask |
| **On disk here** | `data/brats2020/` (gitignored; ~57k slices after unzip) |
| **How I pulled it** | Kaggle API with a `KGAT` token (`scripts/download_brats.py`) |

Labels mark tumor-related tissue (core / edema / enhancing-style regions). Mid-stack slices usually have tumor; top/bottom cuts are often clear — I documented demo picks in [TESTS.md](docs/TESTS.md).

---

## How I trained it

I teach a **2D U-Net** (MONAI + PyTorch) to map each MRI cut → a colored map of “normal” vs “suspicious” pixels.

```mermaid
flowchart LR
  H5["HDF5 brain cuts"] --> Prep["Normalize + resize"]
  Prep --> UNet["2D U-Net"]
  UNet --> Loss["Compare to expert mask"]
  Loss --> Weights["checkpoints/best.pt"]
  Weights --> API["FastAPI + UI"]
```

| Step | What I did |
|------|------------|
| **Model** | MONAI `UNet`, 4 input channels → 4 output classes |
| **Loss** | Cross-entropy vs the labeled mask |
| **Metric** | Dice score on a held-out patient split (no slice leakage across patients) |
| **Config** | [`configs/brats2d_unet.yaml`](configs/brats2d_unet.yaml) — CPU-friendly (e.g. 64×64, small patient subset) |
| **Scripts** | `scripts/train.py`, `scripts/evaluate.py` |
| **First smoke run** | Tiny **synthetic** HDF5 pack so the loop worked before Kaggle finished |
| **Real data** | Same scripts pointed at `data/brats2020/` once the BraTS pack was on disk |

Honest note for demos: if `checkpoints/best.pt` is still from the synthetic smoke train, overlays on real BraTS will be weak. I retrain on real patients when I want a sharper pitch:

```bash
source .venv/bin/activate
python scripts/train.py --epochs 5 --max-patients 8
python scripts/evaluate.py
```

---

## Docs

| Document | What it covers |
|----------|----------------|
| [Technical Architecture](docs/architecture.md) | Pipeline, models, imaging stack, FastAPI serving, metrics |
| [Case Study](docs/case-study.md) | Problem, audience, and product framing |
| [OR comparison](docs/or-comparison.md) | Manual vs AI outline in a normal OR |
| [Development log](docs/dev-log.md) | Sprint notes and milestones |
| [TESTS](docs/TESTS.md) | Which `.h5` scans show tumor vs clear |
| [Research DICOM demo](docs/dicom-demo.md) | Supported DICOM upload behavior and limitations |

---

## Tech stack

| Component     | Technology |
|---------------|------------|
| Deep Learning | PyTorch 2.x + MONAI |
| Data          | BraTS 2020 HDF5 slices (Kaggle `awsaf49/brats2020-training-data`) |
| Training      | 2D U-Net, CPU-friendly configs |
| API           | FastAPI |
| Packaging     | [uv](https://docs.astral.sh/uv/) |
| Frontend      | Vite + React (**pnpm**) |

**Python:** `>=3.10,<3.13` I use **3.12** (PyTorch wheels don’t support 3.13+ yet).

---

## Quick start

### Prerequisites

- Python **3.12** via [uv](https://docs.astral.sh/uv/)
- BraTS data under `data/brats2020/` (or run `scripts/download_brats.py` with `KAGGLE_API_TOKEN`)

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
python scripts/train.py --epochs 2 --max-patients 4
python scripts/evaluate.py
```

### API + UI

```bash
# Terminal A
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

# Terminal B
cd frontend && pnpm install && pnpm dev
```

Open http://localhost:5173, drop a brain-scan `.h5` and check for a tumor. Demo file picks: [TESTS.md](docs/TESTS.md).

### Research DICOM demo

The upload endpoint also accepts a single `.dcm` or `.dicom` MR image. Neuro
normalizes that image and pads the three missing BraTS channels so the current
2D model can produce a review overlay. This is a research/demo adapter, not a
full clinical DICOM-series workflow: it does not yet reconstruct a study,
identify all MRI sequences, or provide a 3D volume measurement. The result is
an AI draft for clinician review, not a diagnosis.

### Other organs: kidney, liver, lung, heart

The same pipeline runs for more than one organ. Each organ gets its **own** model,
because a network trained on 4-channel brain MRI can't read a single-channel abdominal CT.
Organs are defined in [`src/neuro/organs.py`](src/neuro/organs.py) (classes, colors,
upload formats) plus one YAML config each.

| Organ | Dataset | Modality | Classes | Config | Checkpoint |
|-------|---------|----------|---------|--------|------------|
| Brain | BraTS 2020 | MRI (4 seq.) | core, edema, enhancing | `configs/brats2d_unet.yaml` | `checkpoints/best.pt` |
| Kidney | [KiTS23](https://github.com/neheller/kits23) | CT | kidney, tumor, cyst | `configs/kidney2d_unet.yaml` | `checkpoints/kidney/best.pt` |
| Liver | [MSD Task03](http://medicaldecathlon.com) (LiTS) | CT | liver, tumor | `configs/liver2d_unet.yaml` | `checkpoints/liver/best.pt` |
| Lung | [MSD Task06](http://medicaldecathlon.com) | CT | tumor | `configs/lung2d_unet.yaml` | `checkpoints/lung/best.pt` |
| Heart | [MSD Task02](http://medicaldecathlon.com) | MRI | left atrium (anatomy, no lesion class) | `configs/heart2d_unet.yaml` | `checkpoints/heart/best.pt` |

```bash
python scripts/download_organ_data.py --organ liver --cases 5   # sample; drop --cases for the full ~29 GB
python scripts/prepare_volumes.py --organ liver       # NIfTI → windowed per-slice .npz
python scripts/train.py --organ liver
python scripts/evaluate.py --organ liver
```

To smoke-test without downloading anything, run
`python scripts/make_synthetic_ct.py --organ liver`, then
`prepare_volumes.py --organ liver --raw-root data/liver/synthetic`.

CT slices are clipped to an organ-specific Hounsfield window (`prepare.ct_window`); heart MRI
slices are z-scored instead. All are trained with Dice + cross-entropy, because the target
is only a tiny fraction of each slice.
The API takes an `organ` form field on `/predict` (default `brain`). Non-brain organs accept
`.nii`/`.nii.gz` volumes, prepared `.npz` slices, and single DICOM images. Uploading a
whole volume makes the model scan every axial slice and return the slice with the largest
finding; pass `slice_index` to choose one yourself. `GET /organs` lists the organs and
whether each has a trained model, and the UI's organ picker uses that list. The
verdict counts only tumor/cyst pixels, not the normal kidney/liver outline; for heart it reports
the outlined structure rather than a finding.

Data sources: MSD tasks (CC-BY-SA 4.0) come from MONAI's S3 mirror
(`msd-for-monai.s3-us-west-2.amazonaws.com`); KiTS23 images from Hugging Face
(`neheller/KiTS-Challenge-Imaging`) and labels from `github.com/neheller/kits23`
(CC-BY-NC-SA 4.0, **non-commercial**).

---

## License

Apache 2.0 see [LICENSE](LICENSE).
