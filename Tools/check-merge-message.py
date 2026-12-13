#!/usr/bin/env python3
"""Judge a squash-merge message against the check rows on its commit.

`CONTRIBUTING.md` says what a merge message's `Checks:` paragraph must carry: the commit
its rows were read on, every row the ruleset requires as the ruleset spells it, and a
sentence for each red row saying whether anything requires it. The message has no file in
the tree — GitHub composes it from the pull request at the merge — so no run can read a
draft. The message it leaves behind is on `main`, and `main-health-audit.yml` judges the
tip's own on every run, through this command. A merger can also run it on a draft, and the
self-test beside it pins what it reads.

The last line is `state: complete` when the rows and the message were both read, and
`state: incomplete` when the judgement was not made: the run that reads the log must not
report a clear it never reached.

Three problems are reported, which are the three the paragraph can hide:

- the commit it names is not the commit the rows were read on, or it names no commit at
  all. A reader who cannot tell which commit the list belongs to cannot judge it, and the
  merge commit's rows are not the head's. One form is a pass: the head, with a sentence
  saying the merge's own run adds the rows only a push to `main` starts, which
  `CONTRIBUTING.md` asks of a message written before the merge, since it places both
  commits. The sha the paragraph carries is compared to the one the judgement read, in any
  abbreviation of seven characters or more. A number is not a name: a token straight after
  the word `ruleset` is not read as one;
- a required row is absent from the paragraph, by its exact name. A grouped phrase is
  absent too, which is the point: `both Validate legs` leaves a reader to guess which two,
  and a third `Validate` row sits beside them;
- a red row is not called out in a sentence of that paragraph as not required. A red row
  nothing requires cannot block a merge, and a paragraph that stays silent about it reads
  as though everything green was all there was.

A required row that concluded red is reported as well, because no honest sentence can call
it not required: the commit is not ready to merge, and the message says so by being
written after the rows are green.

The rows are the check runs GitHub lists for the commit, read the way
`Tools/check-workers-builds.py` reads them: the API's page holds a hundred, so a list the
answer says is longer is reported as inconclusive rather than judged on part of it. A
commit whose list is still being posted fails the same way — read it again once the runs
have concluded. The repository is public, so the read needs no token; `GITHUB_TOKEN` is
optional and only lifts the unauthenticated quota of 60 requests an hour.

    python3 Tools/check-merge-message.py 1255323
    python3 Tools/check-merge-message.py 1255323 --message merge-message.md
    python3 Tools/check-merge-message.py 36a6454 --rows check-runs.json
"""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKFLOW_RULE = HERE / "check-workflows.py"
REPO = "hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0"
API = f"https://api.github.com/repos/{REPO}/commits/{{ref}}/check-runs?per_page=100"
TIMEOUT = 30
# The conclusions GitHub calls red: the row did not pass, and a merge waits on it if
# anything requires it.
RED = ("failure", "timed_out", "cancelled", "action_required", "startup_failure")
# The ways a message says a row is not required. `never requires` is the wording the
# #398 message uses for the Workers Builds rows, and the check that ruleset 27486599
# carries would not change it.
NOT_REQUIRED = re.compile(
    r"\bnot required\b|\bnot a required\b|\bnever requires?\b|\bdoes not require\b"
    r"|\bdo not require\b",
    re.IGNORECASE,
)
SENTENCE = re.compile(r"(?<=[.!?])\s+")
# A row named by the part before its first colon, which is how a message names two rows of
# one family at once: `the two Workers Builds: rows`. The part has to be long enough to be
# a name rather than a word, so this cannot match on `Lint`.
SHORTEST_HEAD = 8
# A commit name in a paragraph: seven or more hex characters as a whole token, which is the
# shortest abbreviation `git` makes and the longest a sha can be.
COMMIT_TOKEN = re.compile(r"(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])", re.IGNORECASE)
# The ruleset's number sits in the same paragraph and is hex too, so a token that follows
# the word `ruleset` names the ruleset and not a commit.
RULESET_BEFORE = re.compile(r"ruleset\s+`?\s*$", re.IGNORECASE)
# The sentence `CONTRIBUTING.md` asks of a message written before the merge: the merge's
# own run adds rows, which is what places the head and the merge commit together.
MERGE_ADDS = re.compile(
    r"\bmerge(?:'s)?\s+(?:own\s+)?run\b[^.]{0,120}?\badds?\b", re.IGNORECASE
)


def incomplete(reason):
    """End without a judgement, in the line a run reads to tell it from a pass."""
    print("state: incomplete")
    sys.exit(reason)


