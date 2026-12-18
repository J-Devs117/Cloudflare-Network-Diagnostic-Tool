#!/usr/bin/env python3
"""Run the main-health audit's issue body against fake logs, one case per branch.

`Tools/main-health-issue.sh` is the half of `.github/workflows/main-health-audit.yml` a
passing run never reaches. Its four branches are the four ways a failure can end — a drilled
run, a run that left no log, a run whose output named no check, and a run that found
something on the tip of `main` — and only the last one happens on its own, so before it
lived here the other three ran only when someone dispatched the matching drill. This file is
what replaced that: each case writes a log (or leaves one out), runs the shipped script, and
reads the body it would file, so `Tools/run-tests.py` exercises every branch on every run.

What is pinned, per branch:

- the sentence saying the failure was asked for is the *first* thing in a drilled issue,
  and the wording that branch prints comes after it rather than being replaced by it — the
  drills exist to exercise that wording, so a drilled run that stopped printing it would
  leave the drill green and worthless;
- a drilled issue names *every* input the dispatch set, not only the branch that ran: a
  dispatch can tick more than one box and the chain still reaches only the first, so a
  reader told `simulate_drift` would otherwise never learn `simulate_failure` was ticked in
  the same run — and `simulate_partial` beside a failure drill is named too;
- a drilled issue also says a passing run closes it, since the staged `simulate_partial`
  pass carries an input and may be what ends the drill's issue;
- a run with no log, and one whose log is empty, files the no-output body: a missing file
  and an empty one are the same shape, and both are what a failure ahead of the audit
  leaves;
- a log with output but no `FAIL: ` line lands in the no-check branch, and its detail is
  the last twenty lines — a traceback is read from its end;
- a body stays inside what GitHub accepts: the quoted output keeps its first twenty
  lines, each at most 500 characters, and says on a line of its own what it left out —
  an issue body past 65,536 characters is refused with a 422 and `gh issue create` then
  files nothing at all, which is the silence this reporter exists to break;
- a `FAIL: ` line is counted and printed as the detail;
- a value that is not `true`, `false` or empty is refused rather than read as off, since
  reading it as off would file a drilled run's issue as a real fault; two drills in one run
  take the first branch that matches, because an issue can only report one and a refusal
  would leave the failing run with none.

    python3 Tools/test_main_health_issue.py

Stdlib only, and no network: the script reads the log it is given and nothing else.
"""

import pathlib
import subprocess
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "main-health-issue.sh"
URL = "https://github.com/example/repo/actions/runs/7"
# Where the script indents the log it quotes.
INDENT = "    "


