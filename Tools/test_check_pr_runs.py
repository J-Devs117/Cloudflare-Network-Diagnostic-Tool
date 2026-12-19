#!/usr/bin/env python3
"""Test the pull-request run watch offline, with the shapes the API returns.

The live read is exercised by `.github/workflows/main-health-audit.yml`; this file pins
what the reading means for each answer, with no network. The cases are the ones the audit
exists to tell apart: a head that started both gate workflows, one that started only one,
one whose gate run GitHub holds for approval, a head whose runs are all from other
workflows, a head with no run at all, one whose branch has merge conflicts with `main`,
one young enough that GitHub has not written its run yet, a draft, and a read that could
not answer. Each is held to the line it prints, because the workflow's issue step greps
`stalled: ` and reads `state: ` to leave that issue open.
"""

import contextlib
import importlib.util
import io
import os
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
AT = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
SHA = "584658e" + "0" * 33


def load(name, filename):
    """A tool beside this file, loaded by path because its name is not an identifier."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pr_runs = load("check_pr_runs", "check-pr-runs.py")


def pull(number=318, sha=SHA, branch="topic", draft=False):
    """One entry from the open pull requests listing, as GitHub writes it."""
    return {
        "number": number,
        "draft": draft,
        "head": {"sha": sha, "ref": branch},
    }


def full(name):
    """A workflow's path, from the bare file name the cases read best with."""
    return name if "/" in name else f".github/workflows/{name}"


def runs(*paths):
    """Workflow runs by the file that started each, as the runs answer carries them."""
    return [{"path": full(path)} for path in paths]


def held(*names):
    """Runs GitHub holds for approval: completed, with no check run behind them."""
    return [
        {"path": full(name), "status": "completed", "conclusion": "action_required"}
        for name in names
    ]