def required_rows(tool=WORKFLOW_RULE):
    """The rows ruleset 27486599 requires, from `Tools/check-workflows.py`.

    That is `REQUIRED_CONTEXTS`, the checks `ci.yml` reports, plus `REVIEW_CHECK`, the pin
    review. One list, read from the file that already holds it, so a row renamed there is
    judged by its new name.
    """
    spec = importlib.util.spec_from_file_location("check_workflows", tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return tuple(dict.fromkeys((*module.REQUIRED_CONTEXTS, module.REVIEW_CHECK)))


def read(ref):
    """The check-runs answer as text, or a one-line reason it could not be read."""
    request = urllib.request.Request(
        API.format(ref=ref),
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "check-merge-message",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read().decode("utf-8", "replace"), None
    except urllib.error.HTTPError as error:
        headers = error.headers or {}
        body = error.read().decode("utf-8", "replace")
        if error.code == 403 and (
            str(headers.get("x-ratelimit-remaining", "")).strip() == "0"
            or headers.get("retry-after")
            or "rate limit" in body.lower()
        ):
            return None, f"GitHub rate-limited the request, so nothing was judged; {waiting(headers)}"
        said = " ".join(body.split())[:200]
        return None, f"GitHub answered HTTP {error.code}" + (f": {said}" if said else "")
    except (urllib.error.URLError, TimeoutError) as error:
        return None, f"GitHub could not be reached ({error})"


def waiting(headers):
    """When the quota resets, from the headers GitHub sends with the refusal."""
    reset = headers.get("x-ratelimit-reset")
    if reset:
        try:
            moment = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(reset)))
        except (TypeError, ValueError):
            moment = ""
        if moment:
            return f"the unauthenticated quota resets at {moment}, and GITHUB_TOKEN lifts it"
    after = headers.get("retry-after")
    if after:
        return f"GitHub asks for a {after}-second wait, and GITHUB_TOKEN lifts the limit"
    return "the unauthenticated quota is spent, and GITHUB_TOKEN lifts it"


def rows_from(text):
    """The rows in a check-runs answer, or an exit saying what the answer was instead."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        incomplete(
            "no check rows for that commit: the answer is not JSON, so the SHA or branch "
            "is wrong or deleted, or the file is not a check-runs answer"
        )
    if not isinstance(data, dict) or "check_runs" not in data:
        message = data.get("message") if isinstance(data, dict) else None
        incomplete(
            "no check rows for that commit: the answer carries %r instead of a check list"
            % (message or "no check_runs key")
        )
    runs = data["check_runs"]
    total = data.get("total_count", len(runs))
    if not isinstance(runs, list) or not isinstance(total, int):
        incomplete("no check rows for that commit: the check list is not a list of runs")
    if total > len(runs):
        incomplete(
            "inconclusive, not a pass: GitHub reports %d check runs and this read only the "
            "first %d, so a required or red row could be on a later page." % (total, len(runs))
        )
    rows = []
    for run in runs:
        if isinstance(run, dict) and str(run.get("name", "")).strip():
            rows.append(
                {"name": str(run["name"]), "conclusion": run.get("conclusion") or ""}
            )
    return rows


def paragraphs(message):
    """The message's paragraphs, by blank line."""
    return [part.strip() for part in re.split(r"\n[ \t]*\n", message) if part.strip()]


def checks_paragraph(message):
    """Every paragraph that opens with `Checks:`, joined, which is what is judged."""
    return "\n\n".join(
        part for part in paragraphs(message) if part.startswith("Checks:")
    )


def name_forms(name):
    """The ways a message may name a row: all of it, and the part before its first colon."""
    forms = [name]
    head = name.split(":", 1)[0].strip()
    if head != name and len(head) >= SHORTEST_HEAD:
        forms.append(head)
    return forms


