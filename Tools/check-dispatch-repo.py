#!/usr/bin/env python3
"""Fail when the dispatch Worker and its watcher stop naming this repository.

The repository was renamed to `Cloudflare-Network-Diagnostic-Tool`, and the repository
name is written in three places: the `OWNER` and `REPO` constants in
`infra/main-health-dispatch/src/index.js`, the dispatch URL in
`infra/main-health-dispatch/test/dispatch.test.mjs`, and `DEFAULT_REPO` in
`Tools/check-dispatcher.py`. A rename on GitHub updates none of them. The Worker's cron
then sends every dispatch to a path GitHub answers 404, with only a Workers Logs row to
show for it, and a hand run of the watcher asks GitHub about the old name.

GitHub Actions sets `GITHUB_REPOSITORY` to the current `owner/name` in every step, so
the `Validate` job can compare all three places with it and fail on a rename before a
merge, rather than in a log a reader finds later.

    python3 Tools/check-dispatch-repo.py [--repo owner/name]

When `GITHUB_REPOSITORY` is unset and `--repo` is not passed — as on a developer's
machine — the three places are compared with each other, so they cannot drift apart,
and a note says the current name could not be judged there.

Stdlib only. Nothing here reaches the network or writes a file.
"""

import argparse
import ast
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKER = "infra/main-health-dispatch/src/index.js"
TEST = "infra/main-health-dispatch/test/dispatch.test.mjs"
DISPATCHER = "Tools/check-dispatcher.py"

OWNER_CONST = re.compile(r'^\s*const\s+OWNER\s*=\s*"([^"]*)"\s*;\s*$', re.MULTILINE)
REPO_CONST = re.compile(r'^\s*const\s+REPO\s*=\s*"([^"]*)"\s*;\s*$', re.MULTILINE)
DISPATCH_URL = re.compile(
    r"""https://api\.github\.com/repos/([^/\s"']+)/([^/\s"']+)/actions/workflows/"""
)
SLUG = re.compile(r"^[^/\s]+/[^/\s]+$")


def worker_name(root):
    """`(OWNER, REPO)` from the Worker source, or `(None, None, problem)`."""
    path = root / WORKER
    if not path.is_file():
        return None, None, f"{WORKER} is missing"
    text = path.read_text(encoding="utf-8")
    values = []
    for name, pattern in (("OWNER", OWNER_CONST), ("REPO", REPO_CONST)):
        found = pattern.findall(text)
        if len(found) != 1:
            return (
                None,
                None,
                f'{WORKER}: expected one `const {name} = "...";`, found {len(found)}',
            )
        values.append(found[0])
    return values[0], values[1], None


def test_slug(root):
    """The `owner/name` in the dispatch test's URL, or `(None, problem)`."""
    path = root / TEST
    if not path.is_file():
        return None, f"{TEST} is missing"
    text = path.read_text(encoding="utf-8")
    slugs = sorted({f"{owner}/{repo}" for owner, repo in DISPATCH_URL.findall(text)})
    if not slugs:
        return None, (
            f"{TEST}: no `https://api.github.com/repos/<owner>/<name>/actions/workflows/`"
            " URL found"
        )
    if len(slugs) > 1:
        return None, f"{TEST}: dispatch URLs name {len(slugs)} repositories: " + ", ".join(slugs)
    return slugs[0], None


def dispatcher_repo(root):
    """The value of `DEFAULT_REPO` in `check-dispatcher.py`, or `(None, problem)`."""
    path = root / DISPATCHER
    if not path.is_file():
        return None, f"{DISPATCHER} is missing"
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as error:
        return None, f"{DISPATCHER}: cannot parse: {error}"
    found = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "DEFAULT_REPO"
            for target in node.targets
        ):
            value = node.value
            found.append(
                value.value
                if isinstance(value, ast.Constant) and isinstance(value.value, str)
                else None
            )
    if len(found) != 1:
        return None, f"{DISPATCHER}: expected one `DEFAULT_REPO = ...`, found {len(found)}"
    if found[0] is None:
        return None, f"{DISPATCHER}: `DEFAULT_REPO` is not a string literal"
    return found[0], None


def main(argv=None, environ=None, root=None):
    root = ROOT if root is None else Path(root)
    environ = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", help="owner/name; defaults to $GITHUB_REPOSITORY")
    options = parser.parse_args(argv)

    problems = []
    notes = []

    expected = options.repo or environ.get("GITHUB_REPOSITORY", "")
    source = "--repo" if options.repo else "GITHUB_REPOSITORY"
    if expected and not SLUG.match(expected):
        problems.append(f"{source} is {expected!r}, not owner/name")
        expected = ""

    owner, name, problem = worker_name(root)
    if problem:
        problems.append(problem)
    worker_slug = f"{owner}/{name}" if problem is None else None

    test_url_slug, problem = test_slug(root)
    if problem:
        problems.append(problem)

    default_repo, problem = dispatcher_repo(root)
    if problem:
        problems.append(problem)

    if expected:
        exp_owner, exp_name = expected.split("/", 1)
        if worker_slug is not None:
            if owner != exp_owner:
                problems.append(
                    f'{WORKER}: OWNER is "{owner}", but {source} is "{exp_owner}"'
                )
            if name != exp_name:
                problems.append(
                    f'{WORKER}: REPO is "{name}", but {source} is "{exp_name}"'
                )
        if test_url_slug is not None and test_url_slug != expected:
            problems.append(f"{TEST}: URL names {test_url_slug}, but {source} is {expected}")
        if default_repo is not None and default_repo != expected:
            problems.append(
                f"{DISPATCHER}: DEFAULT_REPO is {default_repo}, but {source} is {expected}"
            )
        resolved = expected
    else:
        places = []
        if worker_slug is not None:
            places.append((f"{WORKER} OWNER and REPO", worker_slug))
        if test_url_slug is not None:
            places.append((f"{TEST} URL", test_url_slug))
        if default_repo is not None:
            places.append((f"{DISPATCHER} DEFAULT_REPO", default_repo))
        resolved = places[0][1] if places else None
        if places and not problems:
            baseline_label, baseline = places[0]
            for label, slug in places[1:]:
                if slug != baseline:
                    problems.append(
                        f"{label} names {slug}, but {baseline_label} names {baseline}"
                    )
            notes.append(
                "GITHUB_REPOSITORY is not set and --repo was not passed: the three places "
                "agree with each other, but not with the repository's current name"
            )

    if problems:
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)
        return 1
    print(
        f"ok Worker OWNER and REPO, the dispatch test URL and check-dispatcher DEFAULT_REPO "
        f"all name {resolved}"
    )
    for note in notes:
        print(f"note: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
