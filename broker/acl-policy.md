# Written ACL policy

The source of truth for who may publish or subscribe to which topic. The broker's ACL file and the
Stage 2 audit script are checked against this table. Seat 3 fills it in once Seat 1's message spec
defines the topics.

| Identity | Publish | Subscribe | Notes |
|---|---|---|---|
| `device-main` | _TBD_ | — | Main panel. Never its reference topic. |
| `device-reference` | _TBD_ | — | Reference panel. Own certificate and topic scope (split-key). |
| `gateway` | — | _TBD_ | |
| `dashboard` | — | _TBD_ | |

Rules:
- No identity may subscribe with wildcards outside its own scope.
- No device may publish to another device's topic.
- Retained messages: _decide in Stage 2_ (retained-message injection is attack #11).
