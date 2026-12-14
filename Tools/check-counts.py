#!/usr/bin/env python3
"""Fail when a count written in prose stops matching the code.

The counts in the documentation are hand-typed: the parity docstring says how many cases
`check-conformance.py` pins, the version tooling says how many sites and literals a bump
rewrites, and the tool tables say how many tools the servers expose. Adding a case, a site
or a tool leaves those numbers wrong, and nothing but a person ever reads them, so the
drift stays invisible until someone counts by hand.

Each claim below is a file, a pattern with one capture group around the number, and the
subject it counts. Every match of a pattern is checked, not only the first, so a repeated
count cannot hide a stale second statement behind a correct first one; a pattern that
matches nothing fails too, so rewording cannot quietly retire the claim.

Every subject is measured from the code instead of written down a second time: the
conformance cases, version sites, required checks and scheduled audits by importing their
modules, the key sets from `THE_GROUPS` in `Tools/check-workflow-keys.py`, the shared
concurrency groups by reading the workflow files, under either suffix GitHub reads them
(`.yml` and `.yaml`), the tool count from a `tools/list` request to `server/index.py`, the
workflow-rule count from the rule functions in `Tools/check-workflows.py`, and the
shell-script count from the paths on disk. The required checks are the tuple
`Tools/check-workflows.py` recomputes the names from, so the prose that counts them cannot
go stale the way it did when the check first became required. A shipped release's notes are
deliberately not claims: they describe the version they shipped, not today's code. So a
claim on a sentence in the Unreleased notes names that section, and only the copies still
inside it are checked: on release day the sentence moves under a dated heading and the
claim stops reading it, while a reworded sentence still fails, because no copy of it is
left anywhere in the file. The Unreleased section is claimed because it describes the code
in the tree, and so are the comments that name the key sets inside
`Tools/check-workflow-keys.py`.

Stdlib only, and nothing here reaches the network — the tool count comes from the server's
own `tools/list`.

    python3 Tools/check-counts.py
"""

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
}

