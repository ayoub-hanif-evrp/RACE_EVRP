"""Genuine MAPPO-based RACE-MARL (centralized training, decentralized execution).

Exports are resolved lazily (PEP 562). The environment and staging code are importable
without torch; only ``MAPPOTrainer`` (and its torch dependency) is loaded on first access.
This keeps ``pip install -e .`` (core extras) usable for simulator-only tests.
"""

from __future__ import annotations

import importlib
from typing import Any

_LAZY: dict[str, str] = {
    "RaceMultiAgentEnv": "race_casablanca.marl.env",
    "ABLATION_A": "race_casablanca.marl.env",
    "ABLATION_B": "race_casablanca.marl.env",
    "ABLATION_C": "race_casablanca.marl.env",
    "ABLATION_D": "race_casablanca.marl.env",
    "ABLATION_E": "race_casablanca.marl.env",
    "ABLATION_F": "race_casablanca.marl.env",
    "MAPPOTrainer": "race_casablanca.marl.mappo",
}

__all__ = sorted(_LAZY)


def __getattr__(name: str) -> Any:
    try:
        module = _LAZY[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc
    return getattr(importlib.import_module(module), name)


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY))
