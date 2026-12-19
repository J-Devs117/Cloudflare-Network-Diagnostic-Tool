#!/usr/bin/env python3
"""Test the main-health audit offline, with the shapes the API returns.

The live read is exercised by `.github/workflows/main-health-audit.yml`; this file pins what
that run would mean, so a rule cannot stop firing — or a green tip start failing — without
a `Validate` run saying so:

- the contexts judged are the ones this repository pins, read from
  `Tools/check-ruleset.py` rather than copied: the seven `REQUIRED_CONTEXTS` and the pin
  review `REVIEW_CHECK`, eight in all, so the audit cannot drift onto a list of its own;
- a required context that concluded `failure`, `cancelled`, `timed_out`,
  `action_required`, `startup_failure` or `stale` is red and named with the run that
  reported it, and so is a completed conclusion the file has never seen, because an
  unrecognised word is not a pass;
- `success`, `neutral` and `skipped` are green: GitHub counts `skipped` as a success for a
  required check, and the Windows job is skipped beside the package job that is required;
- a run still queued or in progress, and a required context with no run at all, are
  printed and counted, and fail once the tip is older than the grace: a push judges the
  tip before its own checks exist, so the first minutes are still early, while a context
  nothing reports waits forever and must be named; the grace is measured from the commit
  date, because a context with no run has no timestamp of its own, and ends exactly at
  the bound (thirty minutes passes, thirty and a half does not) and can be set with
  `--grace-minutes`;
- the audit also reads the newest `HISTORY` commits of `main` and names a non-required
  check that concluded red on every one of them that reported it, with its app and how
  many of the window's commits it covered: that is what the two `Workers Builds` runs do
  on every commit, and nothing else looked at them; it is reported without failing the
  audit, since a check nobody requires cannot gate a merge. A check that passed on any of
  those commits, concluded red on fewer than two of them, or is a required context is not
  reported; a run still queued or in progress is not counted, so one still queued on the
  newest commit keeps the streak the commits behind it carry, and the newest concluded run
  of a name on each commit decides;
- that notice has a deadline, so it is not repeated forever: the streak is dated from the
  oldest commit that concluded it red, walking back past the window while every commit ran
  it red; a commit that concluded it green or ran other checks without this one ends the
  walk, a commit whose run is still queued dates nothing and ends nothing, and so does a
  commit that ran no check at all, which is how a push GitHub started no run for looks and
  must read as silence rather than as a green; the date reached is a lower
  bound the report says "at least" for. The walk starts at the oldest commit in the window
  that concluded the check red, not one that only reported it. Under `DEADLINE_DAYS` (seven,
  `--deadline-days`) the notice names the date the deadline falls on; past it the notice
  becomes one `escalate: ` line, which the workflow turns into one issue, and the run still
  exits 0 — the check still cannot gate a merge, and a build that fails before its checkout
  is not a red `main`; the walk follows the listing onto the next page when the commits it
  was handed run out, so a streak older than one page is dated rather than reported as a
  few hours old, and it stops at the first commit that concluded it green or did not
  report it, or at `WALK_LIMIT`, never at the first old date, since a commit's date is when
  it was written rather than when it landed; the listings carry the dates, so the walk asks
  for no commit twice, and a listing that carries no date for the commit it reached leaves
  the notice as it was with a warning and the same `walk: incomplete` line, rather than
  failing an audit whose required checks are fine; one walk dates every streak, reading each
  commit's runs once for all of them, and a read that fails inside it keeps the notice with a
  warning and prints the `walk:` line below, instead of failing the audit; the pages
  are pinned to the tip the audit judged, so a push between two of them cannot shift the
  history under the walk, and the walk stops at a wall-clock budget measured from the
  audit's start, keeping the dates it reached rather than leaving the job to be cancelled
  mid-read; it also keeps one read's worst case back from that budget, retries included,
  so the read it starts last still finishes inside the job, and each page of a check-run
  read asks that clock before it is requested, so a slow page stops the walk there rather
  than spending the job on the pages behind it; a walk that stops on that budget, like one
  stopped by a failed read, prints one `walk: incomplete` line, which the workflow reads
  before it closes the deadline issue, because a run that escalated nothing after a stopped
  walk is not a clear;
- the run's step summary is written to `$GITHUB_STEP_SUMMARY` when the variable is set:
  a green run shows its streak notices on its own page rather than only in a log nobody
  reads, and a run that fails writes every finding it printed — a red required context, a
  context that never reported, a read that failed, the future-stamped tip — with the run's
  counts, so the page an issue links to says why; a run with nothing to notice writes
  nothing, a summary that cannot be written warns without failing the audit, and the
  report cases isolate the variable so a runner's own summary file is never appended to;
- the notice and the escalation reach the check run, not only the log: each is printed as
  a `::notice` or `::warning` workflow command carrying the same words, so the check run's
  own page and its public annotations endpoint show the dated notice and the `escalate: `
  line to a reader without a token; a title's colon is escaped as a property, a check
  named with a `%` or a newline cannot end the command early, a run with nothing to
  report writes neither, and GitHub's ten-per-level cap is what stops a wider streak;
- the newest run of a name decides, so a re-run that went green is not held against a
  failure it replaced — and a re-run that went red is not hidden by the success before
  it — but only a run the `github-actions` app reported is the gate: a newer run another
  app posts under a required name decides nothing in either direction, a context whose
  only run came from another app is missing, and the finding names that app, so a wrong
  slug assumption reads as the app it refused rather than as a check nobody reports;
- a read that fails fails the audit with the reason instead of a traceback, a refusal
  names the permissions the read needs, a rate-limited 403 is not reported as a missing
  permission, a shed 503 is asked again and a body that does not parse is not;
- an invocation with no repository fails instead of judging nothing.

    python3 Tools/test_check_main_health.py

Stdlib only, and no network: every case feeds `judge()` a mapping or fakes `urlopen` the
way the other audits' self-tests do.
"""

import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


main_health = load("check_main_health", "check-main-health.py")
check_ruleset = load("check_ruleset", "check-ruleset.py")
check_workflows = load("check_workflows", "check-workflows.py")

REQUIRED = main_health.required_contexts()
LINT = "Lint workflows and shell"
WORKERS = "Workers Builds: cloudflare-network-diagnostic-tool-v1-0"
# The other Cloudflare build this audit's live reads found red beside it.
OTHER = "Workers Builds: cloudflarediagnostictool-v1"
WORKERS_APP = "Cloudflare Workers and Pages"
ACTIONS_APP = "GitHub Actions"
ACTIONS_SLUG = "github-actions"
# A second app that posts a check run under a name `main` requires.
STRANGER = {"name": "Another App", "slug": "another-app"}
INSTANT = "2026-12-04T01:32:39Z"
# The clock every report case runs at, so the tip's age is what the case says it is.
FIXED = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def check_run(
    context,
    conclusion="success",
    status="completed",
    number=1,
    url=None,
    app=None,
    started=None,
    completed=None,
):
    """One check run as the API lists it; timestamps only when given.

    `url` names the run's page and defaults to the shape GitHub writes; `url=""` is the
    app that reported the run with no page at all, so the key is left out the way that
    payload leaves it. `app` defaults to GitHub Actions, which reports every required
    context; `app={}` is a run whose payload names no app, and another dict stands in for
    a second app reporting the same name.
    """
    run = {
        "name": context,
        "status": status,
        "conclusion": conclusion,
        "id": number,
        "app": {"name": ACTIONS_APP, "slug": ACTIONS_SLUG} if app is None else app,
    }
    if url != "":
        run["html_url"] = url or f"https://github.com/o/r/actions/runs/{number}"
    if started is not None:
        run["started_at"] = started
    if completed is not None:
        run["completed_at"] = completed
    return run


def workers(
    conclusion="failure",
    status="completed",
    number=700,
    app=None,
    started=INSTANT,
    completed=INSTANT,
):
    """The Cloudflare build this audit finds red on every commit in zero seconds."""
    return check_run(
        WORKERS,
        conclusion,
        status=status,
        number=number,
        app=app if app is not None else {"name": WORKERS_APP},
        started=started,
        completed=completed,
    )


def green(number=1):
    """Every required context, passed."""
    return [
        check_run(context, number=number + index)
        for index, context in enumerate(REQUIRED)
    ]


def with_lint(conclusion="failure", status="completed", number=99):
    """Every required context passed but `Lint`, which is set to `conclusion`."""
    runs = [run for run in green() if run["name"] != LINT]
    runs.append(check_run(LINT, conclusion, status=status, number=number))
    return runs


def recent(*runsets):
    """`(sha, runs)` per sampled commit, newest first, so a streak has a window."""
    return [(f"{index:040x}", runs) for index, runs in enumerate(runsets, start=1)]


class TheList(unittest.TestCase):
    """The checks judged are the ones the repository pins, not a copy of them."""

    def test_the_audit_judges_the_checks_the_repository_pins(self):
        self.assertEqual(tuple(check_ruleset.expected_contexts()), tuple(REQUIRED))
        self.assertEqual(8, len(REQUIRED))
        self.assertIn(LINT, REQUIRED)
        self.assertIn(check_workflows.REVIEW_CHECK, REQUIRED)
        self.assertIn("Validate (Node 20, Python 3.12)", REQUIRED)


