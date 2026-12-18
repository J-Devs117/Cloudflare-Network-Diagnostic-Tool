#!/usr/bin/env python3
"""Report an open pull request whose head cannot report every required check.

A pull request merges only when the checks its head requires conclude green, and nothing
fails when they are never created. Every one of those checks is a job in `ci.yml` or
`pin-review.yml`, so a head that started neither has no required context at all: `main`'s
ruleset reads "Expected - waiting for status to be reported" for as long as the pull
request stays open, and no red row, no annotation and no issue says so. This repository has
had two of them - `584658e` on #318 and `f513254` on #315 - and the only thing that noticed
either was a reader scrolling the list.

So this lists the open pull requests and asks each head which workflow runs it carries,
through the Actions runs API filtered by that head's SHA. A run of `ci.yml` and a run of
`pin-review.yml` are the gate working. A head that started only one of the two is reported
too: the checks in the other wait for a status nothing sends, and the repair the first
wording gave - a dispatch of `ci.yml` - starts that half only, since `pin-review.yml` has no
`workflow_dispatch`. A run of any other workflow is not the gate either: a head whose runs
are all from `codeql.yml`, `security-scan.yml` or an audit still has no required context,
so it is reported like a head with no run at all. Judging the check runs alone could not
see that, because every workflow run posts check runs from the same `github-actions` app,
and the app says nothing about which workflow started the run.

A run can also exist and never start. GitHub holds every workflow on a pull request from a
fork until a maintainer approves it, and records the run as completed with the conclusion
`action_required`: it posts no check run, so the required checks wait just as they do when
no run exists, and the only repair is an approval, not a commit. Such a head is reported
with the approval named instead.

A head that landed a moment ago is the one way this is wrong: GitHub writes the run a few
seconds after the push that creates it. So a head younger than `--grace-minutes` (30 by
default) is printed as `early:` and not reported, and a later run judges the same commit,
which does not move.

Drafts are left out. A draft is not waiting to merge, so one nobody has asked to merge yet
would spend the issue on a state its author chose.

The request itself is not a verdict. A refused, unreachable or unreadable answer is printed
as `unknown:` and the run ends with `state: incomplete`, which is the line the workflow
reads to leave its issue open instead of closing it on silence. Nothing here fails a run
either: a pull request on a gate that never reports is a fault to tell someone about, not a
fault in the tree, so the last line is `state: complete` or `state: incomplete` and
`.github/workflows/main-health-audit.yml` files one issue from the `stalled: ` lines.

A head past the grace that did not start the gate is reported with the repair. A pull
request with merge conflicts is repaired first: GitHub does not start `pull_request`
workflows while the branch conflicts with `main`, so the finding says to merge `main`
into the branch or rebase it, not to push an empty commit. Once the branch merges
cleanly, a new pull request event starts both workflows, which an empty commit makes
because `ci.yml` and `pin-review.yml` both trigger on `pull_request` with no path filter.
A dispatch of `ci.yml` on the branch is named too, but it creates that half only:
`pin-review.yml` has no `workflow_dispatch`, so no hand start can create its run on an
existing head. A run held for approval is repaired by approving it instead: a
maintainer's approval starts it, and later runs on that branch start without one.

Usage:
    python Tools/check-pr-runs.py [--repo owner/name] [--grace-minutes 30]
"""

import argparse
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
# The ruleset audit owns the retry, the rate-limit test and the refusal wording this read
# uses, the way `Tools/check-main-health.py` and `Tools/check-verify-release.py` load it:
# one copy of the read is one place to fix, and `Tools/test_retry_drift.py` holds every
# copy equal to the others.
RULESET_AUDIT = HERE / "check-ruleset.py"
API = "https://api.github.com/repos/{repo}"
TIMEOUT = 30
# The two workflows every required context is a job in. A head needs a run of both, and a
# run of either only when it is not held for approval; a run of anything else leaves the
# required checks with nothing to report, which is the fault this watches for.
GATE_WORKFLOWS = (
    ".github/workflows/ci.yml",
    ".github/workflows/pin-review.yml",
)
# What GitHub records on a workflow run it holds until a maintainer approves it. The run is
# `completed` and posts no check run, so a head whose only gate run carries this conclusion
# is in the same state as one with no run at all: its required checks wait.
APPROVAL_CONCLUSION = "action_required"
# How old a head may be before a missing run is meant rather than early. GitHub writes the
# run a few seconds after the push, and no healthy branch waits half an hour for it; a
# shorter bound would report the push that started this audit before its own rows exist.
GRACE_MINUTES = 30.0
# The shape GitHub writes a commit date in.
STAMP = "%Y-%m-%dT%H:%M:%SZ"
# What one page of pull requests and of workflow runs holds, and how many pages are read at
# most. The ceiling keeps a repository that keeps answering full pages from looping
# forever; ten pages is a thousand rows, far past the open pull requests this watches, and
# far past the handful of workflows a single head starts.
PAGE_SIZE = 100
MAX_PAGES = 10
# Where GitHub hands a step a file whose Markdown it shows on the run's own page.
STEP_SUMMARY = "GITHUB_STEP_SUMMARY"

