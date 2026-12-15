"""Segmentation metrics."""

from __future__ import annotations

import torch


def dice_per_class(
    pred: torch.Tensor,
    target: torch.Tensor,
    num_classes: int,
    ignore_background: bool = True,
    eps: float = 1e-6,
) -> torch.Tensor:
    """Mean Dice over batch for each class.

    pred/target: (B, H, W) long class indices.
    Returns: (C,) or (C-1,) if ignore_background.
    """
    start = 1 if ignore_background else 0
    scores = []
    for c in range(start, num_classes):
        p = pred == c
        t = target == c
        inter = (p & t).sum().float()
        denom = p.sum().float() + t.sum().float()
        scores.append((2 * inter + eps) / (denom + eps))
    if not scores:
        return torch.zeros(0, device=pred.device)
    return torch.stack(scores)


def dice_mean(
    pred: torch.Tensor,
    target: torch.Tensor,
    num_classes: int,
    ignore_background: bool = True,
) -> torch.Tensor:
    return dice_per_class(pred, target, num_classes, ignore_background).mean()


class DiceAccumulator:
    """Global Dice per class over a whole split.

    Batch-averaged Dice scores a batch with no target *and* no prediction as a perfect
    1.0, so splits with many empty slices (healthy brain cuts, lung slices without a
    nodule) look far better than the model is. Summing overlap over every slice first
    avoids that: a class is only scored where it actually appears.
    """

    def __init__(self, num_classes: int) -> None:
        self.num_classes = num_classes
        self.inter = torch.zeros(num_classes - 1, dtype=torch.float64)
        self.denom = torch.zeros(num_classes - 1, dtype=torch.float64)

    def update(self, pred: torch.Tensor, target: torch.Tensor) -> None:
        for i, c in enumerate(range(1, self.num_classes)):
            p = pred == c
            t = target == c
            self.inter[i] += float((p & t).sum())
            self.denom[i] += float(p.sum() + t.sum())

    def per_class(self) -> list[float | None]:
        """Dice per foreground class; None if the class never appears in pred or target."""
        return [
            float(2 * i / d) if d > 0 else None
            for i, d in zip(self.inter.tolist(), self.denom.tolist())
        ]

    def mean(self) -> float:
        scores = [s for s in self.per_class() if s is not None]
        return sum(scores) / len(scores) if scores else 0.0
