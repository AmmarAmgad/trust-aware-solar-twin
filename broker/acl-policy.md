# Written ACL policy

Contract C16: the source of truth for who may publish or subscribe to which topic. The broker's ACL
file and the audit script (P2.1) are checked against this table. P0.3 drafts the topics with the
message spec; P2.1 fills in and enforces the policy. Each site has its own main and reference scopes.

| Identity | Publish | Subscribe | Notes |
|---|---|---|---|
| `device-main` | _TBD_ | — | Main panel. Never its reference topic. |
| `device-reference` | _TBD_ | — | Reference panel. Own certificate and topic scope (split-key). |
| `gateway` | — | _TBD_ | |
| `dashboard` | — | _TBD_ | |

Rules:
- No identity may subscribe with wildcards outside its own scope.
- No device may publish to another device's topic.
- Retained messages: _decide in P2.1_ (retained-message injection is experiment 11).
