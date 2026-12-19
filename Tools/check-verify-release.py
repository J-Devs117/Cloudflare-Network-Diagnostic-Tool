#!/usr/bin/env python3
"""Fail when a published release has no green `verify-release.yml` run behind it.

The publishing job proves the archive before it uploads it, and `verify-release.yml`
proves the bytes GitHub then serves: it downloads the published assets again and applies
`Tools/check-release-assets.sh` to them. That run is what stands between a truncated
upload, a replaced asset or a checksum that matches nothing and a user who downloads it.

Nothing used to start it. `release.yml` publishes with the run's `GITHUB_TOKEN`, GitHub
suppresses every event that token creates, so `release: published` fired for nobody: v1.0.1
went live with no verification run behind it and its bytes were only read once a run was
dispatched by hand. The publishing job now dispatches the verifier itself, but that closed
one hole and left three:

- a refused dispatch fails the publishing job *after* the release is live, so the tag is
  published and unverified with a red row nobody connects to the release;
- a release published anywhere else — the GitHub UI, `gh release create`, a draft flipped
  by hand — starts the verifier through `release: published`, which is fine, but nothing
  confirms it did;
- a verification that runs and concludes `failure` is a red run on a tag. No required
  check reads it: `main-health-audit.yml` judges the check runs on the tip of `main`, and
  a tag's runs are not on that tip. A release with bad bytes would sit there green apart
  from a row in a list nobody watches.

So this asks, once per published release: is there a run of the verifier, created at or
after the release was published, whose two verification jobs both concluded `success`? If
there is not, the release is reported, and the report says which of the three it is — no
run at all, or the conclusions of the runs that did arrive — because "never asked" and
"asked and failed" need different fixes. A workflow's own conclusion is not enough: both
verification jobs can pass and then a report or reconcile job can fail on an issue-history
read, leaving the workflow unsuccessful even though the bytes were checked. For a run that
did not conclude `success`, this reads its jobs and accepts the run only when both
`VERIFICATION_JOBS` concluded `success`; a failed jobs read fails the audit rather than
guessing that the bytes were unchecked.

Drafts are skipped: a draft is not served to anyone, and it becomes a published release
when it is flipped, which is when it starts being judged. Prereleases are judged: their
assets are downloadable by anyone who asks, which is the whole reason the verifier exists.
A release is judged from the day it was published, with no exemption list, because an
exemption is a hole nobody re-reads: a release older than this audit that has no
verification run is a real unverified release, and the fix is to dispatch the verifier for
its tag (the workflow checks out the default branch, so the current verifier applies to a
release cut before a fix).

The tag is not compared with the run's ref. The verifier is dispatched on the default
branch on purpose, so a release's verification run carries `refs/heads/main` rather than
the tag; matching them would report every release this repository verifies itself. Instead
the workflow sets `run-name` to `Verify release <tag>`, and the API returns that exact
value as `display_title`; a run counts only when its display title matches the release
tag. That binds a run to the release it inspected. It must also have been created at or
after the publish. Timestamps are second-precision, so a run created in the same second
counts — the dispatch happens after the publishing step has finished, so it is still after
the publish.

The list is newest first, and `--max-releases` (ten by default) keeps the audit a handful
of requests: each release costs one runs read, plus a jobs read for each non-success run
newer than the newest successful workflow conclusion, and a repository with a hundred
releases would make the audit slow enough to be dropped rather than fixed. Releases past
the limit are not judged, which the report says rather than leaving the reader to assume
they were.

A read that fails fails the audit. A run that cannot say whether a release was verified has
not judged it, and exiting zero would claim something it never saw. The retry, the
rate-limit test and the refusal message are `Tools/check-ruleset.py`'s, imported rather
than copied: that file asks the same API the same way, and `Tools/test_retry_drift.py`
holds every copy of the retry equal, so a third would be a third fix to land.

This is not part of `Validate`: it asks the network, and a pull request's run must judge
the releases that exist rather than whatever the repository published since. The scheduled
audit `.github/workflows/verify-release-audit.yml` runs it on every push to `main`, daily
and on demand, and files an issue when it fails; `Tools/test_check_verify_release.py` pins
these rules offline, with the shapes the API returns.

Usage:
    python Tools/check-verify-release.py [--repo owner/name] [--max-releases 10]
"""

