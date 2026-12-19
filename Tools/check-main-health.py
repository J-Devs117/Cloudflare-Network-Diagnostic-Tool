#!/usr/bin/env python3
"""Fail when a check `main` requires is red, or absent, on the tip of `main`.

`main` is the branch every merge lands on, and the required checks are the gate that let
them land. A pull request with a red required check cannot merge, but nothing watched the
branch itself: a push that leaves `Validate` red, or a `Lint` step that broke after the
merge, is a red `main` until somebody pushes a repair. On 2026-12-03 it happened twice —
`68811c5` carried both `Validate` legs red and `b01f932` carried `Lint` red — and the only
thing that noticed either was a reader of the Actions tab.

This asks GitHub what the tip of `main` reports, one check at a time, and fails when a
check named in `REQUIRED_CONTEXTS` or `REVIEW_CHECK` — the one list
`Tools/check-workflows.py` holds and `Tools/check-ruleset.py` already compares the stored
ruleset with — concluded in a failure state:

- `failure`, `cancelled`, `timed_out`, `action_required`, `startup_failure` and `stale`
  are red; `cancelled` is included because a run cancelled by a shared concurrency group
  is how `main` went red on 2026-12-02 without a failing test;
- `success`, `neutral` and `skipped` are not, since GitHub itself counts `skipped` as a
  success for a required check and one of these checks is skipped beside a red one that
  is required too;
- any other completed conclusion is red as well: an unrecognised word is not a pass, and
  an audit that guessed at one would be the silence this exists to break.

Every required context is a job in `ci.yml` or `pin-review.yml`, so GitHub Actions reports
all of them, and only a run whose `app.slug` is `github-actions` is judged. A check run is
named by the app that posted it, and another app can post one under a required name, so a
stranger's newer run must not decide the verdict in either direction: hiding a red or
faking a green. A context whose only run came from another app is missing, and the finding
names that app, so a wrong slug shows itself rather than reading as a check nobody reports.

It reads the tip for the required judgment: a tip that is green now is not the fault this
audit is for. The streak notice below is the one part that reads a window of commits, and
only to name a check that is red across it.

A check that has not reached a verdict is red too, once the tip has had time to produce
one. A required context with no check run from GitHub Actions is a merge gate waiting for
a status nothing will report — a workflow renamed or its job deleted, while
`REQUIRED_CONTEXTS` and the stored ruleset still list the old name — and one still queued
or in progress is the same wait with a run that never concludes. Neither is a fault in the
first minutes: a push to `main` starts this audit before its own checks exist, so failing
at once would turn the audit red on every healthy merge. So both are measured from when
the tip landed (`commit.committer.date`, which exists even for a context with no run that
counts, unlike a check run's own timestamps) and fail past `GRACE_MINUTES`, thirty by
default and `--grace-minutes` on the command line. Today's tip of `main` is fully reported
within a few minutes of landing, so the grace is many times what a healthy branch needs.
The counts are printed either way, so a context that never reported is named before it is
a fault as well as after.

A passing run also says what it judged, because passing is not the same as judging every
check: the grace window lets a run exit 0 with a required context still queued or not
reported at all. Its last line is `state: complete` when every required context was judged
and `state: partial` when some were tolerated as early, and the workflow's closer reads
that line so its comment claims only what the run saw — every required check passed, or
nothing concluded red while some were still pending or missing.

The required list is not the whole picture. A check nobody requires can be red on every
recent commit: this repository's two `Workers Builds` runs conclude `failure` on each of
them, because the build fails before it reads a byte of the repository, and since neither
is required it blocks nothing and `judge()` never looks at it. So the audit also reads
the newest `HISTORY` commits of `main` (five) and their check runs, and names a
non-required check that concluded red on every one of those commits that reported it,
with the app that reported it and how many of the window's commits it covered. One
commit is not a streak: a check has to have concluded on at least two of them, because one
merge can carry a broken check without that being the state of the branch, and a check
still queued or in progress is not counted at all, because a run that has not concluded
is neither red nor green: one still queued on the newest commit keeps the streak the
commits behind it carry. The newest run of each name on each commit decides, as it does
on the tip, so a re-run that went green clears the streak.
The notice also says when every run reported a zero-second duration, with the duration
that was measured rather than a claim about what the run did: a zero-second duration is
what the timestamps say, and the run's own log is where the reason is. The report does
not fail the audit: the check cannot gate a merge, and no push to this repository can
repair a build that fails before the checkout, so failing would leave `main` health
permanently red over the exact condition this paragraph exists to tell apart from a real
red. The same notices are appended to the run's step summary when GitHub provides one,
and so is every finding that fails the audit, because a run's log is read by nobody who
was not already looking for a failure and the summary sits on the run's own page; a
summary that cannot be written is a warning, not a failure. Each notice, and each
`escalate: ` line below, is also printed as a GitHub `::notice` or `::warning` command,
which the runner turns into an annotation on the check run: both are then read on the
run's page and through the check run's annotations endpoint, neither of which needs a
token, where the log the same line also lands in is the half a reader has to be signed
in for. GitHub keeps ten annotations of each level on a step, so a repository with more
streaks than that has the rest in the log and the summary.

That notice has a deadline, because a sentence printed on every run is one a reader learns
to skip. The audit dates the oldest commit that concluded the check red: it walks back
from the window while each commit ran it red. A commit that concluded it green, or that ran
other checks without this one, ends that walk, because the streak may have begun there. A
commit whose run is still queued gives no date and ends nothing, and so does a commit that
ran no check at all: a run that concluded nothing cannot say the check was red there, and
neither can a commit GitHub started no run for, which is why such a commit must not reset a
deadline the way a green one does. Once that date is older than `DEADLINE_DAYS` (seven,
`--deadline-days`), the check is escalated instead of noticed: it prints an `escalate: ` line
and `.github/workflows/main-health-audit.yml` files one issue for it,
found by its title, so the runs either cron asks for still file one issue rather than a
comment per run. A run that prints no such line closes it, so an issue
left behind by a check that went green does not read as current.

The walk is not bounded by the listing the window came from. A repository that lands more
than a listing's worth of commits inside the deadline would otherwise never date a streak
past it: this one lands a hundred commits a day and a half, and a walk that stopped at
its first page dated a four-day streak as a few hours old, so the escalation could never
fire on the repository the deadline exists for. So the walk reads the next page of commits
when the one it has runs out, one read per commit walked, shared by every check red on
that commit, and one listing read per `COMMIT_PAGE` commits, and it stops for a check at
the first commit that concluded it green or did not report it, or at `WALK_LIMIT`
commits, so a check red since the repository began cannot cost a read per commit that has
ever landed. It walks to that boundary rather than stopping once the date reached is old
enough to escalate,
because a commit's date is when it was written, not when it landed: this branch carries a
commit dated 2026-11-28 that merged in December, so stopping at the first old date would
date a four-day streak as ten. A walk that reaches `WALK_LIMIT` is *at least* that old
and the report says so. The listings carry every
commit's committer date, so dating the streak reads nothing new; a listing that carries no
date for the commit the walk reached leaves the notice as it was, with a warning and the
same `walk: ` line, because a streak with no date can never reach the deadline and the
run's silence over it is no clear. A read that fails inside the walk is the
same best effort: the notices keep the dates the walk had reached, with a warning naming
the read, rather than failing a tip whose required checks were judged, and the run prints
one `walk: ` line so the workflow leaves the deadline issue open on it. Every page of that
listing asks for the tip the audit already judged, so a push between two pages cannot
shift the boundary and hand the walk a commit it has already read. The walk also has a
wall-clock budget inside the job's ten minutes: when it runs out the walk stops where it
is and warns, and the notices keep the dates it reached, rather than a slow API leaving
the runner to cancel the job before the audit printed anything. That budget holds back the
worst case of one read with every retry it is allowed, because the clock is read before a
read rather than during one: the read the walk starts last can still time out and retry,
and the room kept for it is what keeps that read inside the ten minutes too. A commit's
runs can take up to `MAX_PAGES` pages, so each page asks that clock before it is
requested: a slow page cannot spend the room on the pages behind it, and a walk cut there
stops where it is with the dates it reached. A walk that
stops on that budget has not dated a streak past the deadline it stopped short of, so it
prints one `walk: ` line, and `.github/workflows/main-health-audit.yml` leaves its
deadline issue open on that line rather than reading a run that escalated nothing as a
clear. A walk stopped by a failed read prints the same line, because it has not dated a
streak past the deadline either. This still
does not fail the audit:
the check cannot gate a merge, and no push to this repository can repair a build that
fails before it reads the tree, so the escalation asks an integration's owner to fix or
retire it rather than turning a healthy `main` red.

A read that fails fails the audit, with the exception above: a walk that could not date a
streak leaves its notice as it stands instead of failing a tip it already judged. A run
that cannot say whether `main` is green has not judged it, and exiting zero would claim
something it never saw. The retry, the rate-limit
test and the required checks are `Tools/check-ruleset.py`'s, imported rather than copied:
that file already asks the same API the same way, and `Tools/test_retry_drift.py` holds
every copy of the retry equal to the others, so a third would be a third fix to land.

This is not part of `Validate`. It asks the network, and a pull request's run must judge
the commit under test rather than whatever `main` currently is — otherwise every pull
request turns red whenever `main` does. `.github/workflows/main-health-audit.yml` runs it
on every push to `main` and on demand, and files an issue when it fails; its header dates
what its declared cron had produced, and `Tools/check-audit-runs.py` prints the current
count of `schedule` runs on every run. `Tools/test_check_main_health.py` pins these rules
offline, with the shapes the API returns.

Usage:
    python Tools/check-main-health.py [--repo owner/name] [--grace-minutes 30]
        [--deadline-days 7]
"""

