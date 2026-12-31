---
name: redesign-setup
description: Creates a new project from an app blueprint and its decision records, ready for AI-assisted development with OpenSpec - merges decided improvements into the build steps, writes the project guide and OpenSpec rules, adds an independent change reviewer, and checks that nothing from the blueprint got lost. Use after the stack is chosen, when the user wants to bootstrap or start the new project, or to check whether such a project is ready to build.
argument-hint: "[blueprint folder] [new project folder]"
---

# Redesign setup

An AI agent that builds this project sees only the repository. It is ready when each choice the agent
would otherwise guess is written where it will look, and each rule that matters is checked by a command.

Decisions come first: `PROJECT/docs/decisions/` must hold records for the stack. If it does not, use `redesign-decisions`.

```bash
R="${CLAUDE_SKILL_DIR}/scripts/redesign.py"
python3 "$R" start BLUEPRINT PROJECT --tools claude      # once
python3 "$R" fold PROJECT harden-access rebuild-02-sign-in
python3 "$R" records BLUEPRINT PROJECT                  # decisions only, also before start
python3 "$R" check PROJECT                               # until it passes
```

## 1. Start

`start` runs the blueprint's `bootstrap.py` and then `openspec init`, with its skills kept inside the project. It adds
`.claude/agents/change-reviewer.md`, the skills `adr` and `user-guide` for the time after setup, settings that keep Claude Code from reading `.env`, and a `.gitignore`. It never overwrites a file. Pass every coding tool
the team uses, for example `--tools claude,opencode`. For tools that read `AGENTS.md`, move the guide there and make `CLAUDE.md` a
single line, `@AGENTS.md`, so that there is only one text. The reviewer and the `.env` rule are written for Claude Code only: for other tools, look up their
current format, add the equivalent, and let their reviewer point to the text in `.claude/agents/`. If the folder is not in a git repository, run `git init`; do not commit unless asked.

## 2. Build improvements in, instead of building twice

The blueprint keeps "what the original did" (`rebuild-*`) apart from "what to change" (`harden-*`). Built in that order,
a shared login is made first and then thrown away. So `fold` each accepted `harden-*` change into the step it
corrects, in build order. It merges the requirements and appends the tasks. It refuses if that would change the result, for
example when a change corrects requirements of two steps. Then leave it separate after the later one, or split it by hand into two changes first.
A part that belongs in an earlier step can also be moved there. A new capability's `## Purpose` then moves to the earliest step that adds to it.

`fold` cannot merge meaning. After each one:
- rewrite `proposal.md` and `design.md` of the step, using the originals that were moved to `docs/blueprint/folded/<change>/`, and name the folded change
- remove or reword tasks that the new behaviour made obsolete ("move from the shared account"), and keep every mock and workflow link that still applies
- read the merged spec once in full, looking for requirements that now contradict each other or have a name that no longer fits. To rename one, add its old name to `drops` in a record

Keep a change separate if the user wants to release before it, or if the step would become too big to review.

Then apply the other scope decisions to the change files: edit them, or drop requirements (with `drops:` in a record). Never
edit `docs/blueprint/`: it is the record of the original.

**Something new** gets its own change folder with the same four parts as the others, or goes into the step whose capability it extends, if it is
small. Write its specs like the rest: what people can observe, with SHALL and WHEN/THEN scenarios. Add the change to the numbered list in
the project guide, after everything it relies on. If it needs a screen that has no mock, make "draw the mock and have the user approve it" its first task.

## 3. Turn decisions into the plan

- **Every `design.md`**: replace "Still open" points with the decision and its record (`docs/decisions/ADR-003-...`). What stays open needs a `deferred` record.
- **First step's `tasks.md`**: it must leave a walking skeleton. That is the stack from the records with pinned versions and a lock file; one
  command, such as `make check`, that runs format, lint, types and tests; CI that runs the same command; `.env.example`; one request
  that goes through every layer to a stored result; and stand-ins for outside services. Add tasks that are missing, each with how to verify it.
- **Guides**: give every step with something to use a last task for its user guide, and the first step one for the operator's guide to installing, backing up and restoring.
- **Tasks that need a person** (approve a mock, provide letters or a key, try the installation) begin with "**With a person:**", because a change cannot be
  archived while one is open. Name them in the handover.
- **Trials** you defined go into the first step they affect, with the number that decides.

## 4. Guidance for the coding agent

Each fact has one home. Write it there and link to it from elsewhere.

| Where | What belongs there |
|---|---|
| `CLAUDE.md` | Read in every session, so keep it under about 100 lines: what this is, the stack in five lines, commands, where things are, order of work, the few rules that are easy to break |
| `openspec/config.yaml` | What must shape every plan and every apply |
| `docs/decisions/` | Why |
| `docs/guides/` | How to use what has been built; written during development, never before |
| The change folder | What to build now |
| The check command and CI | Everything a machine can check. A rule in prose is a request; a failing check is a rule |

Extend the existing `CLAUDE.md`; keep its order of work, which `fold` and `check` read. Say which commands do not exist until the first step creates them.
Describe the working loop: one change at a time, on its own branch; apply; check command; user guide; `change-reviewer`; a person reviews; archive; next.
Name the two skills there: `adr` for a choice that is expensive to undo, `user-guide` for a feature or tool that people will use.

In `openspec/config.yaml`, keep `context`, shorten what only described the original, and add what applies to this project. Keep the other keys. For example:

```yaml
rules:
  design:
    - Follow docs/decisions/. If a design needs something else, propose a new record first.
  tasks:
    - Each scenario gets a test that names it. Say in the task how to verify it.
    - If people will see or do something new, end with a task to write or update its guide with the user-guide skill.
operations:
  apply:
    guidance:
      - Read the linked mocks and workflow before writing code.
      - Write the test for a scenario before the code that satisfies it.
      - If a spec, a mock and a decision disagree, stop and ask. Do not pick one.
      - Before adding a dependency, service, data store or external interface that no record covers, use the adr skill and wait for agreement.
      - Tick a task only after its verification passed.
  archive:
    guidance:
      - Archive only when the check command passes, change-reviewer reports nothing blocking, and no new record is still proposed.
```

Adapt this to the project; a rule that nobody would ever break is noise.

## 5. Check

`check` writes `docs/decisions/README.md`, the index, and reports:
- requirements of the original or of a planned improvement that vanished without a record, scenarios that are gone, broken links, and mocks that no change mentions
- stack areas and open blueprint decisions without a record, proposals still waiting for the user
- build order and change folders that disagree, points still open in a design, placeholders, missing guidance
- anything `openspec validate --all --strict` rejects

Fix the errors and look at each warning. It cannot judge content, so finish with a **cold start**: read only `CLAUDE.md`, the first change and what they link to,
as a coding agent would. Where you would have to guess, write the answer down.
Expect gaps in the first `design.md`: folder layout, versions, tables or records, every setting with its starting value, what each command does, and how to work without real keys. If you can start a subagent, give this to a fresh one that has not seen the discussion.

## 6. Hand over

Tell the user the path, what differs from the original, what you chose during setup without asking, what is still open and when it must be decided, and how to begin. In a new session inside the project:

> Apply the OpenSpec change rebuild-01-foundation
