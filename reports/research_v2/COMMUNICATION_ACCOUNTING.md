# Communication accounting contract

## Ledger

`MessageLedger` in `sim/message_ledger.py`: message_id, episode, request_id, sender, receiver, type, times, encoded_bytes, delivered/dropped/expired, reason, attempt.

## Rules

1. Attempted bytes counted **per recipient** (fanout), including network drops.
2. Separate peer-bid bytes from registry/claim traffic.
3. `bytes_ratio(num, den) -> None` if `den == 0` (JSON null) — never `max(1, den)`.
4. Stage 02 must wire reward/evaluator to the same ledger.

## Tests

`tests/research_v2/test_research_v2_accounting.py`.