import argparse
import importlib.util
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple, Optional

import observed_at

HERE = Path(__file__).resolve().parent
RULESET_AUDIT = HERE / "check-ruleset.py"
DEFAULT_BRANCH = "main"
API = "https://api.github.com/repos/{repo}"
TIMEOUT = 30
# What a required check has to have concluded to count as green. Everything else that is
# completed is red, a conclusion this file has never seen included: it is not a pass, and
# guessing at one would restore the silence this audit exists to break.
PASSING_CONCLUSIONS = frozenset({"success", "neutral", "skipped"})
# The app that reports every required context: `ci.yml`'s jobs and `pin-review.yml`'s job
# are all GitHub Actions jobs, and GitHub's own app carries this slug on each run. It is
# the slug rather than a display name, and the `app` object is GitHub's record of who sent
# the run, so a check reported under a required name by anything else is not the gate.
REQUIRED_APP = "github-actions"
# The one status whose conclusion means anything; everything else is still running.
COMPLETED = "completed"
# Where GitHub hands a step a file whose Markdown it shows on the run's own page.
STEP_SUMMARY = "GITHUB_STEP_SUMMARY"
# How many annotations one level may carry on a step: GitHub keeps ten and drops the rest,
# so a repository with more streaks than that has the remainder in the log and the summary.
ANNOTATION_LIMIT = 10
# The titles of the two annotations the report writes. The colon is text here: `annotate()`
# escapes it, so it cannot start a property of its own.
STREAK_TITLE = "main health: a non-required check is red on every recent commit"
DEADLINE_TITLE = "main health: a non-required check is past its deadline"
# How long a commit may sit on the tip with a required context not reported or not
# concluded before that is a finding. A push starts this audit before its own checks
# exist, and a healthy `main` reports every required context within a few minutes, so
# half an hour is many times what a healthy tip needs and short enough that a gate which
# nothing reports is named the same morning rather than the next day.
GRACE_MINUTES = 30.0
# The shape GitHub writes a commit date in.
STAMP = "%Y-%m-%dT%H:%M:%SZ"
# What one page of check runs holds, and how many pages are walked at most. The ceiling
# is what keeps a repository that keeps answering full pages from looping forever; ten
# pages is a thousand runs, far past any commit this audit watches, even with every re-run
# the read now sees.
PAGE_SIZE = 100
MAX_PAGES = 10
# How many recent commits the streak notice reads. Five is enough for a check that has
# been red since it landed to stand out, and small enough that the read stays a handful
# of requests beside the one that judges the tip.
HISTORY = 5
# How many of those commits a check must have reported on before it is called a streak.
# One commit is not one: a single merge can carry a broken check while the branch is fine.
MIN_STREAK = 2
# How long a non-required check may stay red on every recent commit before the audit
# escalates it rather than noticing it again. A week is long enough that a check broken by
# one merge is repaired first, and short enough that an integration nobody maintains is
# answered within a release cycle.
DEADLINE_DAYS = 7.0
# What one page of commits holds: GitHub's maximum, and the read a walk that dates a streak
# pays per hundred commits it covers. A page is not a bound on the walk: the walk follows
# the listing onto the next page, because a repository can land a page's worth of commits
# inside the deadline a streak is given.
COMMIT_PAGE = 100
# How many commits a streak may be walked back over to date it. Each older commit costs one
# read, shared by every check that is red on it, so the walk normally stops at the first
# commit that did not run a check red. This is the bound that keeps a check red since the
# repository began from costing a read per commit it has ever had.
WALK_LIMIT = 400
# How long the audit may spend before the streak walk stops, in seconds, measured from the
# moment the audit starts reading. The walk is the one read that grows with history, and
# the job that runs it is given ten minutes; seven leaves the tip's judgment, the window
# and the report inside what the runner allows. A slow API then ends the walk where it is,
# dated from the commits it reached, instead of leaving GitHub to cancel the job before the
# audit prints anything. The read the walk starts last still has its own retries to spend,
# which the clock cannot see, so the walk stops starting reads `read_seconds()` before the
# budget runs out: the last read then lands inside the seven minutes, and the three left
# over are the report's.
WALK_SECONDS = 420.0

