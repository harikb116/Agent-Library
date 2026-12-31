# app-blueprint

Extracts requirements, workflows, UI mocks and a rebuild plan from an existing app. It records what the app
does, not how its code does it, so the new project is free to choose its own design.

**Run it** in Claude Code:

> Use the app-blueprint agent on `path/to/app`

The result is written to `<app>/blueprint/`. It holds:

| | |
|---|---|
| `START-HERE.md` | One page: what the app does, what needs a decision |
| `workflows.md` | Every workflow from start to finish, with diagrams |
| `ui/index.html` | A gallery with one mock for each screen and state |
| `openspec/`, `rebuild/` | Requirements with scenarios, and the order to build them in |
| `decisions.md` | Defects, shortcuts and open choices found in the original |
| `coverage.md` | What the checker found, and what was left out and why |

**The skills behind it.** Each also works alone, for example `/blueprint-ui-mocks path/to/app`.

| Skill | Does |
|---|---|
| `blueprint-inventory` | Finds the workflows and rules and gives each an ID; `scan.py` and `check.py` look for anything dropped |
| `blueprint-ui-mocks` | One HTML mock for each screen state; `capture.py`, `gallery.py` |
| `blueprint-openspec` | Requirements, rebuild steps, hardening changes; `bootstrap.py` |

**Next:** [app-redesign](app-redesign.md) helps you choose a stack and starts the new project. To keep the blueprint's plan as it
is, run `python3 <app>/blueprint/bootstrap.py <new project>`.

A browser tool in Claude Code gives the most faithful mocks.
