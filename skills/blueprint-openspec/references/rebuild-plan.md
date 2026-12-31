# Rebuild plan files

```
rebuild/
  plan.json
  01-foundation/   proposal.md  design.md  tasks.md
  02-sign-in/      proposal.md  design.md  tasks.md
```

There is no `specs/` folder here: `bootstrap.py` generates the deltas from the baseline.

## plan.json

```json
{"steps": [
  {"id": "01-foundation", "capabilities": ["service-health"]},
  {"id": "02-sign-in", "capabilities": ["sign-in", "user-administration"], "followed_by": ["harden-access"]}
]}
```

`followed_by` is optional: the hardening changes to build directly after that step. Others come at the end.

Every baseline capability appears in exactly one step, and every step has at least one, because OpenSpec
rejects a change with no spec. Put project setup in the first step together with the smallest
capability that proves the stack runs. The new project gets changes named `rebuild-<id>`.

## proposal.md

```markdown
## Why
Between 50 and 1000 characters: what this step gives people and why it comes now.

## What Changes
- Bullets

## Capabilities

### New Capabilities
- `sign-in`: one line

### Modified Capabilities
None

## Impact
- Code, services, dependencies
```

## design.md

Sections: Context, Goals / Non-Goals, Decisions, Risks / Trade-offs. Keep it to what the workflows demand
of any design: what must survive a restart, what may take long, what must never leave the system, which
later harden change to leave room for. List the technical choices still open, with a recommendation where
the evidence supports one. Do not describe the original's architecture, and do not tell the reader to port it.
Link with paths as they will be in the new project: `docs/blueprint/workflows.md`,
`docs/blueprint/ui/mocks/ask--answer.html`.

## tasks.md

```markdown
# Tasks

## 1. Sign-in
- [ ] 1.1 Store accounts as described in `docs/blueprint/reference/data-model.md` and verify that an email can have only one account
- [ ] 1.2 Build the sign-in screen to match `docs/blueprint/ui/mocks/sign-in--default.html` and verify both side by side
- [ ] 1.3 Implement the lockout and verify a test for each scenario under "Repeated failures are blocked"
```

Each task can be finished in one session and says how to verify it. Between them, a step's tasks
mention every mock and workflow its capabilities need; otherwise whoever builds it will not look. Say what
must be true at the end, not which functions to write.
