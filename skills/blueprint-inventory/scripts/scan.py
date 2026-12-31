#!/usr/bin/env python3
"""List things in a codebase that a blueprint must account for, by pattern matching.

    python3 scan.py <source> [--out scan.json]

A safety net, deliberately simple: it over-reports, and it misses unfamiliar frameworks.
Secret files (.env and similar) are never opened. Standard library only.
"""
import argparse
import collections
import json
import os
import pathlib
import re
import subprocess

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", "out",
             ".next", ".nuxt", ".svelte-kit", "target", "vendor", "Pods", "DerivedData", "coverage",
             ".pytest_cache", ".mypy_cache", ".ruff_cache", ".idea", ".vscode", ".gradle", ".dart_tool",
             ".claude", ".agents", "blueprint", "site-packages", ".terraform", ".turbo", ".cache", "graphify-out"}
CODE = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".html", ".htm", ".rb",
        ".erb", ".php", ".go", ".rs", ".java", ".kt", ".swift", ".dart", ".cs", ".cshtml", ".razor",
        ".ex", ".exs", ".heex", ".sql", ".prisma", ".graphql", ".proto", ".hbs", ".ejs", ".jinja", ".j2",
        ".astro"}
SECRET_FILE = re.compile(r"^\.env(\..+)?$|\.(pem|key|p12|pfx|keystore)$|^(credentials|secrets?)\.", re.I)
SAFE_ENV = re.compile(r"\.(example|sample|template|dist)$", re.I)
TEST_FILE = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|cypress)/|(^|/)test_[^/]*$|[._-](test|spec)\.\w+$")
LOCAL_HOST = re.compile(r"https?://(localhost|127\.|0\.0\.0\.0|www\.w3\.org|schemas?\.|json-schema|example\.)")

R = re.compile
PATTERNS = [
    ("route", R(r"@\w+\.(get|post|put|patch|delete|route|websocket|api_route|head|options)\(\s*[\"'r]")),
    ("route", R(r"\b(app|router|server|fastify|api|route|r|e|mux)\.(get|post|put|patch|delete|all|ws)\(\s*[\"'`]/", re.I)),
    ("route", R(r"@(Get|Post|Put|Patch|Delete|Request)(Mapping)?\(")),
    ("route", R(r"\bexport\s+(async\s+)?(function|const)\s+(GET|POST|PUT|PATCH|DELETE)\b")),
    ("route", R(r"^\s*(re_)?path\(\s*r?[\"']")),
    ("route", R(r"\bHandleFunc\(")),
    ("route", R(r"^\s*(get|post|put|patch|delete|resources?)\s+[\"':]\S+")),
    ("route", R(r"<Route\b[^>]*\bpath=")),
    ("entity", R(r"\bCREATE\s+TABLE\b", re.I)),
    ("entity", R(r"^\s*class\s+\w+\(.*\b(Base|Model|SQLModel|Document|DeclarativeBase)\b.*\)\s*:")),
    ("entity", R(r"^\s*model\s+\w+\s*\{")),
    ("entity", R(r"\b(pgTable|mysqlTable|sqliteTable|create_table|createTable)\(")),
    ("entity", R(r"\bnew\s+(mongoose\.)?Schema\(|@Entity\b|\b(get_or_create_collection|create_collection)\(")),
    ("config", R(r"\b(os\.environ|os\.getenv|getenv|process\.env|import\.meta\.env|Deno\.env|ENV\[|st\.secrets)")),
    ("config", R(r"\b\w+\(\s*[\"'][A-Z][A-Z0-9]*_[A-Z0-9_]+[\"']")),
    ("control", R(r"<(form|button|dialog|input|select|textarea|details|summary)\b", re.I)),
    ("control", R(r"\bcreateElement\(\s*[\"'](form|button|dialog|input|select|textarea)[\"']")),
    ("control", R(r"\bon(Click|Submit|Change|KeyDown|Drop|Blur|Press)\s*=")),
    ("control", R(r"\.addEventListener\(|\.on(click|submit|change|input|keydown|drop|close)\s*=")),
    ("control", R(r"\b(st|\w*sidebar|\w*col\w*)\.(button|download_button|form|form_submit_button|text_input|"
                  r"text_area|number_input|selectbox|multiselect|radio|checkbox|toggle|slider|file_uploader|"
                  r"camera_input|date_input|chat_input|data_editor|tabs|expander|popover|dialog)\(")),
    ("message", R(r"\b(alert|confirm|prompt|toast(\.\w+)?|notify|showToast|enqueueSnackbar)\(\s*[^)\s]")),
    ("message", R(r"\bst\.(error|warning|success|info|toast|spinner|caption)\(")),
    ("error", R(r"\braise\s+\w*(Exception|Error|Exit|Http404)\b|\bthrow\s+(new\s+)?\w*(Error|Exception)\b|\babort\(")),
    ("error", R(r"\.status\(\s*[45]\d\d\s*\)|\bstatus(_code)?\s*[:=]\s*[45]\d\d\b")),
    ("limit", R(r"\b(min_length|max_length|maxlength|minlength|maxLength|minLength|pattern|ge|le|gt|lt)\s*=\s*[^=\s]")),
    ("limit", R(r"\bz\.\w+\(.*\.(min|max|regex|email|length)\(|\bCHECK\s*\(")),
    ("limit", R(r"^\s*(export\s+)?(const\s+|static\s+|final\s+)*_?[A-Z][A-Z0-9_]{2,}\b[^=(]*=\s*[\d\"'\[{(]")),
    ("job", R(r"\b(Thread|Timer|setInterval|setTimeout|BackgroundTasks|add_task|create_task|cron\w*|Queue|Worker)\(")),
    ("job", R(r"@(shared_task|Scheduled|Cron|celery|\w+\.task)\b")),
    ("integration", R(r"https?://[\w.-]+\.\w{2,}")),
    ("storage", R(r"\b(localStorage|sessionStorage|indexedDB|set_cookie|setCookie|AsyncStorage|UserDefaults)\b")),
    ("security", R(r"\b(CORSMiddleware|cors\(|helmet\(|Content-Security-Policy|csrf\w*|rate_?limit\w*)", re.I)),
]
TEST = R(r"^\s*(async\s+)?def\s+test_\w+|\b(it|test)(\.\w+)?\(\s*[\"'`]|\bfunc\s+[Tt]est\w+")
FILE_ROUTE = R(r"(^|/)(app/(.*/)?(page|route|layout)\.(t|j)sx?|pages/.+\.((t|j)sx?|vue)|routes/.+\.(svelte|tsx|jsx))$")