# (file, pattern with one group around the number, what the number counts[, section])
# A fourth element names the section the count belongs to; see `section()` below.
CLAIMS = [
    ("Tools/test_parity.py", r"pins (\w+) hand-written cases", "conformance cases"),
    ("Tools/check-version.py", r"each of the (\w+) sites", "version sites"),
    ("Tools/stamp-version.py", r"all (\w+) sites", "version sites"),
    ("Tools/stamp-version.py", r"carry (\w+) literals", "version literals"),
    ("Tools/stamp-version.py", r"instead of (\w+) manual edits", "version literals"),
    ("Tools/test_check_version.py", r"any of the (\w+) sites", "version sites"),
    ("Tools/test_stamp_version.py", r"instead of (\w+),", "version sites"),
    ("Tools/version_sites.py", r"read from the (\w+) sites", "version sites"),
    ("CONTRIBUTING.md", r"rewrite all (\w+) files", "version sites"),
    ("IMPLEMENTATION-CHECKLIST.md", r"all (\w+) sites", "version sites"),
    ("IMPLEMENTATION-CHECKLIST.md", r"\((\w+) literals\)", "version literals"),
    ("docs/Architecture.md", r"the (\w+) stamped sites", "version sites"),
    ("CHANGELOG.md", r"into all (\w+) hand-maintained literals", "version literals"),
    ("README.md", r"the same (\w+) tools", "tools"),
    ("README.md", r"— the (\w+) tools", "tools"),
    ("docs/Modules.md", r"\*\*same (\w+) tools\*\*", "tools"),
    ("ROADMAP.md", r"\*\*(\w+) tools\*\*", "tools"),
    ("docs/ROADMAP.md", r"(\w+) tools \(", "tools"),
    (".github/copilot-instructions.md", r"the same (\w+) tools", "tools"),
    ("Tools/check-workflows.py", r"All (\w+) checks", "workflow checks"),
    ("CHANGELOG.md", r"asserting the (\w+) rules", "workflow checks"),
    ("CHANGELOG.md", r"count (?:from \w+ )?to (\w+)", "workflow checks"),
    ("CONTRIBUTING.md", r"asserts (\w+) things", "workflow checks"),
    ("CONTRIBUTING.md", r"(five) audits", "scheduled audits"),
    ("CONTRIBUTING.md", r"starts all (five)", "scheduled audits"),
    ("CONTRIBUTING.md", r"one of the (five) has no run", "scheduled audits"),
    ("CONTRIBUTING.md", r"creating the (five) runs", "scheduled audits"),
    ("docs/Architecture.md", r"the (five) audits cut", "scheduled audits"),
    ("Tools/check-audit-runs.py", r"(five) audits", "scheduled audits"),
    ("Tools/check-audit-runs.py", r"(five) audit runs", "scheduled audits"),
    ("Tools/check-audit-runs.py", r"(five) runs", "scheduled audits"),
    ("Tools/check-audit-runs.py", r"none of the (five)", "scheduled audits"),
    ("Tools/check-audit-runs.py", r"once for all (five)", "scheduled audits"),
    ("Tools/check-workflows.py", r"(five) audits", "scheduled audits"),
    ("Tools/check-workflows.py", r"(five) cannot cut", "scheduled audits"),
    (".github/workflows/ci.yml", r"one of the (five) has no run", "scheduled audits"),
    (
        ".github/workflows/dispatch-stale-audits.yml",
        r"(five) (?:are started|started)",
        "scheduled audits",
    ),
    ("Tools/check-workflows.py", r"one of the (\w+) here not keyed", "shared groups"),
    (
        ".github/workflows/dispatch-stale-audits.yml",
        r"one of the (\w+) groups in the repository",
        "shared groups",
    ),
    (
        ".github/workflows/key-drift-audit.yml",
        r"Those (\w+) sets are a copy",
        "key sets",
    ),
    (".github/workflows/key-drift-audit.yml", r"takes the (\w+) sets from", "key sets"),
    (".github/workflows/key-drift-audit.yml", r"Audit the (\w+) key sets", "key sets"),
    (".github/workflows/key-drift-audit.yml", r"so the (\w+) sets agree", "key sets"),
    ("CONTRIBUTING.md", r"The (\w+) key sets in", "key sets"),
    ("Tools/check-workflows.py", r"audits the (\w+) key sets daily", "key sets"),
    ("docs/Architecture.md", r"keys with the (\w+) sets", "key sets"),
    # The one claim that ends when its sentence ships: the bullet moves under a dated
    # heading on release day, and a shipped release's notes describe the version they
    # shipped, so a fifth set must not fail a number that is no longer this tree's.
    ("CHANGELOG.md", r"with the (\w+) sets", "key sets", "Unreleased"),
    ("Tools/check-workflow-keys.py", r"the same (\w+) sets", "key sets"),
    ("Tools/check-workflow-keys.py", r"Where each of the (\w+) sets lives", "key sets"),
    (
        "Tools/check-workflow-keys.py",
        r"The (\w+) sets as `actions/runner`",
        "key sets",
    ),
    ("Tools/check-workflow-keys.py", r"The (\w+) sets as `Tools/", "key sets"),
    ("Tools/check-workflow-keys.py", r"What each of the (\w+) sets is called", "key sets"),
    ("README.md", r"The (\w+) checks `ci\.yml` reports", "required checks"),
    ("CHANGELOG.md", r"reports all (\w+)", "required checks"),
    ("CONTRIBUTING.md", r"recomputes all (\w+)", "required checks"),
    (".github/workflows/ci.yml", r"The (\w+) scripts are clean", "shell scripts"),
    ("CONTRIBUTING.md", r"The (\w+) scripts are", "shell scripts"),
]


def number(token):
    """Read a documented count written as a word or as digits; None if it is neither."""
    if token.isdigit():
        return int(token)
    return WORDS.get(token.lower())


def load_module(path):
    """Import a tool by path, so its constants can be read without running it."""
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tool_count(root):
    """Ask the Python server for its tool list; `tools/list` touches nothing external."""
    request = b'{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}\n'
    run = subprocess.run(
        [sys.executable, str(root / "server" / "index.py")],
        input=request,
        capture_output=True,
        timeout=60,
        cwd=str(root),
    )
    for line in run.stdout.decode("utf-8", "replace").splitlines():
        message = json.loads(line)
        if message.get("id") == 1 and "result" in message:
            return len(message["result"]["tools"])
    raise LookupError(f"server/index.py answered no tools/list (exit {run.returncode})")