_LOADED = {}


class ReadError(Exception):
    """A read that could not say what `main` reports, so nothing was judged."""


class OutOfTime(ReadError):
    """A read that was not started because the walk's budget had run out.

    The walk and the workflow tell this from a read that failed: a failed read leaves the
    notice as it was with a warning, while this is the walk stopping short of the deadline,
    which a run must not read as a clear. `check_runs_on()` raises it for the page it did
    not ask for.
    """


class Outcome(NamedTuple):
    """One required context and what the tip of `main` says about it."""

    context: str
    # "passed", "failed", "pending" (not completed yet) or "missing" (no run from the app
    # `main` pins, whether or not another app posted one under the name).
    state: str
    conclusion: str
    url: str
    # The app that posted a run of this name when it is not the app `main` pins, so the
    # finding can name it; empty when the run judged is the pinned one, the name has no
    # run at all, or the state is not "missing".
    reported_by: str = ""


class Repeated(NamedTuple):
    """A check nobody requires that concluded red on every recent commit that ran it."""

    context: str
    # The app that reported the run, so a reader knows which integration to fix.
    app: str
    conclusion: str
    # How many of the window's commits reported it, and how many commits were read.
    commits: int
    total: int
    # Every one of those runs reported a zero-second duration.
    instant: bool
    url: str
    # The committer date of the oldest commit that carried the streak, or None when the
    # listing carries no date for it, and how many commits the walk read for it. The date is
    # a lower bound on the streak's age, since the walk stops at `WALK_LIMIT` commits.
    since: Optional[datetime] = None
    depth: int = 0


class Tip(NamedTuple):
    """The commit the default branch points at, and when it landed."""

    sha: str
    committed: datetime


def now():
    """The clock, in one place so a self-test can hold it still."""
    return datetime.now(timezone.utc)


def support(tool=RULESET_AUDIT):
    """`Tools/check-ruleset.py`, which owns the retry and the required-check list.

    It is loaded by path because its name is not a Python identifier, the way that file
    loads `Tools/check-workflows.py` for the names it pins. One copy of the retry and one
    of the list is the point: a second copy is a second place to fix, and the ruleset
    audit's own self-test is what already holds the read in place.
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


def read_seconds(tool=RULESET_AUDIT):
    """The longest one read can take, retries included, in seconds.

    The walk reads its clock before a read rather than during one, so the retries inside a
    read it has already started are past that clock: a read begun just inside the budget
    can still time out, retry and sleep its way past the ten minutes the job is given.
    This is that worst case, counted from the bounds `Tools/check-ruleset.py` retries
    with — every attempt may take `TIMEOUT`, and the pause between two doubles from
    `RETRY_DELAY` — so a change to either lands here rather than leaving a stale copy of
    the number behind.
    """
    module = support(tool)
    try:
        attempts = int(module.ATTEMPTS)
        delay = float(module.RETRY_DELAY)
    except (AttributeError, TypeError, ValueError) as error:
        raise ReadError(
            f"{Path(tool).name} no longer says how many attempts a read gets or how long "
            f"it waits between them, so the room a walk has to leave for one is unknown: "
            f"{error}"
        ) from error
    return attempts * TIMEOUT + delay * (2 ** (attempts - 1) - 1)


def required_contexts(tool=RULESET_AUDIT):
    """The checks `main` requires: `REQUIRED_CONTEXTS` plus the pin review."""
    try:
        contexts = support(tool).expected_contexts()
    except AttributeError as error:
        raise ReadError(
            f"{Path(tool).name} no longer answers expected_contexts(), so the checks "
            f"`main` requires cannot be read: {error}"
        ) from error
    contexts = tuple(contexts)
    if not contexts:
        raise ReadError(
            f"{Path(tool).name} returned no required contexts, so there is nothing to "
            "judge and every tip would pass"
        )
    return contexts


def identity(run):
    """A check run's id as a number, so two runs of one name can be ordered."""
    try:
        return int(run.get("id") or 0)
    except (TypeError, ValueError):
        return 0


def app_slug(run):
    """The slug GitHub records for the app that reported a run, or "" when it has none."""
    app = run.get("app")
    if not isinstance(app, dict):
        return ""
    return str(app.get("slug") or "")


def latest_runs(runs, app=None):
    """The newest check run for each name, from `app` alone when one is named.

    The API is asked for every run, but a name can still arrive twice when two apps
    report it, and a re-run is a run of its own: ids grow with time, so the largest one is
    the verdict that stands. `app` is the pin: a run another app posted under a required
    name is not that name's verdict, so it is skipped rather than ordered.
    """
    latest = {}
    for run in runs:
        name = str(run.get("name") or "")
        if not name or (app is not None and app_slug(run) != app):
            continue
        seen = latest.get(name)
        if seen is None or identity(run) >= identity(seen):
            latest[name] = run
    return latest