import argparse
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple, Optional

import observed_at

HERE = Path(__file__).resolve().parent
RULESET_AUDIT = HERE / "check-ruleset.py"
# The verifier's file name, which is how its runs are read: the API takes the workflow
# file rather than a name, so this is also what a rename would have to change here.
VERIFIER = "verify-release.yml"
# The two jobs whose conclusions prove the published bytes were checked. A workflow
# conclusion can be failure or cancelled after both passed, when report or reconcile fails
# on an issue-history read, so those runs are judged by these job names instead of the
# workflow's own conclusion. `Tools/check-workflows.py` pins the names in the workflow.
VERIFICATION_JOBS = (
    "Verify published assets",
    "Verify published assets (Windows)",
)
RUNNING_STATUSES = ("queued", "in_progress", "waiting", "requested", "pending")
RUN_TITLE_PREFIX = "Verify release "
API = "https://api.github.com/repos/{repo}"
TIMEOUT = 30
# One page of releases or runs, and how many pages are walked at most. The ceiling is what
# keeps a repository that keeps answering full pages from looping forever; ten pages is a
# thousand releases, far past any list this repository is likely to hold. A runs list that
# still holds a full page at the ceiling fails closed: the tag title is filtered here, so a
# capped answer cannot prove that no run for the tag exists on a page not read.
PAGE_SIZE = 100
MAX_PAGES = 10
# How many published releases are judged unless `--max-releases` says otherwise. Each one
# costs a runs read, so a hundred releases would make the audit slow enough to be dropped
# rather than read; the newest are the ones a reader can still act on.
DEFAULT_MAX_RELEASES = 10
# The shape GitHub writes a release's `published_at` and a run's `created_at` in. Both are
# UTC and second-precision, which is why a run created in the publish's own second counts.
STAMP = "%Y-%m-%dT%H:%M:%SZ"

_LOADED = {}


class ReadError(Exception):
    """A read that could not say whether a release was verified, so nothing was judged."""


class Release(NamedTuple):
    """One published release, as much of it as this audit judges."""

    tag: str
    published: datetime
    url: str
    prerelease: bool


class Run(NamedTuple):
    """One run of the verifier for a release's tag created after it was published."""

    created: datetime
    conclusion: str
    url: str
    run_id: str = ""
    title: str = ""


class Verdict(NamedTuple):
    """One release, the runs that could belong to it, and the one that verified it."""

    release: Release
    runs: tuple
    winner: Optional[Run]


