# Agent Library

Agents and skills for [Claude Code](https://code.claude.com/docs) and [OpenCode](https://opencode.ai/docs) that take an app from a quick MVP to a project that is ready
for production work, without losing what the MVP already got right.

```mermaid
flowchart LR
  mvp[Your MVP] -->|app-blueprint| bp[Blueprint:<br>workflows, mocks,<br>requirements]
  bp -->|app-redesign| proj[New project:<br>decisions, build steps,<br>AI guidance]
  proj -->|OpenSpec changes| app[The app]
  adr[adr] -.-> app
  guide[user-guide] -.-> app
  review[pr-reviewer] -.-> app
  docs[refresh-agent-docs] -.-> app
```

| | What it does | Guide |
|---|---|---|
| **app-blueprint** (agent) | Reads an existing app and writes down what it does for people: workflows, a mock of every screen, testable requirements, known defects | [docs](docs/app-blueprint.md) |
| **app-redesign** (agent) | Proposes a tech stack, settles open decisions with you, and sets up a new repository for [OpenSpec](https://github.com/Fission-AI/OpenSpec) development | [docs](docs/app-redesign.md) |
| **adr** (skill) | Records architecture and product decisions as you build | [docs](docs/adr-and-user-guide.md) |
| **user-guide** (skill) | Writes tested user guides, and notices when they are out of date | [docs](docs/adr-and-user-guide.md) |
| **pr-reviewer** (agent) | Reviews a pull request on GitHub or Bitbucket, or a local branch, and posts only the findings you pick | [docs](docs/pr-reviewer.md) |
| **refresh-agent-docs** (skill) | Finds what is no longer true in `AGENTS.md`, `CLAUDE.md` and the OpenSpec config, and corrects it with you | [docs](docs/refresh-agent-docs.md) |

## Ideas behind it

- **Requirements, not code.** A blueprint records what users would miss, and leaves the design to the new project.
- **The AI proposes, a person decides.** Decisions wait as *proposed* until someone agrees.
- **Scripts check what scripts can check.** Lost requirements, missing decisions and outdated guides are found by Python scripts, not by asking the
  model whether it forgot something.
- **Improvements are built once.** Known defects are corrected in the step that builds the feature, not rebuilt afterwards.

## Install

Needs Claude Code or OpenCode 2, Python 3.9 or newer and, for `app-blueprint` and `app-redesign`, the `openspec` CLI (tested with 2.5.0). `pr-reviewer` needs the
`gh` command for GitHub.

```bash
git clone https://github.com/harikb116/Agent-Library.git
cd Agent-Library
python3 install.py ~/Projects/my-app            # everything, into one project
python3 install.py --global                     # or for all your projects
python3 install.py ~/Projects/my-app --only adr user-guide
python3 install.py ~/Projects/my-app --for opencode   # or --for both
```

Then start a new session and ask for what you need, for example "Use the app-blueprint agent on this app".

For OpenCode the installer writes the agents in its format to `.opencode/`, or `~/.config/opencode/` with `--global`, from the same files. OpenCode 1 is not supported.

To update, pull and run the same command again. The installer never replaces a file that differs from this library
unless you add `--force`; it lists such files instead.

## Start a new project

- **From an existing app:** install, run `app-blueprint` on it, then `app-redesign` on the result. The new project gets `adr`,
  `user-guide` and a change reviewer automatically.
- **From nothing:** install `adr` and `user-guide` into the empty project, then run `openspec init`.

## Status

Early. `app-blueprint` and `app-redesign` were tried on small web apps, up to a finished project setup but not through building the new app. Large repositories and
mobile apps are covered by the instructions but untested. Read what the agents produce before you build on it.

`pr-reviewer` and `refresh-agent-docs` are new; their pages say what was tested. The tests run with `python3 -m unittest discover tests`.

## License

[MIT](LICENSE)
