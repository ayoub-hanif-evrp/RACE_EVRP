# Communication accounting (research_v2, Stage 01)

## Ledger

`MessageLedger` (`src/race_casablanca/sim/message_ledger.py`) records one `LedgerEntry` per attempted
per-recipient frame: message id, episode, request id, sender, receiver, message type, creation/send/delivery
times, encoded bytes, delivered / dropped / expired flags, reason and attempt number.

Message types (`MessageType`): `task_announcement`, `task_bid`, `claim`, `claim_response`, `ack`, `registry`,
`state_update`, `other`. Registry traffic is kept separate from peer traffic (`test_registry_separated_from_peer`).

## Wiring in the live simulator

`OnlineSimulator` (`src/race_casablanca/sim/environment.py`) routes every delivery through `_deliver_msg`,
which calls `bus.deliver` and records the ledger outcome. Registry claims go through `_registry_claim` and
`_registry_release`; both append ledger entries and replay events. Delayed bids that are superseded are expired
in the drain loop (`_ledger_expire_msg`). `ledger_summary()` and `replay_export()` expose the results.

Two bugs were found by the live test and fixed:

- The delayed-bid drain path did not increment `n_bid_delivered_*` (ledger 4568 vs legacy 1380 bytes in the
  reproduced case). The counter is now incremented in the drain loop.
- Forked simulators (`lookahead.clone_sim_state`) wrote into the real ledger and replay log. Forks now get
  their own ledger and replay log.

## Rules

1. Attempted bytes are counted **per recipient** (fan-out), including frames lost by the network.
2. Each entry has exactly one outcome: delivered, dropped or expired. `conservation_ok(final=True)` requires this
   partition, and that delivered + dropped + expired bytes equal attempted bytes.
3. `bytes_ratio(num, den)` returns `None` (JSON null) when the denominator is zero. It never uses `max(1, den)`.
4. Channel loss is **keyed by logical attempt**: `OnlineSimulator._drop_packet(key)` hashes
   `(packet_loss_seed, seed, key)` with SHA-256, where the key is the attempt identity (kind, sender, receiver,
   request id, send time). The outcome does not depend on draw order or on other messages. Previously a shared
   `random.Random` stream was used; it was replaced because it coupled unrelated messages to action-dependent order.

## Evidence

| Evidence | What it shows |
|---|---|
| `tests/research_v2/test_research_v2_accounting.py` | fan-out, conservation, expired-byte partition, zero-denominator NA, registry/peer separation |
| `tests/research_v2/test_research_v2_ledger_live.py` | ledger bid totals equal the legacy counters for several policies, delays and loss levels; live traces validate |
| `scripts/research_v2/smoke_replay_casablanca.py` | on 12 Casablanca dev runs, the four bid identities (attempted, dropped, scheduled, delivered) equal the legacy counters and `conservation_ok()` holds in every run (`summary.json`) |

## Limits (not yet satisfied)

- The evaluator and reward still read the legacy counters (`n_bid_*`). They agree with the ledger on every checked run,
  but the evaluator has not been refactored to read the ledger directly. This is a Stage 02 item.
- The end-to-end report does not yet publish a single table of total versus incremental peer bytes for every method.
  The ledger types make this split possible; the published breakdown is not yet produced.
- Positive-delay and loss semantics are tested on the live path only for the cases in `test_research_v2_ledger_live.py`.
- Keyed channel loss has unit tests (`test_keyed_channel_loss_is_order_independent_and_rate_matches`,
  `test_zero_channel_loss_never_drops_and_draws_nothing`). No frozen or smoke experiment uses packet loss
  (`packet_loss_p = 0.0` everywhere), so loss results are untested at the experiment level.
