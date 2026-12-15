# REST API outline and roles (contract C12)

Task P0.7. Version 2, 15 Dec 2026 (version 1: 12 Dec 2026). Status: **draft**. Version 2 (gate P0 review): attack
runs are admin-only with the `SECURITY.md` conditions (threat model D-10, SR-59), lists cap their time range as well
as their rows (SR-60), and readings show missing values and late readings. Handoff: [`../handoff/P0/P0.7.md`](../handoff/P0/P0.7.md).

The API is the only way the React dashboard (and the assistant's chat panel) reaches the system
([decision 0007](../decisions/0007-react-fastapi-dashboard.md), [architecture](../architecture.md)). It runs as its
own FastAPI process on the gateway laptop, reads the reading store (C4, [`store.md`](store.md)) and records human
approvals in it. P0.7 fixes the endpoints, the roles and the rules; P1.7 builds the first read endpoints, P2.7 adds
login and role checks, and later tasks add their own endpoints from this list.
[`tests/test_api_outline.py`](../../tests/test_api_outline.py) checks the tables below.

## Roles

Three roles; each includes everything the one above it in the table can do. The `users` table enforces the same
three names.

| Role | Includes | Can |
|---|---|---|
| `viewer` | — | See the plant, readings, trust, diagnoses with their evidence, decisions, response actions, quarantine and pending approvals; ask the assistant |
| `operator` | viewer | Also start experiment runs without attacks and federated training rounds |
| `admin` | operator | Also approve or reject key rotations, start attack runs under the `SECURITY.md` conditions and manage users |

### SRS rights mapped to roles

The rights the SRS needs (P0.1 handoff, FR-API-02):

| Right (SRS) | Minimum role | Endpoints |
|---|---|---|
| View the plant | `viewer` | `/sites…`, `/quarantine`, `/approvals` (read) |
| Inspect diagnoses | `viewer` | `/sites/{site_id}/diagnoses`, `/diagnoses/{diagnosis_id}` |
| Ask the assistant | `viewer` | `POST /assistant/ask` |
| Run experiments | `operator` | `POST /experiments/runs` |
| Start federated training | `operator` | `POST /federated/rounds` |
| Approve a key rotation | `admin` | `POST /approvals/{approval_id}/approve`, `…/reject` (FR-RSP-04) |

## Endpoints

All paths start with `/api/v1`. "Minimum role" is the lowest role allowed; higher roles are allowed too. "Built in"
is the task that first builds the endpoint; P2.7 puts login and the role check in front of all of them.

| Method | Path | Purpose | Minimum role | Built in |
|---|---|---|---|---|
| POST | `/api/v1/auth/login` | Log in with username and password; starts a session | public | P1.7, P2.7 |
| POST | `/api/v1/auth/logout` | End the session | viewer | P2.7 |
| GET | `/api/v1/auth/me` | The logged-in user and role, so the dashboard shows only allowed actions | viewer | P2.7 |
| GET | `/api/v1/sites` | Sites with their two devices and each device's current trust state | viewer | P1.7 |
| GET | `/api/v1/sites/{site_id}` | One site: devices, latest reading per device, trust, pending approvals count | viewer | P1.7 |
| GET | `/api/v1/sites/{site_id}/readings` | Accepted readings for a time range (`device_id`, `from_ms`, `to_ms`, `limit`); a missing measurement is `null` (C1), and each reading carries `late` (resent after a link loss, C1) | viewer | P1.7 |
| GET | `/api/v1/sites/{site_id}/live` | Latest readings from the emulated, later real, boards for the live hardware view (FR-API-04) | viewer | P4.8 |
| GET | `/api/v1/sites/{site_id}/trust` | Current trust score and state per device | viewer | P3.4, P4.5 |
| GET | `/api/v1/sites/{site_id}/trust/history` | Trust over a time range per device | viewer | P3.4, P4.5 |
| GET | `/api/v1/sites/{site_id}/diagnoses` | Diagnoses for a time range: cause (may be unknown), confidence, conformal set | viewer | P3.3, P4.5 |
| GET | `/api/v1/diagnoses/{diagnosis_id}` | One diagnosis with its evidence (top SHAP features, residual, witness) | viewer | P3.3, P4.5 |
| GET | `/api/v1/sites/{site_id}/decisions` | Cleaning and energy decisions with the inputs they used and their cost in EGP | viewer | P4.1, P4.2, P4.5 |
| GET | `/api/v1/sites/{site_id}/response-actions` | Autonomous response actions with their reasons | viewer | P3.5, P4.5 |
| GET | `/api/v1/quarantine` | Rejected messages: time, device if known, cause; hash and size only, never the payload | viewer | P1.7, P2.2 |
| GET | `/api/v1/approvals` | Approvals, filtered by `status` (pending first) | viewer | P3.5, P4.5 |
| GET | `/api/v1/approvals/{approval_id}` | One approval: device, reason, status, who decided and when | viewer | P3.5, P4.5 |
| POST | `/api/v1/approvals/{approval_id}/approve` | Approve a pending key rotation; records the admin and the time | admin | P2.7, P3.5 |
| POST | `/api/v1/approvals/{approval_id}/reject` | Reject a pending key rotation; records the admin and the time | admin | P2.7, P3.5 |
| POST | `/api/v1/assistant/ask` | Ask the assistant a question; answered from the numbers-only snapshot (C13) | viewer | P4.6 |
| GET | `/api/v1/experiments/runs` | Experiment runs with their config, seed, commit and status | viewer | P4.7 |
| GET | `/api/v1/experiments/runs/{run_id}` | One run and its result tables | viewer | P4.7 |
| POST | `/api/v1/experiments/runs` | Start a run from a saved config in `experiments/configs/` (C14), chosen by name; a config with an `attacks` section is refused here (`403`) | operator | P4.7 |
| POST | `/api/v1/experiments/attack-runs` | Start a saved config that has attacks, with the supervising student named, under the `SECURITY.md` conditions (see the rules) | admin | P4.7 |
| GET | `/api/v1/federated/rounds` | Federated rounds: participating sites, aggregation, status | viewer | P4.3 |
| POST | `/api/v1/federated/rounds` | Start a federated training round | operator | P4.3 |
| GET | `/api/v1/users` | List users and their roles | admin | P2.7 |
| POST | `/api/v1/users` | Create a user with a role | admin | P2.7 |
| PATCH | `/api/v1/users/{user_id}` | Change a user's role or disable them; the last active admin cannot be disabled or demoted (`409`, enforced by the store too) | admin | P2.7 |

## Rules for every endpoint

- **Login and roles (FR-API-02).** Every endpoint except `POST /auth/login` needs a logged-in user whose role is at
  least the minimum; otherwise `401` (not logged in) or `403` (wrong role). The check is in the API, and the store
  checks again for the actions that matter most: only an admin can decide an approval, and no key rotation happens
  without one ([`store.md`](store.md)). The session mechanism and password hashing are P2.7's.
- **No secrets in any response.** Never key material, certificates, password hashes, the Gemini key or raw signed
  payloads (hard rule 2). There is no endpoint that reads or sets a device key; a key rotation is only approved here
  and carried out by the gateway.
- **Inputs are validated** with Pydantic models: `site_id` and `device_id` as in `DeviceIdentity` (C2), times as
  integer milliseconds (`*_ms`, C3), `limit` capped. Bad input gets a `422` with a clear message; errors never
  contain a stack trace.
- **Errors** are JSON: `{"error": "<short_code>", "detail": "<human text>"}`.
- **Times** in requests and responses are integer milliseconds since the Unix epoch, UTC, as in the store.
- **Lists** take `from_ms`, `to_ms` and `limit` and return the newest first. Every list caps **both** the row count
  and the time range (SR-60, NFR-SEC-29): a `limit` or a range above the cap gets a `422`, never a silently larger
  answer. P1.7 sets the two caps and lists them here.
- **The API never reads `labels/`** and never computes a diagnosis or a decision; it serves what the gateway stored.
- **The assistant is read-only (hard rule 9).** `POST /assistant/ask` only reads a numbers-only snapshot and never
  calls another endpoint or triggers an action; text from devices or users is data, not instructions.
- **Approvals are logged human actions.** Approve and reject only change a `pending` approval; deciding twice gets
  a `409`. The approval row records who and when. The store enforces the same rules itself (store schema version 4,
  SR-58): a decision is final, is made by an active admin, belongs to one device and is used once.
- **Runs start only from saved configs (SR-59).** Both run endpoints take the name of a config in
  `experiments/configs/`, never a config body or a path. An attack run (`POST /experiments/attack-runs`) needs an
  admin, and the request names the supervising student. The runner refuses it unless the config's `broker` is
  `localhost` or a host marked `isolated_network: true`, every attack has its `rate_cap_per_s`, and the attacker's
  kill-switch self-test passes just before the run (the `SECURITY.md` conditions, NFR-SEC-05, NFR-SEC-06). The run
  log records the admin, the supervising student, the config, the seed and the kill-switch result.

## Not in this outline

- How sessions or tokens work, password rules and the login page (P2.7).
- Response bodies field by field: each building task writes its Pydantic models and keeps this table in step.
- A push channel (WebSocket or server-sent events) for live updates, if P4.5 or P4.8 needs one; until then the
  dashboard polls.
