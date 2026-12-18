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
import asyncio
import contextlib
import importlib.util
import io
import json
import os
import pathlib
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
DRILL_ISSUE = "Audit drill: nothing was judged"
CAP = (
    "if [ -f " + check_workflows.ISSUE_CAP + " ]; then\n"
    "  detail=$(printf '%s\\n' \"$detail\" | sh " + check_workflows.ISSUE_CAP + ")\n"
    "fi\n"
)


def run_bash(script, *, input="", cwd=None, env=None):
    """Run a bash script with stdin and return CompletedProcess.

    The helper resolves bash to an absolute path and passes only "-c" and the script, so
    it does not search a partial path or add unrequested shell arguments.
    """
    bash = shutil.which("bash")
    if bash is None:
        raise unittest.SkipTest("requires bash")

    async def communicate():
        process = await asyncio.create_subprocess_exec(
            os.fsencode(bash), b"-c", script.encode("utf-8"),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=os.fsencode(cwd) if cwd else None,
            env=env,
        )
        stdout, stderr = await process.communicate(input.encode("utf-8"))
        return (
            process.returncode,
            stdout.decode("utf-8"),
            stderr.decode("utf-8"),
        )

    code, stdout, stderr = asyncio.run(communicate())
    return subprocess.CompletedProcess([bash, "-c", script], code, stdout, stderr)


