"""C4: message ledger conservation and NA byte ratios."""

from __future__ import annotations

import json

from race_casablanca.sim.message_ledger import MessageLedger, bytes_ratio


def test_ledger_fanout_and_conservation():
    led = MessageLedger(episode_id="ep0")
    led.record(
        request_id="r1",
        sender="v0",
        receiver="v1",
        msg_type="task_bid",
        creation_s=0.0,
        send_s=0.0,
        scheduled_delivery_s=0.0,
        delivery_s=0.0,
        encoded_bytes=100,
        delivered=True,
        dropped=False,
        expired=False,
        reason="ok",
    )
    led.record(
        request_id="r1",
        sender="v0",
        receiver="v2",
        msg_type="task_bid",
        creation_s=0.0,
        send_s=0.0,
        scheduled_delivery_s=30.0,
        delivery_s=None,
        encoded_bytes=100,
        delivered=False,
        dropped=True,
        expired=False,
        reason="loss",
    )
    assert led.attempted_bytes() == 200
    assert led.delivered_bytes() == 100
    assert led.dropped_bytes() == 100
    assert led.peer_bid_attempted_bytes() == 200
    assert led.conservation_ok()


def test_bytes_ratio_na_on_zero_denominator():
    assert bytes_ratio(10, 0) is None
    assert bytes_ratio(10, 20) == 0.5
    payload = {"br": bytes_ratio(5, 0)}
    assert json.dumps(payload, allow_nan=False) == '{"br": null}'


def test_registry_separated_from_peer():
    led = MessageLedger(episode_id="ep1")
    led.record(
        request_id="r1",
        sender="v0",
        receiver="registry",
        msg_type="claim",
        creation_s=1.0,
        send_s=1.0,
        scheduled_delivery_s=1.0,
        delivery_s=1.0,
        encoded_bytes=40,
        delivered=True,
        dropped=False,
        expired=False,
        reason="ok",
    )
    assert led.registry_attempted_bytes() == 40
    assert led.peer_bid_attempted_bytes() == 0


def test_conservation_requires_one_outcome_per_frame():
    led = MessageLedger(episode_id="ep2")
    led.record(
        request_id=None,
        sender="v0",
        receiver="v1",
        msg_type="task_bid",
        creation_s=0.0,
        send_s=0.0,
        scheduled_delivery_s=30.0,
        delivery_s=None,
        encoded_bytes=10,
        delivered=False,
        dropped=False,
        expired=False,
        reason="scheduled",
    )
    assert not led.conservation_ok()  # final: unaccounted frame must fail
    assert led.conservation_ok(final=False)  # mid-episode: still in flight is allowed


def test_conservation_rejects_delivered_and_dropped_frame():
    led = MessageLedger(episode_id="ep3")
    led.record(
        request_id="r1",
        sender="v0",
        receiver="v1",
        msg_type="task_bid",
        creation_s=0.0,
        send_s=0.0,
        scheduled_delivery_s=0.0,
        delivery_s=0.0,
        encoded_bytes=10,
        delivered=True,
        dropped=True,
        expired=False,
        reason="bad",
    )
    assert not led.conservation_ok()


def test_expired_bytes_partition():
    led = MessageLedger(episode_id="ep4")
    led.record(
        request_id="r1",
        sender="v0",
        receiver="v1",
        msg_type="task_bid",
        creation_s=0.0,
        send_s=0.0,
        scheduled_delivery_s=30.0,
        delivery_s=None,
        encoded_bytes=25,
        delivered=False,
        dropped=False,
        expired=True,
        reason="superseded_by_newer_bid",
    )
    assert led.expired_bytes() == 25
    assert led.conservation_ok()


def test_keyed_channel_loss_is_order_independent_and_rate_matches():
    """Channel loss is keyed by logical attempt: draw order and unrelated draws cannot change outcomes."""
    from types import SimpleNamespace

    from race_casablanca.sim.environment import OnlineSimulator

    cfg = SimpleNamespace(packet_loss_p=0.3, packet_loss_seed=7, seed=11)
    keys = [
        f"bid|v{i}|v{j}|r{k}|{t!r}"
        for i in range(3)
        for j in range(3)
        if i != j
        for k in range(40)
        for t in (0.0, 30.0)
    ]
    stub_a = SimpleNamespace(config=cfg, n_packets_dropped=0)
    first = [OnlineSimulator._drop_packet(stub_a, k) for k in keys]

    stub_b = SimpleNamespace(config=cfg, n_packets_dropped=0)
    for _ in range(50):
        OnlineSimulator._drop_packet(stub_b, "unrelated|attempt")
    second = {k: OnlineSimulator._drop_packet(stub_b, k) for k in reversed(keys)}
    assert first == [second[k] for k in keys]
    rate = sum(first) / len(first)
    assert 0.2 < rate < 0.4
    assert stub_a.n_packets_dropped == sum(first)


def test_zero_channel_loss_never_drops_and_draws_nothing():
    from types import SimpleNamespace

    from race_casablanca.sim.environment import OnlineSimulator

    stub = SimpleNamespace(config=SimpleNamespace(packet_loss_p=0.0, packet_loss_seed=1, seed=2), n_packets_dropped=0)
    assert not any(OnlineSimulator._drop_packet(stub, f"k{i}") for i in range(1000))
    assert stub.n_packets_dropped == 0