_LOADED = {}


class ReadError(Exception):
    """A read that could not say which workflows a pull request's head ran."""


def now():
    """The clock, in one place so a self-test can hold it still."""
    return datetime.now(timezone.utc)


def support(tool=RULESET_AUDIT):
    """`Tools/check-ruleset.py`, which owns the retry and the refusal wording.

    It is loaded by path because its name is not a Python identifier, the way
    `Tools/check-main-health.py` loads it. One copy of the read is the point: a second copy
    is a second place to fix, and that file's self-test already holds it in place.
    """
    key = str(tool)
    if key not in _LOADED:
        try:
            spec = importlib.util.spec_from_file_location("check_ruleset", tool)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except (OSError, ImportError, SyntaxError, AttributeError) as error:
            raise ReadError(f"could not load {Path(tool).name}: {error}") from error
        _LOADED[key] = module
    return _LOADED[key]


def detail_of(error):
    """The body GitHub sent with a refusal, flattened to one short line."""
    try:
        return " ".join(error.read().decode("utf-8", "replace").split())[:200]
    except (OSError, UnicodeDecodeError):
        return ""


def refused(url, error, support_module):
    """What a refused read means, with the reason the status alone cannot give.

    A 403 is two answers: a token without the permission this read needs, and GitHub's
    exhausted request quota. The quota is read first, so a rate limit is not reported as a
    missing permission that changing it could not fix.
    """
    detail = detail_of(error)
    said = f": {detail}" if detail else ""
    if error.code == 403 and support_module.rate_limited(error, detail):
        return (
            f"HTTP 403 reading {url}: GitHub rate-limited the request, so that pull "
            f"request's head was not judged{said}"
            f"{support_module.waiting(getattr(error, 'headers', None) or {})}. A token "
            "raises the quota, and the workflow passes `GITHUB_TOKEN`; this is not a "
            "permissions problem"
        )
    if error.code in (403, 404):
        return (
            f"HTTP {error.code} reading {url}: {detail or 'refused'}. This read needs "
            "`actions: read` for the workflow runs and `pull-requests: read` for the open "
            "pull requests; a token without them is refused, and a private repository "
            "needs one that can see it"
        )
    return f"HTTP {error.code} reading {url}: {detail or 'no body'}"


