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
