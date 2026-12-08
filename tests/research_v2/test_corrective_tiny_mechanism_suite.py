"""Full Prompt-04 §4 tiny exact suite (12 independently enumerated cases) + V0–V4 smoke."""

from __future__ import annotations

import pytest

from race_casablanca.exact.tiny_mechanism_suite import ALL_CASES, run_all
from race_casablanca.policies.dec_mechanism_core import VARIANT_IDS, make_mechanism_variant


@pytest.mark.parametrize("case_fn", ALL_CASES, ids=[fn.__name__ for fn in ALL_CASES])
def test_exact_tiny_case(case_fn):
    result = case_fn()
    assert result.ok, f"{result.case_id}: {result.detail}"


def test_all_twelve_cases_pass_together():
    results = run_all()
    assert len(results) == 12
    failed = [r for r in results if not r.ok]
    assert not failed, "; ".join(f"{r.case_id}:{r.detail}" for r in failed)


@pytest.mark.parametrize("variant", list(VARIANT_IDS))
def test_mechanism_variant_constructs(variant):
    pol = make_mechanism_variant(variant, rng_seed=0)
    assert pol is not None
    assert hasattr(pol, "on_decision")
    assert hasattr(pol, "assignment_wait_for_request")
