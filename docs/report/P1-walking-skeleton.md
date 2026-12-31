# Chapter: Walking skeleton (P1)

Implementation of the skeleton and the simulated hardware. Each P1 task adds its section; the P1 gate checks that
the chapter is complete ([README](README.md)).

## Plant simulator, clean day (P1.3)

**What was built.** A plant simulator (`src/trusttwin/simulator/`) that produces one simulated day at Cairo, Aswan
and Alexandria from real PVGIS weather: what the 100 W main panel and the 10 W reference panel actually do, what
the battery, charge controller and load do with that energy, and what each node's sensors report about it. One
command runs it from a seeded experiment config and writes four files: the readings the devices will sign and
publish, the true physical state of the plant, a run record, and a separate labels file for the ground truth.

**Why.** Until real panels exist (P6), the simulator stands in for the physical site, so everything downstream
(signing, verification, the twin, diagnosis) needs readings that behave like real ones. It follows the physics spec
(P0.6) step by step:
- Hourly weather on a horizontal plane is turned into light on a tilted panel every minute, by interpolating the
  clear-sky index so sunrise and sunset follow the sun.
- Glass reflection and wind cooling are applied.
- Each panel's current–voltage curve is solved where the PWM controller holds it.
- Each sensor's calibration error, noise and resolution are added.

This is deliberately more detailed than the twin's model (P1.6), so the twin is never checked against itself.

Two choices matter for later results:
- **Gaps are refused, not filled.** The weather files contain about 45 hours per site that read zero while the sun
  is high. They are data gaps, not weather, so a day containing one is refused rather than silently repaired.
- **Ground truth stays separate.** It is never mixed into the readings, as hard rule 1 requires.

Ten cases the physics spec leaves open, such as what a panel reports in the dark, are filled by named assumptions
(G1–G10) awaiting review by the physics owner, and in one case by the energy-management task.

**Evidence.**
- **Same seed, same bytes.** Two runs of the same seed write identical files byte for byte, and a test fails when
  the sensor noise is deliberately left unseeded.
- **Matches the spec's known answers.** The panel model reproduces the physics spec's worked example (0.5033 A
  reference, 4.7156 A main).
- **The real day is physically sensible** (2023-06-20, three sites, 1440 one-minute steps):
  - the per-step energy balance closes to within 4.4 × 10⁻¹⁶ (the target is 10⁻⁹);
  - the 316 Wh daily load is fully served;
  - roughly 540–590 Wh of panel energy is available per site, against the spec's 541 Wh clear-sky estimate for Cairo;
  - no current exceeds the sizing margin, the fuses or the sensors' range.

Details and the open assumptions are in the [handoff](../handoff/P1/P1.3.md). These numbers rest on placeholder
parts; P5 reports the experimental results from `experiments/`.

## Message signing library (P1.1)

**What was built.** The Python implementation of message format v1 (contract C1), `trusttwin.common.message`. It
turns a sensor reading into the exact bytes a device signs and publishes, signs them with the device's own key
through the KeyProvider interface, and on the gateway side parses a payload strictly and checks its HMAC-SHA256
signature. Any bad payload is rejected with one reason code from the spec (`malformed`, `unknown_device`,
`wrong_topic`, `bad_signature`) and nothing else, so a rejected message can be logged without leaking its content or
a key.

**Why.** The simulated devices, the gateway's Verifier and the ESP32 firmware must agree on every byte, or a genuine
reading looks forged. Two choices make that hold:
- **One rounding rule, written down.** A sensor gives floating-point values, the message carries fixed decimals. The
  library rounds exactly as the firmware does (half away from zero, after a step that removes floating-point noise),
  and the rule is now in the spec, so any future implementation can match it.
- **Strict parsing.** The same number written differently (`31.2` instead of `31.20`), a reordered field or a
  Windows line ending is rejected outright rather than repaired, because the signature covers the exact text.

