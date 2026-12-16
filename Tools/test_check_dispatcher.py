#!/usr/bin/env python3
"""Test the dispatcher watch offline, with the shapes the API returns.

The live read is exercised by `.github/workflows/main-health-audit.yml`; this file pins what
each answer means for the timer, with no network. The cases are the ones the watch exists
to tell apart: a marked Worker dispatch inside the bound, hand dispatches with no marker,
one past the bound, a run list with nothing marked by the Worker, an answer carrying no
readable date, and a read that could not answer at all. Each is held to the line it prints,
because the workflow's issue step greps `stalled: ` and reads `state: ` to decide whether
silence on a run is a clear.

The one-dispatch case is the fault this file was extended for: a drill on 2026-12-12
pressed **Run workflow**, which creates the same event the Cloudflare Worker creates, and
the next push run read that single two-minute-old run as a timer starting the workflow
again. It closed a finding that was 44.6h old, with the comment "the timer is starting this
workflow again". One run is a press, so it clears nothing here. Runs without the Worker's
run-name marker are ignored too, so even two fresh presses cannot clear a stop.
"""

import contextlib
import importlib.util
import io
import re
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
AT = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
# A name the Worker does not read, for a code file built to name it.
OTHER = "GITHUB_RELEASE_TOKEN"


def load(name, filename):
    """A tool beside this file, loaded by path because its name is not an identifier."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dispatcher = load("check_dispatcher", "check-dispatcher.py")


def run(hours=0.25, worker=True, **fields):
    """One entry from the runs listing, started `hours` before the held clock."""
    body = {
        "created_at": (AT - timedelta(hours=hours)).strftime(dispatcher.STAMP),
        "run_started_at": (AT - timedelta(hours=hours)).strftime(dispatcher.STAMP),
        "event": dispatcher.EVENT,
        "head_branch": dispatcher.BRANCH,
        "display_title": dispatcher.WORKER_TITLE if worker else "Main health",
    }
    body.update(fields)
    return body


class VerdictTest(unittest.TestCase):
    """What each answer from the API means, with the clock held still."""

    def judge(self, answer, bound=3.0):
        """One verdict against a fake runs listing, read as `report` reads it."""
        if "workflow_runs" in answer:
            body = answer
        elif isinstance(answer, list):
            body = {"workflow_runs": answer}
        else:
            body = {"workflow_runs": [answer]}
        return dispatcher.verdict(dispatcher.runs_of(body), AT, bound)

    def test_marked_dispatches_inside_the_bound_are_on_time(self):
        fresh, line = self.judge([run(hours=0.1), run(hours=0.35)])
        self.assertIs(fresh, True)
        self.assertIn("6m ago", line)
        self.assertIn("inside the 3h bound", line)
        self.assertIn("marked as a Worker dispatch", line)
        self.assertIn("timer is asking for runs again", line)

    def test_one_marked_worker_dispatch_inside_the_bound_is_a_clear(self):
        # The run-name says the Worker started this run, so one dispatch inside the bound
        # already shows that the timer is asking for runs again.
        fresh, line = self.judge(run(hours=0.03))
        self.assertIs(fresh, True)
        self.assertIn("2m ago", line)
        self.assertIn("marked as a Worker dispatch", line)

    def test_two_hand_dispatches_cannot_clear_a_stopped_worker(self):
        # The event carries no account, but the run-name does: two fresh presses with the
        # plain title are not the timer and cannot clear a Worker that stopped four hours ago.
        fresh, line = self.judge(
            [run(hours=0.1, worker=False), run(hours=0.2, worker=False), run(hours=4.0)]
        )
        self.assertIs(fresh, False)
        self.assertIn("for 4.0h", line)
        self.assertIn("more than the 3h bound", line)

    def test_unmarked_dispatches_before_the_first_marker_are_unknown(self):
        # An older Worker sends no marker, and a hand press looks the same in the listing.
        # Until a marked run exists, a recent unmarked dispatch leaves the timer unknown
        # rather than reporting a stop that the merge itself could cause.
        fresh, line = self.judge(
            [run(hours=0.05, worker=False), run(hours=0.2, worker=False)]
        )
        self.assertIsNone(fresh)
        self.assertIn("unmarked dispatch", line)
        self.assertIn("older Worker or a hand dispatch", line)
        self.assertIn("does not report a stop", line)

    def test_unmarked_dispatches_past_the_bound_still_report_a_stop(self):
        # A hand press cannot hide a stop once the Worker has a marker history, and with
        # no marked run at all an old unmarked run still leaves the timer stopped.
        fresh, line = self.judge(
            [run(hours=4.0, worker=False), run(hours=5.0, worker=False)]
        )
        self.assertIs(fresh, False)
        self.assertIn("started by main-health-dispatch", line)
        self.assertIn("hand dispatch leaves no marker", line)

    def test_a_newer_hand_dispatch_does_not_hide_an_older_worker_run(self):
        fresh, line = self.judge([run(hours=0.05, worker=False), run(hours=4.0)])
        self.assertIs(fresh, False)
        self.assertIn("for 4.0h", line)

    def test_one_worker_run_plus_hand_dispatches_is_a_clear(self):
        fresh, line = self.judge(
            [
                run(hours=0.05, worker=False),
                run(hours=0.1, worker=False),
                run(hours=0.2),
            ]
        )
        self.assertIs(fresh, True)
        self.assertIn("marked as a Worker dispatch", line)

    def test_a_run_without_a_display_title_is_not_the_worker(self):
        fresh, line = self.judge(
            [run(hours=4.0, display_title=None), run(hours=5.0, display_title="Main health")]
        )
        self.assertIs(fresh, False)
        self.assertIn("no workflow_dispatch run", line)

    def test_a_dispatch_past_the_bound_is_stalled(self):
        fresh, line = self.judge(run(hours=4.0))
        self.assertIs(fresh, False)
        self.assertIn("for 4.0h", line)
        self.assertIn("more than the 3h bound", line)
        self.assertIn("wrangler", line)
        self.assertIn(dispatcher.binding_name(), line)

    def test_the_bound_is_exclusive_on_both_sides(self):
        inside = [run(hours=2.99), run(hours=3.0)]
        self.assertIs(self.judge(inside)[0], True)
        self.assertIs(self.judge(run(hours=3.01))[0], False)

    def test_the_bound_moves_with_the_flag(self):
        self.assertIs(self.judge([run(hours=4.0), run(hours=5.0)], bound=6.0)[0], True)
        self.assertIs(self.judge([run(hours=4.0), run(hours=5.0)])[0], False)

    def test_a_queued_run_dates_the_dispatch_that_asked_for_it(self):
        # `run_started_at` is null until GitHub finds a runner, and the timer is the
        # question: the request arrived when the run was created.
        fresh, line = self.judge(
            [run(hours=0.5, run_started_at=None), run(hours=0.75, run_started_at=None)]
        )
        self.assertIs(fresh, True)
        self.assertIn("30m ago", line)

    def test_an_empty_listing_says_the_timer_never_started_it(self):
        fresh, line = self.judge({"total_count": 0, "workflow_runs": []})
        self.assertIs(fresh, False)
        self.assertIn("no workflow_dispatch run", line)
        self.assertIn("never started the audit", line)

    def test_a_run_with_no_date_is_unknown_rather_than_fresh(self):
        fresh, line = self.judge(run(hours=0.5, created_at=None, run_started_at=None))
        self.assertIsNone(fresh)
        self.assertIn("no readable date", line)


class ReportTest(unittest.TestCase):
    """What the step prints, which the issue step reads."""

    def report(self, body=None, error=None, arguments=None):
        """Run the report against a fake read, and return its lines."""

        def reader(repo, token):
            return body, error

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            # An environment without a step summary cannot be written to, and the report
            # says only that: `summary` is held to that in its own case below.
            import os

            held = os.environ.pop(dispatcher.STEP_SUMMARY, None)
            try:
                code = dispatcher.main(arguments or [], reader=reader, now=AT)
            finally:
                if held is not None:
                    os.environ[dispatcher.STEP_SUMMARY] = held
        return code, out.getvalue()

    def test_a_finding_and_an_answer_end_in_complete(self):
        code, text = self.report(body={"workflow_runs": [run(hours=4.0)]})
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("stalled: "))
        self.assertIn("::warning title=", text)
        self.assertTrue(text.rstrip().endswith("state: complete"))

    def test_an_unanswered_read_is_incomplete_and_not_a_finding(self):
        code, text = self.report(error="HTTP 403")
        self.assertEqual(code, 0)
        self.assertNotIn("stalled: ", text)
        self.assertIn("unknown: ", text)
        self.assertIn("HTTP 403", text)
        self.assertTrue(text.rstrip().endswith("state: incomplete"))

    def test_a_clear_says_ok_and_complete(self):
        code, text = self.report(body={"workflow_runs": [run(hours=0.2), run(hours=0.45)]})
        self.assertEqual(code, 0)
        self.assertIn("ok: ", text)
        self.assertNotIn("stalled: ", text)
        self.assertTrue(text.rstrip().endswith("state: complete"))

    def test_one_marked_dispatch_is_a_clear(self):
        code, text = self.report(body={"workflow_runs": [run(hours=0.03)]})
        self.assertEqual(code, 0)
        self.assertIn("ok: ", text)
        self.assertNotIn("stalled: ", text)
        self.assertTrue(text.rstrip().endswith("state: complete"))

    def test_a_run_with_no_date_ends_incomplete_and_files_nothing(self):
        # The issue step reads `state: ` to decide whether silence is a clear, and a run
        # that judged nothing must not read as one.
        code, text = self.report(
            body={
                "workflow_runs": [
                    run(hours=0.5, created_at=None, run_started_at=None)
                ]
            }
        )
        self.assertEqual(code, 0)
        self.assertIn("unknown: ", text)
        self.assertNotIn("stalled: ", text)
        self.assertNotIn("::warning", text)
        self.assertTrue(text.rstrip().endswith("state: incomplete"))

    def test_the_bound_is_read_from_the_command_line(self):
        _, text = self.report(
            body={"workflow_runs": [run(hours=4.0), run(hours=5.0)]},
            arguments=["--max-age-hours", "6"],
        )
        self.assertIn("ok: ", text)

    def test_a_repository_is_named_from_the_context(self):
        seen = []

        def reader(repo, token):
            seen.append(repo)
            return {"workflow_runs": [run(), run(hours=0.5)]}, None

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            dispatcher.main(["--repo", "someone/else"], reader=reader, now=AT)
        self.assertEqual(seen, ["someone/else"])


class RepositoryTest(unittest.TestCase):
    """The tool names the Worker's repository and the real workflow file."""

    def test_the_default_repo_matches_the_workers_repository(self):
        code = dispatcher.CODE.read_text(encoding="utf-8")
        owner = re.search(r'^const OWNER = "([^"]+)";$', code, re.M)
        repo = re.search(r'^const REPO = "([^"]+)";$', code, re.M)
        self.assertIsNotNone(owner)
        self.assertIsNotNone(repo)
        self.assertEqual(
            dispatcher.DEFAULT_REPO, f"{owner.group(1)}/{repo.group(1)}"
        )

    def test_the_docstring_names_the_real_workflow_file(self):
        workflow = HERE.parent / ".github" / "workflows" / dispatcher.WORKFLOW
        self.assertTrue(workflow.is_file(), workflow)
        self.assertIn(f".github/workflows/{dispatcher.WORKFLOW}", dispatcher.__doc__)
        self.assertNotIn("dispatcher-watch.yml", dispatcher.__doc__)


