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
    "state_update",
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

    def expired_bytes(self) -> int:
        """Bytes whose only outcome is expiry (superseded, or undelivered at episode end)."""
        return int(sum(e.encoded_bytes for e in self.entries if e.expired and not e.delivered and not e.dropped))

    def conservation_ok(self, *, final: bool = True) -> bool:
        """Each frame has exactly one outcome and the outcome bytes partition the attempted bytes.

        Outcomes: delivered, dropped (network loss), or expired (superseded, or still
        undelivered at episode end). With ``final=True`` every frame must have an outcome.
        Mid-episode (``final=False``) frames may still be in flight.
        """
        for e in self.entries:
            if e.delivered and (e.dropped or e.expired):
                return False
            if e.dropped and e.expired:
                return False
            if final and not (e.delivered or e.dropped or e.expired):
                return False
        partition = self.delivered_bytes() + self.dropped_bytes() + self.expired_bytes()
        if final:
            return partition == self.attempted_bytes()
        return partition <= self.attempted_bytes()

    def to_dict(self) -> dict[str, Any]:
        return {
            "episode_id": self.episode_id,
            "attempted_bytes": self.attempted_bytes(),
            "delivered_bytes": self.delivered_bytes(),
            "dropped_bytes": self.dropped_bytes(),
            "expired_bytes": self.expired_bytes(),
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