class Judge(unittest.TestCase):
    """What one answer about the tip of `main` means."""

    def test_a_green_tip_has_no_failure(self):
        outcomes = main_health.judge(green(), REQUIRED)
        self.assertEqual([], [outcome for outcome in outcomes if outcome.state != "passed"])
        self.assertEqual(len(REQUIRED), len(outcomes))
        self.assertEqual(list(REQUIRED), [outcome.context for outcome in outcomes])

    def test_every_failure_conclusion_is_named(self):
        for conclusion in (
            "failure",
            "cancelled",
            "timed_out",
            "action_required",
            "startup_failure",
            "stale",
        ):
            with self.subTest(conclusion=conclusion):
                outcomes = main_health.judge(with_lint(conclusion), REQUIRED)
                red = [outcome for outcome in outcomes if outcome.state == "failed"]
                self.assertEqual(1, len(red), outcomes)
                self.assertEqual(LINT, red[0].context)
                self.assertEqual(conclusion, red[0].conclusion)
                self.assertIn("/runs/99", red[0].url)

    def test_a_conclusion_the_file_does_not_know_is_red(self):
        outcomes = main_health.judge(with_lint("interrupted"), REQUIRED)
        red = [outcome for outcome in outcomes if outcome.state == "failed"]
        self.assertEqual(1, len(red), outcomes)
        self.assertEqual("interrupted", red[0].conclusion)

    def test_a_completed_run_with_no_conclusion_is_red(self):
        outcomes = main_health.judge(with_lint(""), REQUIRED)
        red = [outcome for outcome in outcomes if outcome.state == "failed"]
        self.assertEqual(1, len(red), outcomes)
        self.assertEqual("no conclusion", red[0].conclusion)

    def test_the_non_blocking_conclusions_are_green(self):
        for conclusion in ("success", "neutral", "skipped"):
            with self.subTest(conclusion=conclusion):
                outcomes = main_health.judge(with_lint(conclusion), REQUIRED)
                self.assertEqual(
                    [], [outcome for outcome in outcomes if outcome.state != "passed"]
                )

    def test_an_unfinished_check_is_pending_not_red(self):
        for status in ("queued", "in_progress", "requested", "waiting"):
            with self.subTest(status=status):
                outcomes = main_health.judge(with_lint("", status=status), REQUIRED)
                pending = [outcome for outcome in outcomes if outcome.state == "pending"]
                self.assertEqual(1, len(pending), outcomes)
                self.assertEqual(status, pending[0].conclusion)
                self.assertEqual(
                    [], [outcome for outcome in outcomes if outcome.state == "failed"]
                )

    def test_a_required_context_with_no_run_is_missing_not_red(self):
        runs = [run for run in green() if run["name"] != LINT]
        outcomes = main_health.judge(runs, REQUIRED)
        missing = [outcome for outcome in outcomes if outcome.state == "missing"]
        self.assertEqual(1, len(missing), outcomes)
        self.assertEqual(LINT, missing[0].context)
        self.assertEqual([], [outcome for outcome in outcomes if outcome.state == "failed"])

    def test_the_newest_run_of_a_name_decides(self):
        replayed_green = [check_run(LINT, "failure", number=1)]
        replayed_green.append(check_run(LINT, "success", number=2))
        outcomes = main_health.judge(
            [run for run in green() if run["name"] != LINT] + replayed_green, REQUIRED
        )
        self.assertIn("passed", [outcome.state for outcome in outcomes])

        replayed_red = [check_run(LINT, "success", number=1)]
        replayed_red.append(check_run(LINT, "failure", number=2))
        outcomes = main_health.judge(
            [run for run in green() if run["name"] != LINT] + replayed_red, REQUIRED
        )
        red = [outcome for outcome in outcomes if outcome.state == "failed"]
        self.assertEqual(1, len(red), outcomes)
        self.assertEqual("failure", red[0].conclusion)

    def test_a_newer_run_from_another_app_cannot_decide_a_required_context(self):
        others = [run for run in green() if run["name"] != LINT]

        green_gate = others + [
            check_run(LINT, "success", number=4),
            check_run(LINT, "failure", number=5, app=STRANGER),
        ]
        outcomes = main_health.judge(green_gate, REQUIRED)
        self.assertEqual(
            [], [outcome for outcome in outcomes if outcome.state != "passed"]
        )
        passed = [outcome for outcome in outcomes if outcome.context == LINT]
        self.assertEqual("", passed[0].reported_by)

        red_gate = others + [
            check_run(LINT, "failure", number=4),
            check_run(LINT, "success", number=5, app=STRANGER),
        ]
        outcomes = main_health.judge(red_gate, REQUIRED)
        red = [outcome for outcome in outcomes if outcome.state == "failed"]
        self.assertEqual(1, len(red), outcomes)
        self.assertEqual("failure", red[0].conclusion)

    def test_a_required_context_reported_only_by_another_app_is_missing(self):
        runs = [run for run in green() if run["name"] != LINT]
        runs.append(check_run(LINT, "success", number=9, app=STRANGER))
        outcomes = main_health.judge(runs, REQUIRED)
        missing = [outcome for outcome in outcomes if outcome.state == "missing"]
        self.assertEqual(1, len(missing), outcomes)
        self.assertEqual(LINT, missing[0].context)
        self.assertEqual("Another App", missing[0].reported_by)
        self.assertEqual([], [outcome for outcome in outcomes if outcome.state == "failed"])

    def test_a_required_context_whose_run_names_no_app_reports_an_unnamed_app(self):
        runs = [run for run in green() if run["name"] != LINT]
        runs.append(check_run(LINT, "success", number=9, app={}))
        outcomes = main_health.judge(runs, REQUIRED)
        missing = [outcome for outcome in outcomes if outcome.state == "missing"]
        self.assertEqual(1, len(missing), outcomes)
        self.assertEqual("an unnamed app", missing[0].reported_by)

    def test_a_run_that_copies_the_actions_name_is_not_the_actions_app(self):
        runs = [run for run in green() if run["name"] != LINT]
        runs.append(
            check_run(
                LINT,
                "success",
                number=9,
                app={"name": ACTIONS_APP, "slug": "not-github-actions"},
            )
        )
        outcomes = main_health.judge(runs, REQUIRED)
        missing = [outcome for outcome in outcomes if outcome.state == "missing"]
        self.assertEqual(1, len(missing), outcomes)
        self.assertEqual(ACTIONS_APP, missing[0].reported_by)

    def test_the_app_that_reported_a_run_is_read_by_slug(self):
        pinned = check_run(LINT, app={"name": ACTIONS_APP, "slug": ACTIONS_SLUG})
        self.assertEqual(ACTIONS_SLUG, main_health.app_slug(pinned))
        self.assertEqual("", main_health.app_slug(check_run(LINT, app={})))
        self.assertEqual("", main_health.app_slug({"id": 1}))

    def test_a_check_outside_the_required_list_is_ignored(self):
        runs = green()
        runs.append(check_run("Some other check", "failure", number=500))
        outcomes = main_health.judge(runs, REQUIRED)
        self.assertEqual([], [outcome for outcome in outcomes if outcome.state != "passed"])

    def test_a_run_with_no_name_is_ignored(self):
        runs = green()
        runs.append({"id": 501, "status": "completed", "conclusion": "failure"})
        outcomes = main_health.judge(runs, REQUIRED)
        self.assertEqual([], [outcome for outcome in outcomes if outcome.state != "passed"])


class RepeatedFailures(unittest.TestCase):
    """Non-required checks red on every recent commit that reported them."""

    def test_a_check_red_on_every_recent_commit_is_named_with_its_app(self):
        window = recent(green() + [workers()], green() + [workers()])
        found = main_health.repeated_failures(window, REQUIRED)
        self.assertEqual(1, len(found), found)
        self.assertEqual(WORKERS, found[0].context)
        self.assertEqual(WORKERS_APP, found[0].app)
        self.assertEqual("failure", found[0].conclusion)
        self.assertEqual(2, found[0].commits)
        self.assertEqual(2, found[0].total)
        self.assertTrue(found[0].instant)
        self.assertIn("/runs/700", found[0].url)

    def test_a_check_that_passed_on_one_recent_commit_is_not_a_streak(self):
        window = recent(
            green() + [workers(number=700)],
            green() + [workers(number=701, conclusion="success")],
        )
        self.assertEqual([], main_health.repeated_failures(window, REQUIRED))

    def test_a_check_that_reported_on_only_one_commit_is_not_a_streak(self):
        window = recent(green(), green() + [workers()])
        self.assertEqual([], main_health.repeated_failures(window, REQUIRED))

    def test_a_check_red_on_the_commits_that_ran_it_is_named_with_the_count(self):
        window = recent(
            green() + [workers(number=700)],
            green(),
            green() + [workers(number=702)],
            green(),
            green(),
        )
        found = main_health.repeated_failures(window, REQUIRED)
        self.assertEqual(1, len(found), found)
        self.assertEqual(2, found[0].commits)
        self.assertEqual(5, found[0].total)

    def test_a_required_check_is_left_to_the_tip_judgment(self):
        window = recent(with_lint("failure"), with_lint("failure"))
        self.assertEqual([], main_health.repeated_failures(window, REQUIRED))

    def test_a_check_still_queued_on_the_newest_commit_keeps_its_streak(self):
        window = recent(
            green()
            + [
                workers(
                    number=700,
                    conclusion="",
                    status="queued",
                    started=None,
                    completed=None,
                )
            ],
            green() + [workers(number=701)],
            green() + [workers(number=702)],
        )
        found = main_health.repeated_failures(window, REQUIRED)
        self.assertEqual(1, len(found), found)
        self.assertEqual(2, found[0].commits)
        self.assertEqual(3, found[0].total)
        self.assertTrue(found[0].instant)

    def test_a_check_still_running_on_its_only_concluded_commit_is_not_a_streak(self):
        window = recent(
            green() + [workers(number=700)],
            green() + [workers(number=701, conclusion="", status="in_progress")],
        )
        self.assertEqual([], main_health.repeated_failures(window, REQUIRED))

    def test_the_newest_run_of_a_name_on_each_commit_decides(self):
        replaced = green() + [
            workers(number=700),
            workers(number=701, conclusion="success"),
        ]
        self.assertEqual(
            [], main_health.repeated_failures(recent(replaced, replaced), REQUIRED)
        )

        was_green = green() + [
            workers(number=700, conclusion="success"),
            workers(number=701),
        ]
        found = main_health.repeated_failures(recent(was_green, was_green), REQUIRED)
        self.assertEqual(1, len(found), found)

    def test_a_streak_is_not_instant_when_any_run_took_time(self):
        took_time = green() + [workers(completed="2026-12-04T01:47:00Z")]
        window = recent(green() + [workers()], took_time)
        found = main_health.repeated_failures(window, REQUIRED)
        self.assertEqual(1, len(found), found)
        self.assertFalse(found[0].instant)

    def test_a_run_with_no_timestamps_is_not_called_instant(self):
        unmeasured = green() + [
            check_run(WORKERS, "failure", number=701, app={"name": WORKERS_APP})
        ]
        found = main_health.repeated_failures(recent(unmeasured, unmeasured), REQUIRED)
        self.assertEqual(1, len(found), found)
        self.assertFalse(found[0].instant)

    def test_a_run_whose_timestamps_disagree_is_not_called_zero_second(self):
        backwards = green() + [
            workers(started="2026-12-04T01:47:00Z", completed=INSTANT)
        ]
        found = main_health.repeated_failures(recent(backwards, backwards), REQUIRED)
        self.assertEqual(1, len(found), found)
        self.assertFalse(found[0].instant)

    def test_the_app_slug_is_named_when_the_app_has_no_name(self):
        slugged = green() + [
            workers(app={"name": "", "slug": "cloudflare-workers-and-pages"})
        ]
        found = main_health.repeated_failures(recent(slugged, slugged), REQUIRED)
        self.assertEqual("cloudflare-workers-and-pages", found[0].app)

    def test_two_apps_are_listed_by_app_then_check(self):
        runs = green() + [
            workers(number=702),
            check_run(
                "Build another thing",
                "failure",
                number=703,
                app={"name": "Another App"},
                started=INSTANT,
                completed=INSTANT,
            ),
        ]
        found = main_health.repeated_failures(recent(runs, runs), REQUIRED)
        self.assertEqual(["Another App", WORKERS_APP], [item.app for item in found])


