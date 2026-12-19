#!/usr/bin/env python3
"""Run the dispatcher watch's issue text against fake logs, one case per branch.

`Tools/dispatcher-issue.sh` is the half of `.github/workflows/main-health-audit.yml`'s
dispatcher watch that a healthy timer never reaches. It decides three things — file the
issue, close it, or leave it open — and writes the words each one uses. Only the close
happens on its own, so before it lived here the other two ran only when a real timer
stopped or a read failed. This file is what replaced that: each case writes a log (or
leaves one out), runs the shipped script, and reads the plan and the files it wrote, so
`Tools/run-tests.py` exercises every branch on every run.

What is pinned, per branch:

- a `stalled: ` line files the issue, and its body quotes one bullet per line read: the
  finding is the age of a dispatch, and the line says what that age is;
- a `state: complete` log with no stall line closes the issue, and the comment names the
  run that closed it, says a signed Worker dispatch inside the bound is a timer and not one
  press, and says another stop files a new issue;
- an empty log, a missing one, or one that says `state: incomplete` closes nothing: a read
  that could not answer is not a clear, and a step that never ran leaves no state at all —
  closing on either would end a fault nobody repaired — so the plan carries the sentence
  the step prints in place of a close;
- a drilled run opens its body with the sentence saying so, before the claim it quotes,
  files under the drill's own title, and closes no drill issue of its own: the drill exists
  to exercise the real wording, so a drilled body that dropped it would leave the drill
  green and worthless;
- a run that is not a drill also closes an issue a drill left behind, with a comment saying
  which run ended it;
- every branch writes the file it names and empties the others, so a body left by an
  earlier step cannot be filed by a run that only had something to close;
- a `--drill` value that is not `true`, `false` or empty is refused, since reading it as off
  would file a drilled run's issue as a real fault; a missing argument is refused too.

    python3 Tools/test_dispatcher_issue.py

Stdlib only, and no network: the script reads the log it is given and nothing else.
"""

import pathlib
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "dispatcher-issue.sh"
URL = "https://github.com/example/repo/actions/runs/7"
STALLED = (
    "main-health-dispatch has not started main-health-audit.yml on main for 41.4h: the "
    "newest workflow_dispatch run of it there began at 2026-12-10T15:13:45Z"
)
CLAIM = "has stopped starting this workflow inside the bound it gives it"
CANNED = f"The main health audit was drilled with simulate_dispatcher on run {URL}."
CLEAR = f"on run {URL} found a signed Worker dispatch inside the bound"
NOTICE = (
    "no clear was read on this run, so no finding here is not a clear: the dispatcher "
    "issue stays open for a run that can judge the timer"
)