The library holds no state: the timestamp window and replay checks need the gateway's clock and memory, so they
stay in the Verifier (P1.5).

**Evidence.**
- Both known-answer vectors from the spec are reproduced byte for byte.
- Each of the 218 single-byte flips of a real payload, every swap of two adjacent fields, a wrong key and the other panel's
  key are all rejected (tests).
- Messages recorded from the emulated ESP32 boards (esp32sim and Wokwi) verify through the library and fail under
  every other node's key, so Python and the firmware agree on real firmware output.
- The firmware's own rounding table gives the same text in Python.

Details are in the [handoff](../handoff/P1/P1.1.md).

## Verifier and reading storage (P1.5)

**What was built.** The gateway's first line of defence, the Verifier (`trusttwin.gateway.verifier`), and the
code that writes and reads the reading store (`trusttwin.store.records`). Every incoming message is checked in a
fixed order: it must parse as message format v1, arrive on its own device's topic, come from a device the
experiment knows, carry a valid signature under that device's own key, have a timestamp within a configurable
window of the gateway's clock, and not repeat or go back in its device's sequence. A message that passes is stored
as a reading; anything else is written to the quarantine log with the reason, and only a SHA-256 fingerprint and
the size of the payload, never the payload itself.

**Why.** Every later layer (the twin, diagnosis, trust, decisions) works only on stored readings, so nothing
unverified may reach them; the Verifier therefore fails closed. Four choices matter:
- **The signature is checked before the time.** A message with a bad signature is rejected as forged even if it is
  also old, so an attacker learns nothing about the time window from unsigned guesses.
- **Sequence numbers restart at each boot.** A device draws a new random boot id when it starts, so the store keeps
  readings unique per device, boot and sequence number, and a reboot is never mistaken for a replay; a message from
  an earlier boot is.
- **A gap is reported, not rejected.** When sequence numbers are skipped (a lost packet, or a failed publish on the
  emulated boards), the next good reading is kept and the gap is reported, because rejecting it would throw away
  real data. A repeated number is a duplicate; a lower one, a replay.
- **The time window is a setting.** It comes from the experiment config (5 s by default), because experiment 12
  compares a 5 s and a 30 s window on the same data.

**Evidence.**
- One test per reject reason, each checking that exactly one quarantine entry with the right reason is written and
  no reading is stored: malformed, wrong topic, unknown device, bad signature, stale, future, replay and duplicate.
- Both known-answer messages from the spec are accepted and stored with exactly their values.
- Each check was removed in turn and the tests failed every time, so no check is untested.
- A search of the whole database after a rejection finds no trace of the payload.

Details, the exact sequence rule and the open points are in the [handoff](../handoff/P1/P1.5.md).

## Python virtual devices (P1.4)

**What was built.** Six software devices (`src/trusttwin/devices/`), a main and a reference one at each of the three
sites, that stand in for the ESP32 boards. Each takes a reading from its own sensor, has it signed with its own key,
and publishes it to the broker on its own topic. When the link to the broker is down, a device keeps its signed
messages in a small buffer and sends them in their original order, unchanged, once the link returns.

**Why.** The gateway should not be able to tell a simulated device from a real one, so that real boards can replace
these in P6 without changing it. The devices therefore follow the same message format and the same rules as the board
firmware. Four choices matter:
- **Nothing is shared between two panels.** Main and reference have separate keys, sensors, connections and topics, and
  the program refuses to start if two devices hold the same key. The reference panel is only an independent witness if
  one stolen key cannot speak for both.
- **A missing value is never invented.** If a sensor cannot be read, the reading is sent with that value left empty,
  because a filled-in number would be signed as if it were true, and silence would hide which sensor failed.
- **Each message is sent at most once.** A delivery mode that may send a message twice would make the gateway report a
  duplicate where there was only a network hiccup. The price is that a message lost on the way shows up as a gap.
- **Time and sensors come from outside.** A device never reads the computer's clock, so a whole simulated day can run
  quickly.

