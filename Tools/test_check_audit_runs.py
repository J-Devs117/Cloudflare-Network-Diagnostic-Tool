#!/usr/bin/env python3
"""Self-test for the rules in Tools/check-audit-runs.py, offline and both ways.

The watchdog exists to notice a schedule that stopped firing, so every rule it applies is
pinned here against injected answers: a success from an hour ago passes while one from
forty hours ago fails and names both its age and the bound plus the workflow that can
start the missing run, a run exactly as old as the
bound still passes because the bound is the first age that fails, a workflow whose last
success never happened fails rather than passing as fresh, and a run whose timestamps do
not parse is unknown rather than either. `--max-age-hours` is shown to be the number that
decides, so the default cannot be hard-wired past the flag. The lookup is tied to one ref
too: the URL it asks for carries `branch=<ref>`, so a success on another ref — a pull
request's branch, or a dispatch pointed at one — cannot stand in as freshness for the push
and `schedule` triggers that only fire on `main`. The repair judges the ref it dispatches
on, so a press on another branch cannot read `main`'s successes and then report a run
somewhere else as that branch's repair. The repair's fake answers by the parsed query
rather than by a substring, so a run queued on `release` is visible to a press on
`release` and invisible to one on `main`. The failure line names the dispatcher skipping
its slot rather than a busy minute, because the cadence measured here is sparse rather
than slow: a quarter-hourly cron delivered two runs in a day.

The watched list is held to the tree and to the rules: every audit is found, a
`-audit.yml` or `-audit.yaml` added beside them is picked up rather than ignored, a
workflow outside that spelling is not watched, and the set is asserted equal to the
`workflow` of every entry in `SCHEDULED_AUDITS` in `Tools/check-workflows.py`, so a third
scheduled audit cannot land with the rules knowing it and nothing watching it. Finding no
audit at all is a failure in its own right, because watching nothing would otherwise pass.

The second half is the merge: every audit carries a push-to-`main` trigger, and GitHub
creates no run at all for a commit whose message carries the skip token, so a squash
merge can land with none of the four asked. Pinned here: a tip of `main` that an audit
has no run at fails and is named by its short sha, and a run at the tip passes whatever
event created it, because a dispatch there audits the same state. Two runs do not judge
the tip — the push that landed it, which is still creating the runs the check looks for,
and a tag build, which a called workflow receives as its caller's push — while a later
push does. A failure is confirmed against a second read of the tip, a tip that moved is
judged again, and a second read that cannot be answered is `unknown` rather than red. An
unreadable tip or run-list answer is `unknown` and does not fail the run, for the same
reason the success lookup's failures do not, and `--dispatch-stale` does not judge the
tip at all, since a missing run there is not a stale audit it can dispatch.

The audit a change *adds* is the one it cannot judge, and judging it would be a fault about
the change rather than about `main`: the file is only in the tree under review, so there is
no success to age and no run at the tip, and the merge is what creates the first. Pinned
here: a contents lookup answering 404 makes that audit `waiting` in both places and the run
passes, the same file on `main` with no green run still fails, and a lookup that cannot be
read excuses nothing. The lookup is asked at the commit being judged and kept per commit,
so a 404 read at one tip cannot excuse the next, and it is never asked for an audit that
has succeeded before: a workflow that leaves `main` has no run at the tip to find and that
is the merge this exists to report. A workflow that has run on `main` before is judged even
with no file there, because GitHub dispatches it there whatever the default branch carries,
and a success history that cannot be read leaves a confirmed missing run `unknown` unless
the file is at the tip.

The window is pinned too. A tip whose merge landed seconds ago is passed over as
`waiting`, because GitHub writes the four audit runs just after the push and another
`Validate` can read the new tip before they exist; the same tip is judged once it is older
than the grace, and `--grace-minutes` moves that bound, so the young tip is not a gap that
slips through for good. A tip that lands while a failure is being confirmed is left the
same way, a committer date ahead of the clock counts as no age so clock skew cannot hold a
tip unjudged, and a bound that is negative, NaN or infinite is refused rather than applied.

`ci.yml`'s own `schedule` is watched one step further out, because it is the only run that
judges a tip of `main` nothing else touches. Pinned here: a nightly that fired this
morning passes while one past the bound fails and names the schedule and how to re-enable
it, an older run is failed by a `--max-age-hours` it did not set, and a *red* nightly still
passes, since the question is whether the cron fired rather than whether the tree is
sound. A `schedule` that has never produced a run is `waiting` rather than red, and the line
reports which silence it is from the repository's other scheduled runs: a cron firing for
another workflow means GitHub's scheduler is alive here, nothing firing anywhere leaves the
question one level out, and a read that cannot be answered says so without changing the
verdict. The wait has an end: `NIGHTLY_SINCE` records when the cron reached `main`, the first
slot after it is read forward with the cron in the shipped workflow, and the same bound past
that slot fails — pinned here on both sides of it, so `waiting` cannot quietly become the
state this check is in forever, and the line names the date it turns red. The first slot is
pinned as the next one strictly after the landing, a bound the flag sets moves that date,
and a cron or start point this cannot read leaves the wait unjudged and says which half was
missing instead of passing silently. An unreadable date or an unanswerable request is
`unknown` rather than red, the
repair mode does not read it at all, and the watched name is held equal to the workflow
`Tools/check-workflows.py` names its required checks in, so the two cannot part.

The weekly `codeql.yml` scan is pinned beside it, on a bound of its own: a successful scan
inside a week and a day is fresh, one past it fails and names the schedule and the 192h
bound, and the run aged is the workflow's newest success of any trigger, so a `schedule` run
and a `workflow_dispatch` run both clear the line — a dispatch re-reads the same code
against the same queries and advisory data, which is why it is a repair here. A scan that
failed is not a success, so it does not clear it, and the lookup asks for `status=success` on
the judged branch so a page of red runs cannot stand in. Any `--max-age-hours` leaves the
weekly bound where it is, and a workflow with no successful run at all is aged from its own
start point: `waiting` until its first slot plus the bound, then a failure. The cron keeps a
record line of its own beside that verdict: the newest run `schedule` created is printed with
its age, whatever it concluded and whatever the line above says, so a dispatch that clears
the scan leaves a stopped cron visible without failing anything.

The start point is not the nightly's alone. `SCHEDULE_SINCE` records when each other
`schedule:` reached `main`, and the first slot of the cron each workflow carries is read
forward from it, so a schedule that has never produced a run waits one slot and the bound
and then fails rather than sitting in `waiting` for good. Pinned here: the record covers
every scheduled workflow the tree carries apart from the nightly and the audits, the
shipped moments are the ones the commits that added the triggers carry, a daily slot after
a landing is the same morning while a weekly one waits for its day, a landing inside its
own minute waits a day, a minute field this does not evaluate falls back to one full
period rather than an unjudged wait, and a schedule with no recorded start fails at once
naming `SCHEDULE_SINCE` instead of waiting. The press starts a schedule past that wait as
it starts a stale one, and starts nothing for one with no record.

The one thing that is deliberately not a failure is pinned too: a refusal, an unreachable
host or a body that will not parse prints `unknown` and exits zero, since this runs inside
the required `Validate` job and an outage in the API that reports on the audits must not
block a merge with nothing wrong in the change.

The record is pinned too: every audit's line says how many of its runs `schedule` created,
asked with `event=schedule` and the job's token, singular wording for one run and none for
zero, and an answer that cannot be read printing as unreadable without failing the run —
a count is a reading, not a judgment, so a scheduled run appearing is what the docs now
point at rather than a fault.

`--dispatch-stale` is the repair, and it is pinned the same way: a stale audit is started
on `main` (or the `--ref` it is given) with the job's token, an audit that is fresh or that
already has a run queued or working is left alone, a dispatch GitHub refused fails the run
while a lookup that could not be answered does not, an audit that never succeeded is
dispatched too, and without the flag nothing is started at all — the write belongs to a
hand dispatch, not to the required check. The run each dispatch started is named by its
address, read from the listing after the answer and told apart from the runs already there
by its id being newer than any the lookup before the dispatch showed; a run GitHub has not
written yet is read for again, one the answer gives no address for is addressed by its id,
and a listing that cannot be read leaves the press passing without an address rather than
failing a dispatch that succeeded. An audit left alone for a run already on its way is
named with every such run's address by the same rule, so the log says which runs held it
— a queued run behind a working one included — and a press where one stale audit is held
while another is started shows both lines apart. A press that starts an audit and a
scheduled workflow in one run shows both lines too, each naming the run its own dispatch
created. That address is the id where the answer leaves `html_url` out or empty, and a run
the answer names without a status reads as `open`, since it held the dispatch either way.
Both that line and the summary name the ref they are about, so a press on a branch does not
read as `main`'s. What a press spends on the API is pinned exactly as well: one last-success
lookup per audit, then, for each audit it starts, a dedupe lookup, the dispatch and the
listing the new run is read from — read again, as `started_note` does, while GitHub has not
written that run — beside one lookup of each scheduled workflow's newest `schedule` run,
`codeql.yml` and every other one the tree schedules, since those are what the press decides
whether to start, and a schedule it does start costs the same three on its own workflow; a
press with nothing stale beyond them spends nothing else. The lookup for a run already on
its way is tied to the ref the press dispatches on, so a run queued on
another branch cannot suppress the one `main` needs. A bound below the script's own is the
drill, and it is refused before anything is started when an audit is already past the
bound, since the success such a press would start would stand in for that finding for the
next day and a half; the press on a tree the watchdog calls fresh still starts every audit,
an unreadable lookup does not turn that refusal into a failure, and a success exactly as
old as the bound does not trigger it. Every line the press printed is appended to
`$GITHUB_STEP_SUMMARY` too, in the same order and with nothing between them, so the record
outlives the log — inside a fence one backtick longer than any the lines carry, with a
summary that cannot be written warning rather than failing the press.

    python3 Tools/test_check_audit_runs.py

Stdlib only.
"""

import contextlib
import hashlib
import importlib.util
import io
import os
import pathlib
import subprocess
import tempfile
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from unittest import mock

TOOLS = pathlib.Path(__file__).resolve().parent
TOOL = TOOLS / "check-audit-runs.py"
SPEC = importlib.util.spec_from_file_location("check_audit_runs", TOOL)
check_audit_runs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_audit_runs)

NOW = datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc)
STAMP = "%Y-%m-%dT%H:%M:%SZ"
REPO = TOOLS.parent


