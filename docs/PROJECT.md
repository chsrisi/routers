# Routers documentation

This directory is the maintained technical reference for the project (layout as order-checker's
`docs/`). Guides marked *scaffold* hold their headings only until routers grows into them.

| Guide | Audience | Contents |
| --- | --- | --- |
| [Spec](ROUTERS_SPEC.md) | Maintainer / agents | What routers is: goal, boundaries, detection, questions Q1–Q12, the PoC round's decisions |
| [System reference](SYSTEM_REFERENCE.md) | Engineers / agents | Current behaviour: map, data model, shifts, phone, detection, console, checks (§7) |
| [Decision delta](ROUTERS_DELTA.md) | Maintainer / agents | The maintainer's decisions on the spec, by round (wins over the spec) |
| [Map display spec](MAP_DISPLAY_SPEC.md) | Order-checker / agents | Starter for order-checker's route builder: the map, routing (Google within the free cap, fallback), the route contract routers fetches |
| [QR enrollment spec](QR_ENROLLMENT_SPEC.md) | Maintainer / agents | Open: connecting a phone by scanning a QR (questions E1–E8) |
| [Unified login spec](UNIFIED_LOGIN_SPEC.md) | Maintainer / agents | Proposal: routers' answer to order-checker #100 (questions L1–L6) |
| [OTA updates spec](OTA_UPDATES_SPEC.md) | Maintainer / agents | Decided (delta round 6): the phone app updated from routers' server, LAN only; plan step 4 |
| [Code rules](CODE_RULES.md) | Contributors | Where code goes (backend layers, shared frontend components), style |
| [Architecture](ARCHITECTURE.md) | Engineers | *Scaffold.* Components, boundaries, runtime flows |
| [API](API.md) | API/UI developers | *Scaffold.* Authentication, endpoints, WebSocket, error codes |
| [Operations](OPERATIONS.md) | Operators | *Scaffold.* Configuration, secrets, deployment, backups |
| [Testing](TESTING.md) | Contributors | *Scaffold.* Test layers, commands, CI |
| [Implementation plan](IMPLEMENTATION_PLAN.md) | Engineers / agents | *Scaffold.* Open tasks only |
| [Release checklist](RELEASE.md) | Maintainer | *Scaffold.* From `dev` to production, phone app releases |
| [Deploy runbook](DEPLOY_RUNBOOK.md) | Maintainer | *Scaffold.* When and how to deploy, rollback |
| [UX guide](UX.md) | Maintainer / agents | *Scaffold.* How the phone app and the console behave, the rules every screen follows |
| [TODO](../TODO.md) | Maintainer / agents | Everything not fully done: field checks, pinned questions, acceptance waits, backlog |
| [Known limitations](../KNOWN_LIMITATIONS.md) | Agents | Quirks and their countermeasures; read first |
| [Archive](archive/README.md) | Agents | History, not current state |
