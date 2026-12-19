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
`workflow_dispatch` run of `main-health-audit.yml` on `main` started by the Worker last
begin? The Worker and a maintainer's press of **Run workflow** create the same event.
The Worker sends `dispatched_by: main-health-dispatch` and `worker_proof`, an HMAC-SHA256
signature over the repository, workflow, branch and issue time made with the shared
`WORKER_HEARTBEAT_SECRET`. The workflow's `run-name` appends
`[main-health-dispatch] <proof>`, and this checker counts only runs whose `display_title`
carries a proof that verifies against the same secret and whose timestamp is within five
minutes of the run's creation. A hand press can type the marker but cannot sign a fresh
proof, and an old proof replayed on a new run is outside that window, so a hand press, a
drill, or any number of such presses cannot clear a finding. One valid signed dispatch
inside the bound is a clear: it says the Worker is asking for runs again. Before the
first valid signed run exists, a recent unverified dispatch leaves the answer unknown
rather than reporting a stop: it could be an older Worker without the signature, a hand
dispatch, or a run whose signature does not verify, and none can establish the Worker's
new history. That unknown state is bounded by the same `--max-age-hours` value: once
signed dispatches that do not verify have been in the listing for longer than that bound,
this reports a stop and names `WORKER_HEARTBEAT_SECRET`, because the Worker and the
repository secret do not match or one is missing. A missing secret in this step prints a
`::warning` at once, since no run can verify without it. When a proof does not verify, the
log and step summary also name the cause: `missing secret`, `wrong signature`, or
`stale timestamp`, without printing the secret. Once a signed run exists, hand
dispatches still cannot hide a stop. The bound is
`--max-age-hours` (3 by default): the timer asks for a run every fifteen minutes, so
twelve slots in a row with none is a fault, and three hours is far longer than the write a
healthy dispatch takes — the audit finished in nine seconds on 2026-12-12.

A run is aged from when it was created, not when it concluded, because the question is
whether the request arrived: a run still queued an hour later proves the timer fired. A
refused, unreachable or unreadable answer is printed as `unknown` and is not a fault, for
the reason `Tools/check-audit-runs.py` gives: an outage in the API that reports is not a
dispatcher that stopped.

The report is a line, not a failure. `stalled: ` is what the issue step in
`.github/workflows/main-health-audit.yml` greps, so a finding reaches a reader as one
issue rather than as a red row in a list nobody watches, and `state: complete` or
`state: incomplete` is what tells that step whether silence on this run is a clear: only a
run that answered may close the issue a fault filed.

Usage:
    python3 Tools/check-dispatcher.py [--repo owner/name] [--max-age-hours 3]
"""

import argparse
import hashlib
import hmac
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
DEFAULT_REPO = "hyrated117/Cloudflare-Network-Diagnostic-Tool"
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
# How many runs the listing asks for. A bound of three hours holds twelve dispatches, so
# this leaves room for a shorter cron and for hand dispatches without asking for more than
# one page. Hand dispatches do not count, but they still sit in the listing.
PAGE = 100
# The title prefix the workflow gives a dispatch whose `dispatched_by` input is the
# Worker's value and whose `worker_proof` is present. The run's `display_title` carries the
# evaluated run-name, and dispatch inputs themselves are not in the run's API object, so
# the proof travels in that title.
WORKER_TITLE = "Main health [main-health-dispatch]"
# The signature format the Worker emits: version, Unix issue time and lowercase hex HMAC.
PROOF_VERSION = "v1"
# What the Worker signs. It names the repository, workflow and branch so a proof cannot be
# moved to another target; the Worker builds the same string from its own constants.
PROOF_SCOPE = f"main-health-dispatch:{DEFAULT_REPO}:{WORKFLOW}:{BRANCH}"
# How far the signed issue time may be from the run's creation, in seconds. A proof is made
# just before the dispatch, so this allows clock skew and delays without letting an old
# public proof be replayed hours later.
PROOF_SKEW_SECONDS = 300
# The Actions secret that carries the shared signing key into this checker.
HEARTBEAT_SECRET_ENV = "WORKER_HEARTBEAT_SECRET"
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


def proof_of(run):
    """The signed issue time and hex signature in a run's title, or None when absent.

    The title must be the Worker's marker, one space, and a `v1.<seconds>.<hex>` proof.
    Anything else, including the unmarked title from a hand press, is not a proof.
    """
    title = run.get("display_title")
    prefix = WORKER_TITLE + " "
    if not isinstance(title, str) or not title.startswith(prefix):
        return None
    token = title[len(prefix):]
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != PROOF_VERSION:
        return None
    issued_text, signature = parts[1], parts[2]
    if not issued_text.isdigit() or len(signature) != 64:
        return None
    if any(char not in "0123456789abcdef" for char in signature):
        return None
    return int(issued_text), signature


def proof_failure(run, secret):
    """Why a run's proof fails to verify, or None when it verifies or is absent.

    The answer is `missing secret`, `wrong signature`, or `stale timestamp`, or None when
    the run carries no readable proof or the proof verifies. The secret value is never
    part of the answer.
    """
    if not isinstance(run, dict):
        return None
    parsed = proof_of(run)
    if parsed is None:
        return None
    if not isinstance(secret, str) or not secret:
        return "missing secret"
    issued, signature = parsed
    message = f"{PROOF_SCOPE}:{issued}"
    expected = hmac.new(
        secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return "wrong signature"
    created = started_of(run)
    if created is not None:
        issued_at = datetime.fromtimestamp(issued, tz=timezone.utc)
        if abs((created - issued_at).total_seconds()) > PROOF_SKEW_SECONDS:
            return "stale timestamp"
    return None


def proof_cause(run, secret):
    """A sentence naming why a run's proof failed, or None when no cause is known."""
    cause = proof_failure(run, secret)
    if cause == "missing secret":
        return f"missing secret: {HEARTBEAT_SECRET_ENV} is not set in this step"
    if cause == "wrong signature":
        return (
            "wrong signature: the proof does not match "
            f"{HEARTBEAT_SECRET_ENV}"
        )
    if cause == "stale timestamp":
        return (
            f"stale timestamp: the signed time is more than {PROOF_SKEW_SECONDS} "
            "seconds from the run's creation time"
        )
    return None