class SecretTest(unittest.TestCase):
    """The name the stalled line gives is read from the Worker's code, not copied here.

    A copy would drift the way every other copy of this name does: a reader told to set a
    secret the Worker no longer reads gets a cron that keeps throwing.
    """

    def code(self, text):
        """A Worker code file written to a temporary directory, as its path."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "index.js"
        path.write_text(text, encoding="utf-8")
        return path

    def test_the_tool_holds_no_copy_of_the_name(self):
        # The source is read as text: a name written into this tool again is the drift.
        source = (HERE / "check-dispatcher.py").read_text(encoding="utf-8")
        self.assertNotIn("GITHUB_DISPATCH_TOKEN", source)

    def test_the_stalled_line_names_the_secret_the_worker_reads(self):
        name = dispatcher.binding_name()
        self.assertIsNotNone(name, dispatcher.CODE_NAME)
        _, line = dispatcher.verdict([run(hours=4.0)], AT, 3.0)
        self.assertIn(f"npx wrangler secret put {name}", line)

    def test_a_code_that_reads_another_name_moves_the_stalled_line(self):
        code = self.code(f"const token = env.{OTHER};\n")
        name = dispatcher.binding_name(code)
        self.assertEqual(name, OTHER)
        _, line = dispatcher.verdict([run(hours=4.0)], AT, 3.0, binding=name)
        self.assertIn(f"npx wrangler secret put {OTHER}", line)
        self.assertNotIn("GITHUB_DISPATCH_TOKEN", line)

    def test_a_code_that_names_no_binding_gives_the_stalled_line_no_name(self):
        self.assertIsNone(dispatcher.binding_name(self.code("export default {};\n")))
        _, line = dispatcher.verdict([run(hours=4.0)], AT, 3.0, binding=None)
        self.assertIn(dispatcher.CODE_NAME, line)
        self.assertNotIn("secret put None", line)

    def test_a_binding_in_code_that_cannot_be_read_is_no_name(self):
        self.assertIsNone(dispatcher.binding_name(HERE / "no-such-worker.js"))


if __name__ == "__main__":
    unittest.main()
