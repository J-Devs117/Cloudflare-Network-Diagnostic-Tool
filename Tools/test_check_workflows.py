#!/usr/bin/env python3
"""Self-test for the rules in Tools/check-workflows.py.

Each rule is pinned against a failure GitHub reports as nothing: a trigger that skips a
pull request based anywhere but `main`, a job that inherits the six-hour default, a
`uses:` that can move under a commit that already passed, a `uses:` the repository's
Actions allow-list would refuse at startup — a container image, an action from a third
party, or a local path that is not a file under `.github/` — which creates no job at all,
a continuation character
followed by whitespace, a `concurrency.group` keyed on the ref, which the next push or
dispatch replaces so a waiting run is cancelled unseen, and a `copilot-setup-steps` file,
job or step list that disappeared, or that only prints or checks out, which Copilot reads
and GitHub runs anyway, and a scheduled `macos.yml` that lost a trigger or its call to
the shared checks, or a
`core-checks.yml` that stopped being callable or lost one of its six checks, which no push
would report because the workflow gates nothing, and a `ci.yml` or `release.yml` that calls
the macOS workflow, runs a job on a macOS runner — directly, through a matrix value or
through an expression nothing here can resolve — or waits on that workflow with
`on: workflow_run`, any of which would put the capacity back in the gate it was moved out
of, and a bash `run:` block that pipes `gh` — or another command whose failure the step
exists to report — into a second command without pipefail, where the pipeline reports that
command's status and a failed lookup reads as an empty result, while the
same pipeline under `set -o pipefail` or `shell: bash` passes, and a `release.yml` that
stops dispatching the verifier for the tag it publishes — or dispatches another workflow,
without the tag, on the tag's own copy, ahead of the publish, or from a job that grants no
`actions: write`, since GitHub starts no workflow from an event the publishing token
creates — while the publish-then-dispatch pair passes, and each scheduled
audit — the pin audit, the ruleset audit and the main-health audit — which must keep a daily
cron, a
push trigger that reaches `main` (a dropped one, one filtered to another branch and one
filtered away from `main` each fail, as does a glob whose later `!main` excludes it or a
filter on tags alone, a `paths:` or `paths-ignore:` filter that can skip a merge, and a
`push:` that is neither a mapping nor null, while a bare `push:`, a glob covering it, a `+`
quantifier
naming it and a re-inclusion after an exclusion pass),
`workflow_dispatch`, a timeout, its token, a step that invokes its script, and one issue
whose title lives in the job-level `AUDIT_ISSUE`: a dropped reporter or closer, a reporter
without `if: failure()`, a closer without `if: success()`, a missing `GH_TOKEN` or
`set -o pipefail`, and a reporter that names no `GH_REPO` or one from another context each
fail, because a failure there is only a red scheduled row, and so do
 the lookups that are not exactly the one pinned line — a dropped or at-the-default
`--limit`, a second lookup, a command wrapped over two lines, or a comment naming `gh issue
list` — and a reporter that does not cap what it quotes through `Tools/cap-issue-body.sh`,
since GitHub refuses a body past 65,536 characters with a 422 that files nothing,
and each audit's drill — the dispatch-only step that exercises its issue steps from
canned output — which must be gated on a `boolean` input defaulting to false, write a
`FAIL` line to the log its reporter reads, and never be the gate on the audit step
itself, since a drill the schedule can reach would file and close an issue nightly, one
that writes elsewhere exercises the reporter's branch for an audit that printed nothing,
and one the audit is gated on would let a dispatch skip the read, and whose reporter must
ask the input before it prints the wording a real failure uses, or a drilled run files an
issue claiming a check that never ran had failed, and that wording must still be printed,
since a reworded sentence would leave the ordering with nothing to compare and let it pass
by finding nothing, and the ruleset audit's body, which is composed in a Tools script: the
step must run it and pass each drill input, and each drill's sentence must sit inside the
branch that drill reaches, with a case for a dropped branch, a moved sentence and a branch
that reads no flag, and the ruleset audit's two shape drills — one that leaves the reporter
no log at all, one that leaves a traceback naming no check — each of which must write the
shape its branch is for (no log, or a log with no `FAIL: ` line), never gate the audit step,
and print the sentence saying the failure was asked for inside that branch rather than in
the claim branch, where it would still print for a real failure,
and a pin review whose check is required on `main`: a trigger-level `paths` filter
fails because GitHub then
creates no run at all for a pull request that changes anything else, while the filter
inside the job — a step output the audit is gated on, in a job named for the required
check — passes, and a `security-scan.yml` whose guard step stops naming one of the three
files it diffs, or whose comparison runs the base branch's checker without
`--report-only`, each fail, while the shipped workflow passes, and a step that reads
`github.base_ref` whose
`if:` does not hold it to a pull request — no limit at all, a disjunction, a negation, an
ordering, a second event beside the pull request, a comparison taken of the bracketed
guard, a read in `with:` or one in the `if:` — while a step limited to a pull request, one
with the comparison reversed, one that reads it by index, one naming it only in a message
and every shipped workflow pass, and the checks `main`
requires from `ci.yml`: a `paths`,
`paths-ignore` or `types` filter on its trigger, a matrix leg renamed, dropped or added, a
required job renamed or removed, a job that gained an `if:` and a renamed job in
`core-checks.yml` each fail, while the five jobs and their two legs pass, and the daily
schedule on `ci.yml` that judges a tip nothing else touches: a dropped cron and a cron that
does not fire every day each fail, while the shipped one passes, and `codeql.yml`'s weekly
schedule, which the audit watch can only report once it has fired: a dropped cron, one due
monthly and one restricted to a single month each fail, while the shipped weekly cron and a
daily one pass.
and the hand-only repair that starts a stale audit: a `schedule` or `push` trigger fails
because it would dispatch without being asked, a missing `actions: write` or a command
without its flag fails because a hand dispatch would then repair nothing, and the write
scope or the flag moving into `ci.yml` fails because a required check that runs for every
pull request must not hold a token that starts runs, while the shipped workflow
passes.A step in a job that waits on other jobs and `if: always()` started is held
to what it
waits on too: a guard on `failure()` or `success()` fails, since both report that job's
own status, which `always()` leaves green, so the step is skipped on the run it exists for
or runs when it should not, while a guard reading `needs.<job>.result`, a job with `needs`
but no `always()` and a job `always()` starts with no `needs` all stay quiet,
and a key GitHub does not read at the level it is written — the top level, a job or a
step — which parses, starts the workflow, and holds a step or a setting that is not
there, while every key GitHub reads at its own level stays quiet, and a key a mapping
writes twice, which the loader drops without a word, reported at the line of the repeat.

Both halves are asserted for every rule — a break that must fail
and a sound workflow that must stay quiet — so a change that stops a rule firing, or
makes it fire on a workflow GitHub would run fine, fails this test.

    python3 Tools/test_check_workflows.py

Stdlib only. The tool imports PyYAML inside main(), so every rule here runs without it;
only the tests that read a file's node tree — the duplicate-key rule and the shipped-tree
runs — need it, and skip without.
"""

import ast
import calendar
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TOOL = pathlib.Path(__file__).resolve().parent / "check-workflows.py"
# The rules import nothing, but main() imports PyYAML, so the run-it-for-real test below
# skips on a host that lacks it rather than failing for the wrong reason.
HAVE_YAML = importlib.util.find_spec("yaml") is not None
SPEC = importlib.util.spec_from_file_location("check_workflows", TOOL)
check_workflows = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_workflows)

# The lookup line every issue step carries, and the cap a reporter that writes its own body
# applies to what it quotes: both are pinned whole in `Tools/check-workflows.py`, so the
# fixtures carry them word for word.
LOOKUP = check_workflows.ISSUE_LOOKUP
MISS = check_workflows.ISSUE_MISS_LOGINS
DRILL_ISSUE = "Audit drill: nothing was judged"
CAP = (
    "if [ -f " + check_workflows.ISSUE_CAP + " ]; then\n"
    "  detail=$(printf '%s\\n' \"$detail\" | sh " + check_workflows.ISSUE_CAP + ")\n"
    "fi\n"
)

def audit_run(script):
    """The audit step's observation time lines and the command that runs the audit."""
    return "\n".join(check_workflows.AUDIT_OBSERVED_AT) + "\n" + f"python {script}"


def read_runs_helper():
    """The closer comparison helper, read helper, post-close retry and definitions."""
    return (
        "\n".join(check_workflows.ISSUE_NEWER_FUNCTION)
        + "\n"
        + check_workflows.ISSUE_RUN_ATTEMPT
        + "\n"
        + check_workflows.ISSUE_OBSERVED_AT
        + "\n"
        + "read_runs() {\n"
        '  body=$(gh issue view "$1" --json body --jq \'.body\') || return 1\n'
        '  comments=$(gh api --paginate "repos/${{ github.repository }}/issues/$1/comments" '
        "--jq '.[] | " + check_workflows.ISSUE_APP_COMMENT_FILTER + "') || return 1\n"
        "  " + check_workflows.ISSUE_LAST_RUN + "\n"
        "}\n"
        + "\n".join(check_workflows.ISSUE_READ_AFTER_CLOSE_LINES)
        + "\n"
    )


def reporter_reconcile():
    """The reporter's post-write reconciliation helper."""
    return "\n".join(check_workflows.ISSUE_RECONCILE_LINES) + "\n"


def body_refresh(path):
    """The lines a reporter uses to replace an open body when its findings differ.

    The findings are the lines the body quotes, and the marker names this run. A newer
    marker on the open issue stops an older run from replacing it; otherwise the body is
    replaced only when the findings differ. A matching set records this run as a failure
    marker comment, so an older run cannot overwrite newer findings while refreshing it.
    """
    return (
        reporter_reconcile()
        + "\n"
        + MISS
        + "\n"
        f"findings=$(sed -n 's/^    //p' {path})\n"
        "run_id=${{ github.run_id }}\n"
        "  " + check_workflows.ISSUE_RUN_ATTEMPT + "\n"
        "  " + check_workflows.ISSUE_OBSERVED_AT + "\n"
        "  " + check_workflows.ISSUE_RUN_MARKER + "\n"
        'if [ -z "$number" ]; then\n'
        f'  gh issue create --title "$AUDIT_ISSUE" --body-file {path}\n'
        "else\n"
        "  " + check_workflows.ISSUE_BODY_READ + "\n"
        "  " + check_workflows.ISSUE_OPEN_BODY + "\n"
        "  " + check_workflows.ISSUE_BODY_KEY + "\n"
        "  " + check_workflows.ISSUE_BODY_RUN + "\n"
        "  " + check_workflows.ISSUE_BODY_AT + "\n"
        "  " + check_workflows.ISSUE_BODY_ATTEMPT + "\n"
        "  " + check_workflows.ISSUE_BODY_OLDER_GUARD + "\n"
        "    printf 'a newer run already wrote this issue, so this body stays as it is\\n'\n"
        "  else\n"
        "    " + check_workflows.ISSUE_BODY_DIFFERS + "\n"
        f'      gh issue edit "$number" --body-file {path}\n'
        "      " + check_workflows.ISSUE_RECONCILE_CALL + "\n"
        "    " + check_workflows.ISSUE_BODY_MARKER_ABSENT + "\n"
        "      " + check_workflows.ISSUE_BODY_MARKER_COMMENT + "\n"
        "      " + check_workflows.ISSUE_RECONCILE_CALL + "\n"
        "    fi\n"
        "  fi\n"
        "fi"
    )


SHA = "a" * 40
DIGEST = "b" * 64


def quiet(call, *args, **kwargs):
    """Run a rule without its `ok ...` line landing in the test output."""
    with contextlib.redirect_stdout(io.StringIO()):
        call(*args, **kwargs)


def document(run, shell=None, runs_on="ubuntu-latest"):
    step = {"name": "probe", "run": run}
    if shell:
        step["shell"] = shell
    return {"jobs": {"probe": {"runs-on": runs_on, "steps": [step]}}}


class ContinuationRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, run, shell=None, runs_on="ubuntu-latest"):
        quiet(check_workflows.check_continuations, "probe.yml", document(run, shell, runs_on))
        return check_workflows.problems

    def assert_quiet(self, run, **kwargs):
        self.assertEqual(self.failures(run, **kwargs), [])

    def test_heredoc_body_is_literal(self):
        self.assert_quiet("cat > notes.txt <<'EOF'\nC:\\Program Files\\ \nEOF\necho done")

    def test_trailing_comment_is_literal(self):
        self.assert_quiet("echo hi  # C:\\Users\\ \necho done")

    def test_multiline_quoted_string_is_literal(self):
        self.assert_quiet('echo "line one\ntwo \\ \nthree"')

    def test_pwsh_here_string_is_literal(self):
        self.assert_quiet(
            "Set-Content -Path out.txt -Value @'\nkeep this ` \n'@",
            shell="pwsh",
            runs_on="windows-latest",
        )

    def test_bash_break_is_reported(self):
        problems = self.failures("echo one \\ \n  two")
        self.assertEqual(len(problems), 1)
        self.assertIn("line 1", problems[0])
        self.assertIn("bash", problems[0])

    def test_pwsh_break_is_reported(self):
        problems = self.failures("Write-Host one ` \n  two", shell="pwsh", runs_on="windows-latest")
        self.assertEqual(len(problems), 1)
        self.assertIn("line 1", problems[0])
        self.assertIn("pwsh", problems[0])

    def test_break_after_a_heredoc_is_reported(self):
        problems = self.failures("cat > f.txt <<EOF\nbody\nEOF\necho one \\ \n  two")
        self.assertEqual(len(problems), 1)
        self.assertIn("line 4", problems[0])

    def test_other_shell_has_no_continuation_to_lose(self):
        self.assert_quiet("echo one \\ \n  two", shell="python {0}")


class TriggerRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_triggers, "probe.yml", data)
        return check_workflows.problems

    def workflow(self, spec):
        return {"on": spec, "jobs": {"probe": {"runs-on": "ubuntu-latest"}}}

    def assert_sound(self, spec):
        self.assertEqual(self.failures(self.workflow(spec)), [])

    def assert_fails(self, spec, expected):
        problems = self.failures(self.workflow(spec))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_empty_pull_request_passes(self):
        self.assert_sound({"pull_request": None})

    def test_empty_pull_request_mapping_passes(self):
        self.assert_sound({"pull_request": {}})

    def test_event_list_passes(self):
        self.assert_sound(["push", "pull_request"])

    def test_yaml_boolean_on_key_is_read(self):
        # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
        data = {True: {"pull_request": None}, "jobs": {"probe": {"runs-on": "ubuntu-latest"}}}
        self.assertEqual(self.failures(data), [])

    def test_branches_filter_fails(self):
        self.assert_fails({"pull_request": {"branches": ["main"]}}, "branches")

    def test_branches_ignore_filter_fails(self):
        self.assert_fails({"pull_request": {"branches-ignore": ["main"]}}, "branches-ignore")

    def test_missing_pull_request_fails(self):
        self.assert_fails({"push": {"branches": ["main"]}}, "does not trigger on pull_request")

    def test_missing_on_block_fails(self):
        problems = self.failures({"jobs": {"probe": {"runs-on": "ubuntu-latest"}}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no on: trigger block", problems[0])

    def test_on_must_be_a_mapping_or_event(self):
        self.assert_fails(42, "must be a mapping")

    def test_pull_request_config_must_be_empty_or_mapping(self):
        self.assert_fails({"pull_request": "main"}, "must be empty or a mapping")


class TimeoutRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, jobs):
        quiet(check_workflows.check_timeouts, "probe.yml", {"jobs": jobs})
        return check_workflows.problems

    def job(self, **fields):
        base = {"runs-on": "ubuntu-latest", "steps": [{"run": "echo ok"}]}
        base.update(fields)
        return base

    def test_positive_timeout_passes(self):
        self.assertEqual(self.failures({"probe": self.job(**{"timeout-minutes": 15})}), [])

    def test_missing_timeout_fails(self):
        problems = self.failures({"probe": self.job()})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no timeout-minutes", problems[0])

    def test_zero_timeout_fails(self):
        problems = self.failures({"probe": self.job(**{"timeout-minutes": 0})})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("positive whole number", problems[0])

    def test_negative_timeout_fails(self):
        problems = self.failures({"probe": self.job(**{"timeout-minutes": -5})})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("positive whole number", problems[0])

    def test_boolean_timeout_fails(self):
        problems = self.failures({"probe": self.job(**{"timeout-minutes": True})})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("positive whole number", problems[0])

    def test_string_timeout_fails(self):
        problems = self.failures({"probe": self.job(**{"timeout-minutes": "15"})})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("positive whole number", problems[0])

    def test_reusable_workflow_job_is_skipped(self):
        call = {"uses": f"org/repo/.github/workflows/ci.yml@{SHA}"}
        self.assertEqual(self.failures({"call": call}), [])

    def test_no_jobs_fails(self):
        problems = self.failures({})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no jobs mapping", problems[0])

    def test_job_must_be_a_mapping(self):
        problems = self.failures({"probe": "oops"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("must be a mapping", problems[0])


class NeedsGuardRule(unittest.TestCase):
    """A step in a job that waits on jobs and `always()` started reads their results."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_needs_guards, "probe.yml", data)
        return check_workflows.problems

    def workflow(self, guard=None, job_if="always()", needs="build", steps=None):
        waiting = {"runs-on": "ubuntu-latest"}
        if needs is not None:
            waiting["needs"] = needs
        if job_if is not None:
            waiting["if"] = job_if
        waiting["steps"] = (
            steps
            if steps is not None
            else [{"name": "file", "if": guard, "run": "echo ok"}]
        )
        return {
            "jobs": {
                "build": {"runs-on": "ubuntu-latest", "steps": [{"run": "echo ok"}]},
                "report": waiting,
            }
        }

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_a_failure_guard_fails(self):
        self.assert_fails(self.workflow("${{ failure() }}"), "needs.<job>.result")

    def test_a_success_guard_fails(self):
        self.assert_fails(self.workflow("${{ success() }}"), "always()")

    def test_both_functions_in_one_guard_fail_once(self):
        problems = self.failures(self.workflow("${{ failure() || success() }}"))
        self.assertEqual(len(problems), 1, problems)

    def test_a_guard_with_a_space_before_the_parens_is_read(self):
        self.assert_fails(self.workflow("${{ failure () }}"), "needs.<job>.result")

    def test_the_failure_result_guard_passes(self):
        self.assertEqual(
            self.failures(self.workflow("${{ needs.build.result == 'failure' }}")), []
        )

    def test_the_success_results_guard_passes(self):
        self.assertEqual(
            self.failures(self.workflow("${{ needs.build.result == 'success' }}")), []
        )

    def test_needs_without_always_passes(self):
        self.assertEqual(
            self.failures(self.workflow("${{ failure() }}", job_if=None)), []
        )

    def test_an_if_without_always_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow("${{ success() }}", job_if="github.event_name == 'push'")
            ),
            [],
        )

    def test_always_without_needs_passes(self):
        self.assertEqual(
            self.failures(self.workflow("${{ failure() }}", needs=None)), []
        )

    def test_a_step_outcome_guard_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow("${{ steps.probe.outcome == 'failure' }}")
            ),
            [],
        )

    def test_an_empty_needs_list_passes(self):
        self.assertEqual(
            self.failures(self.workflow("${{ success() }}", needs=[])), []
        )

    def test_every_offending_step_is_reported(self):
        problems = self.failures(
            self.workflow(
                steps=[
                    {"name": "file", "if": "${{ failure() }}", "run": "echo ok"},
                    {"name": "close", "if": "${{ success() }}", "run": "echo ok"},
                ]
            )
        )
        self.assertEqual(len(problems), 2, problems)

    def test_a_job_without_steps_passes(self):
        self.assertEqual(self.failures(self.workflow(steps=[])), [])

    def test_no_jobs_fails(self):
        problems = self.failures({"jobs": {}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no jobs mapping", problems[0])

    @unittest.skipUnless(HAVE_YAML, "the shipped workflow is parsed from disk")
    def test_the_shipped_workflow_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / check_workflows.VERIFY_WORKFLOW
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(self.failures(data), [])


class SuiteRunnerRule(unittest.TestCase):
    """`Tools/run-tests.py` runs the suite by discovery, and nobody keeps a second list."""

    # One file left elsewhere, with a reason, as the runner's own table writes it.
    RUNNER = 'NOT_HERE = {"check-net.py": "asks the network; the audit runs it"}\n'
    # The documents a reader follows: the runner, not a list of the suite.
    GUIDE = "Run `python3 Tools/run-tests.py` for the suite.\n"
    # One entry the fixture workflow can carry, so a test states the exception it means
    # rather than reading the shipped table against a tree with no release workflow.
    RECHECKS = {"ci.yml": {"test_pre_push.py": "re-runs the read on Windows"}}

    def setUp(self):
        check_workflows.problems.clear()

    def tree(self, runner=RUNNER, files=("test_a.py", "check-version.py", "test_pre_push.py"), runner_file=True, guide=GUIDE, readme=GUIDE, contributing=GUIDE):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        tools = pathlib.Path(root.name) / "Tools"
        tools.mkdir()
        if runner_file:
            (tools / "run-tests.py").write_text(runner, encoding="utf-8")
            (tools / "check-net.py").write_text("", encoding="utf-8")
        for name in files:
            (tools / name).write_text("", encoding="utf-8")
        if guide is not None:
            guide_file = pathlib.Path(root.name) / ".github" / "copilot-instructions.md"
            guide_file.parent.mkdir()
            guide_file.write_text(guide, encoding="utf-8")
        if readme is not None:
            (pathlib.Path(root.name) / "README.md").write_text(readme, encoding="utf-8")
        if contributing is not None:
            (pathlib.Path(root.name) / "CONTRIBUTING.md").write_text(
                contributing, encoding="utf-8"
            )
        return pathlib.Path(root.name)

    def problems_for(self, root, run="python Tools/run-tests.py", rechecks=None):
        # No entry unless a test asks for one: the exception is what lets a hand-run file
        # stay in a workflow, so it is stated per test rather than left in the fixture.
        with mock.patch.dict(
            check_workflows.RECHECKS, rechecks or {}, clear=True
        ):
            quiet(
                check_workflows.check_suite_runner,
                {"ci.yml": document(run)},
                root,
            )
        return check_workflows.problems

    def test_a_discovered_file_and_the_runner_step_pass(self):
        self.assertEqual(self.problems_for(self.tree()), [])

    def test_a_missing_runner_fails(self):
        problems = self.problems_for(self.tree(runner_file=False))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Tools/run-tests.py is missing", problems[0])

    def test_no_step_running_the_runner_fails(self):
        problems = self.problems_for(self.tree(), "python Tools/validate-json.py .")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step runs Tools/run-tests.py", problems[0])

    def test_no_table_at_all_says_the_table_is_missing(self):
        root = self.tree(runner="FAMILIES = ('test_*.py', 'check-*.py')\n")
        problems = self.problems_for(root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("assigns no NOT_HERE table", problems[0])

    def test_a_table_that_is_not_a_literal_says_what_it_is(self):
        # "the table is missing" over a table that is right there sends the reader to add
        # a second one; the shape it actually has is what has to be reported.
        root = self.tree(runner="NOT_HERE = dict(skips)\n")
        problems = self.problems_for(root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("assigns NOT_HERE a call, not a dict literal", problems[0])
        self.assertNotIn("assigns no NOT_HERE table", problems[0])

    def test_a_table_of_the_wrong_type_says_which_type(self):
        root = self.tree(runner='NOT_HERE = ["check-net.py"]\n')
        problems = self.problems_for(root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("assigns NOT_HERE a list where a dict", problems[0])

    def test_an_empty_table_runs_every_file(self):
        root = self.tree(runner="NOT_HERE = {}\n")
        self.assertEqual(self.problems_for(root), [])

    def test_a_skip_without_a_reason_fails(self):
        root = self.tree(runner='NOT_HERE = {"check-net.py": "  "}\n')
        problems = self.problems_for(root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("leaves check-net.py elsewhere without saying why", problems[0])

    def test_a_skip_naming_a_file_that_is_not_there_fails(self):
        root = self.tree(runner='NOT_HERE = {"check-gone.py": "it moved"}\n')
        problems = self.problems_for(root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no such file", problems[0])

    def test_a_step_naming_a_suite_file_by_hand_fails(self):
        run = "python Tools/run-tests.py\npython Tools/test_a.py"
        problems = self.problems_for(self.tree(), run)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("runs Tools/test_a.py by hand", problems[0])

    def test_a_step_passing_its_own_argument_passes(self):
        run = "python Tools/run-tests.py\npython Tools/test_a.py --deep"
        self.assertEqual(self.problems_for(self.tree(), run), [])

    def test_a_step_rerunning_a_check_where_the_suite_cannot_passes(self):
        # The pre-push read fails on Windows and works on Linux, so `ci.yml` runs that one
        # file there. The reason is one line in RECHECKS rather than a second list of the
        # suite, and this pins the entry that makes the step legal.
        run = "python Tools/run-tests.py\npython Tools/test_pre_push.py"
        self.assertEqual(
            self.problems_for(self.tree(), run, rechecks=self.RECHECKS), []
        )

    def test_a_recheck_whose_workflow_dropped_the_step_fails(self):
        # The entry is the reason the step is legal, so a step removed from the workflow
        # leaves an entry that describes nothing and would let the file back in.
        problems = self.problems_for(self.tree(), rechecks=self.RECHECKS)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step in it runs Tools/test_pre_push.py", problems[0])

    def test_a_recheck_named_only_in_a_comment_fails(self):
        run = "python Tools/run-tests.py\n# python Tools/test_pre_push.py"
        problems = self.problems_for(self.tree(), run, rechecks=self.RECHECKS)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step in it runs Tools/test_pre_push.py", problems[0])

    def test_a_recheck_for_a_workflow_that_is_not_there_fails(self):
        entries = {"gone.yml": {"test_pre_push.py": "re-runs the read"}}
        problems = self.problems_for(self.tree(), rechecks=entries)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("holds no gone.yml", problems[0])

    def test_a_recheck_for_a_file_the_runner_does_not_have_fails(self):
        entries = {"ci.yml": {"check-gone.py": "re-runs it"}}
        problems = self.problems_for(self.tree(), rechecks=entries)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("which is not a file the runner has", problems[0])

    def test_a_comment_naming_a_file_is_not_a_step(self):
        run = "# python Tools/test_a.py\npython Tools/run-tests.py"
        self.assertEqual(self.problems_for(self.tree(), run), [])

    def test_a_guide_pointing_at_the_runner_passes(self):
        self.assertEqual(self.problems_for(self.tree()), [])

    def test_a_missing_guide_fails(self):
        problems = self.problems_for(self.tree(guide=None))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("copilot-instructions.md is missing", problems[0])

    def test_a_guide_that_never_names_the_runner_fails(self):
        # The list the agent follows is the one a check added tomorrow goes missing from,
        # so a guide naming some of the suite is not the same as one naming the runner.
        problems = self.problems_for(self.tree(guide="Run the checks in Tools.\n"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never names Tools/run-tests.py", problems[0])

    def test_a_guide_listing_a_suite_file_by_hand_fails(self):
        guide = "```bash\npython3 Tools/run-tests.py\npython3 Tools/test_a.py\n```\n"
        problems = self.problems_for(self.tree(guide=guide))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("line 3 runs Tools/test_a.py by hand", problems[0])

    def test_a_guide_passing_an_argument_of_its_own_passes(self):
        guide = "```bash\npython3 Tools/run-tests.py\npython3 Tools/test_a.py --deep\n```\n"
        self.assertEqual(self.problems_for(self.tree(guide=guide)), [])

    def test_a_guide_naming_a_file_the_runner_leaves_elsewhere_passes(self):
        guide = "python3 Tools/run-tests.py\npython3 Tools/check-net.py\n"
        self.assertEqual(self.problems_for(self.tree(guide=guide)), [])

    def test_a_readme_listing_a_suite_file_by_hand_fails(self):
        # README is the other list a reader follows, so it is held to the same shape.
        readme = "## Checks\n\n```bash\npython3 Tools/run-tests.py\npython3 Tools/check-version.py\n```\n"
        problems = self.problems_for(self.tree(readme=readme))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md: line 5 runs Tools/check-version.py by hand", problems[0])

    def test_a_readme_without_the_runner_fails(self):
        problems = self.problems_for(self.tree(readme="## Checks\n\nNone yet.\n"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md never names Tools/run-tests.py", problems[0])

    def test_a_missing_readme_fails(self):
        problems = self.problems_for(self.tree(readme=None))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md is missing", problems[0])

    def test_a_readme_argument_of_its_own_passes(self):
        readme = "python3 Tools/run-tests.py\npython3 Tools/check-version.py --all\n"
        self.assertEqual(self.problems_for(self.tree(readme=readme)), [])

    def test_contributing_listing_a_suite_file_by_hand_fails(self):
        contributing = "## Checks\n\npython3 Tools/run-tests.py\npython3 Tools/test_a.py\n"
        problems = self.problems_for(self.tree(contributing=contributing))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("CONTRIBUTING.md: line 4 runs Tools/test_a.py by hand", problems[0])

    def test_contributing_without_the_runner_fails(self):
        problems = self.problems_for(self.tree(contributing="## Checks\n\nNone yet.\n"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("CONTRIBUTING.md never names Tools/run-tests.py", problems[0])

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_tree_passes(self):
        import yaml

        root = pathlib.Path(__file__).resolve().parent.parent
        loaded = {
            path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
            for path in sorted((root / ".github" / "workflows").glob("*.yml"))
        }
        check_workflows.problems.clear()
        quiet(check_workflows.check_suite_runner, loaded)
        self.assertEqual(check_workflows.problems, [])


class SkippedAreRun(unittest.TestCase):
    """A skip's reason names a workflow, and that workflow has to run the file."""

    def setUp(self):
        check_workflows.problems.clear()

    def tree(self, table):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        tools = pathlib.Path(root.name) / "Tools"
        tools.mkdir()
        (tools / "run-tests.py").write_text(f"NOT_HERE = {table!r}\n", encoding="utf-8")
        return pathlib.Path(root.name)

    def failures(self, table, run="python Tools/run-tests.py", nowhere=None, extra=None):
        # The tree is a temp directory, so the shipped exceptions for files it does not
        # hold would each read as stale; each test states the ones it means to test.
        root = self.tree(table)
        loaded = {"ci.yml": document(run), **(extra or {})}
        with mock.patch.dict(
            check_workflows.NOT_IN_CI, nowhere or {}, clear=True
        ):
            quiet(check_workflows.check_skipped_are_run, loaded, root)
        return check_workflows.problems

    def test_a_skip_a_named_workflow_runs_passes(self):
        self.assertEqual(
            self.failures(
                {"check-net.py": "ci.yml runs it after the audit"},
                "python Tools/run-tests.py\npython Tools/check-net.py --live",
            ),
            [],
        )

    def test_a_skip_whose_workflow_dropped_the_step_fails(self):
        # "core-checks.yml runs it on both runtimes" reads the same after that job lost
        # the step, so the reason is held to that workflow's `run:` blocks instead.
        problems = self.failures({"check-net.py": "core-checks.yml runs it"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("which is not a workflow in .github/workflows", problems[0])

    def test_a_reason_naming_a_workflow_that_never_runs_it_fails(self):
        # The point of the rule: another workflow naming the file backs no claim, so a
        # reason that points at one which does not run it still fails.
        problems = self.failures(
            {"check-net.py": "audit.yml runs it"},
            "python Tools/run-tests.py\npython Tools/check-net.py --live",
            extra={"audit.yml": document("python Tools/run-tests.py")},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("that workflow's run: blocks never mention it", problems[0])
        self.assertIn("ci.yml mentions it, which is not the claim", problems[0])

    def test_a_reason_naming_no_workflow_fails(self):
        problems = self.failures(
            {"check-net.py": "the audit runs it"},
            "python Tools/run-tests.py\npython Tools/check-net.py --live",
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("its reason names no workflow", problems[0])

    def test_a_skip_named_only_in_a_comment_fails(self):
        problems = self.failures(
            {"check-net.py": "ci.yml runs it"},
            "# python Tools/check-net.py\npython Tools/run-tests.py",
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("that workflow's run: blocks never mention it", problems[0])

    def test_a_file_in_not_in_ci_passes(self):
        self.assertEqual(
            self.failures(
                {"check-image.py": "downloads a 25 MiB image"},
                nowhere={"check-image.py": "needs the network"},
            ),
            [],
        )

    def test_an_exception_the_workflows_contradict_fails(self):
        problems = self.failures(
            {"check-image.py": "downloads a 25 MiB image"},
            "python Tools/run-tests.py\npython Tools/check-image.py",
            nowhere={"check-image.py": "needs the network"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("but one does", problems[0])

    def test_an_exception_for_a_file_that_is_not_a_skip_fails(self):
        problems = self.failures(
            {"check-net.py": "ci.yml runs it"},
            "python Tools/run-tests.py\npython Tools/check-net.py",
            nowhere={"check-gone.py": "needs the network"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not a file Tools/run-tests.py leaves elsewhere", problems[0])

    def test_an_exception_without_a_reason_fails(self):
        problems = self.failures(
            {"check-net.py": "ci.yml runs it"},
            "python Tools/run-tests.py\npython Tools/check-net.py",
            nowhere={"check-net.py": "  "},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("as run nowhere without saying why", problems[0])

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_tree_passes(self):
        import yaml

        root = pathlib.Path(__file__).resolve().parent.parent
        loaded = {
            path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
            for path in sorted((root / ".github" / "workflows").glob("*.yml"))
        }
        check_workflows.problems.clear()
        quiet(check_workflows.check_skipped_are_run, loaded)
        self.assertEqual(check_workflows.problems, [])


class ToolsAreRun(unittest.TestCase):
    """Every Python file in Tools/ is a check, a skip, or named as not being one."""

    def setUp(self):
        check_workflows.problems.clear()

    def tree(self, table="{}", files=("test_a.py", "check-b.py", "helper.py")):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        tools = pathlib.Path(root.name) / "Tools"
        tools.mkdir()
        (tools / "run-tests.py").write_text(f"NOT_HERE = {table}\n", encoding="utf-8")
        for name in files:
            (tools / name).write_text("", encoding="utf-8")
        return pathlib.Path(root.name)

    def failures(self, table="{}", files=("test_a.py", "check-b.py", "helper.py"), not_checks=None):
        root = self.tree(table, files)
        with mock.patch.dict(
            check_workflows.NOT_CHECKS, not_checks or {}, clear=True
        ):
            quiet(check_workflows.check_every_tool_is_run, root)
        return check_workflows.problems

    def test_a_family_file_passes(self):
        self.assertEqual(
            self.failures(files=("test_a.py", "check-b.py")), []
        )

    def test_a_script_outside_the_families_fails(self):
        # The runner discovers by filename, so this file is run by nothing and no other
        # rule looks at it: that is the gap this rule exists for.
        problems = self.failures()
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Tools/helper.py is in neither test_*.py nor check-*.py", problems[0])

    def test_a_script_named_as_not_a_check_passes(self):
        self.assertEqual(
            self.failures(not_checks={"helper.py": "a module the checks import"}),
            [],
        )

    def test_a_script_named_as_a_skip_passes(self):
        # `validate-json.py` is the shipped case: run by ci.yml with an argument.
        self.assertEqual(
            self.failures(table='{"helper.py": "ci.yml runs it with a path"}'), []
        )

    def test_a_check_named_as_not_a_check_fails(self):
        # An entry here would leave a real check out of the suite.
        problems = self.failures(
            files=("test_a.py", "check-b.py"),
            not_checks={"check-b.py": "not a check"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("discovers as a check", problems[0])

    def test_an_entry_for_a_missing_file_fails(self):
        problems = self.failures(
            files=("test_a.py", "check-b.py"),
            not_checks={"gone.py": "not a check"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not a file beside the runner", problems[0])

    def test_an_entry_without_a_reason_fails(self):
        problems = self.failures(not_checks={"helper.py": "  "})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("without saying what it is instead", problems[0])

    def test_an_entry_that_is_also_a_skip_fails(self):
        problems = self.failures(
            table='{"helper.py": "ci.yml runs it"}',
            not_checks={"helper.py": "not a check"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("a file is a skip or it is not a check, not both", problems[0])

    def test_the_shipped_tree_passes(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        check_workflows.problems.clear()
        quiet(check_workflows.check_every_tool_is_run, root)
        self.assertEqual(check_workflows.problems, [])


class TextEncoding(unittest.TestCase):
    """A text-mode call in Tools/ names the encoding it reads or writes with."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, body):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        tools = pathlib.Path(directory.name) / "Tools"
        tools.mkdir()
        (tools / "test_a.py").write_text(body, encoding="utf-8")
        quiet(check_workflows.check_text_encoding, pathlib.Path(directory.name))
        return check_workflows.problems

    def test_text_without_an_encoding_fails(self):
        # The shape a UTF-8 machine hides: the call decodes with the locale, and only a
        # non-UTF-8 one raises before the test reaches its assertion.
        problems = self.failures("import subprocess\nsubprocess.run(['ls'], text=True)\n")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Tools/test_a.py:2", problems[0])
        self.assertIn('encoding="utf-8"', problems[0])

    def test_text_with_an_encoding_passes(self):
        self.assertEqual(
            self.failures(
                "import subprocess\n"
                "subprocess.run(['ls'], text=True, encoding='utf-8')\n"
            ),
            [],
        )

    def test_universal_newlines_is_text_mode_too(self):
        problems = self.failures(
            "import subprocess\nsubprocess.run(['ls'], universal_newlines=True)\n"
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("without naming an encoding", problems[0])

    def test_a_binary_call_passes(self):
        # No text, no decoding: `capture_output=True` alone returns bytes.
        self.assertEqual(
            self.failures("import subprocess\nsubprocess.run(['ls'], capture_output=True)\n"),
            [],
        )

    def test_text_false_is_not_text_mode(self):
        self.assertEqual(
            self.failures("import subprocess\nsubprocess.run(['ls'], text=False)\n"), []
        )

    def test_open_without_an_encoding_fails(self):
        # `open` has the same locale default, so a JSON file with one non-ASCII byte
        # raises where a UTF-8 machine reads it without complaint.
        problems = self.failures("open('data.json')\n")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("open reads or writes text without naming an encoding", problems[0])

    def test_open_with_a_binary_mode_passes(self):
        self.assertEqual(self.failures("open('archive.tar', 'rb')\n"), [])

    def test_open_with_an_encoding_passes(self):
        self.assertEqual(self.failures("open('out.txt', 'w', encoding='utf-8')\n"), [])

    def test_read_text_without_an_encoding_fails(self):
        problems = self.failures(
            "from pathlib import Path\nPath('notes.txt').read_text()\n"
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("read_text reads or writes text", problems[0])
        self.assertIn("Tools/test_a.py:2", problems[0])

    def test_write_text_with_an_encoding_passes(self):
        self.assertEqual(
            self.failures(
                "from pathlib import Path\n"
                "Path('notes.txt').write_text('hi', encoding='utf-8')\n"
            ),
            [],
        )

    def test_a_mode_this_check_cannot_read_is_left_alone(self):
        # It might be binary, where no decoding happens and an encoding is refused.
        self.assertEqual(self.failures("open('file', MODE)\n"), [])

    def test_the_shipped_tree_passes(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        check_workflows.problems.clear()
        quiet(check_workflows.check_text_encoding, root)
        self.assertEqual(check_workflows.problems, [])


class StrictLocaleRun(unittest.TestCase):
    """The C-locale run covers the suite and the three server tests, and cannot vanish."""

    ENV = {
        "LC_ALL": "C",
        "PYTHONCOERCECLOCALE": "0",
        "PYTHONUTF8": "0",
    }

    def step(self, run, env=None):
        return {
            "name": "probe",
            "run": run,
            "env": dict(self.ENV if env is None else env),
        }

    def runner(self):
        return self.step("python Tools/run-tests.py")

    def server_tests(self, omit=()):
        return self.step(
            "\n".join(
                f"python Tools/{name}"
                for name in check_workflows.STRICT_SERVER_TESTS
                if name not in omit
            )
        )

    def failures(self, steps):
        check_workflows.problems.clear()
        quiet(
            check_workflows.check_strict_locale,
            ".github/workflows/ci.yml",
            {"jobs": {"validate": {"runs-on": "ubuntu-latest", "steps": steps}}},
        )
        return check_workflows.problems

    def test_the_shipped_shape_passes(self):
        self.assertEqual(self.failures([self.runner(), self.server_tests()]), [])

    def test_one_step_covering_everything_passes(self):
        run = "\n".join(
            ["python Tools/run-tests.py"]
            + [f"python Tools/{name}" for name in check_workflows.STRICT_SERVER_TESTS]
        )
        self.assertEqual(self.failures([self.step(run)]), [])

    def test_a_missing_runner_step_fails(self):
        problems = self.failures([self.server_tests()])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step runs Tools/run-tests.py", problems[0])

    def test_a_missing_variable_fails(self):
        # A step that looks strict but leaves one of the three switches alone is the
        # locale this run exists to avoid, and a green run says nothing about it.
        for missing in self.ENV:
            env = dict(self.ENV)
            del env[missing]
            problems = self.failures(
                [self.step("python Tools/run-tests.py", env), self.server_tests()]
            )
            self.assertEqual(len(problems), 1, (missing, problems))
            self.assertIn("no step runs Tools/run-tests.py", problems[0])

    def test_a_wrong_variable_value_fails(self):
        env = dict(self.ENV, PYTHONUTF8="1")
        problems = self.failures(
            [self.step("python Tools/run-tests.py", env), self.server_tests()]
        )
        self.assertEqual(len(problems), 1, problems)

    def test_a_step_without_env_fails(self):
        problems = self.failures(
            [{"name": "probe", "run": "python Tools/run-tests.py"}, self.server_tests()]
        )
        self.assertEqual(len(problems), 1, problems)

    def test_each_missing_server_test_fails(self):
        for missing in check_workflows.STRICT_SERVER_TESTS:
            problems = self.failures([self.runner(), self.server_tests(omit={missing})])
            self.assertEqual(len(problems), 1, (missing, problems))
            self.assertIn(f"no step runs Tools/{missing}", problems[0])

    def test_a_comment_naming_a_test_does_not_cover_it(self):
        problems = self.failures(
            [
                self.runner(),
                self.step(
                    "# python Tools/test_parity.py\n"
                    "python Tools/test_injection.py\n"
                    "python Tools/test_session_survival.py"
                ),
            ]
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step runs Tools/test_parity.py", problems[0])


class EveryRuleIsWired(unittest.TestCase):
    def test_every_check_function_is_called_from_main(self):
        # A rule defined and never called reads like coverage and is none: the suite stays
        # green and nothing reports the break it was written for.
        source = pathlib.Path(check_workflows.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        defined = {
            node.name
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name.startswith("check_")
        }
        main = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "main"
        )
        called = {
            node.func.id
            for node in ast.walk(main)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        self.assertEqual(sorted(defined - called), [])


class PipedStatusRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, run, shell=None, runs_on="ubuntu-latest"):
        quiet(
            check_workflows.check_piped_status,
            "probe.yml",
            document(run, shell, runs_on),
        )
        return check_workflows.problems

    def assert_fails(self, run, expected, **kwargs):
        problems = self.failures(run, **kwargs)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_gh_into_head_fails(self):
        self.assert_fails(
            "number=$(gh issue list --json number | head -1)",
            "pipes gh into head with no pipefail",
        )

    def test_gh_into_tail_fails(self):
        self.assert_fails("gh run view 1 | tail -3", "pipes gh into tail")

    def test_gh_into_grep_fails(self):
        self.assert_fails("gh pr list | grep merged", "pipes gh into grep")

    def test_another_status_command_fails(self):
        self.assert_fails("git log --oneline | head -1", "pipes git into head")

    def test_a_script_run_by_path_fails(self):
        # A script's failure is the step's own to report, whether or not its name is a
        # command this repository drives.
        self.assert_fails(
            "./Tools/check-links.py | head -1",
            "pipes ./Tools/check-links.py into head with no pipefail",
        )

    def test_a_script_handed_to_a_shell_fails(self):
        self.assert_fails(
            "bash Tools/check-links.py | head -1",
            "pipes Tools/check-links.py into head with no pipefail",
        )

    def test_a_guarded_script_pipeline_passes(self):
        self.assertEqual(
            self.failures("set -o pipefail\nbash Tools/check-links.py | head -1"), []
        )

    def test_a_path_that_is_only_an_argument_passes(self):
        self.assertEqual(self.failures("cat ./build/report.txt | head -1"), [])

    def test_pipefail_in_the_block_passes(self):
        self.assertEqual(
            self.failures("set -o pipefail\ngh issue list --json number | head -1"), []
        )

    def test_the_combined_set_spelling_passes(self):
        self.assertEqual(
            self.failures("set -euo pipefail\ngh issue list --json number | head -1"), []
        )

    def test_the_bash_shell_keyword_passes(self):
        # `shell: bash` is `bash --noprofile --norc -eo pipefail {0}`.
        self.assertEqual(self.failures("gh issue list --json number | head -1", "bash"), [])

    def test_a_shell_that_names_pipefail_passes(self):
        self.assertEqual(
            self.failures(
                "gh issue list --json number | head -1", "bash -eo pipefail {0}"
            ),
            [],
        )

    def test_the_unnamed_default_shell_fails(self):
        # The default on Linux is `bash -e {0}`, which has no pipefail.
        self.assert_fails("gh issue list --json number | head -1", "pipes gh into head")

    def test_a_bash_template_does_not_count(self):
        self.assert_fails(
            "gh issue list --json number | head -1", "pipes gh into head", shell="bash {0}"
        )

    def test_a_template_block_that_sets_errexit_and_pipefail_passes(self):
        # `bash {0}` takes over the arguments, `-e` included, so the block has to ask for
        # both settings: pipefail alone sets the pipeline's status and the next command
        # still returns success.
        self.assertEqual(
            self.failures(
                "set -eo pipefail\ngh issue list --json number | head -1",
                shell="bash {0}",
            ),
            [],
        )

    def test_a_template_block_that_sets_only_pipefail_fails(self):
        self.assert_fails(
            "set -o pipefail\ngh issue list --json number | head -1",
            "pipes gh into head with no pipefail",
            shell="bash {0}",
        )

    def test_a_template_block_that_sets_errexit_on_its_own_line_passes(self):
        self.assertEqual(
            self.failures(
                "set -e\nset -o pipefail\ngh issue list --json number | head -1",
                shell="bash {0}",
            ),
            [],
        )

    def test_a_template_block_that_names_errexit_in_its_shell_passes(self):
        self.assertEqual(
            self.failures(
                "set -o pipefail\ngh issue list --json number | head -1",
                shell="bash -e {0}",
            ),
            [],
        )

    def test_a_pipefail_set_in_a_heredoc_does_not_count(self):
        # The here-document is text, so the pipeline after it is still unguarded.
        self.assert_fails(
            "cat <<'EOF' > notes.txt\nset -o pipefail\nEOF\n"
            "gh issue list --json number | head -1",
            "pipes gh into head with no pipefail",
        )

    def test_a_pipefail_set_after_the_pipeline_does_not_count(self):
        self.assert_fails(
            "gh issue list --json number | head -1\nset -o pipefail",
            "runs after this pipeline",
        )

    def test_a_pipefail_set_in_a_quoted_string_does_not_count(self):
        self.assert_fails(
            'echo "set -o pipefail"\ngh issue list --json number | head -1',
            "pipes gh into head with no pipefail",
        )

    def test_pwsh_is_skipped(self):
        self.assertEqual(
            self.failures(
                "gh release list | Select-Object -First 1",
                "pwsh",
                runs_on="windows-latest",
            ),
            [],
        )

    def test_a_producer_whose_status_does_not_matter_passes(self):
        self.assertEqual(self.failures("printf '%s\\n' \"$output\" | head -1"), [])
        self.assertEqual(self.failures("cat pin-audit.log | tail -20"), [])

    def test_every_consumer_loses_the_status(self):
        # A pipeline reports its last command whatever that command is, so a consumer's own
        # success says nothing about the command that produced its input.
        for consumer in (
            "jq -r .number",
            "awk '{print $1}'",
            "sed -n 1p",
            "wc -l",
            'python -c "import json,sys; json.load(sys.stdin)"',
        ):
            with self.subTest(consumer=consumer):
                check_workflows.problems.clear()
                self.assert_fails(
                    f"gh issue list --json number | {consumer}",
                    f"pipes gh into {consumer.split()[0]} with no pipefail",
                )

    def test_a_condition_pipeline_fails(self):
        # `grep -q` in an `if` reads a refused lookup as "no match", which is the closer's
        # bug in another costume: the consumer's status is still the pipeline's.
        self.assert_fails(
            "if gh issue list --json number | grep -q 7; then\n  echo found\nfi",
            "pipes gh into grep with no pipefail",
        )

    def test_a_guarded_condition_pipeline_passes(self):
        self.assertEqual(
            self.failures(
                "set -o pipefail\nif gh issue list --json number | grep -q 7; then\n"
                "  echo found\nfi"
            ),
            [],
        )

    def test_tee_into_a_log_fails(self):
        # pin-audit.yml's own pipeline: `tee` reports its own write, so a failed
        # check-pins.py would leave the step green with the failure only in the log.
        self.assert_fails(
            "python Tools/check-pins.py 2>&1 | tee pin-audit.log",
            "pipes python into tee with no pipefail",
        )

    def test_the_pin_audit_tee_pipeline_passes_under_pipefail(self):
        self.assertEqual(
            self.failures(
                "set -o pipefail\npython Tools/check-pins.py 2>&1 | tee pin-audit.log"
            ),
            [],
        )

    def test_a_command_with_no_pipe_passes(self):
        self.assertEqual(self.failures("gh issue list --json number"), [])

    def test_a_pipe_inside_a_jq_expression_is_literal(self):
        self.assertEqual(
            self.failures('gh issue list --jq \".[] | select(.title == \\\"x\\\") | .number\"'),
            [],
        )

    def test_a_pipe_inside_a_comment_is_literal(self):
        self.assertEqual(self.failures("# gh issue list | head -1"), [])

    def test_a_pipe_inside_a_heredoc_is_literal(self):
        self.assertEqual(
            self.failures("cat > notes.md <<'EOF'\ngh issue list | head -1\nEOF"), []
        )

    def test_a_continuation_keeps_the_pipeline_whole(self):
        problems = self.failures("gh issue list --json number \\\n  | head -1")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("line 1", problems[0])

    def test_a_pipeline_after_a_sequence_is_seen(self):
        self.assert_fails("echo starting && gh issue list | head -1", "pipes gh into head")

    def test_a_literal_pipefail_in_a_comment_does_not_count(self):
        self.assert_fails(
            "# set -o pipefail\ngh issue list --json number | head -1", "pipes gh into head"
        )

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_workflows_pass(self):
        import yaml

        root = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows"
        for path in sorted(root.glob("*.yml")):
            check_workflows.problems.clear()
            quiet(
                check_workflows.check_piped_status,
                path.name,
                yaml.safe_load(path.read_text(encoding="utf-8")),
            )
            self.assertEqual(check_workflows.problems, [], path.name)


class PinRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_pins, "probe.yml", data)
        return check_workflows.problems

    def steps(self, *uses):
        return {"jobs": {"probe": {"runs-on": "ubuntu-latest",
                                   "steps": [{"uses": value} for value in uses]}}}

    def test_commit_sha_passes(self):
        self.assertEqual(self.failures(self.steps(f"actions/checkout@{SHA}")), [])

    def test_image_digest_passes(self):
        self.assertEqual(self.failures(self.steps(f"docker://rhysd/actionlint@sha256:{DIGEST}")), [])

    def test_local_workflow_passes(self):
        self.assertEqual(self.failures(self.steps("./.github/workflows/ci.yml")), [])

    def test_tag_fails(self):
        problems = self.failures(self.steps("actions/checkout@v4"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("commit SHA", problems[0])

    def test_missing_ref_fails(self):
        problems = self.failures(self.steps("actions/checkout"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("commit SHA", problems[0])

    def test_short_sha_fails(self):
        problems = self.failures(self.steps(f"actions/checkout@{SHA[:39]}"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("commit SHA", problems[0])

    def test_image_tag_fails(self):
        problems = self.failures(self.steps("docker://rhysd/actionlint:latest"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("image digest", problems[0])

    def test_job_level_uses_is_checked(self):
        data = {"jobs": {"call": {"uses": "org/repo/.github/workflows/ci.yml@v1"}}}
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("job 'call'", problems[0])


class CheckoutCredentialsRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, *steps):
        data = {"jobs": {"probe": {"runs-on": "ubuntu-latest", "steps": list(steps)}}}
        quiet(check_workflows.check_checkout_credentials, "probe.yml", data)
        return check_workflows.problems

    def checkout(self, **settings):
        step = {"uses": f"actions/checkout@{SHA}"}
        if settings:
            step["with"] = settings
        return step

    def test_a_cleared_checkout_passes(self):
        self.assertEqual(self.failures(self.checkout(**{"persist-credentials": False})), [])

    def test_a_checkout_with_no_with_block_fails(self):
        problems = self.failures(self.checkout())
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("persist-credentials: false", problems[0])

    def test_a_with_block_holding_another_key_still_fails(self):
        problems = self.failures(self.checkout(**{"fetch-depth": 0}))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("persist-credentials", problems[0])

    def test_a_checkout_that_keeps_the_token_fails(self):
        problems = self.failures(self.checkout(**{"persist-credentials": True}))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("expected", problems[0])

    def test_a_quoted_false_fails(self):
        # The action reads the input as text, so `'false'` is not the boolean this rule
        # holds; failing it keeps one spelling of the key in the tree.
        problems = self.failures(self.checkout(**{"persist-credentials": "false"}))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'false'", problems[0])

    def test_another_action_passes(self):
        self.assertEqual(self.failures({"uses": f"actions/setup-node@{SHA}"}), [])

    def test_a_called_workflow_is_not_a_checkout(self):
        data = {"jobs": {"call": {"uses": "./.github/workflows/core-checks.yml"}}}
        quiet(check_workflows.check_checkout_credentials, "probe.yml", data)
        self.assertEqual(check_workflows.problems, [])

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_workflows_pass(self):
        import yaml

        root = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows"
        for path in sorted(root.glob("*.yml")):
            check_workflows.problems.clear()
            quiet(
                check_workflows.check_checkout_credentials,
                path.name,
                yaml.safe_load(path.read_text(encoding="utf-8")),
            )
            self.assertEqual(check_workflows.problems, [], path.name)


class ActionAllowlistRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data, root=None):
        quiet(
            check_workflows.check_allowed_actions,
            "probe.yml",
            data,
            *(() if root is None else (root,)),
        )
        return check_workflows.problems

    def steps(self, *uses):
        return {"jobs": {"probe": {"runs-on": "ubuntu-latest",
                                   "steps": [{"uses": value} for value in uses]}}}

    def call(self, value):
        return {"jobs": {"call": {"uses": value}}}

    def tree(self, workflows=(), actions=()):
        root = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        for name in workflows:
            path = root / ".github" / "workflows" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("on: workflow_call\n", encoding="utf-8")
        for name in actions:
            path = root / ".github" / "actions" / name / "action.yml"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("name: probe\n", encoding="utf-8")
        return root

    def assert_fails(self, data, expected, root=None):
        problems = self.failures(data, root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_an_action_github_publishes_passes(self):
        self.assertEqual(self.failures(self.steps(f"actions/checkout@{SHA}")), [])

    def test_an_owner_in_another_case_passes(self):
        # GitHub resolves an owner without regard to case, so a reference spelling one
        # another way is the same action and must not be refused.
        self.assertEqual(self.failures(self.steps(f"Actions/checkout@{SHA}")), [])

    def test_an_action_from_a_github_org_passes(self):
        self.assertEqual(
            self.failures(self.steps(f"github/codeql-action/init@{SHA}")), []
        )

    def test_a_local_action_directory_passes(self):
        root = self.tree(actions=("probe",))
        self.assertEqual(
            self.failures(self.steps("./.github/actions/probe"), root), []
        )

    def test_a_local_workflow_called_by_a_job_passes(self):
        root = self.tree(workflows=("core-checks.yml",))
        self.assertEqual(
            self.failures(self.call("./.github/workflows/core-checks.yml"), root), []
        )

    def test_a_step_referencing_a_workflow_file_fails(self):
        # A step's local uses: is an action directory, so a workflow file is not one.
        root = self.tree(workflows=("core-checks.yml",))
        self.assert_fails(
            self.steps("./.github/workflows/core-checks.yml"),
            "names no action directory",
            root,
        )

    def test_a_job_calling_something_that_is_not_a_workflow_fails(self):
        root = self.tree()
        (root / ".github").mkdir(parents=True, exist_ok=True)
        (root / ".github" / "notes.md").write_text("x\n", encoding="utf-8")
        self.assert_fails(
            self.call("./.github/notes.md"),
            "is not a reusable workflow under ./.github/workflows/",
            root,
        )

    def test_a_container_image_fails(self):
        # Pinned or not, a container reference is not an action, so the allow-list has no
        # category that admits it — the way `lint` was refused at startup.
        self.assert_fails(
            self.steps(f"docker://rhysd/actionlint@sha256:{DIGEST}"),
            "the Actions allow-list refuses",
        )

    def test_a_third_party_action_fails(self):
        self.assert_fails(
            self.steps(f"softprops/action-gh-release@{SHA}"),
            "from 'softprops', which the Actions allow-list refuses",
        )

    def test_a_local_workflow_that_is_missing_fails(self):
        root = self.tree()
        self.assert_fails(
            self.call("./.github/workflows/gone.yml"),
            "is not a file in this repository",
            root,
        )

    def test_a_local_path_outside_github_fails(self):
        root = self.tree(actions=("probe",))
        self.assert_fails(self.steps("./Tools/run-tests.py"), "not under ./.github/", root)

    def test_a_local_path_that_climbs_out_of_github_fails(self):
        root = self.tree(actions=("probe",))
        self.assert_fails(
            self.steps("./.github/../Tools/run-tests.py"), "not under ./.github/", root
        )

    def test_a_use_that_names_no_action_fails(self):
        self.assert_fails(self.steps("checkout"), "names no action")

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_workflows_pass(self):
        import yaml

        root = pathlib.Path(check_workflows.__file__).resolve().parent.parent
        for path in sorted((root / ".github" / "workflows").glob("*.yml")):
            check_workflows.problems.clear()
            quiet(
                check_workflows.check_allowed_actions,
                path.name,
                yaml.safe_load(path.read_text(encoding="utf-8")),
            )
            self.assertEqual(check_workflows.problems, [], path.name)


class ConcurrencyRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, block):
        data = {} if block is None else {"concurrency": block}
        quiet(check_workflows.check_concurrency, "probe.yml", data)
        return check_workflows.problems

    def assert_sound(self, block):
        self.assertEqual(self.failures(block), [])

    def assert_fails(self, block, expected):
        problems = self.failures(block)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_run_id_group_passes(self):
        self.assert_sound({"group": "ci-${{ github.run_id }}"})

    def test_ref_and_run_id_group_passes(self):
        self.assert_sound({"group": "ci-${{ github.ref }}-${{ github.run_id }}"})

    def test_group_shorthand_passes(self):
        self.assert_sound("ci-${{ github.run_id }}")

    def test_ref_keyed_group_fails(self):
        self.assert_fails({"group": "ci-${{ github.ref }}"}, "github.run_id")

    def test_head_ref_keyed_group_fails(self):
        self.assert_fails({"group": "ci-${{ github.head_ref }}"}, "github.run_id")

    def test_tag_keyed_group_fails(self):
        self.assert_fails(
            {"group": "release-${{ github.event.inputs.tag || github.ref_name }}"},
            "github.run_id",
        )

    def test_shorthand_ref_keyed_group_fails(self):
        self.assert_fails("ci-production", "github.run_id")

    def test_missing_concurrency_fails(self):
        self.assert_fails(None, "no concurrency group")

    def test_group_must_be_a_string(self):
        self.assert_fails({"group": 42}, "must be an expression")

    def test_empty_group_fails(self):
        self.assert_fails({"group": "  "}, "must be an expression")


class ReleaseDispatchRule(unittest.TestCase):
    """`release.yml` must ask for the verification its own token cannot trigger."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_release_dispatch, "release.yml", data)
        return check_workflows.problems

    def dispatch(self, ref=None, tag=True):
        field = '\\\n            -f "tag=${RELEASE_TAG}"' if tag else ""
        return (
            "gh workflow run verify-release.yml \\\n"
            f'            --ref "{ref}"' + field
        )

    def workflow(self, script=None, permissions=None, order=("publish", "dispatch")):
        if script is None:
            script = self.dispatch(ref="${{ github.event.repository.default_branch }}")
        steps = {
            "publish": {
                "name": "Create GitHub release",
                "run": 'gh release create "$RELEASE_TAG" --notes-file notes.md',
            },
            "dispatch": {"name": "Dispatch verification for the tag", "run": script},
        }
        return {
            "jobs": {
                "release": {
                    "permissions": (
                        {"contents": "write", "actions": "write"}
                        if permissions is None
                        else permissions
                    ),
                    "steps": [steps[name] for name in order],
                }
            }
        }

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_publish_then_dispatch_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_no_dispatch_step_fails(self):
        self.assert_fails(
            self.workflow(order=("publish",)),
            "never dispatches verify-release.yml",
        )

    def test_a_dispatch_of_another_workflow_fails(self):
        self.assert_fails(
            self.workflow(script='gh workflow run ci.yml -f "tag=${RELEASE_TAG}"'),
            "without naming verify-release.yml",
        )

    def test_a_dispatch_without_the_tag_fails(self):
        self.assert_fails(
            self.workflow(
                script=self.dispatch(
                    ref="${{ github.event.repository.default_branch }}", tag=False
                )
            ),
            "passes no tag",
        )

    def test_a_dispatch_on_the_tag_fails(self):
        # The verifier is checked out from the branch dispatched, so the tag's copy is the
        # one that cannot be fixed after the release is out.
        self.assert_fails(
            self.workflow(script=self.dispatch(ref="${{ github.ref_name }}")),
            "does not name the default branch",
        )

    def test_a_dispatch_before_the_publish_fails(self):
        self.assert_fails(
            self.workflow(order=("dispatch", "publish")),
            "before the step that publishes",
        )

    def test_a_job_without_actions_write_fails(self):
        self.assert_fails(
            self.workflow(permissions={"contents": "write"}),
            "does not grant `actions: write`",
        )

    def test_a_read_only_actions_permission_fails(self):
        self.assert_fails(
            self.workflow(permissions={"contents": "write", "actions": "read"}),
            "does not grant `actions: write`",
        )

    def test_two_dispatches_fail(self):
        data = self.workflow()
        steps = data["jobs"]["release"]["steps"]
        steps.append(dict(steps[-1]))
        self.assert_fails(data, "2 steps run `gh workflow run`")

    def test_a_workflow_without_jobs_fails(self):
        self.assert_fails({}, "has no jobs mapping")

    def test_a_missing_workflow_fails(self):
        self.assert_fails(None, "is missing")

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_release_workflow_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / "release.yml"
        )
        check_workflows.problems.clear()
        quiet(
            check_workflows.check_release_dispatch,
            "release.yml",
            yaml.safe_load(path.read_text(encoding="utf-8")),
        )
        self.assertEqual(check_workflows.problems, [])


class VerifyReportRule(unittest.TestCase):
    """`verify-release.yml` must file a failed verification, not only conclude red."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_verify_report, "verify-release.yml", data)
        return check_workflows.problems

    def drill(self):
        """What the verification's drill step must carry: its canned line, and a failure."""
        return (
            "printf 'FAIL: canned verify-release drill: this failure was asked for with "
            "workflow_dispatch (simulate_failure), not found by the verification\\n'\n"
            "exit 1"
        )

    def download(self):
        return {
            "name": "Download the published assets",
            "id": "download",
            "shell": "bash",
            "run": "\n".join(
                [
                    'mkdir -p "dist/v${VERSION}"',
                    *check_workflows.RELEASE_DOWNLOAD_OBSERVED_LINES,
                    'ls -l "dist/v${VERSION}"',
                ]
            ),
        }

    def dispatch(self, **inputs):
        declared = {
            "tag": {
                "description": "Published tag to verify",
                "required": True,
                "type": "string",
            },
            "simulate_failure": {
                "description": "Drill the report steps",
                "type": "boolean",
                "default": False,
            },
        }
        declared.update(inputs)
        return declared

    def filing(self):
        """What the filing step must carry: the drill, the assets, the digest, the lookup."""
        return "\n".join(
            [
                "set -o errexit",
                "set -o pipefail",
                'run_url="https://github.com/o/r/actions/runs/${{ github.run_id }}"',
                *check_workflows.RELEASE_FAILURE_OBSERVED_LINES,
                *check_workflows.RELEASE_FALLBACK_LINES,
                'if [ "${{ inputs.simulate_failure }}" = \'true\' ]; then',
                "  drilled='true'",
                "  opening=$(printf 'Verifying %s was drilled on run %s by workflow_dispatch "
                "(simulate_failure). No release was verified.' \"$RELEASE_TAG\" \"$run_url\")",
                "else",
                "  drilled='false'",
                "  opening=$(printf 'Verifying %s failed on run %s: %s.' \"$RELEASE_TAG\" "
                "\"$run_url\" \"$outcomes\")",
                "fi",
                'gh release download "$RELEASE_TAG" \\',
                "  --pattern mcp-installer-pack.tar.gz --pattern SHA256SUMS --dir dist/report",
                'actual=$(sha256sum dist/report/mcp-installer-pack.tar.gz | cut -d " " -f 1)',
                *check_workflows.ISSUE_CAP_LINES,
                check_workflows.RELEASE_TITLE_JSON,
                check_workflows.RELEASE_ISSUE_LOOKUP,
                check_workflows.RELEASE_ISSUE_MISS_LOGINS,
                "{",
                'if [ "$drilled" = \'true\' ]; then',
                "  " + check_workflows.RELEASE_DRILL_MARKER_LINE,
                "else",
                "  " + check_workflows.RELEASE_FAILURE_MARKER_LINE,
                "fi",
                "} > verify-report-issue.md",
                'if [ -n "$number" ]; then',
                '  gh issue comment "$number" --body-file verify-report-issue.md',
                "else",
                '  gh issue create --title "$AUDIT_ISSUE" --body-file verify-report-issue.md',
                "fi",
            ]
        )

    def closing(self):
        return "\n".join(
            [
                "set -o errexit",
                "set -o pipefail",
                'run_url="https://github.com/o/r/actions/runs/${{ github.run_id }}"',
                *check_workflows.RELEASE_RESOLUTION_OBSERVED_LINES,
                *check_workflows.RELEASE_FALLBACK_LINES,
                check_workflows.RELEASE_TITLE_JSON,
                check_workflows.RELEASE_ISSUE_LOOKUP,
                'if [ -z "$number" ]; then',
                "  " + check_workflows.RELEASE_CLOSED_ISSUE_LOOKUP,
                "fi",
                'if [ -n "$number" ]; then',
                "  " + check_workflows.RELEASE_RESOLUTION_MARKER_LINE,
                "fi",
            ]
        )

    def reconcile(self):
        return "\n".join(
            [
                "set -o errexit",
                "set -o pipefail",
                check_workflows.ISSUE_RUN_ID,
                check_workflows.RELEASE_TITLE_JSON,
                check_workflows.RELEASE_OPEN_NUMBERS,
                check_workflows.RELEASE_CLOSED_NUMBERS,
                'numbers=$(printf \'%s\\n%s\\n\' "$open_numbers" "$closed_numbers" | '
                "grep -E '^[0-9]+$' | sort -n | uniq || true)",
                'if [ -z "$numbers" ]; then',
                "  printf 'no issue\\n'",
                "  exit 0",
                "fi",
                'number=$(printf \'%s\\n\' $open_numbers | head -1)',
                'if [ -z "$number" ]; then',
                '  number=$(printf \'%s\\n\' $closed_numbers | head -1)',
                "fi",
                "primary=$number",
                *check_workflows.RELEASE_KEY_LINES,
                *check_workflows.RELEASE_RESOLUTION_KEY_LINES,
                *check_workflows.RELEASE_IS_NEWER_LINES,
                *check_workflows.RELEASE_RESOLVES_LATER_LINES,
                *check_workflows.RELEASE_BEST_LINES,
                "reported_issue=''",
                "reported_state=OPEN",
                "for number in $numbers; do",
                '  body=$(gh issue view "$number" --json body --jq \'.body\') || exit 1',
                '  state=$(gh issue view "$number" --json state --jq \'.state\') || exit 1',
                '  comments=$(gh api --paginate "repos/${{ github.repository }}/issues/$number/comments" '
                '--jq \'.[] | select(.user.login == "github-actions[bot]" or '
                '.user.login == "app/github-actions" or .user.login == "github-actions") | .body\') || exit 1',
                "  " + check_workflows.RELEASE_REPORT_READ,
                "  " + check_workflows.RELEASE_RESOLUTION_READ,
                "  " + check_workflows.RELEASE_REPORT_KEY,
                "  " + check_workflows.RELEASE_RESOLUTION_KEY,
                *["  " + line for line in check_workflows.RELEASE_REPORT_FIELDS_LINES],
                *["  " + line for line in check_workflows.RELEASE_RESOLUTION_FIELDS_LINES],
                '  if is_newer "$reported_at" "$reported" "$reported_attempt" "$best_reported_at" "$best_reported" "$best_reported_attempt"; then',
                "    best_reported_at=$reported_at",
                "    best_reported=$reported",
                "    best_reported_attempt=$reported_attempt",
                "    reported_issue=$number",
                "    reported_state=$state",
                "  fi",
                '  if is_newer "$resolved_from" "$resolved" "$resolved_attempt" "$best_resolved_from" "$best_resolved" "$best_resolved_attempt"; then',
                "    best_resolved_from=$resolved_from",
                "    best_resolved_at=$resolved_at",
                "    best_resolved=$resolved",
                "    best_resolved_attempt=$resolved_attempt",
                "  fi",
                "done",
                "number=$primary",
                check_workflows.RELEASE_RESOLVED_NEWER_GUARD,
                '  if [ -n "$open_numbers" ]; then',
                *["    " + line for line in check_workflows.RELEASE_CLOSE_RECHECK_LINES],
                "      printf 'run %s keeps issue #%s open: failure %s appeared before close\\n' \"$run_id\" \"$blocked\" \"$late_reported\"",
                "    else",
                "      printf 'resolution %s closes issue #%s\\n' \"$best_resolved\" \"$number\"",
                "      while IFS= read -r open_number; do",
                '        gh issue close "$open_number"',
                '      done <<< "$open_numbers"',
                "    fi",
                "  else",
                "    printf 'issue #%s stays closed\\n' \"$number\"",
                "  fi",
                check_workflows.RELEASE_REPORTED_NEWER_GUARD,
                '  if [ "$reported_state" = CLOSED ]; then',
                "    printf 'failure %s reopens issue #%s\\n' \"$best_reported\" \"$reported_issue\"",
                '    gh issue reopen "$reported_issue"',
                "  else",
                "    printf 'issue #%s stays open\\n' \"$number\"",
                "  fi",
                "else",
                "  printf 'issue #%s has no newer report\\n' \"$number\"",
                "fi",
            ]
        )

    def reporter(self, filing=None, closing=None):
        step_env = {
            "GH_TOKEN": check_workflows.AUDIT_TOKEN,
            "GH_REPO": check_workflows.REPO_CONTEXT,
            "VERIFY_STARTED_AT": check_workflows.RELEASE_VERIFY_STARTED_AT,
            "WINDOWS_STARTED_AT": check_workflows.RELEASE_WINDOWS_STARTED_AT,
            "VERIFY_OBSERVED_AT": check_workflows.RELEASE_VERIFY_OBSERVED_AT,
            "WINDOWS_OBSERVED_AT": check_workflows.RELEASE_WINDOWS_OBSERVED_AT,
        }
        return {
            "needs": ["verify", "verify-windows"],
            "if": "always()",
            "outputs": {"tag_key": check_workflows.TAG_KEY_OUTPUT},
            "permissions": {"contents": "read", "issues": "write"},
            "env": {
                "RELEASE_TAG": "${{ github.event.release.tag_name || inputs.tag }}",
                "AUDIT_ISSUE": "Verify release: a published release failed verification "
                "(${{ github.event.release.tag_name || inputs.tag }})",
            },
            "steps": [
                {
                    "name": "File the failure against the tag",
                    "if": "${{ needs.verify.result == 'failure' || "
                    "needs.verify-windows.result == 'failure' }}",
                    "env": dict(step_env),
                    "run": self.filing() if filing is None else filing,
                },
                {
                    "name": "Close the issue when the release verifies",
                    "if": "${{ needs.verify.result == 'success' && "
                    "needs.verify-windows.result == 'success' }}",
                    "env": dict(step_env),
                    "run": self.closing() if closing is None else closing,
                },
                {
                    "name": "Publish a case-safe key for the tag",
                    "if": "${{ always() }}",
                    "id": "tag_key",
                    "run": "\n".join(check_workflows.TAG_KEY_LINES),
                },
            ],
        }

    def reconcile_job(self):
        return {
            "needs": ["report"],
            "if": "${{ !cancelled() && needs.report.result == 'success' }}",
            "concurrency": {
                "group": check_workflows.RECONCILE_GROUP,
                "cancel-in-progress": False,
                "queue": "max",
            },
            "permissions": {"contents": "read", "issues": "write"},
            "env": {
                "RELEASE_TAG": "${{ github.event.release.tag_name || inputs.tag }}",
                "AUDIT_ISSUE": "Verify release: a published release failed verification "
                "(${{ github.event.release.tag_name || inputs.tag }})",
            },
            "steps": [
                {
                    "name": "Reconcile the issue state with the recorded runs",
                    "env": {
                        "GH_TOKEN": check_workflows.AUDIT_TOKEN,
                        "GH_REPO": check_workflows.REPO_CONTEXT,
                    },
                    "run": self.reconcile(),
                }
            ],
        }

    def workflow(
        self, filing=None, closing=None, drill=None, inputs=None, reconcile=None, **fields
    ):
        report = self.reporter(filing, closing)
        report.update(fields)
        if inputs is None:
            inputs = self.dispatch()
        drill_step = {
            "name": "Simulate a failed verification",
            "if": "${{ inputs.simulate_failure }}",
            "run": self.drill() if drill is None else drill,
        }
        reconcile_job = self.reconcile_job()
        if reconcile is not None:
            reconcile_job["steps"][0]["run"] = reconcile
        return {
            "run-name": check_workflows.VERIFY_RELEASE_RUN_NAME,
            "on": {"workflow_dispatch": {"inputs": inputs}},
            "jobs": {
                "verify": {
                    "name": check_workflows.VERIFY_RELEASE_JOBS["verify"],
                    "outputs": {
                        "started_at": check_workflows.RELEASE_VERIFY_STARTED_OUTPUT,
                        "observed_at": check_workflows.RELEASE_VERIFY_OBSERVED_OUTPUT,
                    },
                    "steps": [drill_step, self.download()],
                },
                "verify-windows": {
                    "name": check_workflows.VERIFY_RELEASE_JOBS["verify-windows"],
                    "outputs": {
                        "started_at": check_workflows.RELEASE_VERIFY_STARTED_OUTPUT,
                        "observed_at": check_workflows.RELEASE_VERIFY_OBSERVED_OUTPUT,
                    },
                    "steps": [self.download()],
                },
                "report": report,
                "reconcile": reconcile_job,
            },
        }

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_the_report_job_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_a_workflow_without_jobs_fails(self):
        self.assert_fails({}, "has no jobs mapping")

    def test_a_missing_workflow_fails(self):
        self.assert_fails(None, "is missing")

    def test_a_workflow_with_no_reporter_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"] = [{"name": "Say nothing", "run": "echo ok"}]
        self.assert_fails(data, "files no issue when a verification fails")

    def test_two_reporters_fail(self):
        data = self.workflow()
        steps = data["jobs"]["report"]["steps"]
        steps.append(dict(steps[0]))
        self.assert_fails(data, "2 steps run `gh issue create`")

    def test_a_filing_step_without_a_result_guard_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][0].pop("if")
        self.assert_fails(
            data,
            "never reads 'needs.verify.result', 'needs.verify-windows.result'",
        )

    def test_a_filing_step_guarded_by_failure_fails(self):
        # `failure()` reports the report job's own status, which `if: always()` leaves
        # green: a drill against a published tag ran it as skipped while the Linux job had
        # failed, and the closer ran instead.
        data = self.workflow()
        data["jobs"]["report"]["steps"][0]["if"] = "failure()"
        self.assert_fails(
            data,
            "never reads 'needs.verify.result', 'needs.verify-windows.result'",
        )

    def test_a_report_job_without_always_fails(self):
        # `needs` with no `if` runs the job only when both verifications pass, so the
        # failure report would be the one thing never reached.
        data = self.workflow()
        data["jobs"]["report"].pop("if")
        self.assert_fails(data, "runs only when the verifications pass")

    def test_a_report_job_that_waits_on_one_verification_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["needs"] = ["verify"]
        self.assert_fails(data, "does not wait on verify-windows")

    def test_a_downstream_verification_job_does_not_count_as_waited_on(self):
        for job_id in ("verify", "verify-windows"):
            with self.subTest(job=job_id):
                check_workflows.problems.clear()
                data = self.workflow()
                data["jobs"]["report"]["needs"] = [
                    other
                    for other in ("verify", "verify-windows")
                    if other != job_id
                ]
                data["jobs"][job_id]["needs"] = ["report"]
                self.assert_fails(data, f"does not wait on {job_id}")

    def test_a_verification_job_without_an_interval_output_fails(self):
        for output in ("observed_at", "started_at"):
            with self.subTest(output=output):
                check_workflows.problems.clear()
                data = self.workflow()
                data["jobs"]["verify"]["outputs"].pop(output)
                self.assert_fails(data, "does not publish `observed_at`")

    def test_a_verification_job_output_from_a_separate_step_fails(self):
        for job_id in ("verify", "verify-windows"):
            for output, wrong in (
                ("observed_at", "${{ steps.observed_at.outputs.at }}"),
                ("started_at", "${{ steps.observed_at.outputs.started }}"),
            ):
                with self.subTest(job=job_id, output=output):
                    check_workflows.problems.clear()
                    data = self.workflow()
                    data["jobs"][job_id]["outputs"][output] = wrong
                    self.assert_fails(data, "does not publish `observed_at`")

    def test_a_download_step_without_the_download_interval_fails(self):
        block = "\n".join(check_workflows.RELEASE_DOWNLOAD_OBSERVED_LINES)
        for job_id in ("verify", "verify-windows"):
            with self.subTest(job=job_id):
                check_workflows.problems.clear()
                data = self.workflow()
                download = next(
                    step
                    for step in data["jobs"][job_id]["steps"]
                    if step.get("name") == "Download the published assets"
                )
                original = download["run"]
                download["run"] = original.replace(
                    block,
                    'gh release download "$RELEASE_TAG" \\\n'
                    '  --pattern mcp-installer-pack.tar.gz \\\n'
                    '  --pattern SHA256SUMS \\\n'
                    '  --dir "dist/v${VERSION}"',
                )
                self.assertNotEqual(download["run"], original)
                self.assert_fails(
                    data, "does not preserve the download's failing exit status"
                )

    def test_a_download_step_without_either_timestamp_fails(self):
        for line in (
            'echo "started=$(date -u +%s)" >> "$GITHUB_OUTPUT"',
            'echo "at=$(date -u +%s)" >> "$GITHUB_OUTPUT"',
        ):
            with self.subTest(line=line):
                check_workflows.problems.clear()
                data = self.workflow()
                download = next(
                    step
                    for step in data["jobs"]["verify-windows"]["steps"]
                    if step.get("name") == "Download the published assets"
                )
                original = download["run"]
                download["run"] = original.replace(line + "\n", "")
                self.assertNotEqual(download["run"], original)
                self.assert_fails(
                    data, "does not preserve the download's failing exit status"
                )

    def test_a_download_finish_timestamp_before_the_download_fails(self):
        data = self.workflow()
        download = next(
            step
            for step in data["jobs"]["verify"]["steps"]
            if step.get("name") == "Download the published assets"
        )
        lines = download["run"].splitlines()
        finish = 'echo "at=$(date -u +%s)" >> "$GITHUB_OUTPUT"'
        lines.remove(finish)
        lines.insert(lines.index('gh release download "$RELEASE_TAG" \\'), finish)
        download["run"] = "\n".join(lines)
        self.assert_fails(
            data, "does not preserve the download's failing exit status"
        )

    def test_a_download_failure_that_discards_its_exit_status_fails(self):
        for job_id in ("verify", "verify-windows"):
            with self.subTest(job=job_id):
                check_workflows.problems.clear()
                data = self.workflow()
                download = next(
                    step
                    for step in data["jobs"][job_id]["steps"]
                    if step.get("name") == "Download the published assets"
                )
                original = download["run"]
                download["run"] = original.replace(
                    'exit "$status"', "exit 0"
                )
                self.assertNotEqual(download["run"], original)
                self.assert_fails(
                    data, "does not preserve the download's failing exit status"
                )

    def test_a_download_step_with_a_condition_fails(self):
        for job_id in ("verify", "verify-windows"):
            for condition in ("${{ always() }}", False, "false"):
                with self.subTest(job=job_id, condition=condition):
                    check_workflows.problems.clear()
                    data = self.workflow()
                    download = next(
                        step
                        for step in data["jobs"][job_id]["steps"]
                        if step.get("name") == "Download the published assets"
                    )
                    download["if"] = condition
                    self.assert_fails(data, "step-level condition")

    def test_a_download_step_that_exits_before_recording_the_interval_fails(self):
        for job_id in ("verify", "verify-windows"):
            with self.subTest(job=job_id):
                check_workflows.problems.clear()
                data = self.workflow()
                download = next(
                    step
                    for step in data["jobs"][job_id]["steps"]
                    if step.get("name") == "Download the published assets"
                )
                original = download["run"]
                download["run"] = "exit 0\n" + original
                self.assertNotEqual(download["run"], original)
                self.assert_fails(
                    data, "does not preserve the download's failing exit status"
                )

    def test_a_download_step_with_continue_on_error_fails(self):
        for job_id in ("verify", "verify-windows"):
            for value in (True, "${{ always() }}", "false", None):
                with self.subTest(job=job_id, value=value):
                    check_workflows.problems.clear()
                    data = self.workflow()
                    download = next(
                        step
                        for step in data["jobs"][job_id]["steps"]
                        if step.get("name") == "Download the published assets"
                    )
                    download["continue-on-error"] = value
                    self.assert_fails(data, "continue-on-error")

    def test_a_download_step_with_literal_false_continue_on_error_passes(self):
        for job_id in ("verify", "verify-windows"):
            with self.subTest(job=job_id):
                check_workflows.problems.clear()
                data = self.workflow()
                download = next(
                    step
                    for step in data["jobs"][job_id]["steps"]
                    if step.get("name") == "Download the published assets"
                )
                download["continue-on-error"] = False
                self.assertEqual(self.failures(data), [])

    def test_a_report_step_without_the_verification_interval_fails(self):
        for index in (0, 1):
            for variable in (
                "VERIFY_STARTED_AT",
                "WINDOWS_STARTED_AT",
                "VERIFY_OBSERVED_AT",
                "WINDOWS_OBSERVED_AT",
            ):
                with self.subTest(step=index, variable=variable):
                    check_workflows.problems.clear()
                    data = self.workflow()
                    data["jobs"]["report"]["steps"][index]["env"].pop(
                        variable
                    )
                    self.assert_fails(
                        data,
                        "does not read both verification jobs' `started_at` and "
                        "`observed_at` outputs",
                    )

    def test_a_report_job_without_issues_write_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["permissions"].pop("issues")
        self.assert_fails(data, "does not grant `issues: write`")

    def test_a_report_job_without_a_title_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"].pop("AUDIT_ISSUE")
        self.assert_fails(data, "keeps no `AUDIT_ISSUE` title")

    def test_a_filing_step_with_its_own_title_fails(self):
        script = re.sub(
            r"\$\{AUDIT_ISSUE[^}]*\}|\$AUDIT_ISSUE\b",
            "Verify release: failed",
            self.filing(),
        )
        self.assert_fails(
            self.workflow(filing=script), "names its own copy of the title"
        )

    def test_a_report_job_without_the_tag_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"]["RELEASE_TAG"] = "${{ github.ref_name }}"
        self.assert_fails(data, "does not carry the tag")

    def test_one_title_for_every_tag_fails(self):
        # A title without the tag is one issue for every release, so a failure on one tag
        # is closed by a pass on another and reports the wrong release.
        data = self.workflow()
        data["jobs"]["report"]["env"]["AUDIT_ISSUE"] = (
            "Verify release: a published release failed verification"
        )
        self.assert_fails(data, "keeps one `AUDIT_ISSUE` for every release")

    def test_a_filing_step_without_a_token_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][0]["env"].pop("GH_TOKEN")
        self.assert_fails(data, "does not set `GH_TOKEN")

    def test_a_filing_step_without_the_repository_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][0]["env"].pop("GH_REPO")
        self.assert_fails(data, "does not name `GH_REPO")

    def test_a_filing_step_without_pipefail_fails(self):
        script = self.filing().replace("set -o pipefail\n", "")
        self.assert_fails(
            self.workflow(filing=script), "does not run under `set -o pipefail`"
        )

    def test_a_report_that_names_only_one_asset_fails(self):
        script = self.filing().replace(" --pattern SHA256SUMS", "")
        self.assert_fails(
            self.workflow(filing=script), "does not name SHA256SUMS"
        )

    def test_a_report_that_hashes_nothing_fails(self):
        script = self.filing().replace("sha256sum", "cat")
        self.assert_fails(
            self.workflow(filing=script), "does not hash the served archive"
        )

    def test_a_report_with_its_own_lookup_fails(self):
        script = self.filing().replace(
            check_workflows.RELEASE_ISSUE_LOOKUP,
            'number=$(gh issue list --state open --json number,title --jq ".[] | '
            'select(.title == \\"$AUDIT_ISSUE\\") | .number" | head -1)',
        )
        self.assert_fails(
            self.workflow(filing=script),
            "does not read the issue through the one paginated REST lookup",
        )

    def test_both_release_steps_must_encode_the_title_before_the_lookup(self):
        for step, script in (("filing", self.filing()), ("closing", self.closing())):
            with self.subTest(step=step):
                check_workflows.problems.clear()
                script = script.replace(
                    check_workflows.RELEASE_TITLE_JSON, 'title_json="$AUDIT_ISSUE"'
                )
                self.assert_fails(
                    self.workflow(**{step: script}),
                    "RELEASE_ISSUE_LOOKUP",
                )

    def test_a_report_without_the_miss_line_fails(self):
        # The lookup keeps only the app's three logins, so a report filed under any other
        # one is dropped; without the miss line the run files a second issue and says
        # nothing about the open one it left behind.
        script = self.filing().replace(check_workflows.RELEASE_ISSUE_MISS_LOGINS + "\n", "")
        self.assert_fails(
            self.workflow(filing=script),
            "prints no line when its lookup finds nothing",
        )

    def test_a_report_diagnostic_that_names_a_same_title_pull_request_fails(self):
        # A pull request with the exact title is not an issue the author test dropped;
        # naming it as one blames the wrong filter and hides the real cause.
        old = check_workflows.RELEASE_ISSUE_MISS_LOGINS
        stale = old.replace(" and .pull_request == null", "")
        self.assertNotEqual(stale, old)
        self.assert_fails(
            self.workflow(filing=self.filing().replace(old, stale)),
            "prints no line when its lookup finds nothing",
        )

    def test_a_workflow_without_a_tagged_run_name_fails(self):
        for value in (None, "Verify release", "Verify release ${{ inputs.tag }}"):
            with self.subTest(value=value):
                check_workflows.problems.clear()
                data = self.workflow()
                if value is None:
                    data.pop("run-name")
                else:
                    data["run-name"] = value
                self.assert_fails(data, "top-level run-name")

    def test_a_failure_report_without_an_observation_time_fails(self):
        script = self.filing().replace(
            check_workflows.RELEASE_OBSERVED_AT + "\n", ""
        )
        self.assert_fails(
            self.workflow(filing=script),
            "observation time with the failure marker",
        )

    def test_a_failure_report_with_the_old_marker_format_fails(self):
        script = self.filing().replace(
            "<!-- failure-report: %s attempt=%s from=%s at=%s -->",
            "<!-- failure-report: %s attempt=%s -->",
        )
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "observation time with the failure marker",
        )

    def test_a_resolution_without_an_observation_time_fails(self):
        script = self.closing().replace(
            check_workflows.RELEASE_OBSERVED_AT + "\n", ""
        )
        self.assert_fails(
            self.workflow(closing=script),
            "observation time, so a delayed failure",
        )

    def test_a_failure_marker_that_passes_no_observation_time_fails(self):
        args = check_workflows.RELEASE_FAILURE_MARKER_ARGS
        script = self.filing().replace(
            args, args.replace('"$observed_at"', '""')
        )
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "does not pass github.run_attempt, `$started_at` and `$observed_at` to its marker",
        )

    def test_a_resolution_marker_that_passes_no_observation_time_fails(self):
        args = check_workflows.RELEASE_RESOLUTION_MARKER_ARGS
        script = self.closing().replace(
            args, args.replace('"$observed_at"', '""')
        )
        self.assertNotEqual(script, self.closing())
        self.assert_fails(
            self.workflow(closing=script),
            "does not pass github.run_attempt, `$started_at` and `$observed_at` to its marker",
        )

    def test_a_download_step_with_a_blank_or_comment_line_inside_a_continuation_fails(self):
        for added in ("", "  # a comment inside the download command"):
            with self.subTest(line=added):
                check_workflows.problems.clear()
                data = self.workflow()
                download = next(
                    step
                    for step in data["jobs"]["verify"]["steps"]
                    if step.get("name") == "Download the published assets"
                )
                lines = download["run"].splitlines()
                at = next(
                    i
                    for i, line in enumerate(lines)
                    if line.strip().startswith("gh release download")
                )
                lines.insert(at + 1, added)
                download["run"] = "\n".join(lines)
                self.assert_fails(
                    data, "does not preserve the download's failing exit status"
                )

    def test_a_failure_marker_writer_after_the_guard_without_else_fails(self):
        old = (
            'if [ "$drilled" = \'true\' ]; then\n'
            "  " + check_workflows.RELEASE_DRILL_MARKER_LINE + "\n"
            "else\n"
            "  " + check_workflows.RELEASE_FAILURE_MARKER_LINE + "\n"
            "fi"
        )
        mutated = (
            old.split("else\n")[0]
            + "fi\n  "
            + check_workflows.RELEASE_FAILURE_MARKER_LINE
        )
        script = self.filing().replace(old, mutated)
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "does not write the drill marker only in the drilled branch",
        )

    def test_a_second_failure_marker_writer_outside_its_branch_fails(self):
        guard = "fi\n} > verify-report-issue.md\nif [ -n \"$number\" ]; then"
        script = self.filing().replace(
            guard,
            "fi\n  "
            + check_workflows.RELEASE_FAILURE_MARKER_LINE
            + "\n} > verify-report-issue.md\nif [ -n \"$number\" ]; then",
            1,
        )
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script), "each marker must have exactly one writer"
        )

    def test_a_failure_marker_printed_only_to_stdout_fails(self):
        script = self.filing().replace("} > verify-report-issue.md\n", "", 1)
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "does not submit the attempt marker",
        )

    def test_a_marker_without_the_download_start_fails(self):
        for step, args in (
            ("filing", check_workflows.RELEASE_FAILURE_MARKER_ARGS),
            ("closing", check_workflows.RELEASE_RESOLUTION_MARKER_ARGS),
        ):
            with self.subTest(step=step):
                check_workflows.problems.clear()
                shifted = args.replace('"$started_at" "$observed_at"', '"$observed_at"')
                script = (
                    self.filing() if step == "filing" else self.closing()
                ).replace(args, shifted)
                self.assertNotEqual(
                    script, self.filing() if step == "filing" else self.closing()
                )
                self.assert_fails(
                    self.workflow(**{step: script}),
                    "in the positions its format requires",
                )

    def test_a_failure_fallback_without_an_empty_guard_fails(self):
        guarded = "\n".join(check_workflows.RELEASE_FALLBACK_LINES)
        script = self.filing().replace(guarded, check_workflows.RELEASE_OBSERVED_AT)
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script), "without an empty-value guard"
        )

    def test_a_resolution_fallback_without_an_empty_guard_fails(self):
        guarded = "\n".join(check_workflows.RELEASE_FALLBACK_LINES)
        script = self.closing().replace(guarded, check_workflows.RELEASE_OBSERVED_AT)
        self.assertNotEqual(script, self.closing())
        self.assert_fails(
            self.workflow(closing=script), "without an empty-value guard"
        )

    def test_a_failure_fallback_before_the_read_time_selection_fails(self):
        selection = "\n".join(check_workflows.RELEASE_FAILURE_OBSERVED_LINES)
        guarded = "\n".join(check_workflows.RELEASE_FALLBACK_LINES)
        script = self.filing().replace(
            selection + "\n" + guarded,
            guarded + "\n" + selection,
        )
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "places its report-time fallback before the complete verification read-time selection",
        )

    def test_a_resolution_fallback_before_the_read_time_selection_fails(self):
        selection = "\n".join(check_workflows.RELEASE_RESOLUTION_OBSERVED_LINES)
        guarded = "\n".join(check_workflows.RELEASE_FALLBACK_LINES)
        script = self.closing().replace(
            selection + "\n" + guarded,
            guarded + "\n" + selection,
        )
        self.assertNotEqual(script, self.closing())
        self.assert_fails(
            self.workflow(closing=script),
            "places its report-time fallback before the complete verification read-time selection",
        )

    def test_a_failure_marker_with_a_shifted_argument_fails(self):
        args = check_workflows.RELEASE_FAILURE_MARKER_ARGS
        shifted = args.replace('"$observed_at"', '"" "$observed_at"')
        script = self.filing().replace(args, shifted)
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script), "in the positions its format requires"
        )

    def test_a_resolution_marker_with_a_shifted_argument_fails(self):
        args = check_workflows.RELEASE_RESOLUTION_MARKER_ARGS
        shifted = args.replace('"$observed_at"', '"" "$observed_at"')
        script = self.closing().replace(args, shifted)
        self.assertNotEqual(script, self.closing())
        self.assert_fails(
            self.workflow(closing=script), "in the positions its format requires"
        )

    def test_a_failure_marker_format_change_with_the_same_arguments_fails(self):
        script = self.filing().replace(
            "printf '<!-- failure-report:",
            "printf '%s<!-- failure-report:",
        )
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "complete marker format and its arguments must match together",
        )

    def test_a_resolution_marker_format_change_with_the_same_arguments_fails(self):
        script = self.closing().replace(
            "<!-- resolution: %s attempt=%s from=%s at=%s -->",
            "%s<!-- resolution: %s attempt=%s from=%s at=%s -->",
        )
        self.assertNotEqual(script, self.closing())
        self.assert_fails(
            self.workflow(closing=script),
            "complete marker format and its arguments must match together",
        )

    def test_a_failure_report_that_ignores_the_verification_read_time_fails(self):
        block = "\n".join(check_workflows.RELEASE_FAILURE_OBSERVED_LINES)
        script = self.filing().replace(block + "\n", "")
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "does not order its marker by the failed verification jobs'",
        )

    def test_a_resolution_that_ignores_the_verification_read_time_fails(self):
        block = "\n".join(check_workflows.RELEASE_RESOLUTION_OBSERVED_LINES)
        script = self.closing().replace(block + "\n", "")
        self.assertNotEqual(script, self.closing())
        self.assert_fails(
            self.workflow(closing=script),
            "does not order its marker by the verification jobs'",
        )

    def test_a_failure_loop_that_updates_time_outside_its_guard_fails(self):
        guard = (
            '  if is_newer "$reported_at" "$reported" "$reported_attempt" '
            '"$best_reported_at" "$best_reported" "$best_reported_attempt"; then\n'
            "    best_reported_at=$reported_at"
        )
        moved = (
            "  best_reported_at=$reported_at\n"
            '  if is_newer "$reported_at" "$reported" "$reported_attempt" '
            '"$best_reported_at" "$best_reported" "$best_reported_attempt"; then'
        )
        script = self.reconcile().replace(guard, moved)
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "failure loop does not update the winning failure's",
        )

    def test_a_failure_loop_that_updates_issue_and_state_outside_its_guard_fails(self):
        old = (
            "    best_reported_attempt=$reported_attempt\n"
            "    reported_issue=$number\n"
            "    reported_state=$state\n"
            "  fi\n"
        )
        new = (
            "    best_reported_attempt=$reported_attempt\n"
            "  fi\n"
            "  reported_issue=$number\n"
            "  reported_state=$state\n"
        )
        script = self.reconcile().replace(old, new)
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "failure loop does not update the winning failure's",
        )

    def test_a_resolution_loop_that_updates_time_outside_its_guard_fails(self):
        guard = (
            '  if is_newer "$resolved_from" "$resolved" "$resolved_attempt" '
            '"$best_resolved_from" "$best_resolved" "$best_resolved_attempt"; then\n'
            "    best_resolved_from=$resolved_from"
        )
        moved = (
            "  best_resolved_from=$resolved_from\n"
            '  if is_newer "$resolved_from" "$resolved" "$resolved_attempt" '
            '"$best_resolved_from" "$best_resolved" "$best_resolved_attempt"; then'
        )
        script = self.reconcile().replace(guard, moved)
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "resolution loop does not update the winning resolution's",
        )

    def test_a_reconcile_step_that_orders_by_run_id_only_fails(self):
        stale = "\n".join(
            [
                "is_newer() {",
                '[ -n "$1" ] && { [ -z "$3" ] || [ "$1" -gt "$3" ] || '
                '{ [ "$1" -eq "$3" ] && [ "$2" -gt "$4" ]; }; }',
                "}",
            ]
        )
        script = self.reconcile().replace(
            "\n".join(check_workflows.RELEASE_IS_NEWER_LINES), stale
        )
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "does not compute the newest failure by observation time",
        )

    def test_a_reconcile_step_without_the_download_interval_rule_fails(self):
        script = self.reconcile().replace(
            "\n".join(check_workflows.RELEASE_RESOLVES_LATER_LINES) + "\n",
            "",
        )
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "does not require a pass's earliest download start",
        )

    def test_a_reconcile_step_with_a_shifted_field_split_fails(self):
        script = self.reconcile().replace(
            "reported_at=$(printf '%s\\n' \"$reported_key\" | awk '{print $8}')",
            "reported_at=$(printf '%s\\n' \"$reported_key\" | awk '{print $7}')",
        )
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "does not compute the newest failure",
        )

    def test_a_reconcile_step_that_ranks_resolutions_by_finish_fails(self):
        script = self.reconcile().replace(
            "\n".join(check_workflows.RELEASE_RESOLUTION_KEY_LINES),
            "\n".join(check_workflows.RELEASE_KEY_LINES),
        )
        self.assertNotEqual(script, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=script),
            "does not compute the newest failure",
        )

    def test_a_drill_that_writes_the_normal_failure_marker_fails(self):
        script = self.filing().replace(
            check_workflows.RELEASE_DRILL_MARKER_LINE,
            check_workflows.RELEASE_FAILURE_MARKER_LINE,
        )
        self.assertNotEqual(script, self.filing())
        self.assert_fails(
            self.workflow(filing=script),
            "distinct drill marker",
        )

    def test_a_report_that_prints_the_miss_line_before_the_lookup_fails(self):
        # The line tests `$number`, so one placed above the lookup always reads an empty
        # value: it says the title was missing when the listing was never asked.
        lines = self.filing().splitlines()
        lines.remove(check_workflows.RELEASE_ISSUE_MISS_LOGINS)
        at = lines.index(check_workflows.RELEASE_TITLE_JSON)
        lines.insert(at, check_workflows.RELEASE_ISSUE_MISS_LOGINS)
        self.assert_fails(
            self.workflow(filing="\n".join(lines)),
            "prints its miss line before the lookup",
        )

    def test_a_report_that_does_not_cap_its_body_fails(self):
        script = self.filing().replace(
            "\n".join(check_workflows.ISSUE_CAP_LINES), ""
        )
        self.assert_fails(
            self.workflow(filing=script), "without capping it"
        )

    def test_a_reporter_that_changes_issue_state_fails(self):
        script = self.filing().replace(
            '  gh issue comment "$number" --body-file verify-report-issue.md',
            '  gh issue comment "$number" --body-file verify-report-issue.md\n'
            '  gh issue reopen "$number"',
            1,
        )
        self.assert_fails(
            self.workflow(filing=script), "changes issue state itself"
        )

    def test_a_workflow_with_no_record_step_fails(self):
        data = self.workflow()
        del data["jobs"]["report"]["steps"][1]
        self.assert_fails(data, "records no passing verification")

    def test_a_record_step_without_a_result_guard_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][1].pop("if")
        self.assert_fails(
            data,
            "never reads 'needs.verify.result', 'needs.verify-windows.result'",
        )

    def test_a_record_step_guarded_by_success_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][1]["if"] = "success()"
        self.assert_fails(
            data,
            "never reads 'needs.verify.result', 'needs.verify-windows.result'",
        )

    def test_a_record_step_without_a_resolution_marker_fails(self):
        closing = self.closing().replace(
            "<!-- resolution: %s attempt=%s from=%s at=%s -->", "closed"
        )
        self.assert_fails(
            self.workflow(closing=closing), "records no passing verification"
        )

    def test_a_record_step_without_the_closed_issue_resolution_fails(self):
        closing = self.closing().replace("state=closed", "state=open", 1)
        self.assert_fails(
            self.workflow(closing=closing),
            "does not also record the resolution on a closed tag issue",
        )

    def test_a_record_step_without_pipefail_fails(self):
        script = self.closing().replace("set -o pipefail\n", "")
        self.assert_fails(
            self.workflow(closing=script), "does not run under `set -o pipefail`"
        )

    def test_a_record_step_that_changes_issue_state_fails(self):
        closing = self.closing().replace(
            '  gh issue comment "$number"',
            '  gh issue close "$number"\n  gh issue comment "$number"',
            1,
        )
        self.assertNotEqual(closing, self.closing())
        self.assert_fails(
            self.workflow(closing=closing), "changes issue state itself"
        )

    def test_a_workflow_with_no_reconcile_job_fails(self):
        data = self.workflow()
        del data["jobs"]["reconcile"]
        self.assert_fails(data, "never reconciles the report issue's state")

    def test_a_reconcile_job_without_concurrency_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"].pop("concurrency")
        self.assert_fails(data, "has no concurrency group")

    def test_a_reconcile_job_that_can_run_after_a_failed_report_fails(self):
        for guard in (
            "always()",
            "${{ always() }}",
            "failure()",
            "success()",
            "${{ success() }}",
            "success() || failure()",
        ):
            with self.subTest(guard=guard):
                check_workflows.problems.clear()
                data = self.workflow()
                data["jobs"]["reconcile"]["if"] = guard
                self.assert_fails(
                    data,
                    "must run only after report job 'report' succeeds",
                )

    def test_a_reconcile_group_keyed_on_run_id_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["concurrency"]["group"] = (
            "verify-release-reconcile-${{ github.run_id }}"
        )
        self.assert_fails(data, "must be exactly")

    def test_a_reconcile_group_with_the_event_name_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["concurrency"]["group"] = (
            check_workflows.RECONCILE_GROUP + "-${{ github.event_name }}"
        )
        self.assert_fails(data, "must be exactly")

    def test_a_reconcile_group_using_the_raw_tag_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["concurrency"]["group"] = (
            "verify-release-reconcile-${{"
            " github.event.release.tag_name || inputs.tag }}"
        )
        self.assert_fails(data, "case-safe tag key")

    def test_a_reconcile_job_with_a_different_title_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["env"]["AUDIT_ISSUE"] = (
            "Verify release: failed ("
            "${{ github.event.release.tag_name || inputs.tag }})"
        )
        self.assert_fails(data, "uses a different `AUDIT_ISSUE` title")

    def test_a_report_job_without_a_tag_key_output_fails(self):
        data = self.workflow()
        del data["jobs"]["report"]["outputs"]
        self.assert_fails(data, "case-safe `tag_key` output")

    def test_a_record_step_without_the_author_on_the_closed_lookup_fails(self):
        closing = self.closing().replace(
            check_workflows.RELEASE_CLOSED_ISSUE_LOOKUP,
            check_workflows.RELEASE_CLOSED_ISSUE_LOOKUP.replace(
                check_workflows.ISSUE_API_AUTHOR,
                '(.user.login == "github-actions[bot]")',
            ),
        )
        self.assert_fails(
            self.workflow(closing=closing),
            "closed tag issue when no issue is open through the author-filtered lookup",
        )

    def test_a_reconcile_step_without_the_author_on_either_lookup_fails(self):
        for constant in (
            check_workflows.RELEASE_OPEN_NUMBERS,
            check_workflows.RELEASE_CLOSED_NUMBERS,
        ):
            with self.subTest(constant=constant):
                check_workflows.problems.clear()
                bare = constant.replace(
                    " and " + check_workflows.ISSUE_API_AUTHOR, ""
                )
                self.assertNotEqual(bare, constant)
                reconcile = self.reconcile().replace(constant, bare)
                self.assert_fails(
                    self.workflow(reconcile=reconcile),
                    "author-filtered REST lookups",
                )

    def test_a_reconcile_step_with_the_wrong_comment_author_filter_fails(self):
        reconcile = self.reconcile().replace(
            check_workflows.ISSUE_APP_COMMENT_FILTER,
            'select(.user.login == "github-actions[bot]") | .body',
        )
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not read only the exact app logins",
        )

    def test_a_reconcile_job_that_cancels_in_progress_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["concurrency"]["cancel-in-progress"] = True
        self.assert_fails(data, "does not set `cancel-in-progress: false`")

    def test_a_reconcile_job_without_queue_max_fails(self):
        data = self.workflow()
        del data["jobs"]["reconcile"]["concurrency"]["queue"]
        self.assert_fails(data, "does not set `queue: max`")

    def test_a_reconcile_job_with_a_single_pending_slot_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["concurrency"]["queue"] = "single"
        self.assert_fails(data, "does not set `queue: max`")

    def test_a_reconcile_job_with_queue_max_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_a_renamed_verification_job_fails(self):
        data = self.workflow()
        data["jobs"]["verify"]["name"] = "Verify assets"
        self.assert_fails(data, "release audit reads ")


    def test_a_reconcile_job_without_issues_write_fails(self):
        data = self.workflow()
        data["jobs"]["reconcile"]["permissions"].pop("issues")
        self.assert_fails(data, "does not grant `issues: write`")

    def test_a_reconcile_step_that_does_not_fail_on_a_failed_read_fails(self):
        reconcile = self.reconcile().replace(".body') || exit 1", ".body')", 1)
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "failed body or comments read",
        )

    def test_a_reconcile_step_without_the_newest_run_read_fails(self):
        reconcile = self.reconcile().replace(
            check_workflows.RELEASE_REPORT_READ + "\n", ""
        )
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not compute the newest failure",
        )

    def test_a_reconcile_step_without_a_close_fails(self):
        reconcile = self.reconcile().replace(
            '        gh issue close "$open_number"\n', "        true\n", 1
        )
        self.assertNotEqual(reconcile, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not close each open issue in the newer resolution branch",
        )

    def test_a_reconcile_step_that_closes_only_the_primary_issue_fails(self):
        close_loop = (
            '      while IFS= read -r open_number; do\n'
            '        gh issue close "$open_number"\n'
            '      done <<< "$open_numbers"\n'
        )
        reconcile = self.reconcile().replace(
            close_loop, '      gh issue close "$number"\n', 1
        )
        self.assertNotEqual(reconcile, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not close each open issue in the newer resolution branch",
        )

    def test_a_reconcile_step_that_closes_without_the_reread_guard_fails(self):
        reconcile = self.reconcile().replace("    blocked=''\n", "", 1)
        self.assertNotEqual(reconcile, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not reread each open issue immediately before closing it",
        )

    def test_a_reconcile_step_without_a_reopen_fails(self):
        reconcile = self.reconcile().replace(
            '    gh issue reopen "$reported_issue"\n', "    true\n", 1
        )
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not reopen the closed issue in the newer failure branch",
        )

    def test_a_reconcile_step_with_a_commented_out_close_fails(self):
        reconcile = self.reconcile().replace(
            '        gh issue close "$open_number"\n',
            '        # gh issue close "$open_number"\n',
            1,
        )
        self.assertNotEqual(reconcile, self.reconcile())
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not close each open issue in the newer resolution branch with an "
            "active command line",
        )

    def test_a_reconcile_step_with_a_commented_out_reopen_fails(self):
        reconcile = self.reconcile().replace(
            '    gh issue reopen "$reported_issue"\n',
            '    # gh issue reopen "$reported_issue"\n',
            1,
        )
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not reopen the closed issue in the newer failure branch with an "
            "active command line",
        )

    def test_a_reconcile_step_without_the_open_state_guard_fails(self):
        reconcile = self.reconcile().replace(
            check_workflows.RELEASE_RESOLVED_NEWER_GUARD,
            'if [ -n "$resolved" ]; then',
            1,
        )
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not close open issues only when a resolution is newer",
        )

    def test_a_reconcile_step_without_the_closed_state_guard_fails(self):
        reconcile = self.reconcile().replace(
            '  if [ "$reported_state" = CLOSED ]; then', "  if true; then", 1
        )
        self.assert_fails(
            self.workflow(reconcile=reconcile),
            "does not reopen a closed issue only when a failure is newer",
        )

    def test_a_missing_tag_input_fails(self):
        # Nothing a dispatch can name, so the run verifies nothing and the issue it files
        # has no tag in it.
        inputs = self.dispatch()
        del inputs["tag"]
        self.assert_fails(
            self.workflow(inputs=inputs), "declares no 'tag' input"
        )

    def test_an_optional_tag_input_fails(self):
        # `gh workflow run` sends only the inputs it is given, so an optional one lets a
        # dispatch start with no tag at all and file a report naming no release.
        inputs = self.dispatch(
            tag={
                "description": "Published tag to verify",
                "required": False,
                "type": "string",
            }
        )
        self.assert_fails(
            self.workflow(inputs=inputs), "is not `required: true`"
        )

    def test_a_tag_input_without_the_required_flag_fails(self):
        # `required` is false when it is left out, which is the same optional input as
        # writing `required: false`.
        inputs = self.dispatch(
            tag={"description": "Published tag to verify", "type": "string"}
        )
        self.assert_fails(
            self.workflow(inputs=inputs), "is not `required: true`"
        )

    def test_a_missing_drill_input_fails(self):
        inputs = self.dispatch()
        del inputs["simulate_failure"]
        self.assert_fails(
            self.workflow(inputs=inputs), "declares no 'simulate_failure' input"
        )

    def test_a_non_boolean_drill_input_fails(self):
        # A string input from a plain dispatch reads as 'false' but is truthy wherever the
        # workflow tests it, so the drill would run on every dispatch.
        inputs = self.dispatch(
            simulate_failure={"description": "Drill", "type": "string", "default": ""}
        )
        self.assert_fails(self.workflow(inputs=inputs), "not 'boolean'")

    def test_a_drill_input_defaulting_true_fails(self):
        inputs = self.dispatch(
            simulate_failure={
                "description": "Drill",
                "type": "boolean",
                "default": True,
            }
        )
        self.assert_fails(
            self.workflow(inputs=inputs), "defaults to True instead of false"
        )

    def test_a_workflow_with_no_drill_fails(self):
        self.assert_fails(
            self.workflow(drill="echo no canned failure here"),
            "no step writes the canned",
        )

    def test_a_drill_step_without_the_input_guard_fails(self):
        data = self.workflow()
        data["jobs"]["verify"]["steps"][0].pop("if")
        self.assert_fails(data, "is not gated on inputs.simulate_failure")

    def test_a_drill_step_that_succeeds_fails(self):
        self.assert_fails(
            self.workflow(drill="printf 'FAIL: canned verify-release drill\\n'"),
            "never exits non-zero",
        )

    def test_a_drill_in_the_report_job_fails(self):
        # The job that would run the drill is the job whose failure the drill reports, so a
        # drill placed there is a step nothing runs.
        data = self.workflow()
        data["jobs"]["report"]["steps"].append(data["jobs"]["verify"]["steps"].pop(0))
        self.assert_fails(data, "which the report does not wait on")

    def test_a_report_that_never_reads_the_drill_input_fails(self):
        script = self.filing().replace("inputs.simulate_failure", "inputs.other")
        self.assert_fails(
            self.workflow(filing=script), "never reads inputs.simulate_failure"
        )

    def test_a_report_without_the_drilled_sentence_fails(self):
        script = self.filing().replace("was drilled on run", "was run")
        self.assert_fails(
            self.workflow(filing=script), "no longer prints 'was drilled on run'"
        )

    def test_a_drilled_sentence_outside_the_drill_branch_fails(self):
        # Printed for every run, the sentence would say a real failure was drilled.
        script = self.filing().replace(
            "was drilled on run", "was run"
        ).replace(
            "fi\ngh release download",
            "fi\nprintf 'Verifying %s was drilled on run %s\\n' "
            "\"$RELEASE_TAG\" \"$run_url\"\ngh release download",
            1,
        )
        self.assert_fails(
            self.workflow(filing=script),
            "inside the branch inputs.simulate_failure selects",
        )

    def test_a_report_that_claims_a_failure_before_the_drill_fails(self):
        script = self.filing().replace(
            'if [ "${{ inputs.simulate_failure }}" = \'true\' ]; then',
            "printf 'Verifying %s failed on run %s.\\n' \"$RELEASE_TAG\" \"$run_url\"\n"
            'if [ "${{ inputs.simulate_failure }}" = \'true\' ]; then',
        )
        self.assert_fails(
            self.workflow(filing=script), "before it reads inputs.simulate_failure"
        )

    @unittest.skipUnless(HAVE_YAML, "reading the shipped workflows needs PyYAML")
    def test_the_shipped_verifier_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / "verify-release.yml"
        )
        check_workflows.problems.clear()
        quiet(
            check_workflows.check_verify_report,
            "verify-release.yml",
            yaml.safe_load(path.read_text(encoding="utf-8")),
        )
        self.assertEqual(check_workflows.problems, [])


class CopilotSetupStepsRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, jobs):
        quiet(
            check_workflows.check_copilot_setup_steps,
            "copilot-setup-steps.yml",
            {"jobs": jobs},
        )
        return check_workflows.problems

    def job(self, **fields):
        base = {
            "runs-on": "ubuntu-latest",
            "steps": [{"run": "python -m pip install pyyaml==6.0.3"}],
        }
        base.update(fields)
        return base

    def assert_fails(self, jobs, expected):
        problems = self.failures(jobs)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def steps_failures(self, *steps):
        return self.failures({"copilot-setup-steps": self.job(steps=list(steps))})

    def test_named_job_with_steps_passes(self):
        self.assertEqual(self.failures({"copilot-setup-steps": self.job()}), [])

    def test_several_steps_pass(self):
        job = self.job(
            steps=[
                {"uses": f"actions/checkout@{SHA}"},
                {"run": "python -m pip install pyyaml==6.0.3"},
            ]
        )
        self.assertEqual(self.failures({"copilot-setup-steps": job}), [])

    def test_single_noop_step_fails(self):
        problems = self.steps_failures({"run": "echo ok"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_comment_only_run_fails(self):
        problems = self.steps_failures({"run": "# nothing yet\n\n"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_step_without_uses_or_run_does_not_count(self):
        problems = self.steps_failures({"name": "Placeholder"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_action_step_passes(self):
        self.assertEqual(self.steps_failures({"uses": f"actions/setup-python@{SHA}"}), [])

    def test_checkout_only_job_fails(self):
        problems = self.steps_failures({"uses": f"actions/checkout@{SHA}"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_checkout_twice_still_fails(self):
        problems = self.steps_failures(
            {"uses": f"actions/checkout@{SHA}"}, {"uses": f"actions/checkout@{SHA}"}
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_checkout_with_a_setup_action_passes(self):
        self.assertEqual(
            self.steps_failures(
                {"uses": f"actions/checkout@{SHA}"}, {"uses": f"actions/setup-node@{SHA}"}
            ),
            [],
        )

    def test_checkout_step_with_a_name_is_still_a_checkout(self):
        problems = self.steps_failures(
            {"name": "Checkout repository", "uses": f"actions/checkout@{SHA}"}
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_real_command_passes(self):
        self.assertEqual(self.steps_failures({"run": "npm ci"}), [])

    def test_mixed_noop_and_real_passes(self):
        self.assertEqual(
            self.steps_failures({"run": "echo starting"}, {"run": "npm ci"}), []
        )

    def test_redirect_makes_echo_work(self):
        self.assertEqual(self.steps_failures({"run": "echo pyyaml > requirements.txt"}), [])

    def test_bare_exit_zero_is_a_noop(self):
        problems = self.steps_failures({"run": "true\nexit 0"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("none of them prepares the environment", problems[0])

    def test_nonzero_exit_is_work(self):
        self.assertEqual(self.steps_failures({"run": "exit 1"}), [])

    def test_renamed_job_fails(self):
        problems = self.failures({"setup": self.job()})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no job named 'copilot-setup-steps'", problems[0])
        self.assertIn("'setup'", problems[0])

    def test_empty_steps_fails(self):
        self.assert_fails({"copilot-setup-steps": self.job(steps=[])}, "no steps")

    def test_missing_steps_fails(self):
        job = self.job()
        del job["steps"]
        self.assert_fails({"copilot-setup-steps": job}, "no steps")

    def test_steps_must_be_a_list(self):
        self.assert_fails({"copilot-setup-steps": self.job(steps="echo ok")}, "must be a list")

    def test_job_must_be_a_mapping(self):
        self.assert_fails({"copilot-setup-steps": "oops"}, "must be a mapping")

    def test_no_jobs_fails(self):
        problems = self.failures({})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no jobs mapping", problems[0])

    def test_deleted_or_renamed_file_fails(self):
        quiet(check_workflows.check_copilot_setup_steps, "copilot-setup-steps.yml", None)
        problems = check_workflows.problems
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is missing", problems[0])
        self.assertIn("deleting or renaming the file", problems[0])


class MacOSChecksRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_macos_checks, "macos.yml", data)
        return check_workflows.problems

    def workflow(
        self,
        runner="macos-latest",
        uses=None,
        inputs=None,
        vector_runner="macos-latest",
        vector_run=(
            "python Tools/check-libressl-vector.py --openssl /usr/bin/openssl "
            "--expect-libressl"
        ),
        trace_runner="macos-latest",
        trace_run="python Tools/check-conformance.py --live-trace 127.0.0.1",
    ):
        if uses is None:
            job = {"runs-on": runner, "steps": [{"run": "echo hi"}]}
        else:
            job = {"uses": uses}
            if inputs is not None:
                job["with"] = inputs
        jobs = {"checks": job}
        if vector_runner is not None:
            jobs["libressl"] = {
                "runs-on": vector_runner,
                "steps": [{"run": vector_run}],
            }
        if trace_runner is not None:
            jobs["trace"] = {
                "runs-on": trace_runner,
                "steps": [{"run": trace_run}],
            }
        return {
            "on": {"schedule": [{"cron": "17 5 * * *"}], "workflow_dispatch": None},
            "jobs": jobs,
        }

    def call(self, runner="macos-latest", **kwargs):
        return self.workflow(
            uses="./.github/workflows/core-checks.yml",
            inputs={"runner": runner},
            **kwargs,
        )

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_a_scheduled_macos_call_passes(self):
        self.assertEqual(self.failures(self.call()), [])

    def test_missing_call_fails(self):
        self.assert_fails(
            self.workflow(), "no job calls .github/workflows/core-checks.yml"
        )

    def test_call_on_another_runner_fails(self):
        self.assert_fails(
            self.call(runner="ubuntu-latest"), "passes runner 'ubuntu-latest'"
        )

    def test_missing_libressl_job_fails(self):
        self.assert_fails(
            self.call(vector_runner=None),
            "no job runs Tools/check-libressl-vector.py",
        )

    def test_libressl_job_without_the_flag_fails(self):
        self.assert_fails(
            self.call(
                vector_run="python Tools/check-libressl-vector.py --openssl /usr/bin/openssl"
            ),
            "without --expect-libressl",
        )

    def test_libressl_job_without_the_system_binary_fails(self):
        self.assert_fails(
            self.call(vector_run="python Tools/check-libressl-vector.py --expect-libressl"),
            "without /usr/bin/openssl",
        )

    def test_libressl_job_on_another_runner_fails(self):
        self.assert_fails(
            self.call(vector_runner="ubuntu-latest"),
            "runs Tools/check-libressl-vector.py on 'ubuntu-latest'",
        )

    def test_missing_trace_job_fails(self):
        self.assert_fails(
            self.call(trace_runner=None),
            "no job runs Tools/check-conformance.py",
        )

    def test_trace_job_without_the_flag_fails(self):
        self.assert_fails(
            self.call(trace_run="python Tools/check-conformance.py"),
            "without --live-trace",
        )

    def test_trace_job_on_another_runner_fails(self):
        self.assert_fails(
            self.call(trace_runner="ubuntu-latest"),
            "runs Tools/check-conformance.py on 'ubuntu-latest'",
        )

    def test_call_without_a_runner_input_fails(self):
        self.assert_fails(self.call(runner=""), "passes runner ''")

    def test_missing_schedule_fails(self):
        data = self.call()
        del data["on"]["schedule"]
        self.assert_fails(data, "no schedule cron")

    def test_schedule_without_a_cron_fails(self):
        data = self.call()
        data["on"]["schedule"] = []
        self.assert_fails(data, "no schedule cron")

    def test_missing_dispatch_fails(self):
        data = self.call()
        del data["on"]["workflow_dispatch"]
        self.assert_fails(data, "no longer triggers on workflow_dispatch")

    def test_missing_file_fails(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is missing", problems[0])

    def test_no_jobs_fails(self):
        data = self.call()
        data["jobs"] = {}
        self.assert_fails(data, "no jobs mapping")

    def test_on_must_be_a_mapping(self):
        data = self.call()
        data["on"] = 42
        self.assert_fails(data, "must be a mapping")


class ScheduledAuditRule:
    """Both halves of the rule, for each scheduled audit; the subclasses are the test cases.

    A mixin rather than a test case, so each audit's cases run once: the pin audit keeps its
    reporter's branch chain in the step, and the ruleset audit composes its issue body in
    `Tools/ruleset-audit-issue.sh`, so each has fixtures for the shape it actually has.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[0]
    ISSUE = "Pin audit: a pin no longer matches its release"

    def setUp(self):
        check_workflows.problems.clear()

    def sources(self, body=None, test=True):
        """What the rule reads instead of the tree; None leaves it reading the tree."""
        return None

    def failures(self, data, body=None, test=True):
        quiet(
            check_workflows.check_scheduled_audit,
            f".github/workflows/{self.AUDIT['workflow']}",
            data,
            self.AUDIT,
            sources=self.sources(body, test),
        )
        return check_workflows.problems

    def body_call(self):
        """The lines that compose the issue body, for an audit that has a script; else
        none."""
        return ""

    def drift_spec(self):
        """The second drill, where the audit declares one; None for the pin audit."""
        return (self.AUDIT.get("drill") or {}).get("drift")

    def shapes_map(self):
        """The drills that reach the branches for output that named no check, by name."""
        return (self.AUDIT.get("drill") or {}).get("shapes") or {}

    def shapes_spec(self):
        return tuple(self.shapes_map().values())

    def shape_spec(self, key):
        return self.shapes_map().get(key)

    def shape_step(self, shape, guard=None, run=None):
        """A dispatch-only step that fails a run with the shape its branch is for."""
        if run is None:
            if shape["writes_log"]:
                run = (
                    "printf 'Traceback (most recent call last):\\n"
                    + shape["marker"]
                    + f"\\n' > {shape['log']}\\nexit 1"
                )
            else:
                run = f"printf '{shape['marker']}'\\nexit 1"
        step = {"name": f"Simulate the {shape['what']}", "run": run}
        if guard is None:
            guard = "${{ inputs." + shape["input"] + " }}"
        if guard is not False:
            step["if"] = guard
        return step

    def drill(self, guard=None, run=None):
        """The dispatch-only step that fails an audit on purpose, for its issue steps."""
        spec = self.AUDIT["drill"]
        if run is None:
            run = f"printf 'FAIL: {spec['marker']}' > {spec['log']}\nexit 1"
        step = {"name": "Simulate a failed audit", "run": run}
        if guard is None:
            guard = "${{ inputs." + spec["input"] + " }}"
        if guard is not False:
            step["if"] = guard
        return step

    def drift_step(self, guard=None, run=None):
        """The second dispatch-only step, which writes a drift-shaped failure."""
        spec = self.drift_spec()
        if run is None:
            run = (
                f"printf 'FAIL: {spec['marker']}: ruleset 27486599 no longer requires it' "
                f"> {spec['log']}\nexit 1"
            )
        step = {"name": "Simulate a drifted ruleset", "run": run}
        if guard is None:
            guard = "${{ inputs." + spec["input"] + " }}"
        if guard is not False:
            step["if"] = guard
        return step

    def dispatch(self, default=False, kind="boolean", declared=True, drift=None, shapes=None):
        """The `workflow_dispatch` value: None for an audit that has no drill."""
        spec = self.AUDIT.get("drill")
        if not spec:
            return None
        inputs = {}
        if declared:
            inputs[spec["input"]] = {
                "description": "drill the issue steps",
                "type": kind,
                "default": default,
            }
        drift_spec = spec.get("drift")
        if drift_spec:
            wanted = drift or {}
            if wanted.get("declared", True):
                inputs[drift_spec["input"]] = {
                    "description": "drill the drift wording",
                    "type": wanted.get("kind", "boolean"),
                    "default": wanted.get("default", False),
                }
        for key, shape in (spec.get("shapes") or {}).items():
            wanted = (shapes or {}).get(key) or {}
            if wanted.get("declared", True):
                inputs[shape["input"]] = {
                    "description": f"drill the {shape['what']}",
                    "type": wanted.get("kind", "boolean"),
                    "default": wanted.get("default", False),
                }
        return {"inputs": inputs}

    def drill_inputs(self):
        """Every dispatch input that reaches the reporter: both drills and each shape."""
        spec = self.AUDIT.get("drill") or {}
        names = []
        if spec.get("input"):
            names.append(spec["input"])
        if spec.get("drift"):
            names.append(spec["drift"]["input"])
        for shape in (spec.get("shapes") or {}).values():
            names.append(shape["input"])
        return names

    def drilled_run(self, run):
        """`run` with the drill-title choice the rule looks for in the reporter."""
        if (
            not self.AUDIT.get("drill_issue")
            or LOOKUP not in run
            or "$AUDIT_DRILL_ISSUE" in run
        ):
            return run
        guard = " || ".join(
            f'[ "${{{{ inputs.{name} }}}}" = \'true\' ]'
            for name in self.drill_inputs()
        )
        return run.replace(
            LOOKUP,
            f'if {guard}; then\n  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\nfi\n' + LOOKUP,
            1,
        )

    def cleaned_run(self, run):
        """`run` with the drill cleanup a passing run needs after it closes the real
        issue."""
        if (
            not self.AUDIT.get("drill_issue")
            or LOOKUP not in run
            or "$AUDIT_DRILL_ISSUE" in run
        ):
            return run
        tail = (
            check_workflows.ISSUE_CLOSE_FAILED_TEST + "\n  exit 1\nfi"
        )
        head = run.rstrip("\n")
        while head.endswith(tail):
            head = head[: -len(tail)].rstrip("\n")
        return head + (
            '\nAUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            + LOOKUP
            + '\nif [ -n "$number" ]; then\n  '
            + check_workflows.ISSUE_READ_RUNS
            + '\n  gh issue close "$number" --comment "A drill\'s issue is closed by a later '
            'passing run."\n  '
            + check_workflows.ISSUE_READ_AFTER_CLOSE_CALL
            + "\n  "
            + check_workflows.ISSUE_NEWER_REPORT
            + '\n    gh issue reopen "$number"\n  fi\n'
            "fi\n"
            + tail
        )

    def closer(self, run=None, token=None, pipefail=True):
        # The default closer carries the newest-report read and its guard, because every
        # entry in `SCHEDULED_AUDITS` declares `newest`: a fixture without them would be
        # refused by the rule that holds the shipped workflows, not by the fault under test.
        step = {
            "name": "Close the audit issue",
            "if": "success()",
            "run": run
            or ("set -o pipefail\n" if pipefail else "")
            + read_runs_helper()
            + check_workflows.ISSUE_CLOSE_FAILED_INIT
            + "\n"
            + check_workflows.ISSUE_RUN_ID
            + "\n"
            + LOOKUP
            + '\nif [ -n "$number" ]; then\n  '
            + check_workflows.ISSUE_READ_RUNS
            + '\n  ' + check_workflows.ISSUE_NEWER_REPORT + '\n'
            '    printf \'a newer run reported, so the issue stays open\\n\'\n'
            "  else\n"
            '    gh issue close "$number" --comment "$AUDIT_ISSUE"\n'
            "    "
            + check_workflows.ISSUE_READ_AFTER_CLOSE_CALL
            + "\n    "
            + check_workflows.ISSUE_NEWER_REPORT
            + '\n      gh issue reopen "$number"\n'
            "    fi\n"
            "  fi\n"
            "fi\n"
            + check_workflows.ISSUE_CLOSE_FAILED_TEST
            + "\n  exit 1\nfi",
        }
        if token is not False:
            step["env"] = {"GH_TOKEN": token or "${{ secrets.GITHUB_TOKEN }}"}
        step["run"] = self.cleaned_run(step["run"])
        return step

    def workflow(
        self,
        env=None,
        run=None,
        timeout=15,
        reporter=True,
        closer=True,
        title=None,
        drill=None,
        drift=None,
        shapes=None,
        dispatch=None,
        push=True,
    ):
        step = {
            "name": "Run the audit",
            "run": run if run is not None else audit_run(self.AUDIT["script"]),
        }
        if env is not None:
            step["env"] = env
        steps = [step]
        if self.AUDIT.get("drill") and drill is not False:
            steps.insert(0, self.drill() if drill is None else drill)
        if self.drift_spec() and drift is not False:
            steps.insert(0, self.drift_step() if drift is None else drift)
        if self.shapes_spec() and shapes is not False:
            overrides = shapes or {}
            placed = 0
            for key in self.shapes_map():
                step = overrides.get(key)
                if step is False:
                    continue
                steps.insert(placed, step or self.shape_step(self.shape_spec(key)))
                placed += 1
        if reporter is not False:
            steps.append(self.reporter() if reporter is True else reporter)
        if closer is not False:
            steps.append(self.closer() if closer is True else closer)
        job = {"runs-on": "ubuntu-latest", "steps": steps}
        serial_group = check_workflows.issue_body_group(self.AUDIT)
        if serial_group is not None:
            job["concurrency"] = {
                "group": serial_group,
                "cancel-in-progress": False,
            }
            if self.AUDIT["workflow"] in check_workflows.ISSUE_BODY_QUEUE_AUDITS:
                job["concurrency"]["queue"] = "max"
        if timeout is not None:
            job["timeout-minutes"] = timeout
        if title is None:
            title = self.ISSUE
        if title is not False:
            job["env"] = {"AUDIT_ISSUE": title}
            if self.AUDIT.get("drill_issue"):
                job["env"][self.AUDIT["drill_issue"]["title"]] = DRILL_ISSUE
        trigger = {
            "schedule": [{"cron": "43 6 * * *"}],
            "workflow_dispatch": (
                self.dispatch(**dispatch) if isinstance(dispatch, dict) else self.dispatch()
            ),
        }
        if push is not False:
            trigger["push"] = {"branches": ["main"]} if push is True else push
        return {"on": trigger, "jobs": {"audit": job}}

    def token(self):
        return {"GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"}

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def assert_reports(self, data, expected):
        """The rule fails, and one of its messages names `expected`.

        For a break two rules see at once: a step with no pinned lookup also reads no
        `$AUDIT_ISSUE`, and each rule says its own part rather than one hiding the other.
        """
        problems = self.failures(data)
        self.assertTrue(any(expected in problem for problem in problems), problems)

    def test_the_shipped_shape_passes(self):
        self.assertEqual(self.failures(self.workflow(env=self.token())), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_workflow_satisfies_the_rule(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / self.AUDIT["workflow"]
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(self.failures(data), [])

    def serial_group(self):
        """The audit's serialized group; skip when this audit has no shared issue body."""
        group = check_workflows.issue_body_group(self.AUDIT)
        if group is None:
            self.skipTest("this audit does not replace a shared issue body")
        return group

    def test_an_issue_body_audit_requires_the_fixed_concurrency_group(self):
        self.serial_group()
        data = self.workflow(env=self.token())
        del data["jobs"]["audit"]["concurrency"]
        self.assert_fails(data, "does not set job-level concurrency.group")

    def test_an_issue_body_audit_rejects_a_per_run_concurrency_group(self):
        group = self.serial_group()
        data = self.workflow(env=self.token())
        data["jobs"]["audit"]["concurrency"]["group"] = group + "-${{ github.run_id }}"
        self.assert_fails(data, "does not set job-level concurrency.group")

    def test_an_issue_body_audit_must_not_cancel_a_running_edit(self):
        self.serial_group()
        data = self.workflow(env=self.token())
        data["jobs"]["audit"]["concurrency"]["cancel-in-progress"] = True
        self.assert_fails(data, "does not set `cancel-in-progress: false`")

    def test_an_issue_body_audit_must_set_cancel_in_progress_false(self):
        self.serial_group()
        data = self.workflow(env=self.token())
        del data["jobs"]["audit"]["concurrency"]["cancel-in-progress"]
        self.assert_fails(data, "does not set `cancel-in-progress: false`")

    def queued_group(self):
        """The group of an audit that retains pending runs with queue: max."""
        if self.AUDIT["workflow"] not in check_workflows.ISSUE_BODY_QUEUE_AUDITS:
            self.skipTest("this audit separates drills into another group")
        return self.serial_group()

    def test_an_issue_body_audit_keeps_drills_out_of_the_real_group(self):
        if self.AUDIT["workflow"] in check_workflows.ISSUE_BODY_QUEUE_AUDITS:
            self.skipTest("this audit retains pending runs with queue: max")
        self.serial_group()
        base = check_workflows.ISSUE_BODY_JOB_GROUPS[self.AUDIT["workflow"]]
        data = self.workflow(env=self.token())
        data["jobs"]["audit"]["concurrency"]["group"] = base
        self.assert_fails(data, "a drill can replace a waiting real audit")

    def test_an_issue_body_audit_group_names_every_drill_input(self):
        if self.AUDIT["workflow"] in check_workflows.ISSUE_BODY_QUEUE_AUDITS:
            self.skipTest("this audit retains pending runs with queue: max")
        group = self.serial_group()
        for name in self.drill_inputs():
            with self.subTest(drill=name):
                check_workflows.problems.clear()
                data = self.workflow(env=self.token())
                data["jobs"]["audit"]["concurrency"]["group"] = group.replace(
                    f"inputs.{name}", "inputs.another_drill"
                )
                self.assert_fails(data, "a drill can replace a waiting real audit")

    def test_a_queued_issue_body_audit_requires_queue_max(self):
        self.queued_group()
        data = self.workflow(env=self.token())
        del data["jobs"]["audit"]["concurrency"]["queue"]
        self.assert_fails(data, "does not set `queue: max`")

    def test_a_queued_issue_body_audit_rejects_a_single_pending_slot(self):
        self.queued_group()
        data = self.workflow(env=self.token())
        data["jobs"]["audit"]["concurrency"]["queue"] = "single"
        self.assert_fails(data, "does not set `queue: max`")

    def test_a_queued_issue_body_audit_accepts_queue_max(self):
        self.queued_group()
        self.assertEqual(self.failures(self.workflow(env=self.token())), [])

    def test_missing_file_fails(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is missing", problems[0])

    def test_missing_schedule_fails(self):
        data = self.workflow(env=self.token())
        del data["on"]["schedule"]
        # Without the cron a merge still runs the audit, so the failure names that
        # remaining start instead of leaving the reader to wait for a slot that is gone.
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no schedule cron", problems[0])
        self.assertIn("until the next merge to `main` or a hand dispatch", problems[0])
        # The lead-in has already said the cron is what is gone, so a sentence that goes
        # on to say the audit no longer runs daily says it twice.
        self.assertNotIn("no longer runs daily", problems[0])

    def test_a_weekly_cron_fails(self):
        data = self.workflow(env=self.token())
        data["on"]["schedule"] = [{"cron": "43 6 * * 1"}]
        self.assert_fails(data, "does not run every day")

    def test_missing_dispatch_fails(self):
        data = self.workflow(env=self.token())
        del data["on"]["workflow_dispatch"]
        # The schedule is not the only start left: a merge to `main` runs it too, so the
        # failure names both rather than sending the reader to wait for the cron.
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer triggers on workflow_dispatch", problems[0])
        self.assertIn("until the next scheduled run or a merge to `main`", problems[0])
        # The lost trigger is the lead-in's news; the tail adds only when a run reaches
        # the audit now, rather than repeating that it cannot be asked for by hand.
        self.assertNotIn("on demand", problems[0])

    def test_missing_push_trigger_fails(self):
        data = self.workflow(env=self.token(), push=False)
        self.assert_fails(data, "no longer triggers on a push to `main`")

    def test_a_push_that_skips_main_fails(self):
        data = self.workflow(env=self.token(), push={"branches": ["release"]})
        self.assert_fails(data, "push trigger does not reach `main`")

    def test_a_push_ignoring_main_fails(self):
        data = self.workflow(env=self.token(), push={"branches-ignore": ["main"]})
        self.assert_fails(data, "push trigger does not reach `main`")

    def test_a_bare_push_reaches_every_branch_and_passes(self):
        self.assertEqual(
            self.failures(self.workflow(env=self.token(), push=None)), []
        )

    def test_a_quantifier_pattern_is_read_as_github_reads_it(self):
        # `+` repeats the character before it, which GitHub's syntax allows and fnmatch
        # would read as a literal plus.
        self.assertEqual(
            self.failures(
                self.workflow(env=self.token(), push={"branches": ["ma+in"]})
            ),
            [],
        )
        self.assert_fails(
            self.workflow(env=self.token(), push={"branches-ignore": ["ma+in"]}),
            "push trigger does not reach `main`",
        )

    def test_an_exclusion_after_the_glob_that_matched_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), push={"branches": ["*", "!main"]}),
            "push trigger does not reach `main`",
        )

    def test_a_re_inclusion_after_the_exclusion_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow(
                    env=self.token(), push={"branches": ["*", "!main", "main"]}
                )
            ),
            [],
        )

    def test_a_push_filtered_to_tags_alone_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), push={"tags": ["v*"]}),
            "push trigger does not reach `main`",
        )

    def test_a_push_filtered_by_paths_fails(self):
        # GitHub needs both filters to match, so a merge that changes other files runs
        # nothing: the audit would keep its old success while the watchdog counts hours.
        self.assert_fails(
            self.workflow(
                env=self.token(), push={"branches": ["main"], "paths": ["Tools/**"]}
            ),
            "push trigger filters by paths",
        )

    def test_a_push_ignoring_paths_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(),
                push={"branches": ["main"], "paths-ignore": ["docs/**"]},
            ),
            "push trigger filters by paths-ignore",
        )

    def test_a_push_that_is_not_a_mapping_fails(self):
        # `push: []` is not a trigger GitHub can read, so it refreshes nothing either.
        self.assert_fails(
            self.workflow(env=self.token(), push=[]),
            "rather than a mapping, which GitHub cannot read",
        )

    def test_tags_beside_a_branch_filter_pass(self):
        self.assertEqual(
            self.failures(
                self.workflow(
                    env=self.token(), push={"branches": ["main"], "tags": ["v*"]}
                )
            ),
            [],
        )

    def test_a_push_glob_covering_main_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow(env=self.token(), push={"branches": ["*"]})
            ),
            [],
        )

    def test_missing_token_fails(self):
        self.assert_fails(
            self.workflow(env={"OTHER": "x"}), "sets no GITHUB_TOKEN"
        )

    def test_no_env_at_all_fails(self):
        self.assert_fails(self.workflow(), "sets no GITHUB_TOKEN")

    def test_missing_timeout_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), timeout=None), "no positive timeout-minutes"
        )

    def test_missing_command_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), run="python Tools/check-links.py"),
            f"no step invokes {self.AUDIT['script']}",
        )

    def test_a_command_that_only_names_the_script_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), run=f"echo {self.AUDIT['script']}"),
            f"no step invokes {self.AUDIT['script']}",
        )

    def test_grepping_the_script_is_not_an_invocation(self):
        self.assert_fails(
            self.workflow(env=self.token(), run=f"grep -c . {self.AUDIT['script']}"),
            f"no step invokes {self.AUDIT['script']}",
        )

    def test_an_interpreter_with_flags_and_a_version_passes(self):
        run = (
            "\n".join(check_workflows.AUDIT_OBSERVED_AT)
            + "\n"
            + f"python3.12 -u -B {self.AUDIT['script']}"
        )
        self.assertEqual(
            self.failures(self.workflow(env=self.token(), run=run)),
            [],
        )

    def audit_step(self, data):
        return next(
            step
            for step in data["jobs"]["audit"]["steps"]
            if step.get("name") == "Run the audit"
        )

    def test_an_audit_step_that_uses_the_runner_clock_fails(self):
        data = self.workflow(env=self.token())
        self.audit_step(data)["run"] = (
            'echo "OBSERVED_AT=$(date +%s)" >> "$GITHUB_ENV"\n'
            + f"python {self.AUDIT['script']}"
        )
        self.assert_fails(
            data,
            "does not record the observation time from a GitHub API response header",
        )

    def test_an_audit_step_that_records_the_time_after_the_audit_fails(self):
        data = self.workflow(env=self.token())
        self.audit_step(data)["run"] = (
            f"python {self.AUDIT['script']}\n"
            + "\n".join(check_workflows.AUDIT_OBSERVED_AT)
        )
        self.assert_fails(
            data,
            "records its observation time only after the audit started",
        )

    def test_an_audit_step_that_also_reads_the_runner_clock_fails(self):
        data = self.workflow(env=self.token())
        self.audit_step(data)["run"] += (
            '\necho "OBSERVED_AT=$(date +%s)" >> "$GITHUB_ENV"'
        )
        self.assert_fails(
            data,
            "reads its observation time from the runner clock",
        )

    def test_a_report_that_also_reads_the_runner_clock_fails(self):
        data = self.workflow(env=self.token())
        step = next(
            step
            for step in data["jobs"]["audit"]["steps"]
            if step.get("name") == "Open or refresh the audit issue"
        )
        step["run"] += "\nobserved_at=${OBSERVED_AT:-$(date +%s)}"
        self.assert_fails(
            data,
            "also reads the observation time from the runner clock",
        )

    def test_a_dropped_issue_step_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=False),
            "no step opens or refreshes an issue",
        )

    def test_a_closer_alone_is_not_a_report(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=False, closer=self.closer()),
            "no step opens or refreshes an issue",
        )

    def test_a_report_without_a_failure_guard_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(guard="success()")),
            "has no if: failure()",
        )

    def test_a_report_with_no_guard_at_all_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(guard=None)),
            "has no if: failure()",
        )

    def test_a_report_that_cannot_open_the_issue_fails(self):
        # A reporter that reaches for a comment instead of opening the issue: the first
        # failure of all is then written where no issue exists yet. The same edit is also
        # the other form beside a replaced body, so two rules name it and neither hides
        # the other.
        run = self.reporter()["run"].replace("gh issue create", "gh issue comment")
        self.assert_reports(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "cannot open an issue",
        )

    def test_a_report_that_cannot_refresh_the_issue_fails(self):
        # The same step with its replacement taken out: a second failure is then reported
        # nowhere once the first one's issue is open.
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if "issue edit" not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "cannot refresh the issue",
        )

    def reporter_as(self, run):
        """The reporter fixture with exactly this script, whatever its audit's shape is.

        The pin audit's fixture wraps a given script in its branch chain, which a case that
        has already built the whole script must not get twice; the ruleset audit's has no
        chain in the step and takes the script as it is.
        """
        try:
            return self.reporter(run=run, drill=False)
        except TypeError:
            return self.reporter(run=run)

    def test_a_report_that_refreshes_with_the_other_form_fails(self):
        # Each audit names how a later failure reaches the issue the first one filed: a
        # replaced body, which always reads as what this run found. The other form is a
        # failure, so no audit can drift back into a comment per run.
        run = self.reporter()["run"].replace("gh issue edit", "gh issue comment")
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter_as(run)),
            "cannot refresh the issue",
        )

    def test_a_report_that_refreshes_both_ways_fails(self):
        run = self.reporter()["run"] + "\ngh issue comment 7 --body x"
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter_as(run)),
            "also runs `gh issue comment`",
        )

    def test_a_report_that_never_reads_when_the_open_body_was_observed_fails(self):
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_BODY_AT not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never reads when the open body's report was observed",
        )

    def test_a_report_that_never_observes_the_time_it_judged_fails(self):
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_OBSERVED_AT not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never records when it observed what it judged",
        )

    def test_a_report_that_builds_its_marker_before_marking_the_observation_fails(self):
        lines = self.reporter()["run"].splitlines()
        at = next(
            i for i, line in enumerate(lines) if line.strip() == check_workflows.ISSUE_RUN_MARKER
        )
        removed = lines.pop(at)
        observed = next(
            i
            for i, line in enumerate(lines)
            if line.strip() == check_workflows.ISSUE_OBSERVED_AT
        )
        lines.insert(observed, removed)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run="\n".join(lines))),
            "does not set its observation time and run marker before it compares",
        )

    def test_a_report_that_never_reads_the_open_body_marker_fails(self):
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_BODY_RUN not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never reads the newest report on the open issue",
        )

    def test_a_report_that_never_checks_for_a_newer_open_body_fails(self):
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_BODY_OLDER_GUARD not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never checks whether a newer run already wrote the open body",
        )

    def test_a_report_that_skips_reconcile_after_edit_fails(self):
        lines = self.reporter()["run"].splitlines()
        at = next(i for i, line in enumerate(lines) if "gh issue edit" in line)
        self.assertEqual(lines[at + 1].strip(), check_workflows.ISSUE_RECONCILE_CALL)
        del lines[at + 1]
        run = "\n".join(lines)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "writes a failure report without calling reconcile_issue after it",
        )

    def test_a_report_without_the_reconcile_helper_fails(self):
        run = self.reporter()["run"].replace(
            "reconcile_issue() {", "reconcile_old() {", 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not define reconcile_issue",
        )

    def test_a_report_that_sets_run_id_after_the_older_body_guard_fails(self):
        lines = self.reporter()["run"].splitlines()
        at = next(
            i for i, line in enumerate(lines) if line.strip() == check_workflows.ISSUE_RUN_ID
        )
        removed = lines.pop(at)
        guard = next(
            i
            for i, line in enumerate(lines)
            if check_workflows.ISSUE_BODY_OLDER_GUARD in line
        )
        lines.insert(guard + 1, removed)
        run = "\n".join(lines)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not set `run_id` before it compares",
        )

    def test_a_report_that_rewrites_without_reading_the_open_body_fails(self):
        # The opening line names the run, so a step that always edits rewrites the same
        # finding set every night. Reading what the open issue quotes is what lets a
        # repeated set write nothing.
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if 'gh issue view "$number"' not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never reads the open issue's own body",
        )

    def test_a_report_that_rewrites_every_run_fails(self):
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_BODY_DIFFERS not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never compares the two before it rewrites the body",
        )

    def test_a_report_that_edits_beside_the_comparison_fails(self):
        # The comparison can be there and decide nothing: a step that leaves its branch
        # empty and runs the edit on the next line keeps all three fragments and rewrites a
        # body that already names these findings. The write has to sit inside the branch.
        lines = self.reporter()["run"].splitlines()
        at = next(
            i for i, line in enumerate(lines) if check_workflows.ISSUE_BODY_DIFFERS in line
        )
        indent = lines[at][: len(lines[at]) - len(lines[at].lstrip())]
        end = next(i for i in range(at + 1, len(lines)) if lines[i] == indent + "fi")
        edit = next(i for i in range(at, end) if "gh issue edit" in lines[i])
        moved = [lines.pop(edit)]
        if edit < len(lines) and lines[edit].strip() == check_workflows.ISSUE_RECONCILE_CALL:
            moved.append(lines.pop(edit))
        lines.insert(at + 1, indent + "  :")
        end = next(i for i in range(at + 1, len(lines)) if lines[i] == indent + "fi")
        lines[end + 1 : end + 1] = moved
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run="\n".join(lines))),
            "outside the comparison",
        )

    def test_a_report_without_run_id_before_the_older_guard_fails(self):
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_RUN_ID not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not set `run_id` before it compares",
        )

    def test_a_report_that_puts_the_comparison_outside_the_older_guard_fails(self):
        lines = self.reporter()["run"].splitlines()
        guard = next(
            i for i, line in enumerate(lines) if check_workflows.ISSUE_BODY_OLDER_GUARD in line
        )
        guard_indent = lines[guard][: len(lines[guard]) - len(lines[guard].lstrip())]
        outer_fi = next(i for i in range(guard + 1, len(lines)) if lines[i] == guard_indent + "fi")
        diff = next(
            i
            for i, line in enumerate(lines)
            if i > guard and check_workflows.ISSUE_BODY_DIFFERS in line
        )
        diff_indent = lines[diff][: len(lines[diff]) - len(lines[diff].lstrip())]
        diff_end = next(
            i for i in range(diff + 1, len(lines)) if lines[i] == diff_indent + "fi"
        )
        block = lines[diff : diff_end + 1]
        del lines[diff : diff_end + 1]
        outer_fi = next(i for i in range(guard + 1, len(lines)) if lines[i] == guard_indent + "fi")
        lines[outer_fi + 1 : outer_fi + 1] = block
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run="\n".join(lines))),
            "puts the findings comparison outside the branch that admits an older body",
        )

    def test_a_report_without_an_else_on_the_older_guard_fails(self):
        lines = self.reporter()["run"].splitlines()
        guard = next(
            i
            for i, line in enumerate(lines)
            if check_workflows.ISSUE_BODY_OLDER_GUARD in line
        )
        indent = lines[guard][: len(lines[guard]) - len(lines[guard].lstrip())]
        guard_else = next(
            i for i in range(guard + 1, len(lines)) if lines[i] == indent + "else"
        )
        guard_fi = next(
            i for i in range(guard_else + 1, len(lines)) if lines[i] == indent + "fi"
        )
        lines[guard_else] = indent + "fi"
        del lines[guard_fi]
        run = "\n".join(lines)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "has no `else` branch on its freshness guard",
        )

    def test_a_dropped_close_step_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), closer=False),
            "no step closes the issue",
        )

    def test_a_closer_without_a_success_guard_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(),
                closer={"name": "Close the audit issue", "if": "always()", "run": "gh issue close 7"},
            ),
            "has no if: success()",
        )

    def test_a_job_without_the_shared_title_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), title=False),
            "the job defines no AUDIT_ISSUE",
        )

    def test_an_empty_shared_title_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), title="   "),
            "sets AUDIT_ISSUE to an empty value",
        )

    def test_a_report_that_keeps_its_own_title_fails(self):
        # A step that files the issue under a title of its own drifts from the closer's copy
        # by a character, and the closer then finds nothing. It has no pinned lookup either,
        # so the lookup rule fails beside this one rather than instead of it.
        self.assert_reports(
            self.workflow(
                env=self.token(),
                reporter=self.reporter(
                    run="set -o pipefail\n"
                    + body_refresh("body.md").replace(
                        '--title "$AUDIT_ISSUE"', "--title 'Audit: mine'"
                    )
                ),
            ),
            "the step that reports a failure does not take the title from $AUDIT_ISSUE",
        )

    def test_a_closer_that_keeps_its_own_title_fails(self):
        # A closer searching a title of its own closes nothing the reporter opened, and one
        # with no pinned lookup is reported by the lookup rule too.
        self.assert_reports(
            self.workflow(
                env=self.token(),
                closer=self.closer(
                    run="set -o pipefail\ngh issue close 7 --comment 'fixed'"
                ),
            ),
            "the step that closes the issue on a pass does not take the title from "
            "$AUDIT_ISSUE",
        )

    def test_a_report_without_gh_repo_fails(self):
        # A failed checkout leaves no `origin`, and the step that reports that failure is the
        # one such a run reaches: without the repository named, `gh` files nothing.
        step = self.reporter()
        del step["env"]["GH_REPO"]
        self.assert_fails(
            self.workflow(env=self.token(), reporter=step),
            "does not set GH_REPO from github.repository",
        )

    def test_a_report_gh_repo_from_somewhere_else_fails(self):
        step = self.reporter()
        step["env"]["GH_REPO"] = "${{ env.MY_REPO }}"
        self.assert_fails(
            self.workflow(env=self.token(), reporter=step),
            "does not set GH_REPO from github.repository",
        )

    def test_a_report_without_gh_token_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(token=False)),
            "the step that reports a failure sets no GH_TOKEN",
        )

    def test_a_closer_without_gh_token_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), closer=self.closer(token=False)),
            "the step that closes the issue on a pass sets no GH_TOKEN",
        )

    def test_a_report_gh_token_from_somewhere_else_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(token="${{ env.MY_TOKEN }}")),
            "instead of ${{ secrets.GITHUB_TOKEN }}",
        )

    def test_a_closer_literal_gh_token_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), closer=self.closer(token="ghp_example")),
            "instead of ${{ secrets.GITHUB_TOKEN }}",
        )

    def test_a_report_without_pipefail_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(pipefail=False)),
            "the step that reports a failure does not set `set -o pipefail`",
        )

    def test_a_closer_without_pipefail_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), closer=self.closer(pipefail=False)),
            "the step that closes the issue on a pass does not set `set -o pipefail`",
        )

    def test_a_report_without_an_issue_limit_fails(self):
        # The lookup is pinned whole, so dropping its limit is a different line. `gh issue
        # list` answers with the 30 newest issues unless told otherwise, and the audit issue
        # — open from the first failure — is the first to fall off that page: the step would
        # read it as "no issue open" and file a second one.
        run = self.reporter()["run"].replace(" --limit 1000", "", 1)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_closer_without_an_issue_limit_fails(self):
        # The same truncation leaves the closer green over an issue it never closed.
        run = self.closer()["run"].replace(" --limit 1000", "", 1)
        self.assert_fails(
            self.workflow(env=self.token(), closer=self.closer(run=run)),
            "the step that closes the issue on a pass must find the issue through",
        )

    def test_a_report_without_the_miss_diagnostic_fails(self):
        # The author the lookup tests is a guess about one login's rendering, so a step that
        # keeps no issue prints what the listing held: the next miss then names the form
        # `gh` printed instead of costing another guess at it.
        run = self.reporter()["run"].replace(MISS + "\n", "", 1)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_miss_diagnostic_before_the_lookup_fails(self):
        # The diagnostic reads the number the lookup set, so it has to follow that line: one
        # moved above it prints a list for a lookup that had not run yet.
        run = self.reporter()["run"].replace(MISS + "\n", "", 1).replace(
            LOOKUP, MISS + "\n" + LOOKUP, 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_lookup_at_ghs_default_limit_fails(self):
        # A limit at the default reads the same page, so the audit issue is still the first
        # to drop; the pinned line carries 1000.
        run = self.reporter()["run"].replace("--limit 1000", "--limit 30", 1)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_second_lookup_beside_the_pinned_one_fails(self):
        # A lookup added beside the pinned one is not covered by its arguments, and the rule
        # stops at the pin rather than guessing what the second line meant.
        run = self.reporter()["run"].replace(
            MISS, "gh issue list --state open | head -1", 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "has 2 line(s) naming it",
        )

    def test_a_lookup_split_over_two_lines_fails(self):
        # The pin is one line, so a command wrapped over two is a different line even when it
        # means the same thing: the step has to carry the form that was judged.
        run = self.reporter()["run"].replace(
            "gh issue list --state open --limit 1000",
            "gh issue list --state open \\\n  --limit 1000",
            1,
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_comment_naming_the_lookup_fails(self):
        # Nothing but the pinned line may name the command: a comment that names it was read
        # as code by the old rule, and one kept here would hide a second lookup from anyone
        # reading this rule.
        run = self.reporter()["run"].replace(
            LOOKUP, LOOKUP + "\n# the lookup used to be gh issue list | head -1"
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "has 3 line(s) naming it",
        )

    def newest(self, close):
        """`close` behind the newest-report read and guard every entry now declares.

        The default closer carries them, so a test that writes a run of its own has to as
        well: without it the rule reports the missing guard beside the fault under test,
        and `assert_fails` holds each case to one problem.
        """
        return (
            read_runs_helper()
            + check_workflows.ISSUE_CLOSE_FAILED_INIT
            + "\n"
            + check_workflows.ISSUE_RUN_ID
            + "\n"
            + check_workflows.ISSUE_READ_RUNS
            + "\n"
            + check_workflows.ISSUE_NEWER_REPORT + '\n'
            + '  printf \'a newer run reported, so the issue stays open\\n\'\n'
            + "else\n"
            + close
            + "\n  "
            + check_workflows.ISSUE_READ_AFTER_CLOSE_CALL
            + "\n  "
            + check_workflows.ISSUE_NEWER_REPORT
            + '\n    gh issue reopen "$number"\n  fi'
            + "\nfi\n"
            + check_workflows.ISSUE_CLOSE_FAILED_TEST
            + "\n  exit 1\nfi"
        )

    def test_a_closer_with_no_lookup_at_all_fails(self):
        run = "set -o pipefail\n" + self.newest(
            'gh issue close 7 --comment "$AUDIT_ISSUE"'
        )
        self.assert_fails(
            self.workflow(env=self.token(), closer=self.closer(run=run)),
            "the step that closes the issue on a pass must find the issue through",
        )

    def test_the_combined_set_spelling_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow(
                    env=self.token(),
                    closer=self.closer(
                        run="set -euo pipefail\n"
                        + self.newest(
                            LOOKUP
                            + "\n"
                            'gh issue close "$number" --comment "$AUDIT_ISSUE"'
                        )
                    ),
                )
            ),
            [],
        )

    def test_a_closer_that_only_mentions_pipefail_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(),
                closer=self.closer(
                    run="# set -o pipefail\n"
                    + self.newest(
                        LOOKUP + "\n" 'gh issue close 7 --comment "$AUDIT_ISSUE"'
                    )
                ),
            ),
            "the step that closes the issue on a pass does not set `set -o pipefail`",
        )

    def test_the_reporter_and_the_closer_together_pass(self):
        self.assertEqual(
            self.failures(
                self.workflow(env=self.token(), reporter=self.reporter(), closer=self.closer())
            ),
            [],
        )

    def test_a_literal_token_value_fails(self):
        self.assert_fails(
            self.workflow(env={"GITHUB_TOKEN": "ghp_example"}),
            "instead of ${{ secrets.GITHUB_TOKEN }}",
        )

    def test_a_token_from_another_context_fails(self):
        self.assert_fails(
            self.workflow(env={"GITHUB_TOKEN": "${{ env.MY_TOKEN }}"}),
            "instead of ${{ secrets.GITHUB_TOKEN }}",
        )

    def test_no_jobs_fails(self):
        data = self.workflow(env=self.token())
        data["jobs"] = {}
        self.assert_fails(data, "no jobs mapping")

    def test_on_must_be_a_mapping(self):
        data = self.workflow(env=self.token())
        data["on"] = 42
        self.assert_fails(data, "must be a mapping")

    def test_a_missing_drill_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), drill=False),
            "no step writes the canned",
        )

    def test_a_drill_without_a_guard_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), drill=self.drill(guard=False)),
            "is not gated on inputs.",
        )

    def test_a_drill_gated_on_another_input_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), drill=self.drill(guard="${{ inputs.publish }}")),
            "is not gated on inputs.",
        )

    def test_canned_output_without_a_fail_line_fails(self):
        marker = self.AUDIT["drill"]["marker"]
        log = self.AUDIT["drill"]["log"]
        self.assert_fails(
            self.workflow(
                env=self.token(),
                drill=self.drill(run=f"printf '{marker}' > {log}\nexit 1"),
            ),
            "writes no `FAIL: ` line",
        )

    def test_canned_output_written_elsewhere_fails(self):
        marker = self.AUDIT["drill"]["marker"]
        log = self.AUDIT["drill"]["log"]
        self.assert_fails(
            self.workflow(
                env=self.token(),
                drill=self.drill(run=f"printf 'FAIL: {marker}\n' > other.log\nexit 1"),
            ),
            f"does not write {log}",
        )

    def test_a_drill_the_audit_is_gated_on_fails(self):
        script = self.AUDIT["script"]
        data = self.workflow(env=self.token())
        for step in data["jobs"]["audit"]["steps"]:
            if script in str(step.get("run") or ""):
                step["if"] = "${{ inputs.simulate_failure }}"
        self.assert_fails(data, "is gated on inputs.")

    def test_an_undeclared_drill_input_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), dispatch={"declared": False}),
            "declares no 'simulate_failure' input",
        )

    def test_a_drill_input_of_another_type_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), dispatch={"kind": "string"}),
            "not 'boolean'",
        )

    def test_a_drill_input_defaulting_on_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), dispatch={"default": True}),
            "input defaults to True instead of false",
        )


    def test_a_noop_final_failure_block_fails(self):
        step = self.closer()
        tail = check_workflows.ISSUE_CLOSE_FAILED_TEST + "\n  exit 1\nfi"
        self.assertIn(tail, step["run"])
        step["run"] = step["run"].replace(
            tail, check_workflows.ISSUE_CLOSE_FAILED_TEST + "\n  :\nfi", 1
        )
        problems = self.failures(self.workflow(env=self.token(), closer=step))
        self.assertTrue(
            any("does not record a failed post-close reread" in p for p in problems),
            problems,
        )

    def test_an_early_failure_block_before_drill_cleanup_fails(self):
        step = self.closer()
        tail = check_workflows.ISSUE_CLOSE_FAILED_TEST + "\n  exit 1\nfi"
        cleanup_at = step["run"].index('AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"')
        self.assertIn(tail, step["run"][cleanup_at:])
        step["run"] = (
            step["run"][:cleanup_at] + tail + "\n" + step["run"][cleanup_at:]
        )
        problems = self.failures(self.workflow(env=self.token(), closer=step))
        self.assertTrue(
            any("does not record a failed post-close reread" in p for p in problems),
            problems,
        )

    def test_a_reopen_without_its_status_check_fails(self):
        step = self.closer()
        run = step["run"]
        start = next(
            i
            for i, line in enumerate(run.splitlines())
            if line.strip() == "read_after_close() {"
        )
        end = next(
            i
            for i in range(start, len(run.splitlines()))
            if run.splitlines()[i].strip() == "}"
        )
        lines = run.splitlines()
        indent = lines[start][: len(lines[start]) - len(lines[start].lstrip())]
        old_helper = [
            indent + "read_after_close() {",
            indent + "  for _ in 1 2 3; do",
            indent + '    if read_runs "$1"; then return 0; fi',
            indent + "  done",
            indent + '  gh issue reopen "$1"',
            indent
            + '  gh issue comment "$1" --body "Run $run_url could not read this issue after '
            + 'closing it, so it is open again until the next pass can read it."',
            indent + "  return 1",
            indent + "}",
        ]
        step["run"] = "\n".join(lines[:start] + old_helper + lines[end + 1 :])
        problems = self.failures(self.workflow(env=self.token(), closer=step))
        self.assertTrue(
            any("does not retry the read after closing" in p for p in problems),
            problems,
        )


class PinAuditRule(ScheduledAuditRule, unittest.TestCase):
    """The pin audit's reporter, whose branch chain still sits in the step.

    Nothing here has a second branch for a drill to reach — the reporter prints one wording
    for a failure — so the chain is short and the cases mutate it where it lives.
    """

    def honest_line(self, sentence, indent="      "):
        """The line a drilled branch prints: its sentence, then the wording it reaches."""
        return indent + "opening=$(printf '" + sentence + "\\n\\n%s' \"$opening\")"

    def report_chain(self, claim=None, ask_first=True, drift="inside", shapes=True, honest=None):
        """The reporter's branch chain, with each piece a test can move or drop.

        `ask_first` False leaves out the drill's guard, so the claim is printed without it;
        `drift` "inside" (the shipped shape) puts the drift guard under the claim, "own"
        gives it a branch ahead of the chain and False leaves it out; `shapes` is True for
        both shape branches, False for neither, or a tuple of the ones to keep; and
        `honest` maps an input to the sentence its branch prints instead of the real one.
        """
        spec = self.AUDIT["drill"]
        claim = claim or spec["claim"]
        honest = honest or {}
        drift_spec = self.drift_spec()
        lines = []
        if ask_first:
            lines += [
                'if [ "${{ inputs.' + spec["input"] + " }}\" = 'true'; then",
                "  opening=$(printf 'The run was drilled, so no check was judged')",
                "else",
            ]
        if drift == "own" and drift_spec:
            lines += [
                '  if [ "${{ inputs.' + drift_spec["input"] + " }}\" = 'true'; then",
                "    echo asked",
                "  fi",
            ]
        keys = list(self.shapes_map()) if shapes is True else list(shapes or ())
        for index, key in enumerate(keys):
            shape = self.shape_spec(key)
            lines += [
                f"  {'if' if index == 0 else 'elif'} {shape['branch']}; then",
                "    opening=$(printf 'The audit stopped on run %s' \"$run_url\")",
                '    if [ "${{ inputs.' + shape["input"] + " }}\" = 'true'; then",
                self.honest_line(honest.get(shape["input"], shape["honest"])),
                "    fi",
            ]
        if keys and not ask_first:
            lines.append("  fi")
        if ask_first:
            lines.append("  else")
        lines.append("    opening=$(printf '" + claim + " on run %s' \"$run_url\")")
        if drift == "inside" and drift_spec:
            lines += [
                '    if [ "${{ inputs.' + drift_spec["input"] + " }}\" = 'true'; then",
                self.honest_line(honest.get(drift_spec["input"], drift_spec["honest"])),
                "    fi",
            ]
        if ask_first:
            lines += ["  fi", "fi"]
        return "\n".join(lines)

    def sentence_moved_out(self, shape):
        """A reporter that prints the drill's sentence in the claim branch instead."""
        chain = self.report_chain()
        line = self.honest_line(shape["honest"])
        return chain.replace(line + "\n", "").replace("  else\n", "  else\n" + line + "\n", 1)

    def branch_without_its_input(self, shape):
        """A reporter whose branch prints the sentence on every run that reaches it."""
        guard = '    if [ "${{ inputs.' + shape["input"] + " }}\" = 'true'; then\n"
        line = self.honest_line(shape["honest"]) + "\n"
        chain = self.report_chain()
        return chain.replace(guard + line + "    fi", self.honest_line(shape["honest"], "    "))

    def reporter(self, run=None, guard="failure()", token=None, pipefail=True, drill=None):
        if run is None:
            run = (
                ("set -o pipefail\n" if pipefail else "")
                + LOOKUP
                + "\n"
                + CAP
                + "{ printf '%s\\n' \"$opening\"; } > body.md\n"
                + body_refresh("body.md")
            )
        if self.AUDIT.get("drill") and drill is not False:
            run = (self.report_chain() if drill is None else drill) + "\n" + run
        # The choice goes in only where the step already reads its drill input: a chain a
        # test supplies without one is the "never reads inputs" case, judged elsewhere.
        if drill is None or any(
            f"inputs.{name}" in run for name in self.drill_inputs()
        ):
            run = self.drilled_run(run)
        step = {"name": "Open or refresh the audit issue", "run": run}
        if guard is not None:
            step["if"] = guard
        # Named from the context, because a failed checkout leaves no `origin` for `gh`.
        step["env"] = {"GH_REPO": "${{ github.repository }}"}
        if token is not False:
            step["env"]["GH_TOKEN"] = token or "${{ secrets.GITHUB_TOKEN }}"
        return step

    def test_a_reporter_that_ignores_the_drill_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(),
                reporter=self.reporter(drill=self.report_chain(ask_first=False)),
            ),
            "never reads inputs.",
        )

    def test_a_reporter_that_claims_a_failure_before_the_drill_fails(self):
        input_name = self.AUDIT["drill"]["input"]
        run = (
            "set -o pipefail\n"
            + self.report_chain(ask_first=False)
            + "\n"
            + 'if [ "${{ inputs.' + input_name + " }}\" = 'true'; then echo drilled; fi\n"
            + LOOKUP
            + "\n"
            + CAP
            + "{ printf '%s\\n' \"$opening\"; } > body.md\n"
            + body_refresh("body.md")
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "only after the claim it prints for a real failure",
        )

    def test_a_reporter_that_drops_the_failure_wording_fails(self):
        # The wording the ordering is judged against has to be there: a reworded sentence
        # would otherwise leave the comparison with nothing to find, and pass.
        self.assert_fails(
            self.workflow(
                env=self.token(),
                reporter=self.reporter(drill=self.report_chain(claim="A different sentence")),
            ),
            "no longer prints",
        )

    def test_a_reporter_that_keeps_the_wording_after_the_drill_passes(self):
        self.assertEqual(self.failures(self.workflow(env=self.token())), [])

    def test_a_reporter_that_posts_a_body_file_nothing_writes_fails(self):
        # The issue commands read the body from a file this step writes, so a name that no
        # redirection writes leaves the failure with no issue at all.
        run = self.reporter()["run"].replace("> body.md", "> elsewhere.md")
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "posts body.md with --body-file but never writes it",
        )

    def test_a_reporter_that_writes_the_body_after_the_post_fails(self):
        # `gh` reads the file when the command runs, so a redirection below the post hands
        # it a name that is not there yet: the write is in the step and the issue is still
        # never filed, which is the same silence one line further down.
        run = (
            self.reporter()["run"].replace(
                "{ printf '%s\\n' \"$opening\"; } > body.md", ""
            )
            + "\n{ printf '%s\\n' \"$opening\"; } > body.md"
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "only after `gh` reads it with --body-file",
        )

    def test_a_report_without_the_issue_cap_fails(self):
        # GitHub refuses a body past 65,536 characters with a 422 and files nothing, and the
        # log quoted here is the one input whose size nobody controls: a single line can
        # hold a whole HTTP response. The cap is pinned as the three lines it is.
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_CAP not in line
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            f"does not cap what it quotes through {check_workflows.ISSUE_CAP}",
        )

    def test_a_cap_that_drops_its_tree_check_fails(self):
        # A failed checkout leaves no cap script, and the step that reports that failure
        # must still file a body, so reading it only when the tree has it is part of the
        # form the rule pins.
        run = self.reporter()["run"].replace(
            "if [ -f " + check_workflows.ISSUE_CAP + " ]; then\n", "", 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            f"does not cap what it quotes through {check_workflows.ISSUE_CAP}",
        )

    def test_a_lookup_that_trusts_the_title_alone_fails(self):
        # The pinned lookup takes the author as well as the title, so an issue a participant
        # filed under the audit's own title is neither commented on nor closed as the
        # audit's. A step that reads the title alone does not carry the line the rule judged.
        run = self.reporter()["run"].replace(
            " and " + check_workflows.ISSUE_AUTHOR, "", 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_lookup_that_accepts_any_login_holding_the_name_fails(self):
        # `test("github-actions")` accepts `example-github-actions`, a login a participant
        # can register. An issue under the audit's title filed by that account would take
        # the report, and a pass would close it as the audit's. The pinned line names the
        # three logins the app renders as, and nothing else.
        run = self.reporter()["run"].replace(
            check_workflows.ISSUE_AUTHOR,
            '(.author.login // \\"\\" | test(\\"github-actions\\"))',
            1,
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def test_a_diagnostic_that_reads_a_failed_listing_as_empty_fails(self):
        # A refused listing prints nothing, and a line that reads that silence as "no open
        # issue" names the wrong cause. The pinned line tests the read and prints a sentence
        # of its own for it, so a line without that sentence is not the line the rule judged.
        line = MISS.replace(
            "the issue listing failed, so this step cannot explain the miss",
            "no open issue has the title the lookup searched for",
        )
        run = self.reporter()["run"].replace(MISS, line, 1)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )


class ReporterReconcileRule(unittest.TestCase):
    """Every failure reporter reconciles an issue a pass closed while it wrote."""

    PATTERN = "check-workflows.py imports PyYAML inside main()"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self, audit):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / (
            ".github/workflows/" + audit["workflow"]
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def reporter(self, data):
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "gh issue create" in str(step.get("run") or "")
            and "failure" in str(step.get("if") or "")
            and "reconcile_issue() {" in str(step.get("run") or "")
        )

    def failures(self, audit, data):
        quiet(
            check_workflows.check_scheduled_audit,
            f".github/workflows/{audit['workflow']}",
            data,
            audit,
        )
        return check_workflows.problems

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_each_reporter_calls_reconcile_after_its_writes(self):
        for audit in check_workflows.SCHEDULED_AUDITS:
            with self.subTest(audit=audit["workflow"]):
                check_workflows.problems.clear()
                data = self.shipped(audit)
                step = self.reporter(data)
                step["run"] = "\n".join(
                    line
                    for line in step["run"].splitlines()
                    if line.strip() != check_workflows.ISSUE_RECONCILE_CALL
                )
                problems = self.failures(audit, data)
                self.assertTrue(
                    any(
                        "writes a failure report without calling reconcile_issue after "
                        "it" in problem
                        for problem in problems
                    ),
                    problems,
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_each_reporter_defines_the_reconcile_helper(self):
        for audit in check_workflows.SCHEDULED_AUDITS:
            with self.subTest(audit=audit["workflow"]):
                check_workflows.problems.clear()
                data = self.shipped(audit)
                step = self.reporter(data)
                step["run"] = step["run"].replace(
                    "reconcile_issue() {", "reconcile_old() {", 1
                )
                problems = self.failures(audit, data)
                self.assertTrue(
                    any(
                        "does not define reconcile_issue" in problem
                        for problem in problems
                    ),
                    problems,
                )


@unittest.skipUnless(
    HAVE_YAML and shutil.which("bash"),
    "running the reporter reconcile helper offline needs PyYAML and Bash",
)
class ReporterReconcileBehavior(unittest.TestCase):
    """Run the shipped reporter reconcile helper with a stub `gh`."""

    @classmethod
    def setUpClass(cls):
        import yaml

        path = TOOL.parent.parent / ".github/workflows/key-drift-audit.yml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        script = next(
            step["run"]
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "reconcile_issue() {" in str(step.get("run") or "")
            and "gh issue create" in str(step.get("run") or "")
        )
        span = check_workflows.lines_span(
            script, check_workflows.ISSUE_RECONCILE_LINES
        )
        if span is None:
            raise AssertionError("shipped reporter has no pinned reconcile helper")
        cls.helper = script[span[0] : span[1]].replace(
            "${{ github.repository }}", "example/repo"
        )

    @staticmethod
    def report(run_id):
        return (
            "<!-- failure-report: "
            f"https://github.com/example/repo/actions/runs/{run_id} -->"
        )

    @staticmethod
    def resolution(run_id):
        return (
            "<!-- resolution: "
            f"https://github.com/example/repo/actions/runs/{run_id} -->"
        )

    @staticmethod
    def timed_report(run_id, attempt, at):
        return (
            "<!-- failure-report: "
            f"https://github.com/example/repo/actions/runs/{run_id} "
            f"attempt={attempt} at={at} -->"
        )

    @staticmethod
    def timed_resolution(run_id, attempt, at):
        return (
            "<!-- resolution: "
            f"https://github.com/example/repo/actions/runs/{run_id} "
            f"attempt={attempt} at={at} -->"
        )

    def run_reconcile(
        self,
        comments,
        state="CLOSED",
        fail_after_close=None,
        fail_at=None,
        fail_comment=False,
        run_id=100,
        run_attempt=1,
        observed_at=0,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            comments_dir = root / "comments"
            comments_dir.mkdir()
            for index, bodies in enumerate(comments, 1):
                (comments_dir / f"{index}.txt").write_text(
                    "\n".join(bodies) + ("\n" if bodies else ""),
                    encoding="utf-8",
                )
            if comments:
                (comments_dir / "last.txt").write_text(
                    "\n".join(comments[-1])
                    + ("\n" if comments[-1] else ""),
                    encoding="utf-8",
                )
            body = root / "body.txt"
            body.write_text("", encoding="utf-8")
            log = root / "gh.log"
            log.write_text("", encoding="utf-8")
            counter = root / "counter"
            stub = r"""
gh() {
    case "$1 $2" in
        'issue view')
            if [ "$5" = state ]; then printf '%s\n' "$ISSUE_STATE"; else cat "$BODY_FILE"; fi ;;
        'api --paginate')
            count=0
            [ -f "$COUNTER" ] && count=$(cat "$COUNTER")
            count=$((count + 1))
            printf '%s' "$count" > "$COUNTER"
            if [ -n "${FAIL_AT:-}" ] && [ "$count" -eq "$FAIL_AT" ]; then return 9; fi
            if [ -n "${FAIL_AFTER_CLOSE:-}" ] && [ "$count" -ge "$FAIL_AFTER_CLOSE" ]; then return 9; fi
            file="$COMMENTS_DIR/$count.txt"
            [ -f "$file" ] || file="$COMMENTS_DIR/last.txt"
            cat "$file" ;;
        'issue reopen')
            printf 'reopen: %s\n' "$3" >> "$LOG" ;;
        'issue comment')
            if [ -n "${FAIL_COMMENT:-}" ]; then return 1; fi
            printf 'comment: %s\n' "$5" >> "$LOG" ;;
        'issue close')
            printf 'close: %s\n' "$3" >> "$LOG" ;;
        *) printf 'unexpected gh call: %s\n' "$*" >&2; return 8 ;;
    esac
}
"""
            script = root / "step.sh"
            script.write_text(
                "set -o errexit\n"
                "set -o pipefail\n"
                f"run_id={run_id}\n"
                f"run_attempt={run_attempt}\n"
                f"observed_at={observed_at}\n"
                f'run_url="https://github.com/example/repo/actions/runs/{run_id}"\n'
                + stub
                + self.helper
                + "\nreconcile_issue 42\n",
                encoding="utf-8",
            )
            env = {
                "PATH": os.environ.get("PATH", os.defpath),
                "LC_ALL": "C",
                "ISSUE_STATE": state,
                "BODY_FILE": str(body),
                "COMMENTS_DIR": str(comments_dir),
                "COUNTER": str(counter),
                "LOG": str(log),
                "FAIL_AFTER_CLOSE": "" if fail_after_close is None else str(fail_after_close),
                "FAIL_AT": "" if fail_at is None else str(fail_at),
                "FAIL_COMMENT": "1" if fail_comment else "",
            }
            bash = shutil.which("bash")
            if bash is None:
                raise unittest.SkipTest("bash is not installed")
            # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
            result = subprocess.run(
                [bash, "--noprofile", "--norc", "step.sh"],
                cwd=directory,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding="utf-8",
                timeout=5,
            )
            return result, log.read_text(encoding="utf-8")

    def test_a_newer_failure_on_a_closed_issue_keeps_it_open(self):
        comments = [
            [self.report("100"), self.resolution("200"), self.report("300")],
            [self.report("100"), self.resolution("200"), self.report("300")],
        ]
        result, log = self.run_reconcile(comments)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log, "reopen: 42\n")

    def test_a_closed_issue_resolved_after_this_run_stays_closed(self):
        result, log = self.run_reconcile(
            [[self.report("100"), self.resolution("200")]]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log, "")

    def test_a_failure_after_the_reopen_close_reread_reopens_the_issue(self):
        comments = [
            [self.report("100")],
            [self.report("100"), self.resolution("200")],
            [self.report("100"), self.resolution("200"), self.report("300")],
        ]
        result, log = self.run_reconcile(comments)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            log,
            "reopen: 42\nclose: 42\nreopen: 42\n"
            "comment: Run 300 reported on this issue while this pass was closing it, "
            "so it is open again.\n",
        )

    def test_a_failed_read_after_the_reopen_close_reopens_the_issue(self):
        comments = [
            [self.report("100")],
            [self.report("100"), self.resolution("200")],
        ]
        result, log = self.run_reconcile(comments, fail_after_close=3)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(
            log,
            "reopen: 42\nclose: 42\nreopen: 42\n"
            "comment: Run https://github.com/example/repo/actions/runs/100 could not "
            "read this issue after closing it, so it is open again until the next pass "
            "can read it.\n",
        )

    def test_a_rejected_comment_still_leaves_the_issue_open(self):
        comments = [
            [self.report("100")],
            [self.report("100"), self.resolution("200")],
            [self.report("100"), self.resolution("200"), self.report("300")],
        ]
        result, log = self.run_reconcile(comments, fail_comment=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(log, "reopen: 42\nclose: 42\nreopen: 42\n")
        self.assertNotIn("comment: ", log)

    def test_a_resolution_observed_before_this_run_does_not_keep_it_closed(self):
        # The marker time decides before the run id: a delayed resolution from run 200
        # observed before this run's observation cannot keep the issue closed for run 100.
        comments = [
            [self.timed_resolution("200", 1, 400)],
            [self.timed_resolution("200", 1, 400)],
        ]
        result, log = self.run_reconcile(
            comments, run_id=100, run_attempt=1, observed_at=500
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log, "reopen: 42\n")

    def test_a_later_attempt_of_the_same_run_keeps_it_closed(self):
        comments = [
            [self.timed_resolution("100", 2, 500)],
            [self.timed_resolution("100", 2, 500)],
        ]
        result, log = self.run_reconcile(
            comments, run_id=100, run_attempt=1, observed_at=500
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log, "")

    def test_a_transient_reread_failure_does_not_reopen_again(self):
        comments = [
            [self.report("100")],
            [self.report("100"), self.resolution("200")],
            [self.report("100"), self.resolution("200"), self.report("300")],
            [self.report("100"), self.resolution("200")],
        ]
        result, log = self.run_reconcile(comments, fail_at=3)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(log, "reopen: 42\nclose: 42\n")


@unittest.skipUnless(
    shutil.which("bash"),
    "running the observation-time helper offline needs Bash",
)
class ObservedAtClockRule(unittest.TestCase):
    """The marker time comes from GitHub's response header, not the runner's clock."""

    DATE = "Fri, 19 Dec 2026 12:34:56 GMT"
    EPOCH = calendar.timegm((2026, 12, 19, 12, 34, 56, 0, 0, 0))

    def run_shell(self, body):
        with tempfile.TemporaryDirectory() as directory:
            script = pathlib.Path(directory) / "step.sh"
            script.write_text(body, encoding="utf-8")
            env = {
                "PATH": os.environ.get("PATH", os.defpath),
                "LC_ALL": "C",
                "FAKE_DATE": self.DATE,
            }
            bash = shutil.which("bash")
            # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
            return subprocess.run(
                [bash, "--noprofile", "--norc", "-eo", "pipefail", "step.sh"],
                cwd=directory,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding="utf-8",
                timeout=5,
            )

    def gh_stub(self, header="Date"):
        return (
            "gh() {\n"
            '  [ "$1 $2 $3" = "api --include rate_limit" ] || {\n'
            '    printf \'unexpected gh call: %s\\n\' "$*" >&2\n'
            "    return 8\n"
            "  }\n"
            f"  printf 'HTTP/2.0 200 OK\\r\\n{header}: %s\\r\\n\\r\\n{{}}' \"$FAKE_DATE\"\n"
            "}\n"
        )

    def test_the_response_date_header_sets_the_observation_time(self):
        for header in ("Date", "date"):
            with self.subTest(header=header):
                body = (
                    "set -o errexit\n"
                    + self.gh_stub(header)
                    + "unset OBSERVED_AT\n"
                    + check_workflows.ISSUE_OBSERVED_AT
                    + "\nprintf '%s\\n' \"$observed_at\"\n"
                )
                result = self.run_shell(body)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f"{self.EPOCH}\n")

    def test_a_set_observation_time_is_kept_without_calling_the_api(self):
        body = (
            "set -o errexit\n"
            "gh() { printf 'gh must not be called\\n' >&2; return 8; }\n"
            "OBSERVED_AT=123\n"
            + check_workflows.ISSUE_OBSERVED_AT
            + "\nprintf '%s\\n' \"$observed_at\"\n"
        )
        result = self.run_shell(body)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "123\n")

    def test_the_audit_step_records_server_time_in_the_env_file(self):
        with tempfile.TemporaryDirectory() as directory:
            env_file = pathlib.Path(directory) / "github-env"
            body = (
                "set -o errexit\n"
                + self.gh_stub()
                + "unset OBSERVED_AT\n"
                + "\n".join(check_workflows.AUDIT_OBSERVED_AT).replace(
                    "$GITHUB_ENV", str(env_file)
                )
                + "\n"
            )
            result = self.run_shell(body)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                env_file.read_text(encoding="utf-8"),
                f"OBSERVED_AT={self.EPOCH}\n",
            )

    def test_a_response_without_a_date_header_fails(self):
        body = (
            "set -o errexit\n"
            "gh() { printf 'HTTP/2.0 200 OK\\r\\n\\r\\n{}'; }\n"
            "unset OBSERVED_AT\n"
            + check_workflows.ISSUE_OBSERVED_AT
            + "\nprintf '%s\\n' \"$observed_at\"\n"
        )
        result = self.run_shell(body)
        self.assertNotEqual(result.returncode, 0)


class IssueLookupBotAuthorTest(unittest.TestCase):
    """The lookup accepts the Actions bot login `gh issue list` returns.

    `gh issue list --json author` returns the GraphQL login `app/github-actions`, while
    REST uses `github-actions[bot]`. Matching only the REST form made every scheduled run
    miss the open issue and file a new copy.
    """

    def test_the_lookup_accepts_both_actions_bot_logins(self):
        self.assertIn("github-actions[bot]", check_workflows.ISSUE_LOOKUP)
        self.assertIn("app/github-actions", check_workflows.ISSUE_LOOKUP)
        self.assertIn(" or ", check_workflows.ISSUE_LOOKUP)


class KeyAuditNewestReportRule(unittest.TestCase):
    """A passing run must not close an issue a newer run has written on.

    An older run can finish after a newer one has reported a failure, and a close there
    takes that report away. The key audit's closer reads the newest run the issue's body
    and comments name, and closes only when that run is not newer than itself: the read and
    the guard it feeds are pinned as `ISSUE_LAST_RUN` and `ISSUE_NEWER_REPORT`, and the
    entry declares them with `newest`.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[4]
    ISSUE = "Workflow key audit: a key the schema reads is missing from the rule"
    DRILL = "Audit drill: nothing was judged"

    def setUp(self):
        check_workflows.problems.clear()

    def problems_for(self, closer):
        """The rule's messages for a key audit whose closer holds `closer`.

        Only the closer is under test here, so the rest of the workflow is the shape the
        rule needs to reach it rather than a second copy of the shipped reporter.
        """
        reporter = {
            "name": "Open or refresh the audit issue",
            "if": "failure()",
            "env": {
                "GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}",
                "GH_REPO": "${{ github.repository }}",
            },
            "run": "set -o pipefail\n"
            'if [ "${{ inputs.simulate_failure }}" = \'true\' ]; then\n'
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "fi\n"
            + LOOKUP
            + "\n"
            + MISS
            + '\nif [ -n "$number" ]; then\n'
            '  gh issue comment "$number" --body-file key-audit-issue.md\n'
            "else\n"
            '  gh issue create --title "$AUDIT_ISSUE" --body-file key-audit-issue.md\n'
            "fi",
        }
        audit = {
            "name": "Audit the key sets against the schema",
            "run": audit_run(self.AUDIT["script"]),
            "env": {"GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"},
        }
        drill = {
            "name": "Simulate a failed audit",
            "if": "${{ inputs.simulate_failure }}",
            "run": "printf 'FAIL: canned key-audit drill\\n' > key-audit.log\nexit 1",
        }
        data = {
            "on": {
                "schedule": [{"cron": "19 5 * * *"}],
                "workflow_dispatch": {
                    "inputs": {
                        "simulate_failure": {"type": "boolean", "default": False}
                    }
                },
                "push": {"branches": ["main"]},
            },
            "jobs": {
                "audit": {
                    "runs-on": "ubuntu-latest",
                    "timeout-minutes": 15,
                    "env": {"AUDIT_ISSUE": self.ISSUE, "AUDIT_DRILL_ISSUE": self.DRILL},
                    "steps": [drill, audit, reporter, closer],
                }
            },
        }
        quiet(
            check_workflows.check_scheduled_audit,
            f".github/workflows/{self.AUDIT['workflow']}",
            data,
            self.AUDIT,
        )
        return check_workflows.problems

    def closer(self, run):
        return {
            "name": "Close the audit issue when the audit passes",
            "if": "success()",
            "env": {"GH_TOKEN": "${{ secrets.GITHUB_TOKEN }}"},
            "run": "set -o pipefail\n" + run,
        }

    def close(self, read=True, guard=True, call=True):
        """A closer that reads the newest run and compares it, as far as the flags say."""
        run = ""
        if read:
            run += read_runs_helper()
            run += check_workflows.ISSUE_CLOSE_FAILED_INIT + "\n"
        run += LOOKUP + '\nif [ -n "$number" ]; then\n'
        if call:
            run += "  " + check_workflows.ISSUE_READ_RUNS + "\n"
        if guard:
            run += (
                check_workflows.ISSUE_RUN_ID
                + "\n"
                + check_workflows.ISSUE_NEWER_REPORT
                + "\n    printf 'stays open\\n'\n  else\n"
                '    gh issue close "$number" --comment "$AUDIT_ISSUE"\n'
                "    " + check_workflows.ISSUE_READ_AFTER_CLOSE_CALL + "\n"
                "    " + check_workflows.ISSUE_NEWER_REPORT + "\n"
                '      gh issue reopen "$number"\n    fi\n  fi\nfi\n'
                + check_workflows.ISSUE_CLOSE_FAILED_TEST
                + "\n  exit 1\nfi"
            )
        else:
            run += '  gh issue close "$number" --comment "$AUDIT_ISSUE"\nfi'
        return run

    def test_a_closer_without_its_own_run_id_fails(self):
        # The guard compares against a shell variable, so a closer that lost the assignment
        # tests every report against an empty value and fails open.
        run = self.close().replace(check_workflows.ISSUE_RUN_ID + "\n", "", 1)
        problems = self.problems_for(self.closer(run))
        self.assertTrue(any("no id of its own" in problem for problem in problems), problems)

    def test_a_closer_without_its_observation_time_fails(self):
        run = self.close().replace(check_workflows.ISSUE_OBSERVED_AT + "\n", "", 1)
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any(
                "does not record when it observed what it judged from a GitHub API "
                "response header" in problem
                for problem in problems
            ),
            problems,
        )

    def test_a_closer_without_the_newest_run_read_fails(self):
        problems = self.problems_for(self.closer(self.close(read=False)))
        self.assertTrue(
            any("does not read the newest run" in problem for problem in problems), problems
        )

    def test_a_closer_that_never_calls_the_read_fails(self):
        # The read is a function, and only the call makes the guard read the issue: a
        # closer that keeps the definition and drops the call compares nothing.
        problems = self.problems_for(self.closer(self.close(call=False)))
        self.assertTrue(
            any("without calling the read of the newest run" in p for p in problems),
            problems,
        )

    def test_a_reader_call_before_the_lookup_does_not_count(self):
        # The call must read the issue just found, even if a call already ran.
        call = '  read_runs "$number"\n'
        run = self.close().replace(call, "", 1).replace(LOOKUP, call + LOOKUP, 1)
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any("without calling the read of the newest run" in p for p in problems),
            problems,
        )

    def test_a_closer_that_reads_the_run_and_never_compares_it_fails(self):
        problems = self.problems_for(self.closer(self.close(guard=False)))
        self.assertTrue(
            any(
                "closes the issue without comparing that run with this one" in problem
                for problem in problems
            ),
            problems,
        )

    def unfiltered_comments(self, name="comments"):
        return (
            f"{name}=$(gh api --paginate "
            '"repos/${{ github.repository }}/issues/$1/comments" --jq \'.[].body\')'
        )

    def test_a_closer_that_reads_every_authors_comments_fails(self):
        run = self.close().replace(
            check_workflows.ISSUE_COMMENTS,
            self.unfiltered_comments(),
            1,
        )
        problems = self.problems_for(self.closer(run))
        self.assertTrue(any("accounts other than" in problem for problem in problems), problems)

    def test_a_second_unfiltered_comment_read_after_the_filtered_one_fails(self):
        run = self.close() + "\n" + self.unfiltered_comments() + "\n"
        problems = self.problems_for(self.closer(run))
        self.assertTrue(any("accounts other than" in problem for problem in problems), problems)

    def test_a_commented_filter_does_not_cover_an_unfiltered_read(self):
        run = self.close().replace(
            check_workflows.ISSUE_COMMENTS,
            "# "
            + check_workflows.ISSUE_COMMENTS
            + "\n"
            + self.unfiltered_comments(),
            1,
        )
        problems = self.problems_for(self.closer(run))
        self.assertTrue(any("accounts other than" in problem for problem in problems), problems)

    def test_the_issue_comments_variant_is_held_to_one_filtered_read(self):
        kept = self.close().replace(
            check_workflows.ISSUE_COMMENTS,
            check_workflows.ISSUE_COMMENTS_KEPT,
            1,
        ).replace(
            check_workflows.ISSUE_LAST_RUN,
            check_workflows.ISSUE_LAST_RUN_KEPT,
            1,
        )
        self.assertFalse(
            [
                problem
                for problem in self.problems_for(self.closer(kept))
                if "accounts other than" in problem
            ]
        )
        unfiltered = kept.replace(
            check_workflows.ISSUE_COMMENTS_KEPT,
            self.unfiltered_comments("issue_comments"),
            1,
        )
        problems = self.problems_for(self.closer(unfiltered))
        self.assertTrue(any("accounts other than" in problem for problem in problems), problems)

    def test_a_closer_that_keeps_the_unbounded_read_fails(self):
        old = (
            "reported=$(printf '%s\\n%s\\n' \"$body\" \"$comments\" | grep -o "
            "'actions/runs/[0-9]*' | awk -F/ '{print $NF}' | sort -n | tail -1 || true)"
        )
        run = self.close().replace(check_workflows.ISSUE_LAST_RUN, old, 1)
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any("does not read the newest run" in problem for problem in problems), problems
        )

    def newest_from(self, body, comments):
        def marked(text):
            return "\n".join(
                f"<!-- failure-report: https://github.com/example/repo/{url} -->"
                for url in text.split()
                if url.startswith("actions/runs/")
            )

        script = (
            f"body='{marked(body)}'\ncomments='{marked(comments)}'\n"
            + check_workflows.ISSUE_LAST_RUN
            + '\nprintf "%s" "$reported"\n'
        )
        bash = shutil.which("bash") or "bash"
        # qlty-ignore(bandit:B603): fixed argv; script is pinned read and test ids.
        run = subprocess.run(
            [bash, "-c", script],
            capture_output=True,
            encoding="utf-8",
            text=True,
            check=True,
        )
        return run.stdout

    def test_run_ids_over_eighteen_digits_are_ignored(self):
        self.assertEqual(
            self.newest_from(
                "actions/runs/1240",
                "actions/runs/3300 actions/runs/" + "9" * 24,
            ),
            "3300",
        )
        self.assertEqual(
            self.newest_from(
                "actions/runs/3300",
                "actions/runs/" + "9" * 19,
            ),
            "3300",
        )
        self.assertEqual(
            self.newest_from("", "actions/runs/" + "9" * 18),
            "9" * 18,
        )

    def test_every_audit_declares_the_newest_report(self):
        # The rule judges only an audit whose entry declares `newest`, so an audit added
        # without it would close an issue a newer run had written on and nothing would say
        # so. All five suites are held to the one dict.
        audits = check_workflows.SCHEDULED_AUDITS
        self.assertEqual(
            [audit.get("newest") for audit in audits],
            [check_workflows.NEWEST_RUN] * len(audits),
        )

    def test_an_entry_that_declares_no_newest_fails(self):
        # The rule that holds a closer to the read runs only for an entry that declares
        # `newest`, so the declaration is what decides whether anything is held: an audit
        # added without it would carry no read, no guard, and no failure.
        audit = dict(check_workflows.SCHEDULED_AUDITS[2])
        del audit["newest"]
        quiet(check_workflows.check_newest_declarations, (audit,))
        self.assertTrue(
            any("declares no `newest`" in problem for problem in check_workflows.problems),
            check_workflows.problems,
        )

    def test_a_closer_that_never_reopens_after_closing_fails(self):
        # The read and the close are two calls, and a report can land between them: the step
        # reads again after the close and reopens the issue when a newer id is there.
        run = self.close().replace('      gh issue reopen "$number"\n', "", 1)
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any("reading the newest run again" in problem for problem in problems), problems
        )

    def test_a_closer_with_the_read_and_the_guard_is_not_refused(self):
        problems = self.problems_for(self.closer(self.close()))
        self.assertFalse(
            [
                problem
                for problem in problems
                if "newest run" in problem
                or "comparing that run" in problem
                or "no id of its own" in problem
            ],
            problems,
        )


    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_key_drift_closer_resolves_closed_issues(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows"
        data = yaml.safe_load(
            (path / "key-drift-audit.yml").read_text(encoding="utf-8")
        )
        if True in data:
            data["on"] = data.pop(True)
        quiet(
            check_workflows.check_scheduled_audit,
            ".github/workflows/key-drift-audit.yml",
            data,
            self.AUDIT,
        )
        self.assertEqual(check_workflows.problems, [])
        closer = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if step.get("name") == "Close the audit issue when the audit passes"
        )
        self.assertEqual(
            closer["run"].count(check_workflows.ISSUE_CLOSED_LOOKUP), 2
        )
        closer["run"] = closer["run"].replace(
            check_workflows.ISSUE_CLOSED_LOOKUP + "\n", "", 1
        )
        quiet(
            check_workflows.check_scheduled_audit,
            ".github/workflows/key-drift-audit.yml",
            data,
            self.AUDIT,
        )
        self.assertTrue(
            any("line(s) naming it" in p for p in check_workflows.problems),
            check_workflows.problems,
        )


class MainHealthNewestReportRule(unittest.TestCase):
    """Every main-health step that closes an issue must read the newest report first.

    main-health files and closes four issues, in four steps, and each can run while a newer
    run has already written on its issue: a close in any of them takes that report away.
    The rule held only the pass closer to the read and the guard, so the other three were
    covered by nothing in this file even though the workflow carried them. Each step is now
    dropped one of the three pinned lines in turn, and the rule must name that step.

    The pass closer reads the issue under `body` and `comments`, the three other steps under
    `issue_body` and `issue_comments`, because each composes a body of its own in `$body`.
    The rule takes one of those two reads and never neither.
    """

    LABEL = ".github/workflows/main-health-audit.yml"
    STEPS = (
        "Close the audit issue when the audit passes",
        "File one issue for a non-required check past its deadline",
        "File one issue for a head with no Actions run",
        "File or close the dispatcher issue",
    )
    PATTERN = "check-workflows.py imports PyYAML inside main()"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        """The audit as GitHub reads it, with the `on:` key spelled the way YAML 1.1
        does."""
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:  # PyYAML resolves the bare key `on` as the boolean True.
            data["on"] = data.pop(True)
        return data

    def failures(self, data):
        quiet(
            check_workflows.check_scheduled_audit,
            self.LABEL,
            data,
            check_workflows.SCHEDULED_AUDITS[2],
        )
        return check_workflows.problems

    def closing_steps(self, data):
        """Every step whose script can close an issue, in the order the job runs them."""
        return [
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if check_workflows.ISSUE_CLOSE in str(step.get("run") or "")
        ]

    def step(self, data, name):
        return next(
            step for step in self.closing_steps(data) if step.get("name") == name
        )

    def without(self, step, forms):
        """`step` with every line carrying one of `forms` removed."""
        step["run"] = "\n".join(
            line
            for line in step["run"].splitlines()
            if not any(form in line for form in forms)
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_the_shipped_workflow_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_stops_reopening_the_issue_fails(self):
        # The read and the close are two calls, and a report can land between them: every
        # close is followed by the read again and the reopen when a newer id is there.
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                self.without(step, [check_workflows.ISSUE_REOPEN])
                self.assertIn(
                    f"the step {name!r} closes an issue without reading the newest run "
                    "again after the close",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_the_workflow_has_four_steps_that_close_an_issue(self):
        self.assertEqual(
            [step.get("name") for step in self.closing_steps(self.shipped())],
            list(self.STEPS),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_each_closing_step_carries_one_of_the_two_reads(self):
        # The read is one of the two pinned lines: the closer's, or the one the three steps
        # that compose a body of their own use. A step with neither is named below.
        for name in self.STEPS:
            with self.subTest(step=name):
                run = self.step(self.shipped(), name)["run"]
                self.assertEqual(
                    len(
                        [
                            form
                            for form in check_workflows.ISSUE_LAST_RUN_FORMS
                            if form in run
                        ]
                    ),
                    1,
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_stops_recording_the_server_clock_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                self.assertIn(check_workflows.ISSUE_OBSERVED_AT, step["run"])
                self.without(step, [check_workflows.ISSUE_OBSERVED_AT])
                self.assertIn(
                    f"the step {name!r} does not record when it observed what it judged "
                    "from a GitHub API response header",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_stops_reading_the_newest_report_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                self.without(
                    step,
                    [
                        form
                        for form in check_workflows.ISSUE_LAST_RUN_FORMS
                        if form in step["run"]
                    ],
                )
                self.assertIn(
                    f"the step {name!r} does not read the newest run",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_drops_only_the_second_call_fails(self):
        # This step looks up the pull-request issue, then the drill's, and reads each
        # one's runs before comparing: the same `$number` and `$reported` carry both. A
        # rule that matched the first call would pass a step that lost the second, and
        # that comparison would then read the number the real issue's read left behind.
        name = "File one issue for a head with no Actions run"
        data = self.shipped()
        step = self.step(data, name)
        lines = step["run"].splitlines()
        drill = next(
            index
            for index, line in enumerate(lines)
            if line.strip() == 'PR_RUNS_ISSUE="$PR_RUNS_DRILL_ISSUE"'
        )
        victim = next(
            index
            for index, line in enumerate(lines)
            if index > drill and check_workflows.ISSUE_READ_RUNS in line
        )
        del lines[victim]
        step["run"] = "\n".join(lines)
        self.assertIn(
            f"the step {name!r} closes the issue without calling the read of the newest "
            "run",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_without_an_id_of_its_own_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                self.without(self.step(data, name), [check_workflows.ISSUE_RUN_ID])
                self.assertIn(
                    f"the step {name!r} compares the newest report with no id of its own",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_reads_every_run_url_fails(self):
        # A passing run's close comment names its run URL too, and is not a failure
        # report: the read keeps only text inside the failure-report marker.
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                marker = "/" + check_workflows.ISSUE_REPORT_MARKER + "/"
                self.assertIn(marker, step["run"])
                step["run"] = step["run"].replace(marker, "")
                self.assertIn(
                    "only the failure-report marker",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_closes_without_comparing_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                self.without(self.step(data, name), [check_workflows.ISSUE_NEWER_REPORT])
                self.assertIn(
                    f"the step {name!r} closes the issue without comparing that run",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_ignores_successful_resolutions_fails(self):
        data = self.shipped()
        step = self.step(data, self.STEPS[0])
        reported_only = check_workflows.ISSUE_LAST_RUN.split(
            check_workflows.ISSUE_LAST_RUN_SPLIT, 1
        )[0]
        step["run"] = step["run"].replace(check_workflows.ISSUE_LAST_RUN, reported_only)
        self.assertIn(
            "without also reading successful resolutions",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_reads_participant_comments_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                self.assertIn(check_workflows.ISSUE_APP_COMMENT_FILTER, step["run"])
                step["run"] = step["run"].replace(
                    check_workflows.ISSUE_APP_COMMENT_FILTER, ". [].body"
                )
                self.assertIn(
                    f"the step {name!r} reads comments from every participant",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_reads_comments_without_paging_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                self.assertIn("--paginate", step["run"])
                step["run"] = step["run"].replace("--paginate ", "")
                self.assertIn(
                    f"the step {name!r} reads the issue's comments with a call that "
                    "does not page them",
                    "\n".join(self.failures(data)),
                )


@unittest.skipUnless(
    HAVE_YAML and shutil.which("bash") and shutil.which("jq"),
    "running issue steps offline needs PyYAML, Bash and jq",
)
class VerifyReleaseIssueBehavior(unittest.TestCase):
    """Run the shipped issue steps with synthetic GitHub responses and real jq."""

    APP_LOGINS = ("github-actions[bot]", "app/github-actions", "github-actions")
    TAG = 'v2.0"preview\\build##[warning]'
    RUN_ID = "100"
    ATTEMPT = "1"
    GH = r"""
gh() {
    case "$1 $2" in
        'release download') return 0 ;;
        'api --paginate')
            case "$3" in
                repos/*/issues\?state=*)
                    state=${3#*state=}
                    state=${state%%&*}
                    if [ -f listed ]; then
                        [ "$FAIL_READ" != diagnostic ] || return 9
                    else
                        touch listed
                        [ "$FAIL_READ" != lookup ] || return 9
                    fi
                    pages=${ISSUE_PAGES:-}
                    issues=${ISSUES}
                    if [ "$state" = closed ]; then
                        pages=${CLOSED_ISSUE_PAGES:-}
                        issues=${CLOSED_ISSUES:-$ISSUES}
                    fi
                    if [ -n "$pages" ]; then
                        while IFS= read -r page; do
                            [ -n "$page" ] || continue
                            jq -cr "${@: -1}" <<< "$page" || return $?
                        done <<< "$pages"
                    else
                        jq -cr "${@: -1}" <<< "$issues" || return $?
                    fi
                    ;;
                repos/example/repo/issues/*/comments)
                    if [ -n "${COMMENT_MAP:-}" ]; then
                        issue_number=${3#repos/example/repo/issues/}
                        issue_number=${issue_number%/comments}
                        comments=$(jq -r --arg n "$issue_number" '.[$n] // empty' <<< "$COMMENT_MAP")
                        [ -n "$comments" ] || comments='[]'
                    else
                        [ "$3" = repos/example/repo/issues/42/comments ] || return 8
                        comments=$COMMENT_PAGES
                    fi
                    if [ -n "${REREAD_COMMENT_PAGES:-}" ]; then
                        if [ -f reread-comments ]; then
                            comments=$REREAD_COMMENT_PAGES
                        else
                            touch reread-comments
                        fi
                    fi
                    [ "$FAIL_READ" != comments ] || return 9
                    jq -cr "${@: -1}" <<< "$comments"
                    ;;
                *) printf 'unexpected gh api path: %s\n' "$3" >&2; return 8 ;;
            esac
            ;;
        'issue view')
            if [ -n "${ISSUE_MAP:-}" ]; then
                issue=$(jq -cr --arg n "$3" '.[$n]' <<< "$ISSUE_MAP")
                [ -n "$issue" ] || return 8
            else
                [ "$3" = 42 ] || return 8
                issue=$ISSUE
            fi
            if [ -f "${CAPTURE_DIR:-}/fail-next-view" ]; then
                rm -f "$CAPTURE_DIR/fail-next-view"
                return 9
            fi
            [ "$FAIL_READ" != body ] || return 9
            jq -cr "${@: -1}" <<< "$issue"
            ;;
        'issue close')
            printf '%s: %s\n' "$2" "$3"
            if [ -n "${CAPTURE_DIR:-}" ] && [ "$4" = "--comment" ]; then
                printf '%s' "$5" > "$CAPTURE_DIR/close-comment.txt"
            fi
            if [ -n "${LATE_COMMENT_PAGES:-}" ]; then
                COMMENT_PAGES=$LATE_COMMENT_PAGES
            fi
            if [ "${FAIL_AFTER_CLOSE:-}" = once ]; then
                touch "$CAPTURE_DIR/fail-next-view"
            elif [ -n "${FAIL_AFTER_CLOSE:-}" ]; then
                FAIL_READ=$FAIL_AFTER_CLOSE
            fi
            ;;
        'issue comment'|'issue create'|'issue reopen')
            printf '%s: %s\n' "$2" "$3"
            if [ "$2" = create ]; then
                printf 'title: %s\n' "$4"
                if [ -n "${CAPTURE_DIR:-}" ] && [ "$5" = "--body-file" ]; then
                    cp "$6" "$CAPTURE_DIR/create-body.txt"
                fi
            fi
            if [ "$2" = reopen ] && [ -n "${LATE_COMMENT_PAGES:-}" ]; then
                COMMENT_PAGES=$LATE_COMMENT_PAGES
            fi
            if [ -n "${CAPTURE_DIR:-}" ] && [ "$2" = comment ] && [ "$4" = "--body" ]; then
                printf '%s' "$5" > "$CAPTURE_DIR/comment-body.txt"
            fi
            if [ -n "${CAPTURE_DIR:-}" ] && [ "$2" = comment ] && [ "$4" = "--body-file" ]; then
                cp "$5" "$CAPTURE_DIR/comment-body.txt"
            fi
            ;;
        *) printf 'unexpected gh call: %s\n' "$*" >&2; return 8 ;;
    esac
}
"""

    @classmethod
    def setUpClass(cls):
        import yaml

        path = TOOL.parent.parent / ".github/workflows/verify-release.yml"
        jobs = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
        report = jobs["report"]
        cls.title = report["env"]["AUDIT_ISSUE"].replace(
            "${{ github.event.release.tag_name || inputs.tag }}", cls.TAG
        )
        cls.steps = {
            step["name"]: step["run"]
            for job in (report, jobs["reconcile"])
            for step in job["steps"]
            if "run" in step
        }

    def issue(self, number=42, login="app/github-actions", title=None, pull_request=False):
        item = {
            "number": number,
            "title": self.title if title is None else title,
            "user": {"login": login} if login is not None else None,
        }
        if pull_request:
            item["pull_request"] = {"url": f"https://api.github.com/repos/example/repo/pulls/{number}"}
        return item

    def execute(
        self,
        action,
        *,
        issues=None,
        body="",
        pages=(),
        late_pages=(),
        fail_read="",
        fail_after_close="",
        closed_issues=None,
        issue_pages=None,
        closed_issue_pages=None,
        state=None,
        run_id=None,
        attempt=None,
        verify_started_at="",
        windows_started_at="",
        verify_observed_at="",
        windows_observed_at="",
        issue_map=None,
        comment_map=None,
        reread_pages=(),
        simulate_failure="false",
    ):
        name = {
            "report": "File the failure against the tag",
            "record": "Record the passing verification against the tag",
            "reconcile": "Reconcile the issue state with the recorded runs",
        }[action]
        expressions = {
            "github.run_id": self.RUN_ID if run_id is None else run_id,
            "github.run_attempt": self.ATTEMPT if attempt is None else attempt,
            "github.server_url": "https://github.com",
            "github.repository": "example/repo",
            "inputs.simulate_failure": simulate_failure,
            "needs.verify.result": "failure",
            "needs.verify-windows.result": "success",
        }
        script = re.sub(
            r"\$\{\{\s*(.*?)\s*\}\}",
            lambda match: expressions[match[1]],
            self.steps[name],
        )
        if state is None:
            state = "CLOSED" if closed_issues and not issues else "OPEN"
        env = {
            "PATH": os.environ.get("PATH", os.defpath),
            "LC_ALL": "C",
            "GH_REPO": "example/repo",
            "RELEASE_TAG": self.TAG,
            "AUDIT_ISSUE": self.title,
            "ISSUES": json.dumps([self.issue()] if issues is None else issues),
            "ISSUE_PAGES": self.issue_pages(issue_pages),
            "ISSUE": json.dumps({"body": body, "state": state}),
            "COMMENT_PAGES": self.comment_pages(pages),
            "LATE_COMMENT_PAGES": self.comment_pages(late_pages),
            "FAIL_READ": fail_read,
            "FAIL_AFTER_CLOSE": fail_after_close,
            "CLOSED_ISSUES": (
                "" if closed_issues is None else json.dumps(closed_issues)
            ),
            "CLOSED_ISSUE_PAGES": self.issue_pages(closed_issue_pages),
            "ISSUE_MAP": "" if issue_map is None else json.dumps(issue_map),
            "COMMENT_MAP": "" if comment_map is None else json.dumps(comment_map),
            "REREAD_COMMENT_PAGES": self.comment_pages(reread_pages),
            "VERIFY_STARTED_AT": verify_started_at,
            "WINDOWS_STARTED_AT": windows_started_at,
            "VERIFY_OBSERVED_AT": verify_observed_at,
            "WINDOWS_OBSERVED_AT": windows_observed_at,
        }
        with tempfile.TemporaryDirectory() as directory:
            env["CAPTURE_DIR"] = directory
            # The script holds an em dash, and Python cannot encode a non-ASCII
            # argument under LC_ALL=C: write it as UTF-8 and run the file by its
            # ASCII name so the strict locale stays in force.
            pathlib.Path(directory, "step.sh").write_text(
                self.GH + script, encoding="utf-8"
            )
            bash = shutil.which("bash")
            if bash is None:
                raise unittest.SkipTest("bash is not installed")
            # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
            result = subprocess.run(
                [bash, "--noprofile", "--norc", "step.sh"],
                cwd=directory, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                encoding="utf-8", timeout=5,
            )
            captured = pathlib.Path(directory, "close-comment.txt")
            result.close_comment = (
                captured.read_text(encoding="utf-8") if captured.exists() else ""
            )
            commented = pathlib.Path(directory, "comment-body.txt")
            result.comment_body = (
                commented.read_text(encoding="utf-8") if commented.exists() else ""
            )
            created = pathlib.Path(directory, "create-body.txt")
            result.create_body = (
                created.read_text(encoding="utf-8") if created.exists() else ""
            )
            return result

    def output(self, action, **kwargs):
        run = self.execute(action, **kwargs)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stderr, "")
        return run.stdout

    @staticmethod
    def comment_pages(pages):
        return "\n".join(
            json.dumps([
                {"user": {"login": login}, "body": body}
                for login, body in page
            ])
            for page in pages
        )

    @staticmethod
    def issue_pages(pages):
        return "" if pages is None else "\n".join(
            json.dumps(page) for page in pages
        )

    def report(self, run_id, attempt=1, at=None, start=None):
        interval = "" if start is None else f" from={start}"
        if at is not None:
            interval += f" at={at}"
        return (
            "<!-- failure-report: "
            f"https://github.com/example/repo/actions/runs/{run_id} "
            f"attempt={attempt}{interval} -->"
        )

    def passing(self, run_id):
        return (
            "Verifying some tag passes again as of run "
            f"https://github.com/example/repo/actions/runs/{run_id}, so both jobs "
            "applied the release contract to the bytes GitHub serves."
        )

    def resolution(self, run_id, attempt=1, at=None, start=None):
        interval = "" if start is None else f" from={start}"
        if at is not None:
            interval += f" at={at}"
        return (
            "<!-- resolution: "
            f"https://github.com/example/repo/actions/runs/{run_id} "
            f"attempt={attempt}{interval} -->"
        )

    def drill_report(self, run_id, attempt=1, at=None, start=None):
        interval = "" if start is None else f" from={start}"
        if at is not None:
            interval += f" at={at}"
        return (
            "<!-- failure-report-drill: "
            f"https://github.com/example/repo/actions/runs/{run_id} "
            f"attempt={attempt}{interval} -->"
        )

    def test_report_refreshes_each_app_login_for_the_exact_tag(self):
        for login in self.APP_LOGINS:
            with self.subTest(login=login):
                issues = [
                    self.issue(1, "example-github-actions"),
                    self.issue(2, title=self.title.replace(self.TAG, "v1.0")),
                    self.issue(login=login),
                ]
                self.assertEqual(self.output("report", issues=issues), "comment: 42\n")

    def test_a_drill_submits_only_the_drill_marker_and_reconcile_ignores_it(self):
        result = self.execute(
            "report",
            issues=[],
            simulate_failure="true",
            verify_started_at="50",
            verify_observed_at="60",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("create: --title", result.stdout)
        self.assertIn(
            "<!-- failure-report-drill: https://github.com/example/repo/actions/runs/100 "
            "attempt=1 from=50 at=60 -->",
            result.create_body,
        )
        self.assertNotIn("<!-- failure-report:", result.create_body)
        reconciled = self.execute(
            "reconcile", issues=[self.issue()], body=result.create_body
        )
        self.assertEqual(reconciled.returncode, 0, reconciled.stderr)
        self.assertIn("has no newer failure or resolution", reconciled.stdout)

    def test_rejected_author_is_diagnosed_before_filing(self):
        for author in ("example-github-actions", None):
            with self.subTest(author=author):
                result = self.output("report", issues=[self.issue(login=author)])
                printed = author or "no author"
                self.assertIn(f"#42 by {printed}, and the author test dropped it\n", result)
                self.assertTrue(result.endswith(f"create: --title\ntitle: {self.title}\n"))

    def test_same_title_pull_request_is_not_named_as_a_rejected_author(self):
        pull = self.issue(7, pull_request=True)
        result = self.output("report", issues=[pull])
        diagnostic, action, title = result.splitlines()
        self.assertIn("no open issue has the title the lookup searched for", diagnostic)
        self.assertNotIn("author test dropped it", diagnostic)
        self.assertEqual(action, "create: --title")
        self.assertEqual(title, f"title: {self.title}")

    def test_no_matching_title_escapes_the_log_but_preserves_the_filed_title(self):
        other_tag = self.issue(title=self.title.replace(self.TAG, "v1.0"))
        result = self.output("report", issues=[other_tag])
        diagnostic, action, title = result.splitlines()
        self.assertIn("no open issue has the title the lookup searched for", diagnostic)
        self.assertIn(self.title.replace("##[", "##%5B"), diagnostic)
        self.assertEqual(action, "create: --title")
        self.assertEqual(title, f"title: {self.title}")
        self.assertEqual(self.output("record", issues=[other_tag]), "")

    def test_closer_skips_an_issue_with_the_right_title_but_the_wrong_author(self):
        self.assertEqual(
            self.output("record", issues=[self.issue(login="example-github-actions")]), ""
        )

    def test_failed_diagnostic_still_files_and_explains_the_list_error(self):
        result = self.output("report", issues=[], fail_read="diagnostic")
        self.assertEqual(
            result,
            "the issue listing failed, so this step cannot explain the miss\n"
            f"create: --title\ntitle: {self.title}\n",
        )

    def test_failed_reads_prevent_issue_mutation(self):
        for action, read in (
            ("report", "lookup"),
            ("record", "lookup"),
            ("reconcile", "lookup"),
            ("reconcile", "body"),
            ("reconcile", "comments"),
        ):
            with self.subTest(action=action, read=read):
                result = self.execute(action, fail_read=read)
                expected = 9 if read == "lookup" else 1
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_reconcile_keeps_an_open_issue_open_for_a_newer_failure_on_a_later_page(self):
        for login in self.APP_LOGINS:
            with self.subTest(login=login):
                pages = [
                    [(login, self.report("101"))],
                    [(login, self.report("999999999999999999")), (login, self.report("99"))],
                ]
                result = self.output("reconcile", body=self.report("102"), pages=pages)
                self.assertEqual(
                    result,
                    "issue #42 stays open: failure 999999999999999999 is newer "
                    "than resolution none\n",
                )

    def test_invalid_ids_do_not_mask_a_newer_valid_run_in_the_issue_body(self):
        invalid = ("99999999999999999999", "9999999999999999999", "0103", "0", "")
        pages = [[("app/github-actions", self.report(value)) for value in invalid]]
        result = self.output("reconcile", body=self.report("101"), pages=pages)
        self.assertEqual(
            result,
            "issue #42 stays open: failure 101 is newer than resolution none\n",
        )

    def test_newer_resolution_closes_an_open_issue(self):
        pages = [[
            ("app/github-actions", self.report("101")),
            ("app/github-actions", self.resolution("102")),
        ]]
        result = self.output("reconcile", body=self.report("99"), pages=pages)
        self.assertEqual(
            result,
            "run 100 closes issue #42: resolution 102 is newer than failure 101\n"
            "close: 42\n",
        )

    def test_newer_resolution_closes_every_open_issue(self):
        issue_map = {
            "42": {"body": self.report("99", at=10), "state": "OPEN"},
            "43": {"body": self.report("98", at=10), "state": "OPEN"},
        }
        comment_map = {
            "42": self.comment_pages(
                [[("app/github-actions", self.resolution("102", at=200))]]
            ),
            "43": self.comment_pages(
                [[("app/github-actions", self.resolution("103", at=300))]]
            ),
        }
        result = self.output(
            "reconcile",
            issues=[self.issue(42), self.issue(43)],
            issue_map=issue_map,
            comment_map=comment_map,
            run_id="100",
        )
        self.assertIn("close: 42\nclose: 43\n", result)

    def test_reconcile_keeps_an_open_issue_open_for_a_failure_appended_before_close(self):
        pages = [[
            ("app/github-actions", self.report("101")),
            ("app/github-actions", self.resolution("102")),
        ]]
        reread = [[
            ("app/github-actions", self.report("101")),
            ("app/github-actions", self.resolution("102")),
            ("app/github-actions", self.report("103")),
        ]]
        result = self.output(
            "reconcile",
            body=self.report("99"),
            pages=pages,
            reread_pages=reread,
        )
        self.assertEqual(
            result,
            "run 100 keeps issue #42 open: failure 103 appeared before close\n",
        )
        self.assertNotIn("close:", result)

    def test_a_passing_comment_without_the_resolution_marker_changes_nothing(self):
        pages = [[("app/github-actions", self.passing("200"))]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            pages=pages,
        )
        self.assertEqual(
            result, "issue #42 has no newer failure or resolution to apply\n"
        )

    def test_an_unmarked_run_url_does_not_count_as_a_failure_report(self):
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body="actions/runs/200",
            pages=[[("app/github-actions", "actions/runs/201")]],
        )
        self.assertEqual(
            result, "issue #42 has no newer failure or resolution to apply\n"
        )

    def test_resolution_older_than_a_newer_failure_reopens_a_closed_issue(self):
        pages = [[
            ("app/github-actions", self.resolution("98")),
            ("app/github-actions", self.report("101")),
        ]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("99"),
            pages=pages,
        )
        self.assertEqual(
            result,
            "run 100 reopens issue #42: failure 101 is newer than resolution 98\n"
            "reopen: 42\n",
        )

    def test_newer_resolution_keeps_a_closed_issue_closed(self):
        pages = [[("app/github-actions", self.resolution("102"))]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("101"),
            pages=pages,
        )
        self.assertEqual(
            result, "issue #42 stays closed: resolution 102 is newer than failure 101\n"
        )

    def test_a_newer_pass_stays_closed_when_an_older_reconcile_runs_after_it(self):
        # Pass 102 records its resolution while pass 100 waits to reconcile. The
        # per-tag concurrency group runs pass 100 after pass 102, and every reconcile
        # reads the recorded history fresh: no stale snapshot can reopen the issue that
        # pass 102 closed.
        pages = [[
            ("app/github-actions", self.report("101")),
            ("app/github-actions", self.resolution("102")),
        ]]
        first = self.output("reconcile", body=self.report("99"), pages=pages)
        self.assertEqual(
            first,
            "run 100 closes issue #42: resolution 102 is newer than failure 101\n"
            "close: 42\n",
        )
        queued_older = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("99"),
            pages=pages,
        )
        self.assertEqual(
            queued_older,
            "issue #42 stays closed: resolution 102 is newer than failure 101\n",
        )
        self.assertNotIn("reopen:", queued_older)

    def test_report_ignores_pull_requests_in_the_issue_listing(self):
        pull = self.issue(7, pull_request=True)
        self.assertEqual(
            self.output("report", issues=[pull, self.issue(42)]), "comment: 42\n"
        )

    def test_report_finds_an_issue_on_a_later_page(self):
        unrelated = [
            self.issue(1000 + index, title="unrelated issue")
            for index in range(5)
        ]
        result = self.output(
            "report", issue_pages=[unrelated, [self.issue(42)]]
        )
        self.assertEqual(result, "comment: 42\n")

    def test_record_finds_a_closed_issue_on_a_later_page(self):
        unrelated = [
            self.issue(1000 + index, title="unrelated issue")
            for index in range(5)
        ]
        result = self.output(
            "record",
            issues=[],
            closed_issue_pages=[unrelated, [self.issue(42)]],
        )
        self.assertEqual(result, "comment: 42\n")

    def test_a_closed_predecessor_on_a_later_page_still_keeps_the_open_successor_open(self):
        issue_map = {
            "41": {"body": self.report("101"), "state": "CLOSED"},
            "42": {"body": self.report("99"), "state": "OPEN"},
        }
        comment_map = {
            "41": self.comment_pages([]),
            "42": self.comment_pages(
                [[("app/github-actions", self.resolution("100"))]]
            ),
        }
        unrelated = [
            self.issue(1000 + index, title="unrelated issue")
            for index in range(5)
        ]
        result = self.output(
            "reconcile",
            issues=[self.issue(42)],
            issue_pages=[[self.issue(42)]],
            closed_issue_pages=[unrelated, [self.issue(41)]],
            issue_map=issue_map,
            comment_map=comment_map,
            run_id="102",
        )
        self.assertNotIn("close:", result)
        self.assertEqual(
            result,
            "run 102 reopens issue #41: failure 101 is newer than resolution 100\n"
            "reopen: 41\n",
        )

    def test_record_writes_resolution_on_an_open_issue(self):
        result = self.execute("record")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "comment: 42\n")
        self.assertRegex(
            result.comment_body,
            r"<!-- resolution: https://github\.com/example/repo/actions/runs/100 "
            r"attempt=1 from=[0-9]+ at=[0-9]+ -->",
        )
        self.assertIn(self.TAG, result.comment_body)

    def test_record_records_resolution_on_closed_issue_when_no_issue_is_open(self):
        result = self.execute(
            "record", issues=[], closed_issues=[self.issue()]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "comment: 42\n")
        self.assertRegex(
            result.comment_body,
            r"<!-- resolution: https://github\.com/example/repo/actions/runs/100 "
            r"attempt=1 from=[0-9]+ at=[0-9]+ -->",
        )
        self.assertIn(self.TAG, result.comment_body)

    def test_record_writes_the_resolution_marker_the_reconcile_reads(self):
        recorded = self.execute("record")
        self.assertEqual(recorded.returncode, 0, recorded.stderr)
        self.assertEqual(recorded.stdout, "comment: 42\n")
        pages = [[("app/github-actions", recorded.comment_body)]]
        reconciled = self.execute(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("99"),
            pages=pages,
            run_id="101",
        )
        self.assertEqual(reconciled.returncode, 0, reconciled.stderr)
        self.assertEqual(
            reconciled.stdout,
            "issue #42 stays closed: resolution 100 is newer than failure 99\n",
        )

    def test_a_failure_report_uses_the_failed_job_read_time(self):
        result = self.execute(
            "report",
            issues=[self.issue()],
            verify_observed_at="101",
            windows_observed_at="900",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(" from=101 at=101 -->", result.comment_body)

    def test_a_failure_report_records_the_failed_jobs_download_interval(self):
        result = self.execute(
            "report",
            issues=[self.issue()],
            verify_started_at="90",
            verify_observed_at="101",
            windows_started_at="70",
            windows_observed_at="900",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(" from=90 at=101 -->", result.comment_body)

    def test_a_pass_records_the_download_interval_across_both_jobs(self):
        result = self.execute(
            "record",
            verify_started_at="140",
            verify_observed_at="150",
            windows_started_at="100",
            windows_observed_at="120",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(" from=100 at=150 -->", result.comment_body)

    def test_an_unmarked_legacy_body_report_reopens_a_closed_issue(self):
        body = (
            "The pin audit failed on run "
            "https://github.com/example/repo/actions/runs/101: "
            "1 pin(s) could not be confirmed."
        )
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=body,
        )
        self.assertEqual(
            result,
            "run 100 reopens issue #42: failure 101 is newer than resolution none\n"
            "reopen: 42\n",
        )

    def test_an_unmarked_legacy_failure_comment_reopens_a_closed_issue(self):
        for comment in (
            "The key audit failed on run "
            "https://github.com/example/repo/actions/runs/101: "
            "1 difference(s) between the schema and the rule.",
            "Verifying v1 failed on run "
            "https://github.com/example/repo/actions/runs/101: Linux failed.",
        ):
            with self.subTest(comment=comment):
                pages = [[("app/github-actions", comment)]]
                result = self.output(
                    "reconcile",
                    issues=[],
                    closed_issues=[self.issue()],
                    pages=pages,
                )
                self.assertEqual(
                    result,
                    "run 100 reopens issue #42: failure 101 is newer than "
                    "resolution none\nreopen: 42\n",
                )

    def test_a_participant_legacy_failure_comment_changes_nothing(self):
        comment = (
            "The key audit failed on run "
            "https://github.com/example/repo/actions/runs/101: "
            "1 difference(s) between the schema and the rule."
        )
        pages = [[("contributor", comment)]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            pages=pages,
        )
        self.assertEqual(
            result, "issue #42 has no newer failure or resolution to apply\n"
        )

    def test_a_newer_attempt_of_the_same_run_closes_an_open_issue(self):
        pages = [[("app/github-actions", self.resolution("101", attempt=2))]]
        result = self.output(
            "reconcile", body=self.report("101", attempt=1), pages=pages
        )
        self.assertEqual(
            result,
            "run 100 closes issue #42: resolution 101 is newer than failure 101\n"
            "close: 42\n",
        )

    def test_a_newer_attempt_of_the_same_run_reopens_a_closed_issue(self):
        pages = [[("app/github-actions", self.resolution("101", attempt=1))]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("101", attempt=2),
            pages=pages,
        )
        self.assertEqual(
            result,
            "run 100 reopens issue #42: failure 101 is newer than resolution 101\n"
            "reopen: 42\n",
        )

    def test_a_pass_delayed_after_its_download_does_not_close_a_failure(self):
        pages = [[
            ("app/github-actions", self.report("101", start=190, at=200)),
            ("app/github-actions", self.resolution("102", start=100, at=150)),
        ]]
        result = self.output("reconcile", body=self.report("99", at=10), pages=pages)
        self.assertEqual(
            result,
            "issue #42 stays open: failure 101 is newer than resolution 102\n",
        )
        self.assertNotIn("close:", result)

    def test_an_overlapping_pass_does_not_close_a_failure(self):
        pages = [[
            ("app/github-actions", self.report("101", start=190, at=200)),
            ("app/github-actions", self.resolution("102", start=150, at=250)),
        ]]
        result = self.output("reconcile", body=self.report("99", at=10), pages=pages)
        self.assertEqual(
            result,
            "issue #42 stays open: failure 101 is newer than resolution 102\n",
        )

    def test_a_qualifying_pass_on_the_same_issue_is_not_displaced_by_a_slower_overlapping_pass(self):
        pages = [[
            ("app/github-actions", self.report("101", start=190, at=200)),
            ("app/github-actions", self.resolution("102", start=100, at=400)),
            ("app/github-actions", self.resolution("103", start=250, at=300)),
        ]]
        result = self.output("reconcile", body=self.report("99", at=10), pages=pages)
        self.assertEqual(
            result,
            "run 100 closes issue #42: resolution 103 is newer than failure 101\n"
            "close: 42\n",
        )

    def test_a_drill_report_does_not_change_a_genuine_tag_alert(self):
        drill_body = (
            "Verifying v1 was drilled on run "
            "https://github.com/example/repo/actions/runs/300 by workflow_dispatch "
            "(simulate_failure). No release was verified."
        )
        pages = [[
            ("app/github-actions", self.resolution("200", start=200, at=210)),
            ("app/github-actions", self.drill_report("300", start=300, at=400)),
            ("app/github-actions", "Verifying v1 was drilled on run "
             "https://github.com/example/repo/actions/runs/301: Linux failed."),
        ]]
        closed = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=drill_body,
            pages=pages,
        )
        self.assertEqual(
            closed,
            "issue #42 stays closed: resolution 200 is newer than failure none\n",
        )
        opened = self.output(
            "reconcile",
            body=drill_body,
            pages=pages,
        )
        self.assertEqual(
            opened,
            "run 100 closes issue #42: resolution 200 is newer than failure none\n"
            "close: 42\n",
        )

    def test_a_delayed_failure_download_stays_open_against_an_older_pass(self):
        pages = [[
            ("app/github-actions", self.report("101", start=150, at=400)),
            ("app/github-actions", self.resolution("102", start=200, at=201)),
        ]]
        result = self.output("reconcile", body=self.report("99", at=10), pages=pages)
        self.assertEqual(
            result,
            "issue #42 stays open: failure 101 is newer than resolution 102\n",
        )

    def test_a_pass_that_started_after_the_failure_finished_closes(self):
        pages = [[
            ("app/github-actions", self.report("101", start=190, at=200)),
            ("app/github-actions", self.resolution("102", start=250, at=260)),
        ]]
        result = self.output("reconcile", body=self.report("99", at=10), pages=pages)
        self.assertEqual(
            result,
            "run 100 closes issue #42: resolution 102 is newer than failure 101\n"
            "close: 42\n",
        )

    def test_a_later_failure_interval_reopens_a_closed_issue(self):
        pages = [[
            ("app/github-actions", self.resolution("98", start=100, at=150)),
            ("app/github-actions", self.report("101", start=250, at=260)),
        ]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("99", at=10),
            pages=pages,
        )
        self.assertEqual(
            result,
            "run 100 reopens issue #42: failure 101 is newer than resolution 98\n"
            "reopen: 42\n",
        )

    def test_reread_keeps_open_when_the_resolution_does_not_supersede_a_late_failure(self):
        pages = [[
            ("app/github-actions", self.report("101", start=190, at=200)),
            ("app/github-actions", self.resolution("102", start=250, at=260)),
        ]]
        reread = [[
            ("app/github-actions", self.report("101", start=190, at=200)),
            ("app/github-actions", self.resolution("102", start=250, at=260)),
            ("app/github-actions", self.report("103", start=255, at=270)),
        ]]
        result = self.output(
            "reconcile",
            body=self.report("99", at=10),
            pages=pages,
            reread_pages=reread,
        )
        self.assertEqual(
            result,
            "run 100 keeps issue #42 open: failure 103 appeared before close\n",
        )
        self.assertNotIn("close:", result)

    def test_a_retry_of_an_older_run_reopens_against_a_newer_run_pass(self):
        pages = [[("app/github-actions", self.resolution("102", at=200))]]
        result = self.output(
            "reconcile",
            issues=[],
            closed_issues=[self.issue()],
            body=self.report("90", attempt=2, at=300),
            pages=pages,
        )
        self.assertEqual(
            result,
            "run 100 reopens issue #42: failure 90 is newer than resolution 102\n"
            "reopen: 42\n",
        )

    def test_a_newer_pass_ordered_by_time_closes_against_an_older_run_id(self):
        pages = [[
            ("app/github-actions", self.resolution("90", at=300)),
            ("app/github-actions", self.report("102", at=200)),
        ]]
        result = self.output(
            "reconcile",
            body=self.report("99", at=100),
            pages=pages,
        )
        self.assertEqual(
            result,
            "run 100 closes issue #42: resolution 90 is newer than failure 102\n"
            "close: 42\n",
        )

    def test_a_later_failure_stays_open_when_an_older_pass_records_late(self):
        # Closed original #41 carries a delayed pass read at 100; a later failure read at
        # 200 created open successor #42. Ordering by the verification read time keeps
        # the successor open instead of letting the old pass close it.
        issue_map = {
            "41": {"body": self.report("99", at=10), "state": "CLOSED"},
            "42": {"body": self.report("102", at=200), "state": "OPEN"},
        }
        comment_map = {
            "41": self.comment_pages(
                [[("app/github-actions", self.resolution("100", at=100))]]
            ),
            "42": self.comment_pages([]),
        }
        result = self.output(
            "reconcile",
            issues=[self.issue(42)],
            closed_issues=[self.issue(41)],
            issue_map=issue_map,
            comment_map=comment_map,
            run_id="102",
        )
        self.assertNotIn("close:", result)
        self.assertEqual(
            result,
            "issue #42 stays open: failure 102 is newer than resolution 100\n",
        )

    def test_two_issues_with_distinct_times_reopen_the_newest_failure(self):
        # #41 has the newest failure at 300; #42's failure at 100 and resolution at 200
        # use different timestamps. A loop that updates the winning time outside its
        # guard would compare 100 with 200 and close #42 instead of reopening #41.
        issue_map = {
            "41": {"body": self.report("101", at=300), "state": "CLOSED"},
            "42": {"body": self.report("99", at=100), "state": "OPEN"},
        }
        comment_map = {
            "41": self.comment_pages([]),
            "42": self.comment_pages(
                [[("app/github-actions", self.resolution("102", at=200))]]
            ),
        }
        result = self.output(
            "reconcile",
            issues=[self.issue(42)],
            closed_issues=[self.issue(41)],
            issue_map=issue_map,
            comment_map=comment_map,
            run_id="100",
        )
        self.assertNotIn("close:", result)
        self.assertEqual(
            result,
            "run 100 reopens issue #41: failure 101 is newer than resolution 102\n"
            "reopen: 41\n",
        )

    def test_newer_failure_on_a_closed_predecessor_keeps_the_open_successor_open(self):
        # Pass 100 resolves the open successor #42, but a newer failure 101 landed on
        # closed predecessor #41. Reading only #42 would close it and leave both closed.
        issue_map = {
            "41": {"body": self.report("101"), "state": "CLOSED"},
            "42": {"body": self.report("99"), "state": "OPEN"},
        }
        comment_map = {
            "41": self.comment_pages([]),
            "42": self.comment_pages(
                [[("app/github-actions", self.resolution("100"))]]
            ),
        }
        result = self.output(
            "reconcile",
            issues=[self.issue(42)],
            closed_issues=[self.issue(41)],
            issue_map=issue_map,
            comment_map=comment_map,
            run_id="102",
        )
        self.assertNotIn("close:", result)
        self.assertEqual(
            result,
            "run 102 reopens issue #41: failure 101 is newer than resolution 100\n"
            "reopen: 41\n",
        )


@unittest.skipUnless(
    HAVE_YAML and shutil.which("bash"),
    "running download steps offline needs PyYAML and Bash",
)
class VerifyReleaseDownloadBehavior(unittest.TestCase):
    """Run both shipped download steps with a stub `gh` and a controlled clock."""

    @classmethod
    def setUpClass(cls):
        import yaml

        path = TOOL.parent.parent / ".github/workflows/verify-release.yml"
        jobs = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
        cls.steps = {}
        for job_id in ("verify", "verify-windows"):
            step = next(
                step
                for step in jobs[job_id]["steps"]
                if step.get("name") == "Download the published assets"
            )
            cls.steps[job_id] = step["run"]

    def run_step(self, job_id, status):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            gh = bin_dir / "gh"
            gh.write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\\n' \"$*\" >> \"$GH_LOG\"\n"
                "exit \"$GH_STATUS\"\n",
                encoding="utf-8",
            )
            gh.chmod(0o755)
            date = bin_dir / "date"
            date.write_text(
                "#!/usr/bin/env bash\n"
                "count_file=\"$CLOCK_COUNTER\"\n"
                "count=0\n"
                "[ -f \"$count_file\" ] && count=$(cat \"$count_file\")\n"
                "count=$((count + 1))\n"
                "printf '%s' \"$count\" > \"$count_file\"\n"
                "case \"$count\" in\n"
                "  1) printf '100\\n' ;;\n"
                "  2) printf '200\\n' ;;\n"
                "  *) printf '300\\n' ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            date.chmod(0o755)
            output = root / "github-output"
            output.write_text("", encoding="utf-8")
            log = root / "gh.log"
            log.write_text("", encoding="utf-8")
            script = root / "step.sh"
            script.write_text(self.steps[job_id], encoding="utf-8")
            env = {
                "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', os.defpath)}",
                "LC_ALL": "C",
                "GITHUB_OUTPUT": str(output),
                "RELEASE_TAG": "v1.2.3",
                "VERSION": "1.2.3",
                "GH_STATUS": str(status),
                "GH_LOG": str(log),
                "CLOCK_COUNTER": str(root / "clock"),
            }
            bash = shutil.which("bash")
            if bash is None:
                raise unittest.SkipTest("bash is not installed")
            # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
            result = subprocess.run(
                [bash, "--noprofile", "--norc", "-eo", "pipefail", "step.sh"],
                cwd=directory,
                env=env,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                encoding="utf-8",
                timeout=5,
            )
            return (
                result,
                output.read_text(encoding="utf-8"),
                log.read_text(encoding="utf-8"),
            )

    def test_both_shipped_download_steps_record_the_interval_and_keep_the_status(self):
        for job_id in ("verify", "verify-windows"):
            for status in (0, 9):
                with self.subTest(job=job_id, status=status):
                    result, output, log = self.run_step(job_id, status)
                    self.assertEqual(result.returncode, status, result.stderr)
                    self.assertEqual(output, "started=100\nat=200\n")
                    self.assertIn("release download", log)


class MainHealthMissLineRule(unittest.TestCase):
    """Every main-health step that files an issue prints what the listing returned.

    main-health files four issues in four steps, and the miss-line rule read only the two
    steps of the audit's own pair: the deadline, pull-request and dispatcher steps could
    lose the line, and a refused listing there read as an empty page with nothing said.
    Each step's line names the title it files under, so each is held to its own.
    """

    LABEL = ".github/workflows/main-health-audit.yml"
    STEPS = (
        ("Open or refresh the audit issue", "AUDIT_ISSUE"),
        ("File one issue for a non-required check past its deadline", "DEADLINE_ISSUE"),
        ("File one issue for a head with no Actions run", "PR_RUNS_ISSUE"),
        ("File or close the dispatcher issue", "DISPATCH_ISSUE"),
    )
    EXTRA = STEPS[1:]
    PATTERN = "check-workflows.py imports PyYAML inside main()"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        """The audit as GitHub reads it, with the `on:` key spelled the way YAML 1.1
        does."""
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:  # PyYAML resolves the bare key `on` as the boolean True.
            data["on"] = data.pop(True)
        return data

    def failures(self, data):
        quiet(
            check_workflows.check_scheduled_audit,
            self.LABEL,
            data,
            check_workflows.SCHEDULED_AUDITS[2],
        )
        return check_workflows.problems

    def step(self, data, name):
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if step.get("name") == name
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_each_filing_step_carries_the_miss_line_for_its_title(self):
        for name, title in self.STEPS:
            with self.subTest(step=name):
                self.assertIn(
                    check_workflows.issue_miss_logins(title),
                    self.step(self.shipped(), name)["run"],
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_filing_step_without_the_miss_line_fails(self):
        # The pair's two steps are reported by the lookup rule; the three steps that file
        # a second issue are reported here, by name.
        for name, title in self.EXTRA:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                step["run"] = "\n".join(
                    line
                    for line in step["run"].splitlines()
                    if check_workflows.issue_miss_logins(title) not in line
                )
                self.assertIn(
                    f"the step {name!r} files an issue under ${title}",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_miss_line_before_the_lookup_fails(self):
        # The line tests `$number`, so one placed above the lookup always reads an empty
        # value and says the title was never filed.
        for name, title in self.EXTRA:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                line = check_workflows.issue_miss_logins(title)
                lines = step["run"].splitlines()
                lookup = check_workflows.issue_lookup(title)
                lines.remove(next(other for other in lines if line in other))
                at = next(
                    index
                    for index, other in enumerate(lines)
                    if lookup in other
                )
                lines.insert(at, line)
                step["run"] = "\n".join(lines)
                self.assertIn(
                    f"the step {name!r} prints the miss line for ${title} before",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_diagnostic_for_the_old_title_does_not_cover_a_renamed_filing(self):
        name, title = self.EXTRA[1]
        data = self.shipped()
        step = self.step(data, name)
        step["run"] = step["run"].replace(f'--title "${title}"', '--title "$OTHER_ISSUE"')
        self.assertIn(
            f"the step {name!r} files an issue under $OTHER_ISSUE and does not print",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_filing_step_without_the_miss_line_is_reported_wherever_it_files(self):
        # The audit's own step is the pair's, so the lookup rule reports it; the point here
        # is that no filing step is left out of a rule at all.
        data = self.shipped()
        step = self.step(data, self.STEPS[0][0])
        step["run"] = "\n".join(
            line
            for line in step["run"].splitlines()
            if check_workflows.issue_miss_logins(self.STEPS[0][1]) not in line
        )
        self.assertTrue(self.failures(data))

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_diagnostic_order_is_checked_when_lookup_spacing_differs(self):
        name, title = self.EXTRA[0]
        data = self.shipped()
        step = self.step(data, name)
        lookup = check_workflows.issue_lookup(title)
        line = check_workflows.issue_miss_logins(title)
        lines = step["run"].splitlines()
        at = next(i for i, other in enumerate(lines) if lookup in other)
        lines[at] = lines[at].replace("--state open", "--state  open", 1)
        diag = next(i for i, other in enumerate(lines) if line in other)
        moved = lines.pop(diag)
        if diag < at:
            at -= 1
        lines.insert(at, moved)
        step["run"] = "\n".join(lines)
        self.assertIn(
            f"the step {name!r} prints the miss line for ${title} before a recognised "
            "lookup",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_filing_step_with_no_recognised_lookup_fails(self):
        name, title = self.EXTRA[0]
        data = self.shipped()
        step = self.step(data, name)
        lookup = check_workflows.issue_lookup(title)
        malformed = lookup.replace("--state open", "--state=open")
        self.assertNotEqual(lookup, malformed)
        step["run"] = step["run"].replace(lookup, malformed)
        self.assertIn(
            f"the step {name!r} files an issue under ${title} and has no recognised "
            "`ISSUE_LOOKUP` for that title",
            "\n".join(self.failures(data)),
        )


class VerifyReleaseAuditRule(PinAuditRule):
    """The verify-release audit, whose reporter keeps the pin audit's branch chain.

    Its subject is the one thing the publishing job cannot report for itself: `gh workflow
    run` asks for a verifier run and never learns whether one was created, so the issue
    this audit files is the only place a release whose served bytes were never checked
    shows up.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[3]
    ISSUE = "Verify release audit: a published release has no green verification"


class RulesetReporter(ScheduledAuditRule):
    """Fixtures for the ruleset audit's issue body, which is composed in a Tools script.

    Its four branches are run against fake logs by `Tools/test_ruleset_audit_issue.py` on
    every run, so the step only has to run the script and hand it each drill input. These
    fixtures build that step and read the script's text, and let a case move a branch, drop
    a sentence, or hand the rule a body of its own.
    """

    BODY = "Tools/ruleset-audit-issue.sh"
    TEST = "Tools/test_ruleset_audit_issue.py"

    def drills(self):
        """Every drill the body has a branch for: the failure drill, drift, and the
        shapes."""
        spec = self.AUDIT["drill"]
        found = [spec]
        if spec.get("drift"):
            found.append(spec["drift"])
        found.extend((spec.get("shapes") or {}).values())
        return found

    def flag_text(self, drill, source=None):
        """The step text that hands one drill input to the script, without its
        indentation."""
        return "--" + drill + ' "${{ inputs.' + (source or drill) + ' }}"'

    def body_call(self):
        """The step's lines that compose the body, passing every drill input through.

        Built from the spec so a drill added there is handed over here too, and from the
        fallback so the body a failed checkout writes is the one the rule looks for.
        """
        spec = self.AUDIT["drill"]
        path = "ruleset-audit-issue.md"
        lines = [
            "          if [ -f " + self.BODY + " ]; then",
            "            sh " + self.BODY + " \\",
            "              --log " + spec["log"] + " \\",
            '              --run-url "$run_url" \\',
            '              --attempt "${{ github.run_attempt }}" \\',
            '              --observed-at "$observed_at" \\',
        ]
        for drill in self.drills():
            lines.append("              " + self.flag_text(drill["input"]) + " \\")
        lines.extend(
            [
                "              > " + path + " || rm -f " + path,
                "          fi",
                "          if [ ! -s " + path + " ]; then",
                "            {",
                "              printf 'The repository could not be read, so the run log names "
                "it: " + spec["body"]["fallback"] + ".\\n'",
                "            } > " + path,
                "          fi",
            ]
        )
        return "\n".join(lines)

    def reporter(self, run=None, guard="failure()", token=None, pipefail=True):
        if run is None:
            run = (
                ("set -o pipefail\n" if pipefail else "")
                + 'run_url="https://github.com/example/repo/actions/runs/7"\n'
                + self.body_call()
                + "\n"
                + LOOKUP
                + "\n"
                + body_refresh("ruleset-audit-issue.md")
            )
        run = self.drilled_run(run)
        step = {"name": "Open or refresh the audit issue", "run": run}
        if guard is not None:
            step["if"] = guard
        # Named from the context, because a failed checkout leaves no `origin` for `gh`.
        step["env"] = {"GH_REPO": "${{ github.repository }}"}
        if token is not False:
            step["env"]["GH_TOKEN"] = token or "${{ secrets.GITHUB_TOKEN }}"
        return step

    def body(self):
        return (pathlib.Path(__file__).resolve().parent.parent / self.BODY).read_text(
            encoding="utf-8"
        )

    def with_body(self, old, new):
        """The shipped body with every occurrence of one string replaced."""
        text = self.body()
        self.assertIn(old, text)
        return text.replace(old, new)

    def without(self, needle, body=None):
        """The body with the one line naming `needle` taken out."""
        text = self.body() if body is None else body
        lines = text.splitlines(keepends=True)
        kept = [line for line in lines if needle not in line]
        self.assertEqual(len(kept), len(lines) - 1, needle)
        return "".join(kept)

    def without_line(self, needle, run=None):
        """The step's text with every line naming `needle` taken out."""
        text = self.reporter()["run"] if run is None else run
        return "\n".join(line for line in text.splitlines() if needle not in line)

    def out_of_its_guard(self, drill):
        """The body with a drill's sentence left in its branch but outside its guard."""
        lines = self.body().splitlines(keepends=True)
        guard = 'if [ "$' + drill + '" = true ]; then'
        start = next(i for i, line in enumerate(lines) if line.strip() == guard)
        end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "fi")
        sentence = lines[start + 1]
        return "".join(
            lines[: start + 1] + lines[start + 2 : end + 1] + [sentence] + lines[end + 1 :]
        )

    def into_the_claim_branch(self, needle):
        """The body with the line naming `needle` moved into the real-failure branch."""
        text = self.without(needle)
        line = next(
            line
            for line in self.body().splitlines(keepends=True)
            if needle in line
        )
        at = text.index("\nelse\n") + len("\nelse\n")
        return text[:at] + line + text[at:]

    def sources(self, body=None, test=True):
        paths = {self.BODY: self.body() if body is None else body}
        if test is True:
            paths[self.TEST] = (pathlib.Path(__file__).resolve().parent / "test_ruleset_audit_issue.py").read_text(
                encoding="utf-8"
            )
        else:
            paths[self.TEST] = test
        return paths

    def assert_body_fails(self, data, body, expected, test=True):
        """The rule fails on this body, naming what the change stopped doing."""
        problems = self.failures(data, body=body, test=test)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])


class RulesetAuditRule(RulesetReporter, unittest.TestCase):
    """The ruleset audit's body script, held where one of its branches can be broken.

    The four branches run against fake logs locally, so these cases move the body's text
    rather than the workflow's: a dropped branch, a sentence moved into the claim branch, a
    branch that reads no flag, and the step that has to run the script at all.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[1]
    ISSUE = "Ruleset audit: the stored ruleset no longer requires the checks main pins"

    def test_a_missing_ruleset_audit_names_the_ruleset(self):
        problems = self.failures(None)
        self.assertIn("nothing would audit the ruleset", problems[0])

    def test_the_shipped_body_composes_every_branch(self):
        self.assertEqual(self.failures(self.workflow(env=self.token())), [])

    def test_a_step_that_only_echoes_the_body_script_fails(self):
        # `echo sh Tools/...` names the script without running it, so the issue body would
        # never be composed while the step still looked like it did.
        run = self.reporter()["run"].replace("sh " + self.BODY, "echo sh " + self.BODY, 1)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            f"does not run {self.BODY} through sh as a command of its own",
        )

    def test_a_step_without_the_body_script_fails(self):
        run = self.without_line(self.BODY)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            f"does not run {self.BODY} through sh as a command of its own",
        )

    def test_a_step_without_the_log_argument_fails(self):
        run = self.without_line("--log")
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never passes --log a value",
        )

    def test_a_step_without_the_run_url_fails(self):
        run = self.without_line("--run-url")
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never passes --run-url a value",
        )

    def test_a_step_without_the_failed_checkout_body_fails(self):
        # The script cannot run when the checkout that would write it failed, and that is
        # the failure the step exists for: without a body of its own it files nothing.
        run = self.reporter()["run"].replace(
            self.AUDIT["drill"]["body"]["fallback"], "the workflow"
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "has no body of its own for a run where",
        )

    def test_a_suffixed_script_path_is_not_the_script_fails(self):
        run = self.reporter()["run"].replace(self.BODY, self.BODY + ".bak")
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            f"does not run {self.BODY} through sh as a command of its own",
        )

    def test_arguments_outside_the_composer_command_do_not_count(self):
        # A comment that names `--log` does not pass one, so the check reads the command's
        # own lines rather than the whole step.
        run = self.reporter()["run"].replace(
            "--log " + self.AUDIT["drill"]["log"], "--dry-run"
        ) + "\necho --log " + self.AUDIT["drill"]["log"] + "\n"
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "never passes --log a value",
        )

    def test_a_fallback_written_to_another_file_fails(self):
        run = self.reporter()["run"].replace(
            "} > ruleset-audit-issue.md", "} > /dev/null", 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "but not into ruleset-audit-issue.md",
        )

    def test_a_step_that_keeps_a_partial_body_after_a_failure_fails(self):
        run = self.reporter()["run"].replace(
            " || rm -f ruleset-audit-issue.md", "", 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not drop ruleset-audit-issue.md when it fails",
        )

    def test_a_step_without_the_empty_body_test_fails(self):
        run = self.without_line("! -s ruleset-audit-issue.md")
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not test that ruleset-audit-issue.md exists",
        )

    def test_a_self_test_that_imports_subprocess_without_launching_fails(self):
        test = "# uses subprocess\nSCRIPT = '" + self.BODY + "'\n"
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.body(),
            "never launches it with subprocess",
            test=test,
        )

    def test_a_step_that_drops_a_drill_flag_fails(self):
        run = self.without_line(self.flag_text("simulate_silence"))
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not pass inputs.simulate_silence",
        )

    def test_a_step_that_hands_the_script_another_input_fails(self):
        run = self.reporter()["run"].replace(
            self.flag_text("simulate_traceback"),
            self.flag_text("simulate_traceback", "publish"),
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not pass inputs.simulate_traceback",
        )

    def test_a_commented_out_drill_flag_is_not_a_call(self):
        needle = self.flag_text("simulate_silence")
        run = "\n".join(
            "# " + line if needle in line else line
            for line in self.reporter()["run"].splitlines()
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not pass inputs.simulate_silence",
        )

    def test_a_missing_body_script_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            "",
            f"{self.BODY} is missing or empty",
        )

    def test_a_missing_self_test_fails(self):
        problems = self.failures(self.workflow(env=self.token()), test=None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"{self.TEST} is missing or empty", problems[0])

    def test_a_self_test_that_never_names_the_script_fails(self):
        problems = self.failures(
            self.workflow(env=self.token()), test="a self-test that runs nothing"
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never names ruleset-audit-issue.sh", problems[0])

    def test_a_body_that_drops_its_claim_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body(
                self.AUDIT["drill"]["claim"], "The scheduled ruleset audit stopped"
            ),
            "no longer prints",
        )

    def test_a_body_that_drops_the_no_output_branch_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body(
                'elif [ -z "$output" ]; then', 'elif [ -n "$output" ]; then'
            ),
            "no longer selects a branch by '[ -z \"$output\" ]'",
        )

    def test_a_body_that_drops_the_drill_branch_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body('[ "$simulate_failure" = true ]', "false"),
            "the issue steps are never exercised",
        )

    def test_a_silence_sentence_moved_into_the_claim_branch_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.into_the_claim_branch("was drilled with no audit log at all"),
            "does not print 'was drilled with no audit log at all' inside the guard",
        )

    def test_a_silence_branch_that_reads_no_flag_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body('if [ "$simulate_silence" = true ]; then', "if true; then"),
            "never reads $simulate_silence",
        )

    def test_the_drill_branch_without_its_sentence_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body("was drilled on run", "was asked for"),
            "does not print 'was drilled on run' inside the guard",
        )


class DriftDrillRule(RulesetReporter, unittest.TestCase):
    """The ruleset audit's second drill, whose failure is shaped like a drift finding.

    It has no counterpart in the pin audit: that workflow prints one wording for a failure,
    so there is no second branch for a drill to reach.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[1]
    ISSUE = "Ruleset audit: the stored ruleset no longer requires the checks main pins"

    def test_a_missing_drift_drill_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), drift=False),
            "so the branch that reports a real drift is never exercised",
        )

    def test_a_drift_drill_without_a_guard_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), drift=self.drift_step(guard=False)),
            "is not gated on inputs.simulate_drift",
        )

    def test_a_drift_drill_gated_on_another_input_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(), drift=self.drift_step(guard="${{ inputs.publish }}")
            ),
            "is not gated on inputs.simulate_drift",
        )

    def test_canned_drift_without_a_fail_line_fails(self):
        spec = self.drift_spec()
        self.assert_fails(
            self.workflow(
                env=self.token(),
                drift=self.drift_step(
                    run=f"printf '{spec['marker']}' > {spec['log']}\nexit 1"
                ),
            ),
            "writes no `FAIL: ` line",
        )

    def test_canned_drift_written_elsewhere_fails(self):
        spec = self.drift_spec()
        self.assert_fails(
            self.workflow(
                env=self.token(),
                drift=self.drift_step(
                    run=f"printf 'FAIL: {spec['marker']}\n' > other.log\nexit 1"
                ),
            ),
            f"does not write {spec['log']}",
        )

    def test_the_audit_gated_on_the_drift_input_fails(self):
        data = self.workflow(env=self.token())
        for step in data["jobs"]["audit"]["steps"]:
            if self.AUDIT["script"] in str(step.get("run") or ""):
                step["if"] = "${{ inputs.simulate_drift }}"
        self.assert_fails(data, "is gated on inputs.simulate_drift")

    def test_an_undeclared_drift_input_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), dispatch={"drift": {"declared": False}}),
            "declares no 'simulate_drift' input",
        )

    def test_a_drift_input_of_another_type_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), dispatch={"drift": {"kind": "string"}}),
            "not 'boolean'",
        )

    def test_a_drift_input_defaulting_on_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), dispatch={"drift": {"default": True}}),
            "input defaults to True instead of false",
        )

    def test_a_step_that_drops_the_drift_flag_fails(self):
        run = self.without_line(self.flag_text("simulate_drift"))
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "does not pass inputs.simulate_drift",
        )

    def test_a_drift_sentence_outside_the_claim_branch_fails(self):
        # A branch of its own would pass every other test and still leave the wording this
        # drill exists to exercise unexercised, so the sentence has to sit in the branch
        # that prints the claim.
        drift = self.drift_spec()
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.without(drift["honest"]),
            f"does not print {drift['honest']!r} inside the guard",
        )

    def test_a_second_copy_of_the_drift_sentence_outside_its_guard_fails(self):
        # One copy inside the guard is not enough if another is left in the branch: a real
        # failure would print the sentence all the same.
        line = next(
            line
            for line in self.body().splitlines(keepends=True)
            if self.AUDIT["drill"]["drift"]["honest"] in line
        )
        # The drift guard is the last one in the chain, so `    fi` closing it and `fi`
        # closing the reporter's `if` are the one place a line sits in that branch and
        # outside every drill's guard.
        body = self.body().replace("    fi\nfi\n", "    fi\n" + line + "fi\n", 1)
        self.assert_body_fails(
            self.workflow(env=self.token()),
            body,
            "outside the guard for $simulate_drift",
        )

    def test_a_drift_sentence_outside_its_guard_fails(self):
        # Still in the branch, so a branch-only check would pass, but a real failure would
        # print it: the sentence has to be inside the guard the drill sets.
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.out_of_its_guard("simulate_drift"),
            "outside the guard for $simulate_drift",
        )

    def test_a_drift_guard_outside_the_claim_branch_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body('if [ "$simulate_drift" = true ]; then', "if true; then"),
            "never reads $simulate_drift",
        )

    def test_the_drift_drill_and_its_honest_line_together_pass(self):
        self.assertEqual(
            self.failures(
                self.workflow(
                    env=self.token(),
                    drift=self.drift_step(),
                    reporter=self.reporter(),
                    dispatch={"drift": {"default": False}},
                )
            ),
            [],
        )


class ShapeDrillRule(RulesetReporter, unittest.TestCase):
    """The ruleset audit's last two drills, for the branches no `FAIL: ` line reaches.

    One leaves the reporter no log at all and the other leaves a traceback naming no check,
    and neither fault can be staged — the first is a failure ahead of the audit, the second
    an interpreter that died — so each drill is the only way its branch runs on real GitHub.
    The pin audit has neither: its reporter prints one wording for a failure.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[1]
    ISSUE = "Ruleset audit: the stored ruleset no longer requires the checks main pins"

    def silence(self):
        return self.shape_spec("silence")

    def traceback(self):
        return self.shape_spec("traceback")

    def gated_on(self, input_name):
        data = self.workflow(env=self.token())
        for step in data["jobs"]["audit"]["steps"]:
            if self.AUDIT["script"] in str(step.get("run") or ""):
                step["if"] = "${{ inputs." + input_name + " }}"
        return data

    def test_a_missing_silence_drill_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), shapes={"silence": False}),
            "the branch for a run that left no log at all is never exercised",
        )

    def test_a_missing_traceback_drill_fails(self):
        self.assert_fails(
            self.workflow(env=self.token(), shapes={"traceback": False}),
            "the branch for a run whose output named no check is never exercised",
        )

    def test_a_silence_drill_without_a_guard_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(),
                shapes={"silence": self.shape_step(self.silence(), guard=False)},
            ),
            "is not gated on inputs.simulate_silence",
        )

    def test_a_silence_drill_gated_on_the_traceback_input_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(),
                shapes={
                    "silence": self.shape_step(
                        self.silence(), guard="${{ inputs.simulate_traceback }}"
                    )
                },
            ),
            "is not gated on inputs.simulate_silence",
        )

    def test_a_silence_drill_that_writes_the_log_fails(self):
        # A log, even an empty one, is the branch that names what failed, not the one for a
        # run that printed nothing.
        spec = self.silence()
        self.assert_fails(
            self.workflow(
                env=self.token(),
                shapes={
                    "silence": self.shape_step(
                        spec, run=f"printf '{spec['marker']}' > {spec['log']}\nexit 1"
                    )
                },
            ),
            f"writes {spec['log']}, the log the reporter reads",
        )

    def test_a_traceback_drill_that_prints_a_fail_line_fails(self):
        spec = self.traceback()
        self.assert_fails(
            self.workflow(
                env=self.token(),
                shapes={
                    "traceback": self.shape_step(
                        spec,
                        run=f"printf 'FAIL: {spec['marker']}\n' > {spec['log']}\nexit 1",
                    )
                },
            ),
            "writes a `FAIL: ` line",
        )

    def test_a_traceback_drill_written_elsewhere_fails(self):
        spec = self.traceback()
        self.assert_fails(
            self.workflow(
                env=self.token(),
                shapes={
                    "traceback": self.shape_step(
                        spec, run=f"printf '{spec['marker']}' > other.log\nexit 1"
                    )
                },
            ),
            f"does not write {spec['log']}",
        )

    def test_the_audit_gated_on_the_silence_input_fails(self):
        self.assert_fails(
            self.gated_on("simulate_silence"), "is gated on inputs.simulate_silence"
        )

    def test_the_audit_gated_on_the_traceback_input_fails(self):
        self.assert_fails(
            self.gated_on("simulate_traceback"), "is gated on inputs.simulate_traceback"
        )

    def test_an_undeclared_silence_input_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(), dispatch={"shapes": {"silence": {"declared": False}}}
            ),
            "declares no 'simulate_silence' input",
        )

    def test_an_undeclared_traceback_input_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(), dispatch={"shapes": {"traceback": {"declared": False}}}
            ),
            "declares no 'simulate_traceback' input",
        )

    def test_a_silence_input_of_another_type_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(), dispatch={"shapes": {"silence": {"kind": "string"}}}
            ),
            "not 'boolean'",
        )

    def test_a_traceback_input_defaulting_on_fails(self):
        self.assert_fails(
            self.workflow(
                env=self.token(), dispatch={"shapes": {"traceback": {"default": True}}}
            ),
            "input defaults to True instead of false",
        )

    def test_a_body_that_drops_the_no_check_branch_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body(
                'elif [ "$count" = \'0\' ]; then', 'elif [ "$count" = \'1\' ]; then'
            ),
            "the branch for a run whose output named no check is never exercised",
        )

    def test_a_silence_sentence_outside_its_branch_fails(self):
        shape = self.silence()
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.without(shape["honest"]),
            f"does not print {shape['honest']!r} inside the guard",
        )

    def test_a_traceback_sentence_outside_its_branch_fails(self):
        shape = self.traceback()
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.without(shape["honest"]),
            f"does not print {shape['honest']!r} inside the guard",
        )

    def test_a_silence_sentence_outside_its_guard_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.out_of_its_guard("simulate_silence"),
            "outside the guard for $simulate_silence",
        )

    def test_a_silence_branch_printed_for_every_run_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body('if [ "$simulate_silence" = true ]; then', "if true; then"),
            "never reads $simulate_silence",
        )

    def test_a_traceback_branch_printed_for_every_run_fails(self):
        self.assert_body_fails(
            self.workflow(env=self.token()),
            self.with_body('if [ "$simulate_traceback" = true ]; then', "if true; then"),
            "never reads $simulate_traceback",
        )

    def test_the_shape_drills_and_their_sentences_together_pass(self):
        self.assertEqual(self.failures(self.workflow(env=self.token())), [])


class MainHealthAuditRule(unittest.TestCase):
    """The main-health audit's push trigger, which its watchdog needs like the other two.

    The merge to `main` is what keeps `Tools/check-audit-runs.py` fresh for it, exactly as
    for the pin and ruleset audits: its cron is declared and the workflow header is the one
    place that dates what it has produced. These cases mutate the shipped workflow rather
    than a fixture, so the file GitHub reads is the one proved to pass; the rest of its
    shape is the rule the other two audits are already held to.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"
    BODY = "Tools/main-health-issue.sh"
    TEST = "Tools/test_main_health_issue.py"

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data, body=None, test=True):
        quiet(
            check_workflows.check_scheduled_audit,
            self.LABEL,
            data,
            self.AUDIT,
            sources=self.sources(body, test),
        )
        return check_workflows.problems

    def body(self):
        return (pathlib.Path(__file__).resolve().parent / "main-health-issue.sh").read_text(
            encoding="utf-8"
        )

    def sources(self, body=None, test=True):
        """The shipped body and self-test, or a mutated body the rule reads instead."""
        paths = {self.BODY: self.body() if body is None else body}
        if test is True:
            paths[self.TEST] = (
                pathlib.Path(__file__).resolve().parent / "test_main_health_issue.py"
            ).read_text(encoding="utf-8")
        else:
            paths[self.TEST] = test
        return paths

    def shipped(self):
        """The workflow as GitHub reads it, with the `on:` key spelled the way YAML 1.1
        does."""
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:  # PyYAML resolves the bare key `on` as the boolean True.
            data["on"] = data.pop(True)
        return data

    def test_every_watched_audit_is_held_to_the_push_trigger(self):
        # The watchdog reads every `*-audit.yml`, and `Tools/test_check_audit_runs.py` holds
        # that list equal to these entries, so an entry without the rule would be watched
        # for freshness while nothing kept its trigger in place.
        self.assertEqual(
            [audit["workflow"] for audit in check_workflows.SCHEDULED_AUDITS if not audit.get("nopush")],
            [],
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_workflow_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    def reporter_step(self, data):
        """The step that writes the issue on a failure, in the workflow GitHub reads."""
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "gh issue" in str(step.get("run") or "")
            and "failure" in str(step.get("if") or "")
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_that_comments_instead_of_rewriting_fails(self):
        # This audit runs on every merge, so a comment per failing run would bury the state
        # the issue exists to show. The body is replaced instead, and a comment is a
        # failure rather than a harmless extra.
        data = self.shipped()
        step = self.reporter_step(data)
        step["run"] = step["run"].replace("gh issue edit", "gh issue comment")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("cannot refresh the issue", problems[0])
        self.assertIn("keep the first failure's wording", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_that_also_comments_fails(self):
        data = self.shipped()
        step = self.reporter_step(data)
        step["run"] = step["run"] + '\ngh issue comment "$number" --body x'
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("also runs `gh issue comment`", problems[0])
        self.assertIn("stacks one comment per run", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_push_trigger_fails(self):
        data = self.shipped()
        del data["on"]["push"]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer triggers on a push to `main`", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_push_that_skips_main_fails(self):
        data = self.shipped()
        data["on"]["push"] = {"branches": ["release"]}
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("push trigger does not reach `main`", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_push_that_excludes_main_after_matching_it_fails(self):
        data = self.shipped()
        data["on"]["push"] = {"branches": ["*", "!main"]}
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("push trigger does not reach `main`", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_bare_push_reaches_main_and_passes(self):
        data = self.shipped()
        data["on"]["push"] = None
        self.assertEqual(self.failures(data), [])

    def drift_step(self, data):
        """The dispatch-only step that fails a run with a check-shaped finding."""
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "canned main-health drift" in str(step.get("run") or "")
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_drift_drill_fails(self):
        # Without it the branch that prints the wording for a check red on the tip — and the
        # closing text it carries — is only ever reached by a real fault.
        data = self.shipped()
        for job in data["jobs"].values():
            job["steps"] = [
                step
                for step in job.get("steps") or []
                if "canned main-health drift" not in str(step.get("run") or "")
            ]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("canned main-health drift", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drift_drill_a_schedule_reaches_fails(self):
        data = self.shipped()
        self.drift_step(data)["if"] = "${{ true }}"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not gated on inputs.simulate_drift", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_drift_wording_ahead_of_the_claim_fails(self):
        # A guard of its own ahead of the claim would pass a dispatch and never print the
        # wording the drill exists to exercise. The guard lives in the body script now, so
        # the case lifts it out of that branch and puts it ahead of it.
        body = self.body()
        start = body.index('    if [ "$simulate_drift" = true ]; then')
        end = body.index("\n    fi\n", start) + len("\n    fi\n")
        guard = body[start:end]
        body = (body[:start] + body[end:]).replace(
            "else\n    opening=$(printf 'The %s main health audit failed",
            guard + "else\n    opening=$(printf 'The %s main health audit failed",
            1,
        )
        problems = self.failures(self.shipped(), body=body)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never reads $simulate_drift", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_drift_sentence_fails(self):
        # The replacement must not read as the failure drill's sentence ("was drilled on
        # run"), or the case would trip that guard instead of this one.
        body = self.body().replace(
            "was drilled with a check-shaped failure", "was asked with a check-shaped failure", 1
        )
        problems = self.failures(self.shipped(), body=body)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not print 'was drilled with a check-shaped failure'", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_drift_anchor_fails(self):
        # The anchor is the phrase only the branch this drill reaches holds; without it the
        # ordering falls back to a claim the earlier branches open with too, and a guard
        # ahead of the branch would read as one after it. It is also the text `branch`
        # selects, so a body that lost it no longer has a branch to judge.
        body = self.body().replace(
            "problem(s) with the tip of main", "problems on the tip", 1
        )
        problems = self.failures(self.shipped(), body=body)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer selects a branch", problems[0])
        self.assertIn("problem(s) with the tip of main", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_stops_passing_the_partial_drill_fails(self):
        # The partial drill's sentence is the closer's, so the body script only names it in
        # the drill list; the flag is still one of the inputs the step hands over, and a
        # row ticked beside a failure would otherwise vanish from the issue.
        data = self.shipped()
        step = self.reporter_step(data)
        flag = '--simulate_partial "${{ inputs.simulate_partial }}"'
        self.assertIn(flag, step["run"])
        step["run"] = "\n".join(
            line for line in step["run"].splitlines() if flag not in line
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pass inputs.simulate_partial", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drift_input_defaulting_to_true_fails(self):
        data = self.shipped()
        data["on"]["workflow_dispatch"]["inputs"]["simulate_drift"]["default"] = True
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'simulate_drift' input defaults to True", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_push_filtered_by_paths_fails(self):
        data = self.shipped()
        data["on"]["push"] = {"branches": ["main"], "paths": ["Tools/**"]}
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("push trigger filters by paths", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_push_ignoring_paths_fails(self):
        data = self.shipped()
        data["on"]["push"] = {"branches": ["main"], "paths-ignore": ["docs/**"]}
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("push trigger filters by paths-ignore", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_job_retains_pending_runs_with_queue_max(self):
        job = self.shipped()["jobs"]["main-health"]
        self.assertEqual(
            job["concurrency"],
            {
                "group": "main-health-audit-issue",
                "cancel-in-progress": False,
                "queue": "max",
            },
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_missing_main_health_concurrency_group_fails(self):
        data = self.shipped()
        del data["jobs"]["main-health"]["concurrency"]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not set job-level concurrency.group", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_main_health_group_without_queue_max_fails(self):
        data = self.shipped()
        del data["jobs"]["main-health"]["concurrency"]["queue"]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not set `queue: max`", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_main_health_group_with_single_pending_slot_fails(self):
        data = self.shipped()
        data["jobs"]["main-health"]["concurrency"]["queue"] = "single"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not set `queue: max`", problems[0])


class AuditTriggerRule(unittest.TestCase):
    """Each audit's issue names the trigger the run had, not the one it usually has.

    A push to `main` and a hand dispatch file the same issue as the cron does, and every
    claim used to open "The scheduled … audit failed": the issue said a scheduled run had
    found something when the run that found it was a merge. These cases mutate the shipped
    reporters, so the sentence GitHub actually prints is the one proved to take its word
    from `github.event_name`.
    """

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self, name):
        """The workflow as GitHub reads it, with the `on:` key spelled the way YAML 1.1
        does."""
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows" / name
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:  # PyYAML resolves the bare key `on` as the boolean True.
            data["on"] = data.pop(True)
        return data

    def failures(self, index, data, sources=None):
        audit = check_workflows.SCHEDULED_AUDITS[index]
        quiet(
            check_workflows.check_audit_wording,
            f".github/workflows/{audit['workflow']}",
            data,
            audit,
            sources=sources,
        )
        return check_workflows.problems

    def reporter(self, data):
        """The step that writes the issue on a failure."""
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "gh issue" in str(step.get("run") or "")
            and "failure" in str(step.get("if") or "")
        )

    def body(self):
        return (
            pathlib.Path(__file__).resolve().parent / "ruleset-audit-issue.sh"
        ).read_text(encoding="utf-8")

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_every_shipped_audit_names_its_trigger(self):
        for index, audit in enumerate(check_workflows.SCHEDULED_AUDITS):
            check_workflows.problems.clear()
            self.assertEqual(self.failures(index, self.shipped(audit["workflow"])), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_claim_that_calls_a_push_scheduled_fails(self):
        data = self.shipped("pin-audit.yml")
        step = self.reporter(data)
        step["run"] = step["run"].replace(
            "The %s pin audit failed", "The scheduled pin audit failed", 1
        )
        problems = self.failures(0, data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("still opens", problems[0])
        self.assertIn("The scheduled pin audit failed", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_without_the_trigger_mapping_fails(self):
        data = self.shipped("main-health-audit.yml")
        step = self.reporter(data)
        lines = step["run"].splitlines()
        start = next(
            index for index, line in enumerate(lines) if line.strip().startswith("trigger=$(case")
        )
        end = next(index for index in range(start, len(lines)) if lines[index].strip() == "esac)")
        step["run"] = "\n".join(lines[:start] + lines[end + 1 :])
        problems = self.failures(2, data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not derive a `trigger` word", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_mapping_that_calls_a_push_scheduled_fails(self):
        data = self.shipped("ruleset-audit.yml")
        step = self.reporter(data)
        step["run"] = step["run"].replace(
            "push) printf 'push-triggered' ;;", "push) printf 'scheduled' ;;"
        )
        problems = self.failures(1, data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not derive a `trigger` word", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_body_that_lost_the_trigger_claim_fails(self):
        # The workflow's own fallback still prints the claim for the run where the script
        # composed nothing, so the body is checked on its own rather than through it.
        sources = {
            "Tools/ruleset-audit-issue.sh": self.body().replace(
                "The %s ruleset audit failed", "The ruleset audit failed"
            )
        }
        problems = self.failures(1, self.shipped("ruleset-audit.yml"), sources=sources)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer prints", problems[0])
        self.assertIn("ruleset audit failed on run", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_fallback_that_calls_every_run_scheduled_fails(self):
        data = self.shipped("ruleset-audit.yml")
        step = self.reporter(data)
        step["run"] = step["run"].replace(
            "The %s ruleset audit failed", "The scheduled ruleset audit failed", 1
        )
        problems = self.failures(1, data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("still opens", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_does_not_hand_the_trigger_over_fails(self):
        data = self.shipped("ruleset-audit.yml")
        step = self.reporter(data)
        step["run"] = "\n".join(
            line for line in step["run"].splitlines() if "--trigger" not in line
        )
        problems = self.failures(1, data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("as --trigger", problems[0])


class DeadlineEscalationRule(unittest.TestCase):
    """The step that files one issue for a check past its deadline.

    Past the deadline the audit prints one `escalate: ` line instead of the notice, and the
    workflow turns those lines into a single issue. These cases drop the step, unguard it,
    and break each of the things that make it once rather than ninety-six times a day.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"
    SPEC = AUDIT["escalation"]

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def steps(self, data):
        return next(iter(data["jobs"].values()))["steps"]

    def escalator(self, data):
        return next(
            step
            for step in self.steps(data)
            if step.get("name")
            == "File one issue for a non-required check past its deadline"
        )

    def failures(self, data):
        quiet(check_workflows.check_scheduled_audit, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_step_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_step_files_nothing(self):
        data = self.shipped()
        self.steps(data).remove(self.escalator(data))
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step files the escalation", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_runs_on_a_failed_audit_fails(self):
        data = self.shipped()
        self.escalator(data)["if"] = "always()"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("instead of `if: success()`", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_files_per_run_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        # The branch that files, not the miss diagnostic above it: both open with the same
        # test, and only the one with a line after it files.
        step["run"] = step["run"].replace(
            'if [ -z "$number" ]; then\n', "if true; then\n", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ninety-six", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_never_closes_its_issue_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(
            'elif [ -n "$number" ]; then', "elif false; then", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never closes its issue", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_reads_a_staged_pass_fails(self):
        # `simulate_partial` replaces the log the audit wrote, so a step that reads it as a
        # judgment closes the deadline issue over a tip nothing judged.
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace("${{ inputs.simulate_partial }}", "", 1)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("would close the issue a real deadline filed", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_never_refreshes_an_open_body_fails(self):
        # The set of checks past the deadline can grow while the issue is open: a step that
        # files once and leaves the body alone names only the first of them.
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(
            'gh issue edit "$number" --body "$body"', "true", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("named nowhere a reader looks", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_never_records_a_repeated_run_fails(self):
        # A run that confirms the same bullets must still record its failure marker, or an
        # older clear can close the issue after the newer confirmation.
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = "\n".join(
            line
            for line in step["run"].splitlines()
            if check_workflows.ISSUE_BODY_MARKER_COMMENT not in line
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not record a repeated run", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_ignores_a_stopped_walk_fails(self):
        # A walk that stopped on its budget dated nothing past the deadline it stopped
        # short of, so the run's silence is not a clear and the issue has to stay open.
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(
            'if [ "$walk" = \'incomplete\' ]; then', "if false; then", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("stopped on the budget", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_does_not_read_the_walk_line_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace("s/^walk: ", "s/^NOTICE", 1)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("`walk: ` line", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_reads_another_line_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace("grep '^escalate: '", "grep '^NOTICE'")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("`escalate: ` lines the audit prints", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_lookup_that_reads_gh_s_short_page_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        # The lookups, not the diagnostic: the diagnostic reads the same page, and a step
        # whose lookup fell back to the 30-newest page files a second issue whether or not
        # the line printed after it says 1000.
        step["run"] = step["run"].replace(
            "number=$(gh issue list --state open --limit 1000",
            "number=$(gh issue list --state open --limit 30",
        )
        problems = self.failures(data)
        self.assertTrue(any("--limit 1000" in problem for problem in problems), problems)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_with_no_escalation_lookup_fails(self):
        # The limit check reads the lookups the step makes, so removing both assignments
        # would leave nothing to fail: `$number` is then empty on every run, and the branch
        # that files adds a new issue each time. The lookup has to be there before its
        # arguments can be judged.
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = "\n".join(
            line
            for line in step["run"].splitlines()
            if not line.lstrip().startswith("number=$(gh issue list")
        )
        problems = self.failures(data)
        self.assertTrue(
            any("makes no `gh issue list` lookup" in problem for problem in problems),
            problems,
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_without_a_token_fails(self):
        data = self.shipped()
        del self.escalator(data)["env"]["GH_TOKEN"]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not set `GH_TOKEN", problems[0])


class PullRequestBodyRule(unittest.TestCase):
    """The pull-request issue names the heads stalled now, not the ones it was filed for.

    The step filed one issue and left its body alone while that issue stayed open, so a
    second head to stall was named nowhere a reader looks. It rewrites the body when the
    bullets differ, and these cases hold that refresh in place.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def filer(self, data):
        steps = next(iter(data["jobs"].values()))["steps"]
        return next(
            step
            for step in steps
            if "pr-runs.log" in str(step.get("run") or "")
            and "issue create" in str(step.get("run") or "")
        )

    def failures(self, data):
        quiet(check_workflows.check_scheduled_audit, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_step_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_never_refreshes_an_open_body_fails(self):
        # A second head can stall while the issue is open: a step that files once and leaves
        # the body alone names only the first of them.
        data = self.shipped()
        step = self.filer(data)
        step["run"] = step["run"].replace(
            'gh issue edit "$number" --body "$body"', "true", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("named nowhere a reader looks", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_that_never_records_a_repeated_run_fails(self):
        data = self.shipped()
        step = self.filer(data)
        step["run"] = "\n".join(
            line
            for line in step["run"].splitlines()
            if check_workflows.ISSUE_BODY_MARKER_COMMENT not in line
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not record a repeated run", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_pr_drill_clear_without_pre_close_newer_report_check_fails(self):
        data = self.shipped()
        step = self.filer(data)
        marker = 'elif [ "$drilled" = \'true\' ]; then'
        self.assertIn(marker, step["run"])
        step["run"] = step["run"].replace(marker, "elif false; then", 1)
        problems = self.failures(data)
        self.assertIn(
            "pull-request drill clear closes the issue without the pre-close "
            "newer-report check",
            "\n".join(problems),
        )


class MainHealthStagingRule(unittest.TestCase):
    """Main-health staged drills share their handlers' policy and guard their outputs.

    A staging step that keeps an implicit `success()` is skipped when an earlier issue
    step fails, while its handler still runs under `!cancelled()` and reads the real log.
    Each handler also has to require its own staging step's outcome, and the real PR path
    has to require a successful watch and an explicit complete state before closing.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def failures(self, data):
        quiet(check_workflows.check_scheduled_audit, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    def step(self, data, name):
        return next(
            step
            for step in next(iter(data["jobs"].values()))["steps"]
            if step.get("name") == name
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_drills_pass(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_staging_step_without_the_audit_success_policy_fails(self):
        stages = (
            ("Stage a partial judgment for the closer", "simulate_partial"),
            ("Stage an escalation for the deadline issue", "simulate_escalation"),
            ("Stage a cut walk for the deadline issue", "simulate_cut_walk"),
            ("Stage a stalled head for the pull-request issue", "simulate_pr_stall"),
            ("Stage a clear for the pull-request issue", "simulate_pr_clear"),
            ("Stage a stopped dispatcher for the issue step", "simulate_dispatcher"),
        )
        for name, input_name in stages:
            with self.subTest(step=name):
                check_workflows.problems.clear()
                data = self.shipped()
                self.step(data, name)["if"] = "${{ inputs.%s }}" % input_name
                problems = self.failures(data)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("does not run under the same `!cancelled()`", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_handler_that_does_not_require_its_staging_step_fails(self):
        cases = (
            (
                "Close the audit issue when the audit passes",
                " && (!inputs.simulate_partial || steps.stage_partial.outcome == 'success')",
                "",
                "does not require steps.stage_partial.outcome == 'success'",
            ),
            (
                "File one issue for a non-required check past its deadline",
                "(!inputs.simulate_escalation || steps.stage_escalation.outcome == 'success')",
                "!inputs.simulate_escalation",
                "does not require steps.stage_escalation.outcome == 'success'",
            ),
            (
                "File one issue for a head with no Actions run",
                "(!inputs.simulate_pr_stall || steps.stage_pr_stall.outcome == 'success')",
                "!inputs.simulate_pr_stall",
                "does not require steps.stage_pr_stall.outcome == 'success'",
            ),
            (
                "File or close the dispatcher issue",
                "(inputs.simulate_dispatcher && steps.stage_dispatcher.outcome == 'success')",
                "inputs.simulate_dispatcher",
                "does not require steps.stage_dispatcher.outcome == 'success'",
            ),
        )
        for name, old, new, expected in cases:
            with self.subTest(step=name):
                check_workflows.problems.clear()
                data = self.shipped()
                step = self.step(data, name)
                self.assertIn(old, step["if"])
                step["if"] = step["if"].replace(old, new, 1)
                problems = self.failures(data)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(expected, problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_real_pr_handler_without_the_watch_outcome_fails(self):
        data = self.shipped()
        step = self.step(data, "File one issue for a head with no Actions run")
        old = "(inputs.simulate_pr_stall || inputs.simulate_pr_clear || steps.pr_watch.outcome == 'success')"
        self.assertIn(old, step["if"])
        step["if"] = step["if"].replace(
            old, "(inputs.simulate_pr_stall || inputs.simulate_pr_clear)", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not require steps.pr_watch.outcome == 'success'", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_pr_handler_without_an_explicit_complete_state_fails(self):
        data = self.shipped()
        step = self.step(data, "File one issue for a head with no Actions run")
        old = "if [ \"$state\" != 'complete' ]; then"
        self.assertIn(old, step["run"])
        step["run"] = step["run"].replace(
            old, "if [ \"$state\" = 'incomplete' ]; then", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("explicit `state: complete` check", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_body_builder_that_wraps_the_run_marker_fails(self):
        cases = (
            (
                "File one issue for a non-required check past its deadline",
                "The lines came from %s, which is where the checks behind them are read.\\n\\n%s'",
                "The lines came from %s, which is where the checks behind them are read.\\n\\n<!-- failure-report: %s -->'",
            ),
            (
                "File one issue for a head with no Actions run",
                "approves it on the Checks page of the pull request.\\n\\n%s'",
                "approves it on the Checks page of the pull request.\\n\\n<!-- failure-report: %s -->'",
            ),
        )
        for name, old, new in cases:
            with self.subTest(step=name):
                check_workflows.problems.clear()
                data = self.shipped()
                step = self.step(data, name)
                self.assertIn(old, step["run"])
                step["run"] = step["run"].replace(old, new, 1)
                problems = self.failures(data)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("wraps `$run_marker`", problems[0])


class ReadAfterCloseHelper(unittest.TestCase):
    """The post-close helper checks reopen before posting its recovery comment.

    When reopening fails the helper logs that failure, posts no comment that claims the
    issue is open again, and returns nonzero; a failed recovery comment also returns
    nonzero. Both leave `close_failed` set so the closer exits after its cleanup.
    """

    def run_helper(self, fail_reopen=False, fail_comment=False):
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash is not installed")
        with tempfile.TemporaryDirectory() as directory:
            log = pathlib.Path(directory, "gh.log")
            script = (
                "set -o errexit\n"
                "run_url='https://github.com/example/repo/actions/runs/100'\n"
                "read_runs() { return 1; }\n"
                "gh() {\n"
                '  printf \'%s\\n\' "$*" >> "$GH_LOG"\n'
                '  if [ "$1 $2" = "issue reopen" ]; then return "${REOPEN_STATUS:-0}"; fi\n'
                '  if [ "$1 $2" = "issue comment" ]; then return "${COMMENT_STATUS:-0}"; fi\n'
                "  return 0\n"
                "}\n"
                + "\n".join(check_workflows.ISSUE_READ_AFTER_CLOSE_LINES)
                + "\nif read_after_close 42; then echo ok; else echo failed; fi\n"
            )
            env = os.environ.copy()
            env["GH_LOG"] = str(log)
            env["REOPEN_STATUS"] = "1" if fail_reopen else "0"
            env["COMMENT_STATUS"] = "1" if fail_comment else "0"
            # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
            result = subprocess.run(
                [bash, "--noprofile", "--norc", "-c", script],
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            lines = log.read_text(encoding="utf-8").splitlines()
            return result.stdout, lines

    def test_a_failed_reopen_logs_and_returns_nonzero_without_a_comment(self):
        stdout, lines = self.run_helper(fail_reopen=True)
        self.assertIn("failed", stdout)
        self.assertIn("could not reopen issue #42", stdout)
        self.assertIn("issue reopen 42", lines)
        self.assertFalse([line for line in lines if line.startswith("issue comment")])

    def test_a_failed_recovery_comment_logs_and_returns_nonzero(self):
        stdout, lines = self.run_helper(fail_comment=True)
        self.assertIn("failed", stdout)
        self.assertIn("could not post the recovery comment", stdout)
        self.assertIn("issue reopen 42", lines)
        self.assertTrue([line for line in lines if line.startswith("issue comment")])

    def test_a_successful_recovery_still_returns_nonzero(self):
        stdout, lines = self.run_helper()
        self.assertIn("failed", stdout)
        self.assertIn("issue reopen 42", lines)
        self.assertTrue([line for line in lines if line.startswith("issue comment")])


class KeyDriftClosedResolution(unittest.TestCase):
    """A key-drift pass records on the matching closed issue when none is open."""

    LABEL = ".github/workflows/key-drift-audit.yml"

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_pass_with_no_open_issue_resolves_closed_real_and_drill_issues(self):
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash is not installed")
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        job = next(iter(data["jobs"].values()))
        closer = next(
            step
            for step in job["steps"]
            if step.get("name") == "Close the audit issue when the audit passes"
        )
        script = closer["run"]
        for expression, value in (
            ("${{ github.run_id }}", "102"),
            ("${{ github.run_attempt }}", "1"),
            ("${{ github.server_url }}", "https://github.com"),
            ("${{ github.repository }}", "example/repo"),
        ):
            script = script.replace(expression, value)
        real_title = job["env"]["AUDIT_ISSUE"]
        drill_title = job["env"]["AUDIT_DRILL_ISSUE"]
        with tempfile.TemporaryDirectory() as directory:
            log = pathlib.Path(directory, "gh.log")
            fake_gh = (
                "gh() {\n"
                '  printf \'%s\\n\' "$*" >> "$GH_LOG"\n'
                '  if [ "$1 $2" = "issue list" ]; then\n'
                '    case "$*" in *"--state closed"*) ;; *) return 0 ;; esac\n'
                '    if printf \'%s\' "$*" | grep -Fq -- "$REAL_TITLE"; then printf \'42\\n\'; return 0; fi\n'
                '    if printf \'%s\' "$*" | grep -Fq -- "$DRILL_TITLE"; then printf \'43\\n\'; return 0; fi\n'
                "  fi\n"
                "  return 0\n"
                "}\n"
            )
            env = os.environ.copy()
            env["GH_LOG"] = str(log)
            env["REAL_TITLE"] = real_title
            env["DRILL_TITLE"] = drill_title
            env["AUDIT_ISSUE"] = real_title
            env["AUDIT_DRILL_ISSUE"] = drill_title
            env["OBSERVED_AT"] = "1797683696"
            # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
            result = subprocess.run(
                [bash, "--noprofile", "--norc", "-c", fake_gh + script],
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=5,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = log.read_text(encoding="utf-8")
            lines = text.splitlines()
        comments = [line for line in lines if line.startswith("issue comment ")]
        self.assertTrue(any(line.startswith("issue comment 42 ") for line in comments), comments)
        self.assertTrue(any(line.startswith("issue comment 43 ") for line in comments), comments)
        self.assertRegex(
            text,
            r"<!-- resolution: https://github\.com/example/repo/actions/runs/102 "
            r"attempt=1 at=[0-9]+ -->",
        )
        self.assertEqual(
            len(
                re.findall(
                    r"<!-- resolution: https://github\.com/example/repo/actions/runs/102 "
                    r"attempt=1 at=[0-9]+ -->",
                    text,
                )
            ),
            2,
            text,
        )
        self.assertFalse([line for line in lines if line.startswith("issue close ")])
        self.assertFalse([line for line in lines if line.startswith("issue reopen ")])


class CloserClaimRule(unittest.TestCase):
    """The main-health closer says every check passed only when it judged every check.

    A passing run can leave a required context queued or missing inside the grace window,
    and the closer used to say "every required check on the tip of main passed" for those
    runs too. The audit's last line now says which judgment it reached, and these cases
    hold the stronger sentence inside the branch for a complete one.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"
    COMPLETE = '"$state" = \'complete\''
    PARTIAL = "no required check on the tip of main had concluded in a failure state"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def failures(self, data):
        quiet(check_workflows.check_audit_wording, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    def closer(self, data):
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "issue close" in str(step.get("run") or "")
            and "success" in str(step.get("if") or "")
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_closer_splits_on_the_state(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_never_reads_the_log_fails(self):
        data = self.shipped()
        step = self.closer(data)
        step["run"] = "\n".join(
            line for line in step["run"].splitlines() if "main-health.log" not in line
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never reads main-health.log", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_claims_every_check_passed_unconditionally_fails(self):
        data = self.shipped()
        step = self.closer(data)
        self.assertIn(self.COMPLETE, step["run"])
        step["run"] = step["run"].replace(
            f"if [ {self.COMPLETE} ]; then", "if true; then", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer branches", problems[0])
        self.assertIn('"$state"', problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_drops_the_weaker_sentence_fails(self):
        data = self.shipped()
        step = self.closer(data)
        self.assertIn(self.PARTIAL, step["run"])
        step["run"] = step["run"].replace(
            self.PARTIAL, "nothing on the tip of main is red", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer prints", problems[0])
        self.assertIn("still pending or missing", problems[0])


class PartialCloserRule(unittest.TestCase):
    """The staged drill that reaches the main-health closer's weaker sentence.

    A settled `main` cannot pass with a required context still queued inside the grace
    window, so the drill stages the state: one step, gated on its own dispatch input, that
    runs after the audit and replaces the log the closer reads with a canned partial
    judgment. These cases drop it, move it, break it, and strip the closer's honest prefix.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"
    SPEC = AUDIT["drill"]["partial"]

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def steps(self, data):
        return next(iter(data["jobs"].values()))["steps"]

    def staging(self, data):
        return next(
            step
            for step in self.steps(data)
            if self.SPEC["marker"] in str(step.get("run") or "")
        )

    def closer(self, data):
        return next(
            step
            for step in self.steps(data)
            if "issue close" in str(step.get("run") or "")
            and "success" in str(step.get("if") or "")
        )

    def audit_failures(self, data):
        quiet(check_workflows.check_scheduled_audit, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    def wording_failures(self, data):
        quiet(check_workflows.check_audit_wording, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_drill_passes(self):
        data = self.shipped()
        self.assertEqual(self.audit_failures(data), [])
        check_workflows.problems.clear()
        self.assertEqual(self.wording_failures(data), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_staging_step_fails(self):
        data = self.shipped()
        self.steps(data).remove(self.staging(data))
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is never exercised", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_staging_step_a_schedule_reaches_fails(self):
        data = self.shipped()
        del self.staging(data)["if"]
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not gated on inputs.simulate_partial", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_staging_step_that_fails_the_job_fails(self):
        data = self.shipped()
        self.staging(data)["run"] += "\nexit 1"
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("fails the job", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_staging_step_writing_another_log_fails(self):
        data = self.shipped()
        self.staging(data)["run"] = self.staging(data)["run"].replace(
            "> main-health.log", "> staged.log"
        )
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write main-health.log", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_staging_step_writing_a_complete_state_fails(self):
        data = self.shipped()
        self.staging(data)["run"] = self.staging(data)["run"].replace(
            "state: partial", "state: complete"
        )
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("writes no `state: partial` line", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_staging_step_before_the_audit_fails(self):
        # Before the audit, the log the closer reads is the tip's own judgment again, and the
        # drill silently stops reaching the sentence it exists for.
        data = self.shipped()
        staging = self.staging(data)
        self.steps(data).remove(staging)
        self.steps(data).insert(0, staging)
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("before the step running", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_audit_gated_on_the_partial_input_fails(self):
        data = self.shipped()
        for step in self.steps(data):
            if self.AUDIT["script"] in str(step.get("run") or ""):
                step["if"] = "${{ inputs.simulate_partial }}"
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is gated on inputs.simulate_partial", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_an_undeclared_partial_input_fails(self):
        data = self.shipped()
        del data["on"]["workflow_dispatch"]["inputs"]["simulate_partial"]
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("declares no 'simulate_partial' input", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_partial_input_defaulting_to_true_fails(self):
        data = self.shipped()
        data["on"]["workflow_dispatch"]["inputs"]["simulate_partial"]["default"] = True
        problems = self.audit_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("input defaults to True instead of false", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_without_the_drill_branch_fails(self):
        data = self.shipped()
        step = self.closer(data)
        step["run"] = "\n".join(
            line for line in step["run"].splitlines() if "simulate_partial" not in line
        )
        problems = self.wording_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never reads inputs.simulate_partial", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_drops_the_honest_sentence_fails(self):
        data = self.shipped()
        step = self.closer(data)
        step["run"] = step["run"].replace(
            self.SPEC["honest"], "was drilled", 1
        )
        problems = self.wording_failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("inside the branch inputs.simulate_partial selects", problems[0])


class DeadlineDrillRule(unittest.TestCase):
    """The drills that stage the deadline step's two outcomes.

    A settled `main` neither escalates a check nor stops its walk, so the last step's
    filing and its cut-walk guard are only ever reached by a real deadline. Two drills
    stage the log it reads: one writes an `escalate: ` line so the step files its issue,
    the other writes a `walk: incomplete` line with no escalation, so the step must leave
    that issue open. These cases drop each, move each before the audit, break each,
    unguard each, and strip the step's drill title and its cleanup.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"
    FILE = AUDIT["drill"]["deadline"]["file"]
    CUT = AUDIT["drill"]["deadline"]["cut"]
    TITLE = AUDIT["drill"]["deadline"]["title"]
    CHOICE = 'DEADLINE_ISSUE="$%s"' % TITLE

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def steps(self, data):
        return next(iter(data["jobs"].values()))["steps"]

    def staging(self, data, spec):
        return next(
            step
            for step in self.steps(data)
            if spec["marker"] in str(step.get("run") or "")
        )

    def escalator(self, data):
        return next(
            step
            for step in self.steps(data)
            if "DEADLINE_ISSUE" in (step.get("env") or {})
        )

    def failures(self, data):
        quiet(check_workflows.check_scheduled_audit, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_drills_pass(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_escalation_drill_fails(self):
        data = self.shipped()
        self.steps(data).remove(self.staging(data, self.FILE))
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never exercised", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_dropped_cut_walk_drill_fails(self):
        data = self.shipped()
        self.steps(data).remove(self.staging(data, self.CUT))
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("keeps the deadline issue open", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_cut_walk_drill_a_schedule_reaches_fails(self):
        data = self.shipped()
        self.staging(data, self.CUT)["if"] = "${{ true }}"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not gated on inputs.simulate_cut_walk", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_an_escalation_drill_writing_another_log_fails(self):
        data = self.shipped()
        step = self.staging(data, self.FILE)
        step["run"] = step["run"].replace("> main-health.log", "> staged.log")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write main-health.log", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_cut_walk_drill_writing_no_walk_line_fails(self):
        # Without the line, the step reads the audit's own verdict, which on a stable main
        # escalates nothing and closes the deadline issue: the guard goes untested.
        data = self.shipped()
        step = self.staging(data, self.CUT)
        step["run"] = step["run"].replace("walk: incomplete", "walk: done")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("writes no `walk: incomplete` line", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_an_escalation_drill_that_fails_the_job_fails(self):
        data = self.shipped()
        self.staging(data, self.FILE)["run"] += "\nexit 1"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("fails the job", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_cut_walk_drill_before_the_audit_fails(self):
        # Before the audit, the tip's real judgment overwrites the staged walk line, and the
        # drill silently stops reaching the guard it exists for.
        data = self.shipped()
        step = self.staging(data, self.CUT)
        self.steps(data).remove(step)
        self.steps(data).insert(0, step)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("before the step running", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_audit_gated_on_the_cut_walk_input_fails(self):
        data = self.shipped()
        for step in self.steps(data):
            if self.AUDIT["script"] in str(step.get("run") or ""):
                step["if"] = "${{ inputs.simulate_cut_walk }}"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is gated on inputs.simulate_cut_walk", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_an_undeclared_escalation_input_fails(self):
        data = self.shipped()
        del data["on"]["workflow_dispatch"]["inputs"]["simulate_escalation"]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("declares no 'simulate_escalation' input", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_cut_walk_input_defaulting_to_true_fails(self):
        data = self.shipped()
        data["on"]["workflow_dispatch"]["inputs"]["simulate_cut_walk"]["default"] = True
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("input defaults to True instead of false", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_step_without_the_drill_title_fails(self):
        data = self.shipped()
        del self.escalator(data)["env"][self.TITLE]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("sets no DEADLINE_DRILL_ISSUE", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_title_chosen_after_the_lookup_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(self.CHOICE + "\n", "", 1)
        step["run"] = step["run"].replace(
            "          number=$(gh issue list",
            "          " + self.CHOICE + "\n          number=$(gh issue list",
            1,
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("before it looks the issue up", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_title_without_a_branch_on_both_inputs_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(
            "${{ inputs.simulate_cut_walk }}", "${{ inputs.simulate_drift }}", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("without a branch on the drill inputs", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_issue_never_closed_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        run = step["run"]
        cut = run.index("# A drill's issue is closed")
        tail = run[run.rindex(check_workflows.ISSUE_CLOSE_FAILED_TEST) :]
        step["run"] = run[:cut].rstrip("\n") + "\n" + tail
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("chooses DEADLINE_DRILL_ISSUE once", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_title_chosen_with_no_close_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        lines = step["run"].splitlines()
        at = next(
            i
            for i, line in enumerate(lines)
            if line.lstrip().startswith("close_comment=$(printf")
            and "A drill's issue is closed by the next successful run" in line
        )
        close_at = next(
            i for i in range(at + 1, len(lines)) if lines[i].strip() == check_workflows.ISSUE_CLOSE
        )
        del lines[close_at]
        step["run"] = "\n".join(lines)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("last without closing it", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_cleanup_a_drill_run_reaches_fails(self):
        # Without the guard, one dispatch ends the issue the other has to leave open.
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace('if [ -z "$drilled" ]; then', "if true; then")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("keeps a drill run out", problems[0])

class DrillIssueRule(unittest.TestCase):
    """A drill must not file under, or close, the issue a real finding is filed in.

    All three drills and the reporter share one workflow, and before this rule they shared
    one issue title: a `simulate_failure` or `simulate_drift` dispatch while `main` was red
    replaced the body of the open finding with canned text, and the `simulate_partial` pass
    that followed closed it, ending a fault nobody had fixed. The drill therefore files
    under a title of its own, chosen inside its input's branch and before the lookup, and
    the closer chooses it again for a pass that is not a drill so a drilled issue does not
    outlive it. These cases drop the title, merge it into the real one, unguard each
    choice, and remove the closer's second lookup.
    """

    AUDIT = check_workflows.SCHEDULED_AUDITS[2]
    LABEL = ".github/workflows/main-health-audit.yml"
    TITLE = check_workflows.DRILL_TITLE
    REAL = "Main health: a required check on main concluded in a failure state"

    def setUp(self):
        check_workflows.problems.clear()

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def failures(self, data, sources=None):
        quiet(
            check_workflows.check_scheduled_audit,
            self.LABEL,
            data,
            self.AUDIT,
            sources=sources,
        )
        return check_workflows.problems

    def body(self):
        return (pathlib.Path(__file__).resolve().parent / "main-health-issue.sh").read_text(
            encoding="utf-8"
        )

    def sources(self, body):
        return {
            "Tools/main-health-issue.sh": body,
            "Tools/test_main_health_issue.py": (
                pathlib.Path(__file__).resolve().parent / "test_main_health_issue.py"
            ).read_text(encoding="utf-8"),
        }

    def steps(self, data):
        return next(iter(data["jobs"].values()))["steps"]

    def reporter(self, data):
        return next(
            step
            for step in self.steps(data)
            if "gh issue" in str(step.get("run") or "")
            and "failure" in str(step.get("if") or "")
        )

    def closer(self, data):
        return next(
            step
            for step in self.steps(data)
            if "issue close" in str(step.get("run") or "")
            and "success" in str(step.get("if") or "")
        )

    def job_env(self, data):
        return next(iter(data["jobs"].values()))["env"]

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_drill_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_missing_drill_title_fails(self):
        data = self.shipped()
        del self.job_env(data)[self.TITLE]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"the job defines no {self.TITLE}", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_title_equal_to_the_real_one_fails(self):
        # One title for both is the fault this rule exists for: the drill would rewrite the
        # finding's body and the staged pass would close it.
        data = self.shipped()
        self.job_env(data)[self.TITLE] = self.REAL
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the same title as AUDIT_ISSUE", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_that_drops_the_drill_title_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        step["run"] = step["run"].replace(
            'if [ "${{ inputs.simulate_failure }}" = \'true\' ] || '
            '[ "${{ inputs.simulate_drift }}" = \'true\' ]; then\n'
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "fi\n",
            "",
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the reporter chooses", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_that_chooses_the_drill_title_on_every_run_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        step["run"] = step["run"].replace(
            'if [ "${{ inputs.simulate_failure }}" = \'true\' ] || '
            '[ "${{ inputs.simulate_drift }}" = \'true\' ]; then\n'
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "fi\n",
            'AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n',
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("outside the branch inputs.simulate_failure selects", problems[0])

    def reporter_block(self):
        return (
            'if [ "${{ inputs.simulate_failure }}" = \'true\' ] || '
            '[ "${{ inputs.simulate_drift }}" = \'true\' ]; then\n'
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "fi\n"
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_guard_flipped_to_false_fails(self):
        # A comparison flipped to 'false' still names its input and still opens the branch,
        # and every real failure would replace the drill's issue instead of the finding's.
        data = self.shipped()
        step = self.reporter(data)
        block = self.reporter_block()
        self.assertIn(block, step["run"])
        step["run"] = step["run"].replace(
            block, block.replace(" = 'true'", " = 'false'", 1), 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("drill guard is not the drill inputs tested for 'true'", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_guard_that_is_always_true_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        block = self.reporter_block()
        self.assertIn(block, step["run"])
        step["run"] = step["run"].replace(
            block, "if [ 1 = 1 ] || " + block[len("if ") :], 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("drill guard is not the drill inputs tested for 'true'", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_reporter_guard_reading_another_input_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        block = self.reporter_block()
        self.assertIn(block, step["run"])
        step["run"] = step["run"].replace(
            block,
            block.replace("inputs.simulate_failure", "inputs.simulate_other", 1),
            1,
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("outside the branch inputs.simulate_failure selects", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_body_promising_a_run_without_the_input_fails(self):
        # The staged pass carries an input and closes the drill's issue, so the old promise
        # named a run that may never come. The sentences live in the body script.
        body = self.body()
        self.assertIn("and the next run that passes closes it.", body)
        self.assertIn("A run that passes closes this issue.", body)
        body = body.replace(
            "and the next run that passes closes it.",
            "and the next run without the input closes it.",
        ).replace(
            "A run that passes closes this issue.",
            "The next run without it closes this issue.",
        )
        problems = self.failures(self.shipped(), sources=self.sources(body))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("carries an input and closes it too", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_body_that_stops_naming_a_passing_run_fails(self):
        body = self.body()
        self.assertIn("and the next run that passes closes it.", body)
        self.assertIn("A run that passes closes this issue.", body)
        body = body.replace(
            "and the next run that passes closes it.", "and a later run closes it."
        ).replace(
            "A run that passes closes this issue.", "A later run closes this issue."
        )
        problems = self.failures(self.shipped(), sources=self.sources(body))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not say that a passing run closes", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_comment_carrying_the_sentence_does_not_stand_in_for_the_body(self):
        # The words in a comment or another branch must not satisfy the check for the
        # branch that composes the drill's body.
        body = self.body()
        self.assertIn("A run that passes closes this issue.", body)
        body = "# A run that passes closes this issue.\n" + body.replace(
            "A run that passes closes this issue.", "A later run closes this issue."
        )
        problems = self.failures(self.shipped(), sources=self.sources(body))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not say that a passing run closes", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_staged_pass_guard_flipped_to_false_fails(self):
        # Flipped, the staged pass chooses the real title and closes the finding's issue.
        data = self.shipped()
        step = self.closer(data)
        opener = 'if [ "${{ inputs.simulate_partial }}" = \'true\' ]; then'
        self.assertIn(opener, step["run"])
        step["run"] = step["run"].replace(
            opener, opener.replace("true", "false", 1), 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("staged-pass guard is not", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_staged_pass_guard_that_is_always_true_fails(self):
        # Always true, every pass closes the drill's issue and leaves the finding's open.
        data = self.shipped()
        step = self.closer(data)
        opener = 'if [ "${{ inputs.simulate_partial }}" = \'true\' ]; then'
        self.assertIn(opener, step["run"])
        step["run"] = step["run"].replace(
            opener, "if [ 1 = 1 ] || " + opener[len("if ") :], 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("staged-pass guard is not", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_drops_the_drill_title_fails(self):
        data = self.shipped()
        step = self.closer(data)
        step["run"] = step["run"].replace(
            'if [ "${{ inputs.simulate_partial }}" = \'true\' ]; then\n'
            '  echo "::notice::the main health audit was drilled with '
            'simulate_partial: no check was judged, and this step closes only the drill\'s '
            'issue"\n'
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "  drilled='true'\n"
            "fi\n",
            "",
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the closer chooses", problems[0])
        self.assertIn("staged pass would close", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_chooses_it_after_the_lookup_fails(self):
        data = self.shipped()
        step = self.closer(data)
        run = step["run"]
        block = (
            'if [ "${{ inputs.simulate_partial }}" = \'true\' ]; then\n'
            '  echo "::notice::the main health audit was drilled with '
            'simulate_partial: no check was judged, and this step closes only the drill\'s '
            'issue"\n'
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "  drilled='true'\n"
            "fi\n"
        )
        lookup = next(line for line in run.splitlines() if "gh issue list" in line)
        self.assertIn(block, run)
        # Moved below the lookup: the title would be chosen after the issue it names was
        # already found, so a staged pass would still close the real one.
        step["run"] = run.replace(block, "", 1).replace(
            lookup + "\n", lookup + "\n" + block, 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("only after the lookup", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_closer_that_leaves_the_drill_issue_open_fails(self):
        data = self.shipped()
        step = self.closer(data)
        run = step["run"]
        cleanup = run[run.index('if [ -z "$drilled" ]; then') :]
        self.assertIn('AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"', cleanup)
        step["run"] = run.replace(
            cleanup,
            cleanup.replace('  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n', ""),
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("stays open", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_second_lookup_that_is_not_the_pinned_line_fails(self):
        # The closer's two lookups are allowed only because both are the pinned line: one
        # without the --limit 1000 falls off the 30-newest page and closes nothing.
        data = self.shipped()
        step = self.closer(data)
        pinned = check_workflows.ISSUE_LOOKUP
        step["run"] = step["run"].replace(
            pinned, pinned.replace("--limit 1000", "--limit 30"), 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("must find the issue through exactly one", problems[0])


class CommentAuditDrillIssueRule:
    """The same separation for the audits that comment onto the finding's issue.

    A pin, ruleset or verify-release drill fails on purpose, so it reaches the reporter a
    real fault reaches. With one title, a drill dispatch while a fault was really open
    added its canned reading to the thread that finding is repaired from, and one that ran
    with nothing open filed the finding's issue under drill text that a later real failure
    then commented on. Each drill therefore has a title of its own; the closer closes one it
    left behind on a later pass. These cases are the ways that wiring can go quiet.
    """

    INDEX = 0
    LABEL = ".github/workflows/pin-audit.yml"
    REAL = "Pin audit: a pin no longer matches its release"

    @property
    def AUDIT(self):
        return check_workflows.SCHEDULED_AUDITS[self.INDEX]

    TITLE = check_workflows.DRILL_TITLE

    def setUp(self):
        check_workflows.problems.clear()

    def drill_inputs(self):
        spec = self.AUDIT["drill"]
        names = [spec["input"]]
        if spec.get("drift"):
            names.append(spec["drift"]["input"])
        for shape in (spec.get("shapes") or {}).values():
            names.append(shape["input"])
        return names

    def guard(self, names=None):
        return " || ".join(
            '[ "${{ inputs.' + name + ' }}" = \'true\' ]'
            for name in (names if names is not None else self.drill_inputs())
        )

    def block(self, names=None):
        return (
            f"if {self.guard(names)}; then\n"
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "fi\n"
        )

    def always_true_block(self, names=None):
        """The drill guard with an always-true test ahead of it, every input still named."""
        return (
            f"if [ 1 = 1 ] || {self.guard(names)}; then\n"
            '  AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            "fi\n"
        )

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:
            data["on"] = data.pop(True)
        return data

    def failures(self, data):
        quiet(check_workflows.check_scheduled_audit, self.LABEL, data, self.AUDIT)
        return check_workflows.problems

    def steps(self, data):
        return next(iter(data["jobs"].values()))["steps"]

    def reporter(self, data):
        return next(
            step
            for step in self.steps(data)
            if "gh issue" in str(step.get("run") or "")
            and "failure" in str(step.get("if") or "")
        )

    def closer(self, data):
        return next(
            step
            for step in self.steps(data)
            if "issue close" in str(step.get("run") or "")
            and "success" in str(step.get("if") or "")
        )

    def job_env(self, data):
        return next(iter(data["jobs"].values()))["env"]

    def test_the_shipped_drill_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    def test_a_missing_drill_title_fails(self):
        data = self.shipped()
        del self.job_env(data)[self.TITLE]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"the job defines no {self.TITLE}", problems[0])

    def test_a_drill_title_equal_to_the_real_one_fails(self):
        data = self.shipped()
        self.job_env(data)[self.TITLE] = self.REAL
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the same title as AUDIT_ISSUE", problems[0])

    def test_a_reporter_with_no_choice_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        block = self.block()
        self.assertIn(block, step["run"])
        step["run"] = step["run"].replace(block, "fi\n", 1)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the reporter chooses", problems[0])

    def test_a_reporter_that_chooses_it_on_every_run_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        block = self.block()
        self.assertIn(block, step["run"])
        step["run"] = step["run"].replace(
            block, 'AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n', 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            f"outside the branch inputs.{self.drill_inputs()[0]} selects", problems[0]
        )

    def test_a_guard_flipped_to_false_fails(self):
        # A comparison flipped to 'false' still names the input and still opens the branch,
        # and every real failure would file under the drill's title.
        data = self.shipped()
        step = self.reporter(data)
        good = self.block()
        self.assertIn(good, step["run"])
        step["run"] = step["run"].replace(
            good, good.replace(" = 'true'", " = 'false'", 1), 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("drill guard is not the drill inputs tested for 'true'", problems[0])

    def test_a_guard_that_is_always_true_fails(self):
        data = self.shipped()
        step = self.reporter(data)
        good = self.block()
        self.assertIn(good, step["run"])
        step["run"] = step["run"].replace(good, self.always_true_block(), 1)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("drill guard is not the drill inputs tested for 'true'", problems[0])

    def test_a_guard_reading_another_input_fails(self):
        # The other audit's input name still opens a branch and still looks like a drill
        # guard, but this audit's drill input is no longer what chooses the title.
        data = self.shipped()
        step = self.reporter(data)
        good = self.block()
        missed = self.drill_inputs()[0]
        self.assertIn(good, step["run"])
        step["run"] = step["run"].replace(
            good, good.replace("inputs." + missed, "inputs.simulate_other"), 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"outside the branch inputs.{missed} selects", problems[0])

    def test_a_closer_that_leaves_the_drill_issue_fails(self):
        data = self.shipped()
        step = self.closer(data)
        run = step["run"]
        cut = run.rindex('AUDIT_ISSUE="$AUDIT_DRILL_ISSUE"')
        tail = run[run.rindex(check_workflows.ISSUE_CLOSE_FAILED_TEST) :]
        step["run"] = run[:cut].rstrip("\n") + "\n" + tail
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never chooses", problems[0])

    def test_a_closer_that_chooses_it_before_the_real_close_fails(self):
        data = self.shipped()
        step = self.closer(data)
        run = step["run"]
        cut = run.index("# A drill's issue is closed")
        tail_at = run.rindex(check_workflows.ISSUE_CLOSE_FAILED_TEST)
        cleanup = run[cut:tail_at]
        tail = run[tail_at:]
        head = run[:cut]
        anchor = head.index(LOOKUP)
        start = head.rindex("\n", 0, anchor) + 1
        step["run"] = (
            check_workflows.ISSUE_CLOSE_FAILED_INIT
            + "\n"
            + head[:start]
            + cleanup.rstrip("\n")
            + "\n"
            + head[start:].rstrip("\n")
            + "\n"
            + tail
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("before the first close", problems[0])


class PinAuditDrillIssueRule(CommentAuditDrillIssueRule, unittest.TestCase):
    INDEX = 0
    LABEL = ".github/workflows/pin-audit.yml"
    REAL = "Pin audit: a pin no longer matches its release"


class RulesetAuditDrillIssueRule(CommentAuditDrillIssueRule, unittest.TestCase):
    INDEX = 1
    LABEL = ".github/workflows/ruleset-audit.yml"
    REAL = "Ruleset audit: the stored ruleset no longer requires the checks main pins"

    def test_a_guard_that_misses_one_drill_fails(self):
        # The ruleset has four drills and one reporter: three guarded and the fourth not
        # would leave that one commenting into a real drift's issue.
        data = self.shipped()
        step = self.reporter(data)
        block = self.block()
        self.assertIn(block, step["run"])
        step["run"] = step["run"].replace(
            block, self.block(["simulate_failure"]), 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("outside the branch inputs.simulate_drift selects", problems[0])


class VerifyAuditDrillIssueRule(CommentAuditDrillIssueRule, unittest.TestCase):
    INDEX = 3
    LABEL = ".github/workflows/verify-release-audit.yml"
    REAL = "Verify release audit: a published release has no green verification"


class SharedChecksRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def commands(self):
        return [
            needle for _, needles in check_workflows.MACOS_CHECKS for needle in needles
        ]

    def failures(self, on=None, commands=None):
        if commands is None:
            commands = self.commands()
        steps = [{"run": command} for command in commands]
        data = {
            "on": {"workflow_call": None} if on is None else on,
            "jobs": {"checks": {"runs-on": "ubuntu-latest", "steps": steps}},
        }
        quiet(check_workflows.check_shared_checks, "core-checks.yml", data)
        return check_workflows.problems

    def test_callable_workflow_with_every_check_passes(self):
        self.assertEqual(self.failures(), [])

    def test_missing_workflow_call_fails(self):
        problems = self.failures(on={"schedule": [{"cron": "17 5 * * *"}]})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no on: workflow_call trigger", problems[0])

    def test_emptied_steps_fail_every_check(self):
        problems = self.failures(commands=[])
        self.assertEqual(len(problems), 6, problems)
        self.assertTrue(
            any("python Tools/test_injection.py" in problem for problem in problems),
            problems,
        )

    def test_a_dropped_check_fails(self):
        commands = [c for c in self.commands() if c != "python Tools/test_parity.py"]
        problems = self.failures(commands=commands)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("python Tools/test_parity.py", problems[0])

    def test_a_dropped_syntax_command_fails(self):
        commands = [
            c for c in self.commands() if c != "node --check installers/cli.js"
        ]
        problems = self.failures(commands=commands)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the syntax checks", problems[0])


class MacOSOutsideGateRule(unittest.TestCase):
    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data, macos_name=None):
        quiet(check_workflows.check_macos_outside_gate, "ci.yml", data, macos_name)
        return check_workflows.problems

    def workflow(self, runner="ubuntu-latest", uses=None, step_uses=None, matrix=None,
                 on=None):
        if uses:
            job = {"uses": uses}
        else:
            steps = [{"run": "python Tools/check-counts.py"}]
            if step_uses:
                steps = [{"uses": step_uses}]
            job = {"runs-on": runner, "steps": steps}
            if matrix is not None:
                job["strategy"] = {"matrix": matrix}
        data = {"jobs": {"validate": job}}
        if on is not None:
            data["on"] = on
        return data

    def assert_fails(self, data, expected, macos_name=None):
        problems = self.failures(data, macos_name)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_linux_job_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_windows_job_passes(self):
        self.assertEqual(self.failures(self.workflow(runner="windows-latest")), [])

    def test_job_calling_the_macos_workflow_fails(self):
        self.assert_fails(
            self.workflow(uses="./.github/workflows/macos.yml"),
            "uses './.github/workflows/macos.yml'",
        )

    def test_step_calling_the_macos_workflow_fails(self):
        self.assert_fails(
            self.workflow(step_uses="./.github/workflows/macos.yml"), "step 1"
        )

    def test_macos_runner_fails(self):
        self.assert_fails(self.workflow(runner="macos-latest"), "runs on 'macos-latest'")

    def test_versioned_macos_runner_fails(self):
        self.assert_fails(self.workflow(runner="macos-14"), "runs on 'macos-14'")

    def test_matrix_value_on_macos_fails(self):
        self.assert_fails(
            self.workflow(
                runner="${{ matrix.os }}",
                matrix={"os": ["ubuntu-latest", "macos-latest"]},
            ),
            "runs on 'macos-latest'",
        )

    def test_matrix_include_value_on_macos_fails(self):
        self.assert_fails(
            self.workflow(
                runner="${{ matrix.os }}",
                matrix={"include": [{"os": "ubuntu-latest"}, {"os": "macos-14"}]},
            ),
            "runs on 'macos-14'",
        )

    def test_matrix_without_macos_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow(
                    runner="${{ matrix.os }}",
                    matrix={"os": ["ubuntu-latest", "windows-latest"]},
                )
            ),
            [],
        )

    def test_expression_outside_the_matrix_fails(self):
        self.assert_fails(
            self.workflow(runner="${{ inputs.runner }}"), "resolves outside its matrix"
        )

    def test_workflow_run_on_the_file_fails(self):
        self.assert_fails(
            self.workflow(
                on={"workflow_run": {"workflows": "macos.yml", "types": ["completed"]}}
            ),
            "on.workflow_run waits on 'macos.yml'",
        )

    def test_workflow_run_on_the_workflow_name_fails(self):
        self.assert_fails(
            self.workflow(
                on={"workflow_run": {"workflows": ["macOS"], "types": ["completed"]}}
            ),
            "on.workflow_run waits on 'macOS'",
            macos_name="macOS",
        )

    def test_workflow_run_on_another_workflow_passes(self):
        self.assertEqual(
            self.failures(
                self.workflow(on={"workflow_run": {"workflows": ["CI"]}})
            ),
            [],
        )


class PinReviewRule(unittest.TestCase):
    """The pin review must always report, and judge only a workflow change."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_pin_review, "pin-review.yml", data)
        return check_workflows.problems

    def workflow(self):
        return {
            "on": {"pull_request": None},
            "permissions": {"contents": "read"},
            "jobs": {
                "audit": {
                    "name": check_workflows.REVIEW_CHECK,
                    "runs-on": "ubuntu-latest",
                    "timeout-minutes": 15,
                    "steps": [
                        {
                            "name": "Check whether the pull request changes a workflow",
                            "id": "changed",
                            "run": (
                                "set -o pipefail\n"
                                'git diff --name-only "$BASE...$HEAD" -- '
                                "'.github/workflows/**' | grep -q ."
                            ),
                        },
                        {
                            "name": "Audit every pin",
                            "if": "steps.changed.outputs.workflows == 'true'",
                            "run": "python Tools/check-pins.py",
                            "env": {"GITHUB_TOKEN": "${{ secrets.GITHUB_TOKEN }}"},
                        },
                    ],
                }
            },
        }

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_the_shipped_shape_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_missing_file_fails(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is missing", problems[0])

    def test_a_workflow_without_pull_request_fails(self):
        data = self.workflow()
        data["on"] = {"push": None}
        self.assert_fails(data, "does not trigger on pull_request")

    def test_pull_request_target_fails(self):
        data = self.workflow()
        data["on"]["pull_request_target"] = None
        self.assert_fails(data, "pull_request_target")

    def test_a_trigger_paths_filter_fails(self):
        data = self.workflow()
        data["on"]["pull_request"] = {"paths": [".github/workflows/**"]}
        self.assert_fails(data, "filters pull_request by paths at the trigger")

    def test_a_trigger_paths_ignore_filter_fails(self):
        data = self.workflow()
        data["on"]["pull_request"] = {"paths-ignore": ["docs/**"]}
        self.assert_fails(data, "filters pull_request by paths-ignore at the trigger")

    def test_a_trigger_paths_filter_as_a_string_fails(self):
        data = self.workflow()
        data["on"]["pull_request"] = {"paths": ".github/workflows/**"}
        self.assert_fails(data, "filters pull_request by paths at the trigger")

    def test_a_renamed_job_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["name"] = "Audit pins"
        self.assert_fails(data, "has no job named 'Audit the pins a pull request changes'")

    def test_a_job_level_condition_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["if"] = "github.event.pull_request.draft == false"
        self.assert_fails(data, "has a job-level if:")

    def test_an_ungated_audit_fails(self):
        data = self.workflow()
        del data["jobs"]["audit"]["steps"][1]["if"]
        self.assert_fails(data, "has no if: on a step output")

    def test_a_gate_on_a_missing_step_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["steps"][1]["if"] = (
            "steps.absent.outputs.workflows == 'true'"
        )
        self.assert_fails(data, "gated on step 'absent', which the job does not define")

    def test_a_gate_without_the_workflow_directory_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["steps"][0]["run"] = (
            'git diff --name-only "$BASE...$HEAD" | grep -q .'
        )
        self.assert_fails(data, "never names '.github/workflows/**'")

    def test_an_audit_in_another_job_fails(self):
        data = self.workflow()
        step = data["jobs"]["audit"]["steps"][1]
        data["jobs"]["extra"] = {
            "name": "Extra checks",
            "runs-on": "ubuntu-latest",
            "steps": [dict(step)],
        }
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is not named", problems[0])

    def test_missing_script_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["steps"][1]["run"] = "python Tools/check-links.py"
        self.assert_fails(data, "no step running Tools/check-pins.py")

    def test_naming_the_script_in_an_echo_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["steps"][1]["run"] = "echo Tools/check-pins.py"
        self.assert_fails(data, "no step running Tools/check-pins.py")

    def test_missing_token_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["steps"][1]["env"] = {"OTHER": "x"}
        self.assert_fails(data, "sets GITHUB_TOKEN to")

    def test_a_literal_token_fails(self):
        data = self.workflow()
        data["jobs"]["audit"]["steps"][1]["env"] = {"GITHUB_TOKEN": "literal"}
        self.assert_fails(data, "sets GITHUB_TOKEN to")

    def test_a_job_level_token_passes(self):
        data = self.workflow()
        step = data["jobs"]["audit"]["steps"][1]
        data["jobs"]["audit"]["env"] = step.pop("env")
        self.assertEqual(self.failures(data), [])

    def test_missing_permissions_fails(self):
        data = self.workflow()
        del data["permissions"]
        self.assert_fails(data, "does not set permissions: contents: read")

    def test_a_write_permission_fails(self):
        data = self.workflow()
        data["permissions"]["issues"] = "write"
        self.assert_fails(data, "permissions grant write access (issues)")

    def test_no_jobs_fails(self):
        data = self.workflow()
        data["jobs"] = {}
        self.assert_fails(data, "has no jobs mapping")

    @unittest.skipUnless(HAVE_YAML, "the shipped workflow is parsed from disk")
    def test_the_shipped_workflow_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / check_workflows.REVIEW_WORKFLOW
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(self.failures(data), [])


class AlertRegisterRule(unittest.TestCase):
    """The register's comparison must name its three files, report only, and stay on a pull
    request, with no other event named beside it and no comparison negated.
    """

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_alert_register, "security-scan.yml", data)
        return check_workflows.problems

    def workflow(self):
        guard = (
            'changed=$(git diff --no-renames --name-only "origin/${BASE}...HEAD")\n'
            "hit=false\n"
            "for path in docs/Security-Alerts.md Tools/check-security-alerts.py "
            ".github/workflows/security-scan.yml; do\n"
            '  if grep -qxF "$path" <<<"$changed"; then\n'
            "    hit=true\n"
            "  fi\n"
            "done\n"
            'echo "changed=$hit" >> "$GITHUB_OUTPUT"\n'
        )
        compare = (
            'if [ "$EVENT" = pull_request ]; then\n'
            "  work=$(mktemp -d)\n"
            '  python3 "$work/Tools/check-security-alerts.py" --report-only\n'
            "else\n"
            "  python3 Tools/check-security-alerts.py\n"
            "fi\n"
        )
        return {
            "on": {"pull_request": None, "push": {"branches": ["main"]}},
            "jobs": {
                "alert-register": {
                    "name": "Alert register matches the code-scanning API",
                    "runs-on": "ubuntu-latest",
                    "timeout-minutes": 10,
                    "steps": [
                        {
                            "id": "register",
                            "if": "github.event_name == 'pull_request'",
                            "run": guard,
                        },
                        {
                            "if": "steps.register.outputs.changed == 'true'",
                            "run": compare,
                        },
                    ],
                }
            },
        }

    def steps(self, data):
        return data["jobs"]["alert-register"]["steps"]

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_the_shipped_shape_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_missing_file_fails(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is missing", problems[0])

    def test_no_jobs_fails(self):
        data = self.workflow()
        data["jobs"] = {}
        self.assert_fails(data, "has no jobs mapping")

    def test_a_guard_without_the_diff_fails(self):
        data = self.workflow()
        self.steps(data)[0]["run"] = 'echo "changed=true" >> "$GITHUB_OUTPUT"'
        self.assert_fails(data, "has no step running `git diff --no-renames`")

    def test_a_guard_without_the_path_loop_fails(self):
        data = self.workflow()
        self.steps(data)[0]["run"] = (
            'changed=$(git diff --no-renames --name-only "origin/${BASE}...HEAD")\n'
            'echo "changed=true" >> "$GITHUB_OUTPUT"\n'
        )
        self.assert_fails(data, "has no `for path in` loop")

    def test_a_dropped_register_path_fails(self):
        data = self.workflow()
        self.steps(data)[0]["run"] = self.steps(data)[0]["run"].replace(
            "docs/Security-Alerts.md ", ""
        )
        self.assert_fails(data, "never names 'docs/Security-Alerts.md'")

    def test_a_dropped_checker_path_fails(self):
        data = self.workflow()
        self.steps(data)[0]["run"] = self.steps(data)[0]["run"].replace(
            "Tools/check-security-alerts.py ", ""
        )
        self.assert_fails(data, "never names 'Tools/check-security-alerts.py'")

    def test_a_dropped_workflow_path_fails(self):
        data = self.workflow()
        self.steps(data)[0]["run"] = self.steps(data)[0]["run"].replace(
            " .github/workflows/security-scan.yml", ""
        )
        self.assert_fails(data, "never names '.github/workflows/security-scan.yml'")

    def test_a_path_named_only_in_the_summary_fails(self):
        data = self.workflow()
        run = self.steps(data)[0]["run"].replace("docs/Security-Alerts.md ", "")
        self.steps(data)[0]["run"] = (
            run + 'echo "none of docs/Security-Alerts.md changed"\n'
        )
        self.assert_fails(data, "never names 'docs/Security-Alerts.md'")

    def test_a_guard_without_the_pull_request_limit_fails(self):
        data = self.workflow()
        del self.steps(data)[0]["if"]
        self.assert_fails(data, "outside a pull request")

    def test_a_guard_limited_to_a_push_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "github.event_name == 'push'"
        self.assert_fails(data, "outside a pull request")

    def test_a_guard_widened_past_the_pull_request_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' || github.event_name == 'push'"
        )
        self.assert_fails(data, "outside a pull request")

    def test_the_limit_may_name_the_event_second(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "'pull_request' == github.event_name"
        self.assertEqual(self.failures(data), [])

    def test_a_conjunction_that_also_names_a_push_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && github.event_name == 'push'"
        )
        self.assert_fails(data, "names 'push' beside github.event_name")

    def test_a_conjunction_that_also_names_the_cron_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && github.event_name == 'schedule'"
        )
        self.assert_fails(data, "names 'schedule' beside github.event_name")

    def test_a_conjunction_naming_the_event_second_twice_passes(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && 'pull_request' == github.event_name"
        )
        self.assertEqual(self.failures(data), [])

    def test_a_negation_of_a_push_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && github.event_name != 'push'"
        )
        self.assert_fails(data, "admits every event the value leaves out")

    def test_a_negation_of_the_pull_request_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && github.event_name != 'pull_request'"
        )
        self.assert_fails(data, "admits every event the value leaves out")

    def test_a_negation_of_the_event_second_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "'pull_request' != github.event_name && github.event_name == 'pull_request'"
        )
        self.assert_fails(data, "admits every event the value leaves out")

    def test_a_negation_around_the_limit_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "!(github.event_name == 'pull_request')"
        self.assert_fails(data, "outside a pull request")

    def test_a_negation_around_a_second_comparison_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && !(github.event_name == 'push')"
        )
        self.assert_fails(data, "outside a pull request")

    def test_an_ordering_of_the_events_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && github.event_name >= 'schedule'"
        )
        self.assert_fails(data, "admits every event the value leaves out")

    def test_an_ordering_of_the_event_second_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "'push' < github.event_name && github.event_name == 'pull_request'"
        )
        self.assert_fails(data, "admits every event the value leaves out")

    def test_a_bracketed_reversal_passes(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "('pull_request' == github.event_name)"
        self.assertEqual(self.failures(data), [])

    def test_a_grouped_value_beside_the_pull_request_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && github.event_name == ('push')"
        )
        self.assert_fails(data, "names 'push'")

    def test_a_grouped_value_on_the_left_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = (
            "github.event_name == 'pull_request' && ('push') == github.event_name"
        )
        self.assert_fails(data, "names 'push'")

    def test_a_grouped_pull_request_passes(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "github.event_name == ('pull_request')"
        self.assertEqual(self.failures(data), [])

    def test_a_negated_conjunction_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "!(true && github.event_name == 'pull_request')"
        self.assert_fails(data, "negates the comparison")

    def test_a_grouped_reversal_compared_with_false_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = "('pull_request' == github.event_name) == false"
        self.assert_fails(data, "compares the bracketed comparison")

    def test_a_double_quote_around_the_value_fails(self):
        data = self.workflow()
        self.steps(data)[0]["if"] = 'github.event_name == "pull_request"'
        self.assert_fails(data, "outside a pull request")

    @unittest.skipUnless(HAVE_YAML, "the scalar is parsed from YAML")
    def test_a_double_quoted_yaml_scalar_passes(self):
        import yaml

        data = self.workflow()
        self.steps(data)[0]["if"] = yaml.safe_load(
            "\"github.event_name == 'pull_request'\""
        )
        self.assertEqual(
            self.steps(data)[0]["if"], "github.event_name == 'pull_request'"
        )
        self.assertEqual(self.failures(data), [])

    def test_a_comparison_without_the_mode_fails(self):
        data = self.workflow()
        self.steps(data)[1]["run"] = self.steps(data)[1]["run"].replace(
            " --report-only", ""
        )
        self.assert_fails(data, "with --report-only")

    def test_the_mode_named_only_in_the_probe_fails(self):
        data = self.workflow()
        compare = self.steps(data)[1]["run"].replace(" --report-only", "")
        self.steps(data)[1]["run"] = (
            compare
            + 'if grep -qF -- "--report-only" "$work/Tools/check-security-alerts.py"; '
            "then :; fi\n"
        )
        self.assert_fails(data, "with --report-only")

    def test_a_missing_comparison_fails(self):
        data = self.workflow()
        self.steps(data)[1]["run"] = "python3 Tools/check-links.py"
        self.assert_fails(data, "has no step running Tools/check-security-alerts.py")

    @unittest.skipUnless(HAVE_YAML, "the shipped workflow is parsed from disk")
    def test_the_shipped_workflow_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / check_workflows.ALERT_WORKFLOW
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(self.failures(data), [])


class BaseRefRule(unittest.TestCase):
    """A step that reads the base branch must run on a pull request alone.

    Only a pull request has a base branch: a push, the cron and a dispatch leave
    `github.base_ref` empty, so a step that builds a path from it fails on an empty one, or
    reads nothing and says so nowhere.
    """

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_base_ref, {"deploy.yml": data})
        return check_workflows.problems

    def workflow(self):
        return {
            "on": {"pull_request": None, "push": {"branches": ["main"]}},
            "jobs": {
                "compare": {
                    "runs-on": "ubuntu-latest",
                    "steps": [
                        {
                            "name": "Diff the branch against its base",
                            "if": "github.event_name == 'pull_request'",
                            "env": {"BASE": "${{ github.base_ref }}"},
                            "run": 'git diff "origin/${BASE}...HEAD"\n',
                        },
                        {"name": "Report", "run": "python3 Tools/check-links.py\n"},
                    ],
                }
            },
        }

    def guard(self, data):
        return data["jobs"]["compare"]["steps"][0]

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_the_shipped_shape_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_a_read_with_no_limit_fails(self):
        data = self.workflow()
        self.guard(data).pop("if")
        self.assert_fails(data, "never names a pull request")

    def test_a_read_in_a_with_fails(self):
        data = self.workflow()
        self.guard(data).pop("env")
        self.guard(data).pop("if")
        self.guard(data)["with"] = {"base": "${{ github.base_ref }}"}
        self.assert_fails(data, "job 'compare' step 1")

    def test_a_read_in_the_if_fails(self):
        data = self.workflow()
        self.guard(data).pop("env")
        self.guard(data)["run"] = "true\n"
        self.guard(data)["if"] = "contains(github.base_ref, 'main')"
        self.assert_fails(data, "never names a pull request")

    def test_a_reversed_limit_passes(self):
        data = self.workflow()
        self.guard(data)["if"] = "'pull_request' == github.event_name"
        self.assertEqual(self.failures(data), [])

    def test_the_bracketed_guard_compared_with_false_fails(self):
        data = self.workflow()
        self.guard(data)["if"] = "(github.event_name == 'pull_request') == false"
        self.assert_fails(data, "compares the bracketed comparison")

    def test_the_bracketed_guard_compared_with_false_the_other_way_fails(self):
        data = self.workflow()
        self.guard(data)["if"] = "false == (github.event_name == 'pull_request')"
        self.assert_fails(data, "compares the bracketed comparison")

    def test_a_bracketed_guard_passes(self):
        data = self.workflow()
        self.guard(data)["if"] = "('pull_request' == github.event_name)"
        self.assertEqual(self.failures(data), [])

    def test_a_quoted_brace_does_not_end_the_expression(self):
        data = self.workflow()
        self.guard(data).pop("if")
        self.guard(data)["env"] = {
            "BASE": "${{ format('{{\"base\":\"{0}\"}}', github.base_ref) }}"
        }
        self.assert_fails(data, "never names a pull request")

    def test_an_indexed_read_fails(self):
        data = self.workflow()
        self.guard(data).pop("if")
        self.guard(data)["env"] = {"BASE": "${{ github['base_ref'] }}"}
        self.assert_fails(data, "never names a pull request")

    def test_an_indexed_read_under_the_limit_passes(self):
        data = self.workflow()
        self.guard(data)["env"] = {"BASE": "${{ github['base_ref'] }}"}
        self.assertEqual(self.failures(data), [])

    def test_a_message_that_names_the_base_passes(self):
        data = self.workflow()
        self.guard(data).pop("if")
        self.guard(data).pop("env")
        self.guard(data)["run"] = "echo 'github.base_ref is empty on a push'\n"
        self.assertEqual(self.failures(data), [])

    def test_a_step_that_reads_no_base_passes(self):
        data = self.workflow()
        self.guard(data).pop("if")
        self.guard(data)["env"] = {"BASE": "${{ github.sha }}"}
        self.assertEqual(self.failures(data), [])

    @unittest.skipUnless(HAVE_YAML, "the shipped workflows are parsed from disk")
    def test_the_shipped_workflows_pass(self):
        import yaml

        root = pathlib.Path(__file__).resolve().parent.parent
        loaded = {}
        for path in sorted((root / ".github" / "workflows").glob("*.y*ml")):
            loaded[path.name] = yaml.safe_load(path.read_text(encoding="utf-8"))
        quiet(check_workflows.check_base_ref, loaded)
        self.assertEqual(check_workflows.problems, [])


class ScriptOnACopy(unittest.TestCase):
    """Run the whole script against a copy of the tree, since main() decides on disk."""

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_deleted_setup_workflow_fails_the_run(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            (copy / ".github" / "workflows" / "copilot-setup-steps.yml").unlink()
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("copilot-setup-steps.yml is missing", run.stderr)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_deleted_pin_audit_fails_the_run(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            (copy / ".github" / "workflows" / "pin-audit.yml").unlink()
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("pin-audit.yml is missing", run.stderr)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_deleted_ruleset_audit_fails_the_run(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            (
                copy / ".github" / "workflows" / check_workflows.RULESET_AUDIT_WORKFLOW
            ).unlink()
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("ruleset-audit.yml is missing", run.stderr)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_an_extra_yaml_workflow_is_checked(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            (copy / ".github" / "workflows" / "probe.yaml").write_text(
                "on: push\n"
                "jobs:\n"
                "  probe:\n"
                "    runs-on: ubuntu-latest\n"
                "    steps:\n"
                "      - run: 'true'\n",
                encoding="utf-8",
            )
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("probe.yaml: job 'probe' has no timeout-minutes", run.stderr)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_an_extra_yaml_workflow_that_satisfies_the_rules_passes(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            (copy / ".github" / "workflows" / "probe.yaml").write_text(
                "on: push\n"
                "jobs:\n"
                "  probe:\n"
                "    runs-on: ubuntu-latest\n"
                "    timeout-minutes: 5\n"
                "    steps:\n"
                "      - run: 'true'\n",
                encoding="utf-8",
            )
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertEqual(run.returncode, 0, run.stderr)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_emptied_shared_checks_fails_the_run(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            import yaml

            path = copy / ".github" / "workflows" / "core-checks.yml"
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            next(iter(data["jobs"].values()))["steps"] = []
            path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("nothing runs 'python Tools/test_session_survival.py'", run.stderr)

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_macos_without_the_shared_call_fails_the_run(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        with tempfile.TemporaryDirectory() as directory:
            copy = pathlib.Path(directory) / "tree"
            shutil.copytree(
                root,
                copy,
                ignore=shutil.ignore_patterns(".git", "dist", "node_modules", "__pycache__"),
            )
            import yaml

            path = copy / ".github" / "workflows" / "macos.yml"
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            data["jobs"]["checks"] = {
                "runs-on": "macos-latest",
                "steps": [{"run": "python server/smoke_test.py"}],
            }
            path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(copy / "Tools" / "check-workflows.py")],
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=120,
                cwd=str(copy),
            )
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("no job calls .github/workflows/core-checks.yml", run.stderr)


class WorkflowFiles(unittest.TestCase):
    """Both spellings are enumerated, so a renamed workflow is still checked."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = pathlib.Path(self.temporary.name)

    def touch(self, name):
        (self.directory / name).write_text("jobs: {}\n", encoding="utf-8")

    def test_both_spellings_are_found(self):
        self.touch("probe.yml")
        self.touch("probe.yaml")
        self.assertEqual(
            [path.name for path in check_workflows.workflow_paths(self.directory)],
            ["probe.yaml", "probe.yml"],
        )

    def test_other_files_are_ignored(self):
        self.touch("notes.txt")
        self.touch("probe.yaml.bak")
        self.assertEqual(check_workflows.workflow_paths(self.directory), [])

    def test_a_missing_directory_is_empty(self):
        self.assertEqual(
            check_workflows.workflow_paths(self.directory / "absent"), []
        )


class RequiredContexts(unittest.TestCase):
    """The seven checks `main` requires must be reported for every pull request."""

    def setUp(self):
        check_workflows.problems.clear()

    def legs(self):
        return [
            {
                "name": "Node 20, Python 3.12",
                "runner": "ubuntu-latest",
                "node": "20",
                "python": "3.12",
            },
            {
                "name": "Node 18, Python 3.8",
                "runner": "ubuntu-22.04",
                "node": "18",
                "python": "3.8",
            },
        ]

    def matrix_jobs(self):
        """The required jobs that report one check per matrix leg."""
        return [
            name
            for name in check_workflows.REQUIRED_JOBS
            if "strategy" in self.workflow()["jobs"][name]
        ]

    def shared(self):
        return {
            "jobs": {
                "checks": {
                    "name": "Core checks (${{ inputs.runner }})",
                    "runs-on": "${{ inputs.runner }}",
                }
            }
        }

    def workflow(self):
        return {
            "on": {"pull_request": None},
            "jobs": {
                "validate": {
                    "name": "Validate (${{ matrix.name }})",
                    "runs-on": "${{ matrix.runner }}",
                    "strategy": {
                        "matrix": {"include": [dict(leg) for leg in self.legs()]}
                    },
                },
                "core-checks": {
                    "name": "Core checks (${{ matrix.name }})",
                    "uses": "./.github/workflows/core-checks.yml",
                    "strategy": {
                        "matrix": {"include": [dict(leg) for leg in self.legs()]}
                    },
                    "with": {
                        "runner": "${{ matrix.runner }}",
                        "node-version": "${{ matrix.node }}",
                        "python-version": "${{ matrix.python }}",
                    },
                },
                "package": {
                    "name": "Validate release package",
                    "runs-on": "ubuntu-latest",
                },
                "windows": {
                    "name": "Validate Windows installers",
                    "needs": "package",
                    "runs-on": "windows-latest",
                },
                "lint": {
                    "name": "Lint workflows and shell",
                    "runs-on": "ubuntu-latest",
                },
            },
        }

    def failures(self, data, shared=None):
        quiet(
            check_workflows.check_triggers,
            "ci.yml",
            data,
            self.shared() if shared is None else shared,
        )
        return check_workflows.problems

    def assert_fails(self, data, expected, shared=None):
        problems = self.failures(data, shared)
        self.assertTrue(problems, f"expected a failure mentioning {expected}")
        self.assertIn(expected, " ".join(problems))

    def test_the_shipped_shape_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_the_required_names_are_the_seven_required_on_main(self):
        self.assertEqual(
            check_workflows.REQUIRED_CONTEXTS,
            (
                "Validate (Node 20, Python 3.12)",
                "Validate (Node 18, Python 3.8)",
                "Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)",
                "Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)",
                "Validate release package",
                "Validate Windows installers",
                "Lint workflows and shell",
            ),
        )

    def test_a_paths_filter_fails(self):
        data = self.workflow()
        data["on"]["pull_request"] = {"paths": ["docs/**"]}
        self.assert_fails(data, "filters pull_request by paths")

    def test_a_paths_ignore_filter_fails(self):
        data = self.workflow()
        data["on"]["pull_request"] = {"paths-ignore": ["docs/**"]}
        self.assert_fails(data, "filters pull_request by paths-ignore")

    def test_a_types_filter_fails(self):
        data = self.workflow()
        data["on"]["pull_request"] = {"types": ["opened", "synchronize"]}
        self.assert_fails(data, "filters pull_request by types")

    def test_a_renamed_leg_fails(self):
        data = self.workflow()
        data["jobs"]["validate"]["strategy"]["matrix"]["include"][0][
            "name"
        ] = "Node 20"
        self.assert_fails(
            data, "reports no check named 'Validate (Node 20, Python 3.12)'"
        )

    def test_a_dropped_leg_fails(self):
        data = self.workflow()
        for job in self.matrix_jobs():
            del data["jobs"][job]["strategy"]["matrix"]["include"][1]
        self.assert_fails(
            data,
            "reports no check named 'Core checks (Node 18, Python 3.8) / "
            "Core checks (ubuntu-22.04)'",
        )

    def test_an_added_leg_fails(self):
        data = self.workflow()
        leg = {
            "name": "Node 22, Python 3.13",
            "runner": "ubuntu-latest",
            "node": "22",
            "python": "3.13",
        }
        for job in self.matrix_jobs():
            data["jobs"][job]["strategy"]["matrix"]["include"].append(dict(leg))
        self.assert_fails(
            data, "'Validate (Node 22, Python 3.13)', which is not required on main"
        )

    def test_a_job_level_condition_fails(self):
        data = self.workflow()
        data["jobs"]["validate"]["if"] = "github.event.pull_request.draft == false"
        self.assert_fails(data, "has a job-level if:")

    def test_a_renamed_shared_job_fails(self):
        shared = self.shared()
        shared["jobs"]["checks"]["name"] = "Shared checks (${{ inputs.runner }})"
        self.assert_fails(
            self.workflow(),
            "reports no check named 'Core checks (Node 20, Python 3.12) / "
            "Core checks (ubuntu-latest)'",
            shared,
        )

    def test_a_missing_required_job_fails(self):
        data = self.workflow()
        del data["jobs"]["core-checks"]
        self.assert_fails(data, "has no job 'core-checks'")

    def test_a_renamed_plain_job_fails(self):
        data = self.workflow()
        data["jobs"]["lint"]["name"] = "Lint"
        self.assert_fails(data, "reports no check named 'Lint workflows and shell'")

    def test_a_plain_job_without_a_name_reports_its_job_id(self):
        data = self.workflow()
        del data["jobs"]["lint"]["name"]
        self.assert_fails(data, "reports no check named 'Lint workflows and shell'")

    def test_a_missing_plain_required_job_fails(self):
        data = self.workflow()
        del data["jobs"]["package"]
        self.assert_fails(data, "has no job 'package'")

    def test_a_plain_job_level_condition_fails(self):
        data = self.workflow()
        data["jobs"]["windows"]["if"] = "github.event.pull_request.draft == false"
        self.assert_fails(data, "has a job-level if:")

    def test_one_of_the_three_names_dropped_fails(self):
        data = self.workflow()
        data["jobs"].pop("windows")
        self.assert_fails(data, "reports no check named 'Validate Windows installers'")

    def test_another_workflow_is_left_alone(self):
        data = self.workflow()
        del data["jobs"]["core-checks"]
        check_workflows.problems.clear()
        quiet(check_workflows.check_triggers, "probe.yml", data)
        self.assertEqual(check_workflows.problems, [])


class DispatchStaleRule(unittest.TestCase):
    """The hand-only repair: what may start a stale audit, and what must not.

    `Tools/check-audit-runs.py` reports a stale audit from inside the required `Validate`
    job, which holds `actions: read` on purpose: a pull request's own branch, a fork's
    included, runs that job. So the write that starts a run lives in one workflow that
    nothing triggers on its own, and each way that can go quiet is a case here — a trigger
    that dispatches unasked, a scope that makes every dispatch refuse, a command without
    the flag that repairs nothing, and the write scope or the flag moving into `ci.yml`,
    where a required check would carry it. The `max_age_hours` input is held the same way:
    dropped, defaulting to another bound, or read by no flag, it leaves a hand dispatch
    that can only judge what the watchdog already called fresh; the bound it is compared
    with is read from `Tools/check-audit-runs.py`, so a change there is followed rather
    than a second copy agreed with. The concurrency group is what keeps two presses from
    reading the dedupe lookup before either dispatched: one group every press shares, no
    `github.run_id` and no cancellation of the press in flight.
    """

    LABEL = ".github/workflows/" + check_workflows.DISPATCH_WORKFLOW
    TOKEN = check_workflows.AUDIT_TOKEN

    def setUp(self):
        check_workflows.problems.clear()

    def workflow(self):
        return {
            "on": {
                "workflow_dispatch": {
                    "inputs": {
                        check_workflows.DISPATCH_INPUT: {
                            "description": "Hours a last success may be old",
                            "required": False,
                            "default": f"{check_workflows.dispatch_bound():g}",
                        }
                    }
                }
            },
            "concurrency": {
                "group": check_workflows.DISPATCH_GROUP,
                "cancel-in-progress": False,
            },
            "permissions": {"contents": "read", "actions": "write"},
            "jobs": {
                "dispatch": {
                    "name": "Dispatch the audits that are stale",
                    "runs-on": "ubuntu-latest",
                    "timeout-minutes": 10,
                    "steps": [
                        {
                            "name": "Dispatch each stale audit",
                            "env": {
                                "GITHUB_TOKEN": self.TOKEN,
                                check_workflows.DISPATCH_BOUND_VAR: (
                                    "${{ inputs." + check_workflows.DISPATCH_INPUT + " }}"
                                ),
                            },
                            "run": (
                                "python " + check_workflows.DISPATCH_SCRIPT + " "
                                + check_workflows.DISPATCH_FLAG + " "
                                + check_workflows.DISPATCH_BOUND_FLAG + ' "$'
                                + check_workflows.DISPATCH_BOUND_VAR + '"'
                            ),
                        }
                    ],
                }
            },
        }

    def failures(self, data, ci=None):
        loaded = {
            check_workflows.DISPATCH_WORKFLOW: data,
            "ci.yml": ci
            if ci is not None
            else {"permissions": {"contents": "read", "actions": "read"}},
        }
        quiet(check_workflows.check_dispatch_stale, self.LABEL, data, loaded)
        return check_workflows.problems

    def assert_fails(self, data, needle, ci=None):
        problems = self.failures(data, ci)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(needle, problems[0])

    def test_the_repair_as_written_passes(self):
        self.assertEqual(self.failures(self.workflow()), [])

    def test_a_schedule_trigger_fails(self):
        data = self.workflow()
        data["on"]["schedule"] = [{"cron": "43 6 * * *"}]
        self.assert_fails(data, "also triggers on schedule")
        self.assertIn("watchdog act on the audits it watches", self.failures(data)[0])

    def test_a_push_trigger_fails(self):
        data = self.workflow()
        data["on"]["push"] = {"branches": ["main"]}
        self.assert_fails(data, "also triggers on push")

    def test_a_missing_dispatch_trigger_fails(self):
        data = self.workflow()
        del data["on"]["workflow_dispatch"]
        self.assert_fails(data, "has no workflow_dispatch")

    def test_an_unreadable_trigger_block_fails(self):
        data = self.workflow()
        data["on"] = 7
        self.assert_fails(data, "has no readable `on:` block")

    def test_actions_read_fails(self):
        data = self.workflow()
        data["permissions"]["actions"] = "read"
        self.assert_fails(data, "grants actions: read, so every dispatch is refused")

    def test_no_permissions_block_fails(self):
        data = self.workflow()
        del data["permissions"]
        self.assert_fails(data, "declares no permissions")

    def test_another_write_scope_fails(self):
        data = self.workflow()
        data["permissions"]["contents"] = "write"
        self.assert_fails(data, "grants contents: write beside the dispatch")

    def test_a_missing_bound_input_fails(self):
        data = self.workflow()
        del data["on"]["workflow_dispatch"]["inputs"][check_workflows.DISPATCH_INPUT]
        self.assert_fails(data, "declares no max_age_hours input")
        self.assertIn("dedupe lookup and the dispatch itself are never reached", self.failures(data)[0])

    def test_another_bound_default_fails(self):
        data = self.workflow()
        data["on"]["workflow_dispatch"]["inputs"][check_workflows.DISPATCH_INPUT][
            "default"
        ] = "24"
        self.assert_fails(data, "defaults max_age_hours to 24")

    def test_a_command_without_the_bound_fails(self):
        data = self.workflow()
        step = data["jobs"]["dispatch"]["steps"][0]
        step["run"] = (
            "python " + check_workflows.DISPATCH_SCRIPT + " "
            + check_workflows.DISPATCH_FLAG
        )
        self.assert_fails(data, "without --max-age-hours")

    def test_a_literal_bound_fails(self):
        data = self.workflow()
        step = data["jobs"]["dispatch"]["steps"][0]
        step["run"] = (
            "python " + check_workflows.DISPATCH_SCRIPT + " "
            + check_workflows.DISPATCH_FLAG + " --max-age-hours 0"
        )
        self.assert_fails(data, "passes --max-age-hours without $MAX_AGE_HOURS")

    def test_a_bound_not_read_from_the_input_fails(self):
        data = self.workflow()
        step = data["jobs"]["dispatch"]["steps"][0]
        step["env"][check_workflows.DISPATCH_BOUND_VAR] = "36"
        self.assert_fails(data, "rather than ${{ inputs.max_age_hours }}")

    def test_a_script_without_a_bound_fails(self):
        data = self.workflow()
        with mock.patch.object(check_workflows, "dispatch_bound", return_value=None):
            self.assert_fails(data, "declares no numeric MAX_AGE_HOURS")

    def test_the_script_bound_as_a_float_passes(self):
        data = self.workflow()
        data["on"]["workflow_dispatch"]["inputs"][check_workflows.DISPATCH_INPUT][
            "default"
        ] = check_workflows.dispatch_bound()
        self.assertEqual(self.failures(data), [])

    def test_a_missing_concurrency_group_fails(self):
        data = self.workflow()
        del data["concurrency"]
        self.assert_fails(data, "has no concurrency group")
        self.assertIn("both start the same runs", self.failures(data)[0])

    def test_a_group_per_run_fails(self):
        data = self.workflow()
        data["concurrency"]["group"] = "dispatch-${{ github.run_id }}"
        self.assert_fails(data, "keys on github.run_id")

    def test_a_nameless_group_fails(self):
        data = self.workflow()
        data["concurrency"]["group"] = "  "
        self.assert_fails(data, "must name the group every press shares")

    def test_cancelling_the_running_press_fails(self):
        data = self.workflow()
        data["concurrency"]["cancel-in-progress"] = True
        self.assert_fails(data, "cancels the press that is running")

    def test_a_plain_group_name_passes(self):
        data = self.workflow()
        data["concurrency"] = check_workflows.DISPATCH_GROUP
        self.assertEqual(self.failures(data), [])

    def test_a_group_per_run_as_a_plain_name_fails(self):
        data = self.workflow()
        data["concurrency"] = "dispatch-${{ github.run_id }}"
        self.assert_fails(data, "keys on github.run_id")

    def test_an_unreadable_concurrency_block_fails(self):
        data = self.workflow()
        data["concurrency"] = ["dispatch"]
        self.assert_fails(data, "must be a group name or a mapping")

    def test_a_command_without_the_flag_fails(self):
        data = self.workflow()
        data["jobs"]["dispatch"]["steps"][0]["run"] = (
            "python " + check_workflows.DISPATCH_SCRIPT + " "
            + check_workflows.DISPATCH_BOUND_FLAG + ' "$'
            + check_workflows.DISPATCH_BOUND_VAR + '"'
        )
        self.assert_fails(data, "without --dispatch-stale")

    def test_a_workflow_that_runs_no_script_fails(self):
        data = self.workflow()
        data["jobs"]["dispatch"]["steps"][0]["run"] = "echo nothing to do"
        self.assert_fails(data, "no step hands Tools/check-audit-runs.py")

    def test_a_step_with_another_token_fails(self):
        data = self.workflow()
        data["jobs"]["dispatch"]["steps"][0]["env"]["GITHUB_TOKEN"] = "${{ github.token }}"
        self.assert_fails(data, "sets no GITHUB_TOKEN of its own")

    def test_the_job_env_can_carry_the_token(self):
        data = self.workflow()
        step = data["jobs"]["dispatch"]["steps"][0]
        env = step["env"]
        data["jobs"]["dispatch"]["env"] = {"GITHUB_TOKEN": env.pop("GITHUB_TOKEN")}
        self.assertEqual(self.failures(data), [])

    def test_ci_granting_actions_write_fails(self):
        self.assert_fails(
            self.workflow(),
            "ci.yml grants the workflow-level token actions: write",
            ci={"permissions": {"contents": "read", "actions": "write"}},
        )

    def test_ci_without_the_read_scope_fails(self):
        self.assert_fails(
            self.workflow(),
            "grants the workflow-level token actions: none",
            ci={"permissions": {"contents": "read"}},
        )

    def test_the_flag_in_another_workflow_fails(self):
        flag = check_workflows.DISPATCH_FLAG
        ci = {
            "permissions": {"contents": "read", "actions": "read"},
            "jobs": {
                "validate": {
                    "runs-on": "ubuntu-latest",
                    "timeout-minutes": 15,
                    "steps": [
                        {
                            "name": "Dispatch",
                            "run": "python Tools/check-audit-runs.py " + flag,
                        }
                    ],
                }
            },
        }
        problems = self.failures(self.workflow(), ci)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml: the step in job 'validate' runs --dispatch-stale", problems[0])
        self.assertIn("belongs to dispatch-stale-audits.yml alone", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_workflow_passes(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:  # PyYAML resolves the bare key `on` as the boolean True.
            data["on"] = data.pop(True)
        self.assertEqual(list(data["on"]), ["workflow_dispatch"])
        self.assertEqual(
            float(
                data["on"]["workflow_dispatch"]["inputs"][
                    check_workflows.DISPATCH_INPUT
                ]["default"]
            ),
            check_workflows.dispatch_bound(),
        )
        self.assertEqual(data["concurrency"]["group"], check_workflows.DISPATCH_GROUP)
        self.assertFalse(data["concurrency"]["cancel-in-progress"])
        self.assertEqual(self.failures(data), [])

    def test_the_bound_is_read_from_the_script(self):
        # The default in the workflow and the bound the script applies are one number: a
        # second literal here would certify a workflow the script had already left.
        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / check_workflows.DISPATCH_SCRIPT
        )
        spec = importlib.util.spec_from_file_location("check_audit_runs", path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        self.assertEqual(check_workflows.dispatch_bound(), script.MAX_AGE_HOURS)

    def test_the_reader_follows_the_script_it_is_given(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "check-audit-runs.py"
            path.write_text("MAX_AGE_HOURS = 12.5\n", encoding="utf-8")
            self.assertEqual(check_workflows.dispatch_bound(path), 12.5)
            path.write_text('MAX_AGE_HOURS = "36"\n', encoding="utf-8")
            self.assertIsNone(check_workflows.dispatch_bound(path))


class TipSchedule(unittest.TestCase):
    """`.github/workflows/ci.yml` must keep the daily run that judges a quiet tip."""

    def setUp(self):
        check_workflows.problems.clear()

    def workflow(self):
        return {
            "on": {
                "push": {"branches": ["main"]},
                "pull_request": None,
                "workflow_dispatch": None,
                "workflow_call": None,
                "schedule": [{"cron": "23 5 * * *"}],
            },
            "jobs": {},
        }

    def failures(self, data):
        quiet(check_workflows.check_tip_schedule, ".github/workflows/ci.yml", data)
        return list(check_workflows.problems)

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_a_missing_file_fails(self):
        self.assert_fails(None, "is never judged at the tip")

    def test_a_workflow_with_no_schedule_fails(self):
        data = self.workflow()
        del data["on"]["schedule"]
        self.assert_fails(data, "no schedule cron")

    def test_a_cron_that_does_not_fire_every_day_fails(self):
        data = self.workflow()
        data["on"]["schedule"] = [{"cron": "23 5 * * 1"}]
        self.assert_fails(data, "does not run every day")

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_workflow_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / check_workflows.CI_WORKFLOW
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(self.failures(data), [])


class WeeklyScanSchedule(unittest.TestCase):
    """`.github/workflows/codeql.yml` must keep the weekly cron the audit watch ages."""

    def setUp(self):
        check_workflows.problems.clear()

    def workflow(self):
        return {
            "on": {
                "push": {"branches": ["main"]},
                "pull_request": None,
                "schedule": [{"cron": "37 21 * * 5"}],
            },
            "jobs": {},
        }

    def failures(self, data):
        quiet(
            check_workflows.check_codeql_schedule,
            ".github/workflows/codeql.yml",
            data,
        )
        return list(check_workflows.problems)

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_a_missing_file_fails(self):
        self.assert_fails(None, "is missing")

    def test_a_workflow_with_no_on_mapping_fails(self):
        data = self.workflow()
        data["on"] = 42
        self.assert_fails(data, "no on: mapping")

    def test_a_workflow_with_no_schedule_fails(self):
        # The watch only ages a run: with the schedule gone it waits forever, so this is
        # the one failure nothing else in the repository would report.
        data = self.workflow()
        del data["on"]["schedule"]
        self.assert_fails(data, "no schedule cron")

    def test_a_schedule_without_a_cron_fails(self):
        data = self.workflow()
        data["on"]["schedule"] = [{}]
        self.assert_fails(data, "no schedule cron")

    def test_a_monthly_cron_fails(self):
        data = self.workflow()
        data["on"]["schedule"] = [{"cron": "37 21 1 * *"}]
        self.assert_fails(data, "does not fire every week")

    def test_a_cron_restricted_to_one_month_fails(self):
        data = self.workflow()
        data["on"]["schedule"] = [{"cron": "37 21 * 12 *"}]
        self.assert_fails(data, "does not fire every week")

    def test_a_cron_naming_two_days_a_week_passes(self):
        data = self.workflow()
        data["on"]["schedule"] = [{"cron": "37 21 * * 1,4"}]
        self.assertEqual(self.failures(data), [])

    def test_a_daily_cron_passes(self):
        # More often than weekly is what the eight-day bound tolerates.
        data = self.workflow()
        data["on"]["schedule"] = [{"cron": "37 21 * * *"}]
        self.assertEqual(self.failures(data), [])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_the_shipped_workflow_passes(self):
        import yaml

        path = (
            pathlib.Path(__file__).resolve().parent.parent
            / ".github"
            / "workflows"
            / check_workflows.CODEQL_WORKFLOW
        )
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(self.failures(data), [])


class KeyRule(unittest.TestCase):
    """A key GitHub does not read at its level is a step or a setting that is not there."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, data):
        quiet(check_workflows.check_keys, "probe.yml", data)
        return list(check_workflows.problems)

    def job(self, **fields):
        base = {
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 15,
            "steps": [{"name": "probe", "run": "echo ok"}],
        }
        base.update(fields)
        return base

    def workflow(self, jobs=None, **fields):
        data = {
            "name": "probe",
            "on": {"pull_request": None},
            "jobs": jobs if jobs is not None else {"probe": self.job()},
        }
        data.update(fields)
        return data

    def assert_fails(self, data, expected):
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_every_key_github_reads_passes(self):
        step = {
            "id": "probe",
            "name": "probe",
            "if": "always()",
            "run": "echo ok",
            "shell": "bash",
            "working-directory": ".",
            "timeout-minutes": 5,
            "continue-on-error": False,
            "env": {"A": "1"},
        }
        job = {
            "name": "probe",
            "runs-on": "ubuntu-latest",
            "needs": [],
            "if": "always()",
            "timeout-minutes": 15,
            "strategy": {"matrix": {"node": [20]}},
            "env": {"A": "1"},
            "defaults": {"run": {"shell": "bash"}},
            "permissions": {"contents": "read"},
            "concurrency": "probe",
            "steps": [step],
        }
        data = self.workflow(
            jobs={"probe": job},
            permissions={"contents": "read"},
            env={"A": "1"},
            defaults={"run": {"shell": "bash"}},
            concurrency="probe",
        )
        self.assertEqual(self.failures(data), [])

    def test_a_reusable_workflow_call_passes(self):
        call = {
            "uses": f"org/repo/.github/workflows/ci.yml@{SHA}",
            "with": {"leg": "one"},
            "secrets": "inherit",
            "needs": "build",
        }
        self.assertEqual(self.failures(self.workflow(jobs={"call": call})), [])

    def test_a_bare_on_key_passes(self):
        # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
        data = {True: {"pull_request": None}, "jobs": {"probe": self.job()}}
        self.assertEqual(self.failures(data), [])

    def test_a_top_level_steps_list_fails(self):
        data = self.workflow()
        data["steps"] = [{"name": "Scheduled Milestones", "uses": f"readmeio/x@{SHA}"}]
        self.assert_fails(data, "the top-level key 'steps'")
        self.assertIn("jobs.<id>.steps", self.failures(data)[0])

    def test_a_job_key_github_does_not_read_fails(self):
        job = self.job(runtime="node20")
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "job 'probe' writes the key 'runtime'",
        )

    def test_a_step_key_github_does_not_read_fails(self):
        job = self.job(steps=[{"name": "probe", "run": "echo ok", "shells": "bash"}])
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "job 'probe' step 1 writes the key 'shells'",
        )

    def test_a_trigger_filter_github_does_not_read_fails(self):
        data = self.workflow(on={"pull_request": {"branch": "main"}})
        self.assert_fails(data, "`on.pull_request` writes the key 'branch'")
        self.assertIn("branches", self.failures(data)[0])

    def test_a_misspelled_event_fails(self):
        data = self.workflow(on={"pull_requests": None})
        self.assert_fails(data, "`on` names the event 'pull_requests'")

    def test_a_dispatch_input_key_github_does_not_read_fails(self):
        spec = {
            "workflow_dispatch": {"inputs": {"tag": {"descripton": "d", "required": True}}}
        }
        self.assert_fails(
            self.workflow(on=spec),
            "`on.workflow_dispatch.inputs.tag` writes the key 'descripton'",
        )

    def test_a_workflow_call_output_and_secret_key_fails(self):
        spec = {
            "workflow_call": {
                "outputs": {"sha": {"values": "${{ jobs.probe.outputs.sha }}"}},
                "secrets": {"token": {"requird": True}},
            }
        }
        problems = self.failures(self.workflow(on=spec))
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("`on.workflow_call.outputs.sha` writes the key 'values'", problems[0])
        self.assertIn("`on.workflow_call.secrets.token` writes the key 'requird'", problems[1])

    def test_a_schedule_entry_must_hold_only_cron(self):
        data = self.workflow(on={"schedule": [{"crons": "23 5 * * *"}]})
        self.assert_fails(data, "`on.schedule` entry 1 writes the key 'crons'")

    def test_a_strategy_key_github_does_not_read_fails(self):
        job = self.job(strategy={"matrix": {"node": [20]}, "max-parallels": 2})
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "job 'probe' names the strategy key 'max-parallels'",
        )

    def test_every_trigger_and_strategy_key_passes(self):
        spec = {
            "push": {"branches": ["main"], "tags": ["v*"], "paths": ["Tools/*"]},
            "pull_request": {"paths": ["Tools/*"], "types": ["opened"]},
            "workflow_run": {"workflows": ["ci"], "types": ["completed"]},
            "release": {"types": ["published"]},
            "image_version": {"names": ["runner"], "versions": ["1"], "types": ["created"]},
            "pull_request_comment": {"types": ["created"]},
            "schedule": [{"cron": "23 5 * * *"}],
            "workflow_dispatch": {
                "inputs": {
                    "tag": {
                        "description": "d",
                        "required": True,
                        "default": "v1",
                        "type": "string",
                        "options": ["a"],
                    }
                }
            },
            "workflow_call": {
                "inputs": {"leg": {"description": "d", "required": True, "type": "string"}},
                "outputs": {"sha": {"description": "d", "value": "${{ jobs.probe.outputs.sha }}"}},
                "secrets": {"token": {"description": "d", "required": True}},
            },
        }
        job = self.job(
            strategy={"matrix": {"node": [20]}, "fail-fast": False, "max-parallel": 2}
        )
        self.assertEqual(self.failures(self.workflow(jobs={"probe": job}, on=spec)), [])

    def test_a_list_of_events_passes(self):
        self.assertEqual(self.failures(self.workflow(on=["push", "pull_request"])), [])

    @unittest.skipUnless(HAVE_YAML, "the shipped files are read with PyYAML")
    def test_every_shipped_workflow_passes(self):
        import yaml

        for path in check_workflows.workflow_paths():
            text = path.read_text(encoding="utf-8")
            self.assertEqual(self.failures(yaml.safe_load(text)), [], path.name)

    def test_concurrency_queue_max_passes(self):
        job = self.job(
            concurrency={
                "group": "probe-group",
                "cancel-in-progress": False,
                "queue": "max",
            }
        )
        data = self.workflow(jobs={"probe": job})
        self.assertEqual(self.failures(data), [])

    def test_a_concurrency_key_github_does_not_read_fails(self):
        job = self.job(
            concurrency={"group": "probe-group", "pending": "max"}
        )
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "writes the concurrency key 'pending'",
        )

    def test_a_concurrency_queue_value_other_than_single_or_max_fails(self):
        job = self.job(
            concurrency={"group": "probe-group", "queue": "all"}
        )
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "sets concurrency.queue to 'all'",
        )

    def test_an_explicit_null_concurrency_queue_fails(self):
        job = self.job(concurrency={"group": "probe-group", "queue": None})
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "sets concurrency.queue to None",
        )

    def test_queue_max_with_cancel_in_progress_true_fails(self):
        job = self.job(
            concurrency={
                "group": "probe-group",
                "cancel-in-progress": True,
                "queue": "max",
            }
        )
        self.assert_fails(
            self.workflow(jobs={"probe": job}),
            "combines concurrency `queue: max` with `cancel-in-progress: true`",
        )


@unittest.skipUnless(HAVE_YAML, "a repeated key is read from PyYAML's node tree")
class DuplicateKeyRule(unittest.TestCase):
    """A mapping that writes one key twice loses the first without a word."""

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, text):
        import yaml

        quiet(check_workflows.check_duplicate_keys, "probe.yml", text, yaml)
        return list(check_workflows.problems)

    def test_a_second_jobs_block_is_reported_at_its_line(self):
        text = (
            "name: probe\n"
            "jobs:\n"
            "  a:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo ok\n"
            "jobs:\n"
            "  b:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo ok\n"
        )
        problems = self.failures(text)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("probe.yml:7:", problems[0])
        self.assertIn("the top level writes the key 'jobs' twice", problems[0])

    def test_a_job_key_twice_is_reported(self):
        text = (
            "jobs:\n"
            "  probe:\n"
            "    runs-on: ubuntu-latest\n"
            "    runs-on: windows-latest\n"
        )
        problems = self.failures(text)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("jobs.probe writes the key 'runs-on' twice", problems[0])

    def test_a_step_key_twice_is_reported(self):
        text = (
            "jobs:\n"
            "  probe:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo one\n"
            "        run: echo two\n"
        )
        problems = self.failures(text)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("jobs.probe.steps[1] writes the key 'run' twice", problems[0])

    def test_a_file_with_no_repeat_is_quiet(self):
        text = (
            "jobs:\n"
            "  probe:\n"
            "    runs-on: ubuntu-latest\n"
            "    steps:\n"
            "      - run: echo ok\n"
        )
        self.assertEqual(self.failures(text), [])

    def test_every_shipped_workflow_is_quiet(self):
        for path in check_workflows.workflow_paths():
            text = path.read_text(encoding="utf-8")
            self.assertEqual(self.failures(text), [], path.name)


class DispatcherIssueRule(unittest.TestCase):
    """The dispatcher issue step, held to the script it runs and the self-test beside it.

    The timer is a Worker outside this repository, so a step that stopped calling the
    script would file nothing and the only sign would be a timer that stayed stopped. Each
    case here moves one piece out of the shipped step or the shipped test and asks for the
    failure, so a rule that read something else would go red rather than pass by finding
    nothing.
    """

    LABEL = ".github/workflows/main-health-audit.yml"
    SCRIPT = check_workflows.DISPATCHER_ISSUE_SCRIPT
    TEST = check_workflows.DISPATCHER_ISSUE_TEST

    def setUp(self):
        check_workflows.problems.clear()

    def here(self, name):
        return (pathlib.Path(__file__).resolve().parent / name).read_text(
            encoding="utf-8"
        )

    def sources(self, script=None, test=None):
        """The shipped script and self-test, or mutated text the rule reads instead."""
        return {
            self.SCRIPT: self.here("dispatcher-issue.sh") if script is None else script,
            self.TEST: self.here("test_dispatcher_issue.py") if test is None else test,
        }

    def failures(self, data, **sources):
        quiet(
            check_workflows.check_dispatcher_issue,
            self.LABEL,
            data,
            sources=self.sources(**sources),
        )
        return check_workflows.problems

    def shipped(self):
        import yaml

        path = pathlib.Path(__file__).resolve().parent.parent / self.LABEL
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if True in data:  # PyYAML resolves the bare key `on` as the boolean True.
            data["on"] = data.pop(True)
        return data

    def step(self, data):
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "dispatcher-issue.sh" in str(step.get("run") or "")
        )

    def without(self, data, fragment):
        """The shipped workflow with the one line naming `fragment` taken out."""
        step = self.step(data)
        step["run"] = "\n".join(
            line for line in step["run"].splitlines() if fragment not in line
        )
        return data

    def test_the_shipped_step_passes(self):
        self.assertEqual(self.failures(self.shipped()), [])

    def test_a_step_that_does_not_run_the_script_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace(
            "plan=$(sh Tools/dispatcher-issue.sh", "plan=$(echo Tools/dispatcher-issue.sh"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step runs Tools/dispatcher-issue.sh through sh", problems[0])

    def test_a_step_that_drops_the_log_fails(self):
        problems = self.failures(self.without(self.shipped(), "--log"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never passes --log", problems[0])

    def test_a_step_that_drops_the_run_url_fails(self):
        problems = self.failures(self.without(self.shipped(), "--run-url"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never passes --run-url", problems[0])

    def test_a_drill_passed_as_a_literal_fails(self):
        # The input is the only thing that makes a run a drill: a literal `false` would go
        # out on the run that asked for one, and a literal `true` would drill every run.
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace(
            '--drill "${{ inputs.%s }}"' % check_workflows.DISPATCHER_ISSUE_INPUT,
            '--drill "false"',
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pass inputs.simulate_dispatcher", problems[0])

    def test_a_drill_read_from_another_input_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace(
            "inputs.%s" % check_workflows.DISPATCHER_ISSUE_INPUT, "inputs.simulate_pr_stall"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pass inputs.simulate_dispatcher", problems[0])

    def test_a_step_that_drops_an_output_file_fails(self):
        # Each flag names a file the plan's action reads back, and a flag dropped here
        # leaves the step reading a name no run wrote.
        for argument in check_workflows.DISPATCHER_ISSUE_OUTPUTS:
            with self.subTest(argument=argument):
                check_workflows.problems.clear()
                problems = self.failures(self.without(self.shipped(), argument))
                self.assertEqual(len(problems), 1, problems)
                self.assertIn(f"never passes {argument} a path", problems[0])

    def test_a_missing_script_fails(self):
        problems = self.failures(self.shipped(), script="")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Tools/dispatcher-issue.sh is missing or empty", problems[0])

    def test_a_missing_self_test_fails(self):
        problems = self.failures(self.shipped(), test="")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Tools/test_dispatcher_issue.py is missing or empty", problems[0])

    def test_a_self_test_that_never_names_the_script_fails(self):
        test = self.here("test_dispatcher_issue.py").replace(
            "dispatcher-issue.sh", "the issue script"
        )
        problems = self.failures(self.shipped(), test=test)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never names dispatcher-issue.sh", problems[0])

    def test_a_self_test_that_never_launches_the_script_fails(self):
        # Naming the script is not running it: a test that stopped calling it would stay
        # green while every branch of the script went unexercised.
        test = self.here("test_dispatcher_issue.py").replace("subprocess", "launcher")
        problems = self.failures(self.shipped(), test=test)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never launches it with subprocess", problems[0])


class Wiring(unittest.TestCase):
    def test_guarded_workflows_are_the_three_that_can_repeat(self):
        self.assertEqual(
            check_workflows.CONCURRENCY_WORKFLOWS,
            ("ci.yml", "release.yml", "verify-release.yml"),
        )

    def test_gated_workflows_are_the_push_and_release_gates(self):
        self.assertEqual(check_workflows.GATED_WORKFLOWS, ("ci.yml", "release.yml"))

    def test_every_guarded_workflow_keys_on_the_run_id(self):
        root = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows"
        for name in check_workflows.CONCURRENCY_WORKFLOWS:
            text = (root / name).read_text(encoding="utf-8")
            self.assertIn("github.run_id", text, name)


if __name__ == "__main__":
    unittest.main()
