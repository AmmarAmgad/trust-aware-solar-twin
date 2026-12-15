# Written ACL policy

Contract C16: the source of truth for who may publish or subscribe to which topic. The broker's ACL file and the
audit script (P2.1) are checked against this table. P0.3 drafts the topics with the message spec; P2.1 fills in and
enforces the policy (mTLS, the ACL file, the audit). Each site has its own main and reference scope.

The topic names come from C1, [`docs/message-spec.md`](../docs/message-spec.md): a reading is published on
`twin/v1/{site_id}/{device_id}/reading`. The broker username and certificate common name is `<site_id>-<device_id>`
(for example `cairo-main`); P2.1 confirms the exact CN.

## Topic tree

| Topic | Meaning |
|---|---|
| `twin/v1/{site_id}/main/reading` | signed main-panel reading for a site |
| `twin/v1/{site_id}/reference/reading` | signed reference-panel reading for a site |

`{site_id}` is one of `cairo`, `aswan`, `alexandria`; `{device_id}` is `main` or `reference`.

## Publish / subscribe matrix

| Identity | Publish | Subscribe | Notes |
|---|---|---|---|
| `cairo-main` | `twin/v1/cairo/main/reading` | — | Main panel. Never its reference topic. |
| `cairo-reference` | `twin/v1/cairo/reference/reading` | — | Reference panel. Own certificate and topic scope (split-key, decision 0003). |
| `aswan-main` | `twin/v1/aswan/main/reading` | — | |
| `aswan-reference` | `twin/v1/aswan/reference/reading` | — | |
| `alexandria-main` | `twin/v1/alexandria/main/reading` | — | |
| `alexandria-reference` | `twin/v1/alexandria/reference/reading` | — | |
| `gateway` | — | `twin/v1/+/main/reading`, `twin/v1/+/reference/reading` | The one trusted Verifier for all three sites; reads both panels explicitly. |
| `dashboard` | — | — | Reads the HTTP API, not the broker; no broker credentials. |

## Rules

- **Allow-list, deny by default.** Only the topics above are granted; `$SYS`, `#`, `+` and any other topic are
  denied unless a row grants them.
- **Devices publish only, on their own exact topic.** A device has no subscribe grant and no wildcard. It never
  publishes to another device's or another site's topic.
- **Split key, split scope.** `device-main` and `device-reference` are separate identities with separate keys,
  certificates and topic scopes (decision 0003). No grant, wildcard or subscription may cover both panels for a
  device.
- **Identity must match the topic and the payload.** The publisher's identity, the topic's `site_id`/`device_id`
  and the signed payload's `site_id`/`device_id` must all agree; a mismatch is rejected by the Verifier and refused
  by the ACL.
- **Only the gateway reads readings.** The gateway is the single trusted Verifier; it may subscribe to both panels
  across sites because it must verify every reading. It never publishes a reading topic (it does not sign readings).
- **Retained messages:** none on the reading topics. The final decision is P2.1, together with retained-message
  injection (experiment 11).
- **The attacker is not part of v1.** Attack experiments (P2.3) use a dedicated local-only identity and topic, run
  only against the local or explicitly isolated broker, with the rate cap and kill switch of hard rule 6 and
  `SECURITY.md`. They are added to this table by P2.1/P2.3, never by widening a device's grant.

P2.1 writes the Mosquitto ACL file and the audit script directly from this table and fails the audit on any
difference.