def shared_groups(root):
    """Count the workflow concurrency groups that do not name `github.run_id`.

    A group that names `github.run_id` is unique to one run, so nothing queues behind it.
    Every other group is shared by the runs of its workflow, and the prose counts those:
    the audits' own groups and the dispatcher's. The files are read rather than imported,
    since a workflow is YAML and this check stays stdlib-only. Both suffixes GitHub reads
    a workflow under are read, so a group in a `.yaml` file is counted like one in a
    `.yml` file and cannot hide from the count.
    """
    groups = 0
    for path in workflow_files(root):
        concurrency = None
        for line in path.read_text(encoding="utf-8").splitlines():
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip())
            if concurrency is not None and indent <= concurrency:
                concurrency = None
            if text == "concurrency:":
                concurrency = indent
            elif concurrency is not None and text.startswith("group:"):
                if "github.run_id" not in text.split(":", 1)[1]:
                    groups += 1
    return groups


def key_sets(root):
    """Count the kinds of key set the schema audit compares, from the tuple naming them."""
    module = load_module(root / "Tools" / "check-workflow-keys.py")
    return len(module.THE_GROUPS)


def measure(root):
    """Count every subject from the code that defines it."""
    sites, problems = load_module(root / "Tools" / "version_sites.py").collect()
    if problems:
        raise LookupError("; ".join(problems))
    rules = load_module(root / "Tools" / "check-workflows.py")
    workflows = (root / "Tools" / "check-workflows.py").read_text(encoding="utf-8")
    scripts = list(root.glob("Tools/*.sh")) + list(root.glob("installers/*.sh"))
    return {
        "conformance cases": len(load_module(root / "Tools" / "check-conformance.py").REQUESTS),
        "version sites": len(sites),
        "version literals": sum(len(values) for values in sites.values()),
        "tools": tool_count(root),
        "workflow checks": len(re.findall(r"^def check_", workflows, re.MULTILINE)),
        "scheduled audits": len(rules.SCHEDULED_AUDITS),
        "shared groups": shared_groups(root),
        "key sets": key_sets(root),
        "required checks": len(rules.REQUIRED_CONTEXTS),
        "shell scripts": len(scripts),
    }


def workflow_files(root):
    """Every workflow file, whichever of the two suffixes GitHub reads it under."""
    directory = root / ".github" / "workflows"
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])


def section(text, name):
    """The span of the `## [name]` section, or None when there is no such heading."""
    heading = re.search(rf"(?m)^## \[{re.escape(name)}\]", text)
    if heading is None:
        return None
    following = re.compile(r"(?m)^## ").search(text, heading.end())
    return heading.start(), following.start() if following else len(text)


def check(claims, measurements, read):
    """Return one problem per claim that cannot be read or disagrees, at every match.

    A claim whose fourth element names a section is checked only where it sits in that
    section. Its pattern must still match somewhere, so rewording the sentence fails, but
    a copy that has left the section is a shipped note and is not read as this tree's.
    """
    problems = []
    for claim in claims:
        path, pattern, subject = claim[:3]
        only_in = claim[3] if len(claim) > 3 else None
        try:
            text = read(path)
        except OSError as error:
            problems.append(f"{path}: cannot be read ({error.strerror or error})")
            continue
        matches = list(re.finditer(pattern, text, re.IGNORECASE))
        if not matches:
            problems.append(
                f"{path}: no longer states {subject} in a form this check reads "
                f"(/{pattern}/); update the pattern when the wording changes"
            )
            continue
        if only_in is not None:
            span = section(text, only_in)
            if span is None:
                problems.append(
                    f"{path}: no `## [{only_in}]` section, so this claim cannot be read"
                )
                continue
            matches = [match for match in matches if span[0] <= match.start() < span[1]]
        if subject not in measurements:
            problems.append(f"{path}: nothing measures {subject}")
            continue
        for match in matches:
            value = number(match.group(1))
            if value is None:
                problems.append(f"{path}: {match.group(1)!r} is not a count")
                continue
            if value != measurements[subject]:
                problems.append(
                    f"{path}: says {match.group(0).strip()!r} but the code has "
                    f"{measurements[subject]} {subject}"
                )
    return problems


def main():
    try:
        measurements = measure(ROOT)
    except (LookupError, OSError, ValueError, subprocess.SubprocessError) as error:
        return f"could not measure the counts: {error}"

    problems = check(
        CLAIMS,
        measurements,
        lambda path: (ROOT / path).read_text(encoding="utf-8"),
    )
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        return f"{len(problems)} documented count(s) disagree with the code"

    for subject, value in measurements.items():
        claims = sum(1 for claim in CLAIMS if claim[2] == subject)
        print(f"ok {claims} claim(s) about {subject}: the code has {value}")
    return 0


if __name__ == "__main__":
    result = main()
    if isinstance(result, str):
        print(result, file=sys.stderr)
        sys.exit(1)
    sys.exit(result)