def support(tool=RULESET_AUDIT):
    """`Tools/check-ruleset.py`, which owns the retry and the rate-limit message.

    It is loaded by path because its name is not a Python identifier, the way
    `Tools/check-main-health.py` loads it for the same two things. One copy of the retry
    is the point: a second copy is a second place to fix, and `Tools/test_retry_drift.py`
    is what holds the copies equal.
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


def stamp(text):
    """A GitHub timestamp as an aware datetime, or `None` when it is missing or odd.

    A timestamp that does not parse is not a time this audit can compare, so the caller
    decides what to do with it: a release whose publish time cannot be read cannot be
    judged, and a run whose creation time cannot be read cannot be counted.
    """
    try:
        return datetime.strptime(str(text), STAMP).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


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
            f"HTTP 403 reading {url}: GitHub rate-limited the request, so no release was "
            f"judged{said}"
            f"{support_module.waiting(getattr(error, 'headers', None) or {})}. A token "
            "raises the quota, and the workflow passes `GITHUB_TOKEN`; this is not a "
            "permissions problem"
        )
    if error.code in (403, 404):
        return (
            f"HTTP {error.code} reading {url}: {detail or 'refused'}. This read needs "
            "`contents: read` for the releases and `actions: read` for the verifier's "
            "runs; a token without them is refused, and a private repository needs one "
            "that can see it"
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
            "User-Agent": "verify-release-audit",
        },
    )
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        body = module.retrieve(request, TIMEOUT)
        return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as error:
        observed_at.record(error.headers)
        raise ReadError(refused(url, error, module)) from error
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        raise ReadError(f"could not read {url}: {error}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReadError(f"could not parse the answer from {url}: {error}") from error


def releases(repo, token=None, read=None):
    """Every published release, newest first, page by page.

    A draft is left out rather than judged: it is not served to anyone, and it is judged
    from the moment it is published, which is the next run. A release whose `published_at`
    cannot be read is a `ReadError` rather than a skip, because skipping it would report a
    green audit over a release nothing could judge.
    """
    read = read or api
    found = []
    for page in range(1, MAX_PAGES + 1):
        answer = read(
            repo, f"/releases?per_page={PAGE_SIZE}&page={page}", token
        )
        if not isinstance(answer, list):
            raise ReadError(
                f"the API answered for the releases in {repo} with no list on page "
                f"{page}, so no release was judged"
            )
        for entry in answer:
            if not isinstance(entry, dict):
                continue
            if entry.get("draft"):
                continue
            tag = str(entry.get("tag_name") or "")
            moment = stamp(entry.get("published_at"))
            if not tag:
                raise ReadError(
                    f"the API answered for a release in {repo} with no tag name, so it "
                    "cannot be named in a report"
                )
            if moment is None:
                raise ReadError(
                    f"release {tag} in {repo} has no readable published_at "
                    f"({entry.get('published_at') or 'none'}), so whether a run came "
                    "after it cannot be measured"
                )
            found.append(
                Release(
                    tag,
                    moment,
                    str(entry.get("html_url") or ""),
                    bool(entry.get("prerelease")),
                )
            )
        if len(answer) < PAGE_SIZE:
            break
    return found


def run_title(tag):
    """The workflow run name that binds a verification to one release tag."""
    return f"{RUN_TITLE_PREFIX}{tag}"


def runs_after(repo, published, tag, token=None, read=None):
    """Every run of the verifier for `tag` placed at or after `published`.

    The verifier is dispatched on the default branch, so its ref is never the tag; its
    top-level `run-name` carries the exact tag and the API returns it as `display_title`.
    The API's `created` filter is a request, not a promise — the returned runs are compared
    with the publish time again, so a run answered for an earlier release is not counted.
    A run whose display title names another tag is not proof for this release.
    """
    read = read or api
    created = urllib.parse.quote(published.strftime(STAMP), safe="")
    found = []
    for page in range(1, MAX_PAGES + 1):
        answer = read(
            repo,
            f"/actions/workflows/{VERIFIER}/runs?per_page={PAGE_SIZE}"
            f"&created=%3E%3D{created}&page={page}",
            token,
        )
        chunk = answer.get("workflow_runs") if isinstance(answer, dict) else None
        if not isinstance(chunk, list):
            raise ReadError(
                f"the API answered for {VERIFIER}'s runs in {repo} with no workflow_runs "
                f"list on page {page}, so no release was judged"
            )
        for entry in chunk:
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("display_title") or "")
            if title != run_title(tag):
                continue
            moment = stamp(entry.get("created_at"))
            if moment is None or moment < published:
                continue
            found.append(
                Run(
                    moment,
                    str(entry.get("conclusion") or "")
                    or str(entry.get("status") or "not concluded"),
                    str(entry.get("html_url") or ""),
                    str(entry.get("id") or ""),
                    title,
                )
            )
        if len(chunk) < PAGE_SIZE:
            break
    else:
        raise ReadError(
            f"the API answered with at least {MAX_PAGES * PAGE_SIZE} runs of {VERIFIER} "
            f"since {published.strftime(STAMP)}, which is the page limit; a run for {tag} "
            "may be on a page this audit did not read, so no release was judged"
        )
    return found


def verification_jobs_passed(repo, run, token=None, read=None):
    """Whether both verification jobs in `run` concluded `success`.

    Used when the workflow run did not conclude `success`: report or reconcile can fail on
    an issue-history read after both verification jobs passed. A missing job list, a missing
    job name, a non-success conclusion or a failed read is never read as verified. A read
    failure raises `ReadError` so the audit fails closed instead of guessing.
    """
    read = read or api
    if not run.run_id:
        raise ReadError(
            f"run {run.url or 'after the publish'} has no id, so its verification jobs "
            "cannot be read and no release was judged"
        )
    answer = read(
        repo,
        f"/actions/runs/{run.run_id}/jobs?per_page={PAGE_SIZE}&filter=latest&page=1",
        token,
    )
    jobs = answer.get("jobs") if isinstance(answer, dict) else None
    if not isinstance(jobs, list):
        raise ReadError(
            f"the API answered for run {run.url or run.run_id}'s jobs with no jobs "
            "list, so no release was judged"
        )
    conclusions = {}
    for job in jobs:
        if not isinstance(job, dict):
            continue
        name = str(job.get("name") or "")
        if name in VERIFICATION_JOBS:
            conclusions[name] = str(job.get("conclusion") or "") or str(
                job.get("status") or "not concluded"
            )
    return all(conclusions.get(name) == "success" for name in VERIFICATION_JOBS)


def verified_runs(repo, runs, token=None, read=None):
    """The run URLs whose verification jobs both concluded success.

    A run whose workflow concluded `success` needs no jobs request. For the rest, a run
    older than the newest successful workflow conclusion cannot replace it; remaining
    non-success runs are read newest first and the newest one with both verification jobs
    green is enough. A jobs read that fails for a candidate does not discard a successful
    workflow conclusion already in `passed`; without one, no proof is available and the
    read error propagates so the audit fails closed.
    """
    passed = {run.url for run in runs if run.conclusion == "success"}
    newest = max((run.created for run in runs if run.url in passed), default=None)
    candidates = [
        run
        for run in runs
        if run.url not in passed
        and run.conclusion not in RUNNING_STATUSES
        and (newest is None or run.created > newest)
    ]
    error = None
    for run in sorted(candidates, key=lambda item: item.created, reverse=True):
        try:
            if verification_jobs_passed(repo, run, token, read):
                passed.add(run.url)
                break
        except ReadError as exc:
            if passed:
                break
            error = exc
    if not passed and error is not None:
        raise error
    return passed


def judge(release, runs, verified=None):
    """The run that verified `release`, or `None` when no run after the publish passed.

    A red run does not count, but it is kept: the report names the conclusions, so a
    release whose verifier failed reads differently from one that was never asked. A run
    whose workflow conclusion is not `success` counts when `verified` holds its URL,
    which `verified_runs` obtains from both verification jobs' own conclusions.
    """
    if verified is None:
        verified = {run.url for run in runs if run.conclusion == "success"}
    winner = None
    for run in runs:
        if run.url in verified:
            # The newest verified run is the one to name: a release verified twice (a
            # re-run after a fixed check) should point at the run that stands.
            if winner is None or run.created >= winner.created:
                winner = run
    return Verdict(release, tuple(runs), winner)


def audit(repo, token=None, max_releases=DEFAULT_MAX_RELEASES, read=None):
    """(verdicts, problems); a failed release read leaves the other verdicts intact.

    The reader is a parameter so the self-test can hand it an answer without the network,
    and so the same function can judge a repository other than this one.
    """
    if max_releases < 0:
        return [], [
            f"--max-releases takes a whole number of releases, not {max_releases}"
        ]
    read = read or api
    try:
        found = releases(repo, token, read)[:max_releases]
    except ReadError as error:
        return [], [str(error)]
    verdicts = []
    problems = []
    for release in found:
        try:
            runs = runs_after(repo, release.published, release.tag, token, read)
            verdicts.append(
                judge(release, runs, verified_runs(repo, runs, token, read))
            )
        except ReadError as error:
            problems.append(str(error))
    return verdicts, problems


def summary_of(verdict):
    """The runs that came after the publish, as one phrase for a report line."""
    if not verdict.runs:
        return "no run of the verifier for this tag was created after the publish"
    listed = ", ".join(
        f"{run.conclusion} at {run.created.strftime(STAMP)}" for run in verdict.runs
    )
    return f"{len(verdict.runs)} run(s) after the publish concluded: {listed}"


def dispatch_hint(tag):
    """What to run to fix an unverified release, in the workflow's own vocabulary."""
    return f"gh workflow run {VERIFIER} -f tag={tag}"


