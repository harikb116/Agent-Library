import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/pr-review/scripts"
sys.path.insert(0, str(SCRIPTS))
import post  # noqa: E402
import pr  # noqa: E402


def guard(tool, cwd=ROOT, **given):
    call = json.dumps({"tool_name": tool, "tool_input": given, "cwd": str(cwd)})
    return raw_guard(call, cwd)


def raw_guard(text, cwd=ROOT):
    return subprocess.run([sys.executable, str(SCRIPTS / "guard.py")], input=text, capture_output=True, text=True,
                          env={**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)}).returncode


class Guard(unittest.TestCase):
    def test_reading_is_allowed(self):
        for command in (
            "git diff refs/pr-review/12/base...refs/pr-review/12/head -- src/a.py",
            "git --no-pager diff --stat main...HEAD",
            "git diff -U80 main...HEAD -- 'src/**/*.py'",
            "git log --oneline -5 main..HEAD",
            "git log --format='%h %an; rm -rf $(x)' -n 3",
            "git show origin/main:AGENTS.md",
            "git show HEAD~1:config/.env.example",
            "git grep -nE 'foo|bar\\(' HEAD -- src",
            'git grep -n "two words" HEAD',
            "git blame -L 10,20 src/a.py",
            "git status --short",
            "git rev-parse --abbrev-ref origin/HEAD",
            "git merge-base main HEAD",
            f"python3 {SCRIPTS}/pr.py info 12",
            f"python3 {SCRIPTS}/pr.py files --range main...HEAD",
        ):
            self.assertEqual(guard("Bash", command=command), 0, command)

    def test_everything_else_is_blocked(self):
        pr_py = f"python3 {SCRIPTS}/pr.py"
        for command in (
            "git status --guard-check",  # the agent uses this one to find out whether the guard runs
            "", " ", "git", "git --version", "ls", "cat README.md",
            # writing with git
            "git push", "git commit -m x", "git checkout main", "git fetch origin", "git branch -D x", "git tag x", "git stash", "git config x y",
            "git -C /tmp push", "git -C . status", "git --git-dir=/tmp/x log", "git -c alias.diff='!rm x' diff", "git -c core.pager=x log",
            "git --no-pager push", "git --no-pager -C x log", "git remote add x y", "git update-ref -d refs/heads/main", "git reflog expire --all",
            # options that write or run something, also shortened
            "git diff --output=x", "git diff --output x", "git diff --outp=x", "git log --output=x", "git diff --ext-diff", "git diff --ext-d",
            "git grep -O x", "git grep -Orm x", "git grep -nOrm x", "git grep --open-files-in-pager=rm x", "git grep --open=rm x",
            "git show --textconv HEAD:x", "git cat-file --filters HEAD:x", "git diff --no-index a b", "git grep --no-index x /",
            "git blame --contents /etc/passwd README.md", "git grep -f /etc/passwd",
            # files outside, secrets
            "git diff /dev/null /etc/passwd", "git diff ../x ../y", "git diff -- ~/.netrc x", "git show HEAD:.env", "git show HEAD:a/.env.production",
            "git show HEAD:keys/server.pem",
            # other programs and ways to reach them
            "rm -rf x", "/bin/rm x", "/usr/bin/git push", "./git status", "env git push", "FOO=1 git push", "GIT_EXTERNAL_DIFF=x git diff", "sudo git log",
            "sh -c 'git push'", "bash -c 'rm x'", "zsh -c x", "eval 'git push'", "command git push", "exec rm x", "xargs rm", "nohup git push",
            "find . -delete", "python3 -c 'print(1)'", "python3 x.py info", "python3 -m http.server", "python -c x", "\\git push", "g'i't-x log",
            "gh pr merge 1", "gh api -X POST repos/a/b/issues", "gh api repos/a/b", "gh pr review --approve",
            "curl -X POST https://example.com", "curl https://example.com", "wget x",
            # chaining, substitution, redirection
            "git log; rm x", "git log && git push", "git log || git push", "git log | sh", "git log & rm x", "git log\nrm x", "git log\r\nrm x",
            "git log > x", "git log >> x", "git log < x", "git log 2>&1", "git log $(rm x)", "git log `rm x`", 'git log "$(rm x)"', 'git log "`rm x`"',
            "git log $HOME", 'git log "$HOME"', "git log <(rm x)", "(git push)", "{ git push; }", "git log {a,b}", "git log *", "git log \\; rm",
            "git log 'x", 'git log "x', "git log # x", "!git push", "git log 'a'; rm 'b'", "git\u00a0push", "git log\x00rm",
            # the scripts
            f"{pr_py} approve 1", f"{pr_py}", f"python3 {SCRIPTS}/post.py 1 --findings x --pick 1", f"python3 -i {SCRIPTS}/pr.py info 1",
            f"python3 {SCRIPTS}/../scripts/post.py 1", f"python3 {SCRIPTS}/guard.py info", "python3 pr.py info 1", f"{pr_py} info 1; rm x",
            f"python3 /tmp{SCRIPTS}/pr.py info 1",
        ):
            self.assertEqual(guard("Bash", command=command), 2, repr(command))

    def test_other_tools(self):
        for tool, given in (("Write", {"file_path": "x"}), ("Edit", {"file_path": "x"}), ("WebFetch", {"url": "x"}), ("Agent", {}), ("Skill", {}),
                            ("mcp__github__create_review", {}), ("NotebookEdit", {})):
            self.assertEqual(guard(tool, **given), 2, tool)

    def test_files(self):
        self.assertEqual(guard("Read", file_path=str(ROOT / "README.md")), 0)
        self.assertEqual(guard("Read", file_path=str(SCRIPTS.parent / "references/web.md"), cwd=tempfile.gettempdir()), 0)
        self.assertEqual(guard("Grep", pattern="x"), 0)
        self.assertEqual(guard("Glob", pattern="**/*.py"), 0)
        for path in ("/etc/passwd", "~/.ssh/config", str(ROOT / "../x"), str(ROOT / ".env"), str(ROOT / "a/.env.local"), str(ROOT / ".git/config"), "x.pem"):
            self.assertEqual(guard("Read", file_path=path), 2, path)
        self.assertEqual(guard("Grep", pattern="x", path="/etc"), 2)
        self.assertEqual(guard("Grep", pattern="x", glob="**/.env*"), 2)
        self.assertEqual(guard("Glob", pattern="/etc/*"), 2)
        self.assertEqual(guard("Glob", pattern="../*"), 2)

    def test_link_out_of_the_project(self):
        with tempfile.TemporaryDirectory() as folder:
            os.symlink("/etc/passwd", pathlib.Path(folder) / "notes.txt")
            self.assertEqual(guard("Read", file_path=f"{folder}/notes.txt", cwd=folder), 2)

    def test_unreadable_calls_are_blocked(self):
        for text in ("", "x", "[]", "null", "{}", '{"tool_name":"Bash"}', '{"tool_name":"Bash","tool_input":{}}', '{"tool_name":"Bash","tool_input":{"command":5}}',
                     '{"tool_name":"Read","tool_input":{"file_path":null}}'):
            self.assertEqual(raw_guard(text), 2, text)


