# CI/CD checklist

Pipelines, build files, containers and infrastructure code. Read the whole file on the new side and not just the changed lines, since triggers, conditions and shared
blocks act from afar. Settings on the host (variables, protected branches, approvals) cannot be seen from here: name what you assumed about them.

**Who can start this, and with what**
- Write down for each trigger: who can cause it, which code runs, with which secrets and rights, and what it can reach.
- Can code from a fork or an unreviewed branch run with secrets or write access? On GitHub, look closely at `pull_request_target` and `workflow_run` together with a checkout of the head.
- Is a title, branch name or comment put straight into a script? It must go through an environment variable, in quotes.
- Are the rights of the job's token as small as the job needs? Are short-lived credentials possible instead of stored ones?

**Does it still protect**
- Is there now a way to production that skips tests, review or approval?
- Is a failure hidden: an ignored exit code, "continue on error", a pipe without `pipefail`, a test filter that matches nothing?
- Were tests, scans or limits switched off or lowered? Is the reason given?

**Does it reach the right place**
- Follow each branch and tag to the account, region, project and settings it ends up in. Look for copied blocks where one name was not changed.
- Can two releases run at once and overtake each other?
- If it stops halfway, what is live? How does one go back?

**Can it be repeated**
- Are actions, images and tools fixed to a version, and outside actions to a commit? Is anything downloaded and run unchecked?
- Does it install from the lock file?
- Do the paths, scripts and targets it names exist in this branch? Does each job get the files it needs from earlier ones?
- Does a cache key change with what it depends on? Can an untrusted run fill a cache that a trusted one uses?

**Secrets**
- Are they printed, put on a command line, left in an image layer, in an artifact, or in infrastructure state?

**Infrastructure**
- Would this replace or delete something that holds data? A changed name often means a new resource.
- Does it open something to the internet, or grant `*`?
- Does the container run as root, or copy the whole folder including `.env` and `.git`?
- What will it cost when it runs at full size, or never stops?
