import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import install  # noqa: E402

# Plays OpenCode: loads the plugin, sends it tool calls, and prints what came of each.
HOST = """
const plugin = (await import(process.argv[2])).default;
const calls = JSON.parse(process.argv[3]), hooks = {};
const agent = { permissions: [{ action: "shell", resource: "*", effect: "deny" }] };
await plugin.setup({
  location: { directory: process.argv[4] },
  tool: { hook: async (name, run) => { hooks[name] = run; } },
  permission: { hook: async (name, run) => { hooks[name] = run; } },
  agent: { transform: async (run) => run({ get: () => agent, update: (_, change) => change(agent) }) },
});
const out = [];
for (const [index, [who, tool, input, asked]] of calls.entries()) {
  const event = { agent: who, sessionID: "s", id: `c${index}`, tool, input };
  try { await hooks["execute.before"](event); } catch (error) { out.push("blocked: " + error.message); continue; }
  const question = { agent: who, sessionID: "s", action: tool, resources: asked ?? [input.command], source: { id: `c${index}` }, effect: "ask" };
  await hooks.evaluate(question);
  out.push(question.effect);
}
console.log(JSON.stringify({ out, rules: agent.permissions }));
"""


class Files(unittest.TestCase):
    def setUp(self):
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        self.dir = pathlib.Path(keep.name).resolve()

    def install(self, *args):
        done = subprocess.run([sys.executable, str(ROOT / "install.py"), str(self.dir), *args], capture_output=True, text=True)
        return done.returncode

    def test_default_is_claude_only(self):
        self.assertEqual(self.install(), 0)
        self.assertEqual([p.name for p in self.dir.iterdir()], [".claude"])
        for path in (self.dir / ".claude").rglob("*"):
            if path.is_file():
                self.assertEqual(path.read_bytes(), (ROOT / path.relative_to(self.dir / ".claude")).read_bytes())

    def test_every_agent(self):
        self.assertEqual(self.install("--for", "both"), 0)
        self.assertTrue((self.dir / ".claude/agents/pr-reviewer.md").is_file())
        for source in ROOT.glob("agents/*.md"):
            head, body = install.split((self.dir / ".opencode/agents" / source.name).read_text())
            keys = [line.split(":")[0] for line in head.splitlines() if not line.startswith(" ")]
            self.assertEqual(keys, ["description", "mode"] + (["permissions"] if source.stem in install.PERMISSIONS else []))
            wanted = re.findall(r"^  - ([\w-]+)$", source.read_text().split("\nskills:\n")[1].split("\nmodel:")[0], re.M)
            self.assertTrue(wanted)
            for skill in wanted:
                self.assertIn(f"`{skill}`", body.splitlines()[1])
                self.assertTrue((self.dir / ".opencode/skills" / skill / "SKILL.md").is_file())
            self.assertTrue(body.endswith(install.split(source.read_text())[1]))

    def test_skills_explain_their_folder(self):
        self.install("--for", "opencode")
        for path in self.dir.glob(".opencode/skills/*/SKILL.md"):
            text = path.read_text()
            if "${CLAUDE_SKILL_DIR}" in text:
                self.assertIn("stands for its base directory", text)
                self.assertTrue(text.startswith("---\nname: "))

    def test_reviewer_is_closed_by_default(self):
        rules = install.PERMISSIONS["pr-reviewer"]
        self.assertEqual(rules[0], ("*", "*", "deny"))
        self.assertEqual([r for r in rules if r[0] == "shell"], [("shell", "*", "deny"), ("shell", "git status --guard-check", "allow")])

    def test_own_files_are_kept(self):
        mine = self.dir / ".opencode/plugins/pr-reviewer-guard.js"
        mine.parent.mkdir(parents=True)
        mine.write_text("mine")
        self.assertEqual(self.install("--for", "opencode", "--only", "pr-reviewer"), 1)
        self.assertEqual(mine.read_text(), "mine")


@unittest.skipUnless(shutil.which("node"), "needs node")
class Plugin(unittest.TestCase):
    def play(self, calls, change=None):
        with tempfile.TemporaryDirectory() as folder:
            folder = pathlib.Path(folder).resolve()
            subprocess.run([sys.executable, str(ROOT / "install.py"), str(folder), "--for", "opencode", "--only", "pr-reviewer"], check=True, capture_output=True)
            (folder / "host.mjs").write_text(HOST)
            (folder / "package.json").write_text('{"type": "module"}')
            if change:
                change(folder / ".opencode/skills/pr-review/scripts/guard.py")
            done = subprocess.run(["node", str(folder / "host.mjs"), str(folder / ".opencode/plugins/pr-reviewer-guard.js"), json.dumps(calls), str(folder)],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            data = json.loads(done.stdout)
            return data["out"], data["rules"]

    def test_reviewer(self):
        log = {"command": "git log -1"}
        out, rules = self.play([
            ["pr-reviewer", "shell", {"command": "git status --guard-check"}], ["pr-reviewer", "shell", {"command": "git push"}],
            ["pr-reviewer", "shell", {**log, "workdir": "/tmp"}], ["pr-reviewer", "edit", {"path": "x"}], ["pr-reviewer", "skill", {"id": "adr"}],
            ["pr-reviewer", "constructor", {}], ["pr-reviewer", "read", {"path": "/etc/passwd"}], ["pr-reviewer", "grep", {"pattern": "x", "include": ".env*"}],
            ["pr-reviewer", "shell", log], ["pr-reviewer", "shell", log, ["git log -1", "rm x"]], ["build", "shell", {"command": "git push"}]])
        self.assertTrue(all(o.startswith("blocked: pr-reviewer guard") for o in out[:8]), out)
        self.assertIn("the guard is running", out[0])
        self.assertEqual(out[8:], ["allow", "deny", "ask"])
        self.assertEqual(rules[-1]["effect"], "ask")

    def test_broken_guard_opens_nothing(self):
        for change in (pathlib.Path.unlink, lambda p: p.write_text("raise SystemExit(1)"), lambda p: p.write_text("def")):
            out, rules = self.play([["pr-reviewer", "shell", {"command": "git log -1"}]], change)
            self.assertTrue(out[0].startswith("blocked"), out)
            self.assertEqual([r["effect"] for r in rules], ["deny"])


if __name__ == "__main__":
    unittest.main()