def api(repo, path, token=None):
    """One JSON answer from the repository API, with a transient failure retried."""
    url = API.format(repo=repo) + path
    module = support()
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "pull-request-runs",
        },
    )
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        body = module.retrieve(request, TIMEOUT)
        return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise ReadError(refused(url, error, module)) from error
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise ReadError(f"could not read {url}: {error}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReadError(f"could not parse the answer from {url}: {error}") from error


def open_pulls(repo, token=None):
    """Every open pull request the API lists, page by page, drafts included.

    Drafts are left out by `audit()` rather than here, so this answer is what the API said
    and the count the report prints is the list a reader sees. A page past the end is an
    empty list rather than an error, which is how the read learns it has reached the end;
    `MAX_PAGES` bounds a repository that keeps answering full pages.
    """
    pulls = []
    for page in range(1, MAX_PAGES + 1):
        answer = api(
            repo,
            f"/pulls?state=open&per_page={PAGE_SIZE}&page={page}",
            token,
        )
        if not isinstance(answer, list):
            raise ReadError(
                f"the API answered for {repo} with no pull request list on page {page}, "
                "so the open pull requests were not read"
            )
        pulls.extend(item for item in answer if isinstance(item, dict))
        if len(answer) < PAGE_SIZE:
            break
    return pulls


def pull_details(repo, number, token=None):
    """One pull request's current state, read from `/pulls/{number}`.

    The list endpoint leaves `mergeable` and `mergeable_state` empty, so the only way to
    tell a branch with conflicts from one that merges cleanly is to read the pull request
    itself. A pull request whose merge state is still being computed answers
    `mergeable: null`; only a clear `false` or the state `dirty` counts as a conflict.
    """
    answer = api(repo, f"/pulls/{number}", token)
    if not isinstance(answer, dict):
        raise ReadError(
            f"the API answered for pull request #{number} with no pull request object, "
            "so its merge conflicts were not read"
        )
    return answer


def runs_on(repo, sha, token=None):
    """Every workflow run the API reports for one commit, page by page.

    The filter is the commit's SHA, so this answers which workflows have started on that
    exact head. An empty list is a head nothing started on, which is the finding; a page
    short of `PAGE_SIZE` is the last one.
    """
    runs = []
    for page in range(1, MAX_PAGES + 1):
        answer = api(
            repo,
            f"/actions/runs?head_sha={sha}&per_page={PAGE_SIZE}&page={page}",
            token,
        )
        chunk = answer.get("workflow_runs") if isinstance(answer, dict) else None
        if not isinstance(chunk, list):
            raise ReadError(
                f"the API answered for {sha} with no workflow_runs list on page {page}, "
                "so its head was not judged"
            )
        runs.extend(run for run in chunk if isinstance(run, dict))
        if len(chunk) < PAGE_SIZE:
            break
    return runs


def run_path(run):
    """The workflow file that started a run, or "" when the answer carries none."""
    return str(run.get("path") or "")


def has_conflicts(pull):
    """True when GitHub reports that a pull request cannot merge because of conflicts."""
    if not isinstance(pull, dict):
        return False
    state = str(pull.get("mergeable_state") or "").lower()
    return pull.get("mergeable") is False or state == "dirty"


def awaiting_approval(run):
    """True when GitHub holds a run until a maintainer approves it.

    Such a run is recorded as `completed` with the conclusion `action_required`, and its
    status may carry the same word; either is enough. It has run no step and posted no
    check, so it is not the gate working however complete it looks.
    """
    return APPROVAL_CONCLUSION in (
        str(run.get("conclusion") or ""),
        str(run.get("status") or ""),
    )


def gate_state(runs):
    """(started, waiting): the gate workflows that ran, and those held for approval.

    A workflow counts as started once any of its runs is not held, so an approval that
    started one run clears a pair that also holds a stranded `action_required` run from
    before it.
    """
    started = set()
    waiting = set()
    for run in runs:
        path = run_path(run)
        if path not in GATE_WORKFLOWS:
            continue
        if awaiting_approval(run):
            waiting.add(path)
        else:
            started.add(path)
    return started, waiting - started


def head_date(repo, sha, token=None):
    """When the head commit landed: its committer date, read from the commit itself.

    The date is what the grace is measured from, because a head with no run has no
    timestamp of its own to be late by. It is the committer date rather than the PR's
    `updated_at`, since a comment moves that and the commit does not.
    """
    answer = api(repo, f"/commits/{sha}", token)
    commit = answer.get("commit") if isinstance(answer, dict) else None
    committer = commit.get("committer") if isinstance(commit, dict) else None
    stamp = str((committer or {}).get("date") or "")
    try:
        return datetime.strptime(stamp, STAMP).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError) as error:
        raise ReadError(
            f"the API answered for {sha} with no readable commit date "
            f"({stamp or 'none'}), so a head whose run has not appeared cannot be told "
            "from one whose run has not started"
        ) from error


def audit_settings(options):
    """The readers and timing for one audit, with the live API and clock as defaults."""
    options = options or {}
    return {
        "at": options.get("at") or now(),
        "read_pulls": options.get("read_pulls") or open_pulls,
        "read_runs": options.get("read_runs") or runs_on,
        "read_head": options.get("read_head") or head_date,
        "read_pull": options.get("read_pull") or pull_details,
        "grace": options.get("grace", GRACE_MINUTES),
    }


def pull_identity(pull):
    """(kind, value): skip a draft, report an unreadable head, or name one open pull."""
    if not isinstance(pull, dict) or pull.get("draft"):
        return "skip", None
    head = pull.get("head")
    if not isinstance(head, dict):
        return "unknown", (
            "the API answered with a pull request and no head, so one open pull "
            "request was not judged"
        )
    sha = str(head.get("sha") or "")
    number = pull.get("number")
    branch = str(head.get("ref") or "")
    if not sha or not isinstance(number, int):
        return "unknown", (
            f"the API answered with a pull request {number!r} and no readable head, "
            "so it was not judged"
        )
    return "open", (number, branch, sha)


def other_workflows(runs):
    """The workflows other than the gate that ran on one head."""
    paths = {
        run_path(run)
        for run in runs
        if run_path(run) and run_path(run) not in GATE_WORKFLOWS
    }
    return tuple(sorted(paths))


