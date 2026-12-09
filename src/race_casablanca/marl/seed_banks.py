"""Reserved scenario seeds for Casablanca MARL / evaluation hygiene.

Training must never reuse locked_final, evaluation_v1/default, or release
split seeds. Procedural MARL episodes live in TRAIN_SEED_RANGE only.
"""

from __future__ import annotations

from typing import Iterable

# Release casablanca_release_v1 (small diagnostic files on disk).
RELEASE_TRAIN_SEEDS = frozenset(range(1, 9))
RELEASE_VAL_SEEDS = frozenset({101, 102})
RELEASE_TEST_SEEDS = frozenset({201, 202, 203})

# evaluation_v1/default materialized / registered banks.
EVAL_DEFAULT_SEEDS = frozenset(
    list(range(1101, 1121)) + list(range(1201, 1221)) + list(range(1301, 1321))
)

# locked_final materialized (10/regime) + registered fuller bank (30/regime).
LOCKED_FINAL_SEEDS = frozenset(
    list(range(2101, 2131)) + list(range(2201, 2231)) + list(range(2301, 2331))
)

FORBIDDEN_TRAIN_SEEDS = (
    RELEASE_TRAIN_SEEDS
    | RELEASE_VAL_SEEDS
    | RELEASE_TEST_SEEDS
    | EVAL_DEFAULT_SEEDS
    | LOCKED_FINAL_SEEDS
)

# Inclusive procedural train range for on-the-fly generator episodes.
TRAIN_SEED_RANGE = (10_000_000, 19_999_999)

# Solomon-style procedural train seeds (C/R/RC × sizes); disjoint from above.
SOLOMON_TRAIN_SEED_RANGE = (20_000_000, 29_999_999)

# research_v2 split namespaces (Prompt 01/02); confirmatory locked until Prompt 03.
RESEARCH_V2_DEV_SEED_RANGE = (30_000_000, 30_999_999)
RESEARCH_V2_VAL_SEED_RANGE = (31_000_000, 31_999_999)
RESEARCH_V2_CONFIRMATORY_SEED_RANGE = (32_000_000, 32_999_999)
# Prompt 04 corrective development bank: distinct from viewed Stage02/03 banks.
RESEARCH_V2_CORRECTIVE_DEV_SEED_RANGE = (33_000_000, 33_999_999)
# Pivot energy diagnostic bank (authorized diagnostic only; not confirmatory).
RESEARCH_V2_ENERGY_DIAG_SEED_RANGE = (34_000_000, 34_999_999)
RESEARCH_V2_EO_DEV_SEED_RANGE = (35_000_000, 35_999_999)
RESEARCH_V2_AEOC_DEV_SEED_RANGE = (36_000_000, 36_999_999)

# Organized solomon_style eval seeds live around 3001+ (see generate script).
SOLOMON_EVAL_SEED_MIN = 3001
SOLOMON_EVAL_SEED_MAX = 9999

# conflict_dense: Phase-2 stress regime (sync burst + clustered spatial).
REGIME_ORDER = ("baseline", "peak_stress", "tight_windows", "conflict_dense")
SOLOMON_CLASS_ORDER = ("C", "R", "RC")
SOLOMON_SIZES = (15, 30, 45)


def is_forbidden_train_seed(seed: int) -> bool:
    return int(seed) in FORBIDDEN_TRAIN_SEEDS


def assert_train_seed_allowed(seed: int) -> int:
    s = int(seed)
    lo, hi = TRAIN_SEED_RANGE
    if not (lo <= s <= hi):
        raise ValueError(
            f"Train seed {s} outside procedural range [{lo}, {hi}]; "
            "refusing possible contamination of reserved evaluation banks."
        )
    if is_forbidden_train_seed(s):
        raise ValueError(f"Train seed {s} collides with a reserved evaluation bank")
    return s