class Deadline(unittest.TestCase):
    """A streak is dated past the window, so that its notice can have a deadline."""

    def streak(self, window=2):
        runs = green() + [workers()]
        return main_health.repeated_failures(recent(*([runs] * window)), REQUIRED)

    def other(self):
        """The second Cloudflare build, red on every commit like the first."""
        return check_run(
            OTHER,
            "failure",
            number=710,
            app={"name": WORKERS_APP},
            started=INSTANT,
            completed=INSTANT,
        )

    def streaks(self, window=2):
        runs = green() + [workers(), self.other()]
        return main_health.repeated_failures(recent(*([runs] * window)), REQUIRED)

    def test_one_walk_reads_each_commit_once_for_every_streak(self):
        # The commits are the same for both reds, so the second streak costs a date rather
        # than a second pass over the same history.
        history = recent(*([green() + [workers(), self.other()]] * 2))
        older = [f"{index:040x}" for index in range(400, 404)]
        every = green() + [workers(), self.other()]
        reads = []

        def read_runs(_repo, sha, _token=None, _until=None):
            reads.append(sha)
            return every

        dated = main_health.dated(
            self.streaks(),
            history,
            older,
            read_runs,
            {sha: FIXED - timedelta(days=3) for sha in older},
            "o/r",
            None,
        )
        self.assertEqual(2, len(dated), dated)
        self.assertEqual(older, reads)
        self.assertEqual([6, 6], [item.depth for item in dated])
        self.assertEqual([FIXED - timedelta(days=3)] * 2, [item.since for item in dated])

    def test_a_streak_that_ends_earlier_leaves_the_other_walking(self):
        history = recent(
            green() + [workers(), self.other()],
            green() + [workers(), self.other()],
        )
        older = ["c" * 40, "d" * 40]
        runs = {
            older[0]: green() + [workers(), self.other()],
            older[1]: green() + [workers()],
        }
        dates = {
            older[0]: FIXED - timedelta(days=2),
            older[1]: FIXED - timedelta(days=3),
        }
        dated = main_health.dated(
            self.streaks(),
            history,
            older,
            lambda _repo, sha, _token=None, _until=None: runs[sha],
            dates,
            "o/r",
            None,
        )
        by_check = {item.context: item for item in dated}
        # The commit that stopped running one of them ends that streak where it is and does
        # not end the other: both are judged from the same read of each commit.
        self.assertEqual(4, by_check[WORKERS].depth)
        self.assertEqual(FIXED - timedelta(days=3), by_check[WORKERS].since)
        self.assertEqual(3, by_check[OTHER].depth)
        self.assertEqual(FIXED - timedelta(days=2), by_check[OTHER].since)

    def test_a_failed_read_in_the_walk_keeps_the_notice_and_warns(self):
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40, "d" * 40]
        dates = {sha: FIXED - timedelta(days=3) for sha in older}

        def read_runs(_repo, sha, _token=None, _until=None):
            if sha == older[1]:
                raise main_health.ReadError("HTTP 502 reading the check runs")
            return green() + [workers()]

        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            dated = main_health.dated(
                self.streak(), history, older, read_runs, dates, "o/r", None
            )
        # The commit before the failed read was walked, so the notice keeps that date
        # rather than the audit failing over a date it could not finish.
        self.assertEqual(3, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=3), dated[0].since)
        self.assertIn("could not read", err.getvalue())
        self.assertIn("HTTP 502", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        # A failed read has not dated a streak past the deadline either, so the line the
        # workflow reads is printed here too: without it the run's silence would close the
        # deadline issue over a streak nobody dated.
        self.assertIn("walk: incomplete", out.getvalue())
        self.assertIn("before a read failed", out.getvalue())
        self.assertNotIn("budget", out.getvalue())

    def test_a_failed_page_read_in_the_walk_keeps_the_notice(self):
        history = recent(green() + [workers()], green() + [workers()])
        err = io.StringIO()

        def more(_page):
            raise main_health.ReadError("HTTP 503 reading the commits")

        out = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            dated = main_health.dated(
                self.streak(),
                history,
                [],
                lambda *_a, **_k: green() + [workers()],
                {history[-1][0]: FIXED - timedelta(days=2)},
                "o/r",
                None,
                more=more,
            )
        self.assertEqual(2, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)
        self.assertIn("could not read the next page", err.getvalue())
        # The next page was never read, so the walk cannot say the streak is younger than
        # the deadline: the workflow reads this line and leaves the issue open.
        self.assertIn("walk: incomplete", out.getvalue())
        self.assertIn("before a read failed", out.getvalue())

    def test_the_walk_stops_at_a_commit_that_ran_it_green(self):
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40, "d" * 40]
        runs = {
            "c" * 40: green() + [workers(number=701)],
            "d" * 40: green() + [workers(number=702, conclusion="success")],
        }
        dates = {"c" * 40: FIXED - timedelta(days=3)}
        dated = main_health.dated(
            self.streak(),
            history,
            older,
            lambda _repo, sha, _token=None, _until=None: runs[sha],
            dates,
            "o/r",
            None,
        )
        self.assertEqual(1, len(dated), dated)
        # Two commits in the window and one older one, and the green commit ends it: the
        # green commit's own date is not the streak's, and the walk must not reach it.
        self.assertEqual(3, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=3), dated[0].since)

    def test_the_walk_stops_at_a_commit_that_did_not_report_it(self):
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40]
        dated = main_health.dated(
            self.streak(),
            history,
            older,
            lambda _repo, _sha, _token=None, _until=None: green(),
            {history[-1][0]: FIXED - timedelta(days=2)},
            "o/r",
            None,
        )
        # The commit ran the required checks and not this one, so it is where the streak may
        # have begun: the window's oldest commit is what the streak is dated from.
        self.assertEqual(2, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)

    def test_the_walk_passes_a_commit_that_ran_no_check_at_all(self):
        # A push GitHub started no run for leaves a commit with no check on it. That is
        # silence, not a green verdict, so the streak walks past it and is dated from the
        # older commit that did run the check red.
        history = recent(green() + [workers()], green() + [workers()])
        silent, red_commit = "c" * 40, "d" * 40
        runs = {silent: [], red_commit: green() + [workers(number=701)]}
        dates = {sha: FIXED - timedelta(days=2) for sha, _runs in history}
        dates[silent] = FIXED - timedelta(days=3)
        dates[red_commit] = FIXED - timedelta(days=4)
        dated = main_health.dated(
            self.streak(),
            history,
            [silent, red_commit],
            lambda _repo, sha, _token=None, _until=None: runs[sha],
            dates,
            "o/r",
            None,
        )
        self.assertEqual(1, len(dated), dated)
        # Both window commits, the silent one and the red one behind it were read.
        self.assertEqual(4, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=4), dated[0].since)

    def test_a_commit_that_ran_no_check_is_never_the_date_of_a_streak(self):
        # The listing ends at the silent commit, so no red commit sits behind it to date
        # the streak: the date stays the window's oldest one, never the silent commit's.
        history = recent(green() + [workers()], green() + [workers()])
        silent = "c" * 40
        dates = {sha: FIXED - timedelta(days=2) for sha, _runs in history}
        dates[silent] = FIXED - timedelta(days=4)
        dated = main_health.dated(
            self.streak(),
            history,
            [silent],
            lambda _repo, _sha, _token=None, _until=None: [],
            dates,
            "o/r",
            None,
        )
        self.assertEqual(3, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)

    def test_the_walk_stops_where_a_commit_ran_other_checks_without_it(self):
        # The pair of the test above: checks did run on this commit, and this one did not,
        # so the streak may have begun there and the walk ends on it.
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40, "d" * 40]
        runs = {"c" * 40: green(), "d" * 40: green() + [workers(number=701)]}
        dates = {sha: FIXED - timedelta(days=2) for sha, _runs in history}
        dates.update({sha: FIXED - timedelta(days=4) for sha in older})
        dated = main_health.dated(
            self.streak(),
            history,
            older,
            lambda _repo, sha, _token=None, _until=None: runs[sha],
            dates,
            "o/r",
            None,
        )
        # The commit that ran the required checks and not this one ends it, and the older
        # red commit behind it is never read.
        self.assertEqual(2, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)

    def test_the_walk_starts_at_the_oldest_commit_that_concluded_red(self):
        # The oldest commit in the window is still queued: it reported the check, so the
        # walk used to start there and date the streak from a run that concluded nothing.
        # The oldest commit that did conclude red is what the date comes from, and a
        # queued run before the window does not move it either.
        queued = green() + [
            workers(
                number=700,
                conclusion="",
                status="queued",
                started=None,
                completed=None,
            )
        ]
        happened = green() + [workers(number=701)]
        history = recent(happened, happened, queued)
        repeated = main_health.repeated_failures(history, REQUIRED)
        self.assertEqual(1, len(repeated), repeated)
        self.assertEqual(2, repeated[0].commits)
        older = ["c" * 40]
        dates = {
            history[1][0]: FIXED - timedelta(days=2),
            history[2][0]: FIXED - timedelta(days=5),
            older[0]: FIXED - timedelta(days=6),
        }
        dated = main_health.dated(
            repeated,
            history,
            older,
            lambda _repo, _sha, _token=None, _until=None: queued,
            dates,
            "o/r",
            None,
        )
        self.assertEqual(1, len(dated), dated)
        # Two commits concluded red in the window, and the queued commit before it is not
        # one the streak reached, so its older date is not the streak's.
        self.assertEqual(2, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)

    def test_a_queued_commit_before_the_window_does_not_end_the_walk(self):
        # The window keeps a streak across a commit whose run is still queued, so the walk
        # past it does the same: that commit dates nothing and ends nothing, and the older
        # commit that did conclude red is what the streak is dated from.
        history = recent(green() + [workers()], green() + [workers()])
        queued = green() + [
            workers(
                number=700,
                conclusion="",
                status="queued",
                started=None,
                completed=None,
            )
        ]
        older = ["c" * 40, "d" * 40]
        runs = {older[0]: queued, older[1]: green() + [workers(number=702)]}
        dates = {
            older[0]: FIXED - timedelta(days=4),
            older[1]: FIXED - timedelta(days=5),
        }
        dated = main_health.dated(
            self.streak(),
            history,
            older,
            lambda _repo, sha, _token=None, _until=None: runs[sha],
            dates,
            "o/r",
            None,
        )
        self.assertEqual(1, len(dated), dated)
        self.assertEqual(3, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=5), dated[0].since)

    def test_the_walk_is_bounded_by_the_walk_limit(self):
        # The bound is the walk's own: a check red since the repository began must not cost
        # a read per commit that has ever landed.
        history = recent(green() + [workers()], green() + [workers()])
        older = [
            f"{index:040x}"
            for index in range(100, 100 + main_health.WALK_LIMIT + 40)
        ]
        runs = green() + [workers()]
        dated = main_health.dated(
            self.streak(),
            history,
            older,
            lambda _repo, _sha, _token=None, _until=None: runs,
            {sha: FIXED - timedelta(minutes=1) for sha in older},
            "o/r",
            None,
        )
        self.assertEqual(main_health.WALK_LIMIT, dated[0].depth)

    def test_the_walk_follows_the_listing_onto_the_next_page(self):
        # A page of commits is all a busy repository needs to outrun, so a streak older
        # than the page has to be dated from the page after it: stopping at the newest
        # commit the first listing carried is what dated a four-day streak as a few hours
        # old and kept the escalation from ever firing.
        history = recent(green() + [workers()], green() + [workers()])
        page_two = [f"{index:040x}" for index in range(200, 203)]
        dates = {sha: FIXED - timedelta(hours=2) for sha in page_two}
        runs = green() + [workers()]
        pages = []

        def more(page):
            pages.append(page)
            return [] if page > 2 else [(sha, dates[sha]) for sha in page_two]

        dated = main_health.dated(
            self.streak(),
            history,
            [],
            lambda _repo, _sha, _token=None, _until=None: runs,
            {},
            "o/r",
            None,
            more=more,
        )
        self.assertEqual(2, len(history))
        self.assertEqual(5, dated[0].depth)
        self.assertEqual(FIXED - timedelta(hours=2), dated[0].since)
        # The page after the second one is asked for and ends the walk, so a branch that
        # runs out is a stop rather than a read loop.
        self.assertEqual([2, 3], pages)

    def test_the_walk_dates_the_streak_from_an_old_date_that_landed_late(self):
        # A commit's date is when it was written, not when it landed: a branch commit
        # written a week before its merge carries that date, so a walk that stopped at the
        # first old date would date a young streak as an old one.
        history = recent(green() + [workers()], green() + [workers()])
        older = [f"{index:040x}" for index in range(300, 305)]
        dates = {sha: FIXED - timedelta(minutes=30) for sha in older}
        dates[older[0]] = FIXED - timedelta(days=10)
        dates[older[1]] = FIXED - timedelta(days=9)
        dated = main_health.dated(
            self.streak(),
            history,
            older,
            lambda _repo, _sha, _token=None, _until=None: green() + [workers()],
            dates,
            "o/r",
            None,
        )
        # Every older commit ran it red, so the window's boundary is not the date: the
        # walk reaches the last one it was handed.
        self.assertEqual(7, dated[0].depth)
        self.assertEqual(FIXED - timedelta(minutes=30), dated[0].since)

    def test_the_walk_stops_when_its_budget_has_run_out(self):
        # The job gives the audit ten minutes. A walk with no clock of its own could spend
        # them on reads that succeed, and the runner would cancel the job before the audit
        # printed the tip it had already judged.
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40, "d" * 40]
        reads = []
        out, err = io.StringIO(), io.StringIO()

        def read_runs(_repo, sha, _token=None, _until=None):
            reads.append(sha)
            return green() + [workers()]

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            dated = main_health.dated(
                self.streak(),
                history,
                older,
                read_runs,
                {sha: FIXED - timedelta(days=2) for sha, _runs in history},
                "o/r",
                None,
                budget=0,
            )
        # No read starts once the budget is spent: nothing was walked, so the notice keeps
        # the date of the oldest window commit it already had.
        self.assertEqual([], reads)
        self.assertIn("0 commit(s)", err.getvalue())
        self.assertIn("0-second budget", err.getvalue())
        self.assertEqual(2, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)
        # The line the workflow reads before it closes the deadline issue: nothing was
        # dated past the deadline here, so this run's silence is not a clear.
        self.assertEqual(
            ["walk: incomplete"],
            [
                line.split(" (")[0]
                for line in out.getvalue().splitlines()
                if line.startswith("walk: ")
            ],
        )

    def test_the_budget_is_checked_before_each_commit(self):
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40, "d" * 40, "e" * 40]
        # One read's worst case plus 175 seconds: the walk may start a read until 175 have
        # gone, because the read it starts then can still finish inside the budget.
        budget = main_health.read_seconds() + 175
        ticks = iter(range(0, 1000, 100))

        def clock():
            return FIXED + timedelta(seconds=next(ticks))

        reads = []
        out, err = io.StringIO(), io.StringIO()

        def read_runs(_repo, sha, _token=None, _until=None):
            reads.append(sha)
            return green() + [workers()]

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            dated = main_health.dated(
                self.streak(),
                history,
                older,
                read_runs,
                {
                    sha: FIXED
                    for sha in older + [sha for sha, _runs in history]
                },
                "o/r",
                None,
                budget=budget,
                clock=clock,
            )
        # The clock reads 100 seconds at the first check and 200 at the second, so one
        # commit is read inside the 175 seconds and the walk stops before the next.
        self.assertEqual([older[0]], reads)
        self.assertEqual(3, dated[0].depth)
        self.assertIn("1 commit(s)", err.getvalue())
        self.assertIn(f"{budget:g}-second budget", err.getvalue())

    def test_the_walk_keeps_room_for_one_retried_read(self):
        # A read's retries are not inside the walk's clock: it is read before a read, not
        # during one. So the budget has to keep one read's worst case in hand at the end,
        # or a read begun just inside it can run past the job's ten minutes.
        module = main_health.support()
        worst = module.ATTEMPTS * main_health.TIMEOUT + sum(
            module.RETRY_DELAY * 2 ** attempt for attempt in range(module.ATTEMPTS - 1)
        )
        self.assertEqual(worst, main_health.read_seconds())
        history = recent(green() + [workers()], green() + [workers()])
        # The second reading is exactly the budget less one read, so no read starts: the
        # last one it could start would have had a read's worth of time to finish in.
        ticks = iter([0, main_health.WALK_SECONDS - worst])
        reads = []
        out, err = io.StringIO(), io.StringIO()

        def clock():
            return FIXED + timedelta(seconds=next(ticks))

        def read_runs(_repo, sha, _token=None, _until=None):
            reads.append(sha)
            return green() + [workers()]

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            dated = main_health.dated(
                self.streak(),
                history,
                ["c" * 40],
                read_runs,
                {sha: FIXED for sha, _runs in history},
                "o/r",
                None,
                clock=clock,
            )
        self.assertEqual([], reads)
        self.assertIn("0 commit(s)", err.getvalue())
        self.assertIn("one retried read", err.getvalue())
        self.assertEqual(2, dated[0].depth)

    def test_a_paged_check_read_cut_by_the_budget_keeps_the_dates(self):
        # The clock is read before a read rather than during one, and a commit's runs can
        # take up to `MAX_PAGES` pages: without a check before each page, one slow page
        # leaves the pages behind it to spend the job's ten minutes. The walk must stop
        # there with the dates it reached, and say so, so the workflow cannot read the
        # run's silence as a streak that cleared.
        history = recent(green() + [workers()], green() + [workers()])
        older = ["c" * 40, "d" * 40]
        dates = {sha: FIXED - timedelta(days=2) for sha in older}
        filler = [
            check_run(f"Another app check {index}", number=1000 + index, app=STRANGER)
            for index in range(main_health.PAGE_SIZE)
        ]
        asked = []
        moment = [FIXED]

        def api(_repo, path, _token=None):
            asked.append(path)
            if path.startswith(f"/commits/{older[1]}/") and path.endswith("page=1"):
                # A full page of runs this walk ignores, so the read has to page for its
                # answer, and the budget is spent by the time it would ask for one.
                moment[0] = FIXED + timedelta(seconds=main_health.WALK_SECONDS)
                return {"check_runs": filler}
            return {"check_runs": green() + [workers()]}

        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(main_health, "api", api), mock.patch.object(
            main_health, "now", lambda: moment[0]
        ):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                dated = main_health.dated(
                    self.streak(),
                    history,
                    older,
                    main_health.check_runs_on,
                    dates,
                    "o/r",
                    None,
                    clock=lambda: FIXED,
                )
        # The commit before the cut was walked, so its date is the streak's; the cut read
        # never skips to its second page, and its commit is not counted as walked.
        self.assertEqual(3, dated[0].depth)
        self.assertEqual(FIXED - timedelta(days=2), dated[0].since)
        self.assertEqual(2, len(asked), asked)
        self.assertFalse([path for path in asked if path.endswith("page=2")], asked)
        self.assertIn("1 commit(s)", err.getvalue())
        self.assertIn("budget ran out", err.getvalue())
        self.assertIn("walk: incomplete", out.getvalue())

    def test_a_walk_that_finishes_prints_no_walk_line(self):
        # The workflow closes the deadline issue on a run that printed none, so a walk that
        # finished must print none: its silence there is the clear.
        history = recent(green() + [workers()], green() + [workers()])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main_health.dated(
                self.streak(),
                history,
                [],
                lambda *_a, **_k: green() + [workers()],
                {sha: FIXED for sha, _runs in history},
                "o/r",
                None,
            )
        self.assertNotIn("walk:", out.getvalue())

    def test_a_streak_that_cannot_be_dated_keeps_its_notice_and_warns(self):
        # A listing that carries no date for the commit the walk reached: the notice is
        # left as it was and the warning names it, rather than the audit failing over a
        # notice.
        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            dated = main_health.dated(
                self.streak(),
                recent(green() + [workers()], green() + [workers()]),
                [],
                lambda *_a, **_k: green() + [workers()],
                {},
                "o/r",
                None,
            )
        self.assertIsNone(dated[0].since)
        self.assertIn("could not date the streak", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())
        # The notice has no date, so it can never escalate, and a run that printed nothing
        # here would read as a clear to the step that closes the deadline issue. The line
        # is the one a stopped walk prints, and it is printed once.
        self.assertEqual(
            ["walk: incomplete"],
            [
                line.split(" (")[0]
                for line in out.getvalue().splitlines()
                if line.startswith("walk: ")
            ],
        )
        self.assertIn("no date", out.getvalue())


