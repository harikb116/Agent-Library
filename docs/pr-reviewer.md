# pr-reviewer

An agent that reviews a pull request on GitHub or Bitbucket Cloud, or a local branch, and gives you numbered findings with evidence. You decide which of
them, if any, become comments.

Say, for example, "Review PR 12", "Review this branch against main", or paste the link of a pull request of this repository.

1. The agent fetches both sides into `refs/pr-review/`. Your branches and files stay as they are.
2. It looks at which files changed and uses the checklists for backend, web, mobile or CI/CD.
3. It reports findings as *Blocking*, *Should fix* or *Consider*, each with file, line and evidence, and lists what it could not check.
4. You pick the ones to post. Claude shows the exact comments and posts them after your yes.

It never approves, requests changes, merges, pushes or edits. It also never runs the code or tests of the pull request, since that would give a stranger's code your
access; it reads the CI results instead.

## Access

| Host | What it uses |
|---|---|
| GitHub | the `gh` command and its sign-in |
| Bitbucket Cloud | `BITBUCKET_TOKEN` (access token), or `BITBUCKET_EMAIL` and `BITBUCKET_API_TOKEN`, from the environment in which Claude Code starts |
| Local branch | nothing |

The host comes from the address of the remote `origin`. If that does not say it, for example because you use an SSH alias, name the repository: `--repo github:owner/name`. GitHub Enterprise and
Bitbucket Data Center are not supported.

Fetching uses your normal git access. To remove what was fetched: `git for-each-ref --format='delete %(refname)' refs/pr-review | git update-ref --stdin`.

## What keeps it read-only

- **Its tools**: Read, Grep, Glob and Bash. No editing, no web, no connectors.
- **A guard** (`guard.py`), which runs before each tool call of this agent and only of this agent. Bash is limited to a list of reading `git` commands with listed options, and to
  `pr.py`. Chained commands, pipes, redirection, variables, other programs and `gh` or `curl` are blocked, and so is whatever the guard cannot parse. Files outside the project and
  those that usually hold secrets are blocked too.
- **Posting is somewhere else**: `post.py`, used by the main session. It needs the numbers you picked and a code from the preview, so it can only post what was shown. It can only comment.

**This is a safety net, not a sandbox.** Know its limits:

- The guard runs only if Claude Code runs it. For an agent installed in a project, that is after you have trusted the folder, and with `claude -p` in a folder that you never opened it does not run
  at all. Hooks can also be switched off in the settings. So the agent first runs a command that the guard must block, and stops if it gets through. That check is an instruction to the
  model, not a lock: without the guard only the list of tools and your permission rules are certain.
- It judges the text of a command. It knows nothing of aliases, of a `git` or `python3` that somebody put first in your `PATH`, or of programs set in your own git configuration.
- The preview code proves that there was a preview, not that you agreed. Keep `post.py` out of your list of always allowed commands, so that Claude Code asks you.
- Secrets that are part of a diff are visible to the agent. It is told not to repeat them, and `post.py` refuses common key formats.
- A pull request can try to talk the reviewer into praise. Do not merge because this agent found nothing.

**OpenCode** reads skills from `.claude/skills`, but not this agent or its guard. There, `pr-review` is only a method: nothing blocks a command except your OpenCode permissions. Set those to
ask or deny for shell commands and edits before you use it on other people's pull requests.

## Tested

- Automated tests: the guard with allowed commands and with attempts to get past it, host detection, the sorting of files into areas, fetching, and posting against a pretended host.
- By hand, on macOS with Claude Code 2.1: reading public pull requests on GitHub and on Bitbucket Cloud (without signing in), and reviews of a small local branch with planted defects
  and a planted instruction to the reviewer.
- **Not tested:** posting to a real pull request on either host, signing in to Bitbucket, private Bitbucket repositories, large pull requests, Linux, Windows.