def report(repo, verdicts, problems):
    """Print every verdict and the summary; return the exit status.

    A `FAIL: ` line goes to stderr for each unverified release, which is what the
    workflow's issue carries; the passes and the summary go to stdout, so a green run
    still names the releases it judged rather than only saying nothing failed.
    """
    verified = 0
    unverified = []
    for verdict in verdicts:
        release = verdict.release
        if verdict.winner is not None:
            verified += 1
            if verdict.winner.conclusion == "success":
                line = (
                    f"ok release {release.tag}: {VERIFIER} concluded success on "
                    f"{verdict.winner.url or 'its run'} "
                    f"({verdict.winner.created.strftime(STAMP)}, after the publish at "
                    f"{release.published.strftime(STAMP)})"
                )
            else:
                line = (
                    f"ok release {release.tag}: both {VERIFIER} verification jobs "
                    f"concluded success on {verdict.winner.url or 'its run'} "
                    f"(workflow concluded {verdict.winner.conclusion}; "
                    f"{verdict.winner.created.strftime(STAMP)}, after the publish at "
                    f"{release.published.strftime(STAMP)})"
                )
            print(line)
        else:
            unverified.append(release.tag)
            print(
                f"FAIL: release {release.tag} (published "
                f"{release.published.strftime(STAMP)}) has no green verification run "
                f"created after it: {summary_of(verdict)}; the bytes GitHub serves for "
                f"this tag were never checked — run `{dispatch_hint(release.tag)}` and "
                f"let the next audit confirm it ({release.url or 'no release url'})",
                file=sys.stderr,
            )
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if unverified:
        print(
            f"{len(unverified)} of {len(verdicts)} published release(s) in {repo} have no "
            f"green verification run created after their publish: "
            f"{', '.join(unverified)}",
            file=sys.stderr,
        )
    if problems or unverified:
        return 1
    print(
        f"ok {len(verdicts)} published release(s) in {repo}: each has a green "
        "verification run created after its publish"
    )
    return 0


def main(argv=None):
    observed_at.reset()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY"),
        help="owner/name; defaults to $GITHUB_REPOSITORY, which a workflow sets",
    )
    parser.add_argument(
        "--max-releases",
        type=int,
        default=DEFAULT_MAX_RELEASES,
        help=(
            "how many published releases to judge, newest first "
            f"(default {DEFAULT_MAX_RELEASES})"
        ),
    )
    args = parser.parse_args(argv)

    if not args.repo:
        print(
            "FAIL: no repository: pass --repo owner/name, or set $GITHUB_REPOSITORY, "
            "which a workflow already sets",
            file=sys.stderr,
        )
        return 1
    token = os.environ.get("GITHUB_TOKEN") or None
    verdicts, problems = audit(args.repo, token, args.max_releases)
    return report(args.repo, verdicts, problems)


if __name__ == "__main__":
    sys.exit(main())