class DispatcherIssueRule(unittest.TestCase):
    """One case per branch, plus the refusals that keep a wrong run out of the issue list."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = pathlib.Path(directory.name)
        self.log = self.directory / "dispatcher-watch.log"
        self.body = self.directory / "body.md"
        self.comment = self.directory / "comment.md"
        self.cleanup = self.directory / "cleanup.md"

    def compose(self, journal="", drill="", status="success", missing=False, arguments=None):
        """Run the shipped script, with `journal` written where it reads unless it is
        missing."""
        if not missing:
            self.log.write_text(journal, encoding="utf-8")
        if arguments is None:
            arguments = [
                "sh",
                str(SCRIPT),
                "--log",
                str(self.log),
                "--run-url",
                URL,
                "--drill",
                drill,
                "--job-status",
                status,
                "--body",
                str(self.body),
                "--comment",
                str(self.comment),
                "--cleanup",
                str(self.cleanup),
            ]
        return subprocess.run(
            arguments, capture_output=True, encoding="utf-8", text=True, timeout=60
        )

    def plan(self, run):
        """The `key: value` lines the step reads."""
        return dict(
            line.split(": ", 1)
            for line in run.stdout.splitlines()
            if line.startswith(("action: ", "title: ", "cleanup: ", "notice: "))
        )

    def written(self, path):
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def assert_planned(self, run):
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, "")
        self.assertTrue(run.stdout.endswith("\n"))

    # ---------------------------------------------------------------- the three actions

    def test_a_stalled_dispatch_files_the_issue(self):
        run = self.compose(journal=f"stalled: {STALLED}\nstate: complete\n")
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "file")
        self.assertEqual(plan["title"], "real")
        self.assertEqual(plan["cleanup"], "yes")
        self.assertNotIn("notice", plan)
        body = self.written(self.body)
        self.assertIn(CLAIM, body)
        self.assertIn(f"on run {URL} found", body)
        # The line read becomes one bullet, so a body quoting two lines reads as two.
        self.assertIn(f"\n\n- {STALLED}\n\n", body)
        self.assertTrue(body.startswith("The main health audit on run "), body)
        self.assertIn(
            "`infra/main-health-dispatch/README.md` names the token", body
        )
        # Nothing to close and nothing staged, so neither of the other files is written.
        self.assertEqual(self.written(self.comment), "")
        self.assertNotEqual(self.written(self.cleanup), "")

    def test_every_stalled_line_becomes_a_bullet(self):
        run = self.compose(
            journal=f"stalled: {STALLED}\nstalled: a second dispatch also stopped\n"
        )
        self.assert_planned(run)
        body = self.written(self.body)
        self.assertIn(f"- {STALLED}\n", body)
        self.assertIn("- a second dispatch also stopped\n", body)

    def test_a_worker_dispatch_inside_the_bound_closes_the_issue(self):
        run = self.compose(
            journal="ok: main-health-dispatch started main-health-audit.yml on main 4m ago "
            "and signed with a valid Worker heartbeat\nstate: complete\n"
        )
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "close")
        self.assertEqual(plan["title"], "real")
        self.assertEqual(plan["cleanup"], "yes")
        self.assertNotIn("notice", plan)
        comment = self.written(self.comment)
        self.assertIn(CLEAR, comment)
        self.assertIn("A hand dispatch leaves no valid signature", comment)
        self.assertIn("Another stop files a new issue.", comment)
        self.assertEqual(self.written(self.body), "")
        # A run that is not a drill clears a drill's issue even when it closed a real one.
        self.assertNotEqual(self.written(self.cleanup), "")

    def test_a_failed_audit_files_a_stall_but_does_not_close_the_issue(self):
        # The red tip is exactly when a stopped timer matters, so a failed audit still
        # files it; but a failing run must not end a finding, least of all a newer one.
        run = self.compose(
            journal=f"stalled: {STALLED}\nstate: complete\n", status="failure"
        )
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "file")
        self.assertEqual(plan["title"], "real")
        self.assertEqual(plan["cleanup"], "no")
        self.assertIn(CLAIM, self.written(self.body))
        self.assertEqual(self.written(self.cleanup), "")

    def test_a_failed_audit_never_closes_the_dispatcher_issue(self):
        run = self.compose(
            journal="ok: main-health-dispatch started main-health-audit.yml on main 4m ago\n"
            "state: complete\n",
            status="failure",
        )
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "keep")
        self.assertEqual(plan["title"], "real")
        self.assertEqual(plan["cleanup"], "no")
        self.assertIn("did not pass", plan["notice"])
        self.assertEqual(self.written(self.comment), "")

    def test_a_failed_audit_does_not_close_a_drill_issue_either(self):
        run = self.compose(
            journal="ok: a Worker dispatch inside the bound\nstate: complete\n",
            status="failure",
        )
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "keep")
        self.assertEqual(plan["cleanup"], "no")
        self.assertEqual(self.written(self.cleanup), "")

    def test_a_read_that_could_not_answer_closes_nothing(self):
        run = self.compose(
            journal="unknown: the Actions API could not answer\nstate: incomplete\n"
        )
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "keep")
        self.assertEqual(plan["notice"], NOTICE)
        # A run that judged nothing says so through the notice, not by closing.
        self.assertEqual(self.written(self.comment), "")
        self.assertEqual(self.written(self.body), "")

    def test_a_missing_log_and_an_empty_one_both_keep_the_issue_open(self):
        # The read is skipped on a run the dispatcher started, and a log written by nothing
        # reads the same as no log at all. Neither says the timer is back.
        missing = self.compose(missing=True)
        empty = self.compose(journal="")
        self.assert_planned(missing)
        self.assert_planned(empty)
        self.assertEqual(missing.stdout, empty.stdout)
        self.assertEqual(self.plan(missing)["action"], "keep")

    def test_a_clear_with_no_state_line_keeps_the_issue_open(self):
        # `state: ` is the half of the answer that says a judgment was made. A log without
        # one is the shape a script cut short leaves.
        run = self.compose(
            journal="ok: main-health-dispatch started main-health-audit.yml on main 4m ago\n"
        )
        self.assert_planned(run)
        self.assertEqual(self.plan(run)["action"], "keep")

    def test_an_incomplete_clear_closes_nothing(self):
        # An unreadable date leaves `state: incomplete`, and an incomplete answer is not a
        # clear: the issue stays open for a run that can judge the timer.
        run = self.compose(
            journal="unknown: the newest run carries no readable date\n"
            "state: incomplete\n"
        )
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "keep")
        self.assertEqual(plan["notice"], NOTICE)
        self.assertEqual(self.written(self.comment), "")

    # ---------------------------------------------------------------- the drill

    def test_a_drilled_run_files_under_the_drill_title_and_says_so_first(self):
        run = self.compose(journal=f"stalled: canned dispatcher stall\nstate: complete\n", drill="true")
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "file")
        self.assertEqual(plan["title"], "drill")
        self.assertEqual(plan["cleanup"], "no")
        body = self.written(self.body)
        self.assertTrue(body.startswith(CANNED), body)
        # The wording a real finding files is still printed, below the honest sentence:
        # the drill exists to exercise it.
        self.assertIn(CLAIM, body)
        self.assertIn("- canned dispatcher stall", body)
        # A drill does not clean up after itself: the next run that is not one does.
        self.assertEqual(self.written(self.cleanup), "")

    def test_a_drilled_clear_closes_under_the_drill_title_too(self):
        run = self.compose(journal="ok: a Worker dispatch inside the bound\nstate: complete\n", drill="true")
        self.assert_planned(run)
        plan = self.plan(run)
        self.assertEqual(plan["action"], "close")
        self.assertEqual(plan["title"], "drill")
        self.assertEqual(plan["cleanup"], "no")
        self.assertIn(CLEAR, self.written(self.comment))

    def test_a_drill_flagged_false_is_an_ordinary_run(self):
        # A plain dispatch renders `false` and a scheduled run renders nothing at all.
        for value in ("false", ""):
            run = self.compose(journal=f"stalled: {STALLED}\nstate: complete\n", drill=value)
            self.assert_planned(run)
            plan = self.plan(run)
            self.assertEqual(plan["title"], "real")
            self.assertEqual(plan["cleanup"], "yes")
            self.assertFalse(self.written(self.body).startswith(CANNED))

    def test_a_run_that_is_not_a_drill_closes_an_issue_a_drill_left_behind(self):
        run = self.compose(journal="ok: a Worker dispatch inside the bound\nstate: complete\n")
        self.assert_planned(run)
        cleanup = self.written(self.cleanup)
        self.assertIn(f"on run {URL} judged the timer for real", cleanup)
        self.assertIn("No dispatch was read by that drill.", cleanup)

    # ---------------------------------------------------------------- refusals

    def test_a_drill_value_that_is_not_a_boolean_is_refused(self):
        run = self.compose(journal=f"stalled: {STALLED}\n", drill="yes")
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("true, false or an empty value", run.stderr)

    def test_a_run_without_a_drill_flag_is_refused(self):
        # Without it a branch would have to choose a title, and the one it chose would be
        # the real one: a workflow that stopped passing the input would file canned text
        # over a real finding.
        arguments = [
            "sh",
            str(SCRIPT),
            "--log",
            str(self.log),
            "--run-url",
            URL,
            "--body",
            str(self.body),
            "--comment",
            str(self.comment),
            "--cleanup",
            str(self.cleanup),
        ]
        run = self.compose(journal=f"stalled: {STALLED}\n", arguments=arguments)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("usage:", run.stderr)

    def test_an_unknown_argument_is_refused(self):
        arguments = [
            "sh",
            str(SCRIPT),
            "--log",
            str(self.log),
            "--run-url",
            URL,
            "--drill",
            "",
            "--stage",
            "x",
        ]
        run = self.compose(arguments=arguments)
        self.assertEqual(run.returncode, 2)
        self.assertIn("usage:", run.stderr)

    def test_a_flag_without_a_value_is_refused(self):
        run = self.compose(arguments=["sh", str(SCRIPT), "--log"])
        self.assertEqual(run.returncode, 2)
        self.assertIn("usage:", run.stderr)

    def test_a_run_without_a_job_status_is_refused(self):
        # Without it the script cannot tell a passing audit from a failed one, and a
        # failed run would close a newer stall finding it must keep open.
        arguments = [
            "sh",
            str(SCRIPT),
            "--log",
            str(self.log),
            "--run-url",
            URL,
            "--drill",
            "",
            "--body",
            str(self.body),
            "--comment",
            str(self.comment),
            "--cleanup",
            str(self.cleanup),
        ]
        run = self.compose(journal=f"stalled: {STALLED}\n", arguments=arguments)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("usage:", run.stderr)

    def test_a_job_status_that_is_not_known_is_refused(self):
        run = self.compose(journal="state: complete\n", status="passed")
        self.assertEqual(run.returncode, 2)
        self.assertIn("success, failure or cancelled", run.stderr)

    def test_a_run_without_a_log_path_is_refused(self):
        arguments = [
            "sh",
            str(SCRIPT),
            "--run-url",
            URL,
            "--drill",
            "",
            "--body",
            str(self.body),
            "--comment",
            str(self.comment),
            "--cleanup",
            str(self.cleanup),
        ]
        run = self.compose(arguments=arguments)
        self.assertEqual(run.returncode, 2)
        self.assertIn("usage:", run.stderr)


if __name__ == "__main__":
    unittest.main()