class Launcher(unittest.TestCase):
    """The shell line in the agent file must block when the guard is missing or broken."""
    def run_hook(self, home, project, command):
        text = (ROOT / "agents/pr-reviewer.md").read_text()
        line = next(l for l in text.splitlines() if l.strip().startswith("command: '"))
        hook = line.strip()[len("command: '"):-1].replace("''", "'")
        call = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(ROOT)})
        return subprocess.run(["sh", "-c", hook], input=call, capture_output=True, text=True,
                              env={**os.environ, "HOME": str(home), "CLAUDE_PROJECT_DIR": str(project)}).returncode

    def test_launcher(self):
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            self.assertEqual(self.run_hook(one, two, "git status"), 2, "missing")
            for place in (two, one):  # project, then home
                target = pathlib.Path(place) / ".claude/skills/pr-review/scripts"
                target.mkdir(parents=True)
                (target / "guard.py").write_bytes((SCRIPTS / "guard.py").read_bytes())
                self.assertEqual(self.run_hook(one, two, "git status"), 0)
                self.assertEqual(self.run_hook(one, two, "git push"), 2)
            (target / "guard.py").write_text("raise SystemExit(1)")
            self.assertEqual(self.run_hook(one, two, "git status"), 2, "broken")


class Hosts(unittest.TestCase):
    def test_remotes(self):
        for url, expected in {
            "git@github.com:o/r.git": ("github", "o/r"), "https://github.com/o/r": ("github", "o/r"), "https://github.com/o/r.git/": ("github", "o/r"),
            "https://user:secret@github.com/o/r.git": ("github", "o/r"), "ssh://git@github.com/o/r.git": ("github", "o/r"),
            "ssh://git@ssh.github.com:443/o/r.git": ("github", "o/r"), "git@github.com:o/r.name.git": ("github", "o/r.name"),
            "git@bitbucket.org:w/r.git": ("bitbucket", "w/r"), "https://me@bitbucket.org/w/r.git": ("bitbucket", "w/r"),
            "ssh://git@bitbucket.org/w/r.git": ("bitbucket", "w/r"), "https://BitBucket.org/w/r": ("bitbucket", "w/r"),
            "https://gitlab.com/o/r.git": (None, None), "https://github.com.example.org/o/r": (None, None), "https://example.org/github.com/o/r": (None, None),
            "git@work:o/r.git": (None, None), "/srv/git/r.git": (None, None), "file:///srv/r.git": (None, None), "https://github.com/o": (None, None),
            "https://github.com/../r": (None, None), "": (None, None),
        }.items():
            self.assertEqual(pr.parse_remote(url), expected, url)

    def test_secrets_are_hidden(self):
        with mock.patch.dict(os.environ, {"BITBUCKET_TOKEN": "tok-123"}):
            self.assertEqual(pr.hide("x tok-123 https://u:p@host/y"), "x *** https://host/y")


