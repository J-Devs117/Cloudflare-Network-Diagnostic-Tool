#!/usr/bin/env python3
"""Fail when the copies of the Workers Builds runbook in different folders differ.

`docs/Workers-Builds.md` is the runbook, and `Tools/check-runbook-copies.py` holds each copy
to its own record in `docs/Workers-Builds.artifact.md`. That holds one folder to itself: two
folders can each agree with their own record and still carry two different runbooks, and
nothing compares the two. That is what happened before 2026-12-14, when three folders' copies
carried two different texts.

This check reads every copy under the tree and compares them with each other, by content: a
trailing blank line or the line endings a folder was saved with are not a difference a reader
sees, so the text is compared with `\\r\\n` folded to `\\n` and the trailing blank lines set
aside. Any other difference fails, and the log names each copy its own digest, the folders
that disagree with the majority, and the first differing line between them, so one run says
which text is the odd one out and where it departs.

A tree with one copy passes and says so: a checkout of one branch holds the runbook once,
and the copies on other branches are not in it. `docs/copies/Workers-Builds.md` is a second
copy kept in the same tree, so the comparison runs in every checkout and not only where one
checkout holds more than one branch's folder.

    python3 Tools/check-runbook-sync.py
    python3 Tools/check-runbook-sync.py --root <folder>   # a tree to read instead
"""

import argparse
import difflib
import hashlib
import sys
from pathlib import Path

NAME = "Workers-Builds.md"
ROOT = Path(__file__).resolve().parent.parent
# Folders this check does not read: a checkout's own metadata, and the folder the session's
# own documents live in, which holds no copy of the runbook.
SKIP = {".git", "files", "node_modules", "__pycache__"}


def copies(root):
    """Every `Workers-Builds.md` under `root`, sorted by path, hidden folders aside.

    The copies do not all sit at one depth, so the tree is walked rather than read at a
    fixed depth. A symlink is refused later where it would be read, since what it points at
    is not the copy somebody will edit.
    """
    found = []
    for path in sorted(root.rglob(NAME)):
        if any(part in SKIP or part.startswith(".") for part in path.relative_to(root).parts):
            continue
        found.append(path)
    return found


def text_of(path):
    """The lines a reader sees: line endings folded, trailing blank lines set aside.

    Returns the lines, or the problem that stopped the read — bytes that are not UTF-8, a
    path that is not a file, or a symlink — so the log can name the copy instead of dying.
    """
    if path.is_symlink():
        return None, f"{path} is a symlink: commit the text itself"
    try:
        raw = path.read_bytes()
    except OSError as error:
        return None, f"cannot read {path}: {error.strerror or error}"
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        return None, f"{path} is not UTF-8 text: {error}"
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    return lines, None


def main(root=ROOT):
    """Compare every copy with the one most copies agree on; 0, or a message.

    The majority text is the reference for the diff, so the odd copy is printed against what
    the rest of the tree holds rather than against whichever file sorts first.
    """
    paths = copies(root)
    if len(paths) < 2:
        # A checkout of one branch carries one copy: the runbook, its record and its pin are
        # tracked at `docs/`, and the other three copies are the same file on three other
        # branches, which this tree cannot see. Nothing to compare is not a failure there,
        # and the line says so, so a passing run does not read as a comparison that was made.
        if not paths:
            print(f"FAIL: found no {NAME} under {root}", file=sys.stderr)
            return f"no {NAME} under {root} to compare"
        print(
            f"ok 1 copy of {NAME} in this tree ({paths[0].relative_to(root)}): "
            "the copies on other branches are not in this checkout, so there is none to compare"
        )
        return 0

    texts, problems = {}, []
    for path in paths:
        lines, problem = text_of(path)
        if problem:
            problems.append(problem)
        else:
            texts[path] = lines

    digests = {path: hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest() for path, lines in texts.items()}
    counts = {}
    for digest in digests.values():
        counts[digest] = counts.get(digest, 0) + 1
    reference = max(counts, key=lambda digest: counts[digest]) if counts else None

    for path in paths:
        if path in digests:
            same = "same text" if digests[path] == reference else "DIFFERENT text"
            print(f"{digests[path][:12]}  {len(texts[path]):>4} lines  {same}  {path.relative_to(root)}")
        else:
            print(f"{'-' * 12}  {'':>4}          UNREADABLE  {path.relative_to(root)}")

    if problems:
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)

    odd = [path for path in paths if path in digests and digests[path] != reference]
    if not odd:
        if problems:
            return f"{len(problems)} copy could not be read, so the copies are not known to agree"
        reference_path = next(path for path in texts if digests[path] == reference)
        print(
            f"ok all {len(paths)} copies of {NAME} agree: {len(texts[reference_path])} lines, "
            f"sha256 {reference[:12]}, read at {reference_path.relative_to(root)}"
        )
        return 0

    reference_path = next(path for path in texts if digests[path] == reference)
    for path in odd:
        print(
            f"{path} differs from {reference_path}:",
            file=sys.stderr,
        )
        for line in difflib.unified_diff(
            texts[path], texts[reference_path], fromfile=str(path), tofile=str(reference_path), lineterm=""
        ):
            print(line, file=sys.stderr)
    return (
        f"{len(odd)} of {len(paths)} copies of {NAME} differ from the text "
        f"{counts[reference]} of them carry ({reference[:12]})"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compare the runbook's copies across folders.")
    parser.add_argument("--root", default=str(ROOT), help="the tree to read")
    result = main(Path(parser.parse_args().root))
    if isinstance(result, str):
        print(result, file=sys.stderr)
        sys.exit(1)
    sys.exit(result)