class Report(unittest.TestCase):
    """What a run says, and the status it exits with."""

    def invoke(self, argv=None, summary=None):
        """`main()` with its output captured and `$GITHUB_STEP_SUMMARY` held still.

        The variable is set to `summary`, an empty name when the case wants none, for
        the length of the call: a runner that exports its own summary file would
        otherwise be appended to by every report case, and which file a case wrote to
        would depend on where the suite runs rather than on the case.
        """
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(
            main_health.os.environ, {main_health.STEP_SUMMARY: summary or ""}
        ):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = main_health.main(argv)
        return status, out.getvalue(), err.getvalue()

    def audit_with(
        self,
        runs=None,
        tip="a" * 40,
        failure=None,
        age_minutes=1,
        history=None,
        runs_for=None,
        since_days=0,
        dates=None,
        undated=False,
    ):
        """`main()` over a faked clock and read: the tip, then the check runs on it.

        `history` replaces the sampled commits and `runs_for` the runs of one of them, for
        the cases where a commit past the window answers differently from the tip;
        `since_days` dates every commit that many days before the clock, `dates` names one
        commit's date on its own, and `undated` is a listing that carries none.
        """
        def read_tip(_repo, _token=None):
            if failure is not None:
                raise main_health.ReadError(failure)
            landed = FIXED - timedelta(minutes=age_minutes)
            return main_health.Tip(tip, landed)

        def read_runs(_repo, sha, _token=None, _until=None):
            if runs_for is not None:
                return runs_for(sha)
            return green() if runs is None else runs

        def read_history(_repo, _token=None, page=1, at=None):
            # The tip first, then older commits, so the window is what the case says it is
            # without a second network reader. Every case hands one page, so a second asks
            # past the end, as the API does for a history shorter than one page.
            if page > 1:
                return []
            commits = history if history is not None else [tip] + [
                f"{index:040x}" for index in range(2, main_health.HISTORY + 1)
            ]
            # The date comes with the listing, as it does live, and `undated` is that
            # listing answering with none for every commit.
            return [
                (
                    sha,
                    None
                    if undated
                    else (dates or {}).get(sha, FIXED - timedelta(days=since_days)),
                )
                for sha in commits
            ]

        return mock.patch.multiple(
            main_health,
            tip_of=read_tip,
            check_runs_on=read_runs,
            recent_commits=read_history,
            now=lambda: FIXED,
        )

    def test_a_green_tip_exits_zero_and_shows_every_check(self):
        with self.audit_with():
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertEqual(
            len(REQUIRED),
            sum(
                1
                for line in out.splitlines()
                if line.startswith("ok ") and ": success" in line
            ),
        )
        self.assertIn("none concluded in a failure state", out)
        self.assertIn("8 passed, 0 red", out)
        # What the closer reads: every context was judged, so its stronger sentence is true.
        self.assertIn("state: complete", out)
        self.assertEqual("", err)

    def test_a_red_tip_exits_one_and_names_the_check_and_its_run(self):
        with self.audit_with(with_lint("failure")):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn(f"FAIL: {LINT} concluded failure on the tip of `main`", err)
        self.assertIn("/runs/99", err)
        self.assertIn("1 required check(s)", err)
        self.assertIn("1 red", err)

    def test_a_pending_check_within_the_grace_does_not_fail(self):
        with self.audit_with(with_lint("", status="in_progress"), age_minutes=29):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn(f"pending {LINT}: in_progress", out)
        self.assertIn("1 pending", out)
        # A run that passed inside the grace judged less than every check, and the closer
        # has to say so rather than claim every required check passed.
        self.assertIn("state: partial", out)
        self.assertEqual("", err)

    def test_a_missing_check_within_the_grace_does_not_fail(self):
        with self.audit_with(
            [run for run in green() if run["name"] != LINT], age_minutes=2
        ):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn(f"missing {LINT}: no check run", out)
        self.assertIn("1 missing", out)
        self.assertIn("state: partial", out)
        self.assertEqual("", err)

    def test_a_red_check_fails_before_the_grace_is_over(self):
        with self.audit_with(with_lint("failure"), age_minutes=1):
            status, _out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn(f"FAIL: {LINT} concluded failure", err)

    def test_a_context_with_no_run_past_the_grace_fails(self):
        with self.audit_with(
            [run for run in green() if run["name"] != LINT], age_minutes=31
        ):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn(
            f"FAIL: {LINT} has no check run from `{ACTIONS_SLUG}` on the tip of `main`", err
        )
        self.assertNotIn("came from", err)
        self.assertIn("31 minutes after it landed", err)
        self.assertIn("0 concluded in a failure state, 1 did not report", err)
        self.assertIn("1 missing", err)
        self.assertNotIn(f"missing {LINT}", out)

    def test_a_context_reported_only_by_another_app_names_it_past_the_grace(self):
        runs = [run for run in green() if run["name"] != LINT]
        runs.append(check_run(LINT, "success", number=9, app=STRANGER))
        with self.audit_with(runs, age_minutes=31):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn(
            f"FAIL: {LINT} has no check run from `{ACTIONS_SLUG}` on the tip of `main`", err
        )
        self.assertIn(f"came from Another App, not from `{ACTIONS_SLUG}`", err)
        self.assertNotIn(f"missing {LINT}", out)

    def test_a_context_reported_only_by_another_app_names_it_inside_the_grace(self):
        runs = [run for run in green() if run["name"] != LINT]
        runs.append(check_run(LINT, "success", number=9, app=STRANGER))
        with self.audit_with(runs, age_minutes=2):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn(f"missing {LINT}: no check run from `{ACTIONS_SLUG}`", out)
        self.assertIn("came from Another App, which does not count", out)
        self.assertIn("state: partial", out)

    def test_a_tip_stamped_in_the_future_does_not_tolerate_a_run_that_never_came(self):
        # A committer date ahead of the clock makes the age negative, and an unclamped
        # age reads "landed no time ago" for as long as the clock disagrees: a required
        # context that never reported would never be overdue, so the audit would pass a
        # gate it had not judged.
        with self.audit_with(
            [run for run in green() if run["name"] != LINT], age_minutes=-90
        ):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn("is stamped 90 minutes in the future", err)
        self.assertIn(f"missing {LINT}: no check run", out)

    def test_a_future_stamp_does_not_fail_a_tip_that_reported_everywhere(self):
        with self.audit_with(green(), age_minutes=-90):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn("state: complete", out)

    def test_a_check_still_queued_past_the_grace_fails(self):
        with self.audit_with(with_lint("", status="queued"), age_minutes=45):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn(f"FAIL: {LINT} was still queued 45 minutes after", err)
        self.assertIn("/runs/99", err)
        self.assertIn("1 pending", err)
        self.assertNotIn(f"pending {LINT}", out)

    def test_the_grace_ends_at_the_bound(self):
        for age, expected in ((30, 0), (30.5, 1)):
            with self.subTest(age=age):
                with self.audit_with(with_lint("", status="queued"), age_minutes=age):
                    status, _out, _err = self.invoke(["--repo", "o/r"])
                self.assertEqual(expected, status)

    def test_the_grace_can_be_set_on_the_command_line(self):
        with self.audit_with(with_lint("", status="queued"), age_minutes=10):
            status, _out, err = self.invoke(["--repo", "o/r", "--grace-minutes", "5"])
        self.assertEqual(1, status)
        self.assertIn("was still queued 10 minutes after", err)

        with self.audit_with(with_lint("", status="queued"), age_minutes=31):
            status, out, _err = self.invoke(["--repo", "o/r", "--grace-minutes", "60"])
        self.assertEqual(0, status)
        self.assertIn("1 pending", out)

    def test_a_read_that_fails_exits_one_with_the_reason(self):
        with self.audit_with(failure="HTTP 503 reading https://api.github.com: no answer"):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn("FAIL: HTTP 503 reading", err)
        self.assertNotIn("ok ", out)

    def test_the_walk_budget_is_what_the_audit_has_left(self):
        # The budget is measured from the audit's own start, so the reads before the walk
        # are inside it rather than on top of it.
        seen = {}

        def dated(items, *args, **kwargs):
            seen.update(kwargs)
            return items

        with self.audit_with(runs=green() + [workers()]):
            with mock.patch.object(main_health, "dated", dated):
                status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        # The clock is held still, so nothing of the budget has been spent yet.
        self.assertEqual(main_health.WALK_SECONDS, seen["budget"])

    def test_a_streak_is_reported_without_failing(self):
        with self.audit_with(green() + [workers()]):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn(
            f"notice {WORKERS}: {WORKERS_APP} concluded failure on all 5 of the last 5", out
        )
        self.assertIn("zero-second duration", out)
        self.assertIn("cannot block a merge", out)
        self.assertIn("/runs/700", out)
        self.assertIn("1 non-required check(s) red on every recent commit", out)
        self.assertIn("none concluded in a failure state", out)
        self.assertEqual("", err)

    def test_a_green_run_puts_the_streak_notices_in_the_step_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(green() + [workers()]):
                status, out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(0, status, err)
        self.assertIn("## Non-required checks red on every recent commit", body)
        self.assertIn(
            "<code>Workers Builds&#58; cloudflare-network-diagnostic-tool-v1-0</code>",
            body,
        )
        self.assertIn(WORKERS_APP, body)
        self.assertIn("| 5 of 5 |", body)
        self.assertIn("/runs/700", body)
        self.assertIn("1 non-required check(s) red on every recent commit", out)
        # Nothing failed, so there are no findings to carry as well.
        self.assertNotIn("## Main health", body)

    def test_a_green_run_without_streaks_writes_no_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with():
                status, _out, _err = self.invoke(["--repo", "o/r"], summary=str(path))
        self.assertEqual(0, status)
        self.assertFalse(path.exists())

    def test_a_red_tip_puts_its_findings_in_the_step_summary(self):
        # The run an issue is filed about is the one whose page should say why, and the
        # streak notices that were the only thing written before belong beside them.
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(with_lint("failure") + [workers()]):
                status, _out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(1, status, err)
        self.assertIn("## Main health: findings", body)
        self.assertIn("concluded failure on the tip of", body)
        self.assertIn("/runs/99", body)
        self.assertIn("7 passed, 1 red", body)
        self.assertIn("1 non-required check(s) red on every recent commit", body)
        self.assertIn("## Non-required checks red on every recent commit", body)
        # One verdict, one block: both sections were written by the same call.
        self.assertEqual(1, body.count("## Main health: findings"))

    def test_a_context_reported_only_by_another_app_names_it_in_the_step_summary(self):
        # The page an issue links to is where a reader arrives, so the app whose run was
        # refused has to be on it rather than only in a log nobody opened.
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            runs = [run for run in green() if run["name"] != LINT]
            runs.append(check_run(LINT, "success", number=9, app=STRANGER))
            with self.audit_with(runs, age_minutes=31):
                status, _out, _err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(1, status)
        self.assertIn("## Main health: findings", body)
        self.assertIn("no check run from", body)
        self.assertIn(ACTIONS_SLUG, body)
        self.assertIn("came from Another App", body)

    def test_a_read_that_fails_still_writes_the_step_summary(self):
        # The run that judged nothing is the one with no log line a reader would look
        # for, so its page has to carry the reason.
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(
                failure="HTTP 503 reading https://api.github.com: no answer"
            ):
                status, _out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(1, status)
        self.assertIn("## Main health: findings", body)
        self.assertIn("HTTP 503 reading", body)
        # Nothing was judged, so no counts are claimed.
        self.assertNotIn("Totals:", body)

    def test_a_future_stamped_tip_puts_its_finding_in_the_step_summary(self):
        # This finding is decided after the outcomes are printed, beside the other two
        # returns; it goes in the same block rather than being left to the log.
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            runs = [run for run in green() if run["name"] != LINT]
            with self.audit_with(runs, age_minutes=-90):
                status, _out, _err = self.invoke(
                    ["--repo", "o/r"], summary=str(path)
                )
            body = path.read_text(encoding="utf-8")
        self.assertEqual(1, status)
        self.assertIn("stamped 90 minutes in the future", body)
        self.assertIn("Totals: 7 passed, 0 red, 0 pending, 1 missing", body)

    def test_a_step_summary_that_cannot_be_written_does_not_fail_the_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = pathlib.Path(folder) / "no-such-dir" / "summary.md"
            with self.audit_with(green() + [workers()]):
                status, out, err = self.invoke(["--repo", "o/r"], summary=str(missing))
        self.assertEqual(0, status, err)
        self.assertIn("warning: could not write the step summary", err)
        self.assertNotIn("FAIL", err)
        self.assertIn(WORKERS, out)

    def test_a_summary_cell_escapes_the_markdown_a_cell_reads(self):
        self.assertEqual("a &#124; b", main_health.cell("a | b"))
        self.assertEqual("build &amp; test", main_health.cell("build & test"))
        self.assertEqual("&lt;b&gt;x&lt;/b&gt;", main_health.cell("<b>x</b>"))
        self.assertEqual("a b c d", main_health.cell("a\nb\r\nc\t d"))
        self.assertEqual("a &#96;b&#96; c", main_health.cell("a `b` c"))
        self.assertEqual("&amp;&#96;", main_health.cell("&`"))
        # A code span does not stop GitHub reading inline Markdown inside it, so the
        # characters that start a link, emphasis, strikethrough or escape are entities.
        self.assertEqual(
            "&#91;x&#93;(y) &#126;&#126; &#42;e&#42; &#95;i&#95;",
            main_health.cell("[x](y) ~~ *e* _i_"),
        )
        self.assertEqual("a&#92;b", main_health.cell("a\\b"))
        # A bare URL autolinks, so the colon that makes one an entity too.
        self.assertEqual("https&#58;//example", main_health.cell("https://example"))

    def test_a_hostile_check_name_cannot_break_the_summary_table(self):
        hostile = "Build | <b>x</b>\n| --- | --- |"
        runs = green() + [
            check_run(
                hostile,
                "failure",
                number=704,
                app={"name": "Hostile App"},
                started=INSTANT,
                completed=INSTANT,
            )
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(runs):
                status, _out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(0, status, err)
        # The row is one line and nothing the name supplies is live HTML or a new column.
        self.assertIn(
            "<code>Build &#124; &lt;b&gt;x&lt;/b&gt; &#124; --- &#124; --- &#124;</code>",
            body,
        )
        self.assertNotIn("<b>", body)
        self.assertEqual(1, len([line for line in body.splitlines() if hostile[0] in line and "&#124;" in line]))

    def test_a_check_name_with_a_backtick_pair_cannot_open_a_code_span(self):
        # A raw backtick inside <code>…</code> opens a second span, and GitHub then reads
        # the name's own backticks as markup and drops both characters.
        hostile = "Build `x` & <b>y</b>"
        runs = green() + [
            check_run(
                hostile,
                "failure",
                number=705,
                app={"name": "Tick App"},
                started=INSTANT,
                completed=INSTANT,
            )
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(runs):
                status, _out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(0, status, err)
        self.assertIn("<code>Build &#96;x&#96; &amp; &lt;b&gt;y&lt;/b&gt;</code>", body)
        # No raw backtick from the name survives to open a span of its own.
        self.assertNotIn("`x`", body)
        # The check name and the app name, one code span each and neither nested.
        self.assertEqual(2, body.count("<code>"))

    def test_a_hostile_app_name_cannot_render_markdown_in_the_summary(self):
        # The App column is text a third-party integration chooses, and unlike the check
        # name it was not wrapped in a code span at all. A code span alone would not be
        # enough either: GitHub reads a link and a strike-through inside one.
        app_name = "[click](https://evil.example) ~~gone~~ https://also.example"
        runs = green() + [workers(app={"name": app_name})]
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(runs):
                status, _out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(0, status, err)
        self.assertIn(
            "<code>&#91;click&#93;(https&#58;//evil.example) "
            "&#126;&#126;gone&#126;&#126; https&#58;//also.example</code>",
            body,
        )
        self.assertNotIn("[click]", body)
        self.assertNotIn("~~", body)
        # The only link left in the summary is the run link the summary writes itself.
        self.assertEqual(1, body.count("](https://github.com/"))

    def test_a_run_without_a_page_is_named_in_words_not_a_dead_link(self):
        # An app can report a check run without a page for it. A link built from the
        # empty string is `[build]()`, which GitHub renders as the bare word "build"
        # pointing nowhere, so the Run cell has to say there is no page instead.
        pageless = check_run(
            WORKERS,
            "failure",
            number=706,
            url="",
            app={"name": "Quiet App"},
            started=INSTANT,
            completed=INSTANT,
        )
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(green() + [pageless]):
                status, out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(0, status, err)
        self.assertIn("| no run link |", body)
        self.assertNotIn("[build](", body)
        # The rest of the row is still there, escaped the way every cell is.
        self.assertIn("<code>Workers Builds&#58; cloudflare-network-diagnostic-tool-v1-0</code>", body)
        self.assertIn("<code>Quiet App</code>", body)
        self.assertIn("| failure (zero-second) |", body)
        # The log still names the check it could not link.
        self.assertIn(f"notice {WORKERS}", out)
        self.assertEqual(0, body.count("]("))

    def test_a_required_red_still_fails_beside_a_streak(self):
        runs = [run for run in green() if run["name"] != LINT]
        runs += [check_run(LINT, "failure", number=99), workers()]
        with self.audit_with(runs):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(1, status)
        self.assertIn(f"FAIL: {LINT}", err)
        self.assertIn(WORKERS, out)
        self.assertIn("1 non-required check(s) red on every recent commit", err)

    def test_a_streak_under_the_deadline_names_the_day_it_escalates(self):
        with self.audit_with(green() + [workers()], since_days=1):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn(f"notice {WORKERS}", out)
        self.assertIn("reaches the 7-day deadline on", out)
        self.assertNotIn("escalate:", out)
        self.assertNotIn("past the escalation deadline", out)

    def test_a_streak_past_the_deadline_escalates_instead_of_noticing(self):
        with self.audit_with(green() + [workers()], since_days=9):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        escalated = [line for line in out.splitlines() if line.startswith("escalate: ")]
        self.assertEqual(1, len(escalated), out)
        self.assertIn(WORKERS, escalated[0])
        self.assertIn(WORKERS_APP, escalated[0])
        self.assertIn("for at least 9 day(s)", escalated[0])
        self.assertIn("7-day deadline", escalated[0])
        self.assertIn("files one issue", escalated[0])
        self.assertIn("/runs/700", escalated[0])
        # One line, not the notice, and still not a failure: nothing that gates a merge is
        # wrong, so the tip is green and the closer's stronger sentence still holds.
        self.assertNotIn(f"notice {WORKERS}", out)
        self.assertIn("state: complete", out)
        self.assertIn("1 past the escalation deadline", out)
        self.assertEqual("", err)

    def test_a_walk_stopped_on_its_budget_does_not_read_as_a_clear(self):
        # Only a walk that finishes can date this streak past the deadline: the window's
        # commits are an hour old and the commits past it a month. With the budget spent
        # before its first read the walk stops at the window, so the streak is noticed at
        # an hour old instead of escalated, and the line the workflow reads says so.
        tip = "a" * 40
        window = [tip] + [
            f"{index:040x}" for index in range(2, main_health.HISTORY + 1)
        ]
        older = [f"{index:040x}" for index in range(20, 25)]
        dates = {sha: FIXED - timedelta(hours=1) for sha in window}
        dates.update({sha: FIXED - timedelta(days=30) for sha in older})
        with self.audit_with(
            history=window + older,
            dates=dates,
            runs_for=lambda _sha: green() + [workers()],
        ):
            status, out, err = self.invoke(["--repo", "o/r"])
            self.assertEqual(0, status, err)
            self.assertIn("escalate: ", out)
            with mock.patch.object(main_health, "WALK_SECONDS", 0.0):
                status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertNotIn("escalate: ", out)
        self.assertIn(f"notice {WORKERS}", out)
        self.assertIn("walk: incomplete", out)
        self.assertIn("budget", err)

    def test_the_deadline_can_be_set_on_the_command_line(self):
        with self.audit_with(green() + [workers()], since_days=1):
            status, out, _err = self.invoke(
                ["--repo", "o/r", "--deadline-days", "0.5"]
            )
        self.assertEqual(0, status)
        self.assertIn("0.5-day deadline", out)
        self.assertIn("escalate: ", out)

    def test_an_escalated_streak_is_named_in_the_step_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "summary.md"
            with self.audit_with(green() + [workers()], since_days=9):
                status, _out, err = self.invoke(["--repo", "o/r"], summary=str(path))
            body = path.read_text(encoding="utf-8")
        self.assertEqual(0, status, err)
        self.assertIn("past the 7-day deadline", body)
        self.assertIn(WORKERS_APP, body)

    def test_a_streak_notice_is_an_annotation_on_the_check_run(self):
        with self.audit_with(green() + [workers()]):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        notice = [line for line in out.splitlines() if line.startswith("notice ")]
        self.assertEqual(1, len(notice), out)
        # The same words twice: the log line, and the command the runner turns into the
        # annotation the check run answers with when no token is offered.
        self.assertIn(
            f"::notice title={main_health.STREAK_TITLE.replace(':', '%3A')}::{notice[0]}",
            out,
        )
        self.assertIn("reaches the 7-day deadline on", notice[0])

    def test_an_escalation_is_a_warning_annotation_on_the_check_run(self):
        with self.audit_with(green() + [workers()], since_days=9):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        escalated = [line for line in out.splitlines() if line.startswith("escalate: ")]
        self.assertEqual(1, len(escalated), out)
        self.assertIn(
            f"::warning title={main_health.DEADLINE_TITLE.replace(':', '%3A')}::"
            f"{escalated[0]}",
            out,
        )

    def test_a_run_with_nothing_to_report_writes_no_annotation(self):
        with self.audit_with():
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertNotIn("::notice", out)
        self.assertNotIn("::warning", out)

    def test_an_annotation_escapes_what_the_command_parser_reads(self):
        hostile = "Workers 100%: builds\nsecond line"
        with self.audit_with(green() + [check_run(hostile, "failure", number=701)]):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        annotation = [line for line in out.splitlines() if line.startswith("::notice")]
        self.assertEqual(1, len(annotation), out)
        # A percent opens an escape, and a newline would end the command and read as a
        # second line of its own: both are escaped, so the annotation stays one command.
        self.assertIn("Workers 100%25: builds%0Asecond line", annotation[0])
        self.assertEqual(
            1, sum(1 for line in out.splitlines() if line.startswith("::")), out
        )

    def test_a_streak_that_cannot_be_dated_is_noticed_rather_than_failed(self):
        with self.audit_with(green() + [workers()], undated=True):
            status, out, err = self.invoke(["--repo", "o/r"])
        self.assertEqual(0, status, err)
        self.assertIn(f"notice {WORKERS}", out)
        self.assertNotIn("escalate:", out)
        self.assertNotIn("reaches the", out)
        self.assertIn("warning: could not date the streak", err)
        self.assertNotIn("FAIL", err)
        # With no date the notice never reaches the deadline, and the closer reads a run
        # that escalated nothing as a clear: the `walk: ` line keeps that issue open.
        self.assertIn("walk: incomplete", out)

    def test_no_repository_fails_instead_of_judging_nothing(self):
        with mock.patch.dict(main_health.os.environ, {}, clear=True):
            status, out, err = self.invoke([])
        self.assertEqual(1, status)
        self.assertIn("no repository", err)
        self.assertNotIn("ok ", out)


class Answer:
    """A response shaped like the one `urlopen` returns, with a body that can be read."""

    def __init__(self, payload=b"{}"):
        self.payload = payload

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_opener(*answers):
    """An opener whose `open` raises or returns `answers` in turn."""
    opener = mock.Mock()
    opener.open.side_effect = list(answers)
    return opener


class Reads(unittest.TestCase):
    """The requests the audit makes, and what a refused one means."""

    def test_the_tip_then_the_recent_commits_then_each_commit_s_runs(self):
        asked = []

        def api(repo, path, token=None):
            asked.append((repo, path))
            if path == "/commits/main":
                return {
                    "sha": "abc123",
                    "commit": {"committer": {"date": "2026-12-04T03:41:42Z"}},
                }
            if path == f"/commits?sha=abc123&per_page={main_health.COMMIT_PAGE}&page=1":
                return [{"sha": "abc123"}, {"sha": "def456"}]
            return {"check_runs": green()}

        with mock.patch.object(main_health, "api", api):
            tip, outcomes, repeated, problems = main_health.audit("o/r")

        self.assertEqual("abc123", tip.sha)
        self.assertEqual(
            datetime(2026, 12, 4, 3, 41, 42, tzinfo=timezone.utc), tip.committed
        )
        self.assertEqual([], problems)
        self.assertEqual([], repeated)
        self.assertEqual(
            [
                ("o/r", "/commits/main"),
                # `all`, not `latest`: GitHub's `latest` keeps one run per name, so a
                # stranger's newer run would hide the app's own run from the audit. The
                # listing asks for the tip the audit judged, not the branch name.
                ("o/r", f"/commits?sha=abc123&per_page={main_health.COMMIT_PAGE}&page=1"),
                ("o/r", "/commits/abc123/check-runs?filter=all&per_page=100&page=1"),
                ("o/r", "/commits/def456/check-runs?filter=all&per_page=100&page=1"),
            ],
            asked,
        )
        self.assertEqual(len(REQUIRED), len(outcomes))

    def test_a_streak_is_dated_from_the_listing_without_a_second_read(self):
        asked = []
        runs = green() + [workers()]

        def api(_repo, path, _token=None):
            asked.append(path)
            if path == "/commits/main":
                return {
                    "sha": "abc123",
                    "commit": {"committer": {"date": "2026-12-04T03:41:42Z"}},
                }
            if path == f"/commits?sha=abc123&per_page={main_health.COMMIT_PAGE}&page=1":
                return [
                    {
                        "sha": "abc123",
                        "commit": {"committer": {"date": "2026-12-04T03:41:42Z"}},
                    },
                    {
                        "sha": "def456",
                        "commit": {"committer": {"date": "2026-12-03T03:41:42Z"}},
                    },
                ]
            if path == f"/commits?sha=abc123&per_page={main_health.COMMIT_PAGE}&page=2":
                # The walk asks past the page it was handed; this branch ends there, which
                # is how it learns it has nothing older to date the streak from.
                return []
            return {"check_runs": runs}

        with mock.patch.object(main_health, "api", api):
            _tip, _outcomes, repeated, problems = main_health.audit(
                "o/r", required=REQUIRED
            )

        self.assertEqual([], problems)
        self.assertEqual(1, len(repeated), repeated)
        # The oldest commit that carried the streak, dated by the listings the walk was
        # handed: no read of a commit of its own, which is what dating used to cost.
        self.assertEqual(
            datetime(2026, 12, 3, 3, 41, 42, tzinfo=timezone.utc), repeated[0].since
        )
        self.assertNotIn("/commits/def456", asked)
        # The tip, the first listing page, a read per window commit, and the page the walk
        # asked for when the first one ran out.
        self.assertEqual(5, len(asked), asked)
        self.assertIn("page=2", asked[-1])

    def test_every_history_page_is_pinned_to_the_tip_it_judged(self):
        # A push between two page reads moves the listing under the walk: page two then
        # starts with a commit page one already carried, and the walk spends its bound on
        # a history that shifted. Every page asks for the judged tip instead.
        asked = []
        runs = green() + [workers()]

        def api(_repo, path, _token=None):
            asked.append(path)
            if path == "/commits/main":
                return {
                    "sha": "abc123",
                    "commit": {"committer": {"date": "2026-12-04T03:41:42Z"}},
                }
            if path.startswith(f"/commits?sha=abc123&per_page={main_health.COMMIT_PAGE}"):
                if path.endswith("page=1"):
                    return [
                        {
                            "sha": "abc123",
                            "commit": {
                                "committer": {"date": "2026-12-04T03:41:42Z"}
                            },
                        },
                        {
                            "sha": "def456",
                            "commit": {
                                "committer": {"date": "2026-12-03T03:41:42Z"}
                            },
                        },
                    ]
                return []
            return {"check_runs": runs}

        with mock.patch.object(main_health, "api", api):
            main_health.audit("o/r", required=REQUIRED)

        pages = [path for path in asked if path.startswith("/commits?")]
        self.assertEqual(2, len(pages), asked)
        for path in pages:
            self.assertIn("sha=abc123", path)
        self.assertEqual(1, asked.count("/commits/main"), asked)

    def test_every_page_of_check_runs_is_read(self):
        # A full first page of runs this audit ignores and the required contexts on the
        # second: reading one page would judge every required context missing.
        filler = [
            check_run(
                f"Another app check {index}",
                number=1000 + index,
                app=STRANGER,
            )
            for index in range(main_health.PAGE_SIZE)
        ]
        pages = {1: filler, 2: green()}
        asked = []

        def api(_repo, path, _token=None):
            asked.append(path)
            return {"check_runs": pages[int(path.rsplit("page=", 1)[1])]}

        with mock.patch.object(main_health, "api", api):
            tip, outcomes, repeated, problems = main_health.audit(
                "o/r",
                read_tip=lambda _repo, _token=None: main_health.Tip("abc123", FIXED),
                read_history=lambda _repo, _token=None, page=1, at=None: [
                    ("abc123", FIXED)
                ],
            )

        self.assertEqual([], problems)
        self.assertEqual([], repeated)
        self.assertEqual("abc123", tip.sha)
        self.assertEqual(["passed"] * len(REQUIRED), [o.state for o in outcomes])
        self.assertEqual(2, len(asked), asked)
        self.assertIn("page=1", asked[0])
        self.assertIn("page=2", asked[1])

    def test_a_tip_with_no_sha_is_not_judged(self):
        with mock.patch.object(main_health, "api", lambda *a, **k: {"message": "Not Found"}):
            tip, outcomes, _repeated, problems = main_health.audit("o/r")
        self.assertEqual("", tip.sha)
        self.assertEqual([], outcomes)
        self.assertEqual(1, len(problems), problems)
        self.assertIn("no commit sha", problems[0])

    def test_a_tip_with_no_commit_date_is_not_judged(self):
        with mock.patch.object(
            main_health,
            "api",
            lambda *a, **k: {"sha": "abc123", "commit": {"committer": {}}},
        ):
            tip, outcomes, _repeated, problems = main_health.audit("o/r")
        self.assertEqual("", tip.sha)
        self.assertEqual([], outcomes)
        self.assertEqual(1, len(problems), problems)
        self.assertIn("no commit date", problems[0])

    def test_a_read_that_fails_in_the_walk_does_not_fail_the_audit(self):
        # The walk only dates a notice: failing the run over it would turn a healthy tip
        # red for a date nobody's merge depends on.
        commits = ["a" * 40] + [f"{index:040x}" for index in range(2, 8)]
        failing = commits[5]

        def read_runs(_repo, sha, _token=None, _until=None):
            if sha == failing:
                raise main_health.ReadError("HTTP 502 reading the check runs")
            return green() + [workers()]

        err = io.StringIO()
        out = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            _tip, _outcomes, repeated, problems = main_health.audit(
                "o/r",
                required=REQUIRED,
                read_tip=lambda _repo, _token=None: main_health.Tip(commits[0], FIXED),
                read_history=lambda _repo, _token=None, page=1, at=None: [
                    (sha, FIXED) for sha in commits
                ],
                read_runs=read_runs,
            )
        self.assertEqual([], problems, problems)
        self.assertEqual(1, len(repeated), repeated)
        self.assertEqual(5, repeated[0].depth)
        self.assertEqual(FIXED, repeated[0].since)
        self.assertIn("could not read", err.getvalue())
        # The run still prints the line the workflow reads: a failed read means the walk
        # may have stopped short of the deadline, which is not a clear.
        self.assertIn("walk: incomplete", out.getvalue())

    def test_a_history_that_cannot_be_read_is_not_judged(self):
        def read_history(_repo, _token=None, page=1, at=None):
            raise main_health.ReadError(
                "HTTP 503 reading https://api.github.com/x: no answer"
            )

        tip, outcomes, repeated, problems = main_health.audit(
            "o/r",
            read_tip=lambda _repo, _token=None: main_health.Tip("abc123", FIXED),
            read_history=read_history,
        )
        self.assertEqual("", tip.sha)
        self.assertEqual([], outcomes)
        self.assertEqual([], repeated)
        self.assertEqual(1, len(problems), problems)
        self.assertIn("HTTP 503", problems[0])

    def test_a_refusal_names_the_permissions_the_read_needs(self):
        refused = urllib.error.HTTPError(
            "https://api.github.com/x",
            403,
            "Forbidden",
            {"x-ratelimit-remaining": "42"},
            io.BytesIO(b'{"message": "Resource not accessible by integration"}'),
        )
        with mock.patch(
            "urllib.request.build_opener", return_value=fake_opener(refused)
        ):
            _tip, _outcomes, _repeated, problems = main_health.audit("o/r")
        self.assertEqual(1, len(problems), problems)
        self.assertIn("HTTP 403", problems[0])
        self.assertIn("checks: read", problems[0])
        self.assertIn("Resource not accessible", problems[0])

    def test_a_rate_limited_403_is_not_read_as_a_missing_permission(self):
        limited = urllib.error.HTTPError(
            "https://api.github.com/x",
            403,
            "Forbidden",
            {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1767225600"},
            io.BytesIO(b'{"message": "API rate limit exceeded"}'),
        )
        with mock.patch(
            "urllib.request.build_opener", return_value=fake_opener(limited)
        ):
            _tip, _outcomes, _repeated, problems = main_health.audit("o/r")
        self.assertEqual(1, len(problems), problems)
        self.assertIn("rate-limited", problems[0])
        self.assertIn("quota resets", problems[0])
        self.assertNotIn("checks: read", problems[0])

    def test_a_shed_503_is_asked_again(self):
        shed = urllib.error.HTTPError(
            "https://api.github.com/x",
            503,
            "Service Unavailable",
            {},
            io.BytesIO(b"try later"),
        )
        body = json.dumps(
            {"sha": "abc123", "commit": {"committer": {"date": "2026-12-04T03:41:42Z"}}}
        ).encode("utf-8")
        opener = fake_opener(shed, Answer(body))
        with mock.patch("urllib.request.build_opener", return_value=opener):
            with mock.patch("time.sleep"):
                tip, _outcomes, _repeated, problems = main_health.audit(
                    "o/r",
                    read_runs=lambda _repo, _sha, _token=None, _until=None: green(),
                    read_history=lambda _repo, _token=None, page=1, at=None: [
                        ("abc123", FIXED)
                    ],
                    required=REQUIRED,
                )
        self.assertEqual("abc123", tip.sha)
        self.assertEqual([], problems)
        self.assertEqual(2, opener.open.call_count)

    def test_a_body_that_does_not_parse_is_not_asked_again(self):
        opener = fake_opener(Answer(b"not json"))
        with mock.patch("urllib.request.build_opener", return_value=opener):
            _tip, _outcomes, _repeated, problems = main_health.audit("o/r")
        self.assertEqual(1, len(problems), problems)
        self.assertIn("could not parse", problems[0])
        self.assertEqual(1, opener.open.call_count)

    def test_a_successful_read_parses_the_commit_and_its_date(self):
        body = json.dumps(
            {"sha": "abc123", "commit": {"committer": {"date": "2026-12-04T03:41:42Z"}}}
        ).encode("utf-8")
        with mock.patch(
            "urllib.request.build_opener", return_value=fake_opener(Answer(body))
        ):
            tip = main_health.tip_of("o/r")
        self.assertEqual("abc123", tip.sha)
        self.assertEqual(
            datetime(2026, 12, 4, 3, 41, 42, tzinfo=timezone.utc), tip.committed
        )


if __name__ == "__main__":
    unittest.main()
