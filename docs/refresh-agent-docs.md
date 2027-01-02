# refresh-agent-docs

`AGENTS.md`, `CLAUDE.md` and similar documents go stale quietly, and agents keep believing them. This skill compares them with the repository.

Say, for example, "Check whether our agent docs are still right", "Update CLAUDE.md after the move to Vite", or `/refresh-agent-docs`.

1. It finds the documents: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, Copilot, Cursor and Cline rules, `openspec/config.yaml`, in every folder, and the Markdown files they link to.
2. A script lists paths, links, imports, `npm` scripts and `make` targets that do not exist. The agent checks the other claims against manifests, code and CI.
3. You get a table: where, what it says, what the repository says, and the proposed change. Rules that the code does not follow come as questions.
4. It edits only what you agree to.

The script works alone too, for example in CI. It changes nothing and exits with 1 if something is missing:

```bash
python3 .claude/skills/refresh-agent-docs/scripts/agent_docs.py check
```

Its results are candidates. A document may name a file that a build creates or that belongs to another system. `--unclear` shows what it was not sure about.