class Scratch(unittest.TestCase):
    def setUp(self):
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        self.dir = pathlib.Path(keep.name).resolve()
        self.git("init", "-q", "-b", "main")
        self.write({"README.md": "x", "web/package.json": '{"dependencies": {"react": "^19", "react-dom": "^19"}}',
                    "app/package.json": '{"dependencies": {"react": "^19", "react-native": "1"}}', "api/requirements.txt": "flask"})
        self.commit()
        self.git("switch", "-q", "-c", "work")
        self.write({"README.md": "y", "web/src/a.js": "1", "web/src/b.tsx": "1", "app/src/c.tsx": "1", "api/d.py": "1", "Dockerfile": "FROM x",
                    ".github/workflows/ci.yml": "on: push", "odd name é.py": "1"})
        self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.dir), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True,
                              capture_output=True, text=True).stdout

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def write(self, files):
        for name, text in files.items():
            (self.dir / name).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / name).write_text(text)

    def script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "pr.py"), *args], cwd=self.dir, capture_output=True, text=True)

    def test_areas(self):
        data = json.loads(self.script("files", "--range", "main...work").stdout)
        self.assertEqual({f["path"]: f["areas"] for f in data["files"]}, {
            "README.md": [], "web/src/a.js": ["web"], "web/src/b.tsx": ["web"], "app/src/c.tsx": ["mobile"], "api/d.py": ["backend"],
            "Dockerfile": ["cicd"], ".github/workflows/ci.yml": ["cicd"], "odd name é.py": ["backend"]})

    def test_bad_input(self):
        for args in (("files", "--range", "main"), ("files", "--range=--output=x...y"), ("files", "--range", "main...nope"), ("files",), ("info", "x"),
                     ("info", "1", "--repo", "github:o/../x"), ("info", "1")):
            self.assertNotEqual(self.script(*args).returncode, 0, args)
        self.assertEqual(json.loads(self.script("host").stdout)["host"], "local")

    def test_fetch_leaves_the_work_alone(self):
        origin = self.dir / "origin.git"
        self.git("clone", "-q", "--bare", str(self.dir), str(origin))
        sha = self.git("rev-parse", "work").strip()
        self.git("-C", str(origin), "update-ref", "refs/pull/7/head", sha)
        self.git("remote", "add", "origin", str(origin))
        before = self.git("status", "--porcelain", "--branch"), self.git("for-each-ref", "refs/heads")
        info = {"base": {"branch": "main"}, "head": {"branch": "work", "sha": sha, "repo": "o/r"}}
        here = os.getcwd()
        os.chdir(self.dir)
        try:
            for host in ("github", "bitbucket"):
                with mock.patch.object(pr, "pull_request", return_value=info):
                    got = pr.fetch(mock.Mock(remote="origin", number=7), host, "o/r")
                self.assertEqual(got, {"range": "refs/pr-review/7/base...refs/pr-review/7/head", "head": sha})
        finally:
            os.chdir(here)
        self.assertEqual(before, (self.git("status", "--porcelain", "--branch"), self.git("for-each-ref", "refs/heads")))


PATCH = "@@ -1,3 +1,4 @@\n a\n-b\n+c\n+d\n e\n\\ No newline at end of file"
FINDINGS = [{"n": 1, "severity": "blocking", "path": "a.py", "line": 2, "comment": "One"},
            {"n": 2, "severity": "should-fix", "path": "a.py", "line": 90, "comment": "Two"},
            {"n": 3, "severity": "consider", "path": None, "line": None, "comment": "Three"}]


