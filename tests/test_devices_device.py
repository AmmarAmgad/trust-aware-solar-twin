"""One virtual device: numbering, timestamps, missing sensors and link drops (P1.4)."""

import logging
import math
from dataclasses import replace

import pytest
from device_fakes import DAY, NIGHT, FakePublisher, FakeSensor
from verifier_fixtures import (
    CAIRO_MAIN,
    CAIRO_REFERENCE,
    VECTOR_TS,
    FakeKeyProvider,
    FixedClock,
    throwaway_provider,
)

from trusttwin.common import Message, SensorSample, verify
from trusttwin.devices.device import VirtualDevice


class Bench:
    """One device with everything around it under the test's control."""

    def __init__(self, *samples: SensorSample, outbox_size: int = 60) -> None:
        self.provider = throwaway_provider(CAIRO_MAIN)
        self.clock = FixedClock(VECTOR_TS)
        self.publisher = FakePublisher(CAIRO_MAIN)
        self.sensor = FakeSensor(*samples)
        self.outbox_size = outbox_size
        self.device = self.boot()

    def boot(self) -> VirtualDevice:
        return VirtualDevice(
            self.provider, self.sensor, self.clock, self.publisher, outbox_size=self.outbox_size
        )

    def steps(self, count: int, every_ms: int = 1000) -> None:
        for _ in range(count):
            self.device.step()
            self.clock.now += every_ms

    @property
    def received(self) -> list[Message]:
        return [verify(payload, self.provider) for payload in self.publisher.sent]


def test_seq_counts_from_one_within_one_boot() -> None:
    bench = Bench()
    bench.steps(3)
    assert [m.seq for m in bench.received] == [1, 2, 3]
    assert len({m.boot_id for m in bench.received}) == 1


def test_a_restart_has_a_new_boot_id_and_starts_at_one() -> None:
    bench = Bench()
    bench.steps(2)
    bench.device = bench.boot()
    bench.steps(1)
    first, _, after = bench.received
    assert after.boot_id != first.boot_id
    assert after.seq == 1


def test_timestamp_comes_from_the_clock() -> None:
    bench = Bench()
    bench.steps(2, every_ms=5000)
    assert [m.ts for m in bench.received] == [VECTOR_TS, VECTOR_TS + 5000]


def test_values_are_the_sensors_rounded_once_by_the_shared_library() -> None:
    bench = Bench(DAY)
    bench.steps(1)
    values = bench.received[0].values()
    assert values["voltage_v"] == "13.500"
    assert values["current_a"] == "4.211"  # half away from zero, as the firmware rounds
    assert values["power_w"] == "56.835"  # the sensor's own power, not V x I
    assert values["temperature_c"] == "41.19"


def test_tiny_negative_night_current_is_sent_as_plain_zero() -> None:
    bench = Bench(NIGHT, replace(NIGHT, current_a=-0.001))
    bench.steps(2)
    zero, negative = bench.publisher.sent
    assert b"\ncurrent_a=0.000\n" in zero
    assert b"\ncurrent_a=-0.001\n" in negative


@pytest.mark.parametrize("field", ["voltage_v", "current_a", "power_w", "temperature_c"])
@pytest.mark.parametrize("missing", [math.nan, math.inf])
def test_a_missing_value_is_sent_empty_in_its_own_seq(field: str, missing: float) -> None:
    bench = Bench(DAY, replace(DAY, **{field: missing}), DAY)
    bench.steps(3)
    assert [m.seq for m in bench.received] == [1, 2, 3]
    assert [m.ts for m in bench.received] == [VECTOR_TS + 1000 * n for n in range(3)]
    assert [m.missing for m in bench.received] == [(), (field,), ()]
    assert f"\n{field}=\n".encode() in bench.publisher.sent[1] + b"\n"
    assert bench.device.incomplete == 1


def test_a_broken_sensor_is_not_swallowed() -> None:
    class Broken:
        def read(self) -> SensorSample:
            raise OSError("bus error")

    bench = Bench()
    device = VirtualDevice(bench.provider, Broken(), bench.clock, bench.publisher)
    with pytest.raises(OSError, match="bus error"):
        device.step()


def test_link_drop_resends_in_order_with_the_original_seq_and_ts() -> None:
    bench = Bench()
    bench.steps(1)
    bench.publisher.up = False
    bench.steps(3)
    assert len(bench.received) == 1
    assert bench.device.buffered == 3

    bench.publisher.up = True
    bench.steps(1)
    assert [m.seq for m in bench.received] == [1, 2, 3, 4, 5]
    assert [m.ts for m in bench.received] == [VECTOR_TS + 1000 * n for n in range(5)]
    assert bench.device.buffered == 0


def test_flush_sends_the_backlog_without_a_new_reading() -> None:
    bench = Bench()
    bench.publisher.up = False
    bench.steps(2)
    bench.publisher.up = True
    bench.device.flush()
    assert [m.seq for m in bench.received] == [1, 2]


def test_an_incomplete_reading_is_buffered_like_any_other() -> None:
    bench = Bench(DAY, replace(DAY, temperature_c=math.nan))
    bench.publisher.up = False
    bench.steps(1)
    bench.publisher.up = True
    bench.steps(1)
    assert [m.seq for m in bench.received] == [1, 2]
    assert bench.received[1].temperature_c is None


def test_a_long_drop_keeps_the_newest_and_leaves_a_visible_gap() -> None:
    bench = Bench(outbox_size=2)
    bench.publisher.up = False
    bench.steps(5)
    bench.publisher.up = True
    bench.device.flush()
    assert [m.seq for m in bench.received] == [4, 5]
    assert bench.device.dropped == 3


def test_the_other_panels_publisher_is_refused() -> None:
    with pytest.raises(ValueError, match="another device"):
        VirtualDevice(
            throwaway_provider(CAIRO_MAIN),
            FakeSensor(),
            FixedClock(VECTOR_TS),
            FakePublisher(CAIRO_REFERENCE),
        )


def test_no_key_or_payload_in_logs_or_repr(caplog: pytest.LogCaptureFixture) -> None:
    key = b"SIM-ONLY-NOT-A-REAL-KEY-p1.4-log-check"
    caplog.set_level(logging.DEBUG)
    bench = Bench(DAY, replace(DAY, voltage_v=math.nan), DAY, outbox_size=1)
    bench.provider = FakeKeyProvider(CAIRO_MAIN, key)
    bench.device = bench.boot()
    bench.publisher.up = False
    bench.steps(4)
    bench.publisher.up = True
    bench.steps(1)

    shown = caplog.text + repr(bench.device) + str(bench.device)
    assert "voltage_v" in caplog.text, "the missing value should be logged by field name"
    assert "link" in caplog.text
    for secret in (key.decode(), key.hex(), "sig=", bench.received[0].boot_id):
        assert secret not in shown
