#!/usr/bin/env python3
"""Score the prose files that a change touches.

    writing-check --base <commit> [--head <commit>] [--out <summary.md>]

Run it inside a git checkout. It finds each prose file that was added or changed
between the two commits. It scores a new file, and compares a changed file with
its old version. It uses reader_load.py, and loads the language model once.

The check is advice. A finding is a candidate that a person must judge, so the
exit code is 0 whatever the check finds. Each file that got worse gets a GitHub
warning. The exit code is 2 only when the check itself fails. The check does not
run the fidelity script, because a change may alter the meaning on purpose.

Files: *.md, *.mdx, *.txt, and each path that a line of .improve-writing/files
matches. That file has one glob per line. "*" stays inside one folder and "**"
does not. A line with no "/" matches a file name in any folder. The terms in
.improve-writing/keep-terms.txt are not flagged. The check reads both files from
the head commit.
"""
import argparse
import os
import re
import secrets
import subprocess
import sys
from collections import Counter

# The real path, because the container image links to this file from /usr/local/bin.
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

import reader_load  # noqa: E402

PROSE = (".md", ".mdx", ".txt")
SKIP_FOLDERS = {"node_modules", "vendor", "dist", "build", ".git"}
LOCK_FILES = {"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "go.sum"}
MAX_BYTES = 1024 * 1024
MAX_FINDINGS = 20
MAX_SUMMARY = 900_000  # GitHub drops a step summary over 1 MiB

GLOBS_PATH = ".improve-writing/files"
KEEP_PATH = ".improve-writing/keep-terms.txt"


class Broken(Exception):
    pass


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True)
    if r.returncode != 0:
        raise Broken(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


def commit_id(name):
    return git("rev-parse", "--verify", "--end-of-options", f"{name}^{{commit}}").decode().strip()


def file_at(commit, path):
    """The bytes of a file in a commit, or None when the commit has no such file."""
    entry = git("ls-tree", "--full-tree", "-z", commit, "--", path).split(b"\t", 1)[0].split()
    if len(entry) != 3 or entry[1] != b"blob" or entry[0] == b"120000":
        return None
    return git("cat-file", "blob", entry[2].decode())


def settings(data):
    """The lines of a settings file, without blank lines and comments."""
    lines = (x.strip() for x in (data or b"").decode("utf-8", "replace").splitlines())
    return [x for x in lines if x and not x.startswith("#")]


def changes(base, head):
    """Yield (old blob or None, new blob, path) for each file that was added or changed."""
    out = git("diff", "--raw", "-z", "--no-abbrev", "--no-ext-diff", "-M", base, head, "--")
    fields = iter(out.split(b"\0"))
    for meta in fields:
        if not meta:
            continue
        old_mode, new_mode, old_sha, new_sha, status = meta.decode()[1:].split()
        path = next(fields)
        if status.startswith(("R", "C")):
            path = next(fields)
        path = path.decode("utf-8", "surrogateescape")
        if status.startswith("D") or not new_mode.startswith("100"):  # gone, a link or a submodule
            continue
        if status.startswith("R") and old_sha == new_sha:  # only moved
            continue
        old = old_sha if status[0] in "MR" and old_mode.startswith("100") else None
        if old != new_sha:  # not only the file mode
            yield old, new_sha, path


def glob_pattern(line):
    line = line.lstrip("/")
    if line.endswith("/"):
        line += "**"
    anywhere = "/" not in line
    out, i = [], 0
    while i < len(line):
        if line.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif line.startswith("**", i):
            out.append(".*")
            i += 2
        elif line[i] == "*":
            out.append("[^/]*")
            i += 1
        elif line[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(line[i]))
            i += 1
    return re.compile(("(?:.*/)?" if anywhere else "") + "".join(out), re.DOTALL)


def wanted(path, globs):
    *folders, name = path.split("/")
    lower = name.lower()
    if SKIP_FOLDERS.intersection(folders):
        return False
    if lower in LOCK_FILES or lower.endswith((".lock", "-lock.json", "-lock.yaml")):
        return False
    if lower.startswith("requirements") and lower.endswith(".txt"):  # Python packages, not prose
        return False
    if lower.startswith(("changelog", "license")):
        return False
    return lower.endswith(PROSE) or any(g.fullmatch(path) for g in globs)


def as_text(sha):
    """The text of a blob, or None when it is too big or not UTF-8."""
    if int(git("cat-file", "-s", sha)) > MAX_BYTES:
        return None
    try:
        text = git("cat-file", "blob", sha).decode("utf-8")
    except UnicodeDecodeError:
        return None
    return None if "\0" in text else text


def score(old, new, keep):
    """Score a new text, or compare it with its old version when there is one."""
    after = reader_load.analyze(new, keep)
    total = sum(after["counts"].values())
    row = {"words": str(after["words"]), "before": "-", "after": total, "result": "new", "worse": False}
    findings = after["findings"]
    if old is not None:
        before = reader_load.analyze(old, keep)
        _, totals, result, worse = reader_load.compare(before, after)
        row.update(words=f"{before['words']} -> {after['words']}", before=totals[0], result=result, worse=worse)
        # Put the findings that the old version did not have first.
        seen = Counter((f["feature"], f["span"]) for f in before["findings"])
        fresh, known = [], []
        for f in findings:
            key = (f["feature"], f["span"])
            (known if seen[key] else fresh).append(f)
            seen[key] -= 1 if seen[key] else 0
        findings = fresh + known
    row["count"] = len(findings)
    row["findings"] = [f'L{f["line"]} {f["feature"]}: "{f["span"]}" ({f["detail"]})' for f in findings[:MAX_FINDINGS]]
    return row


def check(base, head):
    globs = [glob_pattern(x) for x in settings(file_at(head, GLOBS_PATH))]
    keep = reader_load.read_keep([reader_load.DEFAULT_KEEP])
    keep |= set(settings(file_at(head, KEEP_PATH)))

    rows = []
    for old_sha, new_sha, path in changes(base, head):
        if not wanted(path, globs):
            continue
        if int(git("cat-file", "-s", new_sha)) > MAX_BYTES:
            continue
        new = as_text(new_sha)
        if new is None:
            rows.append({"path": path, "words": "-", "before": "-", "after": "-", "result": "not checked: not UTF-8 text",
                         "worse": False, "count": 0, "findings": []})
            continue
        old = as_text(old_sha) if old_sha else None
        rows.append({"path": path, **score(old, new, keep)})
    return rows


def plain(path):
    """A file name comes from the change: keep it on one line and printable."""
    return "".join(c if c.isprintable() else "?" for c in path)


def summary(rows):
    out = ["## Writing check", "",
           "Advice only. A finding is a place to look at, not an error.", ""]
    if not rows:
        return "\n".join(out + ["No prose file was added or changed."]) + "\n"
    out += ["| File | Words | Findings before | Findings after | Result |", "|---|---|---|---|---|"]
    for r in rows:
        name = plain(r["path"]).replace("\\", "\\\\").replace("|", "\\|")
        out.append(f"| {name} | {r['words']} | {r['before']} | {r['after']} | {r['result']} |")
    size = sum(len(x.encode()) + 1 for x in out)
    left = 0
    for r in rows:
        if not r["findings"] or not (r["worse"] or r["result"] == "new"):
            continue
        body = "\n".join(r["findings"])
        fence = "`" * max([3] + [len(x) + 1 for x in re.findall(r"`+", body)])
        part = ["", f"### {plain(r['path'])}", ""]
        if r["count"] > MAX_FINDINGS:
            part += [f"The first {MAX_FINDINGS} of {r['count']} findings.", ""]
        part += [f"{fence}text", body, fence]
        length = sum(len(x.encode()) + 1 for x in part)
        if size + length > MAX_SUMMARY:
            left += 1
            continue
        out += part
        size += length
    if left:
        out += ["", f"The findings of {left} more file(s) do not fit in this summary."]
    return "\n".join(out) + "\n"


def escape(value, prop=False):
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return value.replace(":", "%3A").replace(",", "%2C") if prop else value


def run(args):
    head = commit_id(args.head)
    base = git("merge-base", commit_id(args.base), head).decode().strip()  # leave out later commits on the base
    rows = check(base, head)
    text = summary(rows)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    # The summary quotes the changed text. No line of it may act as a workflow command.
    token = secrets.token_hex(16) if os.environ.get("GITHUB_ACTIONS") == "true" else None
    if token:
        print(f"::stop-commands::{token}")
    print(text, end="")
    if token:
        print(f"::{token}::")
    for r in rows:
        if r["worse"]:
            path = plain(r["path"])
            print(f"::warning file={escape(path, True)}::{escape(f'{path} got harder to read: {r['result']}')}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score the prose files that a change touches. Advice only.")
    parser.add_argument("--base", required=True, help="the commit before the change")
    parser.add_argument("--head", default="HEAD", help="the commit with the change (default: HEAD)")
    parser.add_argument("--out", metavar="FILE", help="also write the markdown summary here")
    args = parser.parse_args(argv)
    try:
        run(args)
    except Exception as e:  # a failed check must not look like a clean run
        print(f"writing-check: the check itself failed: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