**Evidence.**
- Main and reference publish to a simulated broker; each message verifies with its own key and fails with the other
  panel's (test).
- The real Verifier (P1.5) accepts every message from all six devices, including after a short link drop and a restart
  (tests).
- Two devices given the same key, sensor or connection are refused (tests).
- Both devices reach a real Mosquitto broker in the automatic checks that run on every change (test).

**Limit.** After a longer link drop the gateway stores the resent readings marked as late, up to 15 minutes old, and
never uses them for trust or decisions. Older ones are lost, as are the old readings of a device that starts while the
link is down, because the gateway only accepts a restart from a fresh reading.

Details are in the [handoff](../handoff/P1/P1.4.md).

## Keys, clock and sensor (P1.2)

**What was built.** The working versions of the three interfaces every other part already used through stand-ins:
a key provider that loads each device's development key from its own environment variable
(`TRUSTTWIN_DEV_KEY_<SITE>_<DEVICE>`), a simulated clock that steps through the simulated day plus the computer's
clock for live runs, and a simulated sensor that reports what the plant simulator says a device reads at the
clock's time (`src/trusttwin/common/`). A CI step now refuses any tracked file that contains a filled-in key.

**Why.** The project's security rests on each panel having its own secret key that never leaks (hard rules 2
and 3). The provider therefore never stores the key: it keeps a keyed HMAC object and copies it for every signature,
and it refuses to be printed with its key, pickled or copied. It fails closed at start-up: a missing, empty, padded,
quoted or too-short key, or two devices with the same key, stops the program with a message that names the setting
and never the value (threat model SR-31, SR-32). The key is the setting's text itself, as the emulated boards use
their placeholder keys, so the Python devices, the gateway and the firmware sign the same bytes. Between two
simulation steps the sensor holds the last reading, as a real sensor shows its last measurement.

**Evidence.** Tests run the contract checks P0.7 wrote on every site and sweep every failure case for leaks. A join
test runs a simulated day from all six devices, built by P1.4, through P1.5's Verifier using only the real parts: all
288 messages were accepted and stored, and with the main and reference keys swapped at the gateway all were rejected.
27 deliberate breaks of the new code were each caught by the tests, except two that change nothing. Details are in
the [handoff](../handoff/P1/P1.2.md).

## Digital twin (P1.6)

**What was built.** A digital twin of each site's 100 W main panel in the gateway (`trusttwin.gateway.twin`). For
every accepted reading it predicts, from the weather alone, what the panel should deliver: the PVGIS weather is
brought to the panel's tilted plane at the reading's minute, a simple temperature model gives the cell temperature,
and two short formulas give the expected current and the expected maximum power. It then records measured minus
expected, the residual, in a record that later layers share (contract C6, `docs/design/residual.md`). Two scripts
in `experiments/` run it: one over a run's reading store, and one that runs the whole first-phase chain for a clean
day (simulator → signed device messages → Verifier → store → twin) and checks the result.

**Why.** The twin is the first physics check: a dusty panel, a shaded one or a forged reading shows as a residual
that the weather does not explain. Four choices matter:
- **Simpler than the simulator, on purpose.** The twin uses a different sky model, temperature model and panel
  model from the simulator (physics spec D3), so a clean day tests a real prediction, never the simulator checked
  against itself.
- **Current, not power.** With the default PWM charge controller the panel does not work at its maximum power, so
  the twin compares current; under an MPPT controller it would compare power.
- **Some steps are not compared, and say why.** At night and in low sun, when a weather hour is a known data gap,
  when a value was sent empty, or when the battery is full and the controller throttles the panel, a comparison
  would be meaningless. Such a step is marked "not checked" with one reason. It never counts as passed, because a
  forger who controls the main node can fake a full battery (threat model D-02, SR-22).
- **Weather only.** The twin never uses the temperature the node reports, so a forged field cannot move the
  prediction.