def judge_pull(repo, token, identity, settings):
    """(outcome, value) for one open pull request, or (None, None) when both gates ran."""
    number, branch, sha = identity
    try:
        runs = settings["read_runs"](repo, sha, token)
    except ReadError as error:
        return "unknown", str(error)
    started, waiting = gate_state(runs)
    missing = tuple(path for path in GATE_WORKFLOWS if path not in started)
    if not missing:
        return None, None
    try:
        landed = settings["read_head"](repo, sha, token)
    except ReadError as error:
        return "unknown", str(error)
    age = max((settings["at"] - landed).total_seconds(), 0.0) / 60.0
    if age < settings["grace"]:
        return "early", (number, branch, sha, age)
    other = other_workflows(runs)
    try:
        detail = settings["read_pull"](repo, number, token)
    except ReadError as error:
        return "unknown", str(error)
    return "finding", {
        "number": number,
        "branch": branch,
        "sha": sha,
        "age": age,
        "landed": landed,
        "missing": missing,
        "waiting": tuple(path for path in missing if path in waiting),
        "other": other,
        "conflict": has_conflicts(detail),
    }


def audit(repo, token=None, options=None):
    """(open count, findings, early, unknown): what the open pull requests show.

    `options` holds the optional readers and timing: `read_pulls`, `read_runs`,
    `read_head`, `read_pull`, `grace` and `at`. The readers are options so the self-test
    can hand it an answer without the network. A pull request is judged on the workflows
    its head started: a run of `ci.yml` and a run of `pin-review.yml` are the gate
    working, and either one missing is the finding once the head is past `grace`. A run
    held for approval counts as not started, since it posts no check. A finding past the
    grace also reads the pull request's merge state, so a branch with conflicts carries
    `conflict: True` for the repair wording. A head inside the grace is `early` and
    reported as such, because failing there would be this check racing GitHub. A read
    that fails for one pull request leaves that one `unknown` and the rest judged, since
    a fault is not less real for a second read that could not answer.
    """
    settings = audit_settings(options)
    findings = []
    early = []
    unknown = []
    try:
        pulls = settings["read_pulls"](repo, token)
    except ReadError as error:
        return 0, [], [], [str(error)]
    open_count = 0
    buckets = {"finding": findings, "early": early, "unknown": unknown}
    for pull in pulls:
        kind, value = pull_identity(pull)
        if kind == "skip":
            continue
        if kind == "unknown":
            unknown.append(value)
            continue
        open_count += 1
        outcome, result = judge_pull(repo, token, value, settings)
        if outcome:
            buckets[outcome].append(result)
    return open_count, findings, early, unknown


def name(path):
    """A workflow path as the finding names it: the file, not its directory."""
    return Path(path).name


def missing_phrase(missing, waiting):
    """How the gate workflows a head did not start read in one clause.

    One held run and one absent run is the mixed case: the held one is named as waiting
    for approval, and the other as no run at all, so neither is hidden behind the other.
    """
    held = [path for path in missing if path in waiting]
    absent = [path for path in missing if path not in waiting]
    if not absent:
        if len(held) == 1:
            return f"its {name(held[0])} run waiting for approval"
        return f"its {' and '.join(name(path) for path in held)} runs waiting for approval"
    if not held:
        if len(absent) == 1:
            return f"no run of {name(absent[0])}"
        return "no run of ci.yml or pin-review.yml"
    return (
        f"its {name(held[0])} run waiting for approval and no run of {name(absent[0])}"
    )


