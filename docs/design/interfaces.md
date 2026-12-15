# Shared interfaces: KeyProvider, Sensor, Clock, trust gate (contracts C2, C3, C9)

Task P0.7. Version 2, 15 Dec 2026 (version 1: 12 Dec 2026). Status: **draft**. Version 2: `SensorSample.power_w`
(physics Q12), and the gate P0 review's state-diagram notes (an isolated node is still checked, SR-34; the approval
rules of store version 4, SR-58). Handoff: [`../handoff/P0/P0.7.md`](../handoff/P0/P0.7.md).

These interfaces live in `trusttwin.common` and are what the rest of the system is written against, so the Python
devices, the emulated ESP32 boards and the real boards in P6 can replace each other without changing the gateway
(hard rule 4). The code is the reference: [`identity.py`](../../src/trusttwin/common/identity.py),
[`keys.py`](../../src/trusttwin/common/keys.py), [`sensing.py`](../../src/trusttwin/common/sensing.py),
[`trust.py`](../../src/trusttwin/common/trust.py). The store schema (C4) is in [`store.md`](store.md) and the API
(C12) in [`api.md`](api.md).

## Design choices

| Choice | Why |
|---|---|
| Interfaces are `typing.Protocol`s (`runtime_checkable`) | An implementation only needs the right methods, no base class. Test fakes stay tiny, and the simulator, the Python devices and the P6 hardware code do not depend on each other. |
| A device is a `DeviceIdentity(site_id, device_id)`, not a string | Main and reference cannot be mixed up by a typo, and an identity can key a dict or a database row without parsing. |
| The KeyProvider computes MACs; it never hands out the key | Code that never holds the key cannot log it, print it or put it in an exception (hard rule 2). The rule is enforced by the interface's shape, not by every caller remembering it. |
| Time is `int` milliseconds since the Unix epoch, UTC | Exact (a signed timestamp must not round), cheap on an ESP32, sorts and stores as an SQLite INTEGER. One basis for messages, the store and the labels. |
| `SensorSample` has no range checks | A broken or attacked sensor gives odd values; they must reach the detectors and be diagnosed, not vanish when the sample is made. |
| `SensorSample` carries the sensor's own `power_w`, not V × I | A sensor fault happens before the INA226 multiplies, so V, I and P stay consistent; a forged or corrupted field does not. Keeping the reported power makes that check possible (physics spec §8.4, §9.4, Q12). |
| The trust state is stored with the score | P3.4 may hold a node in a state for a while (hysteresis), so the state is not always what the score alone gives. |
| One `trust_gate` for the whole system, passing only `normal` | There is one definition of "trusted"; decisions and the response all call it (hard rule 9). It fails closed. |
| Trust cut-offs are a config value (`TrustThresholds`) | Experiments can vary them and P3.4 can tune them without code changes. |

## C2: KeyProvider

```python
class KeyProvider(Protocol):
    @property
    def identity(self) -> DeviceIdentity: ...
    def mac(self, data: bytes) -> bytes: ...  # HMAC-SHA256, 32 bytes
```

- One instance per device identity. Main and reference never share a key or an instance; there is no default key
  (hard rule 3).
- A device signs with `provider.mac(canonical_bytes)`. The Verifier computes the MAC with that device's provider
  and compares with `hmac.compare_digest`, never `==`. The canonical bytes are defined by message format v1 (C1,
  P0.3).
- The key never appears in `repr`, `str`, exceptions or logs.
- Where the key comes from is the implementation's: environment variables in development (P1.2), per-board
  provisioning in P6 (P6.4). Callers never pass a key or a key path.

## C3: Sensor and Clock

```python
@dataclass(frozen=True)
class SensorSample:
    voltage_v: float
    current_a: float
    power_w: float  # the sensor's own power reading
    temperature_c: float


class Sensor(Protocol):
    def read(self) -> SensorSample: ...


class Clock(Protocol):
    def now_ms(self) -> int: ...  # ms since 1970-01-01T00:00:00Z
```

- Devices and the gateway never call `time.time()`, `datetime.now()` or hardware directly; they are given a Sensor
  and a Clock (hard rule 4). A simulated clock may run faster than real time or be shifted by a clock attack.