def assert_generator_seed_allowed(seed: int, *, bank: str = "train") -> int:
    """Allow train or research_v2 development/validation banks; block confirmatory."""
    s = int(seed)
    if is_forbidden_train_seed(s):
        raise ValueError(f"Seed {s} collides with a reserved evaluation bank")
    b = str(bank).strip().lower()
    if b in ("train", "procedural_train"):
        return assert_train_seed_allowed(s)
    if b in ("research_v2/dev", "dev"):
        lo, hi = RESEARCH_V2_DEV_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(f"Dev seed {s} outside research_v2/dev range [{lo}, {hi}]")
        return s
    if b in ("research_v2/val", "val"):
        lo, hi = RESEARCH_V2_VAL_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(f"Val seed {s} outside research_v2/val range [{lo}, {hi}]")
        return s
    if b in ("research_v2/corrective_dev", "corrective_dev"):
        lo, hi = RESEARCH_V2_CORRECTIVE_DEV_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(
                f"Corrective-dev seed {s} outside research_v2/corrective_dev range [{lo}, {hi}]"
            )
        return s
    if b in ("research_v2/energy_diag", "energy_diag"):
        lo, hi = RESEARCH_V2_ENERGY_DIAG_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(
                f"Energy-diag seed {s} outside research_v2/energy_diag range [{lo}, {hi}]"
            )
        return s
    if b in ("research_v2/eo_dev", "eo_dev"):
        lo, hi = RESEARCH_V2_EO_DEV_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(
                f"EO-dev seed {s} outside research_v2/eo_dev range [{lo}, {hi}]"
            )
        return s
    if b in ("research_v2/aeoc_dev", "aeoc_dev"):
        lo, hi = RESEARCH_V2_AEOC_DEV_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(
                f"AEOC-dev seed {s} outside research_v2/aeoc_dev range [{lo}, {hi}]"
            )
        return s
    if b in ("research_v2/confirmatory", "confirmatory"):
        from pathlib import Path

        # Unlock only when an immutable freeze manifest exists on disk.
        root = Path(__file__).resolve().parents[3]
        freeze = root / "configs" / "research_v2" / "final_freeze_manifest.json"
        if not freeze.is_file():
            raise ValueError(
                "Confirmatory seed bank is locked until Prompt 03 freeze; refusing generation."
            )
        lo, hi = RESEARCH_V2_CONFIRMATORY_SEED_RANGE
        if not (lo <= s <= hi):
            raise ValueError(f"Confirmatory seed {s} outside range [{lo}, {hi}]")
        return s
    raise ValueError(f"Unknown seed bank {bank!r}")


def episode_research_v2_confirmatory_seed(master_seed: int, episode_index: int) -> int:
    lo, hi = RESEARCH_V2_CONFIRMATORY_SEED_RANGE
    span = hi - lo + 1
    mixed = (int(master_seed) * 1_000_003 + int(episode_index) * 97_421 + 23) % span
    return assert_generator_seed_allowed(lo + mixed, bank="research_v2/confirmatory")


def episode_train_seed(master_seed: int, episode_index: int) -> int:
    """Deterministic unique seed in TRAIN_SEED_RANGE for (master, episode)."""
    lo, hi = TRAIN_SEED_RANGE
    span = hi - lo + 1
    # Mix master and episode; stay inside range.
    mixed = (int(master_seed) * 1_000_003 + int(episode_index) * 97_421 + 17) % span
    return assert_train_seed_allowed(lo + mixed)


def episode_research_v2_seed(
    master_seed: int, episode_index: int, *, bank: str = "research_v2/dev"
) -> int:
    """Deterministic seed in research_v2/dev, /val, /corrective_dev, or /energy_diag ranges."""
    if bank in ("research_v2/dev", "dev"):
        lo, hi = RESEARCH_V2_DEV_SEED_RANGE
    elif bank in ("research_v2/val", "val"):
        lo, hi = RESEARCH_V2_VAL_SEED_RANGE
    elif bank in ("research_v2/corrective_dev", "corrective_dev"):
        lo, hi = RESEARCH_V2_CORRECTIVE_DEV_SEED_RANGE
    elif bank in ("research_v2/energy_diag", "energy_diag"):
        lo, hi = RESEARCH_V2_ENERGY_DIAG_SEED_RANGE
    elif bank in ("research_v2/eo_dev", "eo_dev"):
        lo, hi = RESEARCH_V2_EO_DEV_SEED_RANGE
    elif bank in ("research_v2/aeoc_dev", "aeoc_dev"):
        lo, hi = RESEARCH_V2_AEOC_DEV_SEED_RANGE
    else:
        raise ValueError(
            f"episode_research_v2_seed bank must be dev|val|corrective_dev|energy_diag|eo_dev|aeoc_dev, got {bank!r}"
        )
    span = hi - lo + 1
    mixed = (int(master_seed) * 1_000_003 + int(episode_index) * 97_421 + 19) % span
    return assert_generator_seed_allowed(lo + mixed, bank=bank)


def solomon_train_seed(master_seed: int, episode_index: int) -> int:
    lo, hi = SOLOMON_TRAIN_SEED_RANGE
    span = hi - lo + 1
    mixed = (int(master_seed) * 1_000_003 + int(episode_index) * 97_421 + 17) % span
    s = lo + mixed
    if s in FORBIDDEN_TRAIN_SEEDS or SOLOMON_EVAL_SEED_MIN <= s <= SOLOMON_EVAL_SEED_MAX:
        raise ValueError(f"Solomon train seed {s} illegal")
    return s


def curriculum_regime(episode_index: int, order: Iterable[str] = REGIME_ORDER) -> str:
    regimes = tuple(order)
    return regimes[int(episode_index) % len(regimes)]


def curriculum_solomon_class(episode_index: int, order: Iterable[str] = SOLOMON_CLASS_ORDER) -> str:
    classes = tuple(order)
    return classes[int(episode_index) % len(classes)]


def curriculum_solomon_size(episode_index: int, sizes: Iterable[int] = SOLOMON_SIZES) -> int:
    sz = tuple(int(x) for x in sizes)
    return sz[(int(episode_index) // len(SOLOMON_CLASS_ORDER)) % len(sz)]
