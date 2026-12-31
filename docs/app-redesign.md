# app-redesign

Takes a blueprint made by [app-blueprint](app-blueprint.md) to a new project that is ready to build. It helps you
decide what to change and what to build with, records why, and sets the project up for OpenSpec and AI-assisted
development. It writes no application code: the first build step does.

**Run it** in Claude Code:

> Use the app-redesign agent on `my-app/blueprint`. New project: `~/Projects/my-new-app`

It comes back with a proposed stack and a few questions. Answer them, or say "use your recommendations". For a
direct conversation, use the skills themselves: `/redesign-decisions <blueprint> <new project>`, then `/redesign-setup`.
You can stop at any point: decisions are saved in the new project, and a later session continues from them.

**What you get in the new project**

| | |
|---|---|
| `docs/decisions/` | One short record for each decision: need, options, choice, consequences, sources |
| `openspec/changes/` | The build steps, with the improvements you accepted built in from the start |
| `CLAUDE.md`, `openspec/config.yaml` | What a coding agent must know in every session and at every step |
| `.claude/agents/change-reviewer.md` | A second pair of eyes for each finished change |
| `adr` and `user-guide` skills | Record decisions and write user guides while the app is being built |
| `docs/blueprint/` | The original's workflows, mocks and requirements, for reference |

**Then build**, one change at a time, in a new session inside the project: "Apply the OpenSpec change
rebuild-01-foundation". Let `change-reviewer` review it, look at it yourself, and archive it.

**Is it ready?** `redesign.py check <new project>` lists requirements that got lost, decisions still missing and open
points. The script is in `skills/redesign-setup/scripts/`. It does not judge the content.