- `power_w` is the power the sensor reports (the INA226's power register, §11.1 of the physics spec), never
  recomputed as V × I in code: P2.5 compares the two (|P − V × I| within the sensor resolutions, §8.4). It is
  required, because every node has an INA226. It catches broken firmware and a field edited without the key's help;
  an attacker who holds a device key can still send consistent values, so the signature remains the defence
  against forgery.
- `SensorSample`'s fields are aligned with the measurement fields of C1 (P0.3) at the end of P0.
- `DeviceIdentity.device_id` is `main` or `reference` (from the C1 draft); `site_id` is a lowercase name such as
  `cairo` (the C14 config names).

## C9: trust state and gate

```python
class TrustState(StrEnum):
    NORMAL = "normal"
    SUSPECT = "suspect"
    ISOLATED = "isolated"


@dataclass(frozen=True)
class TrustThresholds:  # defaults until P3.4 tunes them
    normal_min: float = 70.0  # score >= 70        -> normal
    suspect_min: float = 40.0  # 40 <= score < 70   -> suspect; below 40 -> isolated

    @classmethod
    def from_config(cls, config: Mapping[str, float]) -> TrustThresholds: ...


@dataclass(frozen=True)
class TrustAssessment:
    identity: DeviceIdentity
    score: float  # 0 to 100
    state: TrustState
    ts_ms: int


def classify_trust(score: float, thresholds: TrustThresholds | None = None) -> TrustState: ...
def trust_gate(assessment: TrustAssessment) -> bool: ...  # True only for NORMAL
```

- P3.4 computes the score per node from the cryptographic checks, the twin residual and the reference witness
  (FR-TRS-01) and decides how states change over time. P0.7 fixes only the shape, the names and the gate.
- Every decision (P4.1, P4.2) and the response (P3.5) asks `trust_gate`; a node that is not `normal` never drives a
  decision on its own. The store refuses a decision that did not pass ([`store.md`](store.md)).
- `from_config` refuses unknown keys, so a typo cannot silently keep a default. Where the config section lives
  (C14, P0.1) is for P3.4 and P4.7 to add.

## Class diagram

```mermaid
classDiagram
    direction LR
    class DeviceIdentity {
        <<frozen dataclass>>
        +str site_id
        +str device_id
    }
    class KeyProvider {
        <<Protocol, C2>>
        +identity DeviceIdentity
        +mac(data: bytes) bytes
    }
    class SensorSample {
        <<frozen dataclass, C3>>
        +float voltage_v
        +float current_a
        +float power_w
        +float temperature_c
    }
    class Sensor {
        <<Protocol, C3>>
        +read() SensorSample
    }
    class Clock {
        <<Protocol, C3>>
        +now_ms() int
    }
    class TrustState {
        <<enum, C9>>
        normal
        suspect
        isolated
    }
    class TrustThresholds {
        <<frozen dataclass, C9>>
        +float normal_min
        +float suspect_min
        +from_config(config) TrustThresholds
    }
    class TrustAssessment {
        <<frozen dataclass, C9>>
        +DeviceIdentity identity
        +float score
        +TrustState state
        +int ts_ms
        +from_score(identity, score, ts_ms, thresholds) TrustAssessment
    }
    KeyProvider --> DeviceIdentity : signs for one
    Sensor --> SensorSample : returns
    TrustAssessment --> DeviceIdentity : about one
    TrustAssessment --> TrustState
    TrustThresholds ..> TrustState : classify_trust
    TrustAssessment ..> TrustState : trust_gate passes only normal
```

Who implements what: P1.2 provides an environment-variable KeyProvider (`trusttwin.common.env_keys`:
`EnvKeyProvider`, `load_key_providers`; one variable `TRUSTTWIN_DEV_KEY_<SITE>_<DEVICE>` per identity, the key is
its text as UTF-8), a simulated Sensor (`sim_sensor.SimulatedSensor`, holds the last step between steps) and a
stepped and a system Clock (`clocks.SteppedClock`, `clocks.SystemClock`);
the emulated and real boards implement the same ideas in firmware; P3.4 produces `TrustAssessment`s.

## State diagrams

### Trust state

Transitions by the default thresholds. P3.4 may add hold times (for example, stay isolated until trust has been
back above 70 for a while) without changing the states or the gate.

```mermaid
stateDiagram-v2
    [*] --> normal
    normal --> suspect : score below 70
    suspect --> normal : score 70 or above
    suspect --> isolated : score below 40
    normal --> isolated : score below 40
    isolated --> suspect : score 40 or above (P3.4 may hold)
    isolated --> normal : score 70 or above (P3.4 may hold)
    note right of normal : trust_gate passes only here
    note right of isolated : data used for nothing; still checked so it can recover (SR-34, P3.5)
```

### Key-rotation approval

Stored in the `approvals` table ([`store.md`](store.md#approvals-how-the-api-reaches-the-gateway)).

```mermaid
stateDiagram-v2
    [*] --> pending : gateway proposes a rotation (reason recorded)
    pending --> approved : admin approves in the API
    pending --> rejected : admin rejects in the API
    approved --> executed : gateway rotates the key, logs rotate_key
    rejected --> [*]
    executed --> [*]
    note right of pending : born pending; only an active admin decides; a decision is final (schema triggers)
    note right of executed : one rotate_key per approval, same device; rows never deleted (schema)
```