def seconds_between(started, completed):
    """How long a run took, or `None` when either timestamp is missing or unreadable."""
    try:
        start = datetime.fromisoformat(str(started).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(completed).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return (end - start).total_seconds()


def app_of(run):
    """The app that reported a run, by name, or by slug, or as unnamed."""
    app = run.get("app")
    if not isinstance(app, dict):
        return "an unnamed app"
    return str(app.get("name") or app.get("slug") or "an unnamed app")


def concluded(run):
    """True when a run has a verdict at all: a queued or running run has none."""
    return run is not None and str(run.get("status") or "") == COMPLETED


def red(run):
    """True when a run concluded in a failure state: the only verdict a streak counts.

    A run still queued or in progress concluded neither red nor green, so it is not
    evidence that a check was red on the commit it ran on. `repeated_failures()` leaves it
    out of a streak's count, and `dated()` gives it no date and no end, which is the same
    rule on both sides of the window.
    """
    return concluded(run) and (
        str(run.get("conclusion") or "") not in PASSING_CONCLUSIONS
    )


def repeated_failures(history, required):
    """Non-required checks that concluded red on every recent commit that ran them.

    `history` is `(sha, runs)` for each sampled commit, newest first. A check can be red
    on the tip and still be this merge's fault, and it can gate nothing and so be looked
    at by nobody: this repository's two `Workers Builds` runs conclude `failure` on every
    commit, because the build fails before it reads the repository. A check that is red
    across the window is the branch's state rather than one commit's, so it is reported by
    check and by app with how many of the window's commits it covered.

    A check must have concluded on `MIN_STREAK` commits to be a streak: one commit can
    carry a broken check while the branch is fine. A run that has not concluded is neither
    red nor green, so it is left out rather than ending the streak: a check still queued on
    the newest commit keeps the streak the commits behind it carry, and that is what every
    push's first minutes look like. A passing conclusion on any commit that concluded
    breaks it, and the newest run of each name on each commit decides, as it does on the
    tip, so a re-run that went green clears the streak.

    `instant` says every one of those runs reported `started_at == completed_at`. It is
    left false when any run has no timestamps or ones that put it before it started: a
    missing duration is not a measured zero, and neither is a negative one.
    """
    required_names = set(required)
    reported = {}
    for _sha, runs in history:
        for name, run in latest_runs(runs).items():
            reported.setdefault(name, []).append(run)
    total = len(history)
    found = []
    for name, runs in reported.items():
        if name in required_names:
            continue
        # A run still queued or in progress has concluded neither red nor green, so it is
        # left out rather than read as a pass or as the streak's end: every push's newest
        # commit carries a queued run for its first minutes, and dropping the streak there
        # would hide it on exactly the commit a merge just made. Of the runs that did
        # conclude, every one has to be red: a green one is where the streak ended.
        verdicts = [run for run in runs if concluded(run)]
        if len(verdicts) < MIN_STREAK or any(not red(run) for run in verdicts):
            continue
        newest = max(verdicts, key=identity)
        durations = [
            seconds_between(run.get("started_at"), run.get("completed_at"))
            for run in verdicts
        ]
        found.append(
            Repeated(
                name,
                app_of(newest),
                str(newest.get("conclusion") or "") or "no conclusion",
                len(verdicts),
                total,
                all(seconds == 0 for seconds in durations),
                str(newest.get("html_url") or ""),
            )
        )
    return sorted(found, key=lambda item: (item.app.casefold(), item.context))


def dated(
    repeated,
    history,
    older,
    read_runs,
    dates,
    repo,
    token,
    more=None,
    budget=WALK_SECONDS,
    clock=None,
    reserve=None,
):
    """Each streak with the oldest commit that carried it, walked back from the window.

    `history` is the window the streaks were found in, newest first, and `older` is the
    commits past it, newest first. The walk starts at the oldest window commit that
    concluded the check red, and reads commits further back while each one ran it red: a
    commit that concluded it green, or that ran other checks without this one, ends that
    streak's walk there, because the streak may have begun at any of those. A commit whose
    run is still queued or in progress concluded nothing, and a commit that ran no check at
    all carries no verdict on any check, so neither dates anything and neither ends
    anything: the walk passes both, as the window does. That rule keeps a queued run from
    dating a streak by an age no concluded run supports, and it keeps a commit GitHub started
    no run for from ending a streak that outlives it. It is one rule on both sides of the
    window. So the date reached is a lower bound on the streak's age rather than the day it
    started, and the report says "at least" for it.

    One walk dates every streak, because the commits are the same for all of them: each
    commit's runs are read once and every streak is judged from that read, so a second red
    check costs a date rather than a second pass over the same history. The walk goes on
    while any streak still has commits to walk, and each one stops at the first commit that
    concluded it green or ran other checks without it, or at `WALK_LIMIT` commits, which is
    the bound that keeps a check red since the repository began affordable.

    The walk does not stop where `older` runs out. `more(page)` reads the next page of
    commits, because a repository that lands more than a page inside `deadline` would
    otherwise never date a streak past it: each page costs one read and each commit walked
    one more. It does not stop once the date reached is old enough to escalate: a commit's
    date is when it was written, not when it landed, so the first old date in the walk is
    not the age of the streak, and stopping there would date one as older than it is.

    `dates` maps a commit to when it landed, taken from the listing the walk started with,
    and each page `more` returns carries its own, so dating a streak costs no read of its
    own. A commit the listing has no date for is best effort in the same way — the deadline
    is a reason to fix an integration, not a judgment of the tip — so the streak's notice
    is left exactly as it was, with a warning naming the commit, rather than failing an
    audit whose required checks are fine. That streak has no date, so it can never reach
    the deadline either, and the run prints the same `walk: ` line for it: a notice that
    will never escalate is no clear. A read that fails in the walk is best effort for
    the same reason: the notices keep the dates the walk had reached, with a warning naming
    the read, because a date short of the streak's age is worth more than failing a tip
    whose required checks were judged. That stop still prints the `walk: ` line below: the
    dates it reached may stop short of the deadline, so its silence is no clear either.

    The walk has a wall-clock budget, `budget` seconds from when it starts, because the job
    that runs it is given ten minutes and a slow API can spend that on reads that succeed.
    The clock is read before every commit and every page rather than during a read, so the
    retries inside a read already started are not inside it: `reserve` is what one read can
    take with every attempt it is allowed (`read_seconds()` when none is given), and the
    walk stops that far short of the budget so the read it starts last still finishes
    inside it. A walk that runs out stops where it is with a warning, and the notices keep
    the dates it reached, which is worth more than a job the runner cancels before it
    reports the tip it had already judged.

    A commit's runs can take several pages, so the reader is handed that moment as `until`
    and asks it before each page: one slow page then cannot spend the room on the pages
    behind it. A read cut there raises `OutOfTime`, which is this stop rather than a read
    that failed, and the run says its walk was incomplete for the same reason the clock's
    own stop does.

    A stop on that budget, a stop on a read that failed, and a streak the listing cannot
    date all print one `walk: ` line, because none of them can date a streak past the
    deadline its notice needs: the workflow that files the escalations reads the line and
    leaves its issue open rather than reading a run that escalated nothing as a clear.
    """
    clock = clock or now
    reserve = read_seconds() if reserve is None else reserve
    known = dict(dates)
    # Each window commit's newest run of every name, oldest commit first: the read the
    # streaks were found in already holds them, so the start costs no read of its own.
    window = [(sha, latest_runs(runs)) for sha, runs in reversed(history)]
    oldest = []
    depths = []
    for item in repeated:
        carried = None
        for sha, latest in window:
            if red(latest.get(item.context)):
                carried = sha
                break
        oldest.append(carried)
        depths.append(item.commits)
    pending = [str(sha) for sha in older]
    page = 1
    walking = list(range(len(repeated)))
    walked = 0
    stop = clock() + timedelta(seconds=max(budget - reserve, 0.0))

    def walk_stopped(detail):
        """Say a streak was left undated, so this run's silence is no clear.

        The workflow reads this line before it closes the deadline issue: a walk that
        stopped, on its budget or on a read that failed, and a streak the listing carries
        no date for, have not dated a streak past the deadline, so a run that prints no
        `escalate: ` line is not a clear and that issue stays open.
        """
        print(f"walk: incomplete ({detail})")

    def walked_out(reason=""):
        """Say the walk stopped short of its budget, and that its silence is no clear."""
        walk_stopped(
            f"{walked} commit(s) walked in its {budget:.0f}-second budget, so a streak "
            "the deadline applies to may not have been dated"
        )
        message = (
            "warning: the streak walk stopped after "
            f"{walked} commit(s) to stay inside its {budget:.0f}-second budget with "
            "room left for one retried read, so their notices keep the dates the "
            "walk reached"
        )
        print(message + (f"; {reason}" if reason else ""), file=sys.stderr)

    while walking:
        # A streak at `WALK_LIMIT` is done; the ones beside it still have commits to walk.
        walking = [index for index in walking if depths[index] < WALK_LIMIT]
        if not walking:
            break
        # Checked before every read rather than during one: a read begun here still has its
        # retries and their pauses to spend afterwards, which is the room `reserve` keeps
        # for it, so the read starts only while that much budget is still left.
        if clock() >= stop:
            walked_out()
            break
        if not pending:
            if more is None:
                break
            page += 1
            try:
                listed = [(str(sha), when) for sha, when in more(page)]
            except ReadError as error:
                print(
                    "warning: could not read the next page of commits while dating "
                    f"the streaks, so their notices keep the dates the walk reached: "
                    f"{error}",
                    file=sys.stderr,
                )
                # The pages behind this one were never read, so the walk has not dated a
                # streak past the deadline: the workflow must not read its silence as a
                # clear.
                walk_stopped(
                    f"{walked} commit(s) walked before a read failed, so a streak the "
                    "deadline applies to may not have been dated"
                )
                break
            pending = [sha for sha, _when in listed]
            if not pending:
                break
            for sha, when in listed:
                known.setdefault(sha, when)
        sha = pending.pop(0)
        try:
            latest = latest_runs(read_runs(repo, sha, token, stop))
        except OutOfTime as error:
            # The read stopped itself at the budget, on a page it did not ask for: that is
            # this walk's own stop rather than a read that failed, so the workflow must not
            # read the run's silence as a streak that cleared.
            walked_out(str(error))
            break
        except ReadError as error:
            print(
                f"warning: could not read {sha} while dating the streaks, so their "
                f"notices keep the dates the walk reached: {error}",
                file=sys.stderr,
            )
            # The commits behind this one were never read, so the walk has not dated a
            # streak past the deadline: the workflow must not read its silence as a clear.
            walk_stopped(
                f"{walked} commit(s) walked before a read failed, so a streak the "
                "deadline applies to may not have been dated"
            )
            break
        walked += 1
        silent = not latest
        still = []
        for index in walking:
            run = latest.get(repeated[index].context)
            if red(run):
                oldest[index] = sha
                depths[index] += 1
                still.append(index)
            elif silent:
                # No check ran on this commit at all, which is how a push GitHub started no
                # run for looks rather than a green verdict: it is silence like a queued
                # run, so the streak walks past it instead of ending here. It dates nothing,
                # because its own date is no evidence the check was red. It counts toward
                # `WALK_LIMIT`, so a branch full of such commits still bounds the reads.
                depths[index] += 1
                still.append(index)
            elif run is not None and not concluded(run):
                # Queued or running: it concluded nothing, so it is no date and no end, as
                # in the window where the same run neither counts nor breaks the streak.
                still.append(index)
        walking = still
    dated_items = []
    undated = False
    for index, item in enumerate(repeated):
        since = known.get(oldest[index])
        if oldest[index] is not None and since is None:
            print(
                f"warning: could not date the streak on {item.context}: the commit "
                f"listing carries no date for {oldest[index]}",
                file=sys.stderr,
            )
            # A notice with no date can never reach the deadline, so the workflow's closer
            # would read this run's silence over it as a clear. One line covers every
            # streak the listing left undated.
            if not undated:
                walk_stopped(
                    f"{walked} commit(s) walked, but the listing carries no date for a "
                    "commit a streak runs back to, so that streak has no date and "
                    "cannot reach the deadline"
                )
                undated = True
        dated_items.append(item._replace(since=since, depth=depths[index]))
    return dated_items


def cell(text):
    """One table cell, with the Markdown a cell would read as markup escaped.

    A check name is text an app chooses, and a table row is one line of `|`-separated
    cells. A newline in a name would end the row, a `|` would start a column, `&`, `<`
    and `>` would be read as HTML, and a backtick would close the code span the name is
    wrapped in. A code span is no shelter either: GitHub still reads `[x](url)`, `~~x~~`,
    `*x*` and `_x_` inside one, and autolinks a bare `https://…`, which is how a
    third-party app's own name turned into a link in the App column. So the whitespace is
    collapsed to single spaces — the row stays one line — and everything that is markup
    is escaped, each as its HTML entity so the character itself is what is read. The pipe
    becomes an entity rather than a backslash escape, which some table renderers still
    read as a column break.
    """
    flat = " ".join(str(text).split())
    return (
        flat.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "&#124;")
        .replace("`", "&#96;")
        .replace("[", "&#91;")
        .replace("]", "&#93;")
        .replace("\\", "&#92;")
        .replace("*", "&#42;")
        .replace("_", "&#95;")
        .replace("~", "&#126;")
        # The colon is what makes a bare URL an autolink, and an entity leaves the text
        # reading as it was: `https&#58;//example` shows `https://example` and links to
        # nothing.
        .replace(":", "&#58;")
    )


