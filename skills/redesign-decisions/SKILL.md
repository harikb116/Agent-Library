---
name: redesign-decisions
description: Helps the user choose a tech stack and settle scope, architecture and open product decisions for an app described by a blueprint, comparing real options against its requirements and recording each outcome as a short decision record. Use when the user has a blueprint and asks what stack, database, framework, hosting or AI model to use, wants its open decisions worked through, or wants to change what the rebuilt app does.
argument-hint: "[blueprint folder] [new project folder]"
---

# Redesign decisions

The outcome is a set of decision records in `PROJECT/docs/decisions/` that someone can read in ten minutes
and disagree with. `PROJECT` is the new project folder; create it if needed. It may exist before setup.

## 1. Read, and find what shapes the design

Read `START-HERE.md`, `workflows.md`, `decisions.md`, `reference/`, `rebuild/plan.json`, every `design.md`
and the specs. Glance at the mocks. If `coverage.md` does not say PASS, or there is no `workflows.md` (a bundle
from an older version of the agent), tell the user what that puts at risk before going on.

Then list the **drivers**: the 5 to 8 facts that rule options out. Good drivers come from the specs and cite
them: work that must continue after the page is closed; search across two languages; private documents;
one operator without a platform team. "Scalable" and "modern" rule nothing out, so they are not drivers.

Separate the open decisions in `decisions.md` into those that already have a `Decided` line (settled: do not
reopen, unless new facts contradict them, and then say which), those that need a person, and those where the
recommendation can simply be followed.

## 2. Ask what only the user knows

The blueprint cannot tell you these. Ask for the ones that would change your recommendation:

- What does the team know well, and who will maintain it?
- Where may it run and where may the data be? Is there an existing server, cloud account or sign-in system?
- How many people and records, now and in two years? A rough order of magnitude is enough.
- What is the budget for running it each month, and is there a deadline?
- What should the new app do differently? Anything to drop, or to add?
- Which AI coding tools will the team use?

Put them in order of how much they would change; assume the rest and say so (one tool, `claude`, is a fair assumption).
Look around before asking: the user's other projects may answer the first question. Say what you inferred.

## 3. Decide

Read `references/stack-areas.md` for the areas to cover and what usually separates the options.

Go from the overall shape (one deployable or several, which language) to the parts, because the shape settles many of the
parts. Offer the stack first **as a whole**: two or three coherent combinations, compared in one table against the
drivers, with one recommended. People can judge a combination; twelve separate menus only wear them out.
Then settle the single decisions that remain.

- **An option is real** only if you would defend it in some plausible situation. Two real ones beat four with fillers.
- **Prefer the plain choice.** Few moving parts, long-supported, one main language, and known to the team. Every
  extra service must be earned by a driver. The original's stack is a legitimate candidate, not the default.
- **It will be built by AI agents under review.** That favours typed languages, widely used and
  well-documented tools, conventions over configuration, and tests that run on a laptop in seconds without cloud
  accounts. It is a real criterion, but it never outweighs a driver.
- **Weigh the cost of being wrong.** Spend the effort on what is hard to undo: where data lives, how people are identified, the
  language, who receives private data. Choose the easily changed things quickly.
- **Check facts online**: the current stable version, its support period, licence, price, and whether the tool really does
  what a driver needs. Keep the link and date. Your memory of versions and AI models is out of date.
- **When nobody can know yet**, for example which model reads a script best, do not pretend. Define a trial with
  a number that decides, make it a task in the first step it affects, and keep the choice replaceable. The record is then `accepted`:
  what was decided is the trial and the starting candidate.

**Changing what the app does.** Go through the capabilities and ask what to keep, change, drop or add. Sort the
blueprint's defects and `harden-*` changes the same way: build in from the start (usual), do later, or do not do.
Record each departure, so that nobody later takes a dropped feature for a forgotten one.

**The interface.** The mocks show what is on each screen, and they can be kept, restyled, or rethought. Restyling needs
only new tokens and components. Rethinking means new mocks approved by the user before the step that builds
them, and every state in `ui/screens.md` still needs an answer.

## 4. Record

One file for each decision that someone might question later: `docs/decisions/ADR-001-short-name.md`. Decisions that only make
sense together belong in one record, and 6 to 12 records are typical. Keep each under a page.

```markdown
---
id: ADR-002
title: PostgreSQL holds the letters and the search index
status: accepted
decided_by: user
date: 2026-12-31
areas: data
blueprint: DEC-012
---

## Need
Letters and their search entries must never disagree (`letter-intake`, "Failed letters change nothing").
The operator backs up one thing (DEC-018).

## Options
| Option | For | Against |
|---|---|---|
| PostgreSQL with a vector extension | one store, one backup | needs a server process |
| SQLite and a separate vector store | nothing to run | two stores that can disagree |

## Decision
PostgreSQL 18 with pgvector, because one transaction covers both.

## Consequences
- Tests need a local PostgreSQL.
- Revisit above a million passages.

## Sources
- https://www.postgresql.org/support/versioning/ (read 2026-12-31): 18 is supported until 2030
```

The example shows the format; its choices are not advice.

- `status`: `proposed` (waiting for the user), `accepted`, `deferred` or `superseded`. A `deferred` record also has
  `decide_before: <change name>`, and that change may not be the first one.
- `decided_by`: `user`, a role or name they gave, or `agent, on the user's instruction`. Leave it empty while proposed.
- `date`: when the record got its present status.
- `areas`: from the list in `references/stack-areas.md`, comma-separated; empty for a pure product decision.
- `blueprint`: the `DEC-` entries it settles, comma-separated.
- `drops`: only when a requirement of the original goes away or is renamed: `capability/Requirement name`, separated by `;`.
  To leave out a whole planned improvement, give its change name, for example `harden-usage`.

The `adr` skill, which the new project gets as well, creates records in the same format (`adr.py new`) and accepts them
(`adr.py accept`). Never rewrite an accepted record to mean something else. Add a new one and mark the old one `superseded`.

Validate them, before the project exists as well as after:

```bash
python3 "${CLAUDE_SKILL_DIR}/../redesign-setup/scripts/redesign.py" records BLUEPRINT PROJECT
```

It reports missing areas, open blueprint decisions without a record, and which proposals still wait for the user.

Show the user one table with all decisions, the ones you made for them included, together with your
questions, and let them object. When the answers are in, update the records and continue with `redesign-setup`.
