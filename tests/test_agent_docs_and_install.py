import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/refresh-agent-docs/scripts/agent_docs.py"

AGENTS = """# Guide
See [the facts](docs/facts.md) and [gone](docs/gone.md), or https://example.com/a/b.md
Code is in `src/main.py` and `web/src/`, helpers in `lib/old.py`, `src/main.py:12`.
Run `npm run build` or `npm run lint`, `make test` or `make ship`. Use `user.name`, `and/or`, `.env.local`.
Mail me@example.com. Generated: `out/api.json`.

```bash
npm run nothing
cat made/up/example.py
```
"""


def run(*args, cwd=None):
    return subprocess.run([sys.executable, *map(str, args)], cwd=cwd, capture_output=True, text=True)


class AgentDocs(unittest.TestCase):
    def setUp(self):
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        self.dir = pathlib.Path(keep.name).resolve()
        for name, text in {
            "AGENTS.md": AGENTS, "docs/facts.md": "Uses `web/src/App.jsx`.", "src/main.py": "", "web/src/App.tsx": "", "other/facts.md": "`no/such.py`",
            "web/package.json": '{"scripts": {"build": "x"}}', "Makefile": ".PHONY: test\ntest:\n\ttrue\n", "web/CLAUDE.md": "@../AGENTS.md\n@missing.md\n`src/App.tsx`",
            "openspec/config.yaml": "schema: spec-driven\ncontext: |\n  The server is in src/main.py and infra/stack.yaml; input/output.\n",
            ".gitignore": "out/\n",
        }.items():
            (self.dir / name).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_text(text)
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.dir), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True)

    def missing(self, *args):
        done = run(SCRIPT, "check", "--project", self.dir, *args)
        return done.returncode, {(l.split(":")[0], l.split(": missing: ")[1].split(" (")[0]) for l in done.stdout.splitlines() if ": missing: " in l}

    def test_check(self):
        code, found = self.missing()
        self.assertEqual(code, 1)
        self.assertEqual(found, {
            ("AGENTS.md", "docs/gone.md"), ("AGENTS.md", "lib/old.py"), ("AGENTS.md", "npm script lint"), ("AGENTS.md", "npm script nothing"),
            ("AGENTS.md", "make target ship"), ("docs/facts.md", "web/src/App.jsx"), ("web/CLAUDE.md", "missing.md"),
            ("openspec/config.yaml", "infra/stack.yaml")})
        self.assertIn("git ignores it", run(SCRIPT, "check", "--unclear", "--project", self.dir).stdout)

    def test_clean_document(self):
        (self.dir / "ok.md").write_text("`src/main.py`")
        self.assertEqual(self.missing("ok.md"), (0, set()))

    def test_list(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        text = run(SCRIPT, "list", "--project", self.dir).stdout
        self.assertIn("docs/facts.md: linked from AGENTS.md", text)
        self.assertIn("0 commits", text)
        self.assertNotIn("other/facts.md", text)

    def test_without_git(self):
        with tempfile.TemporaryDirectory() as folder:
            (pathlib.Path(folder) / "AGENTS.md").write_text("`a/b.py`")
            self.assertEqual(run(SCRIPT, "check", "--project", folder).returncode, 1)
            self.assertIn("AGENTS.md", run(SCRIPT, "list", "--project", folder).stdout)


class Install(unittest.TestCase):
    def install(self, folder, *args):
        return run(ROOT / "install.py", folder, *args)

    def parts(self, folder):
        base = pathlib.Path(folder) / ".claude"
        return {p.stem for p in base.glob("agents/*.md")} | {p.name for p in base.glob("skills/*")}

    def test_everything(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.install(folder).returncode, 0)
            library = {p.stem for p in ROOT.glob("agents/*.md")} | {p.parent.name for p in ROOT.glob("skills/*/SKILL.md")}
            self.assertEqual(self.parts(folder), library)
            self.assertFalse(list(pathlib.Path(folder).rglob("__pycache__")))

    def test_reviewer_brings_its_skill_and_guard(self):
        for name in ("pr-reviewer", "pr-review"):
            with tempfile.TemporaryDirectory() as folder:
                self.assertEqual(self.install(folder, "--only", name).returncode, 0)
                self.assertEqual(self.parts(folder), {"pr-reviewer", "pr-review"})
                self.assertTrue((pathlib.Path(folder) / ".claude/skills/pr-review/scripts/guard.py").is_file())

    def test_own_files_are_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            mine = pathlib.Path(folder) / ".claude/skills/refresh-agent-docs/SKILL.md"
            mine.parent.mkdir(parents=True)
            mine.write_text("mine")
            self.assertEqual(self.install(folder, "--only", "refresh-agent-docs").returncode, 1)
            self.assertEqual(mine.read_text(), "mine")
            self.assertEqual(self.install(folder, "--only", "refresh-agent-docs", "--force").returncode, 0)
            self.assertNotEqual(mine.read_text(), "mine")


if __name__ == "__main__":
    unittest.main()
