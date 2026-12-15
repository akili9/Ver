"""Evaluate an organ checkpoint on its patient-level val split."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
from torch.utils.data import DataLoader
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from neuro.config import load_config
from neuro.data import build_dataset
from neuro.metrics import DiceAccumulator, dice_mean
from neuro.models import build_loss, build_model
from neuro.organs import ORGANS, get_organ


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--organ", choices=list(ORGANS), default="brain")
    p.add_argument("--config", type=Path, default=None, help="Defaults to the organ's config")
    p.add_argument("--checkpoint", type=Path, default=None, help="Defaults to <checkpoint_dir>/best.pt")
    p.add_argument("--device", type=str, default=None)
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config or get_organ(args.organ).config_path)
    ckpt_dir = ROOT / cfg["train"]["checkpoint_dir"]
    args.checkpoint = args.checkpoint or ckpt_dir / "best.pt"
    if args.device:
        cfg["device"] = args.device

    device = torch.device(cfg["device"])
    if cfg["device"] == "cuda" and not torch.cuda.is_available():
        device = torch.device("cpu")

    ckpt = torch.load(args.checkpoint, map_location=device, weights_only=False)
    if "config" in ckpt:
        # Keep data paths from CLI config; prefer checkpoint model hyperparams
        saved = ckpt["config"]
        cfg["model"] = saved.get("model", cfg["model"])
        cfg["data"]["num_classes"] = saved.get("data", {}).get(
            "num_classes", cfg["data"]["num_classes"]
        )

    model = build_model(cfg).to(device)
    model.load_state_dict(ckpt["model"])
    model.eval()

    data_root = ROOT / cfg["data"]["root"]
    val_ds = build_dataset(cfg, "val", data_root)
    loader = DataLoader(
        val_ds,
        batch_size=int(cfg["eval"]["batch_size"]),
        shuffle=False,
        num_workers=0,
    )
    num_classes = int(cfg["data"]["num_classes"])
    loss_fn = build_loss(cfg)

    total_loss = 0.0
    total_dice = 0.0
    dice_acc = DiceAccumulator(num_classes)
    n = 0
    with torch.no_grad():
        for batch in tqdm(loader, desc="evaluate"):
            images = batch["image"].to(device)
            masks = batch["mask"].to(device)
            logits = model(images)
            loss = loss_fn(logits, masks)
            pred = logits.argmax(dim=1)
            dice_acc.update(pred, masks)
            total_loss += float(loss.item())
            total_dice += float(dice_mean(pred, masks, num_classes).item())
            n += 1

    summary = {
        "organ": cfg.get("organ", "brain"),
        "checkpoint": str(args.checkpoint),
        "num_batches": n,
        "val_loss": total_loss / max(n, 1),
        # Global Dice: overlap summed over every val slice, then scored per class.
        "val_dice_mean": dice_acc.mean(),
        "val_dice_per_class_excl_bg": dice_acc.per_class(),
        # Old batch-averaged score, kept for comparison; inflated by empty slices.
        "val_dice_batch_mean_legacy": total_dice / max(n, 1),
    }
    out = ckpt_dir / "eval_summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