def stalled_line(finding):
    """What one pull request that cannot report its required checks reads as in the log.

    A conflicting pull request is repaired by resolving its conflicts with `main`: GitHub
    does not start `pull_request` workflows while the branch conflicts, so an empty commit
    cannot start them. A mergeable branch is repaired by a new pull request event, which
    an empty commit makes, and by a dispatch of `ci.yml` on it, which starts one of the
    two gate workflows only: `pin-review.yml` carries no `workflow_dispatch`, so nothing
    but a new commit can create its run on a head that already exists. A held run needs
    neither: a maintainer approves it from the pull request's Checks page, and later runs
    start on their own.
    """
    missing = finding["missing"]
    waiting = finding["waiting"]
    conflict = bool(finding.get("conflict"))
    started = tuple(path for path in GATE_WORKFLOWS if path not in missing)
    phrase = missing_phrase(missing, waiting)
    clause = f"has a run of {name(started[0])} but {phrase}" if started else f"has {phrase}"
    if waiting and not conflict:
        reason = (
            "GitHub holds a workflow run on a pull request from a fork until a maintainer "
            "approves it, and a held run posts no check, so the required checks in it "
            "will wait for a status nothing sends"
        )
        repair = (
            "Approve the run from the pull request's Checks page (Approve and run), and "
            "later runs on that branch start without approval"
        )
    elif conflict:
        if started:
            reason = (
                "its branch has merge conflicts with `main`, so GitHub does not start the "
                f"gate workflows and `main`'s required checks in {name(missing[0])} will "
                "wait for a status nothing sends"
            )
        else:
            reason = (
                "its branch has merge conflicts with `main`, and GitHub does not start "
                "`pull_request` workflows while a pull request has merge conflicts, so "
                "`main`'s required checks on it will wait for a status nothing sends"
            )
        repair = (
            "Resolve the merge conflicts with `main` (merge `main` into that branch or "
            "rebase it) and push: an empty commit does not start the workflows while the "
            "branch has conflicts, and a dispatch of `.github/workflows/ci.yml` starts "
            "that half only and cannot clear the conflict"
        )
    else:
        if started:
            reason = (
                "both workflows report required checks, so `main`'s required checks in "
                f"{name(missing[0])} will wait for a status nothing sends"
            )
        else:
            reported = (
                f"its {len(finding['other'])} workflow run(s) came from other workflows "
                f"({', '.join(name(path) for path in finding['other'])})"
                if finding["other"]
                else "it has no workflow run at all"
            )
            reason = (
                f"{reported}, so `main`'s required checks on it will wait for a status "
                "nothing sends"
            )
        repair = (
            "Push a commit to that branch (an empty one is enough), which starts both "
            "workflows; a dispatch of `.github/workflows/ci.yml` on it starts that half "
            "only, since `pin-review.yml` has no `workflow_dispatch`"
        )
    return (
        f"pull request #{finding['number']} ({finding['branch'] or 'no branch'}) at "
        f"{finding['sha'][:7]} {clause} {finding['age'] / 60.0:.1f}h after that head "
        f"landed ({finding['landed'].strftime(STAMP)}): {reason}. {repair}"
    )


def summary(lines):
    """Append the report to the run's step summary.

    A summary that cannot be written warns.
    """
    where = os.environ.get(STEP_SUMMARY)
    if not where:
        return
    try:
        with open(where, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError as error:
        print(f"::warning::could not write the step summary: {error}", file=sys.stderr)


def report(open_count, findings, early, unknown, grace=GRACE_MINUTES):
    """Print every line, write the summary, and return 0.

    A finding goes out as one `stalled: ` line — the prefix the workflow greps — and as a
    `::warning` annotation, which the runner shows on the check run where a reader without
    a token can see it. The `early` and `ok` lines are printed too, so a green run says
    which pull requests were judged and why a young one was left alone. The last line is
    the state the workflow's issue step reads: `complete` only when every open pull request
    was read, since a read that could not answer is not a clear.
    """
    lines = []
    for finding in findings:
        line = stalled_line(finding)
        print(f"stalled: {line}")
        print(
            f"::warning title=pull request whose head cannot report every required check"
            f"::{line}"
        )
        lines.append(f"- {line}")
    for number, branch, sha, age in early:
        line = (
            f"pull request #{number} ({branch or 'no branch'}) at {sha[:7]} has not "
            f"started both ci.yml and pin-review.yml yet, {age:.1f}m after its head "
            f"landed, inside the {grace:g}m grace this check gives GitHub to write them"
        )
        print(f"early: {line}")
        lines.append(f"- {line}")
    for problem in unknown:
        print(f"unknown: {problem}")
        lines.append(f"- unknown: {problem}")
    if not findings and not unknown:
        print(
            f"ok: every head of the {open_count} open pull request(s) started both "
            "ci.yml and pin-review.yml, and no gate run waits for approval"
        )
    state = "incomplete" if unknown else "complete"
    print(f"state: {state}")
    summary(lines)
    return 0


def main(arguments=None):
    parser = argparse.ArgumentParser(
        description="Report an open pull request whose head cannot report its checks."
    )
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY") or "",
        help="owner/name, default GITHUB_REPOSITORY",
    )
    parser.add_argument(
        "--grace-minutes",
        type=float,
        default=GRACE_MINUTES,
        help=f"how old a head may be before a missing run is a finding "
        f"({GRACE_MINUTES:g} by default)",
    )
    options = parser.parse_args(arguments)
    token = os.environ.get("GITHUB_TOKEN") or None
    if not options.repo:
        print(
            "unknown: no repository is named: pass --repo owner/name or set "
            "GITHUB_REPOSITORY, so no open pull request was read"
        )
        print("state: incomplete")
        return 0
    count, findings, early, unknown = audit(
        options.repo, token, {"grace": options.grace_minutes}
    )
    return report(count, findings, early, unknown, grace=options.grace_minutes)


if __name__ == "__main__":
    sys.exit(main())
