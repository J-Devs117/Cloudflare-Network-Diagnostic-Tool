#!/usr/bin/env python3
"""Run Tools/issue-newest.py against a fake `gh`, one case per branch.

The helper is the only place the run-id guard lives. These cases pin what it reads, which
sources count, and that a newer report blocks both an edit and a close.

    python3 Tools/test_issue_newest.py
"""

import os
import pathlib
# qlty-ignore(bandit:B404): the test starts the helper as a child process.
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SCRIPT = HERE / "issue-newest.py"
REPO = "owner/repo"

FAKE_GH = """#!/bin/sh
printf '%s\\n' "$*" >> gh.log
case "$1 $2" in
  'issue view')
    if [ "$GH_VIEW_FAIL" = yes ]; then
      printf 'view failed\\n' >&2
      exit 1
    fi
    cat "$GH_BODY"
    ;;
  'api --paginate')
    if [ "$GH_API_FAIL" = yes ]; then
      printf 'api failed\\n' >&2
      exit 1
    fi
    case "$*" in
      *'select'*'github-actions[bot]'*) cat "$GH_BOT_COMMENTS" ;;
      *) cat "$GH_ALL_COMMENTS" ;;
    esac
    ;;
  'issue edit')
    printf 'edited %s\\n' "$3"
    ;;
  'issue close')
    printf 'closed %s\\n' "$3"
    ;;
  *)
    printf 'unexpected gh call: %s\\n' "$*" >&2
    exit 2
    ;;
esac
"""


