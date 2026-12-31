# adr and user-guide

Two skills that keep the documents in step while you build. They work in any project.

| Skill | Say, for example | Writes to | Its script |
|---|---|---|---|
| `adr` | "Record why we chose PostgreSQL" or `/adr` | `docs/decisions/` | `adr.py new`, `accept`, `check`: numbers, index, replacing old decisions |
| `user-guide` | "Write a guide for staff on adding invoices" or `/user-guide` | `docs/guides/` | `guides.py check`: broken links, outdated guides, features without a guide |

A decision stays *proposed* until a person agrees, and an accepted one is replaced, never rewritten. A guide lists the
OpenSpec requirements it explains, so the script can tell when one of them has changed. Both `check` commands exit
with 1 on errors, so they can run in CI. Outdated guides are only warnings.