def escaped(text):
    """A message GitHub's workflow-command parser reads as text, not as another command."""
    return str(text).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def annotate(level, title, message):
    """One `::notice` or `::warning` command, so the line lands on the check run.

    GitHub parses a workflow command out of a step's log and shows it on the run's page,
    and the check run's annotations endpoint answers with it without a token: the log the
    same line is also in is the half a reader has to be signed in for. The title is a
    property, so `:`, `,`, `%` and a newline are escaped there and the command cannot end
    early or gain a property; the message after `::` carries only the three escapes, so a
    check named with a colon reads as it was named.
    """
    where = escaped(title).replace(":", "%3A").replace(",", "%2C")
    print(f"::{level} title={where}::{escaped(message)}", flush=True)


def step_summary(repeated, findings, counts="", escalated=(), deadline=DEADLINE_DAYS):
    """Append the run's verdict and notices to the step summary, when it has one.

    A run's log is read by nobody who was not already looking for a failure, so the
    summary is the one surface a run shows on its own page. A green run's streaks go
    there, and so does every finding that failed the audit: the run an issue is filed
    about is the one whose page should say why without a log. Writing it is best effort:
    a summary that cannot be written must not change the audit's verdict, so the failure
    is a warning line and a `False` the caller can ignore, never a `FAIL`. A row links its
    run only when the API supplied a page for it: an app can report a check run without
    one, and a link built from nothing reads as the bare word `build` pointing nowhere, so
    the row says `no run link` instead. A green run with nothing to notice writes nothing
    at all, so the file's presence keeps meaning the page said something.
    """
    path = os.environ.get(STEP_SUMMARY)
    if not path or not (repeated or findings):
        return False
    rows = []
    if findings:
        rows += [
            "## Main health: findings",
            "",
            "The audit failed; each finding below is why.",
            "",
        ]
        rows += [f"- {cell(finding)}" for finding in findings]
        rows.append("")
        if counts:
            rows += [f"Totals: {counts}", ""]
    if repeated:
        rows += [
            "## Non-required checks red on every recent commit",
            "",
            f"{len(repeated)} check(s) concluded red on every one of the last "
            f"{repeated[0].total} commits of `main` that ran it. None is a required "
            "context, so none can block a merge, but each one is a red mark on the "
            "repository.",
            "",
            "| Check | App | Conclusion | Commits | Run |",
            "| --- | --- | --- | --- | --- |",
        ]
        for item in repeated:
            # The page a run is reported on is the app's to supply and not every app
            # supplies one; a link built from an empty `html_url` is `[build]()`, which
            # renders as the bare word "build" and opens nothing. The cell names the
            # absence in words rather than writing a link to nowhere.
            run = f"[build]({item.url})" if item.url.strip() else "no run link"
            conclusion = item.conclusion
            if item.instant:
                conclusion += " (zero-second)"
            rows.append(
                f"| <code>{cell(item.context)}</code> | <code>{cell(item.app)}</code> "
                f"| {cell(conclusion)} | {item.commits} of {item.total} | {run} |"
            )
        if escalated:
            rows += [
                f"{len(escalated)} of them are past the {deadline:g}-day deadline this "
                "audit gives a check nobody requires, so the workflow files one issue for "
                "them and closes it when no run prints one: "
                + ", ".join(f"`{item.context}`" for item in escalated),
                "",
            ]
        rows.append("")
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(rows) + "\n")
    except OSError as error:
        print(
            f"warning: could not write the step summary {path}: {error}",
            file=sys.stderr,
        )
        return False
    return True


