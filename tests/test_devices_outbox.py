"""The link-drop buffer: order kept, nothing changed, bounded (P1.4)."""

import pytest
from device_fakes import counted

from trusttwin.devices.outbox import Outbox


def test_sends_oldest_first_and_empties() -> None:
    outbox = Outbox(size=10)
    for payload in counted("m", range(1, 4)):
        outbox.add(payload)
    sent: list[bytes] = []

    assert outbox.send_with(lambda p: sent.append(p) is None) == 3
    assert sent == [b"m1", b"m2", b"m3"]
    assert len(outbox) == 0


def test_a_failed_send_stops_and_keeps_the_rest_in_order() -> None:
    outbox = Outbox(size=10)
    for payload in counted("m", range(1, 5)):
        outbox.add(payload)
    tried: list[bytes] = []

    def drops_on_third(payload: bytes) -> bool:
        tried.append(payload)
        return len(tried) < 3

    assert outbox.send_with(drops_on_third) == 2
    assert tried == [b"m1", b"m2", b"m3"], "nothing may overtake the message that failed"

    sent: list[bytes] = []
    outbox.send_with(lambda p: sent.append(p) is None)
    assert sent == [b"m3", b"m4"]


def test_a_send_that_raises_loses_nothing() -> None:
    outbox = Outbox(size=10)
    outbox.add(b"m1")

    def broken(_payload: bytes) -> bool:
        raise OSError("network")

    with pytest.raises(OSError, match="network"):
        outbox.send_with(broken)
    assert len(outbox) == 1


def test_when_full_the_oldest_is_dropped_and_counted() -> None:
    outbox = Outbox(size=3)
    for payload in counted("m", range(1, 6)):
        outbox.add(payload)
    sent: list[bytes] = []
    outbox.send_with(lambda p: sent.append(p) is None)

    assert sent == [b"m3", b"m4", b"m5"]
    assert outbox.dropped == 2


@pytest.mark.parametrize("size", [0, -1])
def test_a_size_below_one_is_refused(size: int) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        Outbox(size=size)