def git(*args, cwd=None):
    """(status, stdout, stderr) for one git command, or (None, "", "") if git cannot run.

    stderr is kept rather than dropped: a pin this cannot read has to say what git said,
    because that answer — an ambiguous prefix, a revision this checkout does not have — is
    the whole of why the record could not be held to the history it names.
    """
    try:
        done = subprocess.run(
            ["git", "--no-pager", *args],
            cwd=str(cwd or REPO),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return None, "", ""
    return done.returncode, done.stdout, done.stderr


def committer_date(body):
    """The UTC moment a commit object's `committer` line dates, or None.

    Read from `git cat-file commit` rather than from a `--format` of `git show`: the
    object's own header is one line per fact, so what comes back cannot be a tag's header
    or a second date, and a date that cannot be read here is a missing object rather than a
    shape this did not expect. The header ends at the first blank line, so a commit message
    that quotes a `committer` line is not read as the date.
    """
    for line in body.splitlines():
        if not line.strip():
            break
        if line.startswith("committer "):
            try:
                return datetime.fromtimestamp(int(line.split()[-2]), timezone.utc)
            except (IndexError, ValueError, OSError, OverflowError):
                return None
    return None


def schedule_at(folder, commit, path):
    """The `schedule:` crons `path` declares at one commit, or None when unreadable.

    Parsed with the tool's own reader rather than matched as text: a cron quoted in a
    comment, or a `cron:` inside a `run:` step, is not a trigger, and one cron's text can
    sit inside another's (`0 2 * * *` is in `10 2 * * *`), so what counts is the value the
    `schedule:` block declares. Whitespace is collapsed, as the nightly's reader holds
    `23  5 * * *` and `23 5 * * *` to be the same schedule.

    An empty list is a commit that can be read and does not carry the file: a branch that
    deleted the workflow does not declare a cron there, which is a different answer from a
    revision git cannot read at all. `ls-tree` separates the two before `show` is asked for
    contents, because `show` fails the same way for a missing path and a missing object.
    """
    status, listing, complaint = git(
        "ls-tree", "--name-only", commit, "--", path, cwd=folder
    )
    if status != 0:
        return None
    if not listing.strip():
        return []
    status, shown, complaint = git("show", f"{commit}:{path}", cwd=folder)
    if status != 0:
        return None
    return [" ".join(cron.split()) for cron in check_audit_runs.crons_in(shown)]


def parents_of(folder, commit):
    """The parents of `commit` in order, `[]` for a root commit, or None if unreadable."""
    status, line, complaint = git("rev-list", "--parents", "-n", "1", commit, cwd=folder)
    if status != 0 or not line.strip():
        return None
    return line.split()[1:]


def parent_of(folder, commit):
    """The commit `commit` sits on, or None for a root commit or one that cannot be read."""
    parents = parents_of(folder, commit)
    return parents[0] if parents else None


def sets_cron(folder, commit, path, cron):
    """Whether that commit's `schedule:` gained `cron` over the revision before it.

    The parsed schedule is compared, not the text, because a text count answers a different
    question: a commit that drops `0 1 * * *` from the schedule and quotes it in a comment
    leaves the string's count unchanged, and a move from `10 2 * * *` to `0 2 * * *` leaves
    `0 2 * * *`'s count unchanged because it was inside the old value all along, so both
    are invisible to `git log -S` and the commit that set the cron would be missed.

    False when the commit carries the workflow without that cron — a branch that deleted
    the file did not set anything — and None only when a revision cannot be read, which is
    a different failure from a history that does not contain the cron.
    """
    here = schedule_at(folder, commit, path)
    if here is None:
        return None
    if cron not in here:
        return False
    before = parent_of(folder, commit)
    if before is None:
        # A root commit has no revision to differ from: it is where the file, and the
        # cron, first landed.
        return True
    there = schedule_at(folder, before, path)
    if there is None:
        return None
    return cron not in there


def branch_setter(folder, first, second, path, cron):
    """The newest commit on a merged branch that set `cron`, and whether it was readable.

    Only commits reachable from the branch but not from the first parent are considered,
    so the branch's own change is credited rather than a merge that merely carried it.
    """
    status, listing, complaint = git("rev-list", second, f"^{first}", cwd=folder)
    if status != 0:
        return None, True
    for row in listing.split():
        touched = sets_cron(folder, row, path, cron)
        if touched is None:
            return None, True
        if touched:
            return row, False
    return None, False


def newest_setter(folder, commit, path, cron):
    """The commit that put `cron` on the first-parent line at `commit`, or None.

    Walks first parents, because a side branch's cron change that never reached the
    branch that is checked — changed and restored before integration — is not where the
    active schedule started. A commit that gains the cron over its first parent is the
    setter unless it is a merge whose other parent already carried the cron and whose own
    branch set it: that is ordinary integration, and the branch commit is the one that
    set the cron. When no branch commit set it, the value came from the shared ancestor,
    so the merge that put it back is the setter. The second answer is True only when a
    revision could not be read.
    """
    status, start, complaint = git("rev-parse", "--verify", f"{commit}^{{commit}}", cwd=folder)
    if status != 0 or not start.strip():
        return None, True
    current = start.strip()
    while True:
        here = schedule_at(folder, current, path)
        if here is None:
            return None, True
        parents = parents_of(folder, current)
        if parents is None:
            return None, True
        if cron not in here:
            if not parents:
                return None, False
            current = parents[0]
            continue
        if not parents:
            return current, False
        there = schedule_at(folder, parents[0], path)
        if there is None:
            return None, True
        if cron in there:
            current = parents[0]
            continue
        for other in parents[1:]:
            carried = schedule_at(folder, other, path)
            if carried is None:
                return None, True
            if cron in carried:
                setter, unreadable = branch_setter(folder, parents[0], other, path, cron)
                if unreadable:
                    return None, True
                if setter:
                    return setter, False
        return current, False


def pin_problem(workflow, entry, folder=REPO):
    """Why a `(moment, cron, commit)` record is not that commit's own date, or None.

    `folder` is the repository to read, so a test can build one whose history it knows.
    Three facts make a moment a pin rather than a note: the commit is in this checkout, the
    workflow at that commit's own `schedule:` declares the cron the entry names, and it is
    the commit that put that cron on the first-parent line — so a move counts, a comment
    quoting the cron does not, a merge that restores an older cron is the commit that
    restored it, and a merge that merely integrates a branch's move leaves the credit with
    the branch commit. A branch change that never reached the checked line, because it was
    changed and restored before integration, is not a start at all. The fourth is the date:
    the commit's own committer date, in UTC, has to be the moment recorded.

    The entry's commit is resolved to a full one first, with `^{commit}` so a tag names the
    commit it peels to and nothing else, and every read after that is of that full sha.
    A short one is an address rather than an identity — it names this commit only while no
    other object in the checkout shares it — so resolving it once, where git can say it is
    ambiguous, is what keeps the rest of the check from reading another object's bytes.
    """
    moment, cron, commit = entry
    path = f".github/workflows/{workflow}"
    status, resolved, complaint = git(
        "rev-parse", "--verify", f"{commit}^{{commit}}", cwd=folder
    )
    if status != 0 or not resolved.strip():
        said = " ".join(complaint.split()) or "git said nothing"
        return (
            f"{workflow}: {commit} is not a commit in this checkout carrying the workflow, "
            f"so the record names a commit this cannot read ({said})"
        )
    full = resolved.strip()
    wanted = " ".join(cron.split())
    carried = schedule_at(folder, full, path)
    if carried is None:
        return (
            f"{workflow}: {full} carries no readable {path}, so the record names a commit "
            "that cannot be where its cron landed"
        )
    if wanted not in carried:
        return (
            f"{workflow}: the workflow at {commit} carries no cron {cron!r}, so that commit "
            "is not where the entry's cron landed"
        )
    newest, unreadable = newest_setter(folder, "HEAD", path, wanted)
    if unreadable:
        return f"{workflow}: the commits that set {cron!r} could not be read"
    if newest != full:
        named = newest[:7] if newest else "no commit"
        return (
            f"{workflow}: {commit} is not the newest commit that set the cron {cron!r}; "
            f"{named} is"
        )
    status, body, complaint = git("cat-file", "commit", full, cwd=folder)
    landed = committer_date(body) if status == 0 else None
    if landed is None:
        return f"{workflow}: {full} carries no readable committer date"
    if check_audit_runs.stamp_of(moment) != landed:
        return (
            f"{workflow}: {commit} landed at {landed.strftime(STAMP)}, but the record says "
            f"{moment}"
        )
    return None


def ago(hours):
    return (NOW - timedelta(hours=hours)).strftime(STAMP)


def answer(hours=2.0, event="schedule", updated=True, created=None):
    """A one-run response for a success that finished `hours` ago."""
    run = {"id": 1, "event": event}
    run["updated_at" if updated else "created_at"] = ago(created if created is not None else hours)
    if updated and created is not None:
        run["created_at"] = ago(created)
    return {"total_count": 1, "workflow_runs": [run]}


def replies(mapping):
    """A fake request: the URL decides the answer, and an unlisted one is a bug."""

    def request(url, token=None):
        for needle, reply in mapping.items():
            if needle in url:
                return reply
        raise AssertionError(f"unexpected request: {url}")

    return request


TIP = "b" * 40
SKIPPED = "a" * 40
# The Actions context, dropped from the environment `run_main` gives the tool: a `Validate`
# job sets these for a pull request, and left in they would decide which runs are judged.
# `$GITHUB_STEP_SUMMARY` is dropped with them because `Validate` sets that for every step,
# so a press case would otherwise append to the runner's own summary.
ACTIONS_CONTEXT = (
    "GITHUB_EVENT_NAME",
    "GITHUB_REF",
    "GITHUB_SHA",
    "PR_HEAD_SHA",
    "PR_BASE_SHA",
    "PR_NUMBER",
    "GITHUB_STEP_SUMMARY",
)


def commits(*pairs):
    """A commit list from (sha, hours ago) pairs, newest first as GitHub returns it."""
    return [
        {
            "sha": sha,
            "commit": {"committer": {"date": ago(hours)}, "message": f"Merge {sha[:7]}"},
        }
        for sha, hours in pairs
    ]


def runs(*shas, event="push", created=3.0):
    """The runs an audit has, one per commit, each created `created` hours ago."""
    return {
        "total_count": len(shas),
        "workflow_runs": [
            {
                "id": index,
                "head_sha": sha,
                "event": event,
                "created_at": ago(created),
            }
            for index, sha in enumerate(shas, start=1)
        ],
    }


def counted(number):
    """A count answer: how many runs one trigger created, with the page not read."""
    return {"total_count": number, "workflow_runs": []}


def carried(name):
    """The contents answer for a workflow file `main` holds: it is there, not a 404."""
    return {"type": "file", "path": f".github/workflows/{name}", "sha": "0" * 40}


def healthy(**overrides):
    """A passing run's answers: a merge on main, every audit at its tip, and a nightly."""
    answers = {
        "runs?branch=main&head_sha": (runs(TIP), None),
        "commits?sha=main": (commits((TIP, 1.0)), None),
        # Every audit in the fixture is on `main`, which is the shape a repository of
        # running audits has: the lookup is asked only for one with no success there.
        "/contents/.github/workflows/": (carried("any-audit.yml"), None),
        "/contents/Tools/check-pins.py": (
            {"type": "file", "path": "Tools/check-pins.py", "sha": "0" * 40},
            None,
        ),
        "ci.yml/runs?event=schedule": (answer(2), None),
        "codeql.yml/runs?event=schedule": (answer(100), None),
        "codeql.yml/runs?branch=main&status=success": (answer(100), None),
        "macos.yml/runs?event=schedule": (answer(3), None),
        "security-scan.yml/runs?event=schedule": (answer(30), None),
        "actions/runs?event=schedule": (answer(3), None),
        "runs?event=schedule": (counted(0), None),
    }
    for name in check_audit_runs.audits():
        answers[name] = (answer(), None)
    answers.update(overrides)

    # `replies` takes the first needle it finds in a URL and every URL below carries a
    # workflow name, so a per-audit run answer has to be looked for first, then the one
    # every audit shares, and only then the plain name.
    def rank(needle):
        if "/contents/" in needle:
            # A contents URL carries a workflow name too, so it has to be looked for
            # before the name-only needle or a fixture would answer it with a run list.
            return 0
        if "head_sha" in needle:
            return 0
        if needle.startswith("runs?branch"):
            return 1
        if needle.startswith("commits"):
            return 2
        if "/runs?event=schedule" in needle:
            return 2
        if "event=schedule" in needle:
            return 3
        return 4

    # The longest needle breaks ties, so a per-audit answer to the tip lookup, or to the
    # contents lookup that says whether the file is on `main`, is asked before the one every
    # audit shares; the name breaks what length leaves equal. `sorted` alone would keep the
    # order they were inserted in.
    return {
        needle: answers[needle]
        for needle in sorted(
            answers, key=lambda needle: (rank(needle), -len(needle), needle)
        )
    }


def before(now, hours):
    """A stamp `hours` before an arbitrary clock, for a test whose `now` is not `NOW`."""
    return (now - timedelta(hours=hours)).strftime(STAMP)


def healthy_at(now, nightly=None):
    """`healthy` for a clock other than `NOW`, so only the nightly decides the verdict.

    Every audit and the tip are dated from `now`: left on `NOW` they would already be stale
    when a clock a day later is judged, and the run would exit non-zero for that rather than
    for the nightly the test is about.
    """
    audit = {
        "total_count": 1,
        "workflow_runs": [{"event": "schedule", "updated_at": before(now, 2)}],
    }
    elsewhere = {
        "total_count": 1,
        "workflow_runs": [{"event": "schedule", "updated_at": before(now, 3)}],
    }
    weekly = {
        "total_count": 1,
        "workflow_runs": [{"event": "schedule", "updated_at": before(now, 100)}],
    }
    return {
        "runs?branch=main&head_sha": (runs(TIP), None),
        "commits?sha=main": (commits((TIP, 1.0)), None),
        **{name: (audit, None) for name in check_audit_runs.audits()},
        "ci.yml/runs?event=schedule": (nightly, None),
        "codeql.yml/runs?event=schedule": (weekly, None),
        "codeql.yml/runs?branch=main&status=success": (weekly, None),
        "macos.yml/runs?event=schedule": (elsewhere, None),
        "security-scan.yml/runs?event=schedule": (elsewhere, None),
        "actions/runs?event=schedule": (elsewhere, None),
    }


def run_main(argv=(), request=None, send=None, now=NOW, environ=None, pause=None):
    """`main` with its streams captured: (exit status, stdout, stderr).

    The Actions context is dropped from the environment this runs in, because a `Validate`
    job runs this suite with a pull request's event, ref and sha set: left in, they would
    decide which runs are judged and a test would pass or fail by where it is run.
    `$GITHUB_STEP_SUMMARY` is dropped with them for the same reason, since a press case
    would otherwise append to the runner's own summary. `pause` is what the repair waits
    with between reads for a run GitHub has not written yet, so a test can record the wait
    instead of taking it.
    """
    out, err = io.StringIO(), io.StringIO()
    ambient = {
        key: value for key, value in os.environ.items() if key not in ACTIONS_CONTEXT
    }
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        with mock.patch.dict(os.environ, {**ambient, **(environ or {})}, clear=True):
            status = check_audit_runs.main(
                ["--repo", "owner/name", *argv],
                request=request,
                send=send,
                now=now,
                pause=pause,
            )
    return status, out.getvalue(), err.getvalue()


class Watched(unittest.TestCase):
    """Which workflows are watched, and that nothing is quietly left out."""

    def test_every_audit_in_the_tree_is_watched(self):
        self.assertEqual(
            check_audit_runs.audits(),
            [
                "key-drift-audit.yml",
                "main-health-audit.yml",
                "pin-audit.yml",
                "ruleset-audit.yml",
                "verify-release-audit.yml",
            ],
        )

    def test_the_list_is_the_one_the_rules_call_scheduled_audits(self):
        spec = importlib.util.spec_from_file_location(
            "check_workflows", TOOLS / "check-workflows.py"
        )
        check_workflows = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check_workflows)
        self.assertEqual(
            set(check_audit_runs.audits()),
            {audit["workflow"] for audit in check_workflows.SCHEDULED_AUDITS},
        )

    def test_a_workflow_outside_the_spelling_is_not_watched(self):
        watched = check_audit_runs.audits()
        self.assertNotIn("ci.yml", watched)
        self.assertNotIn("macos.yml", watched)

    def test_both_yaml_spellings_are_watched(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            for name in ("one-audit.yml", "two-audit.yaml", "three.yml"):
                (directory / name).write_text("on: {}\n", encoding="utf-8")
            self.assertEqual(
                check_audit_runs.audits(directory),
                ["one-audit.yml", "two-audit.yaml"],
            )

    def test_every_schedule_in_the_tree_is_watched(self):
        # Read from the trigger, not from a list: these two were scheduled and aged by
        # nothing until the set was derived, so a cron that stopped left no trace.
        scheduled = check_audit_runs.scheduled_workflows()
        self.assertEqual(
            check_audit_runs.other_scheduled(scheduled),
            ["macos.yml", "security-scan.yml"],
        )
        for name in check_audit_runs.audits():
            self.assertIn(name, scheduled)
        self.assertEqual(scheduled["codeql.yml"], ["37 21 * * 5"])
        self.assertEqual(scheduled["ci.yml"], ["23 5 * * *"])

    def test_a_workflow_with_no_schedule_is_not_in_the_set(self):
        self.assertNotIn("release.yml", check_audit_runs.scheduled_workflows())

    def test_a_cron_on_a_new_workflow_is_read_without_being_listed(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            (directory / "new.yaml").write_text(
                "on:\n  push:\n  schedule:\n    - cron: '0 4 * * 1'\n",
                encoding="utf-8",
            )
            (directory / "plain.yml").write_text("on:\n  push:\n", encoding="utf-8")
            self.assertEqual(
                check_audit_runs.scheduled_workflows(directory),
                {"new.yaml": ["0 4 * * 1"]},
            )

    def test_a_cron_printed_by_a_step_is_not_a_schedule(self):
        # Text rather than YAML: the block a schedule's crons are read from ends at the
        # first line that is not indented under it, so a step's own output is not read.
        text = (
            "on:\n  schedule:\n    - cron: '0 4 * * 1'\n"
            "jobs:\n  probe:\n    steps:\n      - run: |\n"
            "          echo '- cron: 0 0 * * *'\n"
        )
        self.assertEqual(check_audit_runs.crons_in(text), ["0 4 * * 1"])

    def test_a_comment_does_not_end_the_schedule_block(self):
        # A `#` line is not a key, so it cannot be the first unindented line: read that
        # way it ended the block before its entries, and the pin was judged against a
        # workflow that appeared to carry no cron where the file declared two.
        text = (
            "on:\n  schedule:\n# the nightly run\n    - cron: '0 2 * * *'\n"
            "    # a note between the entries\n    - cron: '23 5 * * *'\n"
        )
        self.assertEqual(
            check_audit_runs.crons_in(text), ["0 2 * * *", "23 5 * * *"]
        )
        # It runs the other way too: a comment below the block must not swallow the key
        # that really ends it, or a `run:` step's output could be read as a schedule.
        text = (
            "on:\n  schedule:\n    - cron: '0 2 * * *'\n# between the triggers\n"
            "jobs:\n  probe:\n    steps:\n      - run: |\n"
            "          echo '- cron: 0 0 * * *'\n"
        )
        self.assertEqual(check_audit_runs.crons_in(text), ["0 2 * * *"])

    def test_finding_no_audit_fails_instead_of_passing_empty(self):
        with mock.patch.object(check_audit_runs, "audits", lambda: []):
            status, out, err = run_main()
        self.assertEqual(status, 1)
        self.assertIn("no `*-audit.yml`", err)
        self.assertEqual(out, "")

    def test_no_repository_fails_before_asking_anything(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = check_audit_runs.main(["--repo", ""], request=replies({}), now=NOW)
        self.assertEqual(status, 1)
        self.assertIn("no repository", err.getvalue())


class CronBounds(unittest.TestCase):
    """The bound a schedule is aged against, read from the cron it carries."""

    def test_a_daily_cron_is_a_day(self):
        self.assertEqual(check_audit_runs.cron_period_hours("23 5 * * *"), 24.0)
        self.assertEqual(check_audit_runs.cron_period_hours("7,22,37,52 * * * *"), 24.0)
        self.assertEqual(check_audit_runs.cron_period_hours("* * * * *"), 24.0)

    def test_a_weekly_cron_is_a_week(self):
        self.assertEqual(check_audit_runs.cron_period_hours("37 21 * * 5"), 168.0)
        self.assertEqual(check_audit_runs.cron_period_hours("0 2 * * 0"), 168.0)
        self.assertEqual(check_audit_runs.cron_period_hours("0 2 * * 7"), 168.0)

    def test_several_days_a_week_is_the_longest_gap_between_them(self):
        self.assertEqual(check_audit_runs.cron_period_hours("37 21 * * 1,4"), 96.0)
        self.assertEqual(check_audit_runs.cron_period_hours("0 2 * * mon-fri"), 72.0)

    def test_a_slot_rarer_than_a_week_is_refused_rather_than_guessed(self):
        for cron in ("37 21 1 * *", "37 21 * 12 *", "37 21 * * 5,9", "37 21 * *", "nope"):
            self.assertIsNone(check_audit_runs.cron_period_hours(cron), cron)

    def test_the_bound_is_the_longest_slot_plus_a_day(self):
        self.assertEqual(check_audit_runs.schedule_bound(["37 21 * * 5"]), (192.0, None))
        self.assertEqual(check_audit_runs.schedule_bound(["23 5 * * *"]), (48.0, None))
        self.assertEqual(check_audit_runs.schedule_bound([]), (None, None))
        self.assertEqual(
            check_audit_runs.schedule_bound(["37 21 1 * *"]), (None, "37 21 1 * *")
        )

    def test_every_shipped_cron_gets_a_bound(self):
        scheduled = check_audit_runs.scheduled_workflows()
        for name, crons in scheduled.items():
            bound, unreadable = check_audit_runs.schedule_bound(crons)
            self.assertIsNotNone(bound, name)
            self.assertIsNone(unreadable, name)
        self.assertEqual(check_audit_runs.schedule_bound(scheduled["codeql.yml"])[0], 192.0)
        self.assertEqual(check_audit_runs.schedule_bound(scheduled["macos.yml"])[0], 48.0)
        self.assertEqual(
            check_audit_runs.schedule_bound(scheduled["security-scan.yml"])[0], 192.0
        )


class Reading(unittest.TestCase):
    """What a response says about the last success."""

    def test_the_first_run_is_the_newest_success(self):
        body = answer()
        self.assertEqual(check_audit_runs.moment_of(check_audit_runs.newest_success(body)),
                         NOW - timedelta(hours=2))

    def test_no_runs_is_no_success(self):
        self.assertIsNone(check_audit_runs.newest_success({"total_count": 0, "workflow_runs": []}))
        self.assertIsNone(check_audit_runs.newest_success({"total_count": 1}))
        self.assertIsNone(check_audit_runs.newest_success(None))

    def test_a_zero_count_does_not_hide_a_run(self):
        body = answer()
        body["total_count"] = 0
        self.assertIsNotNone(check_audit_runs.newest_success(body))

    def test_the_last_success_is_read_on_main(self):
        # The push and `schedule` triggers fire on `main`, so a success on another ref is
        # not freshness for them: the lookup asks for that branch alone.
        self.assertEqual(
            check_audit_runs.runs_url("owner/name", "pin-audit.yml", "main"),
            "https://api.github.com/repos/owner/name/actions/workflows/pin-audit.yml"
            "/runs?branch=main&status=success&per_page=1",
        )

    def test_the_last_success_is_read_on_the_ref_it_is_asked_about(self):
        self.assertEqual(
            check_audit_runs.runs_url("owner/name", "pin-audit.yml", "release"),
            "https://api.github.com/repos/owner/name/actions/workflows/pin-audit.yml"
            "/runs?branch=release&status=success&per_page=1",
        )

    def test_the_conclusion_time_is_preferred_over_the_trigger(self):
        run = {"created_at": ago(40), "updated_at": ago(1)}
        moment = check_audit_runs.moment_of(run)
        self.assertEqual(moment, NOW - timedelta(hours=1))

    def test_a_run_without_a_conclusion_time_ages_from_its_trigger(self):
        run = {"created_at": ago(3)}
        self.assertEqual(check_audit_runs.moment_of(run), NOW - timedelta(hours=3))

    def test_an_unreadable_stamp_is_unknown_rather_than_a_date(self):
        self.assertIsNone(check_audit_runs.moment_of({"updated_at": "last tuesday"}))
        self.assertIsNone(check_audit_runs.moment_of({}))


class Verdicts(unittest.TestCase):
    """The bound, both sides of it, and what each state says."""

    def verdict(self, body, bound=36.0):
        return check_audit_runs.verdict(
            "pin-audit.yml", check_audit_runs.newest_success(body), NOW, bound
        )

    def test_a_success_from_this_morning_is_fresh(self):
        ok, message = self.verdict(answer(2))
        self.assertIs(ok, True)
        self.assertIn("last succeeded 2.0h ago", message)
        self.assertIn("by schedule", message)

    def test_a_run_exactly_as_old_as_the_bound_still_passes(self):
        ok, _ = self.verdict(answer(36))
        self.assertIs(ok, True)

    def test_an_older_run_fails_and_names_the_age_and_the_bound(self):
        ok, message = self.verdict(answer(41.5))
        self.assertIs(ok, False)
        self.assertIn("41.5h ago", message)
        self.assertIn("36h bound", message)
        self.assertIn("sixty days without activity", message)

    def test_the_failure_names_the_workflow_that_starts_the_missing_run(self):
        # The required job that prints this holds `actions: read`, so the line has to name
        # the one file that can dispatch; "the workflow" leaves the reader to find it, and
        # the reader is looking at a red check, not at `.github/workflows`.
        _, message = self.verdict(answer(41.5))
        self.assertIn(".github/workflows/dispatch-stale-audits.yml", message)
        self.assertIn("from the Actions tab", message)
        self.assertNotIn("the workflow once by hand", message)

    def test_the_failure_blames_a_skipped_slot_rather_than_a_busy_minute(self):
        # The dispatcher here produced two runs in a day of a quarter-hourly cron, so a
        # line that offers "its minute is busy" as the explanation reads as one lost run
        # and hides how often a live schedule goes quiet.
        _, message = self.verdict(answer(41.5))
        self.assertIn("skips its slot", message)
        self.assertNotIn("busy", message)

    def test_never_succeeding_fails_and_says_so(self):
        ok, message = self.verdict({"total_count": 0, "workflow_runs": []})
        self.assertIs(ok, False)
        self.assertIn("no successful run at all", message)

    def test_a_run_with_no_readable_date_is_unknown(self):
        ok, message = self.verdict({"workflow_runs": [{"updated_at": "nope"}]})
        self.assertIsNone(ok)
        self.assertIn("unknown", message)
        self.assertIn("pin-audit.yml", message)

    def test_a_dispatch_is_named_as_the_event_that_produced_the_success(self):
        ok, message = self.verdict(answer(1, event="workflow_dispatch"))
        self.assertIs(ok, True)
        self.assertIn("by workflow_dispatch", message)


class Running(unittest.TestCase):
    """The whole run: what it asks, what it prints and what it exits with."""

    def test_every_fresh_audit_passes_and_each_is_named(self):
        status, out, err = run_main(
            request=replies(healthy(**{"pin-audit.yml": (answer(2), None),
                                      "ruleset-audit.yml": (answer(3), None),
                                      "main-health-audit.yml": (answer(1), None)}))
        )
        self.assertEqual(status, 0)
        self.assertIn("ok pin-audit.yml last succeeded 2.0h ago", out)
        self.assertIn("ok ruleset-audit.yml last succeeded 3.0h ago", out)
        self.assertIn("ok main-health-audit.yml last succeeded 1.0h ago", out)
        self.assertIn("5 of 5 audit(s) fresh, 0 stale, 0 unknown", out)
        self.assertEqual(err, "")

    def test_the_scheduled_count_is_printed_for_every_audit(self):
        status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 0)
        for name in check_audit_runs.audits():
            self.assertIn(f"record {name}: no run created by `schedule` so far", out)
        self.assertEqual(err, "")

    def test_a_scheduled_run_is_counted_and_named(self):
        status, out, _ = run_main(
            request=replies(
                healthy(**{"main-health-audit.yml/runs?event=schedule": (counted(2), None)})
            )
        )
        self.assertEqual(status, 0)
        self.assertIn(
            "record main-health-audit.yml: 2 runs created by `schedule` so far", out
        )
        self.assertIn("record pin-audit.yml: no run created by `schedule` so far", out)

    def test_one_scheduled_run_is_not_plural(self):
        _, out, _ = run_main(
            request=replies(
                healthy(**{"main-health-audit.yml/runs?event=schedule": (counted(1), None)})
            )
        )
        self.assertIn(
            "record main-health-audit.yml: 1 run created by `schedule` so far", out
        )

    def test_the_count_asks_for_that_event_and_passes_the_token(self):
        seen = []

        def request(url, token=None):
            seen.append((url, token))
            if "/commits" in url:
                return commits((TIP, 1.0)), None
            if "head_sha=" in url:
                return runs(TIP), None
            if "event=schedule" in url:
                # This case is about the audits' counts: the schedules beside them are
                # given a run so their own waits and bounds do not decide the exit code.
                if any(f"/{name}/runs?event=schedule" in url for name in check_audit_runs.audits()):
                    return counted(0), None
                return answer(), None
            return answer(), None

        status, _, _ = run_main(request=request, environ={"GITHUB_TOKEN": "a-token"})
        self.assertEqual(status, 0)
        # The nightly's own lookup and the repository-wide one carry that event too; these
        # are the audits' counts, one each.
        counted_urls = [
            (url, token)
            for url, token in seen
            if any(f"/{name}/runs?event=schedule" in url for name in check_audit_runs.audits())
        ]
        self.assertEqual(len(counted_urls), len(check_audit_runs.audits()))
        for name in check_audit_runs.audits():
            self.assertIn(
                (
                    "https://api.github.com/repos/owner/name/actions/workflows/"
                    f"{name}/runs?event=schedule&per_page=1",
                    "a-token",
                ),
                counted_urls,
            )

    def test_an_unreadable_count_is_printed_and_does_not_fail_the_run(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "main-health-audit.yml/runs?event=schedule": (
                            None,
                            "api.github.com answered HTTP 500",
                        )
                    }
                )
            )
        )
        self.assertEqual(status, 0)
        self.assertIn(
            "record main-health-audit.yml: the runs `schedule` created could not be counted",
            out,
        )
        self.assertIn("api.github.com answered HTTP 500", out)
        self.assertEqual(err, "")

    def test_a_count_answer_without_a_number_is_unreadable(self):
        _, out, _ = run_main(
            request=replies(
                healthy(
                    **{
                        "main-health-audit.yml/runs?event=schedule": (
                            {"workflow_runs": []},
                            None,
                        )
                    }
                )
            )
        )
        self.assertIn(
            "record main-health-audit.yml: the answer did not say how many runs "
            "`schedule` created",
            out,
        )

    def test_the_lookup_asks_for_the_newest_success_and_passes_the_token(self):
        seen = []

        def request(url, token=None):
            seen.append((url, token))
            if "/commits" in url:
                return commits((TIP, 1.0)), None
            if "head_sha=" in url:
                return runs(TIP), None
            return answer(), None

        status, _, _ = run_main(
            request=request, environ={"GITHUB_TOKEN": "a-token"}
        )
        self.assertEqual(status, 0)
        urls = [url for url, _ in seen]
        self.assertEqual(
            len(urls),
            21,
            "five successes, five counts, the tip of main, five run lookups, the "
            "nightly, the weekly scan and its own cron record, and the two schedules "
            "with no watch of their own",
        )
        self.assertIn(
            "https://api.github.com/repos/owner/name/actions/workflows/codeql.yml/runs"
            "?event=schedule&per_page=1",
            urls,
        )
        self.assertIn(
            "https://api.github.com/repos/owner/name/actions/workflows/ci.yml/runs"
            "?event=schedule&per_page=1",
            urls,
        )
        self.assertIn(
            "https://api.github.com/repos/owner/name/commits?sha=main&per_page=1", urls
        )
        for name in ("pin-audit.yml", "ruleset-audit.yml", "main-health-audit.yml"):
            self.assertIn(
                "https://api.github.com/repos/owner/name/actions/workflows/"
                f"{name}/runs?branch=main&status=success&per_page=1",
                urls,
            )
            self.assertIn(
                "https://api.github.com/repos/owner/name/actions/workflows/"
                f"{name}/runs?branch=main&head_sha={TIP}&per_page=1",
                urls,
            )
            self.assertIn(
                "https://api.github.com/repos/owner/name/actions/workflows/"
                f"{name}/runs?event=schedule&per_page=1",
                urls,
            )
        for _, token in seen:
            self.assertEqual(token, "a-token")

    def test_one_stale_audit_fails_the_run_and_is_named(self):
        status, out, err = run_main(
            request=replies(healthy(**{"pin-audit.yml": (answer(2), None),
                                       "ruleset-audit.yml": (answer(50), None),
                                       "main-health-audit.yml": (answer(4), None)}))
        )
        self.assertEqual(status, 1)
        self.assertIn("ok pin-audit.yml", out)
        self.assertIn("ok main-health-audit.yml", out)
        self.assertIn("FAIL: ruleset-audit.yml last succeeded 50.0h ago", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale, 0 unknown", out)

    def test_an_audit_that_never_succeeded_fails_the_run(self):
        status, _, err = run_main(
            request=replies(healthy(**{"ruleset-audit.yml": (
                {"total_count": 0, "workflow_runs": []}, None)}))
        )
        self.assertEqual(status, 1)
        self.assertIn("no successful run at all", err)

    def test_an_unanswerable_request_is_unknown_and_does_not_fail_the_run(self):
        status, out, err = run_main(
            request=replies(healthy(**{"ruleset-audit.yml": (
                None, "api.github.com answered HTTP 403")}))
        )
        self.assertEqual(status, 0)
        self.assertIn("unknown ruleset-audit.yml: api.github.com answered HTTP 403", out)
        self.assertIn("4 of 5 audit(s) fresh, 0 stale, 1 unknown", out)
        self.assertEqual(err, "")

    def test_the_flag_decides_the_age_not_the_constant(self):
        fresh, _, _ = run_main(request=replies(healthy(**{"audit": (answer(1), None)})))
        self.assertEqual(fresh, 0)
        stale, _, err = run_main(
            ["--max-age-hours", "0.5"],
            request=replies(healthy(**{"audit": (answer(1), None)})),
        )
        self.assertEqual(stale, 1)
        self.assertIn("0.5h bound", err)

    def test_a_body_that_will_not_parse_is_unknown(self):
        status, out, _ = run_main(request=lambda url, token=None: ("not a dict", None))
        self.assertEqual(status, 0)
        self.assertIn("unknown pin-audit.yml", out)
        self.assertIn("unknown ruleset-audit.yml", out)
        self.assertIn("unknown main-health-audit.yml", out)


class Nightly(unittest.TestCase):
    """`ci.yml`'s own `schedule`: the run that judges a tip nothing else touches."""

    EMPTY = {"total_count": 0, "workflow_runs": []}

    def test_a_nightly_that_fired_this_morning_is_fresh_and_named(self):
        status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("ok ci.yml's nightly run last fired 2.0h ago", out)
        self.assertIn("the nightly ci.yml fired", out)

    def test_the_lookup_filters_the_schedule_event(self):
        # `ci.yml` runs all day on pushes and pull requests: its newest run answers a
        # different question, and reading it would call the cron fresh forever.
        status, _, _ = run_main(
            request=replies(healthy(**{"ci.yml/runs?event=schedule": (answer(2), None)}))
        )
        self.assertEqual(status, 0)
        self.assertIn("event=schedule", check_audit_runs.schedule_runs_url("owner/name"))
        self.assertNotIn("status=success", check_audit_runs.schedule_runs_url("owner/name"))

    def test_a_nightly_past_the_bound_fails_and_names_the_schedule(self):
        status, out, err = run_main(
            request=replies(healthy(**{"ci.yml/runs?event=schedule": (answer(41.5), None)}))
        )
        self.assertEqual(status, 1)
        self.assertIn("ci.yml's nightly run last fired 41.5h ago", err)
        self.assertIn("36h bound", err)
        self.assertIn("only run that judges a tip of main", err)
        self.assertIn("sixty days without activity", err)
        self.assertIn("Re-enable the workflow's schedule in the Actions tab", err)
        self.assertIn("the nightly ci.yml has stopped firing", out)

    def test_the_bound_is_the_flag_for_the_nightly_too(self):
        fresh, _, _ = run_main(
            request=replies(healthy(**{"ci.yml/runs?event=schedule": (answer(1), None)}))
        )
        self.assertEqual(fresh, 0)
        stale, _, err = run_main(
            ["--max-age-hours", "0.5"],
            request=replies(healthy(**{"ci.yml/runs?event=schedule": (answer(1), None)})),
        )
        self.assertEqual(stale, 1)
        self.assertIn("0.5h bound", err)

    def test_a_red_nightly_still_proves_the_cron_fires(self):
        # The question is whether the cron fired, not whether the tree is sound: that red
        # is already a red required check on the tip, and the audit that files it.
        body = {
            "total_count": 1,
            "workflow_runs": [
                {"event": "schedule", "updated_at": ago(2), "conclusion": "failure"}
            ],
        }
        status, out, err = run_main(
            request=replies(healthy(**{"ci.yml/runs?event=schedule": (body, None)}))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("ok ci.yml's nightly run last fired 2.0h ago", out)

    def test_a_schedule_that_never_fired_passes_and_names_which_silence_it_is(self):
        # A cron added a moment ago looks exactly like one GitHub is dropping, so this is
        # `waiting` rather than red; another workflow's cron firing says which it is.
        status, out, err = run_main(
            request=replies(healthy(**{
                "ci.yml/runs?event=schedule": (self.EMPTY, None),
                "actions/runs?event=schedule": (answer(3), None),
            }))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "waiting ci.yml: no run has ever been created by its `schedule` event", out
        )
        self.assertIn("while another workflow's `schedule` ran 3.0h ago", out)
        self.assertIn("GitHub's scheduler is alive here", out)
        self.assertIn("the nightly ci.yml has never fired here", out)

    def test_a_repository_where_no_cron_has_run_says_the_question_is_one_level_out(self):
        status, out, _ = run_main(
            request=replies(healthy(**{
                "ci.yml/runs?event=schedule": (self.EMPTY, None),
                "actions/runs?event=schedule": (self.EMPTY, None),
            }))
        )
        self.assertEqual(status, 0)
        self.assertIn("the silence is not this workflow's alone", out)

    def test_an_unreadable_scheduled_run_elsewhere_still_reports_the_nightly(self):
        status, out, _ = run_main(
            request=replies(healthy(**{
                "ci.yml/runs?event=schedule": (self.EMPTY, None),
                "actions/runs?event=schedule": (None, "api.github.com answered HTTP 500"),
            }))
        )
        self.assertEqual(status, 0)
        self.assertIn("other scheduled runs could not be read", out)
        self.assertIn("api.github.com answered HTTP 500", out)

    def test_a_nightly_with_no_readable_date_is_unknown_and_does_not_fail(self):
        body = {"workflow_runs": [{"event": "schedule", "updated_at": "nope"}]}
        status, out, err = run_main(
            request=replies(healthy(**{"ci.yml/runs?event=schedule": (body, None)}))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("unknown ci.yml: the run the API returned for its `schedule`", out)

    def test_an_unanswerable_nightly_request_is_unknown_and_does_not_fail(self):
        status, out, err = run_main(
            request=replies(healthy(**{
                "ci.yml/runs?event=schedule": (None, "api.github.com answered HTTP 403")
            }))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("unknown ci.yml: api.github.com answered HTTP 403", out)

    def test_the_repair_mode_does_not_read_the_nightly(self):
        # It reads the other schedules now, to start the workflows behind them, but the
        # nightly is not one of them: the press does not judge the tip.
        def request(url, token=None):
            if "status=success" in url:
                return answer(), None
            if "/workflows/ci.yml/" in url:
                raise AssertionError(f"the repair mode must not read the nightly: {url}")
            if "event=schedule" in url:
                return answer(3), None
            raise AssertionError(f"unexpected request: {url}")

        status, out, err = run_main(["--dispatch-stale"], request=request)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertNotIn("nightly", out)

    # The start point: `waiting` with no end is a check that certifies nothing, so the
    # nightly is aged from when its cron reached `main` and the first slot after it.
    LANDED = datetime(2026, 12, 4, 10, 2, 30, tzinfo=timezone.utc)
    FIRST = datetime(2026, 12, 5, 5, 23, 0, tzinfo=timezone.utc)

    def test_the_start_point_is_the_cron_in_the_shipped_workflow(self):
        since, due = check_audit_runs.nightly_start()
        self.assertEqual(
            check_audit_runs.stamp_of(check_audit_runs.NIGHTLY_SINCE[0]), self.LANDED
        )
        self.assertEqual(check_audit_runs.nightly_cron(), (23, 5))
        self.assertEqual((since, due), (self.LANDED, self.FIRST))

    def test_the_recorded_pair_dates_the_cron_ci_carries(self):
        # The moment is a date for a trigger only while the cron beside it is the one the
        # file carries: `nightly_drift` holds the shipped pair to the cron the wait reads.
        self.assertEqual(check_audit_runs.NIGHTLY_SINCE[1], "23 5 * * *")
        self.assertEqual(check_audit_runs.nightly_cron_text(), "23 5 * * *")
        self.assertIsNone(check_audit_runs.nightly_drift())

    def test_a_nightly_cron_moved_without_its_start_fails(self):
        # A cron moved alone leaves the recorded moment dating the old hour, so the wait
        # would end against a trigger the file no longer carries.
        with mock.patch.object(
            check_audit_runs, "nightly_cron_text", lambda *a, **k: "0 9 * * *"
        ):
            status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 1)
        self.assertIn(
            "FAIL: ci.yml: its `NIGHTLY_SINCE` entry records the cron '23 5 * * *'", err
        )
        self.assertIn("the file carries '0 9 * * *'", err)
        self.assertIn("record the cron the file carries in `", err)
        self.assertIn(
            "1 recorded start(s) no longer date the cron their file carries", out
        )

    def test_a_re_recorded_nightly_pair_passes(self):
        with mock.patch.object(
            check_audit_runs, "nightly_cron_text", lambda *a, **k: "0 9 * * *"
        ), mock.patch.object(
            check_audit_runs,
            "NIGHTLY_SINCE",
            (
                "2026-12-04T10:02:30Z",
                "0 9 * * *",
                "1c3e6bedf6bef2aae063afadce56e585b95e3210",
            ),
        ):
            status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 0)
        self.assertEqual(err, "")

    def test_the_first_slot_is_the_next_one_after_the_schedule_landed(self):
        first = check_audit_runs.first_slot
        # The schedule landed after its own slot had passed: the next day's slot is first.
        self.assertEqual(first(self.LANDED, 23, 5), self.FIRST)
        # A cron whose hour is still ahead that day fires the same day.
        self.assertEqual(
            first(datetime(2026, 12, 5, 4, 0, tzinfo=timezone.utc), 23, 5),
            self.FIRST,
        )
        # Landed inside its own minute: strictly after, so the next day's slot.
        self.assertEqual(
            first(self.FIRST, 23, 5), datetime(2026, 12, 6, 5, 23, tzinfo=timezone.utc)
        )

    def test_a_cron_that_cannot_be_read_is_unreadable_rather_than_guessed(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            (directory / check_audit_runs.NIGHTLY_WORKFLOW).write_text(
                "on: {}\n", encoding="utf-8"
            )
            self.assertIsNone(check_audit_runs.nightly_cron(directory))
            self.assertIsNone(check_audit_runs.nightly_cron(directory / "absent"))

    def test_a_schedule_still_waiting_for_its_first_slot_stays_waiting_and_says_when_it_ends(
        self,
    ):
        status, out, err = run_main(
            now=datetime(2026, 12, 4, 14, 22, tzinfo=timezone.utc),
            request=replies(
                healthy_at(datetime(2026, 12, 4, 14, 22, tzinfo=timezone.utc), self.EMPTY)
            ),
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("waiting ci.yml: no run has ever been created", out)
        self.assertIn("The cron reached `main` at 2026-12-04T10:02:30Z", out)
        self.assertIn("its first slot is 2026-12-05T05:23:00Z", out)
        self.assertIn("`waiting` ends at 2026-12-06T17:23:00Z", out)

    def test_a_schedule_that_missed_its_first_slot_and_the_bound_fails(self):
        status, out, err = run_main(
            now=datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc),
            request=replies(
                healthy_at(datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc), self.EMPTY)
            ),
        )
        self.assertEqual(status, 1)
        self.assertIn("FAIL: ci.yml: no run has ever been created", err)
        self.assertIn("since it reached `main` at 2026-12-04T10:02:30Z", err)
        self.assertIn("its first was 2026-12-05T05:23:00Z", err)
        self.assertIn("ran out at 2026-12-06T17:23:00Z", err)
        self.assertIn(
            "record the moment it landed, and the cron beside it, in `NIGHTLY_SINCE`", err
        )
        self.assertIn("has produced no run since its schedule reached main", out)

    def test_the_bound_is_the_flag_for_the_end_of_the_wait_too(self):
        clock = self.FIRST + timedelta(hours=1)
        status, _, err = run_main(
            ["--max-age-hours", "0.5"],
            now=clock,
            request=replies(healthy_at(clock, self.EMPTY)),
        )
        self.assertEqual(status, 1)
        self.assertIn("the 0.5h bound from it ran out", err)

    def test_a_cron_that_cannot_be_read_leaves_the_wait_unjudged(self):
        # `Tools/check-workflows.py` is where a missing daily cron fails; a start this could
        # not compute is not evidence that GitHub dropped a run, so it stays `waiting` and
        # says which half was missing rather than passing silently.
        clock = datetime(2027, 1, 1, tzinfo=timezone.utc)
        with mock.patch.object(check_audit_runs, "nightly_cron", lambda *a, **k: None):
            status, out, err = run_main(
                now=clock, request=replies(healthy_at(clock, self.EMPTY))
            )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("when it was first due cannot be worked out", out)
        self.assertIn("no daily `cron:` could be read", out)
        self.assertIn("`Tools/check-workflows.py` holds the daily cron in place", out)

    def test_the_verdicts_name_the_four_states(self):
        fired, fired_line = check_audit_runs.schedule_verdict(
            "ci.yml", {"event": "schedule", "updated_at": ago(2)}, NOW, 36.0
        )
        self.assertEqual(fired, "fired")
        self.assertIn("2.0h ago", fired_line)
        never, never_line = check_audit_runs.schedule_verdict("ci.yml", None, NOW, 36.0)
        self.assertEqual(never, "never")
        self.assertIn("no run has ever been created", never_line)
        missed, missed_line = check_audit_runs.schedule_verdict(
            "ci.yml", {"updated_at": ago(40)}, NOW, 36.0
        )
        self.assertEqual(missed, "missed")
        self.assertIn("40.0h ago", missed_line)
        unknown, _ = check_audit_runs.schedule_verdict(
            "ci.yml", {"updated_at": "nope"}, NOW, 36.0
        )
        self.assertEqual(unknown, "unknown")

    def test_the_nightly_name_is_the_workflow_the_rules_name_their_required_checks_in(self):
        spec = importlib.util.spec_from_file_location(
            "check_workflows", TOOLS / "check-workflows.py"
        )
        check_workflows = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check_workflows)
        self.assertEqual(check_audit_runs.NIGHTLY_WORKFLOW, check_workflows.CI_WORKFLOW)
        self.assertNotIn(check_audit_runs.NIGHTLY_WORKFLOW, check_audit_runs.audits())


class Weekly(unittest.TestCase):
    """`codeql.yml`'s own `schedule`: the only run that re-reads unchanged code."""

    EMPTY = {"total_count": 0, "workflow_runs": []}
    # The watchdog ages the workflow's newest success of any trigger, on the judged branch:
    # a dispatch re-reads the same code as a cron run, so it is a repair rather than a run
    # that leaves the line red.
    LOOKUP = "codeql.yml/runs?branch=main&status=success&per_page=1"

    def weekly(self, **overrides):
        answers = {
            self.LOOKUP: (
                {
                    "total_count": 1,
                    "workflow_runs": [
                        {
                            "event": "schedule",
                            "updated_at": ago(100),
                            "conclusion": "success",
                        }
                    ],
                },
                None,
            )
        }
        answers.update(overrides)
        return replies(healthy(**answers))

    def test_a_weekly_scan_inside_the_bound_is_fresh_and_named(self):
        status, out, err = run_main(request=self.weekly())
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("ok codeql.yml's newest successful scan is 100.0h ago", out)
        self.assertIn(", by schedule", out)
        self.assertIn("the weekly codeql.yml scan is fresh", out)

    def test_a_scan_past_eight_days_fails_and_names_the_bound(self):
        stale = {
            "total_count": 1,
            "workflow_runs": [
                {"event": "schedule", "updated_at": ago(200), "conclusion": "success"}
            ],
        }
        status, out, err = run_main(
            request=self.weekly(**{self.LOOKUP: (stale, None)})
        )
        self.assertEqual(status, 1)
        self.assertIn("codeql.yml's newest successful scan is 200.0h ago", err)
        self.assertIn("192h bound", err)
        self.assertIn(
            "Dispatch `.github/workflows/dispatch-stale-audits.yml` once from the Actions "
            "tab",
            err,
        )
        self.assertIn("a successful run of it, whatever the trigger, clears this line", err)
        self.assertIn("the weekly codeql.yml scan is stale", out)

    def test_a_scan_exactly_at_the_bound_still_passes(self):
        status, _, err = run_main(
            request=self.weekly(
                **{
                    self.LOOKUP: (
                        {
                            "total_count": 1,
                            "workflow_runs": [
                                {
                                    "event": "schedule",
                                    "updated_at": ago(192),
                                    "conclusion": "success",
                                }
                            ],
                        },
                        None,
                    )
                }
            )
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")

    def test_a_schedule_run_and_a_dispatch_run_both_clear_the_scan(self):
        # The line is aged from the workflow's newest success of any trigger, so the run a
        # press starts on `main` clears the `Validate` legs a stale scan turned red, and a
        # cron's own run still does.
        for event in ("schedule", "workflow_dispatch"):
            with self.subTest(event=event):
                run = {
                    "event": event,
                    "updated_at": ago(100),
                    "conclusion": "success",
                }
                status, out, err = run_main(
                    request=self.weekly(
                        **{
                            self.LOOKUP: (
                                {"total_count": 1, "workflow_runs": [run]},
                                None,
                            )
                        }
                    )
                )
                self.assertEqual(status, 0)
                self.assertEqual(err, "")
                self.assertIn(
                    "ok codeql.yml's newest successful scan is 100.0h ago", out
                )
                self.assertIn(f", by {event}", out)
                self.assertIn("the weekly codeql.yml scan is fresh", out)

    def test_the_flag_does_not_move_the_weekly_bound(self):
        # `--max-age-hours` is the daily bound: a day and a half would call every ordinary
        # skipped weekly slot a stopped cron.
        status, out, _ = run_main(["--max-age-hours", "0.5"], request=self.weekly())
        self.assertEqual(status, 1)
        self.assertIn("ok codeql.yml's newest successful scan is 100.0h ago", out)

    def test_the_lookup_asks_for_the_newest_success_and_not_an_event(self):
        # A `schedule` filter would hide the dispatch run this line now counts, and a
        # lookup without `status=success` would read a red scan as a fresh one.
        url = check_audit_runs.runs_url(
            "owner/name", check_audit_runs.CODEQL_WORKFLOW, "main"
        )
        self.assertIn("/workflows/codeql.yml/runs?branch=main&status=success", url)
        self.assertNotIn("event=", url)
        self.assertTrue(url.endswith(self.LOOKUP))

    def test_the_cron_is_recorded_even_when_a_dispatch_clears_the_line(self):
        # A dispatch success clears the scan's line, so the cron's own age is a record: it
        # is printed with the newest `schedule` run's age whatever that run concluded, and
        # neither a stopped cron nor an answer that cannot be read fails the run.
        stopped = {
            "total_count": 1,
            "workflow_runs": [
                {
                    "event": "schedule",
                    "conclusion": "failure",
                    "updated_at": ago(215),
                }
            ],
        }
        dispatch = {
            "total_count": 1,
            "workflow_runs": [
                {
                    "event": "workflow_dispatch",
                    "conclusion": "success",
                    "updated_at": ago(2),
                }
            ],
        }
        status, out, err = run_main(
            request=self.weekly(
                **{
                    self.LOOKUP: (dispatch, None),
                    "codeql.yml/runs?event=schedule": (stopped, None),
                }
            )
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "record codeql.yml's `schedule` last fired 215.0h ago "
            f"({ago(215)}, failure)",
            out,
        )
        status, out, err = run_main(
            request=self.weekly(
                **{
                    "codeql.yml/runs?event=schedule": (
                        None,
                        "api.github.com answered HTTP 500",
                    ),
                }
            )
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "record codeql.yml: the runs `schedule` created could not be read "
            "(api.github.com answered HTTP 500)",
            out,
        )

    def test_a_schedule_answer_that_is_not_an_object_is_recorded_as_unreadable(self):
        # The record line is a reading, so an answer it cannot read is said to be unreadable
        # and the run still passes: the cron's age is not a verdict here.
        status, out, err = run_main(
            request=self.weekly(
                **{"codeql.yml/runs?event=schedule": (["not an object"], None)}
            )
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "record codeql.yml: the runs `schedule` created could not be read "
            "(not a JSON object)",
            out,
        )

    def test_a_schedule_that_never_fired_waits_rather_than_failing(self):
        status, out, err = run_main(
            request=self.weekly(**{self.LOOKUP: (self.EMPTY, None)})
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "waiting codeql.yml: no successful run of any trigger", out
        )
        self.assertIn("the weekly codeql.yml scan has no successful run here", out)

    def test_a_weekly_run_with_no_readable_date_is_unknown_and_does_not_fail(self):
        status, out, _ = run_main(
            request=self.weekly(
                **{
                    self.LOOKUP: (
                        {"workflow_runs": [{"event": "schedule", "updated_at": "nope"}]},
                        None,
                    )
                }
            )
        )
        self.assertEqual(status, 0)
        self.assertIn("unknown codeql.yml", out)

    def test_an_unanswerable_weekly_request_is_unknown_and_does_not_fail(self):
        status, out, _ = run_main(
            request=self.weekly(
                **{
                    self.LOOKUP: (
                        None,
                        "api.github.com answered HTTP 403",
                    )
                }
            )
        )
        self.assertEqual(status, 0)
        self.assertIn("unknown codeql.yml: api.github.com answered HTTP 403", out)

    def test_the_repair_mode_reads_the_weekly_scan_to_start_it(self):
        # It reads the newest `schedule` run to decide whether to start the workflow, not
        # to age it: a fresh scan is left alone, and a stale one is started.
        sent = []

        def request(url, token=None):
            if "event=workflow_dispatch" in url:
                return {"workflow_runs": [{"id": 99}]}, None
            if "status=success" in url:
                return answer(), None
            if "event=schedule" in url:
                return answer(200), None
            if "per_page=10" in url:
                return {"workflow_runs": []}, None
            raise AssertionError(f"unexpected request: {url}")

        status, out, err = run_main(
            ["--dispatch-stale"],
            request=request,
            send=lambda url, ref, token=None: sent.append(url) or None,
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("dispatched codeql.yml on main", out)
        self.assertIn("/workflows/codeql.yml/dispatches", sent[0])

    def test_the_verdicts_name_the_states(self):
        # The start point is the one `schedule_start` reads from the shipped record and
        # cron, so the wait and the date it ends are the real ones.
        since, due = check_audit_runs.schedule_start(
            "codeql.yml", check_audit_runs.scheduled_workflows()["codeql.yml"]
        )
        fresh, fresh_line = check_audit_runs.weekly_verdict(
            "codeql.yml", {"event": "schedule", "updated_at": ago(100)}, NOW, 192.0
        )
        self.assertEqual(fresh, "fresh")
        self.assertIn("100.0h ago", fresh_line)
        self.assertIn(", by schedule", fresh_line)
        waiting, waiting_line = check_audit_runs.weekly_verdict(
            "codeql.yml", None, NOW, 192.0, since, due
        )
        self.assertEqual(waiting, "waiting")
        self.assertIn("no successful run of any trigger", waiting_line)
        self.assertIn("`waiting` ends at 2026-12-05T21:37:00Z", waiting_line)
        overdue, overdue_line = check_audit_runs.weekly_verdict(
            "codeql.yml",
            None,
            datetime(2026, 12, 5, 22, 0, tzinfo=timezone.utc),
            192.0,
            since,
            due,
        )
        self.assertEqual(overdue, "overdue")
        self.assertIn("the 192h bound from it ran out at 2026-12-05T21:37:00Z", overdue_line)
        unstarted, unstarted_line = check_audit_runs.weekly_verdict(
            "codeql.yml", None, NOW, 192.0
        )
        self.assertEqual(unstarted, "unstarted")
        self.assertIn("no start point can be read", unstarted_line)
        missed, missed_line = check_audit_runs.weekly_verdict(
            "codeql.yml", {"updated_at": ago(200)}, NOW, 192.0
        )
        self.assertEqual(missed, "missed")
        self.assertIn("200.0h ago", missed_line)
        unknown, _ = check_audit_runs.weekly_verdict(
            "codeql.yml", {"updated_at": "nope"}, NOW, 192.0
        )
        self.assertEqual(unknown, "unknown")

    def test_the_weekly_name_is_the_codeql_workflow_the_runtimes_check_names(self):
        spec = importlib.util.spec_from_file_location(
            "check_runtimes", TOOLS / "check-runtimes.py"
        )
        check_runtimes = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(check_runtimes)
        self.assertEqual(check_audit_runs.CODEQL_WORKFLOW, check_runtimes.CODEQL_WORKFLOW)
        self.assertNotIn(check_audit_runs.CODEQL_WORKFLOW, check_audit_runs.audits())


class OtherSchedules(unittest.TestCase):
    """The schedules with no watch of their own: `macos.yml` and `security-scan.yml`."""

    def test_a_fresh_schedule_passes_and_is_named(self):
        status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("ok macos.yml's `schedule` last fired 3.0h ago", out)
        self.assertIn("ok security-scan.yml's `schedule` last fired 30.0h ago", out)
        self.assertIn("2 other scheduled workflow(s) fired", out)

    def test_a_daily_schedule_past_its_own_day_and_slack_fails(self):
        status, out, err = run_main(
            request=replies(
                healthy(**{"macos.yml/runs?event=schedule": (answer(60), None)})
            )
        )
        self.assertEqual(status, 1)
        self.assertIn("macos.yml's `schedule` last fired 60.0h ago", err)
        self.assertIn("48h bound", err)
        self.assertIn("1 of 2 other scheduled workflow(s) stopped firing", out)

    def test_a_stale_schedule_line_names_the_press_that_starts_it(self):
        # The line used to point at the Actions tab alone. The press now starts this
        # workflow, so the line hands the reader that file and says the cron is still open.
        status, _, err = run_main(
            request=replies(
                healthy(**{"macos.yml/runs?event=schedule": (answer(60), None)})
            )
        )
        self.assertEqual(status, 1)
        self.assertIn(
            "Dispatch `.github/workflows/dispatch-stale-audits.yml` once from the Actions "
            "tab",
            err,
        )
        self.assertIn("this line stays until the cron fires again", err)

    def test_a_weekly_schedule_gets_a_week(self):
        # `security-scan.yml` fires on Sunday, so a run five days old is still inside it.
        status, _, err = run_main(
            request=replies(
                healthy(
                    **{"security-scan.yml/runs?event=schedule": (answer(150), None)}
                )
            )
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")

    def test_a_schedule_that_never_fired_waits_instead_of_failing(self):
        status, out, _ = run_main(
            request=replies(
                healthy(
                    **{
                        "macos.yml/runs?event=schedule": (
                            {"total_count": 0, "workflow_runs": []},
                            None,
                        )
                    }
                )
            )
        )
        self.assertEqual(status, 0)
        self.assertIn("waiting macos.yml: no run has ever been created", out)
        # The wait is finite, so the line says when it turns red: `macos.yml`'s cron
        # landed at 01:51, its first 05:17 is that morning, and the 48h bound runs out
        # two days later.
        self.assertIn("The schedule reached `main` at 2026-12-03T01:51:16Z", out)
        self.assertIn("its first slot is 2026-12-03T05:17:00Z", out)
        self.assertIn("`waiting` ends at 2026-12-05T05:17:00Z", out)

    def test_a_cron_with_no_readable_bound_fails_rather_than_watching_nothing(self):
        scheduled = dict(check_audit_runs.scheduled_workflows())
        scheduled["newly-scheduled.yml"] = ["0 4 1 * *"]
        with mock.patch.object(
            check_audit_runs, "scheduled_workflows", lambda *a, **k: scheduled
        ):
            status, _, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 1)
        self.assertIn("newly-scheduled.yml carries the cron '0 4 1 * *'", err)
        self.assertIn("watched by nothing", err)

    def test_a_daily_weekly_cron_moves_the_weekly_bound(self):
        # The bound is the cron's own slot, so a daily weekly scan is two days, not eight:
        # the watch cannot certify a cadence the file no longer has. The record is re-written
        # with the new cron beside its moment, so the bound is the only thing this moves.
        scheduled = dict(check_audit_runs.scheduled_workflows())
        scheduled["codeql.yml"] = ["23 5 * * *"]
        with mock.patch.object(
            check_audit_runs, "scheduled_workflows", lambda *a, **k: scheduled
        ), mock.patch.dict(
            check_audit_runs.SCHEDULE_SINCE,
            {
                "codeql.yml": (
                    "2026-11-22T08:43:44Z",
                    "23 5 * * *",
                    "ceb48bd56b11aa793ec6c900cb02d4eb1c056f24",
                )
            },
        ):
            status, _, err = run_main(
                request=replies(
                    healthy(
                        **{
                            "codeql.yml/runs?branch=main&status=success": (
                                answer(100),
                                None,
                            )
                        }
                    )
                )
            )
        self.assertEqual(status, 1)
        self.assertIn("codeql.yml's newest successful scan is 100.0h ago", err)
        self.assertIn("48h bound", err)

    def test_the_weekly_scan_is_still_judged_against_a_week_of_its_own(self):
        scheduled = check_audit_runs.scheduled_workflows()
        bound, _ = check_audit_runs.schedule_bound(scheduled["codeql.yml"])
        status, _, _ = run_main(
            request=replies(
                healthy(
                    **{
                        "codeql.yml/runs?branch=main&status=success": (
                            answer(bound - 1),
                            None,
                        )
                    }
                )
            )
        )
        self.assertEqual(status, 0)


class Starts(unittest.TestCase):
    """The start point every schedule but the nightly is given: `SCHEDULE_SINCE`."""

    EMPTY = {"total_count": 0, "workflow_runs": []}

    # The shipped records, in UTC, as `git log -S'<cron>'` gave them: each is the newest
    # commit that set that cron, which is the day the cron reached `main`.
    LANDED = {
        "codeql.yml": datetime(2026, 11, 22, 8, 43, 44, tzinfo=timezone.utc),
        "macos.yml": datetime(2026, 12, 3, 1, 51, 16, tzinfo=timezone.utc),
        "security-scan.yml": datetime(2026, 6, 18, 20, 15, 30, tzinfo=timezone.utc),
    }
    MACOS_DUE = datetime(2026, 12, 3, 5, 17, tzinfo=timezone.utc)
    CODEQL_DUE = datetime(2026, 11, 27, 21, 37, tzinfo=timezone.utc)

    def test_every_scheduled_workflow_but_the_nightly_has_a_recorded_start(self):
        # A cron that lands on a new file has to record when it reached `main` in the same
        # change, or the first run with nothing to age still cannot say when its wait ends.
        scheduled = set(check_audit_runs.scheduled_workflows())
        expected = (
            scheduled
            - {check_audit_runs.NIGHTLY_WORKFLOW}
            - set(check_audit_runs.audits())
        )
        self.assertEqual(set(check_audit_runs.SCHEDULE_SINCE), expected)

    def test_a_recorded_start_is_the_moment_its_schedule_reached_main(self):
        staged = check_audit_runs.scheduled_workflows()
        for name, landed in self.LANDED.items():
            since, due = check_audit_runs.schedule_start(name, staged[name])
            self.assertEqual(since, landed, name)
            self.assertGreater(due, since, name)

    def test_each_entry_dates_the_cron_its_file_carries(self):
        # The wait is the first slot of that cron read forward from that moment, so an entry
        # has to name one trigger: `record_drift` holds each shipped pair to its file, and an
        # edit to either half alone is what it fails.
        staged = check_audit_runs.scheduled_workflows()
        for name, entry in check_audit_runs.SCHEDULE_SINCE.items():
            cron = entry[1]
            self.assertEqual(tuple(staged[name]), (cron,), name)
            self.assertIsNone(check_audit_runs.record_drift(name, staged[name]), name)

    def test_a_cron_changed_without_its_start_updated_fails(self):
        # A daily cron here would have had its first slot a day after the recorded start,
        # long before the edit, so the wait would end against a schedule the file no longer
        # carries. Re-recording the moment is the fix, and until it is made this fails.
        staged = dict(check_audit_runs.scheduled_workflows())
        staged["macos.yml"] = ["0 9 * * *"]
        with mock.patch.object(
            check_audit_runs, "scheduled_workflows", lambda *a, **k: staged
        ):
            status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 1)
        self.assertIn(
            "FAIL: macos.yml: its `SCHEDULE_SINCE` entry records the cron '17 5 * * *'",
            err,
        )
        self.assertIn("the file carries '0 9 * * *'", err)
        self.assertIn("record the cron the file carries in `", err)
        self.assertIn(
            "1 recorded start(s) no longer date the cron their file carries", out
        )

    def test_a_re_recorded_start_with_the_new_cron_passes(self):
        staged = dict(check_audit_runs.scheduled_workflows())
        staged["macos.yml"] = ["0 9 * * *"]
        with mock.patch.object(
            check_audit_runs, "scheduled_workflows", lambda *a, **k: staged
        ), mock.patch.dict(
            check_audit_runs.SCHEDULE_SINCE,
            {
                "macos.yml": (
                    "2026-12-03T01:51:16Z",
                    "0 9 * * *",
                    "7b7b7cc6ddaf03feafafbf1f4872be49aaa027d2",
                )
            },
        ):
            status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 0)
        self.assertEqual(err, "")

    def test_the_press_reports_a_cron_changed_without_its_start_too(self):
        # The press ages a schedule that never fired from the same record, so a record that
        # no longer describes its file is its failure as well, and its summary counts it.
        staged = dict(check_audit_runs.scheduled_workflows())
        staged["macos.yml"] = ["0 9 * * *"]
        with mock.patch.object(
            check_audit_runs, "scheduled_workflows", lambda *a, **k: staged
        ):
            status, out, err = run_main(
                ["--dispatch-stale"], request=replies(healthy())
            )
        self.assertEqual(status, 1)
        self.assertIn("macos.yml: its `SCHEDULE_SINCE` entry records the cron", err)
        self.assertIn("1 recorded start(s) no longer date their cron", out)

    def test_the_first_slot_is_read_from_the_crons_own_day_and_hour(self):
        # A daily cron landing before its own hour fires that morning; a weekly one waits
        # for its day, which is the difference between a day and a week of waiting.
        self.assertEqual(
            check_audit_runs.cron_slot(self.LANDED["macos.yml"], "17 5 * * *"),
            self.MACOS_DUE,
        )
        self.assertEqual(
            check_audit_runs.cron_slot(self.LANDED["codeql.yml"], "37 21 * * 5"),
            self.CODEQL_DUE,
        )
        self.assertEqual(
            check_audit_runs.cron_slot(self.LANDED["security-scan.yml"], "0 2 * * 0"),
            datetime(2026, 6, 21, 2, 0, tzinfo=timezone.utc),
        )

    def test_a_landing_inside_its_own_minute_waits_for_the_next_slot(self):
        self.assertEqual(
            check_audit_runs.cron_slot(self.MACOS_DUE, "17 5 * * *"),
            datetime(2026, 12, 4, 5, 17, tzinfo=timezone.utc),
        )

    def test_a_minute_this_does_not_evaluate_falls_back_to_one_full_period(self):
        # `*` and a step are crons the bound reader accepts, so the wait cannot be left
        # unjudged over a field this was never asked to read: one period on is the latest
        # the next slot can be, so the failure is late rather than missing.
        self.assertEqual(
            check_audit_runs.cron_slot(self.LANDED["macos.yml"], "*/15 5 * * *"),
            self.LANDED["macos.yml"] + timedelta(days=1),
        )
        self.assertEqual(
            check_audit_runs.cron_slot(self.LANDED["codeql.yml"], "37 */6 * * 5"),
            self.LANDED["codeql.yml"] + timedelta(days=7),
        )

    def test_a_schedule_past_its_first_slot_and_the_bound_fails(self):
        clock = datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc)
        answers = healthy_at(clock)
        answers["macos.yml/runs?event=schedule"] = (self.EMPTY, None)
        status, out, err = run_main(now=clock, request=replies(answers))
        self.assertEqual(status, 1)
        self.assertIn("FAIL: macos.yml: no run has ever been created", err)
        self.assertIn("since its schedule reached `main` at 2026-12-03T01:51:16Z", err)
        self.assertIn("its first was 2026-12-03T05:17:00Z", err)
        self.assertIn("ran out at 2026-12-05T05:17:00Z", err)
        self.assertIn("Dispatch `.github/workflows/dispatch-stale-audits.yml`", err)
        self.assertIn("1 of 2 other scheduled workflow(s) stopped firing", out)

    def test_the_weekly_scan_waits_until_its_own_first_slot_plus_its_bound(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "codeql.yml/runs?branch=main&status=success": (
                            self.EMPTY,
                            None,
                        )
                    }
                )
            )
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("waiting codeql.yml: no successful run of any trigger", out)
        self.assertIn("its first slot is 2026-11-27T21:37:00Z", out)
        self.assertIn("`waiting` ends at 2026-12-05T21:37:00Z", out)

    def test_the_weekly_scan_past_that_end_fails(self):
        clock = datetime(2026, 12, 5, 22, 0, tzinfo=timezone.utc)
        answers = healthy_at(clock)
        answers["codeql.yml/runs?branch=main&status=success"] = (self.EMPTY, None)
        status, out, err = run_main(now=clock, request=replies(answers))
        self.assertEqual(status, 1)
        self.assertIn("FAIL: codeql.yml: no successful run of any trigger", err)
        self.assertIn("ran out at 2026-12-05T21:37:00Z", err)
        self.assertIn(
            "the weekly codeql.yml scan has no successful run since its schedule "
            "reached main",
            out,
        )

    def test_a_schedule_with_no_recorded_start_fails_rather_than_waiting(self):
        kept = {
            name: entry
            for name, entry in check_audit_runs.SCHEDULE_SINCE.items()
            if name != "macos.yml"
        }
        with mock.patch.dict(check_audit_runs.SCHEDULE_SINCE, kept, clear=True):
            status, out, err = run_main(
                request=replies(
                    healthy(**{"macos.yml/runs?event=schedule": (self.EMPTY, None)})
                )
            )
        self.assertEqual(status, 1)
        self.assertIn("FAIL: macos.yml: no run has ever been created", err)
        self.assertIn("no start point can be read for it", err)
        self.assertIn("record the cron the file carries in `SCHEDULE_SINCE`", err)
        self.assertNotIn("waiting macos.yml", out)

    def test_the_absence_states_are_named(self):
        since, due = check_audit_runs.schedule_start(
            "macos.yml", check_audit_runs.scheduled_workflows()["macos.yml"]
        )
        waiting, waiting_line = check_audit_runs.other_verdict(
            "macos.yml", None, NOW, 48.0, since, due
        )
        self.assertEqual(waiting, "waiting")
        self.assertIn("`waiting` ends at 2026-12-05T05:17:00Z", waiting_line)
        overdue, overdue_line = check_audit_runs.other_verdict(
            "macos.yml",
            None,
            datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc),
            48.0,
            since,
            due,
        )
        self.assertEqual(overdue, "overdue")
        self.assertIn("the 48h bound from it ran out at 2026-12-05T05:17:00Z", overdue_line)
        unstarted, unstarted_line = check_audit_runs.other_verdict(
            "macos.yml", None, NOW, 48.0
        )
        self.assertEqual(unstarted, "unstarted")
        self.assertIn("no start point can be read", unstarted_line)