def judge(runs, required):
    """One `Outcome` per required context, in the order the list gives them.

    A context is judged only from a run the app that reports it posted: every required
    context is a `ci.yml` or `pin-review.yml` job, so GitHub Actions reports all of them,
    and a run another app posts under the same name is not the gate. A context whose only
    run came from another app is missing, and names that app in `reported_by`, so a wrong
    slug is visible in the finding rather than reading as a check nobody reports.
    """
    pinned = latest_runs(runs, REQUIRED_APP)
    newest = latest_runs(runs)
    outcomes = []
    for context in required:
        run = pinned.get(context)
        if run is None:
            other = newest.get(context)
            outcomes.append(
                Outcome(context, "missing", "", "", app_of(other) if other else "")
            )
            continue
        url = str(run.get("html_url") or "")
        status = str(run.get("status") or "")
        conclusion = str(run.get("conclusion") or "")
        if status != COMPLETED:
            outcomes.append(Outcome(context, "pending", status, url))
        elif conclusion in PASSING_CONCLUSIONS:
            outcomes.append(Outcome(context, "passed", conclusion, url))
        else:
            outcomes.append(Outcome(context, "failed", conclusion or "no conclusion", url))
    return outcomes


def detail_of(error):
    """The body GitHub sent with a refusal, flattened to one short line."""
    try:
        return " ".join(error.read().decode("utf-8", "replace").split())[:200]
    except (OSError, UnicodeDecodeError):
        return ""


