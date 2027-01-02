#!/usr/bin/env python3
"""Post the findings that the user picked as comments on a pull request. The only script here that writes to the host.

    post.py NUMBER --findings FILE --pick 1,3                  shows the comments and a code; posts nothing
    post.py NUMBER --findings FILE --pick 1,3 --confirm CODE   posts exactly what was shown

FILE holds the reviewer's JSON list: [{"n": 1, "severity": "blocking", "path": "src/a.py", "line": 12, "comment": "..."}]
A finding without a path, or on a line the pull request does not touch, becomes a general comment that names the place.

It can only comment: no approving, requesting changes, merging or resolving. The code changes when the pick, the text or the
pull request changes, so nothing is posted that was not shown. It proves that a preview was made, not that a person agreed.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

sys.dont_write_bytecode = True
import pr  # noqa: E402

LEVELS = {"blocking": "Blocking", "should-fix": "Should fix", "consider": "Consider"}
KEYS = re.compile(r"gh[pousr]_\w{20,}|github_pat_\w{20,}|\b(AKIA|ASIA)[A-Z0-9]{16}\b|AT[A-Z]{2}T3xFf\S{20,}|xox[abprs]-\S{10,}"
                  r"|\bsk-[\w-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")


def load(path, picks):
    try:
        entries = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        found = {}
        for entry in entries:
            if type(entry["n"]) is not int or entry["n"] in found:
                raise ValueError(f"finding number {entry['n']} is not a number or comes twice")
            found[entry["n"]] = entry
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"{path} is not a list of findings: {error}")
    chosen = []
    for n in picks:
        entry = found.get(n)
        if not entry:
            sys.exit(f"there is no finding {n}")
        line, text = entry.get("line"), entry.get("comment")
        if entry.get("severity") not in LEVELS or not isinstance(text, str) or not text.strip():
            sys.exit(f"finding {n} needs a comment and a severity: {', '.join(LEVELS)}")
        if line is not None and (type(line) is not int or line < 1):
            sys.exit(f"finding {n}: line must be a number")
        if pr.hide(text) != text or KEYS.search(text):
            sys.exit(f"finding {n} seems to contain a key or password. Describe where it is instead of quoting it.")
        chosen.append({"n": n, "path": entry.get("path"), "line": line, "text": f"**{LEVELS[entry['severity']]}:** {text.strip()}"})
    return chosen


def lines_in(patch):
    """Line numbers on the new side that a diff shows, which are those a comment can be attached to."""
    found, line = set(), None
    for row in patch.splitlines():
        start = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", row)
        if start:
            line = int(start.group(1))
        elif line is not None and row[:1] in ("+", " ", ""):
            found.add(line)
            line += 1
    return found


def touched(host, name, number):
    """{path: lines that can take a comment}, or None where the host accepts any line."""
    if host == "bitbucket":
        return {(f.get("new") or {}).get("path"): None for f in pr.pages(host, f"repositories/{name}/pullrequests/{number}/diffstat")}
    return {f["filename"]: lines_in(f.get("patch") or "") for f in pr.pages(host, f"repos/{name}/pulls/{number}/files")}


def place(comment, files):
    """Attach the comment to its line if possible, otherwise say the place in the text."""
    path, line = comment["path"], comment["line"]
    if path and line and path in files and (files[path] is None or line in files[path]):
        return comment
    text = comment["text"]
    if path:
        text = f"`{path}{f':{line}' if line else ''}`\n\n{text}"
    return {**comment, "path": None, "line": None, "text": text}


def send(host, name, number, sha, comments):
    """Returns the numbers that were posted. On GitHub all go in one review, so it is all or nothing."""
    if host == "github":
        inline = [{"path": c["path"], "line": c["line"], "side": "RIGHT", "body": c["text"]} for c in comments if c["path"]]
        general = "\n\n---\n\n".join(c["text"] for c in comments if not c["path"])
        body = {"commit_id": sha, "event": "COMMENT", "comments": inline}
        if general:
            body["body"] = general
        pr.api(host, f"repos/{name}/pulls/{number}/reviews", body)
        return [c["n"] for c in comments]
    done = []
    for c in comments:
        body = {"content": {"raw": c["text"]}}
        if c["path"]:
            body["inline"] = {"path": c["path"], "to": c["line"]}
        try:
            pr.api(host, f"repositories/{name}/pullrequests/{number}/comments", body)
        except pr.Problem as problem:
            print(f"Finding {c['n']} was not posted. {problem}")
            break
        done.append(c["n"])
    return done


def picks(text):
    if not re.fullmatch(r"\d+(,\d+)*", text):
        raise argparse.ArgumentTypeError("give the numbers the user picked, such as 1,3")
    return sorted({int(n) for n in text.split(",")})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    ap.add_argument("number", type=pr.positive)
    ap.add_argument("--findings", required=True, metavar="FILE")
    ap.add_argument("--pick", required=True, type=picks, metavar="1,3")
    ap.add_argument("--confirm", metavar="CODE")
    pr.options(ap)
    args = ap.parse_args()
    chosen = load(args.findings, args.pick)
    host, name = pr.need_host(args)
    try:
        post(args, host, name, chosen)
    except pr.Problem as problem:
        sys.exit(str(problem))


def post(args, host, name, chosen):
    info = pr.pull_request(host, name, args.number)
    if info["state"] != "open":
        sys.exit(f"The pull request is {info['state']}.")
    files = touched(host, name, args.number)
    there = [(c["path"], c["text"]) for c in pr.discussion(host, name, args.number)]
    comments = []
    for c in (place(c, files) for c in chosen):
        if any(path == c["path"] and c["text"] in text for path, text in there):
            print(f"Finding {c['n']} is already there and is left out.")
        else:
            comments.append(c)
    if not comments:
        print("Nothing to post.")
        return
    sha = info["head"]["sha"]
    code = hashlib.sha256(json.dumps([host, name, args.number, sha, comments]).encode()).hexdigest()[:10]
    if args.confirm and args.confirm != code:
        sys.exit("This is not what was shown: the pick, the text or the pull request has changed. Show it to the user again without --confirm.")
    if args.confirm:
        done = send(host, name, args.number, sha, comments)
        print(f"Posted {len(done)} of {len(comments)}: {', '.join(map(str, done)) or 'none'}. {info['url']}")
        sys.exit(len(done) != len(comments))
    print(f"{len(comments)} comments for {host}:{name} #{args.number}, {info['title']!r}. Nothing is posted yet.\n")
    for c in comments:
        print(f"--- {c['n']}: {c['path'] + ':' + str(c['line']) if c['path'] else 'general comment'}\n{c['text']}\n")
    print(f"After the user has agreed to these comments, run it again with --confirm {code}")


if __name__ == "__main__":
    main()