def valid_proof(run, secret):
    """Whether a run carries a fresh, valid HMAC proof from the Worker's shared secret.

    The signature covers `PROOF_SCOPE` and the issue time. The issue time must also sit
    within `PROOF_SKEW_SECONDS` of the run's creation, so a proof copied from an old run
    cannot be replayed on a new one. A missing secret verifies nothing.
    """
    if not isinstance(run, dict):
        return False
    return proof_of(run) is not None and proof_failure(run, secret) is None


def from_worker(run, secret):
    """Whether a run carries a valid signed Worker heartbeat.

    A hand dispatch that leaves the input empty gets the plain title, so it never counts
    as a Worker run however recently it started. A marker without a valid signature, or a
    signature made with another secret or for another time, does not count either.
    """
    return valid_proof(run, secret)


def address(repo):
    """The listing this asks: the newest runs the dispatch event created on the branch.

    Newest first, which is the order GitHub answers in; the Worker's runs are picked out
    of it by `display_title`, since the API cannot filter on run-name.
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


def verdict(runs, now, bound_hours, binding=FROM_CODE, secret=""):
    """(state, line) for the dispatches read: True clears, False files, None judges nothing.

    The bound is exclusive — a dispatch exactly `bound_hours` old still counts — so the
    first age that fails is the one a test can pin from both sides. Only runs with a valid
    signed Worker heartbeat are judged, because a press, a drill, or a forged marker cannot
    clear a stop. Before the first valid signed run exists, a recent unverified dispatch is
    unknown rather than a stop, because it could be an older Worker, a press, or a run whose
    signature does not verify; that unknown state ends once signed dispatches that do not
    verify are older than `bound_hours`, which reports a stop that names the heartbeat
    secret. `None` is a run that judged neither way: it files nothing and closes nothing.
    `binding` is the name the stalled line gives: the default reads it from the Worker's
    code, and None is a code that names none.
    """
    all_runs = list(runs)
    runs = [run for run in all_runs if from_worker(run, secret)]
    if not runs:
        recent = []
        attempts = []
        recent_cause = None
        attempt_cause = None
        for run in all_runs:
            moment = started_of(run)
            if moment is None:
                continue
            cause = proof_cause(run, secret)
            if (now - moment).total_seconds() / 3600.0 <= bound_hours:
                recent.append(moment)
                if cause and (recent_cause is None or moment > recent_cause[0]):
                    recent_cause = (moment, cause)
            if proof_of(run) is not None:
                attempts.append(moment)
                if cause and (attempt_cause is None or moment > attempt_cause[0]):
                    attempt_cause = (moment, cause)
        if attempts:
            oldest = min(attempts)
            if (now - oldest).total_seconds() / 3600.0 > bound_hours:
                at = oldest.strftime(STAMP)
                cause = f" Cause: {attempt_cause[1]}." if attempt_cause else ""
                return False, (
                    f"no {EVENT} run of {WORKFLOW} on {BRANCH} carries a valid signed "
                    f"Worker heartbeat: the oldest signed dispatch that does not verify "
                    f"began at {at}, more than the {bound_hours:g}h bound. The Worker is "
                    f"signing with `{HEARTBEAT_SECRET_ENV}`, but the value does not match "
                    "this repository's Actions secret, or the secret is missing. Set "
                    f"`{HEARTBEAT_SECRET_ENV}` to one random value in both the Worker "
                    f"(`npx wrangler secret put {HEARTBEAT_SECRET_ENV}`) and Settings -> "
                    "Secrets and variables -> Actions, then wait for the next dispatch. "
                    f"Hand dispatches cannot provide a valid signature, so they do not "
                    f"clear this finding.{cause}"
                )
        if recent:
            at = max(recent).strftime(STAMP)
            cause = f" Cause: {recent_cause[1]}." if recent_cause else ""
            return None, (
                f"no {EVENT} run of {WORKFLOW} on {BRANCH} carries a valid signed Worker "
                f"heartbeat yet, and an unverified dispatch began at {at} inside "
                f"the {bound_hours:g}h bound: it could be an older Worker, a hand "
                f"dispatch, or a run whose `{HEARTBEAT_SECRET_ENV}` signature does not "
                f"verify, so this run does not report a stop yet.{cause} Signed dispatches that "
                f"do not verify report a stop once they are more than {bound_hours:g}h "
                "old. Deploy the Worker with the shared heartbeat secret so a signed run "
                "establishes the new history"
            )
        return False, (
            f"the Actions API lists no {EVENT} run of {WORKFLOW} on {BRANCH} signed by "
            f"main-health-dispatch (run-name `{WORKER_TITLE}` with a valid heartbeat) at "
            "all, so the Worker has never started the audit, or that history is gone. A "
            "hand dispatch leaves no valid signature and never counts. The audit's own "
            "cron is the only thing judging main"
        )
    moment = started_of(runs[0])
    if moment is None:
        return None, (
            f"the newest {EVENT} run of {WORKFLOW} on {BRANCH} signed by the Worker "
            "carries no readable date, so its age is unknown"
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
            f"{setting}. The Worker must also share `{HEARTBEAT_SECRET_ENV}` with this "
            "repository's Actions secret, or no dispatch can verify as signed. "
            "The audit's own cron still judges main, so nothing here is unjudged; the "
            "quarter-hour timer is what stopped. Hand dispatches carry no valid heartbeat "
            "and are ignored here, so they cannot hide or clear this stop"
        )
    return True, (
        f"main-health-dispatch started {WORKFLOW} on {BRANCH} {age * 60.0:.0f}m ago "
        f"({at}), inside the {bound_hours:g}h bound and signed with a valid Worker "
        "heartbeat: the timer is asking for runs again"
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


def report(repo, token, now=None, bound_hours=MAX_AGE_HOURS, reader=read, secret=""):
    """Print the line, write the summary, and return 0.

    A finding goes out as one `stalled: ` line and a `::warning` annotation, which the
    runner shows on the check run where a reader without a token can see it. Nothing here
    exits nonzero: the issue is the report, and a red row is the half nobody reads.
    """
    body, problem = reader(repo, token)
    now = now or datetime.now(timezone.utc)
    lines = []
    if not secret:
        warning = (
            f"{HEARTBEAT_SECRET_ENV} is not set in this step, so no dispatch can verify "
            "as signed. Set the repository Actions secret "
            f"{HEARTBEAT_SECRET_ENV} to the same value as the Worker's "
            f"{HEARTBEAT_SECRET_ENV} secret (infra/main-health-dispatch/README.md)."
        )
        print(f"::warning::{warning}")
        lines.append(f"- warning: {warning}")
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
        fresh, line = verdict(runs_of(body), now, bound_hours, secret=secret)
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


def main(arguments=None, reader=read, now=None, secret=None):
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
    if secret is None:
        secret = os.environ.get(HEARTBEAT_SECRET_ENV) or ""
    return report(
        options.repo,
        os.environ.get("GITHUB_TOKEN") or None,
        now=now,
        bound_hours=options.max_age_hours,
        reader=reader,
        secret=secret,
    )


if __name__ == "__main__":
    sys.exit(main())