def refused(url, error, support_module):
    """What a refused read means, with the reason the status alone cannot give.

    A 403 is two answers: a token without the permission this read needs, and GitHub's
    exhausted request quota. The quota is read first, so a rate limit is not reported as
    a missing permission that changing it could not fix.
    """
    detail = detail_of(error)
    said = f": {detail}" if detail else ""
    if error.code == 403 and support_module.rate_limited(error, detail):
        return (
            f"HTTP 403 reading {url}: GitHub rate-limited the request, so the tip of "
            f"`main` was not judged{said}"
            f"{support_module.waiting(getattr(error, 'headers', None) or {})}. A token "
            "raises the quota, and the workflow passes `GITHUB_TOKEN`; this is not a "
            "permissions problem"
        )
    if error.code in (403, 404):
        return (
            f"HTTP {error.code} reading {url}: {detail or 'refused'}. This read needs "
            "`checks: read` for the check runs and `contents: read` for the checkout; a "
            "token without them is refused, and a private repository needs one that can "
            "see it"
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
            "User-Agent": "main-health",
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


def tip_of(repo, token=None):
    """The commit the default branch points at, and when it landed.

    The date is what the tip's age is measured from, because a required context with no
    check run at all has no timestamp of its own to be late by, and a queued run's
    `started_at` is null until a runner picks it up.
    """
    answer = api(repo, f"/commits/{DEFAULT_BRANCH}", token)
    sha = str(answer.get("sha") or "") if isinstance(answer, dict) else ""
    if not sha:
        raise ReadError(
            f"the API answered for `{DEFAULT_BRANCH}` in {repo} with no commit sha, so "
            "there is no tip to judge"
        )
    stamp = ""
    if isinstance(answer, dict):
        commit = answer.get("commit")
        committer = commit.get("committer") if isinstance(commit, dict) else None
        stamp = str((committer or {}).get("date") or "")
    try:
        committed = datetime.strptime(stamp, STAMP).replace(tzinfo=timezone.utc)
    except (TypeError, ValueError) as error:
        raise ReadError(
            f"the API answered for `{DEFAULT_BRANCH}` in {repo} with no commit date "
            f"({stamp or 'none'}), so the tip's age cannot be measured and a context "
            "that never reported cannot be told from one whose run has not started"
        ) from error
    return Tip(sha, committed)


def check_runs_on(repo, sha, token=None, until=None):
    """Every check run the API reports for one commit, page by page.

    One page is not every run: a commit carries more than a hundred check runs as soon
    as enough apps report on it, and a required context left on page two would be judged
    missing. The read asks for `filter=all` rather than `latest`: GitHub's `latest` keeps
    one run per name across apps, so a newer run another app posted under a required name
    would push GitHub Actions' own run out of the answer and the pin could not be checked
    at all. Runs come newest first, so the ones a push created sit on the first pages, and
    `latest_runs()` then takes the newest run of each name.

    `until` is the moment the streak walk's budget allows no more starts, which only the
    walk passes. A read that pages asks it before each page, because the walk's clock is
    read before a read rather than during one: without this, one slow page leaves the
    pages behind it to spend the job's ten minutes and the runner cancels the run before
    it prints the tip it had already judged. The page past that moment is not asked for and
    `OutOfTime` names it, which the walk treats as its own stop: the dates it reached
    stand, and the run says its walk was incomplete.
    """
    runs = []
    for page in range(1, MAX_PAGES + 1):
        if until is not None and now() >= until:
            raise OutOfTime(
                f"page {page} of the check runs on {sha} was not asked for, because "
                "the streak walk's budget ran out before it"
            )
        answer = api(
            repo,
            f"/commits/{sha}/check-runs?filter=all&per_page={PAGE_SIZE}&page={page}",
            token,
        )
        chunk = answer.get("check_runs") if isinstance(answer, dict) else None
        if not isinstance(chunk, list):
            raise ReadError(
                f"the API answered for {sha} with no check_runs list on page {page}, so "
                "the checks on the tip of `main` were not read"
            )
        runs.extend(run for run in chunk if isinstance(run, dict))
        if len(chunk) < PAGE_SIZE:
            break
    return runs


def recent_commits(repo, token=None, page=1, at=None):
    """One page of commits and when each landed, newest first.

    The first page holds `COMMIT_PAGE` commits, which is more than the window a streak is
    found in: a streak that is older than the window has to be dated from commits past it,
    and a listing that stopped at the window could never say a check had been red for
    longer than those commits span. A walk that needs commits older than the first page
    asks for the next one, so the cost of dating a streak is the commits it actually walks
    rather than a listing read up front.

    The tip is normally the first of the first page; the audit still judges the tip it read
    when a listing raced it, so a commit made between the two reads is not judged on
    either. Each commit in the answer carries its own committer date, so the walk dates the
    oldest commit it reaches from these reads rather than asking for that commit again: a
    date the API does not give is None, left to the walk's warning instead of failing a
    notice. A page past the end of the branch is an empty list rather than an error, which
    is how the walk learns it has reached the first commit.

    Every page asks for the same commit: `at` is the tip the audit already judged, and a
    walk that paged by branch name could read one commit twice when a push landed between
    two pages, spending its bound on a history that moved under it. Without `at` the
    branch's head is resolved for this read, so every page still comes from one history.
    """
    pinned = at or tip_of(repo, token).sha
    answer = api(
        repo,
        f"/commits?sha={pinned}&per_page={COMMIT_PAGE}&page={page}",
        token,
    )
    if not isinstance(answer, list):
        raise ReadError(
            f"the API answered for `{DEFAULT_BRANCH}` in {repo} with no commit list, so "
            "the recent commits a streak would be measured over were not read"
        )
    commits = []
    for item in answer:
        if not isinstance(item, dict):
            continue
        sha = str(item.get("sha") or "")
        if not sha:
            continue
        commit = item.get("commit")
        committer = commit.get("committer") if isinstance(commit, dict) else None
        stamp = str((committer or {}).get("date") or "")
        try:
            when = datetime.strptime(stamp, STAMP).replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            when = None
        commits.append((sha, when))
    if not commits and page == 1:
        raise ReadError(
            f"the API answered for `{DEFAULT_BRANCH}` in {repo} with no commits, so the "
            "recent commits a streak would be measured over were not read"
        )
    return commits


def audit(
    repo,
    token=None,
    read_tip=None,
    read_runs=None,
    read_history=None,
    required=None,
):
    """(tip, outcomes, repeated, problems); a read that fails leaves the rest empty.

    The readers are parameters so the self-test can hand it an answer without the network,
    and so a caller can judge a ref of its own without this file growing a second path.
    The tip's runs are read once and reused when the tip is the first of the recent
    commits, which is what `recent_commits()` returns.

    Only the window is read for every run. The commits past it are read one at a time, and
    only for a check already found red across the window: a healthy repository pays one
    listing page for them and nothing else, and a repository with a streak pays one read
    per commit, shared by every streak red there, until they all end or `WALK_LIMIT` runs
    out, with one more listing page per `COMMIT_PAGE` commits walked. Their dates come with
    those listings, so dating the streak costs no read of its own; a read that fails during
    that walk warns and leaves the notice as it was rather than failing the tip's judgment.
    The listing is pinned to the tip this call judged, so its pages are one history, and
    the walk's budget is what `WALK_SECONDS` leaves of the job after the reads above it,
    less the worst case of one read, so the read it starts last still lands inside the job.
    """
    read_tip = read_tip or tip_of
    read_runs = read_runs or check_runs_on
    read_history = read_history or recent_commits
    started = now()
    try:
        contexts = required_contexts() if required is None else tuple(required)
        tip = read_tip(repo, token)
        sampled = [
            (str(sha), when) for sha, when in read_history(repo, token, at=tip.sha)
        ]
        shas = [sha for sha, _when in sampled]
        dates = {sha: when for sha, when in sampled}
        # A tip that raced the listing is still judged: it is the commit this audit is
        # about, and leaving it out would judge required contexts on an older commit.
        if tip.sha not in shas:
            shas.insert(0, tip.sha)
        window = shas[:HISTORY]
        runs = read_runs(repo, tip.sha, token)
        history = [
            (sha, runs if sha == tip.sha else read_runs(repo, sha, token))
            for sha in window
        ]
        repeated = repeated_failures(history, contexts)
        if repeated:
            repeated = dated(
                repeated,
                history,
                shas[len(window) :],
                read_runs,
                dates,
                repo,
                token,
                more=lambda page: read_history(repo, token, page, at=tip.sha),
                budget=max(
                    WALK_SECONDS - (now() - started).total_seconds(),
                    0.0,
                ),
            )
    except ReadError as error:
        return Tip("", now()), [], [], [str(error)]
    return tip, judge(runs, contexts), repeated, []


def minutes_on(tip, at=None):
    """How long the tip has been the tip, in minutes, at `at` (now by default)."""
    at = at or now()
    return (at - tip.committed).total_seconds() / 60.0


def report(
    repo,
    tip,
    outcomes,
    repeated,
    problems,
    at=None,
    grace=GRACE_MINUTES,
    deadline=DEADLINE_DAYS,
):
    """Print every verdict, write the summary, and return the exit status.

    A `FAIL: ` line goes to stderr for each finding, which is what the workflow's issue
    carries; the passes, the counts and the streak notices go to stdout, so a green run
    still shows which contexts were judged and which non-required checks are red on every
    recent commit without a merge at stake, rather than only that nothing failed. A
    context that has not
    reported or not concluded is failed too, once the tip is older than `grace`: a push
    judges the tip before its own checks exist, so the first minutes say what is still
    early rather than what is broken. Every finding is also written to the step summary,
    with the streak notices, in one block after the verdict is known, so a run that
    fails says why on its own page and not only in a log the issue links to.
    """
    at = at or now()
    findings = []
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
        findings.append(problem)
    if problems:
        # Nothing was judged, so there are no counts: the reason is the finding.
        step_summary(repeated, findings, deadline=deadline)
        return 1

    shown = tip.sha[:7]
    # A commit whose committer date is ahead of this clock has not been the tip for a
    # negative time, and an unclamped age reads "not yet" forever: a required context
    # that never reported would never be overdue, so the audit would pass a gate it had
    # not judged. The age is clamped so no line prints negative minutes, and a stamp that
    # far in the future is named below instead of passing.
    raw = minutes_on(tip, at)
    age = max(raw, 0.0)
    overdue = age > grace
    minutes = int(age)
    print(f"the tip of `{DEFAULT_BRANCH}` in {repo} is {tip.sha}")
    passed = pending = missing = 0
    red = late = 0
    for outcome in outcomes:
        if outcome.state == "passed":
            passed += 1
            print(f"ok {outcome.context}: {outcome.conclusion}")
        elif outcome.state == "failed":
            red += 1
            message = (
                f"{outcome.context} concluded {outcome.conclusion} on the tip of "
                f"`{DEFAULT_BRANCH}` ({shown}): {outcome.url}"
            )
            print(f"FAIL: {message}", file=sys.stderr)
            findings.append(message)
        elif outcome.state == "pending":
            pending += 1
            if overdue:
                late += 1
                message = (
                    f"{outcome.context} was still "
                    f"{outcome.conclusion or 'not started'} {minutes} minutes after the "
                    f"tip of `{DEFAULT_BRANCH}` ({shown}) landed: a required check that "
                    f"never concludes leaves every merge waiting on a status that never "
                    f"comes {outcome.url}"
                )
                print(f"FAIL: {message}", file=sys.stderr)
                findings.append(message)
            else:
                print(
                    f"pending {outcome.context}: "
                    f"{outcome.conclusion or 'queued'} {minutes} minute(s) after the tip "
                    "landed, so it is neither green nor red yet"
                )
        else:
            missing += 1
            if overdue:
                late += 1
                elsewhere = (
                    f"the newest run of that name came from {outcome.reported_by}, not "
                    f"from `{REQUIRED_APP}`, and a run another app reports is not the "
                    "gate; "
                    if outcome.reported_by
                    else ""
                )
                message = (
                    f"{outcome.context} has no check run from `{REQUIRED_APP}` on the "
                    f"tip of `{DEFAULT_BRANCH}` ({shown}) {minutes} minutes after it "
                    f"landed: {elsewhere}a required context that nothing reports leaves "
                    "every merge waiting on a status that never comes"
                )
                print(f"FAIL: {message}", file=sys.stderr)
                findings.append(message)
            else:
                noted = (
                    f" — the newest run of that name came from {outcome.reported_by}, "
                    "which does not count"
                    if outcome.reported_by
                    else ""
                )
                print(
                    f"missing {outcome.context}: no check run from `{REQUIRED_APP}` on "
                    f"the tip of `{DEFAULT_BRANCH}` at all{noted}, {minutes} minute(s) "
                    "after it landed"
                )
    escalated = []
    noticed = 0
    for item in repeated:
        duration = (
            " (a zero-second duration on each, so the timestamps say the run did not "
            "last a second)"
            if item.instant
            else ""
        )
        days = None
        if item.since is not None:
            days = max((at - item.since).total_seconds() / 86400.0, 0.0)
        if days is not None and days >= deadline:
            # The deadline has passed, so the notice is replaced rather than repeated: the
            # line the workflow reads names the check, the date the streak reaches and the
            # deadline it is past, and one issue is filed for it instead of one comment a
            # run. It is still not a `FAIL`: nothing that gates a merge is wrong here.
            escalated.append(item)
            line = (
                f"escalate: {item.context}: {item.app} concluded {item.conclusion} on "
                f"every commit of `{DEFAULT_BRANCH}` that ran it for at least "
                f"{max(int(days), 1)} day(s), back to {item.since:%Y-%m-%d}, past the "
                f"{deadline:g}-day deadline this audit gives a check nobody requires, so "
                f"the workflow files one issue for it; it still cannot block a merge: "
                f"{item.url}"
            )
            print(line)
            # The same line as an annotation, so the check run's own page and its public
            # annotations endpoint carry it without a token, not only the log.
            if len(escalated) <= ANNOTATION_LIMIT:
                annotate("warning", DEADLINE_TITLE, line)
            continue
        deadline_note = ""
        if item.since is not None:
            deadline_note = (
                f" (red on every commit that ran it since at least "
                f"{item.since:%Y-%m-%d}, and it reaches the {deadline:g}-day deadline on "
                f"{item.since + timedelta(days=deadline):%Y-%m-%d})"
            )
        line = (
            f"notice {item.context}: {item.app} concluded {item.conclusion} on all "
            f"{item.commits} of the last {item.total} commits of `{DEFAULT_BRANCH}` "
            f"that ran it{duration}, so no recent commit carries a green verdict from "
            f"it; it is not required, so it cannot block a merge: {item.url}"
            f"{deadline_note}"
        )
        print(line)
        # As an annotation too, so the dated notice is on the check run rather than only in
        # a log a reader has to be signed in to open.
        noticed += 1
        if noticed <= ANNOTATION_LIMIT:
            annotate("notice", STREAK_TITLE, line)
    counts = f"{passed} passed, {red} red, {pending} pending, {missing} missing"
    if repeated:
        counts = (
            f"{counts}, {len(repeated)} non-required check(s) red on every recent commit"
        )
    if escalated:
        counts = f"{counts}, {len(escalated)} past the escalation deadline"
    if red or late:
        print(
            f"{red + late} required check(s) on the tip of `{DEFAULT_BRANCH}` ({shown}) "
            f"are not green: {red} concluded in a failure state, {late} did not report "
            f"or conclude within {grace:g} minutes; {counts}",
            file=sys.stderr,
        )
        step_summary(repeated, findings, counts, escalated, deadline)
        return 1
    if raw < -grace and (pending or missing):
        message = (
            f"the tip of `{DEFAULT_BRANCH}` ({shown}) is stamped {int(-raw)} "
            f"minutes in the future, so how long it has been the tip cannot be measured "
            f"and {pending + missing} required check(s) that have not concluded cannot be "
            f"told from ones whose run has not started; {counts}"
        )
        print(f"FAIL: {message}", file=sys.stderr)
        findings.append(message)
        step_summary(repeated, findings, counts, escalated, deadline)
        return 1
    print(
        f"ok {len(outcomes)} required check(s) on the tip of `{DEFAULT_BRANCH}` ({shown}): "
        f"none concluded in a failure state and none is overdue ({counts})"
    )
    # What the workflow's closer reads: a run that passed with a context still pending or
    # missing inside the grace window judged less than every check, and its comment must not
    # say otherwise. Printed for every passing run, so the closer never has to guess from
    # the lines above.
    print(f"state: {'complete' if not (pending or missing) else 'partial'} ({counts})")
    step_summary(repeated, findings, counts, escalated, deadline)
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
        "--grace-minutes",
        type=float,
        default=GRACE_MINUTES,
        help=(
            "minutes a commit may sit on the tip with a required context not reported or "
            f"not concluded before that is a finding (default {GRACE_MINUTES:g})"
        ),
    )
    parser.add_argument(
        "--deadline-days",
        type=float,
        default=DEADLINE_DAYS,
        help=(
            "days a non-required check may stay red on every recent commit before the "
            f"audit escalates it instead of noticing it (default {DEADLINE_DAYS:g})"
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
    tip, outcomes, repeated, problems = audit(args.repo, token)
    return report(
        args.repo,
        tip,
        outcomes,
        repeated,
        problems,
        grace=args.grace_minutes,
        deadline=args.deadline_days,
    )


if __name__ == "__main__":
    sys.exit(main())
