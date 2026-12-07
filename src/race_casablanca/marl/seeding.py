"""Seeding helper for research_v2 MARL runs (python, numpy and torch RNGs)."""

from __future__ import annotations

import random

import numpy as np


def seed_everything(seed: int) -> None:
    """Seed the python, numpy and (if installed) torch global RNGs.

    Torch is imported lazily so that importing this module never requires the marl extra.
    """
    s = int(seed)
    random.seed(s)
    np.random.seed(s)
    try:
        import torch
    except ImportError:  # pragma: no cover - marl extra not installed
        return
    torch.manual_seed(s)
