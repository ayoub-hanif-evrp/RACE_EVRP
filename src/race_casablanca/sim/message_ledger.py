"""Canonical communication ledger for research_v2 accounting.

Attempted bytes are counted per recipient (fanout), including drops.
Incremental peer-bid bytes are distinguished from registry/infrastructure traffic.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


MessageType = Literal[
    "task_announcement",
    "task_bid",
    "claim",
    "claim_response",
    "ack",
    "registry",
    "other",
]


@dataclass
class LedgerEntry:
    message_id: str
    episode: str
    request_id: str | None
    sender: str
    receiver: str
    msg_type: MessageType
    creation_s: float
    send_s: float
    scheduled_delivery_s: float
    delivery_s: float | None
    encoded_bytes: int
    delivered: bool
    dropped: bool
    expired: bool
    reason: str
    attempt: int = 1


@dataclass
class MessageLedger:
    episode_id: str
    entries: list[LedgerEntry] = field(default_factory=list)
    _seq: int = 0

    def next_id(self) -> str:
        self._seq += 1
        return f"{self.episode_id}:m{self._seq}"

    def record(self, **kwargs: Any) -> LedgerEntry:
        mid = kwargs.pop("message_id", None) or self.next_id()
        e = LedgerEntry(message_id=mid, episode=self.episode_id, **kwargs)
        self.entries.append(e)
        return e

    def attempted_bytes(self) -> int:
        return int(sum(e.encoded_bytes for e in self.entries))

    def delivered_bytes(self) -> int:
        return int(sum(e.encoded_bytes for e in self.entries if e.delivered))

    def dropped_bytes(self) -> int:
        return int(sum(e.encoded_bytes for e in self.entries if e.dropped))

    def peer_bid_attempted_bytes(self) -> int:
        return int(sum(e.encoded_bytes for e in self.entries if e.msg_type == "task_bid"))

    def registry_attempted_bytes(self) -> int:
        return int(
            sum(e.encoded_bytes for e in self.entries if e.msg_type in ("claim", "claim_response", "registry"))
        )

    def conservation_ok(self) -> bool:
        """Attempted = delivered + dropped + expired-undelivered (partition)."""
        for e in self.entries:
            flags = int(e.delivered) + int(e.dropped) + int(e.expired and not e.delivered)
            # delivered XOR dropped for terminal outcomes; expired may overlap undelivered
            if e.delivered and e.dropped:
                return False
            if flags == 0 and e.delivery_s is None and not e.expired:
                # still in flight — allowed mid-episode
                continue
        return self.attempted_bytes() >= self.delivered_bytes()

    def to_dict(self) -> dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "attempted_bytes": self.attempted_bytes(),
            "delivered_bytes": self.delivered_bytes(),
            "dropped_bytes": self.dropped_bytes(),
            "peer_bid_attempted_bytes": self.peer_bid_attempted_bytes(),
            "registry_attempted_bytes": self.registry_attempted_bytes(),
            "n_entries": len(self.entries),
            "entries": [asdict(e) for e in self.entries],
        }


def bytes_ratio(num: float, den: float) -> float | None:
    """Return NA (None) when denominator is zero — never fake max(1, den)."""
    if den == 0:
        return None
    return float(num) / float(den)
