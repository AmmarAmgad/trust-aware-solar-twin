# Hardware bridge feed (contract C17)

Task P1.8. Version 1, 31 Dec 2026. Status: **draft**. Handoff: [`../handoff/P1/P1.8.md`](../handoff/P1/P1.8.md).

The bridge lets one simulated scenario run in two ways: through the Python devices (`run_path: python`) and through
our real ESP32 firmware on emulated boards (`run_path: hil`). It gives the emulated INA226 and DS18B20 the plant
simulator's values, at the right moments, and nothing else. The firmware reads its sensors, signs and publishes as a
real board does; the Verifier cannot tell the difference. This contract says **which values** are fed, **when**, and
**what "the readings match" means**. P2.8, P3.8, P4.8 and P6.7 build on it.

Code: [`hardware/bridge/feed.py`](../../hardware/bridge/feed.py) (this contract as functions),
[`bridge.py`](../../hardware/bridge/bridge.py) (the runner). Tests: `tests/test_hardware_bridge.py`.

## Which values

| Emulated part | Value | From | Limits |
|---|---|---|---|
| INA226 bus voltage | `voltage_v` | `PlantDay.truth(identity, ts)` | 0 to 36 V |
| INA226 shunt voltage | `current_a` × the panel's shunt (R010 main, R100 reference) | same | ±81.92 mV |
| DS18B20 | `back_temp_c` after the sensor's thermal lag (physics §11.2) | same | −55 to 125 °C, whole hundredths |

- **True values, not the simulator's sensor readings.** The emulated parts round by themselves, as real ones do. The
  simulator's readings already contain rounding, gain, offset and noise; feeding those would count the sensor twice.
  So a `hil` run has no INA226 calibration error or noise and will differ from the same `python` run by that much.
- **Each board gets only its own panel's values**, on its own shunt. The bridge never touches keys or messages.
- **Labels stay out.** The feed comes from the plant state only; the bridge never reads `labels/` (hard rule 1).
- Negative night currents of a few milliamperes are real (physics) and are fed as they are.

## When

One linear map joins the two times. `t` is a board's own time since power-on, in seconds:

```
simulated time (ms) = epoch_ms + scale × t × 1000
```

- `epoch_ms` is `hil.epoch_s` × 1000 from the config: the simulated time at power-on, and what the emulated network
  clock says at that moment. All boards of a run power on together.
- `scale` is `hil.time_scale`, a whole number, 1 by default. At 1, `ts` is simply the board's clock. Above 1 (**compressed
  time**) the board still runs at its own pace, but simulated time passes `scale` times faster, so a day fits in
  minutes: 24 min at 60, under 5 min at 300.
- **Steps, not slopes.** The value of simulator step *k* applies from its time until the next step's. A board that
  powers on before the day sees step 0 until then; after the last step the values stay.
- **One reading per simulator step.** The firmware's period is `timestep_s / scale`, which must be a whole number of
  milliseconds. At most one reading per second of the board's time has been tried.
- The first reading comes 3 to 7 s after power-on (Wi-Fi, clock, broker). To get the whole day, let the boards power
  on 10 s of their time before it: `epoch_s = start − 10 × scale`.

Compressed time is a build setting of the firmware (`TT_TIME_SCALE`, `TT_TIME_EPOCH_S`, set by `build.py`). The
compiler refuses it for anything but esp32sim, so Wokwi and real boards always sign their real clock. The message
format, the signing and the sensor code do not know about it.

## The gateway's clock in a compressed run

The Verifier compares `ts` with its own Clock (C3), so its clock must run on simulated time too. `RunClock` applies the
same map to the laptop's monotonic timer, started when the first board powers on. It never looks at a message, so a
wrong `ts` is still caught.

A delay of 1 s of real time is `scale` seconds of simulated time, so a compressed config multiplies the window by the
same factor: `timestamp_window_s: 5 × scale`, and `late_max_s` at least that. The check stays as strict in real time.
**Do not draw conclusions about the 5 s or 30 s window (E-07, E-12) from a compressed run**; use `time_scale: 1`.

## What "match" means

A reading matches when each value is within **half a step of the sensor plus half of the message's last digit** of
the step its `ts` falls in:

| Value | Main | Reference | Made of |
|---|---|---|---|
| `voltage_v` | ±1.125 mV | ±1.125 mV | 1.25 mV / 2 + 1 mV / 2 |
| `current_a` | ±0.625 mA | ±0.5125 mA | 0.25 mA or 0.025 mA / 2 + 1 mA / 2 |
| `temperature_c` | ±0.04125 °C | ±0.04125 °C | 0.0625 / 2 + 0.01 / 2, and the feed's own 0.01 / 2 |
| `power_w` | follows from the two above | | the INA226 multiplies its rounded values and cuts to 25 current steps |

The reference's 1 mA comes from the message format (three decimals), not from its sensor.

**At a step change either step is right**, within 60 ms of the board's time: the INA226 averages for 35 ms, and the
board's clock arrives over the network. Readings outside the simulated day are stored but not compared.

## How it reaches the emulator

esp32sim's `--script` takes timed lines. Patch 0004 adds two, in seconds of the board's time:

```
4.300000 ina226 0:0x40 13.500000 47.200000     bus volts, shunt millivolts
4.300000 ds18b20 4 3150                        hundredths of a degree C
```

A conversion that ends after the change reports the new value. A line naming a sensor the board does not have stops
the run at the start. Wokwi is **not** fed: it stays the hands-on view with sliders.

## Config (C14)

`run_path: hil` with `hil.feed: simulator`, plus `nodes`, `readings`, `epoch_s`, and optionally `time_scale` and
`link_drop: {after_s, for_s}`. Examples:
[`p1.8-hil-nodes.yaml`](../../experiments/configs/p1.8-hil-nodes.yaml) (the whole day, compressed) and
[`p1.8-hil-link-drop.yaml`](../../experiments/configs/p1.8-hil-link-drop.yaml) (normal speed, lost link).

## Open questions

- **Faults.** The simulator refuses `faults` until P2.4. Panel faults will reach the boards through `truth`. Sensor
  faults act after the panel, so P3.8 must decide whether they change the feed or the emulated part.
- **An unplugged sensor.** The firmware sends an empty, signed value for a sensor that does not answer (C1), but the
  script can only change values, not remove a part during a run. P2.8 can start a board without one of its `--device`
  arguments; unplugging in the middle of a run needs one more script line in the emulator.
- **Sensor errors.** If P3.8 needs the INA226's gain, offset and noise in `hil` runs, add them to the feed once, with
  the simulator's own random streams, and widen the match.
- **More boards.** Two boards at once keep real time on a developer laptop. Six were not tried.
