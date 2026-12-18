#!/usr/bin/env python3
"""Report when the Worker that starts the main health audit has stopped dispatching.

`infra/main-health-dispatch/` starts `.github/workflows/main-health-audit.yml` on `main`
with `workflow_dispatch` every fifteen minutes, because GitHub's own `schedule` here
produces two runs a day rather than ninety-six. That timer lives outside GitHub, so a
timer that stops leaves nothing in this tree: the audit's quarter-hourly `schedule` stays
declared as the fallback, and `Tools/check-audit-runs.py` keeps reading the audit's last
success, which the fallback still refreshes. A Worker whose dispatch secret is missing
throws once per cron and answers nothing to the API, so the only place that fault
was recorded was its own Workers Logs — a row nobody reads, on a dashboard in a second
Cloudflare account. The stalled line names that secret by reading
`infra/main-health-dispatch/src/index.js`, so the instruction it gives cannot name a secret
the Worker no longer reads.

So this asks the Actions API the one question that fault changes: when did a
`workflow_dispatch` run of `main-health-audit.yml` on `main` last begin? The Worker's
dispatch and a maintainer's press of **Run workflow** create the same event, and GitHub
records no account on it, so the runs alone cannot say who asked. One dispatch is
therefore not a clear: a timer asking every fifteen minutes leaves a run every fifteen
minutes, and a press leaves exactly one. A clear needs two dispatches inside the bound.
One dispatch inside it is reported as `unknown`, which files nothing and keeps an issue
already open — on 2026-12-12 a drill's hand dispatch, two minutes old, closed a finding
that was 44.6h old, and one run could not have done that here. Two presses inside three
hours still read as a timer, which is the limit of what the runs say. The bound is
`--max-age-hours` (3 by default): the timer asks for a run every fifteen minutes, so
twelve slots in a row with none is a fault, and three hours is far longer than the write a
healthy dispatch takes — the audit finished in nine seconds on 2026-12-12.

A run is aged from when it was created, not when it concluded, because the question is
whether the request arrived: a run still queued an hour later proves the timer fired. A
refused, unreachable or unreadable answer is printed as `unknown` and is not a fault, for
the reason `Tools/check-audit-runs.py` gives: an outage in the API that reports is not a
dispatcher that stopped.

The report is a line, not a failure. `stalled: ` is what the issue step in
`.github/workflows/dispatcher-watch.yml` greps, so a finding reaches a reader as one
issue rather than as a red row in a list nobody watches, and `state: complete` or
`state: incomplete` is what tells that step whether silence on this run is a clear: only a
run that answered may close the issue a fault filed.

Usage:
    python3 Tools/check-dispatcher.py [--repo owner/name] [--max-age-hours 3]
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# The repository the Worker dispatches into. Named rather than read from the context,
# because the same default is what a reader runs by hand.
DEFAULT_REPO = "hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0"
# The workflow the timer starts, and the branch it starts it on: both are what the Worker
# sends, and a dispatch on another ref proves nothing about this one.
WORKFLOW = "main-health-audit.yml"
BRANCH = "main"
# The event a dispatch creates. GitHub names it the same for the Worker and for a press of
# **Run workflow**, which is why a hand dispatch counts here.
EVENT = "workflow_dispatch"
# How old the newest dispatch may be before it is a fault: twelve slots of the timer's
# fifteen minutes. A healthy one is seconds old.
MAX_AGE_HOURS = 3.0
# How many dispatches inside the bound are a timer rather than one press. The timer leaves
# twelve in three hours and a press leaves one, so two is the smallest number that says a
# repeat happened.
MIN_DISPATCHES = 2
# How many runs the listing asks for. A bound of three hours holds twelve dispatches, so
# this leaves room for a shorter cron without asking for more than one page.
PAGE = 20
# The shape GitHub writes both timestamps in.
STAMP = "%Y-%m-%dT%H:%M:%SZ"
# The Worker's own code, which is where the secret's name is read: the stalled line tells a
# reader what to type, and a name written here would be a second copy that a rename in the
# Worker leaves behind.
CODE_NAME = "infra/main-health-dispatch/src/index.js"
CODE = Path(__file__).resolve().parent.parent / CODE_NAME
# The binding the Worker reads: `env.NAME`. Only the first is taken, since one Worker here
# has one secret to set.
BINDING = re.compile(r"\benv\.([A-Za-z_$][\w$]*)")
# What `verdict(binding=...)` is given when the name is to be read from the code, so that a
# `None` it is handed can mean a code that names no secret.
FROM_CODE = object()
# Where the runner shows a file of Markdown on the run's own page: the log is read by
# whoever finds the run, this is the half that outlives it.
STEP_SUMMARY = "GITHUB_STEP_SUMMARY"
# How many times one read is tried, and how long between tries. A refused answer is retried
# no more than that: the next cron is an hour away, which is the retry that matters.
TRIES = 3
PAUSE = 2.0


def binding_name(code=CODE):
    """The secret the Worker reads, or None when its code names none this can read."""
    try:
        text = code.read_text(encoding="utf-8")
    except OSError:
        return None
    found = BINDING.search(text)
    return found.group(1) if found else None


def stamp_of(value):
    """A GitHub timestamp as a UTC moment, or None when it is not one."""
    if isinstance(value, str):
        try:
            return datetime.strptime(value, STAMP).replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def started_of(run):
    """When the dispatch behind a run created it, or None when no stamp is readable.

    `created_at` is the moment the request arrived, which is the thing the timer does;
    `run_started_at` is when GitHub found a runner for it, which a queued run has not
    reached yet. The first is preferred, so a run that waited an hour still dates the
    dispatch that asked for it.
    """
    for key in ("created_at", "run_started_at"):
        moment = stamp_of(run.get(key))
        if moment is not None:
            return moment
    return None


def address(repo):
    """The listing this asks: the newest runs the dispatch event created on the branch.

    Newest first, which is the order GitHub answers in, so the first entry is the dispatch
    whose age is judged and the rest are what tells a timer from a press.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW}/runs"
        f"?branch={BRANCH}&event={EVENT}&per_page={PAGE}"
    )