**Evidence.**
- **Matches the spec by hand.** At a fixed hour (Cairo, 20 June 2023, 10:00 UTC) and at fixed inputs, the twin
  equals values worked out with plain arithmetic from the physics spec. For example, 900 W/m² at 30 °C gives
  58.125 °C, 5.3170 A and 78.075 W.
- **Inside the noise band on the real clean day.** On the clean day at all three sites, at least 95 % of the
  compared steps are within ±5 % of the panel's rated current. This was checked in CI on the real, checksum-checked
  PVGIS weather, through the whole chain, with every one of the day's messages accepted by the Verifier.
- **The tests bite.** Each of the six new test files was made to fail once by a deliberate change.
  - Comparing the battery-full steps as well makes the clean day fail. That is why they are never counted.

The clean day's numbers per site (share inside the band, RMS residual) are still to be produced by
`experiments/twin_clean_day.py` on the real files. PVGIS was offline until 4 January 2027, so the weather could not
be downloaded while the twin was built. Details and the open questions are in the
[handoff](../handoff/P1/P1.6.md).

## Hardware bridge (P1.8)

**What was built.** A bridge that lets our real ESP32 firmware live through a simulated day (`hardware/bridge/`). The
plant simulator's voltage, current and panel temperature go into the emulated INA226 and DS18B20 of two boards, Cairo's
main and reference panel, running at the same time. The firmware reads its sensors, signs and publishes to Mosquitto,
and every message goes through the Verifier (P1.5) into a new reading store. Each stored reading is then compared with
what the simulator gave the board. The rules are contract C17, `docs/design/hardware-bridge.md`. The firmware also
learned to survive a lost link: it keeps up to 60 signed readings and resends them, oldest first, with their original
number and time (FR-DEV-03).

**Why.** The Python devices are a stand-in for the boards. Running the same scenario through the actual firmware shows
that the parts we will put on hardware behave the same before any hardware is bought. Four choices matter:
- **True values are fed, not sensor readings.** The emulated sensors round by themselves, so feeding the simulator's
  already-noisy readings would count the sensor twice. Such a run therefore has no sensor calibration error.
- **Time can be compressed, on both sides of the check.** A day at normal speed would take a day. At 300 times the
  speed it takes about five minutes: each board still takes one reading per second of its own time, 5 simulated minutes
  apart. The Verifier's clock uses the same scale but the laptop's own timer, never a message's time, so a wrong
  timestamp is still caught. The freshness window is widened by the same factor.
- **Compressed time cannot reach a real board.** It is a build setting the compiler refuses for anything but the
  scripted emulator.
- **"Match" is defined by the instruments:** half a step of the sensor plus half of the message's last digit.

**Evidence.**
- **A whole day** (`experiments/configs/p1.8-hil-nodes.yaml`): both boards covered all 288 steps of
  the day. The Verifier stored every reading and rejected none, and every reading taken during the day matched the
  simulator.
- **A lost link at normal speed** (`experiments/configs/p1.8-hil-link-drop.yaml`), against the real 5 s window: both
  boards were cut off for 20 s. They kept their readings and resent them in order; the Verifier stored them all, marked
  the old ones late, and rejected none.
- **The same firmware in Wokwi**, by hand, with the link cut for 35 s: the Verifier's 5 s window accepted every reading,
  and those kept during the cut arrived in order, marked late. The first try failed: a wait for the temperature sensor
  that never paused slowed the simulated board until its clock fell behind. The wait was fixed in the firmware.
- **The check can fail.** Unit tests feed it values just outside the allowed error, readings from the wrong step, missing
  and rejected readings, and it refuses each. CI repeats the link-drop run when the code it uses changes.

Limits: sensor errors and faults are not in the feed yet, and at MQTT QoS 0 a message sent in the moment a link dies can
still be lost, which shows as a gap in the numbering. Details are in the [handoff](../handoff/P1/P1.8.md).