class Pins(unittest.TestCase):
    """Each record's moment, cron and commit agree with the history that set them.

    The rest of this suite holds the pair to the tree; this is the half a shallow clone
    cannot answer. `SCHEDULE_SINCE` and `NIGHTLY_SINCE` also name the commit their moment
    was read from, and a date typed out by hand is a date only once that commit's own
    committer date says so. An entry may instead leave the moment and the commit out and
    name only the cron: its date is then the committer date of the newest commit that set
    that cron, read by `arrival`, which is how a cron moved by a squash merge is recorded —
    the commit that sets it is the one the merge creates, so no record can name it while
    the change is written. Both spellings are held here: the pinned one to the commit it
    names, the derived one to the history that has to carry the cron at all. `Validate`'s
    checkout fetches the full history for this, and a shallow one fails here rather than
    skipping, so the pin cannot stop being checked without saying so.
    """

    def records(self):
        """(workflow, entry) for every recorded start, the nightly included."""
        return list(check_audit_runs.SCHEDULE_SINCE.items()) + [
            (check_audit_runs.NIGHTLY_WORKFLOW, check_audit_runs.NIGHTLY_SINCE)
        ]

    def test_every_record_names_a_moment_a_cron_and_a_commit(self):
        # The commit is spelled out in full, not shortened: a prefix names this commit only
        # while no other object in the checkout shares it, and the checkout that reads these
        # records is whatever history CI fetched, so the record states the identity itself.
        for name, entry in self.records():
            self.assertEqual(len(entry), 3, name)
            moment, cron, commit = entry
            self.assertEqual(len(cron.split()), 5, name)
            self.assertEqual(moment is None, commit is None, name)
            if moment is None:
                continue
            self.assertIsNotNone(check_audit_runs.stamp_of(moment), name)
            self.assertRegex(commit, r"^[0-9a-f]{40}$", name)

    def test_each_moment_is_the_commit_its_record_names(self):
        status, shallow, _ = git("rev-parse", "--is-shallow-repository")
        in_ci = bool(os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"))
        if status != 0:
            if in_ci:
                self.fail("git is not readable here, so the record pins cannot be checked")
            self.skipTest("git is not installed here")
        if shallow.strip() == "true":
            if in_ci:
                self.fail(
                    "this checkout is shallow, so the record pins cannot be read: "
                    "`Validate` fetches the full history for them (`fetch-depth: 0`), and "
                    "a shallow clone here would leave every moment unchecked"
                )
            self.skipTest("a shallow clone has no history to read the record pins from")
        for name, entry in self.records():
            moment, cron, commit = entry
            if moment is None:
                # Nothing is typed here, so what there is to check is that the history the
                # entry leans on still carries the cron: a derived entry with no arrival
                # would leave the wait with no end.
                self.assertIsNotNone(
                    check_audit_runs.arrival(name, cron), f"{name} carries no arrival"
                )
                continue
            self.assertIsNone(pin_problem(name, entry), name)

    def repository(self, folder):
        """A repository with a workflow whose cron moved on its second commit."""
        subprocess.run(
            ["git", "init", "-q", str(folder)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return pathlib.Path(folder)

    def commit(self, folder, when, message):
        """Commit whatever is in the tree at `when`, and return the full sha."""
        dated = {
            **os.environ,
            "GIT_AUTHOR_DATE": when,
            "GIT_COMMITTER_DATE": when,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }
        for command in (["add", "-A"], ["commit", "-qm", message]):
            subprocess.run(
                ["git", "-c", "commit.gpgsign=false", *command],
                cwd=str(folder),
                env=dated,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )
        return git("rev-parse", "HEAD", cwd=folder)[1].strip()

    def landed(self, folder, cron, when, message, name="one.yml"):
        """Commit `name` carrying `cron`, dated `when`, and return the full sha."""
        workflows = pathlib.Path(folder) / ".github" / "workflows"
        workflows.mkdir(parents=True, exist_ok=True)
        (workflows / name).write_text(
            f"on:\n  schedule:\n    - cron: '{cron}'\n", encoding="utf-8"
        )
        return self.commit(folder, when, message)

    def comment(self, folder, cron, when, message):
        """Commit a comment quoting `cron` above `one.yml`'s schedule, and return its sha."""
        path = pathlib.Path(folder) / ".github" / "workflows" / "one.yml"
        path.write_text(
            f"# idle until '{cron}' fires\n" + path.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        return self.commit(folder, when, message)

    def dated(self, when):
        """The environment one fixture commit or merge is made in, dated `when`."""
        return {
            **os.environ,
            "GIT_AUTHOR_DATE": when,
            "GIT_COMMITTER_DATE": when,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }

    def checkout(self, folder, *args):
        """`git checkout` inside the fixture, failing the test if it does not happen."""
        subprocess.run(
            ["git", "checkout", *args],
            cwd=str(folder),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )

    def merge(self, folder, branch, when, message):
        """Start `git merge --no-ff <branch>` at `when`, leaving a conflict to the caller.

        `MERGE_HEAD` is asserted because the fixture resolves the conflict and commits:
        if the merge never started — an unsigned branch with `merge.verifySignatures`,
        or any other refusal — that commit is a linear restore, and the assertions about
        which commit set the cron would pass without ever testing a merge.
        """
        done = subprocess.run(
            ["git", "-c", "commit.gpgsign=false", "merge", "--no-ff", "-m", message, branch],
            cwd=str(folder),
            env=self.dated(when),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        self.assertIn(done.returncode, (0, 1), "the fixture merge neither ran nor conflicted")
        status = git("rev-parse", "--verify", "MERGE_HEAD", cwd=folder)[0]
        self.assertEqual(status, 0, "the fixture merge left no MERGE_HEAD to resolve")

    def merge_clean(self, folder, branch, when, message):
        """`git merge --no-ff <branch>` that completes, returning the merge commit."""
        subprocess.run(
            ["git", "-c", "commit.gpgsign=false", "merge", "--no-ff", "-m", message, branch],
            cwd=str(folder),
            env=self.dated(when),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        merged = git("rev-parse", "HEAD", cwd=folder)[1].strip()
        self.assertEqual(
            len(parents_of(folder, merged) or []), 2, "the fixture merge is not a merge"
        )
        return merged

    @contextlib.contextmanager
    def moved_cron(self):
        """A repository whose second commit moves a workflow's cron."""
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            added = self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            moved = self.landed(
                history, "0 2 * * *", "2026-12-05T11:30:00+02:00", "move the cron"
            )
            yield history, added, moved

    @contextlib.contextmanager
    def quoted_cron(self):
        """A repository where a comment quoting the cron lands after the commit
        that set it."""
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            triggers = self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            quoted = self.comment(
                history, "0 1 * * *", "2026-12-05T11:30:00+02:00", "note the hour"
            )
            yield history, triggers, quoted

    def test_a_comment_quoting_the_cron_is_not_the_commit_that_set_it(self):
        # `git log -S` matches the string anywhere, so the comment is the newest row for
        # that cron; a moment dated to it would date the note rather than the trigger.
        with self.quoted_cron() as (history, triggers, quoted):
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-01T09:00:00Z", "0 1 * * *", triggers), history
                )
            )
            problem = pin_problem(
                "one.yml", ("2026-12-05T09:30:00Z", "0 1 * * *", quoted), history
            )
        self.assertIn("is not the newest commit that set the cron '0 1 * * *'", problem)
        self.assertIn(triggers[:7], problem)

    @contextlib.contextmanager
    def overlapping_cron(self):
        """A repository whose cron moved onto a value the older cron's text contains."""
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            longer = self.landed(
                history, "10 2 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            shorter = self.landed(
                history, "0 2 * * *", "2026-12-05T11:30:00+02:00", "drop the ten"
            )
            yield history, longer, shorter

    def test_a_cron_inside_another_crons_text_is_its_own_trigger(self):
        # `0 2 * * *` sits inside `10 2 * * *`, so a move between them leaves the shorter
        # string's count unchanged and `git log -S` never returns the commit that made it.
        with self.overlapping_cron() as (history, longer, shorter):
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-05T09:30:00Z", "0 2 * * *", shorter), history
                )
            )
            problem = pin_problem(
                "one.yml", ("2026-12-01T09:00:00Z", "0 2 * * *", longer), history
            )
        self.assertIn("carries no cron '0 2 * * *'", problem)

    def test_a_move_that_quotes_the_old_cron_is_still_the_move(self):
        # Dropping a cron from the schedule and quoting it in a comment leaves the string's
        # count unchanged, so a count is not what tells the trigger from the note.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            added = self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            path = pathlib.Path(folder) / ".github" / "workflows" / "one.yml"
            path.write_text(
                "# was '0 1 * * *'\non:\n  schedule:\n    - cron: '0 2 * * *'\n",
                encoding="utf-8",
            )
            moved = self.commit(history, "2026-12-05T09:30:00+00:00", "move the cron")
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-05T09:30:00Z", "0 2 * * *", moved), history
                )
            )
            # The comment is not a `schedule:` entry, so the cron it quotes did not land
            # here even though this is the newest commit whose text mentions it.
            quoted = pin_problem(
                "one.yml", ("2026-12-05T09:30:00Z", "0 1 * * *", moved), history
            )
            self.assertIn("carries no cron '0 1 * * *'", quoted)
            # Restoring the cron while dropping the comment leaves the old value's count
            # in the file at one, so only the parsed schedule can say where it came back.
            path.write_text("on:\n  schedule:\n    - cron: '0 1 * * *'\n", encoding="utf-8")
            back = self.commit(history, "2026-12-06T09:00:00+00:00", "restore the cron")
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-06T09:00:00Z", "0 1 * * *", back), history
                )
            )
            stale = pin_problem(
                "one.yml", ("2026-12-01T09:00:00Z", "0 1 * * *", added), history
            )
        self.assertIn("is not the newest commit that set the cron '0 1 * * *'", stale)
        self.assertIn(back[:7], stale)

    def test_an_ordinary_merge_keeps_the_commit_that_moved_the_cron(self):
        # A merge that integrates a branch's cron move did not set the cron itself: the
        # branch commit did. Crediting the merge would fail a pin that names the commit
        # both parents still carry, and would date a derived entry from the merge.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            self.checkout(history, "-q", "-b", "move")
            moved = self.landed(
                history, "0 2 * * *", "2026-12-02T09:00:00+00:00", "move the cron"
            )
            self.checkout(history, "-q", "-")
            (pathlib.Path(folder) / "README.md").write_text("main\n", encoding="utf-8")
            self.commit(history, "2026-12-03T09:00:00+00:00", "unrelated work")
            merged = self.merge_clean(
                history, "move", "2026-12-04T09:00:00+00:00", "merge the cron move"
            )
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-02T09:00:00Z", "0 2 * * *", moved), history
                )
            )
            consumed = pin_problem(
                "one.yml", ("2026-12-04T09:00:00Z", "0 2 * * *", merged), history
            )
            arrived = check_audit_runs.arrival("one.yml", "0 2 * * *", history)
        self.assertIn("is not the newest commit that set the cron '0 2 * * *'", consumed)
        self.assertIn(moved[:7], consumed)
        self.assertEqual(arrived[0], moved)
        self.assertEqual(arrived[1], datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc))

    def test_a_cron_changed_and_restored_on_a_side_branch_is_not_the_start(self):
        # The branch changed A to B and back to A before it was integrated, so the checked
        # line's schedule never moved: the original commit is still where A started, and the
        # branch's restore is not a start a pin or a derived entry may name.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            added = self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            self.checkout(history, "-q", "-b", "experiment")
            self.landed(
                history, "0 2 * * *", "2026-12-02T09:00:00+00:00", "try another hour"
            )
            restored = self.landed(
                history, "0 1 * * *", "2026-12-03T09:00:00+00:00", "put the hour back"
            )
            self.checkout(history, "-q", "-")
            (pathlib.Path(folder) / "README.md").write_text("main\n", encoding="utf-8")
            self.commit(history, "2026-12-04T09:00:00+00:00", "unrelated work")
            self.merge_clean(
                history, "experiment", "2026-12-05T09:00:00+00:00", "merge the experiment"
            )
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-01T09:00:00Z", "0 1 * * *", added), history
                )
            )
            problem = pin_problem(
                "one.yml", ("2026-12-03T09:00:00Z", "0 1 * * *", restored), history
            )
            arrived = check_audit_runs.arrival("one.yml", "0 1 * * *", history)
        self.assertIn("is not the newest commit that set the cron '0 1 * * *'", problem)
        self.assertIn(added[:7], problem)
        self.assertEqual(arrived[0], added)

    def test_a_branch_that_deleted_the_workflow_does_not_unset_the_cron(self):
        # The merge keeps the first parent's copy, so the deletion never reached the checked
        # line. A workflow absent at a commit is not a cron it removed, and is not a history
        # this cannot read: the move on the first parent remains the commit to name.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            self.checkout(history, "-q", "-b", "removal")
            (pathlib.Path(folder) / ".github" / "workflows" / "one.yml").unlink()
            self.commit(history, "2026-12-02T09:00:00+00:00", "drop the workflow")
            self.checkout(history, "-q", "-")
            moved = self.landed(
                history, "0 2 * * *", "2026-12-03T09:00:00+00:00", "move the cron"
            )
            self.merge(
                history, "removal", "2026-12-04T09:00:00+00:00", "merge the removal"
            )
            path = pathlib.Path(folder) / ".github" / "workflows" / "one.yml"
            path.write_text("on:\n  schedule:\n    - cron: '0 2 * * *'\n", encoding="utf-8")
            merged = self.commit(
                history, "2026-12-04T09:00:00+00:00", "merge the removal"
            )
            self.assertEqual(len(parents_of(history, merged)), 2)
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-03T09:00:00Z", "0 2 * * *", moved), history
                )
            )
            arrived = check_audit_runs.arrival("one.yml", "0 2 * * *", history)
        self.assertEqual(arrived[0], moved)

    def test_a_merge_that_restores_a_cron_is_the_commit_that_set_it(self):
        # A branch cut before the move, whose conflict is resolved to its own schedule, puts
        # the older cron back in the merge. That merge is where the cron came back, so the
        # pin and the derived entry both have to name it, not the commit whose value it
        # restored.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            added = self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            self.checkout(history, "-q", "-b", "annotation")
            path = pathlib.Path(folder) / ".github" / "workflows" / "one.yml"
            path.write_text(
                "on:\n  schedule:\n    - cron: '0 1 * * *'  # keep this one\n",
                encoding="utf-8",
            )
            self.commit(history, "2026-12-02T09:00:00+00:00", "annotate the cron")
            self.checkout(history, "-q", "-")
            self.landed(
                history, "0 2 * * *", "2026-12-03T09:00:00+00:00", "move the cron"
            )
            self.merge(
                history, "annotation", "2026-12-04T09:00:00+00:00", "merge the annotation"
            )
            path.write_text(
                "on:\n  schedule:\n    - cron: '0 1 * * *'  # keep this one\n",
                encoding="utf-8",
            )
            restored = self.commit(
                history, "2026-12-04T09:00:00+00:00", "merge the annotation"
            )
            self.assertEqual(len(parents_of(history, restored)), 2, "the restore is not a merge")
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-04T09:00:00Z", "0 1 * * *", restored), history
                )
            )
            problem = pin_problem(
                "one.yml", ("2026-12-01T09:00:00Z", "0 1 * * *", added), history
            )
            arrived = check_audit_runs.arrival("one.yml", "0 1 * * *", history)
        self.assertIn("is not the newest commit that set the cron '0 1 * * *'", problem)
        self.assertIn(restored[:7], problem)
        self.assertEqual(arrived[0], restored)

    def test_restoring_a_removed_cron_is_the_commit_that_set_it(self):
        # A revert reintroduces the cron, so the restore is the newest commit whose
        # schedule gained it: the pin has to name the restore, not the commit it reverted.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            added = self.landed(
                history, "0 1 * * *", "2026-12-01T09:00:00+00:00", "add the schedule"
            )
            path = pathlib.Path(folder) / ".github" / "workflows" / "one.yml"
            path.write_text("on:\n  push:\n", encoding="utf-8")
            self.commit(history, "2026-12-02T09:00:00+00:00", "drop the schedule")
            restored = self.landed(
                history, "0 1 * * *", "2026-12-05T09:30:00+00:00", "restore it"
            )
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-05T09:30:00Z", "0 1 * * *", restored), history
                )
            )
            problem = pin_problem(
                "one.yml", ("2026-12-01T09:00:00Z", "0 1 * * *", added), history
            )
        self.assertIn("is not the newest commit that set the cron '0 1 * * *'", problem)
        self.assertIn(restored[:7], problem)

    def test_the_repair_text_names_the_commit_behind_the_moment(self):
        line = check_audit_runs.record_drift("macos.yml", ["0 9 * * *"])
        self.assertIn("full sha of the commit that landed it", line)
        self.assertIn("that commit's own UTC committer date as the moment", line)

    def test_a_pin_that_agrees_is_read_in_utc(self):
        with self.moved_cron() as (history, _, moved):
            # 11:30 at +02:00 is 09:30 UTC, and a record is written in UTC.
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-05T09:30:00Z", "0 2 * * *", moved[:7]), history
                )
            )

    def test_a_pin_says_the_same_thing_spelled_out_as_shortened(self):
        # The shipped records carry the full sha; a prefix is still read, resolved to the
        # commit it names once, so the check's answer does not depend on which was written.
        with self.moved_cron() as (history, _, moved):
            for commit in (moved, moved[:7]):
                self.assertIsNone(
                    pin_problem(
                        "one.yml", ("2026-12-05T09:30:00Z", "0 2 * * *", commit), history
                    ),
                    commit,
                )

    def test_a_moment_that_is_not_its_commits_date_is_refused(self):
        with self.moved_cron() as (history, _, moved):
            problem = pin_problem(
                "one.yml", ("2026-12-05T09:31:00Z", "0 2 * * *", moved[:7]), history
            )
        self.assertIn("landed at 2026-12-05T09:30:00Z", problem)
        self.assertIn("the record says 2026-12-05T09:31:00Z", problem)

    def test_a_commit_that_did_not_carry_the_cron_is_refused(self):
        with self.moved_cron() as (history, added, _):
            problem = pin_problem(
                "one.yml", ("2026-12-01T09:00:00Z", "0 2 * * *", added[:7]), history
            )
        self.assertIn("carries no cron '0 2 * * *'", problem)

    def test_a_cron_no_later_commit_restored_keeps_the_commit_that_set_it(self):
        # A later commit moving the schedule off this cron is not the commit that set it:
        # this reads where the cron arrived, and `record_drift` is what fails a record whose
        # file now carries another cron. A restore is a second arrival and does move it.
        with self.moved_cron() as (history, added, _):
            self.assertIsNone(
                pin_problem(
                    "one.yml", ("2026-12-01T09:00:00Z", "0 1 * * *", added[:7]), history
                )
            )

    def test_a_commit_this_checkout_does_not_have_is_refused(self):
        with self.moved_cron() as (history, _, _):
            problem = pin_problem(
                "one.yml", ("2026-12-05T09:30:00Z", "0 2 * * *", "deadbee"), history
            )
        self.assertIn("deadbee is not a commit in this checkout", problem)

    def ambiguous(self, folder):
        """A short id two objects in the fixture share, so git's read of it is refused.

        Two blobs whose ids start with the same four hex digits make `rev-parse
        --verify` print the reason above the fatal that ends it, which is a complaint of
        several lines rather than one.
        """
        algorithm = git("rev-parse", "--show-object-format", cwd=folder)[1].strip()
        digest_of = getattr(hashlib, algorithm or "sha1")
        seen = {}
        shared = None
        for n in range(20000):
            body = f"idle {n}".encode()
            blob = b"blob " + str(len(body)).encode() + b"\0" + body
            digest = digest_of(blob).hexdigest()
            if digest[:4] in seen:
                shared = (seen[digest[:4]], body)
                break
            seen[digest[:4]] = body
        self.assertIsNotNone(shared, "no two fixture blobs share a four-digit prefix")
        for body in shared:
            subprocess.run(
                ["git", "hash-object", "-w", "--stdin"],
                cwd=str(folder),
                input=body,
                stdout=subprocess.DEVNULL,
                check=True,
            )
        return digest[:4]

    def test_a_refusal_quotes_all_of_gits_complaint_not_only_its_last_line(self):
        # An ambiguous short id makes git say why on the lines above `fatal: Needed a
        # single revision`, so a refusal that keeps only the last line drops the reason a
        # pin needs to act on: the whole complaint is quoted, joined onto one line.
        # `LC_ALL=C` so git words it in English under any runner locale: the assertions
        # quote its text, and a translated git would fail a check that holds.
        with self.moved_cron() as (history, _, _), mock.patch.dict(
            os.environ, {"LC_ALL": "C"}
        ):
            prefix = self.ambiguous(history)
            refused = f"{prefix}^{{commit}}"
            complaint = git("rev-parse", "--verify", refused, cwd=history)[2]
            problem = pin_problem(
                "one.yml", ("2026-12-05T09:30:00Z", "0 2 * * *", prefix), history
            )
        said = complaint.strip().splitlines()
        self.assertIn("ambiguous", complaint)
        self.assertGreater(len(said), 1, complaint)
        for line in said:
            self.assertIn(" ".join(line.split()), problem)
        self.assertIn("fatal: Needed a single revision", problem)

    @contextlib.contextmanager
    def moved_schedule(self):
        """A repository whose workflow cron moved a few days after it first landed."""
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            self.landed(
                history, "0 1 * * *", "2026-11-28T09:00:00+00:00", "add the schedule"
            )
            moved = self.landed(
                history, "0 2 * * *", "2026-12-01T09:30:00+00:00", "move the cron"
            )
            yield history, moved

    def record(self, entry, name="one.yml"):
        """`SCHEDULE_SINCE` as the tool reads it, carrying one entry for `name`."""
        return mock.patch.dict(check_audit_runs.SCHEDULE_SINCE, {name: entry}, clear=True)

    def test_a_cron_moved_onto_a_record_with_no_moment_lands_and_its_commit_dates_it(
        self,
    ):
        # The reason the derived spelling exists: a cron change cannot name the commit that
        # will set it, because a squash merge creates that commit. The record names the new
        # cron, so it no longer drifts, and the commit that carried it supplies the date.
        with self.moved_schedule() as (history, moved), self.record(
            (None, "0 2 * * *", None)
        ):
            self.assertIsNone(check_audit_runs.record_drift("one.yml", ["0 2 * * *"]))
            found = check_audit_runs.arrival("one.yml", "0 2 * * *", history)
            since, due = check_audit_runs.schedule_start(
                "one.yml", ["0 2 * * *"], history
            )
        self.assertEqual(found[0], moved)
        self.assertEqual(since, datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc))
        self.assertEqual(due, datetime(2026, 12, 2, 2, 0, tzinfo=timezone.utc))

    def test_a_derived_start_is_the_latest_commit_that_set_the_cron(self):
        # A cron removed and restored has two arrivals, and the wait starts at the one the
        # file runs now: the first arrival's date would end the wait before the restore had
        # its first slot.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            self.landed(
                history, "0 1 * * *", "2026-11-28T09:00:00+00:00", "add the schedule"
            )
            path = pathlib.Path(folder) / ".github" / "workflows" / "one.yml"
            path.write_text("on:\n  push:\n", encoding="utf-8")
            self.commit(history, "2026-11-29T09:00:00+00:00", "drop the schedule")
            restored = self.landed(
                history, "0 1 * * *", "2026-12-01T09:30:00+00:00", "restore it"
            )
            arrived = check_audit_runs.arrival("one.yml", "0 1 * * *", history)
            with self.record((None, "0 1 * * *", None)):
                since, _ = check_audit_runs.schedule_start(
                    "one.yml", ["0 1 * * *"], history
                )
        self.assertEqual(arrived[0], restored)
        self.assertEqual(since, datetime(2026, 12, 1, 9, 30, tzinfo=timezone.utc))

    def test_a_cron_no_commit_carried_leaves_the_derived_start_unreadable(self):
        # The other half of the claim: a derived entry leans on history, so a checkout with
        # no commit carrying the cron — a shallow clone, or a file edited and not committed —
        # has no date for it and says so rather than aging the wait from a guess.
        with self.moved_schedule() as (history, _):
            path = pathlib.Path(history) / ".github" / "workflows" / "one.yml"
            path.write_text(
                "on:\n  schedule:\n    - cron: '0 4 * * *'\n", encoding="utf-8"
            )
            with self.record((None, "0 4 * * *", None)):
                self.assertIsNone(
                    check_audit_runs.arrival("one.yml", "0 4 * * *", history)
                )
                self.assertEqual(
                    check_audit_runs.schedule_start("one.yml", ["0 4 * * *"], history),
                    (None, None),
                )

    def test_a_record_that_names_one_half_of_the_pin_is_refused(self):
        # A moment with no commit is a date nothing checks, and a commit with no moment is a
        # pin with nothing claimed in it: an entry carries both or neither.
        with self.record(("2026-12-01T09:30:00Z", "0 2 * * *", None)):
            moment_only = check_audit_runs.record_drift("one.yml", ["0 2 * * *"])
        with self.record((None, "0 2 * * *", "0" * 40)):
            commit_only = check_audit_runs.record_drift("one.yml", ["0 2 * * *"])
        self.assertIn("names the moment without the other", moment_only)
        self.assertIn("`SCHEDULE_SINCE`", moment_only)
        self.assertIn("names the commit without the other", commit_only)
        self.assertIn("write both halves of the pin", commit_only)

    def test_a_record_too_short_to_name_a_cron_fails_rather_than_crashing(self):
        # An entry is hand-written, so a typo is a failure this reports rather than a
        # traceback out of a check that runs inside a required job.
        with self.record(("2026-12-01T09:30:00Z",)):
            short = check_audit_runs.record_drift("one.yml", ["0 2 * * *"])
        with self.record((None,)):
            empty = check_audit_runs.record_drift("one.yml", ["0 2 * * *"])
        self.assertIn("carries 1 field(s)", short)
        self.assertIn("records no start this can read", short)
        self.assertIn("`SCHEDULE_SINCE`", empty)

    def test_a_shallow_checkout_cannot_date_a_record_with_no_moment(self):
        # The boundary commit of a shallow clone has its parent outside the clone, so
        # whether the cron arrived there or earlier cannot be told: reading it as the
        # arrival would date the wait from a commit that may not have set the cron, which
        # is the one thing this must not do from a guess.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            self.landed(
                history, "0 1 * * *", "2026-11-28T09:00:00+00:00", "add the schedule"
            )
            self.landed(
                history, "0 2 * * *", "2026-12-01T09:30:00+00:00", "move the cron"
            )
            self.assertIsNotNone(check_audit_runs.arrival("one.yml", "0 2 * * *", history))
            with tempfile.TemporaryDirectory() as elsewhere:
                clone = pathlib.Path(elsewhere) / "shallow"
                done = subprocess.run(
                    ["git", "clone", "-q", "--depth", "1", f"file://{history}", str(clone)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
                self.assertEqual(done.returncode, 0, "git could not make a shallow clone")
                with self.record((None, "0 2 * * *", None)):
                    self.assertIsNone(
                        check_audit_runs.arrival("one.yml", "0 2 * * *", clone)
                    )
                    self.assertEqual(
                        check_audit_runs.schedule_start(
                            "one.yml", ["0 2 * * *"], clone
                        ),
                        (None, None),
                    )

    def test_the_judged_run_ages_a_moved_cron_from_the_commit_that_carried_it(self):
        # End to end, with both halves at once: the file carries the new cron, the record
        # names it with no date, and the run states the wait from the commit the checkout
        # has. Read without the derived spelling the record cannot be aged at all, and the
        # run fails with no start point instead of waiting.
        with tempfile.TemporaryDirectory() as folder:
            history = self.repository(folder)
            self.landed(
                history,
                "17 5 * * *",
                "2026-11-28T09:00:00+00:00",
                "add the schedule",
                name="macos.yml",
            )
            self.landed(
                history,
                "0 2 * * *",
                "2026-12-01T09:30:00+00:00",
                "move the cron",
                name="macos.yml",
            )
            staged = dict(check_audit_runs.scheduled_workflows())
            staged["macos.yml"] = ["0 2 * * *"]
            with mock.patch.object(
                check_audit_runs, "scheduled_workflows", lambda *a, **k: staged
            ), self.record((None, "0 2 * * *", None), "macos.yml"), mock.patch.object(
                check_audit_runs, "ROOT", history
            ):
                status, out, err = run_main(
                    request=replies(
                        healthy(
                            **{
                                "macos.yml/runs?event=schedule": (
                                    {"total_count": 0, "workflow_runs": []},
                                    None,
                                )
                            }
                        )
                    )
                )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("waiting macos.yml: no run has ever been created", out)
        self.assertIn("The schedule reached `main` at 2026-12-01T09:30:00Z", out)
        self.assertIn("`waiting` ends at 2026-12-04T02:00:00Z", out)


class Startable(unittest.TestCase):
    """Whether a press can start a workflow at all: a `workflow_dispatch` under `on:`."""

    def write(self, folder, text):
        (pathlib.Path(folder) / "one.yml").write_text(text, encoding="utf-8")
        return pathlib.Path(folder)

    def test_a_dispatch_under_on_is_startable(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = self.write(folder, "on:\n  push:\n  workflow_dispatch:\n")
            self.assertTrue(check_audit_runs.dispatchable("one.yml", directory))

    def test_a_commented_dispatch_is_not_a_trigger(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = self.write(folder, "on:\n  push:\n  # workflow_dispatch:\n")
            self.assertFalse(check_audit_runs.dispatchable("one.yml", directory))

    def test_a_dispatch_written_inside_a_step_is_not_a_trigger(self):
        text = (
            "on:\n  push:\njobs:\n  one:\n    steps:\n      - run: |\n"
            "          workflow_dispatch:\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            directory = self.write(folder, text)
            self.assertFalse(check_audit_runs.dispatchable("one.yml", directory))

    def test_a_trigger_named_on_the_on_line_is_read(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = self.write(folder, "on: [push, workflow_dispatch]\n")
            self.assertTrue(check_audit_runs.dispatchable("one.yml", directory))

    def test_a_file_that_cannot_be_read_cannot_be_started(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertFalse(
                check_audit_runs.dispatchable("absent.yml", pathlib.Path(folder))
            )

    def test_the_tree_can_start_the_schedules_the_press_repairs(self):
        # The three lines that used to name only the Actions tab: the press can start each
        # of them, which is what makes the line's repair one file rather than a hunt.
        for name in ("codeql.yml", "macos.yml", "security-scan.yml"):
            self.assertTrue(check_audit_runs.dispatchable(name), name)


class Dispatching(unittest.TestCase):
    """`--dispatch-stale`: what is started, what is left alone, and what still fails."""

    # One stale audit and two fresh ones, so every case also says what was not started.
    AGES = {"pin-audit.yml": 40.0, "ruleset-audit.yml": 1.0, "main-health-audit.yml": 2.0}

    # The schedules the press judges beside the audits, each inside the bound its own cron
    # allows, so a case about an audit does not start one of these as well.
    SCHEDULES = {"codeql.yml": 100.0, "macos.yml": 3.0, "security-scan.yml": 30.0}

    def fresh_audits(self):
        """Every audit inside the bound, so a case is about the schedules alone."""
        return {name: 1.0 for name in check_audit_runs.audits()}

    # The run a dispatch started, as the API writes it into the listing afterwards.
    STARTED = {
        "id": 99,
        "html_url": "https://github.com/owner/name/actions/runs/99",
    }

    def repair(
        self,
        ages=None,
        schedule_ages=None,
        schedule_bodies=None,
        schedule_trouble=None,
        open_body=None,
        open_trouble=None,
        send_trouble=None,
        success_trouble=None,
        started=({"workflow_runs": [STARTED]}, None),
        started_reads=(),
        started_by_name=None,
        open_by_ref=None,
        open_by_name=None,
        not_carried=None,
        ran=None,
        ran_trouble=None,
        argv=(),
        summary=None,
    ):
        """Run the repair over the tree's audits: (status, stdout, stderr, sends).

        Requests are routed by their parsed query rather than by a substring, so the two
        listings cannot be confused and a URL this does not expect fails loudly. `started`
        answers the listing read for the run a dispatch created; it is asked for only after
        a dispatch, and `started_reads` holds the answers to use before it, so a run GitHub
        has not written yet can be pinned. `success_trouble` fails every audit's
        last-success read, and `looked` is those reads in the order they were asked. The
        listings read, the dedupe lookups and the waits taken are left on the test as
        `listings`, `open_urls` and `pauses`; `open_by_ref` answers the dedupe lookup per
        ref, so a run open on one branch can be told apart from the ref being pressed, and
        `open_by_name` answers it per `(name, ref)` instead, so one stale audit can be
        held by a run while another is started, and a run held on one ref cannot be read
        back on another. `schedule_ages` answers the newest `schedule` run of each workflow
        the press judges beside the audits, in hours (`None` for one that has never fired),
        `schedule_bodies` answers one of them with a body of the case's own,
        `schedule_trouble` fails all of them, and the URLs read are left on the test as
        `schedule_urls` so a case can pin which workflows the press looks at. `started`
        answers every listing read for the run a dispatch created, and `started_by_name`
        answers it per `(name, ref)` instead, so a run that starts two things can name each
        of the runs it created. `asked` is every lookup the press made, in order, so a case
        can pin what a press spends on the API; the dispatch itself is in `sent`. Every
        audit's workflow file is on `main` — the contents lookup answers that it is there —
        and `not_carried` names a file `main` does not hold, which the API answers with a
        404, so a press can be pinned on a tree adding an audit it must not dispatch.
        `ran` answers the one run lookup that asks whether an audit has run on the ref at
        all, asked only for a name in `not_carried`: `True` is a run on the ref, so the
        press starts that audit even though `main` does not carry the file, and
        `ran_trouble` fails that lookup.
        """
        ages = dict(self.AGES if ages is None else ages)
        for name in check_audit_runs.audits():
            ages.setdefault(name, 1.0)
        not_carried = set(not_carried or ())
        ran = dict(ran or {})
        sched_ages = dict(self.SCHEDULES)
        sched_ages.update(schedule_ages or {})
        sched_bodies = dict(schedule_bodies or {})
        sent, listings, pauses, looked, urls, opens = [], [], [], [], [], []
        ran_urls = []
        schedules = []
        asked = []
        early = list(started_reads)
        def request(url, token=None):
            asked.append(url)
            parsed = urllib.parse.urlsplit(url)
            query = urllib.parse.parse_qs(parsed.query)
            if query.get("event") == ["workflow_dispatch"]:
                listings.append(url)
                name = parsed.path.split("/workflows/")[-1].split("/")[0]
                ref = (query.get("branch") or [""])[0]
                if started_by_name and (name, ref) in started_by_name:
                    return started_by_name[(name, ref)]
                return early.pop(0) if early else started
            if query.get("status") == ["success"]:
                name = parsed.path.split("/workflows/")[-1].split("/")[0]
                if name not in ages:
                    raise AssertionError(f"unexpected workflow in: {url}")
                looked.append(name)
                urls.append(url)
                if success_trouble:
                    return None, success_trouble
                if ages[name] is None:
                    return {"total_count": 0, "workflow_runs": []}, None
                return answer(ages[name]), None
            if query.get("event") == ["schedule"]:
                name = parsed.path.split("/workflows/")[-1].split("/")[0]
                if name not in sched_ages:
                    raise AssertionError(f"unexpected workflow in: {url}")
                schedules.append(url)
                if schedule_trouble:
                    return None, schedule_trouble
                if name in sched_bodies:
                    return sched_bodies[name]
                hours = sched_ages[name]
                if hours is None:
                    return {"total_count": 0, "workflow_runs": []}, None
                return answer(hours), None
            if "/contents/" in parsed.path:
                # Whether `main` holds the audit's file at all, asked only for one that has
                # never succeeded there: a 404 is the API saying the tree adds it.
                carried = parsed.path.split("/contents/")[-1]
                if carried in not_carried:
                    return None, "api.github.com answered HTTP 404"
                return {"type": "file", "path": carried}, None
            if query.get("per_page") == ["1"]:
                # Whether this audit has ever run on the ref, whatever it concluded: asked
                # only for one whose file the default branch does not carry.
                ran_urls.append(url)
                name = parsed.path.split("/workflows/")[-1].split("/")[0]
                if ran_trouble:
                    return None, ran_trouble
                if ran.get(name):
                    return answer(40.0), None
                return {"total_count": 0, "workflow_runs": []}, None
            if query.get("per_page") == ["10"]:
                opens.append(url)
                if open_trouble:
                    return None, open_trouble
                name = parsed.path.split("/workflows/")[-1].split("/")[0]
                ref = (query.get("branch") or [""])[0]
                if open_by_name and (name, ref) in open_by_name:
                    return open_by_name[(name, ref)], None
                if open_by_ref and ref in open_by_ref:
                    return open_by_ref[ref], None
                if open_body is not None:
                    return open_body, None
                return {"workflow_runs": []}, None
            raise AssertionError(f"unexpected request: {url}")

        def send(url, ref, token=None):
            sent.append((url, ref, token))
            return send_trouble

        status, out, err = run_main(
            ["--dispatch-stale", *argv],
            request=request,
            send=send,
            environ={
                "GITHUB_TOKEN": "a-token",
                # The case's own file, or empty: the runner's summary is never appended to.
                "GITHUB_STEP_SUMMARY": summary or "",
            },
            pause=pauses.append,
        )
        self.listings = listings
        self.schedule_urls = schedules
        self.pauses = pauses
        self.looked = looked
        self.urls = urls
        self.open_urls = opens
        self.ran_urls = ran_urls
        self.asked = asked
        return status, out, err, sent

    def test_the_repair_reads_the_last_success_on_main(self):
        status, _, _, _ = self.repair()
        self.assertEqual(status, 0)
        self.assertEqual(len(self.urls), len(check_audit_runs.audits()))
        for url in self.urls:
            self.assertIn("/runs?branch=main&status=success&per_page=1", url)

    def test_a_stale_audit_is_dispatched_on_main_with_the_job_token(self):
        status, out, err, sent = self.repair()
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(sent), 1)
        url, ref, token = sent[0]
        self.assertIn("/repos/owner/name/actions/workflows/pin-audit.yml/dispatches", url)
        self.assertEqual((ref, token), ("main", "a-token"))
        self.assertIn(
            "dispatched pin-audit.yml on main: it last succeeded 40.0h ago "
            "(2026-12-01T20:00:00Z), past the 36h bound",
            out,
        )
        self.assertIn(
            "4 of 5 audit(s) fresh, 0 left stale, 1 dispatched, 0 held by a run, 0 unknown",
            out,
        )

    def test_a_press_spends_one_lookup_per_audit_and_three_on_the_run_it_starts(self):
        # Every request is a call against the Actions API on a live repository, so what a
        # press costs is pinned rather than left to whichever lookup is added next: one
        # last-success read per audit, one `schedule` read per workflow it judges beside
        # them, and for the one audit it starts a dedupe lookup, the dispatch and the one
        # listing the run it created is read from.
        names = check_audit_runs.audits()
        schedules = self.SCHEDULES
        status, _, _, sent = self.repair()
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertEqual(
            len(self.asked) + len(sent),
            len(names) + len(schedules) + 3,
            "twenty requests for five audits and three schedules",
        )
        self.assertEqual(
            sum("status=success" in url for url in self.asked),
            len(names),
            "one last-success lookup per audit and no more",
        )
        self.assertEqual(
            sum("per_page=10" in url and "event=" not in url for url in self.asked),
            1,
            "one dedupe lookup, for the audit that turned out to be stale",
        )
        self.assertEqual(
            sum("event=workflow_dispatch" in url for url in self.asked),
            1,
            "one listing for the run the dispatch created",
        )
        self.assertEqual(
            sum("event=schedule" in url for url in self.asked),
            len(schedules),
            "one `schedule` read per workflow judged beside the audits",
        )

    def test_a_press_that_repairs_nothing_spends_only_its_last_success_lookups(self):
        # Nothing is stale, so there is nothing to ask about in flight and nothing to
        # dispatch: a press that read a listing or a dedupe lookup here would be paying for
        # a question it never had.
        ages = {name: 1.0 for name in check_audit_runs.audits()}
        status, _, _, sent = self.repair(ages=ages)
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertEqual(len(self.asked), len(ages) + len(self.SCHEDULES))
        self.assertEqual(self.open_urls, [])
        self.assertEqual(self.listings, [])

    def test_a_press_that_starts_a_schedule_spends_three_on_its_own_workflow(self):
        # Starting a scheduled workflow costs the same three a started audit does — the
        # dedupe lookup that finds nothing on its way, the dispatch, and the listing the new
        # run is read from — and all three are spent on macos.yml rather than on an audit.
        status, _, _, sent = self.repair(
            ages=self.fresh_audits(), schedule_ages={"macos.yml": 60.0}
        )
        self.assertEqual(status, 0)
        names = check_audit_runs.audits()
        self.assertEqual(len(self.asked) + len(sent), len(names) + len(self.SCHEDULES) + 3)
        # Every audit and every schedule is still read once, so the three are the increase.
        self.assertEqual(len(self.urls), len(names))
        self.assertEqual(len(self.schedule_urls), len(self.SCHEDULES))
        self.assertEqual(len(sent), 1)
        self.assertIn("/workflows/macos.yml/dispatches", sent[0][0])
        self.assertEqual(len(self.open_urls), 1)
        self.assertIn("/workflows/macos.yml/runs?", self.open_urls[0])
        self.assertIn("branch=main", self.open_urls[0])
        self.assertIn("per_page=10", self.open_urls[0])
        self.assertEqual(len(self.listings), 1)
        self.assertIn("/workflows/macos.yml/runs?", self.listings[0])
        self.assertIn("event=workflow_dispatch", self.listings[0])

    def test_a_fresh_audit_is_never_dispatched(self):
        status, out, _, sent = self.repair(
            ages={"pin-audit.yml": 2.0, "ruleset-audit.yml": 1.0, "main-health-audit.yml": 3.0}
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("5 of 5 audit(s) fresh, 0 left stale, 0 dispatched", out)

    def test_a_never_successful_audit_is_dispatched_too(self):
        status, out, _, sent = self.repair(ages={**self.AGES, "pin-audit.yml": None})
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertIn("dispatched pin-audit.yml on main: it has no successful run at all", out)

    def test_an_audit_main_does_not_carry_is_dispatched_when_it_ran_on_the_ref(self):
        # GitHub dispatches a workflow on a branch it has run on even when the file has left
        # the default branch, so the file lookup must not leave a stale audit unstarted.
        status, out, err, sent = self.repair(
            ages={**self.AGES, "pin-audit.yml": None},
            not_carried={".github/workflows/pin-audit.yml"},
            ran={"pin-audit.yml": True},
        )
        self.assertEqual(status, 0, err)
        self.assertEqual(len(sent), 1)
        self.assertIn("dispatched pin-audit.yml on main", out)

    def test_an_audit_with_no_run_on_the_ref_and_no_file_on_main_is_left_alone(self):
        # The tree adding an audit is the case the file lookup is for: a dispatch would be
        # refused, so the press says it waits instead of starting and failing.
        status, out, err, sent = self.repair(
            ages={**self.AGES, "pin-audit.yml": None},
            not_carried={".github/workflows/pin-audit.yml"},
        )
        self.assertEqual(status, 0, err)
        self.assertEqual(sent, [])
        self.assertIn("waiting pin-audit.yml is not on main yet", out)
        self.assertEqual(len(self.ran_urls), 1)

    def test_the_lowered_bound_counts_an_audit_that_ran_on_the_ref(self):
        # The drill would start it, and that start would stand in for its finding, so the
        # refusal has to see the audit a run on the ref has shown is dispatchable.
        ages = {name: 0.2 for name in check_audit_runs.audits()}
        ages["pin-audit.yml"] = None
        status, _, err, sent = self.repair(
            ages=ages,
            argv=("--max-age-hours", "0.5"),
            not_carried={".github/workflows/pin-audit.yml"},
            ran={"pin-audit.yml": True},
        )
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        self.assertIn("FAIL: pin-audit.yml", err)

    def test_the_lowered_bound_leaves_an_audit_that_never_ran_on_the_ref_alone(self):
        ages = {name: 0.2 for name in check_audit_runs.audits()}
        ages["pin-audit.yml"] = None
        status, out, err, sent = self.repair(
            ages=ages,
            argv=("--max-age-hours", "0.5"),
            not_carried={".github/workflows/pin-audit.yml"},
        )
        self.assertEqual(status, 0, err)
        self.assertEqual(sent, [])
        self.assertIn("waiting pin-audit.yml is not on main yet", out)

    def test_a_lowered_bound_refuses_while_an_audit_is_already_stale(self):
        # The drill starts audits the watchdog calls fresh, so its runs become the last
        # successes; an audit already past the bound would have its finding spent that way.
        status, out, err, sent = self.repair(argv=("--max-age-hours", "0"))
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        self.assertEqual(self.listings, [])
        self.assertIn(
            "FAIL: pin-audit.yml last succeeded 40.0h ago (2026-12-01T20:00:00Z), past "
            "the 36h bound, so this 0h press would start it",
            err,
        )
        self.assertIn("nothing was dispatched", err)
        self.assertIn("press again at the default 36h bound, which repairs it", err)
        self.assertIn(
            "refused: 1 audit(s) already past the 36h bound, so the 0h press started "
            "nothing",
            out,
        )

    def test_the_refusal_reads_every_audit_before_anything_is_started(self):
        # main-health-audit.yml sorts before pin-audit.yml, so a guard applied as the loop
        # reached each audit would have dispatched the fresh ones before it saw this one.
        ages = {
            "main-health-audit.yml": 1.0,
            "pin-audit.yml": 40.0,
            "ruleset-audit.yml": 1.0,
        }
        status, _, _, sent = self.repair(ages=ages, argv=("--max-age-hours", "0"))
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        self.assertEqual(
            self.looked,
            list(check_audit_runs.audits()),
            "every audit was read once, before the press decided",
        )

    def test_a_lowered_bound_starts_everything_when_the_tree_is_fresh(self):
        status, out, err, sent = self.repair(
            ages={name: 2.0 for name in check_audit_runs.audits()},
            argv=("--max-age-hours", "0"),
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(sent), len(check_audit_runs.audits()))
        self.assertNotIn("refused", out)
        self.assertIn("5 dispatched", out)

    def test_a_lowered_bound_refuses_an_audit_that_never_succeeded(self):
        status, _, err, sent = self.repair(
            ages={**self.AGES, "pin-audit.yml": None}, argv=("--max-age-hours", "0")
        )
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        self.assertIn(
            "FAIL: pin-audit.yml has no successful run at all, so this 0h press would "
            "start it",
            err,
        )

    def test_a_success_exactly_at_the_bound_does_not_refuse_the_drill(self):
        # The bound is exclusive, so an audit exactly as old as it is still fresh to the
        # watchdog and the drill may start it.
        status, _, _, sent = self.repair(
            ages={**self.AGES, "pin-audit.yml": 36.0}, argv=("--max-age-hours", "0")
        )
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), len(check_audit_runs.audits()))

    def test_any_bound_below_the_watchdogs_is_a_drill(self):
        status, _, _, sent = self.repair(argv=("--max-age-hours", "35.9"))
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])

    def test_an_unreadable_audit_does_not_turn_the_drill_into_a_failure(self):
        # Nothing is dispatched for an audit whose lookup failed, so nothing can be masked;
        # the press passes as it does with every other unanswerable request.
        status, out, err, sent = self.repair(
            argv=("--max-age-hours", "0"),
            success_trouble="api.github.com answered HTTP 500",
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertNotIn("refused", out)
        self.assertIn("5 unknown", out)

    def test_the_lookup_in_flight_asks_for_the_ref_the_press_starts_on(self):
        # A run queued on another ref is not a run of this one: counting it would leave the
        # audit stale on `main` with nothing dispatched and nothing on its way there.
        status, _, _, sent = self.repair()
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertEqual(
            self.open_urls,
            [
                "https://api.github.com/repos/owner/name/actions/workflows/pin-audit.yml"
                "/runs?branch=main&per_page=10"
            ],
        )

    def test_another_ref_reads_its_own_runs_in_flight(self):
        status, _, _, sent = self.repair(argv=("--ref", "release"))
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertIn("branch=release&per_page=10", self.open_urls[0])

    def test_a_press_on_another_ref_judges_and_starts_that_ref(self):
        # Judging a different branch from the one it starts a run on would leave the ref it
        # dispatched to no fresher and print a repair that changed nothing on either.
        status, _, _, sent = self.repair(argv=("--ref", "release"))
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][1], "release")
        self.assertEqual(len(self.urls), len(check_audit_runs.audits()))
        for url in self.urls:
            self.assertIn("branch=release&status=success&per_page=1", url)

    def test_a_run_open_on_another_ref_does_not_hold_the_dispatch(self):
        # The fake answers by the parsed query, so a queued run on `release` is visible to
        # a press on `release` and invisible to one on `main` — which is the point of
        # the ref on the dedupe lookup.
        status, out, err, sent = self.repair(
            open_by_ref={"release": {"workflow_runs": [{"status": "queued"}]}}
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(sent), 1, "a run queued on release is not main's")
        self.assertIn("branch=main&per_page=10", self.open_urls[0])
        self.assertIn("1 dispatched, 0 held by a run", out)

    def test_a_run_open_on_the_ref_being_pressed_still_holds_it(self):
        status, out, _, sent = self.repair(
            argv=("--ref", "release"),
            open_by_ref={"release": {"workflow_runs": [{"status": "queued"}]}},
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("1 held by a run", out)

    def test_open_by_name_is_keyed_by_the_ref_as_well(self):
        # A run held on one ref is not held on another, and a per-audit answer keyed by the
        # name alone would let a case hold `pin-audit.yml` on `release` and then read that
        # run back from a press on `main` — green for a reason the fake invented.
        held = {"workflow_runs": [{"id": 77, "status": "queued"}]}
        status, out, _, sent = self.repair(
            open_by_name={("pin-audit.yml", "release"): held}
        )
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1, "a run held on release is not main's")
        self.assertIn("1 dispatched, 0 held by a run", out)
        status, out, _, sent = self.repair(
            argv=("--ref", "release"),
            open_by_name={("pin-audit.yml", "release"): held},
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("1 held by a run", out)

    def test_an_audit_with_a_run_already_queued_is_not_dispatched(self):
        status, out, err, sent = self.repair(
            open_body={"workflow_runs": [{"status": "queued"}]}
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "queued pin-audit.yml: it last succeeded 40.0h ago (2026-12-01T20:00:00Z), "
            "past the 36h bound, and a run is already queued on main, so nothing was "
            "dispatched",
            out,
        )
        self.assertIn("; the run holding it carries no address", out)
        self.assertIn("0 left stale, 0 dispatched, 1 held by a run", out)
        self.assertNotIn(" 0 stale,", out)

    def test_a_held_run_without_a_web_address_is_addressed_by_its_id(self):
        # The listing can leave `html_url` out; the id still says where the run is, and a
        # reader asking whether the fault is already being reported needs to get there.
        status, out, _, sent = self.repair(
            open_body={"workflow_runs": [{"id": 78, "status": "queued"}]}
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn(
            "dispatched for it; the run holding it is "
            "https://github.com/owner/name/actions/runs/78",
            out,
        )

    def test_an_empty_web_address_on_a_held_run_is_not_printed_as_one(self):
        # An empty string is not an address: printing it would leave the line ending in
        # `the run holding it is` with nothing after it, where the id still points there.
        status, out, _, _ = self.repair(
            open_body={"workflow_runs": [{"id": 78, "status": "queued", "html_url": ""}]}
        )
        self.assertEqual(status, 0)
        self.assertIn(
            "; the run holding it is https://github.com/owner/name/actions/runs/78", out
        )
        self.assertNotIn("holding it is ;", out)

    def test_a_held_run_with_no_status_reads_as_open(self):
        # An answer that names a run but not what it is doing still held the dispatch, so the
        # line says `open` rather than a blank or a `None` the reader has to decode.
        status, out, _, sent = self.repair(open_body={"workflow_runs": [{}]})
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn(
            "past the 36h bound, and a run is already open on main, so nothing was "
            "dispatched for it; the run holding it carries no address",
            out,
        )
        self.assertNotIn("already None", out)

    def test_a_held_audit_that_never_succeeded_carries_that_finding_too(self):
        # The line says why the audit was stale even when there is no success to age: the
        # press left it alone, so nothing else in this log mentions that it has never run.
        status, out, err, sent = self.repair(
            ages={**self.AGES, "pin-audit.yml": None},
            open_body={"workflow_runs": [{"status": "in_progress"}]},
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "queued pin-audit.yml: it has no successful run at all, and a run is already "
            "in_progress on main, so nothing was dispatched for it",
            out,
        )
        self.assertIn("0 left stale, 0 dispatched, 1 held by a run, 0 unknown", out)

    def test_one_stale_audit_held_while_another_is_dispatched(self):
        # Both are stale, so the press has to tell them apart rather than treat the press as
        # a whole: the one whose ref already has a run on it is named with that run's
        # address, and the other is started.
        status, out, err, sent = self.repair(
            ages={**self.AGES, "ruleset-audit.yml": 40.0},
            open_by_name={
                ("pin-audit.yml", "main"): {
                    "workflow_runs": [
                        {
                            "id": 77,
                            "status": "queued",
                            "html_url": "https://github.com/owner/name/actions/runs/77",
                        }
                    ]
                }
            },
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(sent), 1)
        self.assertIn("/workflows/ruleset-audit.yml/dispatches", sent[0][0])
        self.assertIn(
            "queued pin-audit.yml: it last succeeded 40.0h ago (2026-12-01T20:00:00Z), "
            "past the 36h bound, and a run is already queued on main, so nothing was "
            "dispatched for it; the run holding it is "
            "https://github.com/owner/name/actions/runs/77",
            out,
        )
        self.assertIn("dispatched ruleset-audit.yml on main", out)
        self.assertIn(
            "3 of 5 audit(s) fresh, 0 left stale, 1 dispatched, 1 held by a run, 0 unknown",
            out,
        )

    def test_every_open_run_is_named_in_the_queued_line(self):
        # The lookup reads ten runs, so a queued run behind a working one is read too; the
        # line has to name both, or a reader sees one run where two are on their way.
        status, out, err, sent = self.repair(
            open_body={
                "workflow_runs": [
                    {
                        "id": 78,
                        "status": "in_progress",
                        "html_url": "https://github.com/owner/name/actions/runs/78",
                    },
                    {
                        "id": 77,
                        "status": "queued",
                        "html_url": "https://github.com/owner/name/actions/runs/77",
                    },
                ]
            }
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "queued pin-audit.yml: it last succeeded 40.0h ago (2026-12-01T20:00:00Z), "
            "past the 36h bound, and runs are already in_progress and queued on main, so "
            "nothing was dispatched for it; the runs holding it are "
            "https://github.com/owner/name/actions/runs/78 and "
            "https://github.com/owner/name/actions/runs/77",
            out,
        )
        self.assertIn("0 left stale, 0 dispatched, 1 held by a run", out)

    def test_three_open_runs_are_joined_as_one_clause(self):
        # Two runs read `a and b`; a third has to read `a, b and c`, in both the states and
        # the addresses, or a reader takes the third for part of the second's name.
        status, out, err, sent = self.repair(
            open_body={
                "workflow_runs": [
                    {
                        "id": 78,
                        "status": "in_progress",
                        "html_url": "https://github.com/owner/name/actions/runs/78",
                    },
                    {
                        "id": 77,
                        "status": "queued",
                        "html_url": "https://github.com/owner/name/actions/runs/77",
                    },
                    {
                        "id": 76,
                        "status": "waiting",
                        "html_url": "https://github.com/owner/name/actions/runs/76",
                    },
                ]
            }
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "queued pin-audit.yml: it last succeeded 40.0h ago (2026-12-01T20:00:00Z), "
            "past the 36h bound, and runs are already in_progress, queued and waiting on "
            "main, so nothing was dispatched for it; the runs holding it are "
            "https://github.com/owner/name/actions/runs/78, "
            "https://github.com/owner/name/actions/runs/77 and "
            "https://github.com/owner/name/actions/runs/76",
            out,
        )
        self.assertIn("0 left stale, 0 dispatched, 1 held by a run", out)

    def test_a_second_open_run_without_an_address_is_still_named(self):
        status, out, _, _ = self.repair(
            open_body={
                "workflow_runs": [
                    {
                        "id": 78,
                        "status": "queued",
                        "html_url": "https://github.com/owner/name/actions/runs/78",
                    },
                    {"status": "queued"},
                ]
            }
        )
        self.assertEqual(status, 0)
        self.assertIn(
            "the runs holding it are https://github.com/owner/name/actions/runs/78 and "
            "one the API gave no address for",
            out,
        )

    def test_the_queued_line_and_the_summary_state_the_ref(self):
        # The lookup, the dispatch and every count are on one ref, so a line that leaves it
        # out reads as `main`'s: a held audit on a branch, and the summary of a press on a
        # branch, both read as the press that judged `main` instead.
        status, out, _, sent = self.repair(
            argv=("--ref", "release"),
            open_body={"workflow_runs": [{"status": "queued"}]},
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn(
            "past the 36h bound, and a run is already queued on release, so nothing was "
            "dispatched for it",
            out,
        )
        self.assertIn(
            "on release: 4 of 5 audit(s) fresh, 0 left stale, 0 dispatched, 1 held by a "
            "run, 0 unknown",
            out,
        )

    def test_two_runs_in_one_state_do_not_repeat_it(self):
        status, out, _, _ = self.repair(
            open_body={"workflow_runs": [{"status": "queued"}, {"status": "queued"}]}
        )
        self.assertEqual(status, 0)
        self.assertIn("and runs are already queued on main, so nothing was dispatched", out)
        self.assertNotIn("queued and queued", out)

    def test_a_status_that_is_not_a_string_is_read_as_open_not_printed(self):
        # A status is prose in the line, so an object or a number is not a state a reader
        # can use: printed as it came, its repr lands in the log mid-sentence.
        status, out, err, sent = self.repair(
            open_body={
                "workflow_runs": [
                    {
                        "id": 78,
                        "status": {"state": "queued"},
                        "html_url": "https://github.com/owner/name/actions/runs/78",
                    },
                    {
                        "id": 77,
                        "status": 42,
                        "html_url": "https://github.com/owner/name/actions/runs/77",
                    },
                ]
            }
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "past the 36h bound, and runs are already open on main, so nothing was "
            "dispatched for it; the runs holding it are "
            "https://github.com/owner/name/actions/runs/78 and "
            "https://github.com/owner/name/actions/runs/77",
            out,
        )
        self.assertNotIn("{", out)
        self.assertNotIn("42", out)

    def test_a_malformed_listing_names_only_the_runs_it_can_read(self):
        # A listing is whatever the API answered: an entry that is not a run names nothing,
        # a run without a status still held the dispatch, and an `html_url` that is not a
        # string is read as its id's page rather than printed or dropped.
        status, out, err, sent = self.repair(
            open_body={
                "workflow_runs": [
                    "queued",
                    None,
                    {
                        "id": 78,
                        "html_url": "https://github.com/owner/name/actions/runs/78",
                    },
                    {"id": 77, "status": "queued", "html_url": 77},
                ]
            }
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "queued pin-audit.yml: it last succeeded 40.0h ago (2026-12-01T20:00:00Z), "
            "past the 36h bound, and runs are already open and queued on main, so "
            "nothing was dispatched for it; the runs holding it are "
            "https://github.com/owner/name/actions/runs/78 and "
            "https://github.com/owner/name/actions/runs/77",
            out,
        )
        self.assertNotIn("one the API gave no address for", out)
        self.assertIn("0 left stale, 0 dispatched, 1 held by a run", out)

    def test_a_completed_run_beside_an_open_one_is_not_named(self):
        status, out, _, _ = self.repair(
            open_body={
                "workflow_runs": [
                    {
                        "id": 79,
                        "status": "completed",
                        "html_url": "https://github.com/owner/name/actions/runs/79",
                    },
                    {
                        "id": 78,
                        "status": "queued",
                        "html_url": "https://github.com/owner/name/actions/runs/78",
                    },
                ]
            }
        )
        self.assertEqual(status, 0)
        self.assertIn(
            "; the run holding it is https://github.com/owner/name/actions/runs/78", out
        )
        self.assertNotIn("actions/runs/79", out)

    def test_a_run_in_progress_behind_a_completed_one_still_holds_the_dispatch(self):
        # `per_page=10` is read rather than the first run alone: a run that queued behind one
        # that has since finished is still on its way and would conclude as well.
        status, _, _, sent = self.repair(
            open_body={"workflow_runs": [{"status": "completed"}, {"status": "in_progress"}]}
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])

    def test_a_completed_run_does_not_stop_the_dispatch(self):
        status, out, _, sent = self.repair(
            open_body={"workflow_runs": [{"status": "completed"}]}
        )
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertIn("1 dispatched", out)

    def test_a_stale_scheduled_workflow_is_started_too(self):
        # The repair started the audits and nothing else, so a red line from macos.yml,
        # security-scan.yml or codeql.yml could only be cleared from the Actions tab.
        status, out, err, sent = self.repair(
            ages=self.fresh_audits(), schedule_ages={"macos.yml": 60.0}
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(len(sent), 1)
        self.assertIn("/workflows/macos.yml/dispatches", sent[0][0])
        self.assertEqual(sent[0][1:], ("main", "a-token"))
        self.assertIn(
            "dispatched macos.yml on main: it last fired its `schedule` 60.0h ago "
            "(2026-12-01T00:00:00Z), past the 48h bound its own cron allows",
            out,
        )
        # Starting the workflow is not starting its cron, and the line says so rather than
        # reading as a repair of the schedule that failed.
        self.assertIn("no dispatch creates a `schedule` run", out)
        self.assertIn("1 of 3 scheduled workflow(s) started", out)

    def test_a_press_starts_a_stale_audit_and_a_stale_schedule_in_one_run(self):
        # The mode repairs both kinds in one run now, and each dispatch's line names the run
        # it created — which needs the listing answered per workflow, or both lines would
        # carry the same run and a press that started two things would read as one run
        # started twice.
        audit_run = {"id": 101, "html_url": "https://github.com/owner/name/actions/runs/101"}
        cron_run = {"id": 102, "html_url": "https://github.com/owner/name/actions/runs/102"}
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            status, out, err, sent = self.repair(
                schedule_ages={"macos.yml": 60.0},
                started_by_name={
                    ("pin-audit.yml", "main"): ({"workflow_runs": [audit_run]}, None),
                    ("macos.yml", "main"): ({"workflow_runs": [cron_run]}, None),
                },
                summary=str(path),
            )
            body = path.read_text(encoding="utf-8")
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        # Both kinds' lines and both counts lines, in the order the press printed them:
        # the summary of a two-kind press is the whole log, not the audit lines only.
        fenced = body.split("```\n", 1)[1].rsplit("\n```\n", 1)[0]
        self.assertEqual(fenced.splitlines(), out.splitlines())
        self.assertEqual(len(sent), 2)
        self.assertIn("/workflows/pin-audit.yml/dispatches", sent[0][0])
        self.assertIn("/workflows/macos.yml/dispatches", sent[1][0])
        lines = {line.split(":")[0]: line for line in out.splitlines()}
        audit_line = lines["dispatched pin-audit.yml on main"]
        cron_line = lines["dispatched macos.yml on main"]
        self.assertIn("/actions/runs/101", audit_line)
        self.assertNotIn("/actions/runs/102", audit_line)
        self.assertIn("/actions/runs/102", cron_line)
        self.assertNotIn("/actions/runs/101", cron_line)
        # Both counts lines are printed, each on the ref the press worked on.
        self.assertIn("on main: 1 of 3 scheduled workflow(s) started, 0 left stale", out)
        self.assertIn("on main: 4 of 5 audit(s) fresh, 0 left stale, 1 dispatched", out)

    def test_the_stale_weekly_scan_is_started_against_its_own_cron(self):
        status, out, _, sent = self.repair(
            ages=self.fresh_audits(), schedule_ages={"codeql.yml": 200.0}
        )
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertIn("/workflows/codeql.yml/dispatches", sent[0][0])
        self.assertIn("past the 192h bound its own cron allows", out)

    def test_a_scheduled_workflow_inside_its_bound_is_not_started(self):
        status, out, _, sent = self.repair(
            ages=self.fresh_audits(), schedule_ages={"macos.yml": 47.0}
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("ok macos.yml's `schedule` last fired 47.0h ago", out)
        self.assertIn("0 of 3 scheduled workflow(s) started", out)

    def test_a_scheduled_workflow_with_a_run_on_its_way_is_held(self):
        status, out, err, sent = self.repair(
            ages=self.fresh_audits(),
            schedule_ages={"macos.yml": 60.0},
            open_by_name={
                ("macos.yml", "main"): {
                    "workflow_runs": [
                        {
                            "id": 77,
                            "status": "queued",
                            "html_url": "https://github.com/owner/name/actions/runs/77",
                        }
                    ]
                }
            },
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn(
            "queued macos.yml: it last fired its `schedule` 60.0h ago "
            "(2026-12-01T00:00:00Z), past the 48h bound its own cron allows, and a run "
            "is already queued on main, so nothing was dispatched for it; the run holding "
            "it is "
            "https://github.com/owner/name/actions/runs/77",
            out,
        )
        self.assertIn("0 of 3 scheduled workflow(s) started, 0 left stale, 1 held", out)

    def test_a_scheduled_workflow_with_no_workflow_dispatch_fails_and_names_the_tab(self):
        real = check_audit_runs.dispatchable
        with mock.patch.object(
            check_audit_runs,
            "dispatchable",
            lambda name, directory=None: real(name) and name != "macos.yml",
        ):
            status, out, err, sent = self.repair(
                ages=self.fresh_audits(), schedule_ages={"macos.yml": 60.0}
            )
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        self.assertIn(
            "FAIL: macos.yml: it last fired its `schedule` 60.0h ago", err
        )
        self.assertIn("carries no `workflow_dispatch`", err)
        self.assertIn("0 of 3 scheduled workflow(s) started, 1 left stale", out)

    def test_a_refused_dispatch_of_a_scheduled_workflow_fails_the_press(self):
        status, out, err, _ = self.repair(
            ages={name: 1.0 for name in check_audit_runs.audits()},
            schedule_ages={"macos.yml": 60.0},
            send_trouble="api.github.com answered HTTP 403",
        )
        self.assertEqual(status, 1)
        self.assertIn("dispatching it on main failed as well", err)
        self.assertIn("api.github.com answered HTTP 403", err)
        self.assertIn("0 of 3 scheduled workflow(s) started, 1 left stale", out)

    def test_a_scheduled_workflow_that_never_fired_is_not_started(self):
        # Nothing is known about whether its cron is dropping runs or has not come round,
        # so a dispatch would be a guess; the judged run says the same and passes.
        status, out, _, sent = self.repair(
            ages=self.fresh_audits(),
            schedule_bodies={
                "macos.yml": ({"total_count": 0, "workflow_runs": []}, None)
            },
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("waiting macos.yml: no run has ever been created", out)
        self.assertIn("`waiting` ends at 2026-12-05T05:17:00Z", out)
        self.assertIn("1 waiting", out)

    def test_a_schedule_that_never_fired_past_its_wait_is_started(self):
        # A cron that has had its first slot and its bound and produced nothing is what the
        # press can deliver once, like any other stale schedule; the line says the run is
        # the workflow's work and not its cron.
        empty = {"total_count": 0, "workflow_runs": []}
        with mock.patch.dict(
            check_audit_runs.SCHEDULE_SINCE,
            {
                "macos.yml": (
                    "2026-11-01T00:00:00Z",
                    "17 5 * * *",
                    "7b7b7cc6ddaf03feafafbf1f4872be49aaa027d2",
                )
            },
        ):
            status, out, _, sent = self.repair(
                ages=self.fresh_audits(),
                schedule_bodies={"macos.yml": (empty, None)},
            )
        self.assertEqual(status, 0)
        self.assertEqual(len(sent), 1)
        self.assertIn("/workflows/macos.yml/dispatches", sent[0][0])
        self.assertIn(
            "dispatched macos.yml on main: it has no run its `schedule` created since its "
            "schedule reached `main` at 2026-11-01T00:00:00Z",
            out,
        )
        self.assertIn("1 of 3 scheduled workflow(s) started", out)

    def test_a_schedule_with_no_recorded_start_is_not_started(self):
        empty = {"total_count": 0, "workflow_runs": []}
        kept = {
            name: entry
            for name, entry in check_audit_runs.SCHEDULE_SINCE.items()
            if name != "macos.yml"
        }
        with mock.patch.dict(check_audit_runs.SCHEDULE_SINCE, kept, clear=True):
            status, out, _, sent = self.repair(
                ages=self.fresh_audits(),
                schedule_bodies={"macos.yml": (empty, None)},
            )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("unknown macos.yml: no run has ever been created", out)
        self.assertIn("no start point can be read", out)
        self.assertIn("1 unknown", out)

    def test_a_scheduled_workflow_that_cannot_be_read_is_unknown(self):
        status, out, _, sent = self.repair(
            ages=self.fresh_audits(), schedule_trouble="api.github.com answered HTTP 500"
        )
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("unknown codeql.yml: api.github.com answered HTTP 500", out)
        self.assertIn("3 unknown", out)

    def test_a_cron_the_press_cannot_age_starts_nothing_for_it(self):
        with mock.patch.object(
            check_audit_runs, "schedule_bound", lambda crons: (None, "0 4 1 * *")
        ):
            status, out, _, sent = self.repair(ages=self.fresh_audits())
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("unknown macos.yml: it carries the cron '0 4 1 * *'", out)

    def test_the_press_reads_each_schedule_and_leaves_the_nightly_alone(self):
        status, _, _, _ = self.repair(ages=self.fresh_audits())
        self.assertEqual(status, 0)
        names = [
            url.split("/workflows/")[-1].split("/")[0] for url in self.schedule_urls
        ]
        self.assertEqual(names, ["codeql.yml", "macos.yml", "security-scan.yml"])
        for url in self.schedule_urls:
            self.assertIn("event=schedule&per_page=1", url)
        self.assertNotIn("ci.yml", names)

    def test_a_refused_dispatch_fails_the_run_and_says_both_things(self):
        status, out, err, _ = self.repair(send_trouble="api.github.com answered HTTP 403")
        self.assertEqual(status, 1)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)
        self.assertIn("dispatching it on main failed as well", err)
        self.assertIn("api.github.com answered HTTP 403", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 left stale, 0 dispatched", out)

    def test_an_unanswerable_lookup_stops_the_dispatch_without_failing(self):
        # Nothing is known about whether a run is already on its way, and dispatching on a
        # guess would double that run; an outage is not a stale audit, so it passes.
        status, out, err, sent = self.repair(
            open_trouble="api.github.com answered HTTP 500"
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(sent, [])
        self.assertIn("unknown pin-audit.yml: api.github.com answered HTTP 500", out)
        self.assertIn("so nothing was dispatched for it", out)
        self.assertIn("0 left stale, 0 dispatched, 0 held by a run, 1 unknown", out)

    def test_the_lookup_in_flight_body_that_is_not_an_object_is_unknown(self):
        status, out, _, sent = self.repair(open_body="not a dict")
        self.assertEqual(status, 0)
        self.assertEqual(sent, [])
        self.assertIn("unknown pin-audit.yml", out)
        self.assertIn("not a JSON object", out)

    def test_the_ref_the_dispatch_uses_is_an_option(self):
        status, _, _, sent = self.repair(argv=("--ref", "release"))
        self.assertEqual(status, 0)
        self.assertEqual(sent[0][1], "release")
        self.assertIn("branch=release", self.listings[0])

    def test_the_line_names_the_run_the_dispatch_started(self):
        status, out, err, _ = self.repair()
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "dispatched pin-audit.yml on main: it last succeeded 40.0h ago "
            "(2026-12-01T20:00:00Z), past the 36h bound; the run it started is "
            "https://github.com/owner/name/actions/runs/99",
            out,
        )
        self.assertEqual(
            self.listings,
            [
                "https://api.github.com/repos/owner/name/actions/workflows/pin-audit.yml"
                "/runs?branch=main&event=workflow_dispatch&per_page=10"
            ],
        )
        self.assertEqual(self.pauses, [], "the first read found it, so nothing waited")

    def test_an_older_run_is_not_offered_as_the_one_that_was_started(self):
        # A listing that carries only runs the dedupe lookup already showed is GitHub
        # writing the new one later than the dispatch's answer: naming the newest of those
        # would point the press's log at an earlier press's run, so no address is printed.
        earlier = {"id": 7, "html_url": "https://github.com/owner/name/actions/runs/7"}
        status, out, err, _ = self.repair(
            open_body={"workflow_runs": [{"id": 7, "status": "completed"}]},
            started=({"workflow_runs": [earlier]}, None),
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "the run it started is not named yet (no newer run is listed yet)", out
        )
        self.assertNotIn("actions/runs/7", out)
        self.assertEqual(
            len(self.pauses),
            check_audit_runs.STARTED_TRIES - 1,
            "the run is read for again before it is given up on",
        )

    def test_the_run_is_read_for_again_while_github_has_not_written_it(self):
        status, out, err, _ = self.repair(
            open_body={"workflow_runs": [{"id": 7, "status": "completed"}]},
            started_reads=[({"workflow_runs": [{"id": 7}]}, None)],
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "the run it started is https://github.com/owner/name/actions/runs/99", out
        )
        self.assertEqual(len(self.listings), 2)

    def test_a_started_run_without_a_web_address_is_addressed_by_its_id(self):
        status, out, _, _ = self.repair(started=({"workflow_runs": [{"id": 1234}]}, None))
        self.assertEqual(status, 0)
        self.assertIn(
            "the run it started is https://github.com/owner/name/actions/runs/1234", out
        )

    def test_a_listing_that_cannot_be_read_does_not_fail_the_press(self):
        status, out, err, _ = self.repair(
            started=(None, "api.github.com answered HTTP 500")
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("dispatched pin-audit.yml on main: it last succeeded", out)
        self.assertIn(
            "the run it started is not named yet (api.github.com answered HTTP 500)", out
        )

    def test_the_newest_run_past_the_one_seen_is_the_started_one(self):
        self.assertEqual(
            check_audit_runs.started_run({"workflow_runs": [{"id": 9}, {"id": 8}]}, 8),
            {"id": 9},
        )
        self.assertIsNone(check_audit_runs.started_run({"workflow_runs": [{"id": 8}]}, 8))
        self.assertIsNone(check_audit_runs.started_run({}, 0))
        self.assertEqual(
            check_audit_runs.highest_id({"workflow_runs": [{"id": 3}, {"id": 9}]}), 9
        )
        self.assertEqual(check_audit_runs.highest_id({"workflow_runs": []}), 0)
        self.assertEqual(check_audit_runs.highest_id({"workflow_runs": [{"status": "x"}]}), 0)
        self.assertEqual(check_audit_runs.highest_id(None), 0)

    def test_without_the_flag_a_stale_audit_fails_and_nothing_is_started(self):
        sent = []

        def request(url, token=None):
            if "/commits" in url:
                return commits((TIP, 1.0)), None
            if "codeql.yml" in url:
                return answer(2), None
            if "event=schedule" in url:
                return answer(2), None
            if "head_sha=" in url:
                return runs(TIP), None
            for name in check_audit_runs.audits():
                if name in url:
                    return answer(40 if name == "pin-audit.yml" else 1), None
            raise AssertionError(f"unexpected request: {url}")

        def send(url, ref, token=None):
            sent.append(url)
            return None

        status, out, err = run_main(request=request, send=send)
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        self.assertIn("FAIL: pin-audit.yml", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale, 0 unknown", out)

    def test_a_run_is_open_until_it_concludes(self):
        self.assertEqual(
            check_audit_runs.open_runs({"workflow_runs": [{"status": "completed"}]}), []
        )
        self.assertEqual(check_audit_runs.open_runs({"workflow_runs": []}), [])
        self.assertEqual(check_audit_runs.open_runs({}), [])
        self.assertEqual(check_audit_runs.open_runs(None), [])
        self.assertEqual(
            [
                run["status"]
                for run in check_audit_runs.open_runs(
                    {"workflow_runs": [{"status": "waiting"}, {"status": "queued"}]}
                )
            ],
            ["waiting", "queued"],
            "every open run is returned, in the order the listing gave them",
        )
    def test_a_press_writes_its_lines_to_the_step_summary(self):
        # The summary is the log's lines, in the same order and with nothing else: whoever
        # finds the run afterwards reads its own page rather than the log, so a line only
        # one of the two carries is a record that disagrees with itself. The head around
        # them is pinned too, so nothing can drift in beside them.
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            status, out, err, _ = self.repair(summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(status, 0, err)
        self.assertEqual(err, "")
        head, _, rest = body.partition("```\n")
        fenced, closing, tail = rest.partition("\n```\n")
        self.assertEqual(
            head,
            "## Audits dispatched by a press\n"
            "\n"
            "A press at a 36h bound on main. What it printed, in order:\n"
            "\n",
        )
        self.assertEqual(fenced.splitlines(), out.splitlines())
        self.assertEqual(closing, "\n```\n")
        self.assertEqual(tail, "\n")

    def test_a_held_audit_is_named_in_the_step_summary_too(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            status, _, _, _ = self.repair(
                open_body={"workflow_runs": [{"id": 7, "status": "queued"}]},
                summary=str(path),
            )
            body = path.read_text(encoding="utf-8")
        self.assertEqual(status, 0)
        self.assertIn(
            "queued pin-audit.yml: it last succeeded 40.0h ago "
            "(2026-12-01T20:00:00Z), past the 36h bound, and a run is already queued",
            body,
        )
        self.assertIn("0 left stale, 0 dispatched, 1 held by a run", body)

    def test_a_refused_press_writes_the_refusal_and_its_finding(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            status, out, err, sent = self.repair(
                argv=("--max-age-hours", "0"), summary=str(path)
            )
            body = path.read_text(encoding="utf-8")
        self.assertEqual(status, 1)
        self.assertEqual(sent, [])
        # The findings go to stderr and the refusal to stdout, and the summary still holds
        # the log in order: each finding, then the line saying nothing was started.
        fenced = body.split("```\n", 1)[1].rsplit("\n```\n", 1)[0]
        self.assertEqual(fenced.splitlines(), err.splitlines() + out.splitlines())
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", body)
        self.assertIn("nothing was dispatched", body)
        self.assertIn("refused: 1 audit(s) already past the 36h bound", body)
        self.assertIn("started nothing", body)

    def test_a_step_summary_that_cannot_be_written_does_not_fail_the_press(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = pathlib.Path(folder) / "no-such-dir" / "summary.md"
            status, out, err, sent = self.repair(summary=str(missing))
        self.assertEqual(status, 0, err)
        self.assertEqual(len(sent), 1)
        self.assertIn("warning: could not write the step summary", err)
        self.assertNotIn("FAIL", err)
        self.assertIn("dispatched pin-audit.yml", out)

    def test_a_fence_outlasts_any_backticks_the_api_quoted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with mock.patch.dict(
                os.environ, {check_audit_runs.STEP_SUMMARY: str(path)}
            ):
                check_audit_runs.press_step_summary(
                    ["unknown pin-audit.yml: api.github.com said ```nope```"], 36.0, "main"
                )
            body = path.read_text(encoding="utf-8")
        self.assertIn("\n````\n", body)
        self.assertIn("```nope```", body)

    def test_the_watchdog_mode_writes_no_step_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            status, _, _ = run_main(
                request=replies(healthy()),
                environ={"GITHUB_STEP_SUMMARY": str(path)},
            )
            self.assertEqual(status, 0)
            self.assertFalse(path.exists())


class Merges(unittest.TestCase):
    """The merge to `main` that no audit was created for."""

    def test_an_audit_the_tree_adds_waits_for_the_merge_that_lands_it(self):
        # The one change this cannot judge is the one adding an audit: `main` has no run of
        # it to age and none at its tip, and the merge landing it is what creates both. A
        # 404 from the contents lookup is how the API says the file is not there yet.
        status, out, err = run_main(
            request=replies(healthy(**{
                "key-drift-audit.yml": (counted(0), None),
                "key-drift-audit.yml/runs?branch=main&head_sha": (runs(), None),
                "key-drift-audit.yml/runs?branch=main&per_page=1": (runs(), None),
                "/contents/.github/workflows/key-drift-audit.yml": (
                    None, "api.github.com answered HTTP 404"
                ),
            }))
        )
        self.assertEqual(status, 0, err)
        self.assertEqual(err, "")
        self.assertIn(
            "waiting key-drift-audit.yml is not on main yet, so it has never run there", out
        )
        self.assertIn("the merge that lands it creates its first run", out)
        self.assertIn(
            "waiting key-drift-audit.yml is not on main yet, so it has no run at", out
        )
        self.assertIn("4 of 5 audit(s) fresh, 0 stale, 0 unknown, 1 not on main yet", out)
        self.assertIn("1 audit(s) are not on main yet", out)

    def test_an_audit_on_main_that_never_succeeded_still_fails(self):
        # The same shape of answer, with the file on `main`: no green run there is the fault
        # the audit exists to report, and the contents lookup must not excuse it.
        status, _, err = run_main(
            request=replies(healthy(**{"key-drift-audit.yml": (counted(0), None)}))
        )
        self.assertEqual(status, 1)
        self.assertIn("key-drift-audit.yml has no successful run at all", err)

    def test_a_contents_answer_that_cannot_be_read_does_not_excuse_it(self):
        status, _, err = run_main(
            request=replies(healthy(**{
                "key-drift-audit.yml": (counted(0), None),
                "/contents/.github/workflows/key-drift-audit.yml": (
                    None, "api.github.com answered HTTP 403"
                ),
            }))
        )
        self.assertEqual(status, 1)
        self.assertIn("key-drift-audit.yml has no successful run at all", err)

    def test_an_audit_with_an_older_success_is_not_excused_by_a_404(self):
        # A workflow that left `main` still has its successes there, and the fixture's is
        # fresh. That is not the shape of an audit a change adds, so the file being gone
        # does not excuse the missing run at the tip.
        status, out, err = run_main(
            request=replies(healthy(**{
                "key-drift-audit.yml/runs?branch=main&head_sha": (runs(), None),
                "/contents/.github/workflows/key-drift-audit.yml": (
                    None, "api.github.com answered HTTP 404"
                ),
            }))
        )
        self.assertEqual(status, 1)
        self.assertIn(
            f"FAIL: key-drift-audit.yml has no run at the tip of main, {TIP[:7]}", err
        )
        self.assertNotIn("not on main yet", out)

    def test_an_audit_that_ran_on_main_is_judged_even_with_no_file_there(self):
        # GitHub dispatches a workflow on a ref it has run on, so a red run on `main` and no
        # file there is a fault to report rather than a tree adding the audit. The one run
        # lookup is what tells the two apart.
        status, out, err = run_main(
            request=replies(healthy(**{
                "key-drift-audit.yml": (counted(0), None),
                "key-drift-audit.yml/runs?branch=main&per_page=1": (runs(SKIPPED), None),
                "/contents/.github/workflows/key-drift-audit.yml": (
                    None, "api.github.com answered HTTP 404"
                ),
            }))
        )
        self.assertEqual(status, 1)
        self.assertIn("key-drift-audit.yml has no successful run at all", err)
        self.assertNotIn("not on main yet", out)

    def test_a_success_history_that_cannot_be_read_leaves_a_missing_run_unknown(self):
        # The 404 is only an excuse for an audit that has never succeeded, so a read that
        # fails leaves whether this audit ran before unknown. An unreadable answer is never
        # a red required check.
        status, out, err = run_main(
            request=replies(healthy(**{
                "key-drift-audit.yml": (None, "api.github.com answered HTTP 500"),
                "key-drift-audit.yml/runs?branch=main&head_sha": (runs(), None),
                "/contents/.github/workflows/key-drift-audit.yml": (
                    None, "api.github.com answered HTTP 404"
                ),
            }))
        )
        self.assertEqual(status, 0, err)
        self.assertEqual(err, "")
        self.assertIn("unknown key-drift-audit.yml has no run at", out)
        self.assertIn(
            "could not be read (api.github.com answered HTTP 500), so its coverage is "
            "unknown",
            out,
        )

    def test_a_success_history_that_cannot_be_read_still_fails_with_the_file_there(self):
        # The file at the tip is the one other answer that says the audit belongs there, so
        # a tip with no run for it stays the fault this reports.
        status, _, err = run_main(
            request=replies(healthy(**{
                "key-drift-audit.yml": (None, "api.github.com answered HTTP 500"),
                "key-drift-audit.yml/runs?branch=main&head_sha": (runs(), None),
            }))
        )
        self.assertEqual(status, 1)
        self.assertIn(f"FAIL: key-drift-audit.yml has no run at the tip of main", err)

    def test_the_contents_lookup_asks_the_commit_being_judged(self):
        # `main` can move between reading its tip and this lookup, so the question is put to
        # the commit this run judges: a 404 read at an earlier tip cannot excuse a later one.
        seen = []
        answers = replies(healthy(**{
            "key-drift-audit.yml": (counted(0), None),
            "key-drift-audit.yml/runs?branch=main&head_sha": (runs(), None),
            "key-drift-audit.yml/runs?branch=main&per_page=1": (runs(), None),
            "/contents/.github/workflows/key-drift-audit.yml": (
                None, "api.github.com answered HTTP 404"
            ),
        }))

        def request(url, token=None):
            seen.append(url)
            return answers(url, token)

        status, _, err = run_main(request=request)
        self.assertEqual(status, 0, err)
        lookups = [url for url in seen if "/contents/" in url]
        # `main` is asked for the freshness line and the tip for the merge, so the answer is
        # kept per audit and ref: one entry per audit would have answered the second with
        # the first, which is the stale 404 this test is about.
        self.assertEqual(
            sorted(url.rsplit("?ref=", 1)[-1] for url in lookups),
            sorted([check_audit_runs.MAIN, TIP]),
        )

    def test_the_tip_an_audit_has_no_run_at_fails_and_names_it(self):
        status, out, err = run_main(
            request=replies(healthy(**{
                "pin-audit.yml/runs?branch=main&head_sha": (runs(SKIPPED), None),
            }))
        )
        self.assertEqual(status, 1)
        self.assertIn(
            f"FAIL: pin-audit.yml has no run at the tip of main, {TIP[:7]}", err
        )
        self.assertIn("skip token", err)
        self.assertIn("Dispatch the audits by hand", err)
        self.assertIn("1 audit(s) with no run at the tip of main", out)

    def test_every_audit_at_the_tip_passes_and_the_summary_says_so(self):
        status, out, err = run_main(request=replies(healthy()))
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(f"ok pin-audit.yml ran for the tip of main ({TIP[:7]})", out)
        self.assertIn("every audit ran for the tip of main", out)

    def test_a_dispatch_at_the_tip_closes_the_gap(self):
        status, out, err = run_main(
            request=replies(healthy(**{
                "runs?branch=main&head_sha": (runs(TIP, event="workflow_dispatch"), None),
            }))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("every audit ran for the tip of main", out)

    def test_the_push_that_landed_the_tip_is_not_judged(self):
        def request(url, token=None):
            if "commits" in url:
                return commits((TIP, 1.0)), None
            if "head_sha=" in url:
                raise AssertionError(f"a push must not judge its own tip: {url}")
            return answer(), None

        status, out, err = run_main(
            request=request,
            environ={
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": TIP,
            },
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("this run is that push", out)
        self.assertIn(
            "the tip of main was not judged, because this run is the push that landed it", out
        )

    def test_a_scheduled_run_judges_the_tip_the_push_that_landed_it_could_not(self):
        # `ci.yml` carries a daily schedule for this: the push that landed the tip is not
        # judged, and a repository nothing else touches produces no pull request, dispatch
        # or later push, so the scheduled run is the one left to read the tip. The sha is
        # the push's own; the event is what separates the two.
        status, _, err = run_main(
            request=replies(healthy(**{
                "pin-audit.yml/runs?branch=main&head_sha": (runs(SKIPPED), None),
            })),
            environ={
                "GITHUB_EVENT_NAME": "schedule",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": TIP,
            },
        )
        self.assertEqual(status, 1)
        self.assertIn(f"has no run at the tip of main, {TIP[:7]}", err)

    def test_a_later_push_judges_the_tip(self):
        status, _, err = run_main(
            request=replies(healthy(**{
                "pin-audit.yml/runs?branch=main&head_sha": (runs(SKIPPED), None),
            })),
            environ={
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": SKIPPED,
            },
        )
        self.assertEqual(status, 1)
        self.assertIn(f"has no run at the tip of main, {TIP[:7]}", err)

    def test_a_tag_build_does_not_judge_the_tip(self):
        def request(url, token=None):
            if "commits" in url:
                return commits((TIP, 1.0)), None
            if "head_sha=" in url:
                raise AssertionError(f"a tag release must not judge main's tip: {url}")
            return answer(), None

        # A called workflow receives its caller's context, so `release.yml`'s tag push
        # arrives as a push on a tag ref: the event cannot tell it apart, the ref can.
        status, out, err = run_main(
            request=request,
            environ={"GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/tags/v1.0.0"},
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("this run is for refs/tags/v1.0.0, not main's tip", out)
        self.assertIn(
            "the tip of main was not judged, because this run is releasing a tag", out
        )

    def test_a_tip_that_moves_before_the_failure_is_judged_again(self):
        newer = "d" * 40
        reads = {"commits": 0}

        def request(url, token=None):
            if "commits" in url:
                reads["commits"] += 1
                if reads["commits"] == 1:
                    return commits((TIP, 1.0)), None
                return commits((newer, 0.5)), None
            if f"head_sha={TIP}" in url:
                return runs(SKIPPED), None
            if f"head_sha={newer}" in url:
                return runs(newer), None
            return answer(), None

        status, out, err = run_main(request=request)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(reads["commits"], 2, "the tip is read again before failing")
        self.assertIn(f"ran for the tip of main ({newer[:7]})", out)
        self.assertIn("every audit ran for the tip of main", out)

    def test_a_merge_seconds_old_is_left_to_the_next_run(self):
        def request(url, token=None):
            if "commits" in url:
                return commits((TIP, 0.001)), None
            if "head_sha=" in url:
                raise AssertionError(f"a merge this young must not be judged: {url}")
            return answer(), None

        status, out, err = run_main(request=request)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("waiting pin-audit.yml: not judged yet", out)
        self.assertIn(f"main is at {TIP[:7]} and that merge is", out)
        self.assertIn("s old, under the 5 min grace", out)
        self.assertIn("under the 5 min grace", out)
        self.assertIn("may still be being created", out)
        self.assertIn("5 of 5 audit(s) fresh, 0 stale, 0 unknown", out)
        self.assertNotIn("unknown pin-audit.yml", out)

    def test_the_same_tip_is_judged_once_the_grace_has_passed(self):
        status, out, err = run_main(
            request=replies(healthy(**{
                "commits?sha=main": (commits((TIP, 0.2)), None),
                "pin-audit.yml/runs?branch=main&head_sha": (runs(SKIPPED), None),
            }))
        )
        self.assertEqual(status, 1)
        self.assertIn(f"FAIL: pin-audit.yml has no run at the tip of main, {TIP[:7]}", err)
        self.assertIn("1 audit(s) with no run at the tip of main", out)

    def test_the_grace_is_an_option(self):
        def request(url, token=None):
            if "commits" in url:
                return commits((TIP, 0.001)), None
            if "head_sha=" in url:
                return runs(SKIPPED), None
            return answer(), None

        strict, _, err = run_main(["--grace-minutes", "0"], request=request)
        self.assertEqual(strict, 1)
        self.assertIn(f"has no run at the tip of main, {TIP[:7]}", err)

    def test_a_tip_that_lands_while_the_failure_is_confirmed_is_left_too(self):
        landed = "c" * 40
        reads = {"commits": 0}

        def request(url, token=None):
            if "commits" in url:
                reads["commits"] += 1
                if reads["commits"] == 1:
                    return commits((TIP, 1.0)), None
                return commits((landed, 0.001)), None
            if f"head_sha={TIP}" in url:
                return runs(), None
            if f"head_sha={landed}" in url:
                raise AssertionError(f"a tip that just landed must not be judged: {url}")
            return answer(), None

        status, out, err = run_main(request=request)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("waiting pin-audit.yml: not judged yet", out)
        self.assertIn(f"main is at {landed[:7]}", out)
        self.assertIn("may still be being created", out)

    def test_a_tip_dated_ahead_of_the_clock_is_still_judged(self):
        status, out, err = run_main(
            ["--grace-minutes", "0"],
            request=replies(healthy(**{
                "commits?sha=main": (commits((TIP, -1.0)), None),
                "pin-audit.yml/runs?branch=main&head_sha": (runs(SKIPPED), None),
            })),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("not judged yet", out)
        self.assertIn(f"has no run at the tip of main, {TIP[:7]}", err)

    def test_a_grace_that_is_not_a_length_of_time_is_refused(self):
        for value in ("-1", "nan", "inf"):
            with self.subTest(value=value):
                with self.assertRaises(SystemExit) as raised:
                    run_main(["--grace-minutes", value], request=lambda url, token=None: (None, None))
                self.assertEqual(raised.exception.code, 2)

    def test_an_unreadable_second_tip_read_is_unknown_rather_than_red(self):
        reads = {"commits": 0}

        def request(url, token=None):
            if "commits" in url:
                reads["commits"] += 1
                if reads["commits"] == 1:
                    return commits((TIP, 1.0)), None
                return None, "api.github.com answered HTTP 500"
            if f"head_sha={TIP}" in url:
                return runs(SKIPPED), None
            return answer(), None

        status, out, err = run_main(request=request)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "unknown pin-audit.yml: main could not be read again to confirm its tip "
            "(api.github.com answered HTTP 500)",
            out,
        )
        self.assertIn("5 audit(s) not judged at the tip of main", out)

    def test_an_unreadable_tip_is_unknown_and_does_not_fail(self):
        status, out, err = run_main(
            request=replies(healthy(**{"commits?sha=main": ("not a list", None)}))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        for name in check_audit_runs.audits():
            self.assertIn(f"unknown {name}: the tip of main could not be read", out)
        self.assertIn("5 audit(s) not judged at the tip of main", out)

    def test_an_unreadable_run_list_is_unknown_and_does_not_fail(self):
        status, out, err = run_main(
            request=replies(healthy(**{"pin-audit.yml/runs?branch=main&head_sha": (
                {"total_count": 1}, None)}))
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn("unknown pin-audit.yml: api.github.com returned something", out)
        self.assertIn("1 audit(s) not judged at the tip of main", out)

    def test_the_dispatch_mode_does_not_judge_the_tip(self):
        def request(url, token=None):
            if "status=success" in url:
                return answer(), None
            if "event=schedule" in url:
                return answer(3), None
            raise AssertionError(f"dispatch mode must not read the tip: {url}")

        status, out, err = run_main(["--dispatch-stale"], request=request)
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertNotIn("tip of main", out)


class Rollback(unittest.TestCase):
    """A rollback pull request whose Pin review passed while Pin audit is stale."""

    HEAD = "c" * 40
    BASE = TIP
    NUMBER = 390

    def pr(self):
        return {
            "GITHUB_EVENT_NAME": "pull_request",
            "PR_HEAD_SHA": self.HEAD,
            "PR_BASE_SHA": self.BASE,
            "PR_NUMBER": str(self.NUMBER),
        }

    def jobs(self, conclusion, base=BASE, number=NUMBER):
        """A Pin review run whose pin check step ended with `conclusion`."""
        steps = [
            {
                "name": "Check whether the change touches a workflow",
                "conclusion": "success",
            },
            {
                "name": check_audit_runs.PIN_CHECK_STEP,
                "conclusion": conclusion,
            },
        ]
        if base is not None:
            steps.append(
                {
                    "name": f"{check_audit_runs.PIN_BASE_PREFIX}{base} for PR {number}",
                    "conclusion": "success",
                }
            )
        return {
            "total_count": 1,
            "jobs": [
                {
                    "id": 1,
                    "name": "Audit the pins a pull request changes",
                    "steps": steps,
                }
            ],
        }

    def review(self, status="completed", conclusion="success", run_id=1):
        """A Pin review run on this pull request head in the given state."""
        return {
            "total_count": 1,
            "workflow_runs": [
                {
                    "id": run_id,
                    "head_sha": self.HEAD,
                    "status": status,
                    "conclusion": conclusion,
                    "pull_requests": [],
                }
            ],
        }

    def test_the_pin_check_step_name_is_the_one_pin_review_runs(self):
        path = TOOLS.parent / ".github" / "workflows" / "pin-review.yml"
        self.assertIn(
            f"name: {check_audit_runs.PIN_CHECK_STEP}",
            path.read_text(encoding="utf-8"),
        )

    def test_pin_review_records_the_pull_request_base(self):
        path = TOOLS.parent / ".github" / "workflows" / "pin-review.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn(
            "name: Pin review base ${{ github.event.pull_request.base.sha }} "
            "for PR ${{ github.event.pull_request.number }}",
            text,
        )
        self.assertIn(
            "PR_BASE: ${{ github.event.pull_request.base.sha }}", text
        )

    def test_ci_passes_the_pull_request_head_and_base_to_the_check(self):
        path = TOOLS.parent / ".github" / "workflows" / "ci.yml"
        text = path.read_text(encoding="utf-8")
        self.assertIn(
            "PR_HEAD_SHA: ${{ github.event.pull_request.head.sha }}", text
        )
        self.assertIn(
            "PR_BASE_SHA: ${{ github.event.pull_request.base.sha }}", text
        )

    def test_a_passing_pin_review_on_the_pr_head_excuses_a_stale_pin_audit(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertIn(
            "ok pin-audit.yml last succeeded on main more than the 36h bound ago, "
            f"but pin-review.yml's pin check passed on this pull request's head "
            f"{self.HEAD[:7]} against base {self.BASE[:7]}",
            out,
        )
        self.assertIn("5 of 5 audit(s) fresh, 0 stale, 0 unknown", out)

    def test_a_pin_review_that_skipped_the_pin_check_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("skipped"), None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale, 0 unknown", out)

    def test_a_pin_review_on_an_older_base_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (
                            self.jobs("success", base="e" * 40),
                            None,
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_the_pin_review_trusted_files_are_the_workflow_and_checker(self):
        self.assertEqual(
            check_audit_runs.PIN_REVIEW_TRUSTED,
            (".github/workflows/pin-review.yml", "Tools/check-pins.py"),
        )
        path = TOOLS.parent / ".github" / "workflows" / "pin-review.yml"
        self.assertIn(
            "run: python Tools/check-pins.py",
            path.read_text(encoding="utf-8"),
        )

    def test_a_modified_pin_review_workflow_does_not_excuse_it(self):
        # A pull request that edits Pin review runs its own copy of the workflow, so
        # its passing pin-check step cannot waive the stale audit.
        base_file = {
            "type": "file",
            "path": ".github/workflows/pin-review.yml",
            "sha": "1" * 40,
        }
        head_file = {
            "type": "file",
            "path": ".github/workflows/pin-review.yml",
            "sha": "2" * 40,
        }
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                        "/contents/.github/workflows/pin-review.yml?ref="
                        + self.BASE: (base_file, None),
                        "/contents/.github/workflows/pin-review.yml?ref="
                        + self.HEAD: (head_file, None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_modified_pin_checker_script_does_not_excuse_it(self):
        # A pull request that edits the checker changes the code the review runs, so
        # its passing pin-check step cannot waive the stale audit.
        base_file = {
            "type": "file",
            "path": "Tools/check-pins.py",
            "sha": "3" * 40,
        }
        head_file = {
            "type": "file",
            "path": "Tools/check-pins.py",
            "sha": "4" * 40,
        }
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                        "/contents/Tools/check-pins.py?ref="
                        + self.BASE: (base_file, None),
                        "/contents/Tools/check-pins.py?ref="
                        + self.HEAD: (head_file, None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_an_unreadable_pin_checker_script_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                        "/contents/Tools/check-pins.py?ref="
                        + self.HEAD: (
                            None,
                            "api.github.com answered HTTP 500",
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_an_unreadable_pin_review_workflow_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                        "/contents/.github/workflows/pin-review.yml?ref="
                        + self.HEAD: (
                            None,
                            "api.github.com answered HTTP 500",
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_pin_review_without_a_base_marker_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (
                            self.jobs("success", base=None),
                            None,
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_missing_pull_request_base_is_not_excused(self):
        status, out, err = run_main(
            request=replies(
                healthy(**{"pin-audit.yml": (answer(40), None)})
            ),
            environ={
                "GITHUB_EVENT_NAME": "pull_request",
                "PR_HEAD_SHA": self.HEAD,
                "PR_NUMBER": str(self.NUMBER),
            },
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_missing_pull_request_number_is_not_excused(self):
        status, out, err = run_main(
            request=replies(
                healthy(**{"pin-audit.yml": (answer(40), None)})
            ),
            environ={
                "GITHUB_EVENT_NAME": "pull_request",
                "PR_HEAD_SHA": self.HEAD,
                "PR_BASE_SHA": self.BASE,
            },
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_an_in_progress_pin_review_is_awaited_before_accepting(self):
        answers = iter(
            [
                self.review("in_progress", None),
                self.review(),
            ]
        )
        base_request = replies(
            healthy(
                **{
                    "pin-audit.yml": (answer(40), None),
                    "actions/runs/1/jobs": (self.jobs("success"), None),
                }
            )
        )

        def request(url, token=None):
            if "pin-review.yml/runs?head_sha" in url:
                return next(answers), None
            return base_request(url, token)

        pauses = []
        status, out, err = run_main(
            request=request,
            environ=self.pr(),
            pause=pauses.append,
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(pauses, [check_audit_runs.PIN_REVIEW_PAUSE])
        self.assertIn(
            "pin check passed on this pull request's head",
            out,
        )

    def test_a_pin_review_that_stays_in_progress_is_refused(self):
        base_request = replies(
            healthy(**{
                "pin-audit.yml": (answer(40), None),
                "actions/runs/1/jobs": ({"jobs": []}, None),
            })
        )

        def request(url, token=None):
            if "pin-review.yml/runs?head_sha" in url:
                return self.review("in_progress", None), None
            return base_request(url, token)

        pauses = []
        status, out, err = run_main(
            request=request,
            environ=self.pr(),
            pause=pauses.append,
        )
        self.assertEqual(status, 1)
        self.assertEqual(
            len(pauses), check_audit_runs.PIN_REVIEW_TRIES - 1
        )
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_live_base_advance_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                        "commits?sha=main": (commits(("f" * 40, 1.0)), None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_the_later_tip_lookup_revokes_an_accepted_exemption(self):
        advanced = "f" * 40
        tips = iter([self.BASE, advanced])
        fallback = replies(healthy(**{
            "pin-audit.yml": (answer(40), None),
            "pin-review.yml/runs?head_sha": (self.review(), None),
            "actions/runs/1/jobs": (self.jobs("success"), None),
            "runs?branch=main&head_sha": (runs(advanced), None),
        }))

        def request(url, token=None):
            if "commits?sha=main" in url:
                return commits((next(tips), 1.0)), None
            return fallback(url, token)

        status, out, err = run_main(request=request, environ=self.pr())
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed", out)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_an_unreadable_later_tip_read_refuses_an_accepted_exemption(self):
        tips = iter([self.BASE, None])
        fallback = replies(
            healthy(
                **{
                    "pin-audit.yml": (answer(40), None),
                    "pin-review.yml/runs?head_sha": (self.review(), None),
                    "actions/runs/1/jobs": (self.jobs("success"), None),
                }
            )
        )

        def request(url, token=None):
            if "commits?sha=main" in url:
                tip = next(tips)
                if tip is None:
                    return None, "api.github.com answered HTTP 500"
                return commits((tip, 1.0)), None
            return fallback(url, token)

        status, out, err = run_main(request=request, environ=self.pr())
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_failed_tip_confirmation_after_the_live_check_restores_stale(self):
        commit_answers = iter(
            [
                commits((self.BASE, 1.0)),
                commits((self.BASE, 1.0)),
                "not a list",
            ]
        )
        base_request = replies(
            healthy(
                **{
                    "pin-audit.yml": (answer(40), None),
                    "runs?branch=main&head_sha": (runs(), None),
                    "pin-review.yml/runs?head_sha": (self.review(), None),
                    "actions/runs/1/jobs": (self.jobs("success"), None),
                }
            )
        )

        def request(url, token=None):
            if "commits?sha=main" in url:
                return next(commit_answers), None
            return base_request(url, token)

        status, out, err = run_main(request=request, environ=self.pr())
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_a_queued_review_without_jobs_is_awaited_before_accepting(self):
        run_answers = iter([self.review("queued", None), self.review()])
        jobs_answers = iter([{"jobs": []}, self.jobs("success")])
        base_request = replies(healthy(**{"pin-audit.yml": (answer(40), None)}))

        def request(url, token=None):
            if "pin-review.yml/runs?head_sha" in url:
                return next(run_answers), None
            if "actions/runs/1/jobs" in url:
                return next(jobs_answers), None
            return base_request(url, token)

        pauses = []
        status, out, err = run_main(
            request=request, environ=self.pr(), pause=pauses.append
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, "")
        self.assertEqual(pauses, [check_audit_runs.PIN_REVIEW_PAUSE])
        self.assertIn("pin check passed on this pull request's head", out)

    def test_a_malformed_marker_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (
                            self.jobs("success", base="z" * 40),
                            None,
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)

    def test_another_pull_requests_newer_review_does_not_hide_this_one(self):
        other = {
            "id": 2,
            "head_sha": self.HEAD,
            "status": "completed",
            "conclusion": "failure",
            "pull_requests": [{"number": self.NUMBER}],
        }
        body = {
            "total_count": 2,
            "workflow_runs": [other, self.review()["workflow_runs"][0]],
        }
        status, out, _ = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (body, None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                        "actions/runs/2/jobs": (
                            self.jobs("skipped", number=self.NUMBER + 1), None
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 0)
        self.assertIn("pin check passed", out)

    def test_a_pin_review_whose_jobs_cannot_be_read_does_not_excuse_it(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (
                            None,
                            "api.github.com answered HTTP 500",
                        ),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale, 0 unknown", out)

    def test_a_stale_pin_audit_without_a_passing_pin_review_still_fails(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (answer(40), None),
                        "pin-review.yml/runs?head_sha": (counted(0), None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale, 0 unknown", out)

    def test_a_pin_audit_that_never_succeeded_is_not_excused(self):
        status, out, err = run_main(
            request=replies(
                healthy(
                    **{
                        "pin-audit.yml": (
                            {"total_count": 0, "workflow_runs": []},
                            None,
                        ),
                        "pin-review.yml/runs?head_sha": (self.review(), None),
                        "actions/runs/1/jobs": (self.jobs("success"), None),
                    }
                )
            ),
            environ=self.pr(),
        )
        self.assertEqual(status, 1)
        self.assertNotIn("pin check passed on this pull request", out)
        self.assertIn("FAIL: pin-audit.yml has no successful run at all", err)
        self.assertIn("4 of 5 audit(s) fresh, 1 stale, 0 unknown", out)

    def test_a_passing_pin_review_does_not_excuse_a_stale_pin_audit_off_a_pr(self):
        def request(url, token=None):
            if "pin-review.yml" in url:
                raise AssertionError(f"only a pull request may use this excuse: {url}")
            return replies(healthy(**{"pin-audit.yml": (answer(40), None)}))(url, token)

        status, _, err = run_main(
            request=request,
            environ={
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_SHA": SKIPPED,
            },
        )
        self.assertEqual(status, 1)
        self.assertIn("FAIL: pin-audit.yml last succeeded 40.0h ago", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
