---
name: blueprint-openspec
description: Reverse-engineers OpenSpec specifications from an existing app - requirements with testable scenarios, free of implementation detail, an ordered rebuild plan and production-hardening change proposals - and bootstraps a new project from them. Use when the user wants OpenSpec specs extracted from code, existing behaviour documented as requirements, or an MVP turned into a spec-driven project.
---

# Blueprint OpenSpec

In OpenSpec, `specs/` means "what the system does now" and `changes/` means "what to build next". An
extracted spec is therefore true of the old app but not yet of an empty new one. So the bundle holds:

- `openspec/specs/`: the baseline, which is what the app does for people today. Correct at once if work
  continues in the existing repo.
- `rebuild/`: the build order. `bootstrap.py` turns the baseline into `rebuild-*` changes for a new
  project, where archiving each one fills `specs/` as features really land.
- `openspec/changes/harden-*`: the differences between the MVP and a production app.

Write each requirement once, in the baseline. The script makes the rebuild deltas from it, so the two
cannot drift apart.

If `OUT/inventory.json` and `OUT/workflows.md` exist, specify from them. If it does not (this skill was used alone), read the
source first and list the behaviours, because specs written from skimming miss the edge cases.

## 1. Baseline specs

Divide by what the system does for people (`sign-in`, `letter-intake`, `question-answering`), not by
code module. Typically 4 to 12 capabilities for each app, in flat kebab-case folders:
`OUT/openspec/specs/<capability>/spec.md`. Before writing, map every source folder to a capability. A
folder with no home means a missing capability, or plumbing that you should name as such.

**Several related apps in one repo** (say a backend with web and mobile clients): prefix each capability
with its app and use the same domain word everywhere: `backend-auth`, `web-auth`, `mobile-auth`. Do the
backend first. A client spec covers only what the client does (screens, state, error handling) and names
the backend spec for the contract instead of copying it. Rebuild steps follow the same order.

**Specs that already exist** in the source's `openspec/specs/`: read them as documentation, reuse their
capability names, and check each claim against the code. Log what no longer holds in `decisions.md`.
Never edit the source's own `openspec/` folder.

```markdown
# sign-in Specification

## Purpose
Lets office staff sign in so that only people with an active account can reach the letters.

## Requirements

### Requirement: Repeated failures are blocked
The system SHALL refuse sign-in for an email and client address pair after 8 failed attempts within
the previous 15 minutes. A successful sign-in SHALL clear the count.

#### Scenario: Ninth attempt
- **GIVEN** 8 failed attempts from the same address for the same email in the last 15 minutes
- **WHEN** another attempt is made, even with the right password
- **THEN** it is refused with "Too many attempts. Try again in 15 minutes."
```

Format rules, which the checker enforces because newer OpenSpec versions reject what older ones let pass:

- only `## Purpose` (50 characters or more) and `## Requirements`, with no other `##` sections
- requirement text contains SHALL or MUST and stays within 500 characters; split it if longer
- each scenario uses exactly `####` and has a WHEN and a THEN
- requirement names are unique within a capability

Content rules:

- State what a person, an operator or a connected system can observe, with the real policy numbers and
  the messages people see. Test each requirement: could two teams build it on different stacks, and both
  pass every scenario? If not, it describes the mechanism. Reword it as the effect, or drop it.
- Leave out names from the code, libraries, SQL, internal endpoints and status codes, tuning values and
  prompt text. Status codes and exact formats belong only in an interface that other systems call.
- "Within a few seconds" or "without reloading" is often the real requirement behind an interval. Use the
  original number only where it expresses a policy.
- Write a scenario for each branch that exists: success, every refusal, boundaries, restart and retry,
  each role. If the code has no failure handling, do not write a failure scenario as though it did. The
  branches in `workflows.md` and the existing tests are ready-made scenarios.
- For AI steps, specify what is checkable: what it is given, what must come back, that sources are cited,
  that it says so when nothing is found, that unreadable text is marked instead of guessed.
- Never require a defect. If part of a behaviour is broken, specify the part that works, log the defect in
  `decisions.md`, and put the correct behaviour in a harden change. Behaviour that is merely debatable is
  specified as it is, and flagged.

Then fill in `covered_by` with `spec:<capability>#<requirement name>`. A requirement that no item
points to is either invented or missing from the inventory. Find out which.

## 2. `OUT/openspec/config.yaml`

`schema: spec-driven`, plus a `context: |` block that OpenSpec shows whenever artifacts are written.
Keep it under about 40 lines: what the app is and for whom, its roles and vocabulary, the rules that are
easiest to break, and where to look (`docs/blueprint/workflows.md`, `docs/blueprint/ui/`, which is where
bootstrap puts them). Mention the original stack only as background; the new project chooses its own. Quote anything in YAML that contains a colon and is not inside the block.

## 3. Rebuild plan

Split the work into 3 to 8 steps, ordered by dependency, that each let someone complete a workflow or a
useful part of one. Read
`references/rebuild-plan.md` for the files and an example, then write `OUT/rebuild/`.

## 4. Hardening changes

Group the entries of `decisions.md` that deserve work into themes, usually 2 to 6, each a change in
`OUT/openspec/changes/harden-<theme>/` with `proposal.md`, `design.md`, `tasks.md` and
`specs/<capability>/spec.md`. Every one must trace to evidence in this app. A new capability starts
with `## Purpose`. Under `## MODIFIED Requirements`, copy the entire baseline requirement with all its
scenarios and then edit, because archiving replaces the whole block and anything left out is deleted.
Keep every baseline scenario name, even when its steps change; OpenSpec refuses a block that drops one.
If two changes modify the same requirement, the later one undoes the earlier, so put both edits in one
change. Where the user must choose, propose the recommended option and say so in the proposal.

## 5. Bootstrap script

```bash
cp "${CLAUDE_SKILL_DIR}/scripts/bootstrap.py" OUT/bootstrap.py
python3 OUT/bootstrap.py <temporary folder>/trial --no-init
```

Run the trial to prove that it works, then delete the trial folder. `--no-init` matters there: from
OpenSpec 2.1, `openspec init` can install skills in the user's home folder. It creates the project folder with
`openspec/`, `docs/blueprint/` and a `CLAUDE.md` that points to them. "Archive would refuse this delta"
notices for `harden-*` changes are expected there until the rebuild steps have been archived.

Keep the documents for each change short. Link to the workflow and the decision entry; do not retell them.