class AuditTest(unittest.TestCase):
    """What each answer from the API means, with the clock held still."""

    def audit(self, pulls, runs_by_sha=None, landed=None, grace=30.0, details=None):
        """Run the audit against fake answers, with nothing read from the network."""
        runs_by_sha = runs_by_sha or {}
        landed = landed or {}
        details = details or {}

        def read_runs(repo, sha, token):
            answer = runs_by_sha.get(sha, runs())
            if isinstance(answer, Exception):
                raise answer
            return answer

        def read_head(repo, sha, token):
            answer = landed.get(sha, AT)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def read_pull(repo, number, token):
            answer = details.get(
                number, {"mergeable": True, "mergeable_state": "clean"}
            )
            if isinstance(answer, Exception):
                raise answer
            return answer

        return pr_runs.audit(
            "owner/name",
            None,
            {
                "read_pulls": lambda repo, token: pulls,
                "read_runs": read_runs,
                "read_head": read_head,
                "read_pull": read_pull,
                "grace": grace,
                "at": AT,
            },
        )

    def test_a_head_that_started_both_gate_workflows_is_not_a_finding(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: runs("ci.yml", "pin-review.yml", "codeql.yml")}
        )
        self.assertEqual((count, findings, early, unknown), (1, [], [], []))

    def test_a_head_that_started_only_ci_is_a_finding(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: runs("ci.yml")}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual(finding["missing"], (full("pin-review.yml"),))
        self.assertEqual(finding["waiting"], ())
        self.assertEqual(finding["other"], ())

    def test_a_head_that_started_only_pin_review_is_a_finding(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: runs("pin-review.yml")}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(findings[0]["missing"], (full("ci.yml"),))

    def test_other_workflow_runs_do_not_make_the_gate(self):
        count, findings, early, unknown = self.audit(
            [pull()],
            {SHA: runs("codeql.yml", "security-scan.yml", "codeql.yml")},
            {SHA: AT.replace(hour=9)},
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(
            findings[0]["other"], (full("codeql.yml"), full("security-scan.yml"))
        )

    def test_a_head_with_no_run_past_the_grace_is_a_finding(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: runs()}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(len(findings), 1)
        finding = findings[0]
        self.assertEqual((finding["number"], finding["branch"], finding["sha"]), (318, "topic", SHA))
        self.assertAlmostEqual(finding["age"], 180.0)
        self.assertEqual(finding["landed"], AT.replace(hour=9))
        self.assertEqual(finding["missing"], pr_runs.GATE_WORKFLOWS)
        self.assertFalse(finding["conflict"])

    def test_a_head_whose_branch_has_conflicts_is_marked_conflicted(self):
        count, findings, early, unknown = self.audit(
            [pull()],
            {SHA: runs()},
            {SHA: AT.replace(hour=9)},
            details={318: {"mergeable": False, "mergeable_state": "dirty"}},
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(len(findings), 1)
        self.assertTrue(findings[0]["conflict"])

    def test_a_dirty_merge_state_alone_marks_a_conflict(self):
        count, findings, early, unknown = self.audit(
            [pull()],
            {SHA: runs()},
            {SHA: AT.replace(hour=9)},
            details={318: {"mergeable": None, "mergeable_state": "dirty"}},
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertTrue(findings[0]["conflict"])

    def test_a_merge_state_that_cannot_be_read_leaves_the_pull_request_unknown(self):
        error = pr_runs.ReadError("HTTP 403 reading pull request #318")
        count, findings, early, unknown = self.audit(
            [pull()],
            {SHA: runs()},
            {SHA: AT.replace(hour=9)},
            details={318: error},
        )
        self.assertEqual((count, findings, early), (1, [], []))
        self.assertEqual(unknown, [str(error)])

    def test_a_head_inside_the_grace_is_early_and_not_a_finding(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: runs("ci.yml")}, {SHA: AT.replace(minute=45, hour=11)}
        )
        self.assertEqual((count, findings, unknown), (1, [], []))
        self.assertEqual(len(early), 1)
        self.assertEqual(early[0][0], 318)
        self.assertAlmostEqual(early[0][3], 15.0)

    def test_a_gate_run_held_for_approval_is_not_started(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: held("ci.yml")}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        finding = findings[0]
        self.assertEqual(finding["missing"], pr_runs.GATE_WORKFLOWS)
        self.assertEqual(finding["waiting"], (full("ci.yml"),))

    def test_both_gate_runs_held_for_approval_are_a_finding(self):
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: held("ci.yml", "pin-review.yml")}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(findings[0]["waiting"], pr_runs.GATE_WORKFLOWS)

    def test_a_held_run_beside_a_started_one_names_only_the_held_workflow(self):
        count, findings, early, unknown = self.audit(
            [pull()],
            {SHA: runs("ci.yml") + held("pin-review.yml")},
            {SHA: AT.replace(hour=9)},
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        finding = findings[0]
        self.assertEqual(finding["missing"], (full("pin-review.yml"),))
        self.assertEqual(finding["waiting"], (full("pin-review.yml"),))

    def test_an_approval_that_started_one_run_clears_a_stranded_held_one(self):
        count, findings, early, unknown = self.audit(
            [pull()],
            {SHA: held("ci.yml") + runs("ci.yml", "pin-review.yml")},
        )
        self.assertEqual((count, findings, early, unknown), (1, [], [], []))

    def test_a_status_of_action_required_is_a_held_run(self):
        answer = [
            {"path": full("ci.yml"), "status": "action_required", "conclusion": None},
            {"path": full("pin-review.yml")},
        ]
        count, findings, early, unknown = self.audit(
            [pull()], {SHA: answer}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, early, unknown), (1, [], []))
        self.assertEqual(findings[0]["waiting"], (full("ci.yml"),))

    def test_a_draft_is_not_judged(self):
        count, findings, early, unknown = self.audit(
            [pull(draft=True)], {SHA: runs()}, {SHA: AT.replace(hour=9)}
        )
        self.assertEqual((count, findings, early, unknown), (0, [], [], []))

    def test_a_read_that_cannot_answer_leaves_that_pull_request_unknown(self):
        error = pr_runs.ReadError("HTTP 403 reading the runs")
        count, findings, early, unknown = self.audit([pull()], {SHA: error})
        self.assertEqual((count, findings, early), (1, [], []))
        self.assertEqual(unknown, [str(error)])

    def test_a_listing_that_cannot_answer_reads_nothing(self):
        def broken(repo, token):
            raise pr_runs.ReadError("HTTP 403 reading the pull requests")

        count, findings, early, unknown = pr_runs.audit(
            "owner/name", None, {"read_pulls": broken, "at": AT}
        )
        self.assertEqual((count, findings, early), (0, [], []))
        self.assertEqual(unknown, ["HTTP 403 reading the pull requests"])

    def test_a_head_with_no_readable_date_is_unknown(self):
        error = pr_runs.ReadError("the API answered for the head with no commit date")
        count, findings, early, unknown = self.audit([pull()], {SHA: runs()}, {SHA: error})
        self.assertEqual((count, findings, early), (1, [], []))
        self.assertEqual(unknown, [str(error)])


def finding(
    number=7,
    branch="topic",
    sha=SHA,
    age=60.0,
    landed=None,
    missing=None,
    waiting=(),
    other=(),
    conflict=False,
):
    """One reported head, as `audit()` hands it to the report."""
    return {
        "number": number,
        "branch": branch,
        "sha": sha,
        "age": age,
        "landed": landed or AT.replace(hour=9),
        "missing": missing or pr_runs.GATE_WORKFLOWS,
        "waiting": tuple(waiting),
        "other": tuple(other),
        "conflict": conflict,
    }


class ReportTest(unittest.TestCase):
    """What the log says, which is what the workflow's issue step reads."""

    def report(self, findings, early=(), unknown=()):
        """Capture the report's output, with no step summary beside it."""
        held = os.environ.pop(pr_runs.STEP_SUMMARY, None)
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = pr_runs.report(1, list(findings), list(early), list(unknown))
        finally:
            if held is not None:
                os.environ[pr_runs.STEP_SUMMARY] = held
        return status, out.getvalue()

    def test_a_stalled_head_prints_the_line_the_workflow_greps(self):
        status, out = self.report([finding(age=180.0)])
        self.assertEqual(status, 0)
        self.assertIn("stalled: pull request #7 (topic) at 584658e", out)
        self.assertIn("has no run of ci.yml or pin-review.yml 3.0h after", out)
        self.assertIn("2026-12-10T09:00:00Z", out)
        self.assertIn("it has no workflow run at all", out)
        self.assertIn("Push a commit to that branch (an empty one is enough)", out)
        self.assertIn("`pin-review.yml` has no `workflow_dispatch`", out)
        self.assertIn("::warning title=pull request whose head cannot report", out)
        self.assertIn("state: complete", out)

    def test_a_conflicting_head_names_resolving_conflicts_as_the_repair(self):
        status, out = self.report([finding(conflict=True)])
        self.assertEqual(status, 0)
        self.assertIn("its branch has merge conflicts with `main`", out)
        self.assertIn("GitHub does not start `pull_request` workflows", out)
        self.assertIn(
            "Resolve the merge conflicts with `main` (merge `main` into that branch or "
            "rebase it)",
            out,
        )
        self.assertIn("an empty commit does not start the workflows", out)
        self.assertNotIn("Push a commit to that branch", out)

    def test_a_conflicting_head_names_conflicts_before_an_approval(self):
        status, out = self.report(
            [
                finding(
                    missing=(full("pin-review.yml"),),
                    waiting=(full("pin-review.yml"),),
                    conflict=True,
                )
            ]
        )
        self.assertEqual(status, 0)
        self.assertIn("Resolve the merge conflicts with `main`", out)
        self.assertNotIn("Approve the run", out)

    def test_a_head_whose_runs_are_other_workflows_names_them(self):
        status, out = self.report([finding(other=(full("codeql.yml"),))])
        self.assertEqual(status, 0)
        self.assertIn(
            "its 1 workflow run(s) came from other workflows (codeql.yml)", out
        )

    def test_a_head_that_started_only_one_gate_workflow_names_the_other(self):
        status, out = self.report(
            [finding(missing=(full("pin-review.yml"),))]
        )
        self.assertEqual(status, 0)
        self.assertIn("has a run of ci.yml but no run of pin-review.yml", out)
        self.assertIn("required checks in pin-review.yml", out)
        self.assertIn("Push a commit to that branch", out)
        self.assertNotIn("Resolve the merge conflicts", out)

    def test_a_held_run_names_the_approval_as_the_repair(self):
        status, out = self.report(
            [finding(missing=(full("pin-review.yml"),), waiting=(full("pin-review.yml"),))]
        )
        self.assertEqual(status, 0)
        self.assertIn("a run of ci.yml but its pin-review.yml run waiting for approval", out)
        self.assertIn("pull request from a fork", out)
        self.assertIn("Checks page (Approve and run)", out)
        self.assertIn("later runs on that branch start without approval", out)
        self.assertNotIn("Push a commit", out)

    def test_one_held_run_and_one_absent_run_names_both(self):
        status, out = self.report(
            [finding(missing=pr_runs.GATE_WORKFLOWS, waiting=(full("ci.yml"),))]
        )
        self.assertEqual(status, 0)
        self.assertIn(
            "has its ci.yml run waiting for approval and no run of pin-review.yml", out
        )

    def test_a_clean_read_prints_ok_and_complete(self):
        status, out = self.report([])
        self.assertEqual(status, 0)
        self.assertIn("started both ci.yml and pin-review.yml", out)
        self.assertIn("no gate run waits for approval", out)
        self.assertIn("state: complete", out)

    def test_a_read_that_could_not_answer_ends_incomplete(self):
        status, out = self.report([], unknown=["HTTP 403 reading the runs"])
        self.assertEqual(status, 0)
        self.assertIn("unknown: HTTP 403 reading the runs", out)
        self.assertIn("state: incomplete", out)
        self.assertNotIn("state: complete", out)

    def test_an_early_head_is_printed_and_not_stalled(self):
        status, out = self.report([], early=[(5, "topic", SHA, 4.0)])
        self.assertEqual(status, 0)
        self.assertIn(
            "early: pull request #5 (topic) at 584658e has not started both ci.yml and "
            "pin-review.yml yet",
            out,
        )
        self.assertNotIn("stalled: ", out)
        self.assertIn("state: complete", out)


class ShapeTest(unittest.TestCase):
    """The small readings the audit depends on."""

    def test_run_path_reads_the_workflow_and_survives_a_missing_one(self):
        self.assertEqual(
            pr_runs.run_path({"path": ".github/workflows/ci.yml"}),
            ".github/workflows/ci.yml",
        )
        self.assertEqual(pr_runs.run_path({"path": None}), "")
        self.assertEqual(pr_runs.run_path({}), "")

    def test_has_conflicts_reads_false_mergeable_or_dirty_state(self):
        self.assertTrue(
            pr_runs.has_conflicts({"mergeable": False, "mergeable_state": "dirty"})
        )
        self.assertTrue(
            pr_runs.has_conflicts({"mergeable": True, "mergeable_state": "dirty"})
        )
        self.assertFalse(
            pr_runs.has_conflicts({"mergeable": True, "mergeable_state": "clean"})
        )
        self.assertFalse(
            pr_runs.has_conflicts({"mergeable": None, "mergeable_state": None})
        )
        self.assertFalse(pr_runs.has_conflicts({}))
        self.assertFalse(pr_runs.has_conflicts(None))

    def test_a_run_is_held_only_by_the_approval_word(self):
        self.assertTrue(pr_runs.awaiting_approval({"conclusion": "action_required"}))
        self.assertTrue(pr_runs.awaiting_approval({"status": "action_required"}))
        self.assertFalse(pr_runs.awaiting_approval({"conclusion": "success"}))
        self.assertFalse(pr_runs.awaiting_approval({"status": "completed"}))
        self.assertFalse(pr_runs.awaiting_approval({}))

    def test_gate_state_counts_a_workflow_once_any_run_started(self):
        started, waiting = pr_runs.gate_state(
            held("ci.yml") + runs("ci.yml", "codeql.yml")
        )
        self.assertEqual((started, waiting), ({full("ci.yml")}, set()))

    def test_the_gate_is_the_two_workflows_every_required_check_runs_in(self):
        self.assertEqual(
            pr_runs.GATE_WORKFLOWS,
            (".github/workflows/ci.yml", ".github/workflows/pin-review.yml"),
        )


if __name__ == "__main__":
    unittest.main()