class IssueNewestRule(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = pathlib.Path(directory.name)
        gh = self.directory / "gh"
        gh.write_text(FAKE_GH, encoding="utf-8")
        gh.chmod(0o755)
        self.body = self.directory / "body"
        self.bot = self.directory / "bot-comments"
        self.all_comments = self.directory / "all-comments"
        self.body_file = self.directory / "new-body.md"
        self.comment_file = self.directory / "comment.md"
        self.body_file.write_text("new body\n", encoding="utf-8")
        self.comment_file.write_text("new comment\n", encoding="utf-8")

    def compose(self, args, *, body="", comments="", extra_comments=None, **env):
        self.body.write_text(body, encoding="utf-8")
        self.bot.write_text(comments, encoding="utf-8")
        self.all_comments.write_text(
            comments if extra_comments is None else comments + extra_comments,
            encoding="utf-8",
        )
        environment = {
            os.fsencode(key): os.fsencode(value)
            for key, value in os.environ.items()
        }
        values = {
            "PATH": f"{self.directory}:{os.environ.get('PATH', '')}",
            "GH_BODY": str(self.body),
            "GH_BOT_COMMENTS": str(self.bot),
            "GH_ALL_COMMENTS": str(self.all_comments),
            "GH_VIEW_FAIL": "no",
            "GH_API_FAIL": "no",
        }
        values.update(env)
        for key, value in values.items():
            environment[key.encode("utf-8")] = value.encode("utf-8")
        # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.directory,
            env=environment,
            capture_output=True,
            encoding="utf-8",
            text=True,
            timeout=60,
        )

    def calls(self):
        log = self.directory / "gh.log"
        return log.read_text(encoding="utf-8") if log.exists() else ""

    def edit_args(self, source="body", run_id="200", extra=()):
        return [
            "--issue", "7", "--run-id", run_id, "--repo", REPO,
            "--source", source, "--action", "edit", *extra,
        ]

    def close_args(self, source="body-comments", run_id="200", extra=()):
        return [
            "--issue", "7", "--run-id", run_id, "--repo", REPO,
            "--source", source, "--action", "close", *extra,
        ]

    def test_body_source_reads_only_the_opening_line(self):
        body = (
            "The audit failed on run https://github.com/o/r/actions/runs/300\n\n"
            "    detail names https://github.com/o/r/actions/runs/900\n"
        )
        run = self.compose(
            self.edit_args(run_id="300", extra=("--body-file", str(self.body_file))),
            body=body,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("edited 7", run.stdout)
        self.assertIn("issue edit 7 --body-file", self.calls())

    def test_a_newer_body_report_blocks_an_edit(self):
        run = self.compose(
            self.edit_args(run_id="200", extra=("--body-file", str(self.body_file))),
            body="The audit failed on run https://github.com/o/r/actions/runs/300\n",
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("newer than this run 200", run.stdout)
        self.assertNotIn("issue edit", self.calls())

    def test_no_named_run_allows_an_edit(self):
        run = self.compose(
            self.edit_args(run_id="200", extra=("--body-file", str(self.body_file))),
            body="The audit failed before it named a run.\n",
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("edited 7", run.stdout)

    def test_body_comments_source_reads_bot_comments_with_paging(self):
        body = "The audit failed on run https://github.com/o/r/actions/runs/100\n"
        comments = (
            "older https://github.com/o/r/actions/runs/250\n"
            "newer https://github.com/o/r/actions/runs/400\n"
        )
        participant = "participant https://github.com/o/r/actions/runs/999\n"
        run = self.compose(
            self.close_args(run_id="300", extra=("--comment", "fixed")),
            body=body,
            comments=comments,
            extra_comments=participant,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("newer than this run 300", run.stdout)
        self.assertNotIn("issue close", self.calls())
        self.assertIn("api --paginate", self.calls())
        self.assertIn("github-actions[bot]", self.calls())

    def test_body_comments_source_closes_when_this_run_is_newest(self):
        body = "The audit failed on run https://github.com/o/r/actions/runs/100\n"
        comments = "newer https://github.com/o/r/actions/runs/200\n"
        run = self.compose(
            self.close_args(run_id="300", extra=("--comment", "fixed")),
            body=body,
            comments=comments,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("closed 7", run.stdout)
        self.assertIn("issue close 7 --comment fixed", self.calls())

    def test_a_participant_comment_cannot_block_a_close(self):
        body = "The audit failed on run https://github.com/o/r/actions/runs/100\n"
        participant = "participant https://github.com/o/r/actions/runs/999\n"
        run = self.compose(
            self.close_args(run_id="300", extra=("--comment", "fixed")),
            body=body,
            comments="",
            extra_comments=participant,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("closed 7", run.stdout)

    def test_large_run_ids_compare_as_numbers(self):
        body = (
            "The audit failed on run "
            "https://github.com/o/r/actions/runs/100000000000000000\n"
        )
        run = self.compose(
            self.edit_args(
                run_id="99999999999999999",
                extra=("--body-file", str(self.body_file)),
            ),
            body=body,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("newer than this run", run.stdout)
        self.assertNotIn("issue edit", self.calls())

    def test_run_ids_longer_than_eighteen_digits_are_ignored(self):
        body = "The audit failed on run https://github.com/o/r/actions/runs/3300\n"
        run = self.compose(
            self.close_args(run_id="3300", extra=("--comment", "fixed")),
            body=body,
            comments="actions/runs/" + "9" * 19 + "\n",
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("closed 7", run.stdout)

    def test_an_eighteen_digit_run_id_still_counts(self):
        body = "The audit failed on run https://github.com/o/r/actions/runs/3300\n"
        run = self.compose(
            self.close_args(run_id="3300", extra=("--comment", "fixed")),
            body=body,
            comments="actions/runs/" + "9" * 18 + "\n",
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("newer than this run 3300", run.stdout)
        self.assertNotIn("issue close", self.calls())

    def test_body_argument_is_passed_to_edit(self):
        run = self.compose(
            self.edit_args(run_id="200", extra=("--body", "new body")),
            body="The audit failed on run https://github.com/o/r/actions/runs/100\n",
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("edited 7", run.stdout)
        self.assertIn("issue edit 7 --body new body", self.calls())

    def test_comment_file_is_passed_to_close(self):
        run = self.compose(
            self.close_args(
                run_id="200",
                extra=("--comment-file", str(self.comment_file)),
            ),
            body="The audit failed on run https://github.com/o/r/actions/runs/100\n",
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("closed 7", run.stdout)
        self.assertIn("issue close 7 --comment new comment", self.calls())

    def test_a_failed_view_writes_nothing(self):
        run = self.compose(
            self.edit_args(run_id="200", extra=("--body-file", str(self.body_file))),
            body="unused\n",
            GH_VIEW_FAIL="yes",
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("issue edit", self.calls())

    def test_a_failed_comments_read_writes_nothing(self):
        run = self.compose(
            self.close_args(run_id="200", extra=("--comment", "fixed")),
            body="The audit failed on run https://github.com/o/r/actions/runs/100\n",
            GH_API_FAIL="yes",
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("issue close", self.calls())

    def test_a_bad_run_id_is_refused(self):
        run = self.compose(
            self.edit_args(run_id="abc", extra=("--body-file", str(self.body_file))),
            body="unused\n",
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("issue edit", self.calls())

    def test_a_missing_comment_file_writes_nothing(self):
        run = self.compose(
            self.close_args(
                run_id="200",
                extra=("--comment-file", str(self.directory / "missing.md")),
            ),
            body="The audit failed on run https://github.com/o/r/actions/runs/100\n",
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn("issue close", self.calls())


if __name__ == "__main__":
    unittest.main()