class IssueAuthorContract(unittest.TestCase):
    @unittest.skipUnless(shutil.which("jq"), "the workflow lookup uses a jq expression")
    def test_shipped_lookups_select_the_bot_and_exclude_participants(self):
        workflows = TOOL.parent.parent / ".github" / "workflows"
        lookups = [
            (path.name, line.strip())
            for path in workflows.glob("*.yml")
            for line in path.read_text(encoding="utf-8").splitlines()
            if "number=$(gh issue list" in line
        ]
        self.assertTrue(lookups)
        gh_stub = '''gh() {
  while [ "$#" -gt 0 ]; do
    if [ "$1" = --jq ]; then shift; jq -r "$1"; return; fi
    shift
  done
  return 1
}
AUDIT_ISSUE='Audit issue'
issue_title=$(jq -cn --arg title "$AUDIT_ISSUE" '$title')
DEADLINE_ISSUE='Audit issue'
PR_RUNS_ISSUE='Audit issue'
DISPATCH_ISSUE='Audit issue'
'''
        participant = {"number": 1, "title": "Audit issue", "author": {"login": "participant"}}
        for login in ("app/github-actions", "github-actions[bot]", "github-actions"):
            bot = {"number": 2, "title": "Audit issue", "author": {"login": login}}
            wrong_title = {"number": 3, "title": "Another issue", "author": {"login": login}}
            for path, lookup in lookups:
                for issues, expected in (([participant, wrong_title, bot], "2"), ([participant, wrong_title], "")):
                    with self.subTest(login=login, workflow=path, lookup=lookup, expected=expected):
                        result = run_bash(
                            "set -o pipefail\n"
                            + gh_stub + lookup + '\nprintf "%s" "$number"',
                            input=json.dumps(issues),
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stdout, expected)

    @unittest.skipUnless(HAVE_YAML and shutil.which("jq"), "requires PyYAML and jq")
    def test_release_report_uses_platform_orders_and_persists_passes(self):
        import hashlib
        import yaml

        path = TOOL.parent.parent / ".github/workflows/verify-release.yml"
        job = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["report"]
        steps = {
            "failure": next(step["run"] for step in job["steps"]
                            if "gh issue create" in step.get("run", "")),
            "pass": next(step["run"] for step in job["steps"]
                         if "gh issue create" not in step.get("run", "")
                         and "reconcile_alert" in step.get("run", "")),
        }
        ARCHIVE = "archive-bytes"
        SUMS = "sums-bytes"

        def asset_id(archive=ARCHIVE, sums=SUMS):
            return (hashlib.sha256(archive.encode()).hexdigest() + ":"
                    + hashlib.sha256(sums.encode()).hexdigest())

        def marker(result, platform, order, run=None, assets=None):
            text = (f"<!-- verify-release result={result} tag=v1.2.3 "
                    f"platform={platform} order={order}")
            if assets is not None:
                text += f" assets={assets}"
            if run is not None:
                text += f" run={run}"
            return text + " -->"

        fake_gh = r"""gh() {
  case "$1 $2" in
    'issue list')
      if [ -n "$SUCCESSOR_ISSUE" ] && { [ ! -f successor-state ] || [ "$(cat successor-state)" = OPEN ]; }; then printf '%s\n' "$SUCCESSOR_ISSUE"
      elif [ "$OPEN_ISSUE" = yes ] && { [ ! -f alert-state ] || [ "$(cat alert-state)" = OPEN ]; } && { [ ! -f alert-title ] || [ "$(cat alert-title)" = "$AUDIT_ISSUE" ]; }; then printf '2\n'
      elif [ -f alert-body ] && { [ ! -f alert-state ] || [ "$(cat alert-state)" = OPEN ]; } && [ "$(cat alert-title 2>/dev/null)" = "$AUDIT_ISSUE" ]; then printf '2\n'; cat alert-title > listed-title; fi ;;
    'issue view')
      if [ "$3" = 3 ]; then
        if [ "${@: -1}" = '.state' ]; then
          if [ -f journal-state ]; then cat journal-state; else printf 'OPEN\n'; fi
        else
          cat journal
        fi
      elif [ "$3" = 5 ]; then
        if [ "${@: -1}" = '.state' ]; then
          if [ -f successor-state ]; then cat successor-state; else printf '%s\n' "${SUCCESSOR_STATE:-OPEN}"; fi
        else
          printf '%s\n' "$SUCCESSOR_BODY"
        fi
      elif [ "${@: -1}" = '.state' ]; then
        if [ "$VIEW_FAIL" = yes ]; then return 1; fi
        if [ -f alert-state ]; then cat alert-state
        elif [ "$OPEN_ISSUE" = yes ]; then printf 'OPEN\n'
        else printf 'CLOSED\n'
        fi
      else
        if [ -f alert-body ]; then cat alert-body; cp alert-body viewed-alert-body; else printf '%s\n' "$ISSUE_BODY"; fi
      fi ;;
    'api --paginate')
      case "$3" in
        *'?state=all&creator=github-actions%5Bbot%5D&per_page=100')
          if [ "$HISTORY_READ_ERROR" = yes ]; then return 1; fi
          if [ -f journal ]; then printf '3\n'; fi ;;
        *'/comments')
          if [ "$COMMENT_ERROR" = yes ]; then return 1; fi
          issue=${3#*/issues/}
          issue=${issue%%/*}
          if [ -f "issue-comments-$issue" ]; then cat "issue-comments-$issue"; fi ;;
        *) return 2 ;;
      esac ;;
    'api repos/owner/repo/issues')
      body=''
      for arg in "$@"; do
        case "$arg" in body=*) body="${arg#body=}" ;; esac
      done
      printf '%s\n' "$body" > journal
      printf 'OPEN\n' > journal-state
      printf '3\n' ;;
    'api --method')
      target=''
      body=''
      state=''
      for arg in "$@"; do
        case "$arg" in
          repos/owner/repo/issues/*) target="${arg##*/}" ;;
          body=*) body="${arg#body=}" ;;
          state=*) state="${arg#state=}" ;;
        esac
      done
      if [ "$target" != 3 ]; then
        printf 'unexpected PATCH target: %s\n' "$target" >&2
        return 22
      fi
      if [ -f fail-next-patch ]; then rm -f fail-next-patch; return 1; fi
      if [ -n "$body" ]; then printf '%s\n' "$body" > journal; fi
      if [ -n "$state" ]; then printf '%s\n' "$state" | tr '[:lower:]' '[:upper:]' > journal-state; fi ;;
    'issue close')
      printf '%s\n' "$5" >> "issue-comments-$3"
      if [ "$3" = 2 ]; then
        printf 'CLOSED\n' > alert-state
        if [ -n "$POST_COMMENTS" ]; then printf '%s\n' "$POST_COMMENTS" >> "issue-comments-$3"; fi
      elif [ "$3" = 5 ]; then
        printf 'CLOSED\n' > successor-state
      fi
      printf 'closed #%s\n' "$3" ;;
    'issue reopen') if [ "$REOPEN_FAIL" = yes ]; then return 1; fi
      if [ "$3" = 2 ]; then printf 'OPEN\n' > alert-state; elif [ "$3" = 5 ]; then printf 'OPEN\n' > successor-state; fi; printf 'reopened #%s\n' "$3" ;;
    'issue comment')
      if [ "$ISSUE_COMMENT_FAIL" = yes ]; then return 1; fi
      printf 'commented #%s\n' "$3"
      take=''
      for arg in "$@"; do
        if [ "$take" = yes ]; then
          cat "$arg" >> "issue-comments-$3"
          printf '\n' >> "issue-comments-$3"
          break
        fi
        if [ "$arg" = '--body-file' ]; then take=yes; fi
      done
      prev=''
      for arg in "$@"; do
        if [ "$prev" = '--body' ]; then printf '%s\n' "$arg" >> "issue-comments-$3"; fi
        prev="$arg"
      done
      if [ -n "$PASS_ON_COMMENT" ]; then
        printf '%s\n' "$PASS_ON_COMMENT" > journal
        if [ "$3" = 5 ]; then printf 'CLOSED\n' > successor-state; else printf 'CLOSED\n' > alert-state; fi
      fi ;;
    'issue create')
      take=''
      for arg in "$@"; do
        if [ "$take" = yes ]; then cp "$arg" created-body; break; fi
        if [ "$arg" = '--body-file' ]; then take=yes; fi
      done
      printf '%s\n' "$title" > created-title
      printf '%s\n' "$title" > alert-title
      cp created-body alert-body
      printf 'OPEN\n' > alert-state
      printf 'created alert\n' ;;
    'release download')
      dir='.'
      want_archive=no
      want_sums=no
      prev=''
      for arg in "$@"; do
        if [ "$prev" = '--dir' ]; then dir="$arg"; fi
        if [ "$prev" = '--pattern' ]; then
          if [ "$arg" = 'mcp-installer-pack.tar.gz' ]; then want_archive=yes; fi
          if [ "$arg" = 'SHA256SUMS' ]; then want_sums=yes; fi
        fi
        prev="$arg"
      done
      if [ "$RELEASE_DOWNLOAD_FAIL" = yes ]; then printf 'download failed\n' >&2; return 1; fi
      if [ "$RECHECK_DOWNLOAD_FAIL" = yes ]; then
        case "$dir" in *recheck*) printf 'recheck download failed\n' >&2; return 1 ;; esac
      fi
      if [ "$FINAL_RECHECK_DOWNLOAD_FAIL" = yes ]; then
        case "$dir" in
          *recheck*)
            count=0
            if [ -f recheck-count ]; then count=$(cat recheck-count); fi
            count=$((count + 1))
            printf '%s\n' "$count" > recheck-count
            if [ "$count" -ge 2 ]; then printf 'final recheck download failed\n' >&2; return 1; fi ;;
        esac
      fi
      source_archive="$RELEASE_ARCHIVE"
      source_sums="$RELEASE_SUMS"
      case "$dir" in
        *recheck*)
          if [ -n "$RECHECK_ARCHIVE" ]; then source_archive="$RECHECK_ARCHIVE"; fi
          if [ -n "$RECHECK_SUMS" ]; then source_sums="$RECHECK_SUMS"; fi ;;
      esac
      mkdir -p "$dir"
      if [ "$want_archive" = yes ]; then printf '%s' "$source_archive" > "$dir/mcp-installer-pack.tar.gz"; fi
      if [ "$want_sums" = yes ]; then printf '%s' "$source_sums" > "$dir/SHA256SUMS"; fi
      if [ "$want_archive" != yes ] && [ "$want_sums" != yes ]; then return 1; fi ;;
    *) return 2 ;;
  esac
}
"""

        def report(directory, action=None, linux="200", windows="400", body="", post="",
                   alert=True, error=False, passing_comment="",
                   linux_result="success", windows_result="success",
                   linux_assets=None, windows_assets=None,
                   release_archive=ARCHIVE, release_sums=SUMS,
                   recheck_archive="", recheck_sums="", download_fail=False,
                   recheck_download_fail=False, final_recheck_download_fail=False,
                   fail_journal_patch=False,
                   history_read_error=False, run_id="100",
                   view_fail=False, reopen_fail=False, issue_comment_fail=False,
                   successor_issue="", successor_body="", successor_state=""):
            if action is None:
                action = "pass" if linux_result == windows_result == "success" else "failure"
            if action == "failure" and linux_result == windows_result == "success":
                linux_result = "failure"
            script = steps[action]
            current_assets = asset_id(release_archive, release_sums)
            if linux_assets is None:
                linux_assets = current_assets
            if windows_assets is None:
                windows_assets = current_assets
            for expression, value in {
                "github.run_id": run_id, "github.repository": "owner/repo",
                "github.server_url": "https://github.com",
                "inputs.simulate_failure": "true",
                "needs.verify.result": linux_result,
                "needs.verify-windows.result": windows_result,
            }.items():
                script = script.replace("${{ " + expression + " }}", value)
            environment = {os.fsencode(key): os.fsencode(value)
                           for key, value in os.environ.items()}
            values = {
                "GH_REPO": "owner/repo", "RELEASE_TAG": "v1.2.3",
                "AUDIT_ISSUE": "Verify release: v1.2.3 failed verification",
                "OPEN_ISSUE": "yes" if alert else "", "ISSUE_BODY": body,
                "POST_COMMENTS": post, "COMMENT_ERROR": "yes" if error else "",
                "PASS_ON_COMMENT": passing_comment,
                "VERIFY_ORDER": linux, "VERIFY_WINDOWS_ORDER": windows,
                "VERIFY_ASSETS": linux_assets, "VERIFY_WINDOWS_ASSETS": windows_assets,
                "VERIFY_STATE": job["env"]["VERIFY_STATE"],
                "VERIFY_RESULT": linux_result, "VERIFY_WINDOWS_RESULT": windows_result,
                "RELEASE_ARCHIVE": release_archive, "RELEASE_SUMS": release_sums,
                "RECHECK_ARCHIVE": recheck_archive, "RECHECK_SUMS": recheck_sums,
                "RELEASE_DOWNLOAD_FAIL": "yes" if download_fail else "",
                "RECHECK_DOWNLOAD_FAIL": "yes" if recheck_download_fail else "",
                "FINAL_RECHECK_DOWNLOAD_FAIL": "yes" if final_recheck_download_fail else "",
                "HISTORY_READ_ERROR": "yes" if history_read_error else "",
                "VIEW_FAIL": "yes" if view_fail else "",
                "REOPEN_FAIL": "yes" if reopen_fail else "",
                "ISSUE_COMMENT_FAIL": "yes" if issue_comment_fail else "",
                "SUCCESSOR_ISSUE": successor_issue,
                "SUCCESSOR_BODY": successor_body,
                "SUCCESSOR_STATE": successor_state,
            }
            for key, value in values.items():
                environment[key.encode("utf-8")] = value.encode("utf-8")
            if fail_journal_patch:
                (pathlib.Path(directory) / "fail-next-patch").write_text("1", encoding="utf-8")
            return run_bash(fake_gh + script, cwd=directory, env=environment)

        def merge_journal(directory, extra="", served=""):
            script = (
                fake_gh
                + "\nsource <(printf '%s\\n' \"$VERIFY_STATE\")\n"
                "run_id=100\ninit_state\n"
                'served_id="$SERVED"\n'
                'merge_journal_passes "$EXTRA"\n'
            )
            environment = {os.fsencode(key): os.fsencode(value)
                           for key, value in os.environ.items()}
            values = {
                "GH_REPO": "owner/repo", "RELEASE_TAG": "v1.2.3",
                "VERIFY_STATE": job["env"]["VERIFY_STATE"], "EXTRA": extra,
                "SERVED": served,
            }
            for key, value in values.items():
                environment[key.encode("utf-8")] = value.encode("utf-8")
            return run_bash(script, cwd=directory, env=environment)

        assets = asset_id()
        failure = marker("failure", "linux", 250, 105)
        older = marker("failure", "linux", 100, 80)
        windows_failure = marker("failure", "windows", 450, 105)
        for body, post, linux, error, closed, reopened in (
            (failure, "", "200", False, False, False),  # Windows pass cannot clear Linux.
            (failure, "", "300", False, True, False),  # A fresh rerun of run 100 can.
            (windows_failure, "", "500", False, False, False),
            (older, "", "200", False, True, False),
            (older, failure, "200", False, True, True),
            (older, failure + "\n" + marker("pass", "linux", 300, 106, assets), "200", False, True, False),
            (older, "", "200", True, False, False),
        ):
            with self.subTest(body=body, post=post, linux=linux, error=error):
                with tempfile.TemporaryDirectory() as directory:
                    result = report(directory, linux=linux, body=body, post=post, error=error)
                    self.assertEqual(result.returncode, int(error), result.stderr)
                    self.assertEqual("closed #2" in result.stdout, closed)
                    self.assertEqual("reopened #2" in result.stdout, reopened)
                    if closed:
                        comment = (pathlib.Path(directory) / "issue-comments-2").read_text(encoding="utf-8")
                        self.assertIn(marker("pass", "linux", linux, 100, assets), comment)
                        self.assertIn(marker("pass", "windows", 400, 100, assets), comment)

        with tempfile.TemporaryDirectory() as directory:
            unstamped = report(directory, "failure", linux="", alert=False)
            self.assertEqual(unstamped.returncode, 0, unstamped.stderr)
            self.assertIn("created alert", unstamped.stdout)
            created = (pathlib.Path(directory) / "created-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 0, 100, assets), created)
            self.assertEqual(
                (pathlib.Path(directory) / "created-title").read_text(encoding="utf-8").strip(),
                "Verify release: v1.2.3 failed verification",
            )
            next_run = report(directory, "failure", linux="250", alert=False)
            self.assertEqual(next_run.returncode, 0, next_run.stderr)
            self.assertIn("commented #2", next_run.stdout)
            self.assertNotIn("created alert", next_run.stdout)
            self.assertEqual(
                (pathlib.Path(directory) / "listed-title").read_text(encoding="utf-8").strip(),
                "Verify release: v1.2.3 failed verification",
            )
            viewed = (pathlib.Path(directory) / "viewed-alert-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 0, 100, assets), viewed)

        with tempfile.TemporaryDirectory() as directory:
            result = report(directory, alert=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("closed #2", result.stdout)
            journal = pathlib.Path(directory) / "journal"
            self.assertIn(marker("pass", "linux", 200, 100, assets),
                          journal.read_text(encoding="utf-8"))
            late = report(directory, "failure", linux="150", alert=False)
            self.assertEqual(late.returncode, 0, late.stderr)
            self.assertNotIn("created alert", late.stdout)
            unstamped = report(directory, "failure", linux="", alert=False)
            self.assertEqual(unstamped.returncode, 0, unstamped.stderr)
            self.assertIn("created alert", unstamped.stdout)
            newer = report(directory, "failure", linux="250", alert=False)
            self.assertEqual(newer.returncode, 0, newer.stderr)
            self.assertIn("commented #2", newer.stdout)
            self.assertNotIn("created alert", newer.stdout)
            (pathlib.Path(directory) / "alert-state").write_text("OPEN\n", encoding="utf-8")
            closed_during_comment = report(
                directory, "failure", linux="250",
                passing_comment=marker("pass", "linux", 300, 106, assets),
            )
            self.assertEqual(closed_during_comment.returncode, 0, closed_during_comment.stderr)
            self.assertIn("commented #2", closed_during_comment.stdout)
            self.assertNotIn("created alert", closed_during_comment.stdout)
            (pathlib.Path(directory) / "journal").unlink(missing_ok=True)
            (pathlib.Path(directory) / "alert-state").write_text("OPEN\n", encoding="utf-8")
            closed_uncovered = report(
                directory, "failure", linux="250",
                passing_comment=marker("pass", "linux", 200, 106, assets),
            )
            self.assertEqual(closed_uncovered.returncode, 0, closed_uncovered.stderr)
            self.assertIn("commented #2", closed_uncovered.stdout)
            self.assertIn("created alert", closed_uncovered.stdout)
            self.assertEqual(
                (pathlib.Path(directory) / "created-title").read_text(encoding="utf-8").strip(),
                "Verify release: v1.2.3 failed verification",
            )
            follow_up = report(directory, "failure", linux="250", alert=False)
            self.assertEqual(follow_up.returncode, 0, follow_up.stderr)
            self.assertIn("commented #2", follow_up.stdout)
            self.assertNotIn("created alert", follow_up.stdout)
            self.assertEqual(
                (pathlib.Path(directory) / "listed-title").read_text(encoding="utf-8").strip(),
                "Verify release: v1.2.3 failed verification",
            )

        with tempfile.TemporaryDirectory() as directory:
            first = report(directory, alert=False, fail_journal_patch=True)
            self.assertEqual(first.returncode, 1, first.stderr)
            journal_state = pathlib.Path(directory) / "journal-state"
            self.assertEqual(journal_state.read_text(encoding="utf-8").strip(), "OPEN")
            stored = (pathlib.Path(directory) / "journal").read_text(encoding="utf-8")
            retry = report(directory, alert=False)
            self.assertEqual(retry.returncode, 0, retry.stderr)
            self.assertEqual(journal_state.read_text(encoding="utf-8").strip(), "CLOSED")
            self.assertEqual((pathlib.Path(directory) / "journal").read_text(encoding="utf-8"), stored)

        with tempfile.TemporaryDirectory() as directory:
            unreadable = report(
                directory, "failure", linux="250", alert=False, history_read_error=True,
            )
            self.assertEqual(unreadable.returncode, 0, unreadable.stderr)
            self.assertIn("created alert", unreadable.stdout)
            body = (pathlib.Path(directory) / "created-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 250, 100, assets), body)

        with tempfile.TemporaryDirectory() as directory:
            unsaved = report(
                directory, "failure", linux="250", windows="500", alert=False,
                fail_journal_patch=True,
            )
            self.assertEqual(unsaved.returncode, 0, unsaved.stderr)
            self.assertIn("created alert", unsaved.stdout)
            body = (pathlib.Path(directory) / "created-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 250, 100, assets), body)
            self.assertIn(marker("pass", "windows", 500, 100, assets), body)

        with tempfile.TemporaryDirectory() as directory:
            only_windows = report(
                directory, linux="200", windows="450",
                linux_result="success", windows_result="failure", alert=False,
            )
            self.assertEqual(only_windows.returncode, 0, only_windows.stderr)
            self.assertIn("created alert", only_windows.stdout)
            body = (pathlib.Path(directory) / "created-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "windows", 450, 100, assets), body)
            self.assertIn(marker("pass", "linux", 200, 100, assets), body)

        old_assets = asset_id("old-archive", "old-sums")
        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 400, assets=old_assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(directory, "failure", linux="250", windows="500", alert=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("created alert", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 400, assets=old_assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, linux="500", windows="50", body=failure,
                linux_assets=old_assets, windows_assets=old_assets,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("closed #2", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 120, assets=assets) + "\n"
                + marker("pass", "windows", 80, assets=assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            body = (marker("failure", "linux", 90, 80) + "\n"
                    + marker("failure", "windows", 100, 80))
            mixed = report(
                directory, "failure", linux="100", windows="110", body=body,
                linux_result="failure", windows_result="success",
            )
            self.assertEqual(mixed.returncode, 0, mixed.stderr)
            self.assertIn("closed #2", mixed.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 300, assets=assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            pair_b = asset_id("b-archive", "b-sums")
            delayed = report(
                directory, "pass", linux="400", windows="400", alert=False,
                release_archive="b-archive", release_sums="b-sums",
            )
            self.assertEqual(delayed.returncode, 0, delayed.stderr)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertIn(marker("pass", "linux", 300, assets=assets), journal_text)
            self.assertIn(marker("pass", "linux", 400, 100, pair_b), journal_text)
            self.assertIn(marker("pass", "windows", 400, 100, pair_b), journal_text)
            covered = report(directory, "failure", linux="250", windows="500", alert=False)
            self.assertEqual(covered.returncode, 0, covered.stderr)
            self.assertNotIn("created alert", covered.stdout)
            newer = report(directory, "failure", linux="350", windows="500", alert=False)
            self.assertEqual(newer.returncode, 0, newer.stderr)
            self.assertIn("created alert", newer.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            lines = []
            for index in range(300):
                pair = asset_id(f"archive-{index}", f"sums-{index}")
                lines.append(marker("pass", "linux", 1000 + index, assets=pair))
                lines.append(marker("pass", "windows", 1000 + index, assets=pair))
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + "\n".join(lines) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            extra_pair = asset_id("new-archive", "new-sums")
            extra = marker("pass", "linux", 5000, assets=extra_pair)
            merged = merge_journal(directory, extra)
            self.assertEqual(merged.returncode, 0, merged.stderr)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertLessEqual(len(journal_text), 50000)
            self.assertLess(len(journal_text), 65536)
            self.assertIn(pending, journal_text)
            self.assertIn(extra, journal_text)
            self.assertIn(
                marker("pass", "linux", 1299, assets=asset_id("archive-299", "sums-299")),
                journal_text,
            )
            self.assertNotIn(
                marker("pass", "linux", 1000, assets=asset_id("archive-0", "sums-0")),
                journal_text,
            )

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            served_pair = asset_id("served-archive", "served-sums")
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            lines = [
                marker("pass", "linux", 900, 500, served_pair),
                marker("pass", "linux", 950, 400, served_pair),
                marker("pass", "windows", 800, 300, served_pair),
            ]
            for index in range(40):
                pair = asset_id(f"archive-{index}", f"sums-{index}")
                lines.append(marker("pass", "linux", 2000 + index, 100, pair))
                lines.append(marker("pass", "windows", 2000 + index, 100, pair))
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + "\n".join(lines) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            extra_pair = asset_id("new-archive", "new-sums")
            extra = marker("pass", "linux", 5000, 101, extra_pair)
            merged = merge_journal(directory, extra, served=served_pair)
            self.assertEqual(merged.returncode, 0, merged.stderr)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertLessEqual(len(journal_text), 50000)
            self.assertIn(pending, journal_text)
            self.assertIn(extra, journal_text)
            self.assertIn(marker("pass", "linux", 900, 500, served_pair), journal_text)
            self.assertIn(marker("pass", "linux", 950, 400, served_pair), journal_text)
            self.assertIn(marker("pass", "windows", 800, 300, served_pair), journal_text)
            self.assertIn(
                marker("pass", "linux", 2039, 100, asset_id("archive-39", "sums-39")),
                journal_text,
            )
            self.assertNotIn(
                marker("pass", "linux", 2000, 100, asset_id("archive-0", "sums-0")),
                journal_text,
            )

        with tempfile.TemporaryDirectory() as directory:
            body = marker("failure", "linux", 0, 105)
            result = report(directory, "pass", linux="500", windows="500", body=body)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("closed #2", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "windows", 500, assets=assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            mixed_delayed = report(
                directory, "failure", linux="200", windows="450",
                linux_result="success", windows_result="failure",
                body=marker("failure", "linux", 0, 105),
            )
            self.assertEqual(mixed_delayed.returncode, 0, mixed_delayed.stderr)
            self.assertNotIn("closed #2", mixed_delayed.stdout)
            self.assertIn("keeps issue #2 open", mixed_delayed.stdout)

        with tempfile.TemporaryDirectory() as directory:
            result = report(
                directory, "pass", linux="300", windows="400",
                body=marker("failure", "linux", 100, 80),
                recheck_archive="changed-archive", recheck_sums="changed-sums",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)
            self.assertIn("reopened #2", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pair_b = asset_id("b-archive", "b-sums")
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 300, assets=pair_b) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            changed = report(
                directory, "failure", linux="100", windows="400",
                linux_result="failure", windows_result="success", alert=False,
                release_archive="b-archive", release_sums="b-sums",
                recheck_archive=ARCHIVE, recheck_sums=SUMS,
            )
            self.assertEqual(changed.returncode, 0, changed.stderr)
            self.assertIn("created alert", changed.stdout)
            self.assertIn("changed while reporting", changed.stderr)

        with tempfile.TemporaryDirectory() as directory:
            mixed_comment = report(
                directory, "failure", linux="200", windows="450",
                linux_result="success", windows_result="failure",
                body=marker("failure", "windows", 400, 80),
            )
            self.assertEqual(mixed_comment.returncode, 0, mixed_comment.stderr)
            self.assertIn("commented #2", mixed_comment.stdout)
            posted = (pathlib.Path(directory) / "issue-comments-2").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "windows", 450, 100, assets), posted)
            self.assertIn(marker("pass", "linux", 200, 100, assets), posted)

        with tempfile.TemporaryDirectory() as directory:
            body = (marker("failure", "linux", 180, 80) + "\n"
                    + marker("pass", "linux", 200, assets=assets))
            result = report(directory, "pass", linux="150", windows="150", body=body)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)
            self.assertNotIn("reopened #2", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            result = report(
                directory, "pass", body=marker("failure", "linux", 100, 80),
                download_fail=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("closed #2", result.stdout)
            self.assertIn("could not download both release assets", result.stderr)

        original_pass = steps["pass"]
        pattern_line = "  --pattern SHA256SUMS \\\n"
        self.assertIn(pattern_line, original_pass)
        steps["pass"] = original_pass.replace(pattern_line, "", 1)
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = report(
                    directory, "pass", body=marker("failure", "linux", 100, 80),
                )
        finally:
            steps["pass"] = original_pass
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("closed #2", result.stdout)
        self.assertIn("could not download both release assets", result.stderr)

        original_pass = steps["pass"]
        dir_line = " --dir dist/report"
        self.assertIn(dir_line, original_pass)
        steps["pass"] = original_pass.replace(dir_line, "", 1)
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = report(
                    directory, "pass", body=marker("failure", "linux", 100, 80),
                )
        finally:
            steps["pass"] = original_pass
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("closed #2", result.stdout)
        self.assertIn("could not download both release assets", result.stderr)

        with tempfile.TemporaryDirectory() as directory:
            body = marker("failure", "linux", 0, 80)
            result = report(
                directory, "pass", linux="500", windows="500", body=body, run_id="100",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            body = marker("failure", "linux", 250, 105, old_assets)
            result = report(directory, "pass", linux="300", windows="400", body=body)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(directory, "pass", linux="300", windows="400")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("closed #2", result.stdout)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("OPEN\n", encoding="utf-8")
            result = report(directory, "pass", linux="300", windows="400")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            body = marker("failure", "linux", 100, 80)
            result = report(
                directory, "pass", linux="300", windows="400", body=body,
                recheck_download_fail=True,
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("closed #2", result.stdout)
            self.assertIn("reopened #2", result.stdout)
            self.assertIn("inconclusive", result.stderr)
            journal_text = (pathlib.Path(directory) / "journal").read_text(encoding="utf-8")
            self.assertIn("pending-reconcile", journal_text)

        with tempfile.TemporaryDirectory() as directory:
            body = marker("failure", "linux", 100, 80)
            result = report(directory, "pass", linux="300", windows="400", body=body)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)
            journal_text = (pathlib.Path(directory) / "journal").read_text(encoding="utf-8")
            self.assertNotIn("pending-reconcile", journal_text)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 500, 9, assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="400", windows="400", run_id="11",
                body=marker("failure", "linux", 0, 10, assets),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertIn(marker("pass", "linux", 500, 9, assets), journal_text)
            self.assertIn(marker("pass", "linux", 400, 11, assets), journal_text)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 500, 9, assets) + "\n"
                + marker("pass", "linux", 400, 11, assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "failure", linux="", windows="", alert=False, run_id="10",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("created alert", result.stdout)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertIn(marker("pass", "linux", 500, 9, assets), journal_text)
            self.assertIn(marker("pass", "linux", 400, 11, assets), journal_text)

        with tempfile.TemporaryDirectory() as directory:
            body = "\n".join([
                marker("failure", "linux", 110, 90, assets),
                marker("pass", "windows", 120, 90, assets),
            ])
            result = report(
                directory, "failure", linux="130", windows="115",
                linux_result="success", windows_result="failure",
                body=body, run_id="91",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #2", result.stdout)
            self.assertNotIn("commented #2", result.stdout)
            journal_text = (pathlib.Path(directory) / "journal").read_text(encoding="utf-8")
            self.assertIn(marker("pass", "windows", 120, 90, assets), journal_text)
            delayed = report(
                directory, "failure", linux="140", windows="116",
                linux_result="success", windows_result="failure", run_id="92",
            )
            self.assertEqual(delayed.returncode, 0, delayed.stderr)
            self.assertNotIn("created alert", delayed.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            alert_body = "\n".join([
                marker("pass", "linux", 120, 90, assets),
                marker("failure", "windows", 100, 90, assets),
            ])
            saved = report(
                directory, "failure", linux="110", windows="130",
                linux_result="failure", windows_result="success",
                body=alert_body, fail_journal_patch=True, run_id="91",
            )
            self.assertEqual(saved.returncode, 0, saved.stderr)
            self.assertIn("commented #2", saved.stdout)
            self.assertIn("closed #2", saved.stdout)
            posted = (pathlib.Path(directory) / "issue-comments-2").read_text(encoding="utf-8")
            self.assertIn(marker("pass", "windows", 130, 91, assets), posted)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertIn(marker("pass", "windows", 130, 91, assets), journal_text)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 120, assets=assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "failure", linux="100", windows="400",
                linux_result="failure", windows_result="failure", alert=False,
                final_recheck_download_fail=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("created alert", result.stdout)
            created = (pathlib.Path(directory) / "created-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 100, 100, assets), created)
            self.assertIn(marker("failure", "windows", 400, 100, assets), created)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 120, assets=assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "failure", linux="100", windows="400",
                linux_result="failure", windows_result="failure",
                passing_comment=marker("pass", "linux", 120, 91, assets),
                final_recheck_download_fail=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("created alert", result.stdout)
            created = (pathlib.Path(directory) / "created-body").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 100, 100, assets), created)
            self.assertIn(marker("failure", "windows", 400, 100, assets), created)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                body=marker("failure", "linux", 100, 80, assets), download_fail=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("reopened #2", result.stdout)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                body=marker("failure", "linux", 100, 80, assets), download_fail=True,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("Open alert #5 already covers", result.stdout)
            self.assertIn("stays pending", result.stdout)
            self.assertIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            pending_failure = marker("failure", "linux", 100, 80, assets)
            result = report(
                directory, "pass", linux="300", windows="400",
                body=pending_failure, download_fail=True,
                successor_issue="5", successor_state="OPEN",
                successor_body=pending_failure + "\n" + marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("leaving issue #2 closed", result.stdout)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertNotIn("pending-reconcile", journal_text)
            self.assertIn(marker("pass", "linux", 200, 90, assets), journal_text)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            pending_failure = marker("failure", "linux", 100, 80, assets)
            result = report(
                directory, "pass", linux="300", windows="400",
                body=pending_failure, download_fail=True,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "linux", 50, 70, assets) + "\n"
                + marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("stays pending", result.stdout)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertIn(pending, journal_text)
            self.assertIn(marker("pass", "linux", 200, 90, assets), journal_text)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            pending_failure = marker("failure", "linux", 100, 80, assets)
            (pathlib.Path(directory) / "issue-comments-5").write_text(
                pending_failure + "\n", encoding="utf-8",
            )
            result = report(
                directory, "pass", linux="300", windows="400",
                body=pending_failure, download_fail=True,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("leaving issue #2 closed", result.stdout)
            journal_text = journal.read_text(encoding="utf-8")
            self.assertNotIn("pending-reconcile", journal_text)
            self.assertIn(marker("pass", "linux", 200, 90, assets), journal_text)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                body=marker("failure", "linux", 100, 80, assets),
                recheck_download_fail=True,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 500, 80, assets),
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("Open alert #5 already covers", result.stdout)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 300, 90, assets) + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "failure", linux="100", windows="400",
                linux_result="failure", windows_result="failure",
                recheck_archive="changed-archive", recheck_sums="changed-sums",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("changed while reporting", result.stderr)
            comment_body = (pathlib.Path(directory) / "issue-comments-2").read_text(encoding="utf-8")
            self.assertIn(marker("failure", "linux", 100, 100, assets), comment_body)
            self.assertIn(marker("failure", "windows", 400, 100, assets), comment_body)

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                successor_issue="5",
                successor_body=marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("closed #5", result.stdout)
            self.assertNotIn("closed #2", result.stdout)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))
            closed_on_five = (pathlib.Path(directory) / "issue-comments-5").read_text(encoding="utf-8")
            self.assertIn(marker("pass", "windows", 400, 100, assets), closed_on_five)
            self.assertFalse((pathlib.Path(directory) / "issue-comments-2").exists())

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                successor_issue="5",
                successor_body=marker("failure", "windows", 500, 80, assets),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("keeps issue #5 open", result.stdout)
            self.assertNotIn("closed #5", result.stdout)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                body=marker("failure", "linux", 100, 80, assets),
                download_fail=True, reopen_fail=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 200, 90, assets) + "\n" + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                body=marker("failure", "linux", 100, 80, assets),
                download_fail=True, view_fail=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        transferred_failure = marker("failure", "linux", 300, 80, old_assets)
        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "successor-state").write_text("OPEN\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                linux_assets=old_assets, windows_assets=assets,
                body=transferred_failure,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("commented #5", result.stdout)
            self.assertIn("transferred the current failure markers", result.stdout)
            self.assertIn("keeps issue #5 open", result.stdout)
            self.assertNotIn("closed #5", result.stdout)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertEqual(
                "CLOSED",
                (pathlib.Path(directory) / "alert-state").read_text(encoding="utf-8").strip(),
            )
            self.assertEqual(
                "OPEN",
                (pathlib.Path(directory) / "successor-state").read_text(encoding="utf-8").strip(),
            )
            posted = (pathlib.Path(directory) / "issue-comments-5").read_text(encoding="utf-8")
            self.assertIn(transferred_failure, posted)
            self.assertFalse((pathlib.Path(directory) / "issue-comments-2").exists())
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                linux_assets=old_assets, windows_assets=assets,
                body=transferred_failure,
                issue_comment_fail=True,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        older_failure = marker("failure", "linux", 300, 80, old_assets)
        newer_failure = marker("failure", "linux", 500, 80, assets)
        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "successor-state").write_text("OPEN\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="", windows="400",
                body=older_failure + "\n" + newer_failure,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 250, 80, assets),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("commented #5", result.stdout)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertNotIn("closed #5", result.stdout)
            self.assertEqual(
                "CLOSED",
                (pathlib.Path(directory) / "alert-state").read_text(encoding="utf-8").strip(),
            )
            self.assertEqual(
                "OPEN",
                (pathlib.Path(directory) / "successor-state").read_text(encoding="utf-8").strip(),
            )
            posted = (pathlib.Path(directory) / "issue-comments-5").read_text(encoding="utf-8")
            self.assertIn(older_failure, posted)
            self.assertIn(newer_failure, posted)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))

        replacement_pair = asset_id("b-archive", "b-sums")
        pending_failure = marker("failure", "linux", 100, 80, assets)
        with tempfile.TemporaryDirectory() as directory:
            journal = pathlib.Path(directory) / "journal"
            pending = "<!-- verify-release pending-reconcile tag=v1.2.3 issue=2 run=90 -->"
            journal.write_text(
                "Latest successful release verification on each platform.\n\n"
                + marker("pass", "linux", 300, 90, replacement_pair) + "\n"
                + pending + "\n",
                encoding="utf-8",
            )
            (pathlib.Path(directory) / "journal-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "alert-state").write_text("CLOSED\n", encoding="utf-8")
            (pathlib.Path(directory) / "successor-state").write_text("OPEN\n", encoding="utf-8")
            result = report(
                directory, "pass", linux="300", windows="400",
                linux_assets=replacement_pair, windows_assets=replacement_pair,
                release_archive="b-archive", release_sums="b-sums",
                recheck_archive=ARCHIVE, recheck_sums=SUMS,
                body=pending_failure,
                successor_issue="5", successor_state="OPEN",
                successor_body=marker("failure", "windows", 250, 80, replacement_pair),
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("commented #5", result.stdout)
            self.assertIn("transferred the current failure markers", result.stdout)
            self.assertNotIn("reopened #2", result.stdout)
            self.assertEqual(
                "CLOSED",
                (pathlib.Path(directory) / "alert-state").read_text(encoding="utf-8").strip(),
            )
            self.assertEqual(
                "OPEN",
                (pathlib.Path(directory) / "successor-state").read_text(encoding="utf-8").strip(),
            )
            posted = (pathlib.Path(directory) / "issue-comments-5").read_text(encoding="utf-8")
            self.assertIn(pending_failure, posted)
            self.assertNotIn("pending-reconcile", journal.read_text(encoding="utf-8"))


def body_refresh(path):
    """The lines a reporter uses to replace an open body on every newer failure."""
    return body_newest(path)


def body_newest(path):
    """The lines a reporter uses to keep the newest run's report on the issue body."""
    return (
        check_workflows.ISSUE_RUN_ID
        + "\n"
        'if [ -z "$number" ]; then\n'
        f'  gh issue create --title "$AUDIT_ISSUE" --body-file {path}\n'
        "else\n"
        '  body=$(gh issue view "$number" --json body --jq \'.body\')\n'
        "  "
        + check_workflows.BODY_WRITER
        + "\n"
        "  "
        + check_workflows.ISSUE_NEWER_REPORT
        + "\n"
        "    printf 'a newer run wrote the issue\\n'\n"
        "  else\n"
        f'    gh issue edit "$number" --body-file {path}\n'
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
            script = self.dispatch(ref="$DEFAULT_BRANCH")
        steps = {
            "publish": {
                "name": "Create GitHub release",
                "run": 'gh release create "$RELEASE_TAG" --notes-file notes.md',
            },
            "dispatch": {
                "name": "Dispatch verification for the tag",
                "env": {"DEFAULT_BRANCH": check_workflows.DEFAULT_BRANCH},
                "run": script,
            },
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
            self.workflow(script=self.dispatch(ref="$DEFAULT_BRANCH", tag=False)),
            "passes no tag",
        )

    def test_a_dispatch_without_the_default_branch_env_fails(self):
        data = self.workflow()
        data["jobs"]["release"]["steps"][1]["env"].pop("DEFAULT_BRANCH")
        self.assert_fails(data, "does not name the default branch")

    def test_a_dispatch_on_the_default_branch_expression_in_the_run_fails(self):
        self.assert_fails(
            self.workflow(
                script=self.dispatch(
                    ref="${{ github.event.repository.default_branch }}"
                )
            ),
            "does not name the default branch",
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


def read_runs_definition():
    return "\n".join(
        (
            "read_runs() {",
            '  body=$(gh issue view "$1" --json body --jq \'.body\')',
            "  " + check_workflows.ISSUE_COMMENTS,
            "  " + check_workflows.ISSUE_LAST_RUN,
            "}",
        )
    )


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
        """What the filing step must carry: the drill, assets, digest and pass checks."""
        return "\n".join(
            [
                "set -o errexit",
                "set -o pipefail",
                check_workflows.VERIFY_TAG_CHECK,
                "  exit 1",
                "fi",
                "run_id=${{ github.run_id }}",
                'run_url="${{ github.server_url }}/${{ github.repository }}/actions/runs/'
                '${{ github.run_id }}"',
                check_workflows.VERIFY_STATE_SOURCE,
                "mkdir -p dist/report",
                'gh release download "$RELEASE_TAG" \\',
                "  --pattern mcp-installer-pack.tar.gz --pattern SHA256SUMS --dir dist/report",
                'actual=$(sha256sum dist/report/mcp-installer-pack.tar.gz | cut -d " " -f 1)',
                check_workflows.VERIFY_ASSET_ID,
                "history_unknown=false",
                "if ! record_passes; then",
                "  history_unknown=true",
                "fi",
                "unjudged_failure=true",
                "refresh_covering_passes",
                check_workflows.VERIFY_RECLASSIFY,
                'if [ "$suppressed_any" = true ]; then',
                "  recheck_status=0",
                "  " + check_workflows.VERIFY_RECHECK_REPORT + " || recheck_status=$?",
                '  if [ "$recheck_status" != 0 ]; then',
                "    :",
                "  fi",
                "fi",
                check_workflows.VERIFY_SUPERSEDED_GUARD,
                "  printf 'covered\\n'",
                "  if [ -n \"$pass_marker\" ] && [ \"$history_unknown\" = true ]; then",
                '    gh issue comment "$number" --body "$pass_marker"',
                "  fi",
                "  " + check_workflows.VERIFY_RECONCILE,
                "  exit 0",
                "fi",
                'marker=$(result_marker failure linux "$linux_failure" "$linux_failure_assets" "$run_id"; '
                'result_marker failure windows "$windows_failure" "$windows_failure_assets" "$run_id"; '
                'result_marker pass linux "$VERIFY_ORDER" "$VERIFY_ASSETS" run; '
                'result_marker pass windows "$VERIFY_WINDOWS_ORDER" "$VERIFY_WINDOWS_ASSETS" run)',
                'if [ "${{ inputs.simulate_failure }}" = \'true\' ]; then',
                "  drilled='true'",
                "  opening=$(printf 'Verifying %s was drilled on run %s by workflow_dispatch "
                "(simulate_failure). No release was verified.' \"$RELEASE_TAG\" \"$run_url\")",
                "else",
                "  drilled='false'",
                "  opening=$(printf 'Verifying %s failed on run %s: %s.' \"$RELEASE_TAG\" "
                "\"$run_url\" \"$outcomes\")",
                "fi",
                "listing=''",
                *check_workflows.ISSUE_CAP_LINES,
                "printf '\\n%s\\n' \"$marker\"",
                "{ :; } > verify-report-issue.md",
                check_workflows.VERIFY_ISSUE_TITLE,
                check_workflows.VERIFY_ISSUE_LOOKUP,
                'if [ -n "$number" ]; then',
                '  gh issue comment "$number" --body-file verify-report-issue.md',
                "    " + check_workflows.VERIFY_ISSUE_STATE,
                "    " + check_workflows.VERIFY_CLOSED,
                "      read_passes",
                "      " + check_workflows.VERIFY_RECHECK_REPORT + " || true",
                "      linux_failure=$linux_failure_raw",
                "      windows_failure=$windows_failure_raw",
                "      refresh_covering_passes",
                "      " + check_workflows.VERIFY_RECLASSIFY,
                "      " + check_workflows.VERIFY_REPLACE_GUARD,
                "        rebuild_failure_marker",
                '        gh issue create --title "$AUDIT_ISSUE" --body-file verify-report-issue.md',
                "      fi",
                "    fi",
                "else",
                "  read_passes",
                "  " + check_workflows.VERIFY_RECHECK_REPORT + " || true",
                "  linux_failure=$linux_failure_raw",
                "  windows_failure=$windows_failure_raw",
                "  refresh_covering_passes",
                "  " + check_workflows.VERIFY_RECLASSIFY,
                "  " + check_workflows.VERIFY_REPLACE_GUARD,
                "    rebuild_failure_marker",
                '    gh issue create --title "$AUDIT_ISSUE" --body-file verify-report-issue.md',
                "  fi",
                "fi",
            ]
        )

    def closing(self):
        """What the closer must carry: the lookup and the newest-report guard."""
        return "\n".join(
            [
                "set -o errexit",
                "set -o pipefail",
                check_workflows.VERIFY_TAG_CHECK,
                "  exit 1",
                "fi",
                check_workflows.VERIFY_STATE_SOURCE,
                'gh release download "$RELEASE_TAG" \\',
                "  --pattern mcp-installer-pack.tar.gz --pattern SHA256SUMS --dir dist/report",
                check_workflows.VERIFY_ASSET_ID,
                check_workflows.VERIFY_SERVED_ID_REQUIRED,
                "  " + check_workflows.VERIFY_RESTORE_PENDING,
                "  printf '::error::could not download both release assets: %s\\n' \"$download\" >&2",
                "  exit 1",
                "fi",
                "record_passes",
                "marker=(",
                '  result_marker pass linux "$VERIFY_ORDER" "$VERIFY_ASSETS" "$run_id"',
                '  result_marker pass windows "$VERIFY_WINDOWS_ORDER" "$VERIFY_WINDOWS_ASSETS" "$run_id"',
                ")",
                check_workflows.VERIFY_RECONCILE,
            ]
        )

    def state(self):
        return "\n".join((
            check_workflows.VERIFY_ISSUE_TITLE,
            check_workflows.VERIFY_OPEN_ALERT + "() {",
            "  " + check_workflows.VERIFY_ISSUE_LOOKUP,
            "}",
            check_workflows.VERIFY_TRANSFER_PASSES + "() {",
            "  :",
            "}",
            check_workflows.VERIFY_TRANSFER_FAILURES + "() {",
            '  markers=$(printf "%s\\n" "$alert_results" | awk -v served="$served_id" -v linux="$covering_linux_pass" -v windows="$covering_windows_pass" \'...\')',
            '  gh issue comment "$target" --body "$markers" || return 1',
            "}",
            check_workflows.VERIFY_JOURNAL_MERGE + "() {",
            "  awk -v max_keys=32 -v body_limit=50000 'length(header) pending_out pending[pcount] served_pair is_served_pair'",
            "}",
            check_workflows.VERIFY_SUCCESSOR_COVERS + "() {",
            "  read_alert_results",
            "  grep -Fxv -f /dev/null",
            "  return 0",
            "}",
            check_workflows.VERIFY_RESTORE_PENDING + "() {",
            '  state=$(gh issue view "$pending_number" --json state --jq \'.state\') || return 1',
            "  if [ \"$state\" = 'CLOSED' ]; then",
            "    successor=$(lookup_open_alert) || return 1",
            "    if [ -n \"$successor\" ] && [ \"$successor\" != \"$pending_number\" ]; then",
            "      " + check_workflows.VERIFY_UNCOVERED_SUCCESSOR,
            "        printf 'Open alert covers pending\\n'",
            "        return 0",
            "      fi",
            "      printf 'Open alert covers\\n'",
            "    else",
            '      gh issue reopen "$pending_number" --comment "restore" || return 1',
            "    fi",
            "  fi",
            "  " + check_workflows.VERIFY_CLEAR_PENDING + " || return 1",
            "}",
            check_workflows.VERIFY_BODY_READ,
            check_workflows.VERIFY_COMMENTS_READ,
            "latest_order failure linux",
            "latest_order failure windows",
            "latest_matching_pass linux",
            "latest_matching_pass windows",
            "latest_matching_pass_run linux",
            "latest_matching_pass_run windows",
            r'select(.title == $journal_title and .user.login == \"github-actions[bot]\")',
            "-f state=closed --silent",
            "served_asset_id() {",
            "  sha256sum dist/report/mcp-installer-pack.tar.gz",
            '  served_id="${actual}:${sums_sha}"',
            "}",
            check_workflows.VERIFY_ASSET_RECHECK + "() {",
            "  sha256sum dist/recheck/mcp-installer-pack.tar.gz",
            "  return 2",
            "  return 1",
            "}",
            check_workflows.VERIFY_FAILURE_ORDER + "() {",
            "  return 0",
            "}",
            check_workflows.VERIFY_RECLASSIFY + "() {",
            "  :",
            "}",
            check_workflows.VERIFY_RECHECK_REPORT + "() {",
            "  return 0",
            "}",
            check_workflows.VERIFY_PENDING_NUMBER + "() {",
            "  printf 'pending-reconcile'\n",
            "}",
            check_workflows.VERIFY_RECORD_PENDING + "() {",
            "  :",
            "}",
            check_workflows.VERIFY_CLEAR_PENDING + "() {",
            "  :",
            "}",
            "result_marker() {",
            "  printf 'assets=$4' \"$@\"",
            '  result_marker pass linux "$VERIFY_ORDER" "$VERIFY_ASSETS" "$run_id"',
            "}",
            "reconcile_alert() {",
            "  pending_number=$(" + check_workflows.VERIFY_PENDING_NUMBER + ")",
            "  if [ -n \"$processed\" ]; then",
            "    number=$(lookup_open_alert)",
            "  fi",
            '  if [ -n "$number" ]; then',
            "    " + check_workflows.VERIFY_READ_FAILURE,
            "    " + check_workflows.VERIFY_NEWER_FAILURE,
            "      if [ \"$was_pending\" = true ]; then",
            "        successor=$(lookup_open_alert) || return 1",
            "        " + check_workflows.VERIFY_NO_SUCCESSOR,
            "          " + check_workflows.VERIFY_TRANSFER_FAILURES + ' "$successor" || return 1',
            "          printf 'Open alert covers pending\\n'",
            "        else",
            '          gh issue reopen "$number" --comment "newer failure" || return 1',
            "        fi",
            "        " + check_workflows.VERIFY_CLEAR_PENDING + " || return 1",
            "      fi",
            "      printf 'stays open\n'",
            "    else",
            "      " + check_workflows.VERIFY_TRANSFER_PASSES,
            "      " + check_workflows.VERIFY_RECORD_PENDING + ' "$number"',
            '      gh issue close "$number" --comment "Verifying $RELEASE_TAG passes again. $marker"',
            "      read_passes",
            "      " + check_workflows.VERIFY_ASSET_RECHECK,
            "      " + check_workflows.VERIFY_READ_FAILURE,
            "      " + check_workflows.VERIFY_NEWER_FAILURE,
            "        " + check_workflows.VERIFY_ISSUE_STATE,
            "        " + check_workflows.VERIFY_CLOSED,
            "          successor=$(lookup_open_alert) || return 1",
            "          " + check_workflows.VERIFY_NO_SUCCESSOR,
            "            printf 'Open alert covers newer failure\\n'",
            "          else",
            '            gh issue reopen "$number" --comment "newer failure"',
            "          fi",
            "        fi",
            "      " + check_workflows.VERIFY_ASSETS_CHANGED,
            "        " + check_workflows.VERIFY_ISSUE_STATE,
            "        " + check_workflows.VERIFY_CLOSED,
            "          successor=$(lookup_open_alert) || return 1",
            "          " + check_workflows.VERIFY_NO_SUCCESSOR,
            "            printf 'Open alert covers changed assets\\n'",
            "          " + check_workflows.VERIFY_RECHECK_INCONCLUSIVE,
            '            gh issue reopen "$number" --comment "inconclusive recheck"',
            "          else",
            '            gh issue reopen "$number" --comment "served assets changed"',
            "          fi",
            "        fi",
            "      fi",
            "      if [ \"$recheck_status\" = 2 ]; then",
            "        return 2",
            "      fi",
            "      " + check_workflows.VERIFY_CLEAR_PENDING + " || return 1",
            "    fi",
            "  fi",
            "}",
        ))

    def reporter(self, filing=None, closing=None):
        step_env = {
            "GH_TOKEN": check_workflows.AUDIT_TOKEN,
            "GH_REPO": check_workflows.REPO_CONTEXT,
            **check_workflows.VERIFY_ORDER_ENV,
            **check_workflows.VERIFY_ASSET_ENV,
        }
        return {
            "needs": ["verify", "verify-windows"],
            "if": "always()",
            "concurrency": {
                "group": (
                    "verify-release-report-${{ github.event.release.tag_name || "
                    "inputs.tag }}"
                ),
                "cancel-in-progress": False,
                "queue": "max",
            },
            "permissions": {"contents": "read", "issues": "write"},
            "env": {
                "VERIFY_STATE": self.state(),
                "RELEASE_TAG": "${{ github.event.release.tag_name || inputs.tag }}",
                "AUDIT_ISSUE": (
                    "Verify release: ${{ github.event.release.tag_name || inputs.tag }} "
                    "failed verification"
                ),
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
            ],
        }

    def workflow(self, filing=None, closing=None, drill=None, inputs=None, **fields):
        report = self.reporter(filing, closing)
        report.update(fields)
        if inputs is None:
            inputs = self.dispatch()
        drill_step = {
            "name": "Simulate a failed verification",
            "if": "${{ inputs.simulate_failure }}",
            "run": self.drill() if drill is None else drill,
        }
        stamp = {
            "name": "Record when the verification finished",
            "id": "verified_at",
            "if": "always()",
            "run": 'echo "at=1" >> "$GITHUB_OUTPUT"',
        }
        outputs = {
            "verified_at": check_workflows.VERIFY_OUTPUT,
            "verified_assets": check_workflows.VERIFY_ASSETS_OUTPUT,
        }
        asset_step = {
            "name": "Record the downloaded assets",
            "id": "verified_assets",
            "run": 'echo "id=abc" >> "$GITHUB_OUTPUT"',
        }
        download = {"run": 'gh release download "$RELEASE_TAG" --dir dist/v1'}
        return {
            "on": {"workflow_dispatch": {"inputs": inputs}},
            "jobs": {
                "verify": {
                    "outputs": dict(outputs),
                    "steps": [drill_step, dict(download), dict(asset_step),
                              {"run": "Tools/check-release-assets.sh"}, dict(stamp)],
                },
                "verify-windows": {
                    "outputs": dict(outputs),
                    "steps": [dict(download), dict(asset_step),
                              {"run": "python Tools/check-archive.py"},
                              {"run": "./Tools/check-installers.ps1"}, dict(stamp)],
                },
                "report": report,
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

    def test_a_report_job_without_issues_write_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["permissions"].pop("issues")
        self.assert_fails(data, "does not grant `issues: write`")

    def test_a_report_job_without_a_title_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"].pop("AUDIT_ISSUE")
        self.assert_fails(data, "keeps no `AUDIT_ISSUE` title")

    def test_a_shared_title_without_the_tag_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"]["AUDIT_ISSUE"] = "Verify release failed"
        self.assert_fails(data, "shared issue title must include the release tag")

    def test_a_closer_that_ignores_newer_reports_fails(self):
        state = self.state().replace(
            check_workflows.VERIFY_NEWER_FAILURE, "if false; then", 1
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(data, "does not compare a newer failure")

    def test_a_closer_that_does_not_persist_passes_fails(self):
        script = self.closing().replace("record_passes", ":")
        self.assert_fails(self.workflow(closing=script), "must record a pass even when no alert is open")

    def test_a_closer_without_a_reopen_after_close_fails(self):
        state = self.state().replace("gh issue reopen", "gh issue comment")
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(data, "never reopens it when a newer")

    def test_a_closer_without_the_newest_pass_before_reopening_fails(self):
        state = self.state().replace("      read_passes", "      :", 1)
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(data, "does not reread the issue and pass record")

    def test_a_closer_that_reopens_outside_the_closed_branch_fails(self):
        state = self.state()
        reopen = '            gh issue reopen "$number" --comment "newer failure"\n'
        snippet = (
            "        " + check_workflows.VERIFY_CLOSED + "\n"
            "          successor=$(lookup_open_alert) || return 1\n"
            "          " + check_workflows.VERIFY_NO_SUCCESSOR + "\n"
            "            printf 'Open alert covers newer failure\\n'\n"
            "          else\n"
            + reopen
            + "          fi\n"
            "        fi\n"
        )
        self.assertIn(snippet, state)
        moved = (
            "        " + check_workflows.VERIFY_CLOSED + "\n"
            "          successor=$(lookup_open_alert) || return 1\n"
            "          " + check_workflows.VERIFY_NO_SUCCESSOR + "\n"
            "            printf 'Open alert covers newer failure\\n'\n"
            "          else\n"
            "            :\n"
            "          fi\n"
            "        fi\n"
            "          gh issue reopen \"$number\" --comment \"newer failure\"\n"
        )
        state = state.replace(snippet, moved, 1)
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "inside both the newer-failure branch and the CLOSED branch",
        )

    def test_a_same_line_conditional_after_the_successor_else_passes(self):
        old = (
            "          else\n"
            '            gh issue reopen "$number" --comment "newer failure"\n'
        )
        state = self.state()
        self.assertIn(old, state)
        state = state.replace(
            old,
            "          else if true; then :; fi\n"
            '            gh issue reopen "$number" --comment "newer failure"\n',
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assertEqual(self.failures(data), [])

    def test_a_closer_that_reopens_without_no_successor_condition_fails(self):
        state = self.state().replace(
            check_workflows.VERIFY_NO_SUCCESSOR
            + "\n            printf 'Open alert covers newer failure\\n'",
            "if true; then\n            printf 'Open alert covers newer failure\\n'",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "does not condition reopening on there being no distinct open successor",
        )

    def test_a_closer_that_disables_the_fallback_reopen_fails(self):
        state = self.state().replace(
            '          else\n            gh issue reopen "$number" --comment "newer failure"\n',
            "          else\n            :\n",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "does not reopen inside both the newer-failure branch and the CLOSED branch",
        )

    def test_a_closer_that_disables_the_changed_asset_fallback_reopen_fails(self):
        state = self.state().replace(
            '          else\n            gh issue reopen "$number" --comment "served assets changed"\n',
            "          else\n            :\n",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "does not condition restoring a closed alert on there being no distinct open successor",
        )

    def test_a_restore_helper_that_only_prints_recovery_commands_fails(self):
        state = self.state()
        cases = (
            (
                '  state=$(gh issue view "$pending_number" --json state --jq \'.state\') || return 1',
                '  echo \'state=$(gh issue view "$pending_number" --json state --jq ".state") || return 1\'',
                "does not return when the alert's state cannot be read",
            ),
            (
                '      gh issue reopen "$pending_number" --comment "restore" || return 1',
                '      echo \'gh issue reopen "$pending_number" --comment "restore" || return 1\'',
                "does not return when the alert cannot be reopened",
            ),
            (
                "  " + check_workflows.VERIFY_CLEAR_PENDING + " || return 1",
                "  echo '" + check_workflows.VERIFY_CLEAR_PENDING + " || return 1'",
                "clears the pending record without returning when that update fails",
            ),
        )
        for old, new, expected in cases:
            with self.subTest(expected=expected):
                check_workflows.problems.clear()
                data = self.workflow()
                data["jobs"]["report"]["env"]["VERIFY_STATE"] = state.replace(old, new, 1)
                self.assert_fails(data, expected)

    def test_a_commented_out_failure_transfer_fails(self):
        state = self.state().replace(
            "          " + check_workflows.VERIFY_TRANSFER_FAILURES + ' "$successor" || return 1',
            "          # " + check_workflows.VERIFY_TRANSFER_FAILURES + ' "$successor" || return 1',
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "does not transfer a pending alert's current failure markers",
        )

    def test_a_restore_helper_without_the_successor_marker_check_fails(self):
        state = self.state().replace(
            "      " + check_workflows.VERIFY_UNCOVERED_SUCCESSOR,
            "      if false; then",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "clears the pending record without checking whether an open successor carries",
        )

    def test_a_restore_helper_that_clears_when_the_successor_lacks_markers_fails(self):
        state = self.state().replace(
            "        printf 'Open alert covers pending\\n'\n        return 0\n",
            "        printf 'Open alert covers pending\\n'\n        :\n",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "clears the pending record when an open successor lacks the pending issue's failure markers",
        )

    def test_a_journal_merge_without_a_body_bound_fails(self):
        state = self.state().replace(
            "  awk -v max_keys=32 -v body_limit=50000 'length(header) pending_out pending[pcount] served_pair is_served_pair'",
            "  :",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "verification history merge does not bound the issue body",
        )

    def test_a_journal_merge_that_does_not_keep_the_served_pair_fails(self):
        state = self.state().replace(" served_pair is_served_pair", "", 1)
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "verification history merge does not bound the issue body",
        )

    def test_a_transfer_helper_that_filters_by_latest_order_fails(self):
        state = self.state().replace(
            '-v served="$served_id" -v linux="$covering_linux_pass" -v windows="$covering_windows_pass"',
            '-v linux="$linux_failure" -v windows="$windows_failure"',
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(
            data,
            "copies only the highest order per platform",
        )

    def test_a_closer_that_reads_non_bot_comments_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = self.state().replace(
            check_workflows.VERIFY_COMMENTS_READ, ""
        )
        self.assert_fails(data, "does not read only bot-authored comments")

    def test_a_filing_step_without_a_new_issue_when_closed_fails(self):
        script = self.filing().replace(
            '        gh issue create --title "$AUDIT_ISSUE" --body-file verify-report-issue.md\n',
            "        :\n",
        )
        self.assert_fails(
            self.workflow(filing=script), "does not create a new open issue"
        )

    def test_a_filing_step_without_a_state_read_fails(self):
        script = self.filing().replace("    " + check_workflows.VERIFY_ISSUE_STATE + "\n", "")
        self.assert_fails(
            self.workflow(filing=script), "does not reread the issue state"
        )

    def test_a_filing_step_that_reopens_a_closed_issue_fails(self):
        script = self.filing().replace(
            "else\n", 'else\n  gh issue reopen "$number"\n', 1
        )
        self.assert_fails(
            self.workflow(filing=script), "reopens a closed issue instead of"
        )

    def test_a_one_line_conditional_before_the_no_open_alert_else_passes(self):
        header = 'if [ -n "$number" ]; then'
        script = self.filing().replace(header, header + "\n  if true; then :; fi", 1)
        self.assertEqual(self.failures(self.workflow(filing=script)), [])

    def test_an_inline_conditional_after_the_no_open_alert_else_passes(self):
        script = self.filing().replace(
            "\nelse\n  read_passes\n",
            "\nelse if true; then :; fi\n  read_passes\n",
            1,
        )
        self.assertEqual(self.failures(self.workflow(filing=script)), [])

    def test_a_filing_step_that_creates_unconditionally_fails(self):
        script = self.filing() + '\ngh issue create --title "$AUDIT_ISSUE" --body x'
        self.assert_fails(
            self.workflow(filing=script),
            "runs `gh issue create` outside the branch that checks for a newer passing result",
        )

    def test_a_filing_step_without_the_replacement_pass_check_fails(self):
        script = self.filing().replace(
            "      " + check_workflows.VERIFY_REPLACE_GUARD,
            "      if true; then",
            1,
        )
        self.assert_fails(
            self.workflow(filing=script),
            "outside the branch that checks for a newer passing result",
        )

    def test_a_filing_step_without_the_pass_suppression_fails(self):
        script = self.filing().replace(
            check_workflows.VERIFY_SUPERSEDED_GUARD, "  if true; then"
        )
        self.assert_fails(
            self.workflow(filing=script), "does not suppress a report superseded by a pass"
        )

    def test_a_creation_path_without_refreshed_failure_currency_fails(self):
        script = self.filing().replace(
            "\n      " + check_workflows.VERIFY_RECLASSIFY + "\n", "\n", 1
        )
        self.assert_fails(
            self.workflow(filing=script),
            "outside the branch that checks for a newer passing result",
        )

    def test_a_commented_initial_reclassification_fails(self):
        script = self.filing().replace(
            "\n" + check_workflows.VERIFY_RECLASSIFY + "\n",
            "\n# " + check_workflows.VERIFY_RECLASSIFY + "\n",
            1,
        )
        self.assert_fails(
            self.workflow(filing=script),
            "does not recompute failure currency from the refreshed covering passes",
        )

    def test_a_commented_refresh_in_either_creation_path_fails(self):
        for indent in ("      ", "  "):
            with self.subTest(indent=indent):
                check_workflows.problems.clear()
                call = "\n" + indent + "refresh_covering_passes\n"
                script = self.filing().replace(
                    call, "\n" + indent + "# refresh_covering_passes\n", 1
                )
                self.assert_fails(
                    self.workflow(filing=script),
                    "outside the branch that checks for a newer passing result",
                )

    def test_a_commented_creation_reclassification_fails(self):
        script = self.filing().replace(
            "\n      " + check_workflows.VERIFY_RECLASSIFY + "\n",
            "\n      # " + check_workflows.VERIFY_RECLASSIFY + "\n",
            1,
        )
        self.assert_fails(
            self.workflow(filing=script),
            "outside the branch that checks for a newer passing result",
        )

    def test_a_commented_creation_refresh_fails(self):
        for indent in ("      ", "  "):
            with self.subTest(indent=indent):
                check_workflows.problems.clear()
                script = self.filing().replace(
                    "\n" + indent + "refresh_covering_passes\n",
                    "\n" + indent + "# refresh_covering_passes\n",
                    1,
                )
                self.assert_fails(
                    self.workflow(filing=script),
                    "outside the branch that checks for a newer passing result",
                )

    def test_a_one_line_conditional_before_the_outer_else_passes(self):
        script = self.filing().replace(
            "\nelse\n  read_passes\n",
            "\n  if true; then :; fi\nelse\n  read_passes\n",
            1,
        )
        self.assertEqual(self.failures(self.workflow(filing=script)), [])

    def test_a_closer_without_a_post_close_reread_fails(self):
        state = self.state()
        head, sep, tail = state.partition("gh issue close")
        tail = tail.replace("      " + check_workflows.VERIFY_READ_FAILURE + "\n", "", 1)
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = head + sep + tail
        self.assert_fails(
            data,
            "does not reread the issue and pass record after the close",
        )

    def test_a_closer_that_rereads_state_before_the_guard_fails(self):
        state = self.state()
        read = "        " + check_workflows.VERIFY_ISSUE_STATE + "\n"
        state = state.replace(read, "", 1).replace(
            "      " + check_workflows.VERIFY_NEWER_FAILURE + "\n",
            "      " + read + "      " + check_workflows.VERIFY_NEWER_FAILURE + "\n",
            1,
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(data, "inside the newer-failure branch")

    def test_a_report_job_without_per_tag_concurrency_fails(self):
        data = self.workflow()
        data["jobs"]["report"].pop("concurrency")
        self.assert_fails(data, "no shared per-tag concurrency group")

    def test_a_report_group_cannot_depend_on_the_dispatch_ref(self):
        data = self.workflow()
        group = data["jobs"]["report"]["concurrency"]
        group["group"] += "-${{ github.ref_name }}"
        self.assert_fails(data, "is not keyed on the release tag")

    def test_each_completion_stamp_must_run_after_verification_even_on_failure(self):
        for job in ("verify", "verify-windows"):
            for change in ("missing guard", "before verification", "wrong output key"):
                with self.subTest(job=job, change=change):
                    check_workflows.problems.clear()
                    data = self.workflow()
                    steps = data["jobs"][job]["steps"]
                    if change == "missing guard":
                        steps[-1].pop("if")
                    elif change == "wrong output key":
                        steps[-1]["run"] = steps[-1]["run"].replace("at=", "finished_at=")
                    else:
                        steps.insert(0, steps.pop())
                    self.assert_fails(data, "after its verification steps")

    def test_a_report_job_that_cancels_a_running_report_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["concurrency"]["cancel-in-progress"] = True
        self.assert_fails(data, "cancels a running report")

    def test_a_report_job_without_queue_max_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["concurrency"].pop("queue")
        self.assert_fails(data, "no `queue: max`")

    def test_a_verifier_without_a_completion_output_fails(self):
        data = self.workflow()
        data["jobs"]["verify-windows"].pop("outputs")
        self.assert_fails(
            data, "does not export when the verification finished"
        )

    def test_a_filing_step_without_the_verification_order_env_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][0]["env"].pop("VERIFY_ORDER")
        self.assert_fails(
            data, "does not set `VERIFY_ORDER: ${{ needs.verify.outputs.verified_at }}`"
        )

    def test_a_filing_step_with_its_own_title_fails(self):
        script = self.filing().replace("$AUDIT_ISSUE", "Verify release: failed")
        self.assert_fails(
            self.workflow(filing=script), "names its own copy of the title"
        )

    def test_a_report_job_without_the_tag_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"]["RELEASE_TAG"] = "${{ github.ref_name }}"
        self.assert_fails(data, "does not carry the tag")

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

    def test_a_report_without_the_tag_check_fails(self):
        tag = check_workflows.VERIFY_TAG_CHECK + "\n  exit 1\nfi\n"
        self.assert_fails(
            self.workflow(filing=self.filing().replace(tag, "")),
            "does not reject a tag",
        )

    def test_a_report_that_validates_the_tag_after_download_fails(self):
        tag = check_workflows.VERIFY_TAG_CHECK + "\n  exit 1\nfi\n"
        script = self.filing().replace(tag, "")
        script = script.replace(
            "  --pattern mcp-installer-pack.tar.gz --pattern SHA256SUMS --dir dist/report\n",
            "  --pattern mcp-installer-pack.tar.gz --pattern SHA256SUMS --dir dist/report\n"
            + tag,
            1,
        )
        self.assert_fails(self.workflow(filing=script), "before `gh` reads it")

    def test_a_closer_without_the_tag_check_fails(self):
        tag = check_workflows.VERIFY_TAG_CHECK + "\n  exit 1\nfi\n"
        self.assert_fails(
            self.workflow(closing=self.closing().replace(tag, "")),
            "does not reject a tag",
        )

    def test_a_report_that_does_not_use_the_shared_asset_helper_fails(self):
        script = self.filing().replace(check_workflows.VERIFY_ASSET_ID, "sha256sum", 1)
        self.assert_fails(
            self.workflow(filing=script), "does not read the served archive hash"
        )

    def test_a_report_that_reads_the_asset_identity_before_download_fails(self):
        script = self.filing().replace(check_workflows.VERIFY_ASSET_ID + "\n", "", 1)
        script = script.replace(
            'gh release download "$RELEASE_TAG" \\',
            check_workflows.VERIFY_ASSET_ID + '\ngh release download "$RELEASE_TAG" \\',
            1,
        )
        self.assert_fails(
            self.workflow(filing=script),
            "must download and read the assets served now",
        )

    def test_a_closer_that_hashes_without_the_shared_helper_fails(self):
        closing = self.closing().replace(check_workflows.VERIFY_ASSET_ID, "sha256sum", 1)
        self.assert_fails(
            self.workflow(closing=closing),
            "must download and read the assets served now",
        )

    def test_a_state_without_the_served_asset_helper_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = self.state().replace(
            "served_asset_id() {", "other_asset() {"
        )
        self.assert_fails(data, "no shared served-asset hash helper")

    def test_a_report_that_names_only_one_asset_fails(self):
        script = self.filing().replace(" --pattern SHA256SUMS", "")
        self.assert_fails(
            self.workflow(filing=script), "does not name SHA256SUMS"
        )

    def test_a_closer_that_downloads_one_asset_fails(self):
        closing = self.closing().replace(" --pattern SHA256SUMS", "")
        self.assert_fails(
            self.workflow(closing=closing),
            "does not download SHA256SUMS with `--pattern`",
        )

    def test_a_filing_step_downloading_one_asset_fails(self):
        script = self.filing().replace(" --pattern SHA256SUMS", "") + "\n# SHA256SUMS\n"
        self.assert_fails(
            self.workflow(filing=script),
            "does not download SHA256SUMS with `--pattern`",
        )

    def test_a_verifier_asset_step_skipped_on_success_fails(self):
        for job in ("verify", "verify-windows"):
            with self.subTest(job=job):
                check_workflows.problems.clear()
                data = self.workflow()
                asset = next(
                    step for step in data["jobs"][job]["steps"]
                    if step.get("id") == "verified_assets"
                )
                asset["if"] = "${{ false }}"
                self.assert_fails(data, "can skip recording the asset identity")

    def test_a_closer_that_ignores_a_failed_download_fails(self):
        closing = self.closing().replace(
            check_workflows.VERIFY_SERVED_ID_REQUIRED, "if false; then"
        )
        self.assert_fails(
            self.workflow(closing=closing),
            "does not stop with a non-zero status",
        )

    def test_a_closer_that_exits_after_the_missing_identity_guard_fails(self):
        closing = self.closing().replace(
            "  exit 1\nfi\nrecord_passes",
            "fi\nexit 1\nrecord_passes",
            1,
        )
        self.assert_fails(
            self.workflow(closing=closing),
            "does not stop with a non-zero status",
        )

    def test_a_closer_without_a_post_close_asset_recheck_fails(self):
        state = self.state().replace(
            "      " + check_workflows.VERIFY_ASSET_RECHECK + "\n", "", 1
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(data, "does not re-check the served assets")

    def test_a_closer_without_reopening_on_changed_assets_fails(self):
        state = self.state().replace(
            check_workflows.VERIFY_ASSETS_CHANGED, "      :"
        )
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = state
        self.assert_fails(data, "when the served assets change after the close")

    def test_a_filing_step_without_a_suppression_recheck_fails(self):
        script = self.filing().replace(
            "  " + check_workflows.VERIFY_RECHECK_REPORT + " || recheck_status=$?",
            "  if true; then",
        )
        self.assert_fails(
            self.workflow(filing=script), "must re-check served assets"
        )

    def test_a_report_that_hashes_nothing_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["env"]["VERIFY_STATE"] = self.state().replace(
            "sha256sum", "cat"
        )
        self.assert_fails(data, "does not hash the served archive")

    def test_a_report_with_its_own_lookup_fails(self):
        script = self.filing().replace(
            check_workflows.VERIFY_ISSUE_LOOKUP,
            'number=$(gh issue list --state open --json number,title --jq ".[] | '
            'select(.title == \\"$AUDIT_ISSUE\\") | .number" | head -1)',
        )
        self.assert_fails(
            self.workflow(filing=script),
            "does not read the issue through the one lookup",
        )

    def test_a_report_that_does_not_cap_its_body_fails(self):
        script = self.filing().replace(
            "\n".join(check_workflows.ISSUE_CAP_LINES), ""
        )
        self.assert_fails(
            self.workflow(filing=script), "without capping it"
        )

    def test_a_workflow_with_no_closer_fails(self):
        data = self.workflow()
        del data["jobs"]["report"]["steps"][1]
        self.assert_fails(data, "never closes the report issue")

    def test_a_closer_without_a_result_guard_fails(self):
        data = self.workflow()
        data["jobs"]["report"]["steps"][1].pop("if")
        self.assert_fails(
            data,
            "never reads 'needs.verify.result', 'needs.verify-windows.result'",
        )

    def test_a_closer_guarded_by_success_fails(self):
        # The same mistake from the other side: `success()` is green under `always()`, so
        # the closer closes the report of a verification that just failed.
        data = self.workflow()
        data["jobs"]["report"]["steps"][1]["if"] = "success()"
        self.assert_fails(
            data,
            "never reads 'needs.verify.result', 'needs.verify-windows.result'",
        )

    def test_a_closer_without_pipefail_fails(self):
        script = self.closing().replace("set -o pipefail\n", "")
        self.assert_fails(
            self.workflow(closing=script), "does not run under `set -o pipefail`"
        )

    def test_a_closer_without_the_newest_run_read_fails(self):
        # An older verification of the tag can finish after a newer one reported a
        # failure, and a closer that never reads the run names closes that report away.
        script = self.closing().replace(check_workflows.ISSUE_LAST_RUN + "\n", "")
        self.assert_fails(
            self.workflow(closing=script),
            "does not read the newest run the issue's body and comments name",
        )

    def test_a_closer_that_never_calls_read_runs_fails(self):
        script = self.closing().replace('  read_runs "$number"\n', "", 1)
        self.assert_fails(
            self.workflow(closing=script),
            "does not read the newest run the issue's body and comments name",
        )

    def test_a_closer_that_reads_the_run_after_comparing_fails(self):
        script = self.closing().replace('  read_runs "$number"\n', "", 1)
        script = script.replace("    echo newer", '    read_runs "$number"\n    echo newer')
        self.assert_fails(
            self.workflow(closing=script),
            "does not read the newest run the issue's body and comments name",
        )

    def test_a_closer_that_does_not_fetch_the_issue_body_fails(self):
        script = self.closing().replace(
            '  body=$(gh issue view "$1" --json body --jq \'.body\')\n', "", 1
        )
        self.assert_fails(
            self.workflow(closing=script),
            "does not read the newest run the issue's body and comments name",
        )

    def test_a_closer_without_the_run_id_fails(self):
        # The guard compares against `$run_id`; without the id it reads an empty value and
        # every numeric test against it fails, so the closer never closes.
        script = self.closing().replace(check_workflows.ISSUE_RUN_ID + "\n", "")
        self.assert_fails(
            self.workflow(closing=script),
            "compares the newest report with no id of its own",
        )

    def test_a_closer_that_reads_comments_without_paging_fails(self):
        # `gh issue view --json comments` answers with the first hundred, so a report past
        # that page is missed and the close takes a newer report away. The paged read is
        # pinned, so a closer that kept the `reported=` line and lost the page is named.
        script = self.closing().replace(
            check_workflows.ISSUE_COMMENTS,
            'comments=$(gh issue view "$1" --json comments --jq \'.comments[].body\')',
        )
        self.assert_fails(
            self.workflow(closing=script),
            "reads the issue's comments with a call that does not page them",
        )

    def test_a_closer_that_reads_other_authors_comments_fails(self):
        # The issue lookup checks the issue author, but any participant can comment on
        # the issue. Reading every comment lets their run link steer the close.
        script = self.closing().replace(
            check_workflows.ISSUE_COMMENTS,
            check_workflows.ISSUE_COMMENTS_UNFILTERED,
        )
        self.assert_fails(
            self.workflow(closing=script),
            "reads comments from accounts other than `github-actions[bot]`",
        )

    def test_a_closer_that_pages_issue_comments_for_a_comments_read_fails(self):
        # `ISSUE_COMMENTS` matched inside `issue_comments=$(...)`, so a closer that read
        # `$comments` and assigned only `issue_comments` passed the paged-check pin while
        # `$comments` stayed empty and every report on the issue was missed.
        script = self.closing().replace(
            check_workflows.ISSUE_COMMENTS,
            check_workflows.ISSUE_COMMENTS_KEPT,
        )
        self.assert_fails(
            self.workflow(closing=script),
            "reads the issue's comments with a call that does not page them",
        )

    def test_a_closer_that_compares_runs_as_limited_integers_fails(self):
        # A huge numeric reference makes `[ -gt ]` fail inside the condition and fall
        # through to the close branch, taking a genuine newer report away.
        script = self.closing().replace(
            check_workflows.ISSUE_NEWER_REPORT,
            'if [ -n "$reported" ] && [ "$reported" -gt "$run_id" ]; then',
        )
        self.assert_fails(
            self.workflow(closing=script),
            "closes the issue without comparing that run with this one",
        )

    def test_a_closer_without_the_comparison_fails(self):
        script = self.closing().replace(
            check_workflows.ISSUE_NEWER_REPORT, "if true; then"
        )
        self.assert_fails(
            self.workflow(closing=script),
            "closes the issue without comparing that run with this one",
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
            "fi\nlisting=''",
            "fi\nprintf 'Verifying %s was drilled on run %s\\n' "
            "\"$RELEASE_TAG\" \"$run_url\"\nlisting=''",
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


    def test_a_multiline_diagnostic_with_a_literal_fi_does_not_end_the_branch(self):
        script = self.filing().replace(
            'if [ -n "$number" ]; then\n',
            'if [ -n "$number" ]; then\n'
            "printf 'first diagnostic line\nfi\nlast diagnostic line\n' >&2\n",
            1,
        )
        self.assertEqual(self.failures(self.workflow(filing=script)), [])

    def test_a_disabled_verification_step_does_not_count_before_the_stamp(self):
        for check in (
            "Tools/check-release-assets.sh",
            "Tools/check-archive.py",
            "./Tools/check-installers.ps1",
        ):
            with self.subTest(check=check):
                check_workflows.problems.clear()
                data = self.workflow()
                for job in data["jobs"].values():
                    for step in job.get("steps") or []:
                        if check in str(step.get("run") or ""):
                            step["if"] = "${{ false }}"
                self.assert_fails(data, "after its verification steps")

    def test_a_commented_verification_command_does_not_count_before_the_stamp(self):
        for job_name, check in (
            ("verify", "Tools/check-release-assets.sh"),
            ("verify-windows", "Tools/check-archive.py"),
            ("verify-windows", "./Tools/check-installers.ps1"),
        ):
            with self.subTest(job=job_name, check=check):
                check_workflows.problems.clear()
                data = self.workflow()
                step = next(
                    step
                    for step in data["jobs"][job_name]["steps"]
                    if check in str(step.get("run") or "")
                )
                step["run"] = "\n".join(
                    "# " + line if check in line else line
                    for line in step["run"].splitlines()
                )
                self.assert_fails(data, "after its verification steps")

    def test_a_quoted_mention_of_a_verification_command_does_not_count(self):
        for job_name, check in (
            ("verify", "Tools/check-release-assets.sh"),
            ("verify-windows", "Tools/check-archive.py"),
            ("verify-windows", "./Tools/check-installers.ps1"),
        ):
            with self.subTest(job=job_name, check=check):
                check_workflows.problems.clear()
                data = self.workflow()
                step = next(
                    step
                    for step in data["jobs"][job_name]["steps"]
                    if check in str(step.get("run") or "")
                )
                step["run"] = "printf '%s\\n' '" + check + "'"
                self.assert_fails(data, "after its verification steps")

    def test_a_comment_after_the_stamp_naming_a_check_passes(self):
        data = self.workflow()
        for job_name, check in (
            ("verify", "Tools/check-release-assets.sh"),
            ("verify-windows", "Tools/check-archive.py"),
            ("verify-windows", "./Tools/check-installers.ps1"),
        ):
            data["jobs"][job_name]["steps"].append(
                {"name": "note", "run": "printf '%s\\n' '# " + check + "'"}
            )
        self.assertEqual(self.failures(data), [])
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
        return run + (
            '\nAUDIT_ISSUE="$AUDIT_DRILL_ISSUE"\n'
            + LOOKUP
            + '\nif [ -n "$number" ]; then\n'
            '  gh issue close "$number" --comment "A drill\'s issue is closed by a later '
            'passing run."\n'
            "fi"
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
            + check_workflows.BODY_WRITER
            + "\n"
            + check_workflows.ISSUE_RUN_ID
            + "\n"
            + LOOKUP
            + '\nif [ -n "$number" ]; then\n  read_runs "$number"\n  '
            + check_workflows.ISSUE_NEWER_REPORT
            + '\n'
            '    printf \'a newer run reported, so the issue stays open\\n\'\n'
            "  else\n"
            '    gh issue close "$number" --comment "$AUDIT_ISSUE"\n'
            "  fi\n"
            "fi",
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
            "run": run if run is not None else f"python {self.AUDIT['script']}",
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
        if self.AUDIT.get("newest"):
            job["concurrency"] = {
                "group": "pin-audit-issue",
                "cancel-in-progress": False,
                "queue": "max",
            }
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
        self.assertEqual(
            self.failures(
                self.workflow(
                    env=self.token(), run=f"python3.12 -u -B {self.AUDIT['script']}"
                )
            ),
            [],
        )

    def test_interpreter_flags_that_do_not_run_the_script_fail(self):
        path = self.AUDIT["script"]
        for run in (
            f"python3 --version {path}",
            f"python3 -V {path}",
            f"python3 -c 'print(1)' {path}",
            f"python3 -m module {path}",
            f"python3 -h {path}",
            f"python3 --help {path}",
            f"python3 - {path}",
            f"sh -c 'echo' {path}",
            f"bash -s {path}",
            f"pwsh -Command 'echo' {path}",
        ):
            with self.subTest(run=run):
                self.assertFalse(check_workflows.runs_script_path(run, path))

    def test_interpreter_flags_that_keep_running_the_script_pass(self):
        path = self.AUDIT["script"]
        for run in (
            f"python3 -u -B {path}",
            f"python3 -W ignore {path}",
            f"python3 -X utf8 {path}",
            f"bash -o pipefail {path}",
            f"pwsh -NoProfile -File {path}",
        ):
            with self.subTest(run=run):
                self.assertTrue(check_workflows.runs_script_path(run, path))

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

    def test_a_report_that_skips_the_edit_when_findings_match_fails(self):
        # The closer reads the run id from the opening line. Skipping the edit when the
        # findings match leaves an older run id in the body, so a delayed passing run can
        # close the issue over a newer failure.
        run = self.reporter()["run"] + (
            '\nif [ "$open" != "$findings" ]; then\n  :\nfi'
        )
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "skips the body update when the findings match",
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
            "the step that reports a failure never reads $AUDIT_ISSUE",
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
            "the step that closes the issue on a pass never reads $AUDIT_ISSUE",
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
            LOOKUP, "gh issue list --state open | head -1\n" + LOOKUP, 1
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
            "has 2 line(s) naming it",
        )

    def newest(self, close):
        """`close` behind the newest-report read and guard every entry now declares.

        The default closer carries them, so a test that writes a run of its own has to as
        well: without it the rule reports the missing guard beside the fault under test,
        and `assert_fails` holds each case to one problem.
        """
        return (
            check_workflows.BODY_WRITER
            + "\n"
            + check_workflows.ISSUE_RUN_ID
            + "\n"
            + 'read_runs "$number"\n'
            + check_workflows.ISSUE_NEWER_REPORT
            + "\n"
            + '  printf \'a newer run reported, so the issue stays open\\n\'\n'
            + "else\n"
            + close
            + "\nfi"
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
                + (
                    body_refresh("body.md")
                    if self.AUDIT.get("body_compare")
                    else body_newest("body.md")
                )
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
            + (
                body_refresh("body.md")
                if self.AUDIT.get("body_compare")
                else body_newest("body.md")
            )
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
        run = self.reporter()["run"].replace(check_workflows.ISSUE_AUTHOR, "", 1)
        self.assert_fails(
            self.workflow(env=self.token(), reporter=self.reporter(run=run)),
            "must find the issue through exactly one `gh issue list` line",
        )

    def require_newest_reporter(self):
        if not self.AUDIT.get("newest_reporter"):
            self.skipTest("this audit's reporter does not keep the newest run's report")

    def test_a_reporter_that_drops_the_newest_report_guard_fails(self):
        self.require_newest_reporter()
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_NEWER_REPORT not in line
        )
        self.assert_reports(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "keeps a newer report",
        )

    def test_a_reporter_without_its_own_run_id_fails(self):
        self.require_newest_reporter()
        run = "\n".join(
            line
            for line in self.reporter()["run"].splitlines()
            if check_workflows.ISSUE_RUN_ID not in line
        )
        self.assert_reports(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "no id of its own",
        )

    def test_a_second_edit_outside_the_guard_fails(self):
        self.require_newest_reporter()
        run = self.reporter(drill=False)["run"]
        run += '\ngh issue edit "$number" --body-file body.md'
        self.assert_reports(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "outside the branch that keeps a newer report",
        )

    def test_a_reporter_that_reads_comments_fails(self):
        self.require_newest_reporter()
        run = self.reporter(drill=False)["run"].replace(
            check_workflows.BODY_WRITER, check_workflows.ISSUE_LAST_RUN, 1
        )
        self.assert_reports(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "does not read the run the issue body names",
        )

    def test_a_closer_that_reads_comments_fails(self):
        run = self.closer()["run"].replace(
            check_workflows.BODY_WRITER, check_workflows.ISSUE_LAST_RUN, 1
        )
        self.assert_fails(
            self.workflow(env=self.token(), closer=self.closer(run=run)),
            "does not read the newest run",
        )

    def test_a_job_without_the_shared_concurrency_group_fails(self):
        data = self.workflow(env=self.token())
        del data["jobs"]["audit"]["concurrency"]
        self.assert_fails(data, "no shared concurrency group")

    def test_a_shared_issue_group_cannot_depend_on_the_ref(self):
        data = self.workflow(env=self.token())
        group = data["jobs"]["audit"]["concurrency"]
        group["group"] += "-${{ github.ref_name }}"
        self.assert_fails(data, "no shared concurrency group")

    def test_a_job_without_queue_max_fails(self):
        # `cancel-in-progress: false` still leaves only one pending run: a later trigger
        # replaces the one waiting, so its failure is never reported.
        data = self.workflow(env=self.token())
        data["jobs"]["audit"]["concurrency"].pop("queue")
        self.assert_fails(data, "no `queue: max`")

    def test_a_job_group_matching_the_workflow_group_fails(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "PIN-AUDIT-ISSUE",
            "cancel-in-progress": False,
            "queue": "max",
        }
        self.assert_fails(data, "matching the workflow's")

    def test_a_job_group_different_from_the_workflow_group_passes(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "workflow-group",
            "cancel-in-progress": False,
            "queue": "max",
        }
        self.assertEqual(self.failures(data), [])

    def test_a_shared_workflow_group_without_queue_max_fails(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "workflow-group",
            "cancel-in-progress": False,
        }
        self.assert_fails(data, "no `queue: max`")

    def test_a_shared_workflow_group_with_cancellation_fails(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "workflow-group",
            "cancel-in-progress": True,
            "queue": "max",
        }
        self.assert_fails(data, "cancels a running audit")

    def test_a_literal_workflow_expression_matching_the_job_group_fails(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "${{ 'pin-audit-issue' }}",
            "cancel-in-progress": False,
            "queue": "max",
        }
        self.assert_fails(data, "matching the workflow's")

    def test_an_unresolved_workflow_group_expression_fails(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "${{ github.workflow }}",
            "cancel-in-progress": False,
            "queue": "max",
        }
        self.assert_fails(data, "cannot resolve")

    def test_a_run_id_workflow_group_does_not_match_the_job_group(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "ci-${{ github.run_id }}",
            "cancel-in-progress": False,
        }
        self.assertEqual(self.failures(data), [])

    def test_a_literal_run_id_workflow_group_is_shared_and_needs_queue_max(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "${{ 'github.run_id' }}",
            "cancel-in-progress": False,
        }
        self.assert_fails(data, "no `queue: max`")

    def test_a_literal_run_id_workflow_group_matching_the_job_group_fails(self):
        data = self.workflow(env=self.token())
        data["jobs"]["audit"]["concurrency"]["group"] = "github.run_id"
        data["concurrency"] = {
            "group": "${{ 'github.run_id' }}",
            "cancel-in-progress": False,
            "queue": "max",
        }
        self.assert_fails(data, "matching the workflow's")

    def test_a_compound_run_id_workflow_expression_cannot_hide_a_collision(self):
        data = self.workflow(env=self.token())
        data["concurrency"] = {
            "group": "${{ github.run_id && 'pin-audit-issue' }}",
            "cancel-in-progress": False,
            "queue": "max",
        }
        self.assert_fails(data, "cannot resolve")

    def test_a_closer_in_another_job_without_the_shared_concurrency_fails(self):
        data = self.workflow(env=self.token())
        job = data["jobs"]["audit"]
        closer = job["steps"].pop()
        data["jobs"]["closer"] = {
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 15,
            "env": dict(job["env"]),
            "steps": [closer],
        }
        self.assert_fails(data, "no shared concurrency group")

    def test_a_closer_in_another_job_with_a_case_variant_of_the_group_passes(self):
        data = self.workflow(env=self.token())
        job = data["jobs"]["audit"]
        closer = job["steps"].pop()
        data["jobs"]["closer"] = {
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 15,
            "needs": "audit",
            "concurrency": {
                "group": "PIN-AUDIT-ISSUE",
                "cancel-in-progress": False,
                "queue": "max",
            },
            "env": dict(job["env"]),
            "steps": [closer],
        }
        self.assertEqual(self.failures(data), [])

    def test_a_closer_in_another_job_without_an_audit_dependency_fails(self):
        data = self.workflow(env=self.token())
        job = data["jobs"]["audit"]
        closer = job["steps"].pop()
        data["jobs"]["closer"] = {
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 15,
            "concurrency": {
                "group": "PIN-AUDIT-ISSUE",
                "cancel-in-progress": False,
                "queue": "max",
            },
            "env": dict(job["env"]),
            "steps": [closer],
        }
        self.assert_fails(data, "does not depend on the audit job")

    def test_a_closer_in_another_job_with_another_group_fails(self):
        data = self.workflow(env=self.token())
        job = data["jobs"]["audit"]
        closer = job["steps"].pop()
        data["jobs"]["closer"] = {
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 15,
            "concurrency": {
                "group": "other-issue-group",
                "cancel-in-progress": False,
                "queue": "max",
            },
            "env": dict(job["env"]),
            "steps": [closer],
        }
        self.assert_fails(data, "not the failure reporter's")

    def test_a_closer_group_differing_only_by_case_passes(self):
        data = self.workflow(env=self.token())
        job = data["jobs"]["audit"]
        closer = job["steps"].pop()
        data["jobs"]["closer"] = {
            "runs-on": "ubuntu-latest",
            "timeout-minutes": 15,
            "needs": "audit",
            "concurrency": {
                "group": "PIN-AUDIT-ISSUE",
                "cancel-in-progress": False,
                "queue": "max",
            },
            "env": dict(job["env"]),
            "steps": [closer],
        }
        self.assertEqual(self.failures(data), [])

    def test_a_report_guard_without_its_else_fails(self):
        # The guard has no else, so the edit below is outside it; a later unrelated `if`
        # does have an else, and branch_else_body must stop at the guard's own `fi`
        # rather than take that later else as the guard's.
        self.require_newest_reporter()
        if self.AUDIT.get("body_compare"):
            self.skipTest("this audit's guard else holds the body comparison too")
        run = self.reporter(drill=False)["run"]
        guarded = (
            "  "
            + check_workflows.ISSUE_NEWER_REPORT
            + "\n    printf 'a newer run wrote the issue\\n'\n  else\n"
            '    gh issue edit "$number" --body-file body.md\n  fi\n'
        )
        unguarded = (
            "  "
            + check_workflows.ISSUE_NEWER_REPORT
            + "\n    printf 'a newer run wrote the issue\\n'\n  fi\n"
            "  if [ x ]; then\n    :\n  else\n"
            '    gh issue edit "$number" --body-file body.md\n  fi\n'
        )
        self.assertIn(guarded, run)
        run = run.replace(guarded, unguarded, 1)
        self.assert_reports(
            self.workflow(env=self.token(), reporter=self.reporter(run=run, drill=False)),
            "outside the branch that keeps a newer report",
        )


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


class IssueLookupOldestTest(unittest.TestCase):
    """The lookup chooses the oldest open issue when two issues match.

    `gh issue list` returns newest first, so `| head -1` updated a newer duplicate
    (#483) while the original issue (#454) stayed unchanged. Sorting the issue numbers
    ascending before `head -1` picks the oldest open match.
    """

    def test_the_lookup_sorts_matching_numbers_before_taking_the_first(self):
        lookup = check_workflows.ISSUE_LOOKUP
        self.assertIn('.number" | sort -n | head -1)', lookup)
        self.assertLess(lookup.index("sort -n"), lookup.index("head -1"))


class KeyAuditNewestReportRule(unittest.TestCase):
    """A passing run must not close an issue a newer run has written on.

    An older run can finish after a newer one has reported a failure, and a close there
    takes that report away. The key audit's closer reads the newest run the issue's body
    and bot-authored comments name, and closes only when that run is not newer than itself:
    the read and the guard it feeds are pinned as `ISSUE_LAST_RUN` and
    `ISSUE_NEWER_REPORT`, and the entry declares them with `newest`.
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
            + '\nif [ -n "$number" ]; then\n'
            '  gh issue comment "$number" --body-file key-audit-issue.md\n'
            "else\n"
            '  gh issue create --title "$AUDIT_ISSUE" --body-file key-audit-issue.md\n'
            "fi",
        }
        audit = {
            "name": "Audit the key sets against the schema",
            "run": f"python {self.AUDIT['script']}",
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
                    "concurrency": {
                        "group": "key-drift-audit-issue",
                        "cancel-in-progress": False,
                        "queue": "max",
                    },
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

    def close(self, read=True, guard=True):
        """A closer that reads the newest run and compares it, as far as the flags say."""
        run = ""
        if read:
            run += (
                'comments=$(gh api --paginate "repos/example/repo/issues/$1/comments" '
                "--jq '.[] | " + check_workflows.BOT_COMMENT_FILTER + " | .body')\n"
            )
            run += check_workflows.ISSUE_LAST_RUN + "\n"
        run += LOOKUP + '\nif [ -n "$number" ]; then\n'
        if read:
            run += '  read_runs "$number"\n'
        if guard:
            run += (
                check_workflows.ISSUE_RUN_ID
                + "\n"
                + check_workflows.ISSUE_NEWER_REPORT
                + "\n    printf 'stays open\\n'\n  else\n"
                '    gh issue close "$number" --comment "$AUDIT_ISSUE"\n  fi\nfi'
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

    def test_a_closer_that_reads_comments_without_paging_fails(self):
        run = self.close().replace(
            check_workflows.ISSUE_COMMENTS,
            'comments=$(gh issue view "$1" --json comments --jq \'.comments[].body\')',
        )
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any("does not page them" in problem for problem in problems), problems
        )

    def test_a_closer_that_reads_other_authors_comments_fails(self):
        run = self.close().replace(
            check_workflows.ISSUE_COMMENTS,
            check_workflows.ISSUE_COMMENTS_UNFILTERED,
        )
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any(
                "reads comments from accounts other than" in problem
                for problem in problems
            ),
            problems,
        )

    def test_a_closer_that_compares_runs_as_limited_integers_fails(self):
        run = self.close().replace(
            check_workflows.ISSUE_NEWER_REPORT,
            'if [ -n "$reported" ] && [ "$reported" -gt "$run_id" ]; then',
        )
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any(
                "closes the issue without comparing that run with this one" in problem
                for problem in problems
            ),
            problems,
        )

    def test_a_closer_without_the_newest_run_read_fails(self):
        problems = self.problems_for(self.closer(self.close(read=False)))
        self.assertTrue(
            any("does not read the newest run" in problem for problem in problems), problems
        )

    def test_a_closer_that_reads_every_comment_fails(self):
        run = self.close().replace(check_workflows.BOT_COMMENT_FILTER, "True", 1)
        problems = self.problems_for(self.closer(run))
        self.assertTrue(
            any(
                "does not read only bot-authored comments" in problem
                for problem in problems
            ),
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
        script = (
            f"body='{body}'\ncomments='{comments}'\n"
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


class MainHealthNewestReportRule(unittest.TestCase):
    """Every main-health step that closes an issue must read the newest report first.

    main-health files and closes four issues, in four steps, and each can run while a newer
    run has already written on its issue: a close in any of them takes that report away.
    The rule held only the pass closer to the read and the guard, so the other three were
    covered by nothing in this file even though the workflow carried them. Each step is now
    dropped one of the four pinned lines in turn, and the rule must name that step.

    Every step reads the writer id from the opening sentence only: the pass closer under
    `body`, the three steps that compose a body of their own under `issue_body`. Comments
    are not read, so quoted check-run links or participant comments cannot veto a close.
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
            if "gh issue close" in str(step.get("run") or "")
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
    def test_the_workflow_has_four_steps_that_close_an_issue(self):
        self.assertEqual(
            [step.get("name") for step in self.closing_steps(self.shipped())],
            list(self.STEPS),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_each_closing_step_carries_the_newest_report_read(self):
        pass_closer = self.step(self.shipped(), self.STEPS[0])["run"]
        self.assertEqual(pass_closer.count(check_workflows.BODY_WRITER), 1)
        self.assertNotIn(check_workflows.ISSUE_COMMENTS, pass_closer)
        for name in self.STEPS[1:]:
            with self.subTest(step=name):
                run = self.step(self.shipped(), name)["run"]
                self.assertEqual(run.count(check_workflows.BODY_WRITER_KEPT), 1)
                self.assertNotIn(check_workflows.ISSUE_COMMENTS_KEPT, run)
                forms = check_workflows.BODY_WRITER_FORMS
                self.assertEqual(len([form for form in forms if form in run]), 1)

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_the_dispatcher_guard_does_not_read_comments(self):
        data = self.shipped()
        step = self.step(data, "File or close the dispatcher issue")
        step["run"] = step["run"].replace(
            check_workflows.BODY_WRITER_KEPT, check_workflows.ISSUE_LAST_RUN, 1
        )
        self.assertIn(
            "the step 'File or close the dispatcher issue' does not read the newest run",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_stops_reading_the_newest_report_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                self.without(step, check_workflows.BODY_WRITER_FORMS)
                self.assertIn(
                    f"the step {name!r} does not read the newest run",
                    "\n".join(self.failures(data)),
                )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_step_that_reads_the_body_and_comments_instead_fails(self):
        for name in self.STEPS:
            with self.subTest(step=name):
                data = self.shipped()
                step = self.step(data, name)
                run = step["run"]
                for body_form, last_form in (
                    (check_workflows.BODY_WRITER, check_workflows.ISSUE_LAST_RUN),
                    (check_workflows.BODY_WRITER_KEPT, check_workflows.ISSUE_LAST_RUN_KEPT),
                ):
                    if body_form in run:
                        step["run"] = run.replace(body_form, last_form, 1)
                        break
                self.assertIn(
                    f"the step {name!r} does not read the newest run",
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
    def test_each_close_path_reads_its_issue_independently(self):
        for name in self.STEPS:
            data = self.shipped()
            lines = self.step(data, name)["run"].splitlines()
            close_lines = [
                index
                for index, line in enumerate(lines)
                if "gh issue close" in line and not line.lstrip().startswith("#")
            ]
            self.assertTrue(close_lines, name)
            for close_index in close_lines:
                with self.subTest(step=name, close=close_index):
                    check_workflows.problems.clear()
                    data = self.shipped()
                    step = self.step(data, name)
                    lines = step["run"].splitlines()
                    earlier = [
                        index
                        for index in range(close_index)
                        if 'read_runs "$number"' in lines[index]
                    ]
                    self.assertTrue(earlier, name)
                    step["run"] = "\n".join(
                        line for index, line in enumerate(lines) if index != earlier[-1]
                    )
                    self.assertIn(
                        f"the step {name!r} closes an issue without reading its report "
                        "after the lookup",
                        "\n".join(self.failures(data)),
                    )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_close_after_the_newer_guard_fails(self):
        data = self.shipped()
        step = self.step(data, self.STEPS[0])
        close = '    gh issue close "$number" --comment "$comment"\n'
        self.assertIn(close, step["run"])
        run = step["run"].replace(close, "", 1)
        guard_at = run.index(check_workflows.ISSUE_NEWER_REPORT)
        fi = "\n  fi\n"
        fi_at = run.index(fi, guard_at) + len(fi)
        step["run"] = run[:fi_at] + close + run[fi_at:]
        self.assertIn(
            "outside the branch that keeps a newer report",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_commented_out_read_runs_call_fails(self):
        data = self.shipped()
        step = self.step(data, self.STEPS[0])
        lines = step["run"].splitlines()
        for index, line in enumerate(lines):
            if 'read_runs "$number"' in line:
                lines[index] = line.replace('read_runs "$number"', '# read_runs "$number"')
                break
        step["run"] = "\n".join(lines)
        self.assertIn(
            "closes an issue without reading its report after the lookup",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_commented_out_inline_body_read_fails(self):
        script = (
            "          " + check_workflows.ISSUE_LOOKUP + "\n"
            '          if [ -n "$number" ]; then\n'
            '            # body=$(gh issue view "$number" --json body --jq \'.body\')\n'
            "            reported=$(printf '%s\\n' \"$body\" | head -1 | grep -oE "
            "'on run https?://[^ ]*actions/runs/[0-9]+' | grep -o 'actions/runs/[0-9]*' "
            "| awk -F/ '{print $NF}' || true)\n"
            "            " + check_workflows.ISSUE_NEWER_REPORT + "\n"
            "              echo keep\n"
            "            else\n"
            '              gh issue close "$number"\n'
            "            fi\n"
            "          fi\n"
        )
        problems = check_workflows.close_path_problems(
            script, writer_forms=check_workflows.BODY_WRITER_FORMS
        )
        self.assertTrue(any("without reading" in problem for problem in problems), problems)

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_closed_sibling_read_does_not_satisfy_the_close_path(self):
        script = (
            "          " + check_workflows.ISSUE_LOOKUP + "\n"
            "          if true; then\n"
            '            read_runs "$number"\n'
            "          fi\n"
            "          case $action in\n"
            "            close)\n"
            '              if [ -n "$number" ]; then\n'
            "                " + check_workflows.ISSUE_NEWER_REPORT + "\n"
            "                  echo keep\n"
            "                else\n"
            '                  gh issue close "$number"\n'
            "                fi\n"
            "              fi\n"
            "              ;;\n"
            "          esac\n"
        )
        problems = check_workflows.close_path_problems(script)
        self.assertTrue(any("without reading" in problem for problem in problems), problems)

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_column_zero_guard_does_not_search_before_the_lookup(self):
        script = (
            'read_runs "$number"\n'
            + check_workflows.ISSUE_LOOKUP + "\n"
            + check_workflows.ISSUE_NEWER_REPORT + "\n"
            "  echo keep\n"
            "else\n"
            '  gh issue close "$number"\n'
            "fi\n"
        )
        problems = check_workflows.close_path_problems(script)
        self.assertTrue(any("without reading" in problem for problem in problems), problems)

    @unittest.skipUnless(HAVE_YAML, PATTERN)
    def test_a_skipped_edit_in_an_edit_step_fails(self):
        names = [
            step.get("name")
            for job in self.shipped()["jobs"].values()
            for step in job.get("steps") or []
            if any(
                "gh issue edit" in line and not line.lstrip().startswith("#")
                for line in str(step.get("run") or "").splitlines()
            )
        ]
        self.assertTrue(names)
        for name in names:
            with self.subTest(step=name):
                check_workflows.problems.clear()
                data = self.shipped()
                step = next(
                    step
                    for job in data["jobs"].values()
                    for step in job.get("steps") or []
                    if step.get("name") == name
                )
                lines = step["run"].splitlines()
                at = next(
                    index
                    for index, line in enumerate(lines)
                    if "gh issue edit" in line and not line.lstrip().startswith("#")
                )
                indent = lines[at][: len(lines[at]) - len(lines[at].lstrip())]
                lines[at : at + 1] = [
                    indent + 'if [ "$open" != "$list" ]; then',
                    lines[at],
                    indent + "fi",
                ]
                step["run"] = "\n".join(lines)
                self.assertIn(
                    "skips the body update when the findings match",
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
            if "issue create" in str(step.get("run") or "")
            and "issue close" in str(step.get("run") or "")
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
        step["run"] = step["run"].replace(
            'if [ -z "$number" ]; then', "if true; then", 1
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
        step["run"] = step["run"].replace("--limit 1000", "--limit 30")
        problems = self.failures(data)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("--limit 1000", "\n".join(problems))
        self.assertIn("without the pinned lookup", "\n".join(problems))

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_respelled_lookup_cannot_hide_a_close_outside_the_guard(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(
            "--state open --limit 1000", "--limit 1000 --state open", 1
        )
        lines = step["run"].splitlines()
        close_at = next(
            index for index, line in enumerate(lines) if "gh issue close" in line
        )
        close_line = lines.pop(close_at)
        lines.insert(close_at + 1, close_line)
        step["run"] = "\n".join(lines)
        problems = self.failures(data)
        self.assertIn("closes an issue without the pinned lookup", "\n".join(problems))

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_commented_out_read_runs_call_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        lines = step["run"].splitlines()
        close_at = next(
            index for index, line in enumerate(lines) if "gh issue close" in line
        )
        for index in range(close_at - 1, -1, -1):
            if 'read_runs "$number"' in lines[index]:
                lines[index] = lines[index].replace(
                    'read_runs "$number"', '# read_runs "$number"'
                )
                break
        step["run"] = "\n".join(lines)
        self.assertIn(
            "closes an issue without reading its report after the lookup",
            "\n".join(self.failures(data)),
        )

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_lookup_for_another_author_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = step["run"].replace(
            "app/github-actions", "some-other-user", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("name the author", "\n".join(problems))
        self.assertIn("without the pinned lookup before it", "\n".join(problems))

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
    def test_a_lookup_for_another_author_fails(self):
        data = self.shipped()
        step = self.filer(data)
        step["run"] = step["run"].replace(
            "app/github-actions", "some-other-user", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 3, problems)
        self.assertIn("name the author", "\n".join(problems))
        self.assertIn("without the pinned lookup before it", "\n".join(problems))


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
        step["run"] = step["run"][: step["run"].index("# A drill's issue is closed")]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("chooses DEADLINE_DRILL_ISSUE once", problems[0])

    @unittest.skipUnless(HAVE_YAML, "check-workflows.py imports PyYAML inside main()")
    def test_a_drill_title_chosen_with_no_close_fails(self):
        data = self.shipped()
        step = self.escalator(data)
        step["run"] = "\n".join(
            line
            for line in step["run"].splitlines()
            if 'gh issue close "$number" --comment "A drill' not in line
        )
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
        step["run"] = run[:cut].rstrip("\n")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never chooses", problems[0])

    def test_a_closer_that_chooses_it_before_the_real_close_fails(self):
        data = self.shipped()
        step = self.closer(data)
        run = step["run"]
        cut = run.index("# A drill's issue is closed")
        cleanup = run[cut:]
        head = run[:cut]
        anchor = head.index(LOOKUP)
        start = head.rindex("\n", 0, anchor) + 1
        step["run"] = (
            head[:start] + cleanup.rstrip("\n") + "\n" + head[start:].rstrip("\n")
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


class CloserCoverageRule(unittest.TestCase):
    """A closer outside the audited workflows has no rule that holds its guard.

    `check_scheduled_audit` reads closers only from workflows in `SCHEDULED_AUDITS`, and
    `check_verify_report` reads only `verify-release.yml`'s. A new workflow that adds
    `gh issue close` would close over a newer report with every rule still green, so the
    repo-wide check walks every workflow and refuses one outside that covered set.
    """

    def setUp(self):
        check_workflows.problems.clear()

    def failures(self, loaded):
        quiet(check_workflows.check_every_closer_is_guarded, loaded)
        return check_workflows.problems

    def workflow(self, run="echo ok\n"):
        return {
            "on": {"push": None},
            "jobs": {
                "report": {
                    "runs-on": "ubuntu-latest",
                    "timeout-minutes": 5,
                    "steps": [
                        {"name": "Read", "run": "echo ok\n"},
                        {"name": "Close the issue", "run": run},
                    ],
                }
            },
        }

    def test_an_uncovered_closer_fails(self):
        problems = self.failures({"probe.yml": self.workflow("gh issue close 7\n")})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            ".github/workflows/probe.yml: job 'report' step 2 "
            "('Close the issue') runs `gh issue close`",
            problems[0],
        )
        self.assertIn(
            "neither a scheduled audit nor verify-release.yml", problems[0]
        )

    def test_a_covered_closer_passes(self):
        covered = [audit["workflow"] for audit in check_workflows.SCHEDULED_AUDITS]
        covered.append(check_workflows.VERIFY_WORKFLOW)
        for workflow in covered:
            with self.subTest(workflow=workflow):
                self.assertEqual(
                    self.failures({workflow: self.workflow("gh issue close 7\n")}),
                    [],
                )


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
        # More often than weekly is what this rule asks for, whatever the watch forgives.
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

    def repo(self, path):
        return (pathlib.Path(__file__).resolve().parent.parent / path).read_text(
            encoding="utf-8"
        )

    def sources(
        self,
        script=None,
        test=None,
        worker=None,
        checker=None,
        checker_test=None,
    ):
        """The shipped files and self-tests, or mutated text the rule reads instead."""
        return {
            self.SCRIPT: self.here("dispatcher-issue.sh") if script is None else script,
            self.TEST: self.here("test_dispatcher_issue.py") if test is None else test,
            check_workflows.DISPATCHER_WORKER: (
                self.repo(check_workflows.DISPATCHER_WORKER)
                if worker is None
                else worker
            ),
            check_workflows.DISPATCHER_CHECKER: (
                self.repo(check_workflows.DISPATCHER_CHECKER)
                if checker is None
                else checker
            ),
            check_workflows.DISPATCHER_CHECKER_TEST: (
                self.repo(check_workflows.DISPATCHER_CHECKER_TEST)
                if checker_test is None
                else checker_test
            ),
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

    def test_a_read_gated_on_success_fails(self):
        # A red tip is where a stopped timer is found: the audit's cron is the run that
        # still arrives, and `success()` there would skip the read that reports the stop.
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["if"] = "${{ success() && github.event_name != 'workflow_dispatch' }}"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the read of the timer is gated on", problems[0])

    def test_an_issue_step_gated_on_success_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["if"] = step["if"].replace("!cancelled()", "success()")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the issue step is gated on", problems[0])

    def is_drill(self, step):
        """Whether a step stages the log a drill's issue step reads."""
        run = str(step.get("run") or "")
        return (
            check_workflows.DISPATCHER_ISSUE_INPUT in str(step.get("if") or "")
            and "dispatcher-watch.log" in run
            and check_workflows.DISPATCHER_ISSUE_SCRIPT not in run
        )

    def drill(self, data):
        return next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if self.is_drill(step)
        )

    def test_log_producers_must_precede_the_reporter_in_its_job(self):
        for producer in ("reader", "drill"):
            for move in ("later", "different job"):
                with self.subTest(producer=producer, move=move):
                    data = self.shipped()
                    reporter = self.step(data)
                    steps = next(job["steps"] for job in data["jobs"].values()
                                 if reporter in job.get("steps", []))
                    step = (self.drill(data) if producer == "drill" else
                            next(step for step in steps
                                 if "Tools/check-dispatcher.py" in step.get("run", "")))
                    steps.remove(step)
                    if move == "later":
                        steps.append(step)
                    else:
                        data["jobs"]["elsewhere"] = {"steps": [step]}
                    check_workflows.problems.clear()
                    self.assertEqual(len(self.failures(data)), 1)
                    self.assertIn("before the issue step in its job", check_workflows.problems[0])

    def test_a_reader_that_only_mentions_the_path_does_not_count(self):
        data = self.shipped()
        reporter = self.step(data)
        steps = next(job["steps"] for job in data["jobs"].values()
                     if reporter in job.get("steps", []))
        reader = next(step for step in steps
                      if "Tools/check-dispatcher.py" in str(step.get("run") or ""))
        mention = dict(reader, run="echo Tools/check-dispatcher.py")
        steps.remove(reader)
        steps.insert(0, mention)
        steps.append(reader)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("before the issue step in its job", problems[0])

    def test_a_reader_writing_another_log_path_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = step["run"].replace("tee dispatcher-watch.log", "tee timer.log")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write its output to 'dispatcher-watch.log'", problems[0])

    def test_a_reader_with_an_unrelated_write_to_the_log_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = step["run"].replace(
            "tee dispatcher-watch.log",
            "tee timer.log; : > dispatcher-watch.log",
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write its output to 'dispatcher-watch.log'", problems[0])

    def test_a_reader_without_the_script_guard_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = (
            "set -o pipefail\n"
            "python3 Tools/check-dispatcher.py 2>&1 | tee dispatcher-watch.log"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not check that Tools/check-dispatcher.py exists", problems[0])

    def test_a_reader_guard_after_the_invocation_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = (
            "set -o pipefail\n"
            "python3 Tools/check-dispatcher.py 2>&1 | tee dispatcher-watch.log\n"
            "if [ -f Tools/check-dispatcher.py ]; then\n"
            "  true\n"
            "fi"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not check that Tools/check-dispatcher.py exists", problems[0])

    def test_a_drill_writing_another_log_path_fails(self):
        data = self.shipped()
        step = self.drill(data)
        step["run"] = step["run"].replace("> dispatcher-watch.log", "> timer.log")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write 'dispatcher-watch.log'", problems[0])

    def test_a_drill_with_an_unrelated_write_to_the_log_fails(self):
        data = self.shipped()
        step = self.drill(data)
        step["run"] = step["run"].replace(
            "> dispatcher-watch.log",
            "> timer.log; : > dispatcher-watch.log",
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write 'dispatcher-watch.log'", problems[0])

    def test_a_reader_log_path_only_in_an_inline_comment_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = step["run"].replace(
            "tee dispatcher-watch.log", "tee timer.log # tee dispatcher-watch.log"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write its output to 'dispatcher-watch.log'", problems[0])

    def test_a_drill_log_path_only_in_an_inline_comment_fails(self):
        data = self.shipped()
        step = self.drill(data)
        step["run"] = step["run"].replace(
            "> dispatcher-watch.log", "> timer.log # > dispatcher-watch.log"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write 'dispatcher-watch.log'", problems[0])

    def test_a_reader_writing_a_suffixed_log_path_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = step["run"].replace(
            "tee dispatcher-watch.log", "tee dispatcher-watch.log.tmp"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write its output to 'dispatcher-watch.log'", problems[0])

    def test_a_drill_writing_a_suffixed_log_path_fails(self):
        data = self.shipped()
        step = self.drill(data)
        step["run"] = step["run"].replace(
            "> dispatcher-watch.log", "> dispatcher-watch.log.tmp"
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write 'dispatcher-watch.log'", problems[0])

    def test_writes_in_inline_shell_comments_do_not_count(self):
        for comment in ("tee dispatcher-watch.log", "> dispatcher-watch.log"):
            with self.subTest(comment=comment):
                self.assertFalse(
                    check_workflows.writes_path(
                        'printf "%s" "#" > timer.log # ' + comment, "dispatcher-watch.log"
                    )
                )

    def test_quoted_hash_before_a_real_log_write_passes(self):
        for write in ('| tee dispatcher-watch.log', "> 'dispatcher-watch.log'"):
            with self.subTest(write=write):
                self.assertTrue(
                    check_workflows.writes_path(
                        'printf "%s" "# still quoted" ' + write + " # comment",
                        "dispatcher-watch.log",
                    )
                )

    def test_a_hash_inside_a_multiline_quote_keeps_the_real_log_write(self):
        self.assertTrue(
            check_workflows.writes_path(
                "printf 'first line\n# note' > dispatcher-watch.log\n",
                "dispatcher-watch.log",
            )
        )

    def test_a_real_comment_after_a_multiline_quote_does_not_count(self):
        self.assertFalse(
            check_workflows.writes_path(
                "printf 'first line\n# note' > timer.log # > dispatcher-watch.log\n",
                "dispatcher-watch.log",
            )
        )

    def test_quoted_diagnostics_mentioning_a_write_do_not_count(self):
        for script in (
            "printf '%s\\n' 'tee dispatcher-watch.log'",
            "printf '%s\\n' '> dispatcher-watch.log'",
            'printf "%s\\n" "tee dispatcher-watch.log"',
            'printf "%s\\n" "> dispatcher-watch.log"',
        ):
            with self.subTest(script=script):
                self.assertFalse(
                    check_workflows.writes_path(script, "dispatcher-watch.log")
                )

    def test_quoted_real_writes_pass(self):
        for script in (
            'tee "dispatcher-watch.log"',
            "printf '%s\\n' data > 'dispatcher-watch.log'",
            'printf data 2> "dispatcher-watch.log"',
        ):
            with self.subTest(script=script):
                self.assertTrue(
                    check_workflows.writes_path(script, "dispatcher-watch.log")
                )

    def test_quoted_suffixed_writes_fail(self):
        for script in (
            'tee "dispatcher-watch.log".tmp',
            "printf data > 'dispatcher-watch.log'.tmp",
        ):
            with self.subTest(script=script):
                self.assertFalse(
                    check_workflows.writes_path(script, "dispatcher-watch.log")
                )

    def test_quoted_log_paths_pass(self):
        data = self.shipped()
        reader = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        reader["run"] = reader["run"].replace(
            "tee dispatcher-watch.log", 'tee "dispatcher-watch.log"'
        )
        drill = self.drill(data)
        drill["run"] = drill["run"].replace(
            "> dispatcher-watch.log", "> 'dispatcher-watch.log'"
        )
        self.assertEqual(self.failures(data), [])

    def test_a_reader_writing_a_quoted_suffixed_log_path_fails(self):
        data = self.shipped()
        step = next(
            step
            for job in data["jobs"].values()
            for step in job.get("steps") or []
            if "Tools/check-dispatcher.py" in str(step.get("run") or "")
        )
        step["run"] = step["run"].replace(
            "tee dispatcher-watch.log", 'tee "dispatcher-watch.log".tmp'
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write its output to 'dispatcher-watch.log'", problems[0])

    def test_a_drill_writing_a_quoted_suffixed_log_path_fails(self):
        data = self.shipped()
        step = self.drill(data)
        step["run"] = step["run"].replace(
            "> dispatcher-watch.log", '> "dispatcher-watch.log".tmp'
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not write 'dispatcher-watch.log'", problems[0])

    def test_a_drill_gated_on_success_fails(self):
        # The drill writes the log the issue step reads on a run that asked for it, so a
        # guard on `success()` skips it on the red tip a drill is there to cover.
        data = self.shipped()
        step = self.drill(data)
        step["if"] = "${{ success() && inputs.%s }}" % (
            check_workflows.DISPATCHER_ISSUE_INPUT
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the drill that stages a stopped timer is gated on", problems[0])

    def test_a_failure_blocking_conjunction_fails_on_all_three_steps(self):
        for fragment in ("Tools/check-dispatcher.py", "dispatcher-issue.sh", "drill"):
            with self.subTest(step=fragment):
                data = self.shipped()
                if fragment == "drill":
                    step = self.drill(data)
                else:
                    step = next(
                        step
                        for job in data["jobs"].values()
                        for step in job.get("steps") or []
                        if fragment in str(step.get("run") or "")
                    )
                step["if"] = step["if"].replace("!cancelled()", "!cancelled() && !failure()")
                check_workflows.problems.clear()
                problems = self.failures(data)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("is gated on", problems[0])

    def test_a_missing_drill_fails(self):
        # Without the staging step the drill's issue step reads no log, so the branch that
        # files a stopped timer is only ever reached by a real stop.
        data = self.shipped()
        for job in data["jobs"].values():
            job["steps"] = [
                step for step in job.get("steps") or [] if not self.is_drill(step)
            ]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step stages a stopped dispatcher", problems[0])

    def test_a_lookup_for_another_author_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace(
            "app/github-actions", "some-other-user", 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("name the author", "\n".join(problems))
        self.assertIn("without reading its body first", "\n".join(problems))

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

    def test_a_worker_that_drops_the_dispatcher_marker_fails(self):
        worker = self.repo(check_workflows.DISPATCHER_WORKER).replace(
            check_workflows.DISPATCHER_WORKER_BODY,
            "body: JSON.stringify({ ref: REF }),",
        )
        problems = self.failures(self.shipped(), worker=worker)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("inputs.dispatched_by", problems[0])

    def test_a_workflow_without_the_dispatched_by_input_fails(self):
        data = self.shipped()
        del data["on"]["workflow_dispatch"]["inputs"]["dispatched_by"]
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("declares no 'dispatched_by' input", problems[0])

    def test_a_dispatched_by_input_that_is_not_a_string_fails(self):
        data = self.shipped()
        data["on"]["workflow_dispatch"]["inputs"]["dispatched_by"]["type"] = "boolean"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not 'string'", problems[0])

    def test_a_dispatched_by_input_with_a_nonempty_default_fails(self):
        data = self.shipped()
        data["on"]["workflow_dispatch"]["inputs"]["dispatched_by"][
            "default"
        ] = "main-health-dispatch"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("defaults to", problems[0])

    def test_a_run_name_without_the_worker_marker_fails(self):
        data = self.shipped()
        data["run-name"] = "Main health"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("run-name", problems[0])

    def test_a_checker_without_the_worker_title_fails(self):
        checker = self.repo(check_workflows.DISPATCHER_CHECKER).replace(
            check_workflows.DISPATCHER_CHECKER_TITLE, 'WORKER_TITLE = "Main health"'
        )
        problems = self.failures(self.shipped(), checker=checker)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pin the Worker run-name", problems[0])

    def test_a_checker_that_ignores_display_title_fails(self):
        checker = self.repo(check_workflows.DISPATCHER_CHECKER).replace(
            check_workflows.DISPATCHER_CHECKER_FILTER, "True"
        )
        problems = self.failures(self.shipped(), checker=checker)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not select runs by the Worker title", problems[0])

    def test_a_missing_checker_self_test_fails(self):
        problems = self.failures(self.shipped(), checker_test="")
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Tools/test_check_dispatcher.py is missing or empty", problems[0])

    def test_a_step_that_drops_job_status_fails(self):
        problems = self.failures(self.without(self.shipped(), "--job-status"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never passes --job-status", problems[0])

    def test_a_job_status_argument_only_in_a_comment_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace(
            '--job-status "$JOB_STATUS"', '# --job-status "$JOB_STATUS"', 1
        )
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never passes --job-status", problems[0])

    def test_an_unquoted_job_status_passes(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace(
            '--job-status "$JOB_STATUS"', "--job-status $JOB_STATUS"
        )
        self.assertEqual(self.failures(data), [])

    def test_a_job_status_argument_with_a_suffix_fails(self):
        for value in ('$JOB_STATUS_OTHER', '"$JOB_STATUS_OTHER"', '"$JOB_STATUS".tmp'):
            with self.subTest(value=value):
                check_workflows.problems.clear()
                data = self.shipped()
                step = self.step(data)
                step["run"] = step["run"].replace(
                    '--job-status "$JOB_STATUS"', f"--job-status {value}"
                )
                problems = self.failures(data)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("never passes --job-status", problems[0])

    def test_a_literal_job_status_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["env"]["JOB_STATUS"] = "success"
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("never passes --job-status", problems[0])

    def test_a_close_outside_the_newer_run_guard_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"] + '\n          gh issue close "$number"\n'
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("outside the branch that keeps a newer report", problems[0])

    def test_a_close_without_reading_the_issue_first_fails(self):
        data = self.shipped()
        step = self.step(data)
        step["run"] = step["run"].replace('read_runs "$number"', "")
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("without reading its body first", problems[0])

    def test_a_commented_out_read_runs_call_in_a_close_branch_fails(self):
        data = self.shipped()
        step = self.step(data)
        lines = step["run"].splitlines()
        close_at = next(
            index for index, line in enumerate(lines) if line.strip() == "close)"
        )
        for index in range(close_at + 1, len(lines)):
            if 'read_runs "$number"' in lines[index]:
                lines[index] = lines[index].replace(
                    'read_runs "$number"', '# read_runs "$number"'
                )
                break
        step["run"] = "\n".join(lines)
        problems = self.failures(data)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("without reading its body first", problems[0])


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
