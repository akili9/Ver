"""Model factory."""

from __future__ import annotations

from typing import Any, Callable

import torch
import torch.nn as nn
import torch.nn.functional as F
from monai.networks.nets import UNet


def build_model(cfg: dict[str, Any]) -> nn.Module:
    model_cfg = cfg["model"]
    name = model_cfg.get("name", "unet2d")
    if name != "unet2d":
        raise ValueError(f"Unsupported model: {name}")

    return UNet(
        spatial_dims=2,
        in_channels=int(model_cfg["in_channels"]),
        out_channels=int(model_cfg["out_channels"]),
        channels=tuple(model_cfg["channels"]),
        strides=tuple(model_cfg["strides"]),
        num_res_units=2,
    )


def build_loss(cfg: dict[str, Any]) -> Callable[[torch.Tensor, torch.Tensor], torch.Tensor]:
    """``train.loss``: ``ce`` (default) or ``dice_ce`` for small, imbalanced lesions."""
    name = cfg.get("train", {}).get("loss", "ce")
    if name == "ce":
        return F.cross_entropy
    if name == "dice_ce":
        from monai.losses import DiceCELoss

        dice_ce = DiceCELoss(to_onehot_y=True, softmax=True)
        return lambda logits, target: dice_ce(logits, target.unsqueeze(1))
    raise ValueError(f"Unknown train.loss '{name}'")
