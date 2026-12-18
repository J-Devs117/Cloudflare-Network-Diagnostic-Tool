#!/usr/bin/env python3
"""Self-test for the close step in `.github/workflows/codeql-cron-watch.yml`.

`Tools/check-audit-runs.py --check-codeql-cron` exits zero when an API answer or date
cannot be read, and prints `unknown` rather than `ok`. A passing job would otherwise run
the close step and close an open issue that reports a dead CodeQL cron, claiming the
schedule fired. The closer therefore closes only when the check log carries a line
starting with `ok `.

Each case runs the workflow's own `run:` block, extracted from the workflow rather than
copied, against a fake `gh` on `PATH` that logs every call. An `unknown` answer and a
missing log both leave every open issue alone; an `ok` line still closes the issue. The
fake `gh` answers the comments call with only the bot's comment when the call filters
`github-actions[bot]`, and with a participant's newer comment when it does not.

    python3 Tools/test_codeql_cron_watch.py

Stdlib plus PyYAML to read the workflow, and `bash` to run the block; the tests skip when
either is missing rather than failing for the wrong reason.
"""

import importlib.util
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "codeql-cron-watch.yml"
STEP = "Close the cron issue when the check passes"
LOG = "codeql-cron-watch.log"
HAVE_YAML = importlib.util.find_spec("yaml") is not None
HAVE_BASH = shutil.which("bash") is not None

# Stands in for `gh`: it logs the call it was given and answers the issue lookup with one
# open issue whose newest report predates this run, so an `ok` log reaches a close. The
# comments call returns the bot's comment only when the `--jq` filter selects
# `github-actions[bot]`, so a close that read a participant's comment instead stays open.
GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >>"${GH_CALLS}"
case "$*" in
  "issue list"*) printf '42\\n' ;;
  "issue view"*) printf 'issue body names https://github.com/owner/name/actions/runs/%s\\n' "${GH_BODY_RUN:-100}" ;;
  "api --paginate"*)
    case "$*" in
      *'select(.user.login == "github-actions[bot]")'*)
        printf 'bot comment names https://github.com/owner/name/actions/runs/%s\\n' "${GH_COMMENT_RUN:-100}" ;;
      *)
        printf 'participant comment names https://github.com/owner/name/actions/runs/999\\n' ;;
    esac
    ;;
esac
exit 0
"""


def step_script():
    """The close step's `run:` block, as the workflow ships it."""
    import yaml

    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    for job in data["jobs"].values():
        for step in job.get("steps", []):
            if step.get("name") == STEP:
                return step["run"]
    raise AssertionError(f"{WORKFLOW.name} has no step named {STEP!r}")


@unittest.skipUnless(HAVE_YAML, "PyYAML is not installed, so the step cannot be read")
@unittest.skipUnless(HAVE_BASH, "bash is not installed, so the step cannot be run")
class CloserGuard(unittest.TestCase):
    def setUp(self):
        self.work = pathlib.Path(tempfile.mkdtemp(prefix="codeql-cron-watch."))
        self.addCleanup(shutil.rmtree, self.work, True)

        script = (
            step_script()
            .replace("${{ github.repository }}", "owner/name")
            .replace("${{ github.server_url }}", "https://github.com")
            .replace("${{ github.run_id }}", "123")
        )
        self.script = self.work / "step.sh"
        self.script.write_text(script, encoding="utf-8")

        self.bin = self.work / "bin"
        self.bin.mkdir()
        write = self.bin / "gh"
        write.write_text(GH, encoding="utf-8")
        write.chmod(0o755)

        self.log = self.work / LOG
        self.calls = self.work / "calls.log"

    def run_closer(self, log, comment_run=None):
        if log is None:
            self.log.unlink(missing_ok=True)
        else:
            self.log.write_text(log, encoding="utf-8")
        self.calls.write_text("", encoding="utf-8")
        env = {
            "PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}",
            "HOME": str(self.work),
            "GH_TOKEN": "test-token",
            "GH_REPO": "owner/name",
            "GH_CALLS": str(self.calls),
        }
        if comment_run is not None:
            env["GH_COMMENT_RUN"] = str(comment_run)
        proc = subprocess.run(
            ["bash", "-eo", "pipefail", str(self.script)],
            cwd=self.work,
            env=env,
            capture_output=True,
            encoding="utf-8",
            text=True,
        )
        return proc, self.calls.read_text(encoding="utf-8").splitlines()

    def test_an_unknown_answer_skips_the_close(self):
        proc, calls = self.run_closer(
            "unknown codeql.yml: api.github.com answered HTTP 403, so nothing is known "
            "about its `schedule`\n"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("the check did not confirm the cron fired", proc.stdout)
        self.assertEqual(calls, [])

    def test_a_missing_log_skips_the_close(self):
        proc, calls = self.run_closer(None)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("the check did not confirm the cron fired", proc.stdout)
        self.assertEqual(calls, [])

    def test_an_ok_line_still_closes_the_issue(self):
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(
            any(call.startswith("issue close 42") for call in calls), calls
        )

    def test_the_closer_reads_paged_bot_comments_only(self):
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        api_calls = [call for call in calls if call.startswith("api --paginate ")]
        self.assertTrue(api_calls, calls)
        for call in api_calls:
            self.assertIn('select(.user.login == "github-actions[bot]")', call)
        self.assertTrue(
            any(call.startswith("issue close 42") for call in calls), calls
        )

    def test_a_newer_bot_comment_keeps_the_issue_open(self):
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n",
            comment_run=124,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(
            any(call.startswith("issue close ") for call in calls), calls
        )
        self.assertIn("reported on issue #42", proc.stdout)

    def test_a_longer_run_id_keeps_the_issue_open(self):
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n",
            comment_run="999999999999999999",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertFalse(
            any(call.startswith("issue close ") for call in calls), calls
        )

    def test_a_same_length_but_smaller_run_id_still_closes(self):
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n",
            comment_run=119,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(
            any(call.startswith("issue close 42") for call in calls), calls
        )

    def test_an_oversized_run_id_is_ignored(self):
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n",
            comment_run="100000000000000000000",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(
            any(call.startswith("issue close 42") for call in calls), calls
        )

    def test_a_participant_comment_cannot_steer_the_close(self):
        # The fake `gh` returns a participant's newer run when the comments call does not
        # filter `github-actions[bot]`, so a closer that dropped the filter stays open here.
        proc, calls = self.run_closer(
            "ok codeql.yml's `schedule` last fired 20.0h ago "
            "(2026-12-17T21:00:00Z, success)\n"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("999", " ".join(calls))
        self.assertTrue(
            any(call.startswith("issue close 42") for call in calls), calls
        )


if __name__ == "__main__":
    unittest.main()
