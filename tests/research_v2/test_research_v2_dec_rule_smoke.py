"""Smoke: DEC-rule method identity and config defaults."""

from __future__ import annotations

from race_casablanca.policies import DECRulePolicy
from race_casablanca.policies.dec_rule import DECRuleConfig


def test_dec_rule_method_id():
    pol = DECRulePolicy()
    assert pol.method_id == "v2_I_dec_rule"
    assert pol.name == "v2_I_dec_rule"
    assert pol.two_phase_bidding is True


def test_dec_rule_config_defaults():
    cfg = DECRuleConfig()
    assert cfg.max_local_sends_per_task == 1
    assert cfg.charge_target_soc == 0.70
    assert cfg.w_max_s > 0