def commit_sha(ref):
    """The commit a ref names, in full, or None when git cannot say.

    A merger passes a sha, abbreviated or not, and the audit passes `HEAD`: the merge commit
    whose message it read. The paragraph names a sha and never a ref, so the ref is resolved
    first, in this tree, where the commit is present. A full sha is returned as it is, since
    the rows may be read on a commit a shallow clone does not hold.
    """
    given = ref.strip().lower()
    if re.fullmatch(r"[0-9a-f]{40}", given):
        return given
    try:
        answer = subprocess.run(
            ["git", "rev-parse", f"{given}^{{commit}}"],
            cwd=HERE.parent,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return None
    sha = answer.stdout.strip().lower()
    if answer.returncode != 0 or re.fullmatch(r"[0-9a-f]{40}", sha) is None:
        return None
    return sha


def names_commit(checks, commit):
    """Whether the paragraph names the commit, in full or by seven characters or more."""
    for token in COMMIT_TOKEN.findall(checks):
        if len(token) >= 7 and commit.startswith(token.lower()):
            return True
    return False


def merge_run_adds(checks):
    """Whether the paragraph says the merge's own run adds the rows a push to `main` starts.

    `CONTRIBUTING.md` asks a message written before the merge to name the head, where the
    merger read the rows, and to say that the merge's own run adds the rows only a push to
    `main` starts. That sentence places both commits, so the head's name is not a wrong
    name.
    """
    return bool(MERGE_ADDS.search(checks))


def other_commits(checks, commit):
    """The commit names the paragraph carries that are not the commit it should name."""
    found = []
    for match in COMMIT_TOKEN.finditer(checks):
        token = match.group(0).lower()
        if commit.startswith(token):
            continue
        if RULESET_BEFORE.search(checks[: match.start()]):
            continue
        if token not in found:
            found.append(token)
    return found


def called_out(sentence, name):
    """Whether one sentence names the row and says nothing requires it."""
    if not NOT_REQUIRED.search(sentence):
        return False
    return any(form in sentence for form in name_forms(name))


def judge(rows, message, required, commit):
    """The problems in one message, judged against one commit's rows.

    An empty list is a pass. Each problem is a sentence naming the row, or the commit, and
    what is wrong with the paragraph, so the reader can fix the message without re-reading
    the list.
    """
    checks = checks_paragraph(message)
    required = tuple(required)
    problems = []
    if not checks:
        problems.append(
            "no paragraph starts with `Checks:`, so the rows this message was read on are "
            "not named at all"
        )
        return problems
    if not names_commit(checks, commit):
        named = other_commits(checks, commit)
        if not named:
            problems.append(
                "the `Checks:` paragraph does not name the commit its rows were read on "
                f"({commit[:7]}), so a reader cannot tell which commit the rows belong to"
            )
        elif not merge_run_adds(checks):
            problems.append(
                f"the `Checks:` paragraph names {named[0]!r}, which is not the commit its "
                f"rows were read on ({commit[:7]}), and does not say the merge's own run "
                "adds the rows only a push to `main` starts, so a reader judges another "
                "commit"
            )
    sentences = [sentence for sentence in SENTENCE.split(checks) if sentence.strip()]
    for row, conclusion in rows:
        if conclusion not in RED:
            continue
        if row in required:
            problems.append(
                f"required row {row!r} concluded {conclusion}, so this commit is not ready "
                "to merge and the message cannot call it not required"
            )
        elif not any(called_out(sentence, row) for sentence in sentences):
            problems.append(
                f"{row!r} concluded {conclusion}, and the `Checks:` paragraph does not "
                "call it out as not required"
            )
    for row in required:
        if row not in checks:
            problems.append(
                f"required row {row!r} is not named in the `Checks:` paragraph, as the "
                "ruleset spells it"
            )
    return problems


def message_from(commit, path):
    """The message to judge: the named file, standard input, or the commit's own."""
    if path in (None, ""):
        try:
            answer = subprocess.run(
                ["git", "show", "-s", "--format=%B", commit],
                cwd=HERE.parent,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
        except OSError as error:
            incomplete(f"cannot read the message for {commit}: {error}")
        if answer.returncode != 0:
            said = " ".join(answer.stderr.split())[:200]
            incomplete(
                f"cannot read the message for {commit}: git exited {answer.returncode}"
                + (f" ({said})" if said else "")
                + "; pass --message with the file the message is in"
            )
        return answer.stdout
    if path == "-":
        return sys.stdin.read()
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError as error:
        incomplete(f"cannot read the message file {path}: {error}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Judge a squash-merge message against its commit's check rows."
    )
    parser.add_argument("commit", help="the commit the rows are read on")
    parser.add_argument(
        "--message",
        metavar="FILE",
        help="the message to judge; `-` reads standard input; default is the commit's own",
    )
    parser.add_argument(
        "--rows",
        metavar="FILE",
        help="a saved check-runs answer to judge instead of asking GitHub",
    )
    args = parser.parse_args(argv)
    if args.rows:
        try:
            text = Path(args.rows).read_text(encoding="utf-8")
        except OSError as error:
            incomplete(f"cannot read the rows file {args.rows}: {error}")
    else:
        text, problem = read(args.commit)
        if text is None:
            incomplete(f"no check rows for that commit: {problem}")
    rows = [(row["name"], row["conclusion"]) for row in rows_from(text)]
    message = message_from(args.commit, args.message)
    commit = commit_sha(args.commit)
    if commit is None:
        incomplete(
            f"cannot name the commit {args.commit}: git could not resolve it in this tree, "
            "so the commit the `Checks:` paragraph should name is unknown; pass the full sha"
        )
    required = required_rows()
    problems = judge(rows, message, required, commit)
    red = [row for row, conclusion in rows if conclusion in RED and row not in required]
    print(f"commit: {args.commit} | rows: {len(rows)} | required: {len(required)}")
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        print("state: complete")
        sys.exit(
            f"{len(problems)} problem(s) in the merge message on {args.commit}: "
            "the `Checks:` paragraph does not match the rows"
        )
    if red:
        print(
            "pass: every required row is named, and %d red row(s) are called out as not "
            "required" % len(red)
        )
    else:
        print("pass: every required row is named, and no red row is left to call out")
    print("state: complete")


if __name__ == "__main__":
    main()