def read(repo, token):
    """(body, None) for an answered read, or (None, what went wrong).

    The answer's status is checked rather than trusted: a refused token answers 401 with a
    body that is still JSON, and reading it as a listing with no runs would report a
    stopped timer for a token that cannot see one.
    """
    request = urllib.request.Request(
        address(repo),
        headers={
            "accept": "application/vnd.github+json",
            "user-agent": "check-dispatcher",
            "x-github-api-version": "2022-11-28",
            **({"authorization": f"Bearer {token}"} if token else {}),
        },
    )
    problem = ""
    for attempt in range(1, TRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                text = answer.read().decode("utf-8", "replace")
            body = json.loads(text)
            if isinstance(body, dict):
                return body, None
            problem = "the answer is not a JSON object"
        except urllib.error.HTTPError as error:
            problem = f"HTTP {error.code}"
        except urllib.error.URLError as error:
            problem = f"unreachable ({error.reason})"
        except (json.JSONDecodeError, UnicodeDecodeError, OSError) as error:
            problem = f"unreadable ({error})"
        if attempt < TRIES:
            time.sleep(PAUSE)
    return None, problem


def runs_of(body):
    """The runs the listing answered with, newest first, or an empty list."""
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        return []
    return [run for run in runs if isinstance(run, dict)]


def verdict(runs, now, bound_hours, binding=FROM_CODE):
    """(state, line) for the dispatches read: True clears, False files, None judges nothing.

    The bound is exclusive — a dispatch exactly `bound_hours` old still counts — so the
    first age that fails is the one a test can pin from both sides. A clear also needs
    two dispatches inside the bound, because one is what a press or a drill leaves and the
    runs carry no account to tell that press from the timer. `None` is a run that judged
    neither way: it files nothing and closes nothing. `binding` is the name the stalled line
    gives: the default reads it from the Worker's code, and None is a code that names none.
    """
    if not runs:
        return False, (
            f"the Actions API lists no {EVENT} run of {WORKFLOW} on {BRANCH} at all, so "
            "main-health-dispatch has never started the audit, or that history is gone. "
            "The audit's own cron is the only thing judging main"
        )
    moment = started_of(runs[0])
    if moment is None:
        return None, (
            f"the newest {EVENT} run of {WORKFLOW} on {BRANCH} carries no readable date, "
            "so its age is unknown"
        )
    age = (now - moment).total_seconds() / 3600.0
    at = moment.strftime(STAMP)
    if age > bound_hours:
        name = binding_name() if binding is FROM_CODE else binding
        if name:
            setting = (
                f"then set the secret with `npx wrangler secret put {name}`, the name "
                f"{CODE_NAME} reads (infra/main-health-dispatch/README.md names both "
                "ways)"
            )
        else:
            setting = (
                f"then set the secret to the name {CODE_NAME} gives it, which this check "
                "cannot read (infra/main-health-dispatch/README.md names both ways)"
            )
        return False, (
            f"main-health-dispatch has not started {WORKFLOW} on {BRANCH} for {age:.1f}h: "
            f"the newest {EVENT} run of it there began at {at}, more than the "
            f"{bound_hours:g}h bound. A Worker whose secret is missing throws once per "
            "cron and answers nothing, and the binding the live Worker reads is in its "
            "Workers Logs: run `npx wrangler tail main-health-dispatch`, or read "
            "Workers & Pages, that Worker, then Logs. Read the failing error line and "
            "confirm the binding the live Worker reads before you write a secret, "
            "especially after a rename or rollback; "
            f"{setting}. The audit's own cron still judges main, so "
            "nothing here is unjudged; the quarter-hour timer is what stopped. One press "
            "of **Run workflow** also leaves a dispatch here, so this line can be a press "
            "that arrived long before the timer did, and that press hides the stop until "
            "it is older than the bound"
        )
    inside = 0
    for run in runs:
        other = started_of(run)
        if other is not None and (now - other).total_seconds() / 3600.0 <= bound_hours:
            inside += 1
    if inside < MIN_DISPATCHES:
        return None, (
            f"the newest {EVENT} run of {WORKFLOW} on {BRANCH} began {age * 60.0:.0f}m "
            f"ago ({at}), inside the {bound_hours:g}h bound, but it is the only one there: "
            "the timer asks for a run every fifteen minutes, and one press of **Run "
            "workflow** or one drill leaves exactly one run. GitHub records no account on "
            "a dispatch, so one run cannot tell a press from the timer: this run judges "
            "nothing, files nothing, and an issue already open stays open for a run that "
            f"reads {MIN_DISPATCHES} dispatches inside the bound"
        )
    return True, (
        f"main-health-dispatch started {WORKFLOW} on {BRANCH} {age * 60.0:.0f}m ago "
        f"({at}), inside the {bound_hours:g}h bound, and {inside} dispatches are inside "
        "it: a timer asking every fifteen minutes, not one press"
    )


def summary(lines):
    """Append the report to the run's step summary; a summary that cannot be written warns."""
    where = os.environ.get(STEP_SUMMARY)
    if not where:
        return
    try:
        with open(where, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    except OSError as error:
        print(f"::warning::could not write the step summary: {error}", file=sys.stderr)


def report(repo, token, now=None, bound_hours=MAX_AGE_HOURS, reader=read):
    """Print the line, write the summary, and return 0.

    A finding goes out as one `stalled: ` line and a `::warning` annotation, which the
    runner shows on the check run where a reader without a token can see it. Nothing here
    exits nonzero: the issue is the report, and a red row is the half nobody reads.
    """
    body, problem = reader(repo, token)
    now = now or datetime.now(timezone.utc)
    lines = []
    state = "complete"
    if body is None:
        state = "incomplete"
        line = (
            f"the Actions API could not answer for {WORKFLOW} on {BRANCH}: {problem}. "
            "Nothing is known about the timer on this run, so an issue already open "
            "stays open"
        )
        print(f"unknown: {line}")
        lines.append(f"- unknown: {line}")
    else:
        fresh, line = verdict(runs_of(body), now, bound_hours)
        if fresh is False:
            print(f"stalled: {line}")
            print(
                "::warning title=the main health dispatcher has stopped starting the "
                f"audit::{line}"
            )
            lines.append(f"- {line}")
        elif fresh is True:
            print(f"ok: {line}")
            lines.append(f"- {line}")
        else:
            state = "incomplete"
            print(f"unknown: {line}")
            lines.append(f"- unknown: {line}")
    print(f"state: {state}")
    summary(lines)
    return 0


def main(arguments=None, reader=read, now=None):
    parser = argparse.ArgumentParser(
        description="Report when the main health dispatcher has stopped starting the audit."
    )
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY") or DEFAULT_REPO,
        help=f"owner/name, default {DEFAULT_REPO}",
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=MAX_AGE_HOURS,
        help=f"how old the newest dispatch may be, in hours ({MAX_AGE_HOURS:g} by default)",
    )
    options = parser.parse_args(arguments)
    return report(
        options.repo,
        os.environ.get("GITHUB_TOKEN") or None,
        now=now,
        bound_hours=options.max_age_hours,
        reader=reader,
    )


if __name__ == "__main__":
    sys.exit(main())