class IssueBodyRule(unittest.TestCase):
    """One case per branch, plus the refusals that keep a wrong run out of the issue list."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = pathlib.Path(directory.name)
        self.log = self.directory / "main-health.log"

    def compose(self, drills=(), log="", missing=False, trigger="scheduled"):
        """Run the shipped script, with `log` written where it reads unless it is missing."""
        if not missing:
            self.log.write_text(log, encoding="utf-8")
        arguments = [
            "sh",
            str(SCRIPT),
            "--log",
            str(self.log),
            "--run-url",
            URL,
            "--attempt",
            "1",
            "--observed-at",
            "1700000000",
            "--trigger",
            trigger,
        ]
        for drill in drills:
            arguments += [f"--simulate_{drill}", "true"]
        return subprocess.run(arguments, capture_output=True, encoding="utf-8", text=True, timeout=60)

    def paragraphs(self, run):
        """The body's blocks: the opening, the indented detail, the closing."""
        return run.stdout.rstrip("\n").split("\n\n")

    def opening(self, run):
        return run.stdout.split("\n\n")[0]

    def detail(self, run):
        blocks = self.paragraphs(run)
        return blocks[-2] if len(blocks) > 2 else ""

    def closing(self, run):
        return self.paragraphs(run)[-1]

    def assert_filed(self, run):
        """The script wrote a body and nothing else."""
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, "")
        self.assertTrue(run.stdout.endswith("\n"))
        # Only text inside this marker counts as a failure report for the closer, so a
        # passing run's close comment cannot keep or reopen the issue.
        self.assertIn(
            f"<!-- failure-report: {URL} attempt=1 at=1700000000 -->", run.stdout
        )
        # A drilled body opens with two: the sentence saying the failure was asked for, and
        # the branch's own wording under it.
        self.assertGreaterEqual(len(self.paragraphs(run)), 3, run.stdout)

    # ---------------------------------------------------------------- the four branches

    def test_a_failed_audit_counts_the_lines_it_named(self):
        run = self.compose(log="FAIL: Lint concluded failure\nFAIL: Validate (ubuntu) concluded failure\n")
        self.assert_filed(run)
        self.assertEqual(
            self.opening(run),
            "The scheduled main health audit failed on run "
            f"{URL}: 2 problem(s) with the tip of main.",
        )
        self.assertEqual(
            self.detail(run),
            INDENT
            + "FAIL: Lint concluded failure\n"
            + INDENT
            + "FAIL: Validate (ubuntu) concluded failure",
        )
        self.assertTrue(self.closing(run).startswith("A line that names a check"))
        self.assertNotIn("asked for", run.stdout)

    def test_the_opening_names_the_trigger_the_run_had(self):
        # A merge and a hand dispatch file this issue too, and the word used to be
        # "scheduled" whatever started the run.
        for trigger in ("scheduled", "push-triggered", "dispatch-triggered"):
            run = self.compose(log="FAIL: one\n", trigger=trigger)
            self.assert_filed(run)
            self.assertEqual(
                self.opening(run),
                f"The {trigger} main health audit failed on run "
                f"{URL}: 1 problem(s) with the tip of main.",
            )

    def test_a_run_with_no_log_or_an_empty_one_files_the_no_output_body(self):
        # A checkout that fails leaves no file; an audit that died before it wrote leaves an
        # empty one, and both say the run printed nothing. The missing case runs first, while
        # the fixture directory is empty: composing an empty log writes the file, so
        # afterwards a "missing" run would find one.
        missing = self.compose(missing=True)
        empty = self.compose(log="")
        self.assert_filed(missing)
        self.assert_filed(empty)
        self.assertEqual(empty.stdout, missing.stdout)
        self.assertEqual(
            self.opening(missing),
            "The scheduled main health audit failed on run "
            f"{URL} before it printed anything, so it stopped in a step ahead of the audit "
            "and no check on main was judged.",
        )
        self.assertEqual(
            self.detail(missing),
            INDENT + "no audit output: the job failed before the audit step ran",
        )
        self.assertTrue(self.closing(missing).startswith("The failure is in a step ahead of"))

    def test_output_naming_no_check_files_the_no_check_body(self):
        run = self.compose(log="Traceback (most recent call last):\nKeyError: 27486599\n")
        self.assert_filed(run)
        self.assertEqual(
            self.opening(run),
            "The scheduled main health audit failed on run "
            f"{URL} before it could judge the tip of main; the tail of its output is below.",
        )
        self.assertIn("Traceback (most recent call last):", self.detail(run))
        self.assertIn("KeyError: 27486599", self.detail(run))
        self.assertTrue(self.closing(run).startswith("The audit stopped without naming"))

    def test_the_no_check_detail_is_the_last_twenty_lines(self):
        lines = [f"line {number}" for number in range(1, 26)]
        run = self.compose(log="\n".join(lines) + "\n")
        self.assert_filed(run)
        shown = self.detail(run).split("\n")
        self.assertEqual(len(shown), 20, shown)
        self.assertEqual(shown[0], INDENT + "line 6")
        self.assertEqual(shown[-1], INDENT + "line 25")

    # ---------------------------------------------------------------- the size cap

    def test_one_enormous_line_is_cut_to_fit_the_body(self):
        # A single line can hold a whole HTTP response. GitHub refuses a body past 65,536
        # characters, and `gh issue create` then files nothing at all, so the line is cut
        # here instead of at the API.
        line = "FAIL: " + "x" * 200000
        run = self.compose(log=line + "\n")
        self.assert_filed(run)
        self.assertLess(len(run.stdout), 65536, "a body GitHub would refuse")
        shown = self.detail(run).split("\n")
        self.assertEqual(shown[0], INDENT + line[:500])
        self.assertEqual(
            shown[-1],
            INDENT + "… the output above is cut: cut at 500 characters a line. "
            "The run log has the rest.",
        )
        # The count is still the whole finding, not the part that fits.
        self.assertIn(f"{URL}: 1 problem(s) with the tip of main.", self.opening(run))

    def test_more_failing_lines_than_the_body_carries_are_counted_and_named(self):
        lines = [f"FAIL: finding {number}" for number in range(1, 46)]
        run = self.compose(log="\n".join(lines) + "\n")
        self.assert_filed(run)
        self.assertIn(f"{URL}: 45 problem(s) with the tip of main.", self.opening(run))
        shown = self.detail(run).split("\n")
        self.assertEqual(len(shown), 21, shown)
        self.assertEqual(shown[0], INDENT + "FAIL: finding 1")
        self.assertEqual(shown[19], INDENT + "FAIL: finding 20")
        self.assertEqual(
            shown[-1],
            INDENT + "… the output above is cut: 25 more line(s). "
            "The run log has the rest.",
        )

    def test_a_huge_line_with_no_fail_line_is_cut_in_the_tail_branch_too(self):
        # The other branch quotes the tail of the output rather than its `FAIL: ` lines, and
        # that is the branch a traceback takes: it has to be capped as well.
        run = self.compose(log="Traceback (most recent call last):\n" + "z" * 200000 + "\n")
        self.assert_filed(run)
        self.assertLess(len(run.stdout), 65536, "a body GitHub would refuse")
        shown = self.detail(run).split("\n")
        self.assertEqual(shown[0], INDENT + "Traceback (most recent call last):")
        self.assertEqual(shown[1], INDENT + "z" * 500)
        self.assertIn("cut at 500 characters a line", shown[-1])

    def test_the_whole_body_stays_under_the_limit_when_everything_is_long(self):
        # Both cuts bite at once — forty-five findings, each five thousand characters — and
        # the body is still one `gh issue create` can file, with one line naming both.
        lines = ["FAIL: " + "y" * 5000 for _ in range(45)]
        run = self.compose(log="\n".join(lines) + "\n")
        self.assert_filed(run)
        self.assertLess(len(run.stdout), 65536, "a body GitHub would refuse")
        self.assertIn(f"{URL}: 45 problem(s) with the tip of main.", self.opening(run))
        self.assertIn(
            INDENT + "… the output above is cut: 25 more line(s), and cut at 500 "
            "characters a line. The run log has the rest.",
            run.stdout,
        )

    # ---------------------------------------------------------------- the drills

    def test_a_drilled_run_says_so_before_anything_else(self):
        run = self.compose(drills=("failure",), log="FAIL: canned main-health drill\n")
        self.assert_filed(run)
        self.assertTrue(
            self.opening(run).startswith(
                f"The main health audit was drilled on run {URL} by workflow_dispatch "
                "(simulate_failure)."
            ),
            run.stdout,
        )
        # The wording a real finding uses is not printed at all: nothing was judged.
        self.assertNotIn("problem(s) with the tip of main", run.stdout)
        self.assertIn("FAIL: canned main-health drill", self.detail(run))
        self.assertIn("simulate_failure, so there is nothing to fix", self.closing(run))
        self.assertIn("A run that passes closes this issue.", self.closing(run))

    def test_a_drilled_drift_says_so_before_the_claim(self):
        run = self.compose(
            drills=("drift",),
            log="FAIL: canned main-health drift: Lint concluded failure\n",
        )
        self.assert_filed(run)
        first, rest = run.stdout.split("\n\n", 1)
        self.assertTrue(
            first.startswith(
                f"The main health audit was drilled with a check-shaped failure on run {URL} "
                "by workflow_dispatch (simulate_drift)."
            ),
            first,
        )
        # The drill reaches the branch that reports a real finding, so that wording is still
        # what the body prints — the drill only prefixes it.
        self.assertIn(f"{URL}: 1 problem(s) with the tip of main.", rest)
        self.assertIn("FAIL: canned main-health drift: Lint concluded failure", rest)
        # The drill only prefixes the opening; the real finding's closing still explains
        # what a line means, because that is the branch it reached.
        self.assertTrue(self.closing(run).startswith("A line that names a check"))

    def test_a_two_drill_run_names_both_inputs_in_the_body(self):
        # Only the branch that ran prints its own wording, but the issue says every input
        # the dispatch set: a reader told simulate_drift would otherwise never learn that
        # simulate_failure was ticked in the same run.
        run = self.compose(
            drills=("drift", "failure"),
            log="FAIL: canned main-health drift: Lint concluded failure\n",
        )
        self.assert_filed(run)
        self.assertIn(
            "by workflow_dispatch (simulate_failure and simulate_drift).",
            self.opening(run),
        )
        self.assertIn(
            "asked for a drill by setting simulate_failure and simulate_drift, "
            "so there is nothing to fix",
            self.closing(run),
        )
        # The failure branch comes first, so its wording is the one printed and neither
        # input's claim is left out.
        self.assertIn("The main health audit was drilled on run", self.opening(run))
        self.assertNotIn("check-shaped failure", run.stdout)

    def test_a_partial_drill_beside_a_failure_drill_is_named_too(self):
        # simulate_partial on its own never reaches this reporter, but a dispatch can set it
        # beside a failure drill, and the list the issue prints has to name it.
        run = self.compose(
            drills=("failure", "partial"),
            log="FAIL: canned main-health drill\n",
        )
        self.assert_filed(run)
        self.assertIn(
            "by workflow_dispatch (simulate_failure and simulate_partial).",
            self.opening(run),
        )
        self.assertIn(
            "by setting simulate_failure and simulate_partial, so there is nothing to fix",
            self.closing(run),
        )

    def test_a_drill_flagged_false_is_an_ordinary_run(self):
        # A plain dispatch renders `false`, and a scheduled run renders nothing at all.
        for value in ("false", ""):
            arguments = [
                "sh",
                str(SCRIPT),
                "--log",
                str(self.log),
                "--run-url",
                URL,
                "--trigger",
                "scheduled",
                "--simulate_drift",
                value,
            ]
            self.log.write_text("FAIL: a real finding\n", encoding="utf-8")
            run = subprocess.run(arguments, capture_output=True, encoding="utf-8", text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertNotIn("asked for", run.stdout)
            self.assertIn("1 problem(s) with the tip of main.", self.opening(run))

    # ---------------------------------------------------------------- refusals

    def test_a_value_that_is_not_a_boolean_is_refused(self):
        run = subprocess.run(
            [
                "sh",
                str(SCRIPT),
                "--log",
                str(self.log),
                "--run-url",
                URL,
                "--trigger",
                "scheduled",
                "--simulate_partial",
                "yes",
            ],
            capture_output=True,
            encoding="utf-8", text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("true, false or an empty value", run.stderr)

    def test_an_unknown_argument_is_refused(self):
        run = subprocess.run(
            [
                "sh",
                str(SCRIPT),
                "--log",
                str(self.log),
                "--run-url",
                URL,
                "--trigger",
                "scheduled",
                "--drill",
                "x",
            ],
            capture_output=True,
            encoding="utf-8", text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("usage:", run.stderr)

    def test_a_flag_without_a_value_is_refused(self):
        run = subprocess.run(
            ["sh", str(SCRIPT), "--log"], capture_output=True, encoding="utf-8", text=True, timeout=60
        )
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("usage:", run.stderr)

    def test_a_run_without_a_log_path_is_refused(self):
        run = subprocess.run(
            ["sh", str(SCRIPT), "--run-url", URL, "--trigger", "scheduled"],
            capture_output=True,
            encoding="utf-8", text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 2)
        self.assertIn("usage:", run.stderr)

    def test_a_run_without_a_trigger_is_refused(self):
        # Without it the body would have to choose a trigger of its own, and the one it
        # chose before was a scheduled run the workflow never had.
        self.log.write_text("FAIL: one\n", encoding="utf-8")
        run = subprocess.run(
            ["sh", str(SCRIPT), "--log", str(self.log), "--run-url", URL],
            capture_output=True,
            encoding="utf-8", text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("usage:", run.stderr)


if __name__ == "__main__":
    unittest.main()