class Post(unittest.TestCase):
    """Against a pretended host: nothing here reaches a network."""
    def setUp(self):
        keep = tempfile.TemporaryDirectory()
        self.addCleanup(keep.cleanup)
        self.file = pathlib.Path(keep.name) / "f.json"
        self.state, self.sha, self.sent, self.there = "open", "abc", [], []

    def call(self, *args, host="github", findings=FINDINGS):
        self.file.write_text(json.dumps(findings))

        def api(_host, path, body=None):
            if body is not None:
                self.sent.append((path, body))
            return {}

        def pages(_host, path, _key=None):
            return [{"new": {"path": "a.py"}}] if "diffstat" in path else [{"filename": "a.py", "patch": PATCH}]
        out = io.StringIO()
        info = {"state": self.state, "title": "T", "url": "u", "head": {"sha": self.sha}}
        with mock.patch.object(pr, "api", api), mock.patch.object(pr, "pages", pages), mock.patch.object(pr, "discussion", lambda *_: self.there), \
                mock.patch.object(pr, "pull_request", lambda *_: info), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                mock.patch.object(sys, "argv", ["post.py", "5", "--findings", str(self.file), "--repo", f"{host}:o/r", *args]):
            try:
                post.main()
                code = 0
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue()

    def confirm(self, pick, **more):
        code, text = self.call("--pick", pick, **more)
        self.assertEqual((code, self.sent), (0, []))
        return text.rsplit(" ", 1)[1].strip()

    def test_lines(self):
        self.assertEqual(post.lines_in(PATCH), {1, 2, 3, 4})

    def test_needs_a_pick_and_the_code(self):
        for args in ((), ("--pick", "all"), ("--pick", ""), ("--pick", "9"), ("--pick", "1", "--confirm", "x"), ("--pi", "1")):
            self.assertTrue(self.call(*args)[0], args)
        self.assertEqual(self.sent, [])

    def test_github(self):
        code = self.confirm("1,2")
        self.assertFalse(self.call("--pick", "1,2", "--confirm", code)[0])
        (path, body), = self.sent
        self.assertEqual(path, "repos/o/r/pulls/5/reviews")
        self.assertEqual(body["event"], "COMMENT")
        self.assertEqual(body["comments"], [{"path": "a.py", "line": 2, "side": "RIGHT", "body": "**Blocking:** One"}])
        self.assertIn("a.py:90", body["body"])

    def test_bitbucket(self):
        code = self.confirm("1,3", host="bitbucket")
        self.assertFalse(self.call("--pick", "1,3", "--confirm", code, host="bitbucket")[0])
        self.assertEqual(self.sent, [
            ("repositories/o/r/pullrequests/5/comments", {"content": {"raw": "**Blocking:** One"}, "inline": {"path": "a.py", "to": 2}}),
            ("repositories/o/r/pullrequests/5/comments", {"content": {"raw": "**Consider:** Three"}})])

    def test_code_is_for_what_was_shown(self):
        code = self.confirm("1")
        other = [{**FINDINGS[0], "comment": "Changed"}]
        self.assertTrue(self.call("--pick", "1,3", "--confirm", code)[0])
        self.assertTrue(self.call("--pick", "1", "--confirm", code, findings=other)[0])
        self.sha = "def"
        self.assertTrue(self.call("--pick", "1", "--confirm", code)[0])
        self.assertEqual(self.sent, [])

    def test_refusals(self):
        self.there = [{"path": "a.py", "text": "**Blocking:** One"}]
        self.assertIn("Nothing to post", self.call("--pick", "1")[1])
        self.there, self.state = [], "merged"
        self.assertTrue(self.call("--pick", "1")[0])
        self.state = "open"
        self.assertTrue(self.call("--pick", "1", findings=[{**FINDINGS[0], "comment": "key AKIA" + "A" * 16}])[0])


class BitbucketCalls(unittest.TestCase):
    def test_token_stays_with_bitbucket(self):
        with self.assertRaises(pr.Problem):
            pr.api("bitbucket", "https://example.com/2.0/x")
        reading = pr.urllib.request.Request(pr.BITBUCKET + "x", headers={"Authorization": "Bearer t"})
        writing = pr.urllib.request.Request(pr.BITBUCKET + "x", data=b"{}")

        def follow(request, address):
            return pr.StayThere().redirect_request(request, None, 302, "", {}, address)
        self.assertEqual(follow(reading, pr.BITBUCKET + "y").full_url, pr.BITBUCKET + "y")
        for address in ("https://example.com/2.0/", "https://api.bitbucket.org.example.com/2.0/", "http://api.bitbucket.org/2.0/y"):
            self.assertIsNone(follow(reading, address), address)
        self.assertIsNone(follow(writing, pr.BITBUCKET + "y"))

    def test_sign_in(self):
        empty = {k: "" for k in ("BITBUCKET_TOKEN", "BITBUCKET_EMAIL", "BITBUCKET_API_TOKEN")}
        for given, expected in (({}, None), ({"BITBUCKET_TOKEN": "t"}, "Bearer t"), ({"BITBUCKET_EMAIL": "a"}, None),
                                ({"BITBUCKET_EMAIL": "a", "BITBUCKET_API_TOKEN": "b"}, "Basic YTpi")):
            with mock.patch.dict(os.environ, {**empty, **given}):
                self.assertEqual(pr.bitbucket_sign_in(), expected)


if __name__ == "__main__":
    unittest.main()