def files(root, bundle=None):
    """Source files. A blueprint inside the source must not be read as part of the app."""
    bundle = pathlib.Path(bundle).resolve() if bundle else None
    if bundle and root not in bundle.parents:         # only a bundle inside the source matters
        bundle = None
    try:
        listed = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z", "."],
                                capture_output=True, check=True).stdout.decode().split("\0")
        rels = [r for r in listed if r]
    except (subprocess.CalledProcessError, FileNotFoundError):
        rels = []
    if not rels:
        for folder, dirs, names in os.walk(root):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            rels += [os.path.relpath(os.path.join(folder, n), root) for n in names]
    for rel in sorted(set(rels)):
        path = root / rel
        if set(pathlib.PurePosixPath(rel).parts[:-1]) & SKIP_DIRS or path.is_symlink() or not path.is_file():
            continue
        if bundle and bundle in path.parents:
            continue
        yield rel, path


def is_secret(name):
    return bool(SECRET_FILE.search(name)) and not SAFE_ENV.search(name)


def scan(root, bundle=None):
    root = pathlib.Path(root).resolve()
    found, read, unread = [], [], []
    for rel, path in files(root, bundle):
        name = path.name
        if is_secret(name):
            unread.append({"file": rel, "why": "secret file, not opened"})
            continue
        env_example = name.startswith(".env")
        if path.suffix.lower() not in CODE and not env_example:
            continue
        if path.stat().st_size > 1_000_000 or ".min." in name:
            unread.append({"file": rel, "why": "large or minified"})
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        read.append({"file": rel, "lines": len(lines)})
        if FILE_ROUTE.search(rel):
            found.append({"kind": "route", "file": rel, "line": 1, "text": "(file-based route)"})
        test = bool(TEST_FILE.search(rel))
        for n, line in enumerate(lines, 1):
            text = line.strip()
            if env_example:
                if re.match(r"#?\s*[A-Z][A-Z0-9_]+=", text):
                    found.append({"kind": "config", "file": rel, "line": n, "text": text[:160]})
                continue
            if test:
                if TEST.search(line):
                    found.append({"kind": "test", "file": rel, "line": n, "text": text[:160]})
                continue
            if text.startswith(("#", "//", "*", "<!--")):
                continue
            for kind in dict.fromkeys(k for k, p in PATTERNS if p.search(line)):
                if kind == "integration" and LOCAL_HOST.search(line):
                    continue
                found.append({"kind": kind, "file": rel, "line": n, "text": text[:160]})
    return {"files": read, "not_read": unread, "candidates": found}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source")
    ap.add_argument("--out")
    args = ap.parse_args()
    result = scan(args.source, pathlib.Path(args.out).parent if args.out else None)
    if args.out:
        out = pathlib.Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    print(f"{len(result['files'])} code files, {sum(f['lines'] for f in result['files'])} lines")
    for kind, n in collections.Counter(c["kind"] for c in result["candidates"]).most_common():
        print(f"  {kind:12} {n}")
    for item in result["not_read"]:
        print(f"  not read: {item['file']} ({item['why']})")
