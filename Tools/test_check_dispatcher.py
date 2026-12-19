#!/usr/bin/env python3
"""Test the dispatcher watch offline, with the shapes the API returns.

The live read is exercised by `.github/workflows/main-health-audit.yml`; this file pins what
each answer means for the timer, with no network. The cases are the ones the watch exists
to tell apart: a signed Worker dispatch inside the bound, hand dispatches with no valid
signature, a forged or replayed proof, one past the bound, a run list with nothing signed
by the Worker, an answer carrying no readable date, and a read that could not answer at
all. Each is held to the line it prints, because the workflow's issue step greps
`stalled: ` and reads `state: ` to decide whether silence on a run is a clear.

The one-dispatch case is the fault this file was extended for: a drill on 2026-12-12
pressed **Run workflow**, which creates the same event the Cloudflare Worker creates, and
the next push run read that single two-minute-old run as a timer starting the workflow
again. It closed a finding that was 44.6h old, with the comment "the timer is starting this
workflow again". One run without a valid heartbeat is a press, so it clears nothing here.
The Worker now signs each dispatch with a shared HMAC secret, and runs whose proof does not
verify are ignored too, so even two fresh presses cannot clear a stop.

The signer case runs the Worker's own `src/index.js` in Node.js with a fake `fetch`, takes
the `worker_proof` it sends, and proves that this checker verifies it and rejects a tampered
copy. That holds the two signers together without a second implementation of the proof.

The unknown state is bounded too: signed dispatches that do not verify hold it for at most
the same bound, then report a stop that names the heartbeat secret. A missing secret in
the checker prints a clear warning at once, because no dispatch can verify without it.
When a proof fails, the log and step summary name the cause: stale timestamp, wrong
signature, or missing secret, and never print the secret value.
"""

import contextlib
import hashlib
import hmac
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKER_CODE = HERE.parent / "infra" / "main-health-dispatch" / "src" / "index.js"
AT = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)
SECRET = "test-worker-heartbeat-secret"
OTHER_SECRET = "another-worker-heartbeat-secret"
# A name the Worker does not read, for a code file built to name it.
OTHER = "GITHUB_RELEASE_TOKEN"


def load(name, filename):
    """A tool beside this file, loaded by path because its name is not an identifier."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dispatcher = load("check_dispatcher", "check-dispatcher.py")


def proof(issued, secret=SECRET):
    """A valid `v1.<seconds>.<hex>` proof for the checker's signed scope."""
    message = f"{dispatcher.PROOF_SCOPE}:{issued}"
    signature = hmac.new(
        secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"{dispatcher.PROOF_VERSION}.{issued}.{signature}"


def run(
    hours=0.25,
    worker=True,
    proof_token=None,
    issued=None,
    secret=SECRET,
    **fields,
):
    """One entry from the runs listing, started `hours` before the held clock."""
    created = AT - timedelta(hours=hours)
    body = {
        "created_at": created.strftime(dispatcher.STAMP),
        "run_started_at": created.strftime(dispatcher.STAMP),
        "event": dispatcher.EVENT,
        "head_branch": dispatcher.BRANCH,
    }
    if worker:
        if issued is None:
            issued = int(created.timestamp())
        if proof_token is None:
            proof_token = proof(issued, secret)
        body["display_title"] = f"{dispatcher.WORKER_TITLE} {proof_token}"
    else:
        body["display_title"] = "Main health"
    body.update(fields)
    return body


class VerdictTest(unittest.TestCase):
    """What each answer from the API means, with the clock held still."""

    def judge(self, answer, bound=3.0, secret=SECRET):
        """One verdict against a fake runs listing, read as `report` reads it."""
        if "workflow_runs" in answer:
            body = answer
        elif isinstance(answer, list):
            body = {"workflow_runs": answer}
        else:
            body = {"workflow_runs": [answer]}
        return dispatcher.verdict(dispatcher.runs_of(body), AT, bound, secret=secret)

    def test_signed_dispatches_inside_the_bound_are_on_time(self):
        fresh, line = self.judge([run(hours=0.1), run(hours=0.35)])
        self.assertIs(fresh, True)
        self.assertIn("6m ago", line)
        self.assertIn("inside the 3h bound", line)
        self.assertIn("signed with a valid Worker heartbeat", line)
        self.assertIn("timer is asking for runs again", line)

    def test_one_signed_worker_dispatch_inside_the_bound_is_a_clear(self):
        # The proof verifies the Worker's shared secret, so one dispatch inside the bound
        # already shows that the timer is asking for runs again.
        fresh, line = self.judge(run(hours=0.03))
        self.assertIs(fresh, True)
        self.assertIn("2m ago", line)
        self.assertIn("signed with a valid Worker heartbeat", line)

    def test_two_hand_dispatches_cannot_clear_a_stopped_worker(self):
        # Hand presses have no valid signature: two fresh presses cannot clear a Worker
        # that stopped four hours ago.
        fresh, line = self.judge(
            [run(hours=0.1, worker=False), run(hours=0.2, worker=False), run(hours=4.0)]
        )
        self.assertIs(fresh, False)
        self.assertIn("for 4.0h", line)
        self.assertIn("more than the 3h bound", line)

    def test_unverified_dispatches_before_the_first_proof_are_unknown(self):
        # An older Worker sends no proof, a hand press has none, and a mismatched secret
        # does not verify. Until a valid signed run exists, a recent unverified dispatch
        # leaves the timer unknown rather than reporting a stop that the merge itself could
        # cause.
        fresh, line = self.judge(
            [run(hours=0.05, worker=False), run(hours=0.2, worker=False)]
        )
        self.assertIsNone(fresh)
        self.assertIn("unverified dispatch", line)
        self.assertIn("older Worker, a hand dispatch", line)
        self.assertIn("does not report a stop", line)

    def test_unverified_dispatches_past_the_bound_still_report_a_stop(self):
        # A hand press cannot hide a stop once the Worker has a signed history, and with
        # no signed run at all an old unverified run still leaves the timer stopped.
        fresh, line = self.judge(
            [run(hours=4.0, worker=False), run(hours=5.0, worker=False)]
        )
        self.assertIs(fresh, False)
        self.assertIn("signed by main-health-dispatch", line)
        self.assertIn("hand dispatch leaves no valid signature", line)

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
        self.assertIn("signed with a valid Worker heartbeat", line)

    def test_a_run_without_a_display_title_is_not_the_worker(self):
        fresh, line = self.judge(
            [run(hours=4.0, display_title=None), run(hours=5.0, display_title="Main health")]
        )
        self.assertIs(fresh, False)
        self.assertIn("no workflow_dispatch run", line)

    def test_a_marker_without_a_proof_is_not_the_worker(self):
        fresh, line = self.judge(run(hours=0.05, display_title=dispatcher.WORKER_TITLE))
        self.assertIsNone(fresh)
        self.assertIn("unverified dispatch", line)

    def test_a_run_signed_with_another_secret_does_not_count(self):
        fresh, line = self.judge(run(hours=0.05, secret=OTHER_SECRET))
        self.assertIsNone(fresh)
        self.assertIn("signature does not verify", line)
        self.assertIn("wrong signature", line)
        self.assertNotIn(OTHER_SECRET, line)

    def test_a_tampered_proof_does_not_count(self):
        created = AT - timedelta(hours=0.05)
        issued = int(created.timestamp())
        fresh, line = self.judge(
            run(hours=0.05, proof_token=f"v1.{issued}.{'0' * 64}")
        )
        self.assertIsNone(fresh)
        self.assertIn("signature does not verify", line)
        self.assertIn("wrong signature", line)

    def test_an_old_proof_replayed_on_a_new_run_does_not_count(self):
        old_issued = int((AT - timedelta(hours=4.0)).timestamp())
        fresh, line = self.judge(
            run(hours=0.05, proof_token=proof(old_issued))
        )
        self.assertIsNone(fresh)
        self.assertIn("stale timestamp", line)
        self.assertNotIn("wrong signature", line)

    def test_a_missing_secret_verifies_nothing(self):
        fresh, line = self.judge(run(hours=0.05), secret="")
        self.assertIsNone(fresh)
        self.assertIn("unverified dispatch", line)
        self.assertIn("missing secret", line)

    def test_unverified_signed_attempts_inside_the_bound_stay_unknown(self):
        fresh, line = self.judge(
            [run(hours=0.05), run(hours=1.0)], secret=OTHER_SECRET
        )
        self.assertIsNone(fresh)
        self.assertIn("does not report a stop yet", line)
        self.assertIn("more than 3h old", line)
        self.assertIn("wrong signature", line)

    def test_unverified_signed_attempts_past_the_bound_report_a_stop(self):
        # A Worker that signs with the wrong secret, or a missing Actions secret, keeps
        # sending recent unverified dispatches. Once those signed attempts are older than
        # the bound, the unknown state ends and a stop is reported.
        fresh, line = self.judge(
            [run(hours=0.05), run(hours=4.0)], secret=OTHER_SECRET
        )
        self.assertIs(fresh, False)
        self.assertIn("oldest signed dispatch that does not verify", line)
        self.assertIn("more than the 3h bound", line)
        self.assertIn("does not match", line)
        self.assertIn("secret is missing", line)
        self.assertIn("wrong signature", line)
        self.assertIn("npx wrangler secret put WORKER_HEARTBEAT_SECRET", line)

    def test_the_unverified_bound_moves_with_the_flag(self):
        runs = [run(hours=0.05), run(hours=4.0)]
        self.assertIsNone(self.judge(runs, bound=6.0, secret=OTHER_SECRET)[0])
        self.assertIs(self.judge(runs, bound=3.0, secret=OTHER_SECRET)[0], False)

    def test_a_missing_secret_reports_a_stop_after_the_bound(self):
        fresh, line = self.judge(
            [run(hours=0.05), run(hours=4.0)], secret=""
        )
        self.assertIs(fresh, False)
        self.assertIn("secret is missing", line)
        self.assertIn("missing secret", line)
        self.assertIn("WORKER_HEARTBEAT_SECRET", line)

    def test_unsigned_marker_runs_do_not_start_the_unverified_bound(self):
        # An older Worker sends the marker without a proof token. Its history must not
        # report a stop during the deploy window before a signed Worker dispatch appears.
        fresh, line = self.judge(
            [
                run(hours=4.0, display_title=dispatcher.WORKER_TITLE),
                run(hours=0.05, display_title=dispatcher.WORKER_TITLE),
            ]
        )
        self.assertIsNone(fresh)
        self.assertIn("unverified dispatch", line)

    def test_the_signed_time_must_sit_inside_the_skew_window(self):
        inside = AT - timedelta(hours=0.2)
        issued = int(inside.timestamp()) + dispatcher.PROOF_SKEW_SECONDS
        self.assertIs(self.judge(run(hours=0.2, issued=issued))[0], True)
        too_far = issued + 1
        self.assertIsNone(self.judge(run(hours=0.2, issued=too_far))[0])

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


@unittest.skipUnless(shutil.which("node"), "the Worker signer runs in Node.js")
class WorkerSignerTest(unittest.TestCase):
    """The Worker's JavaScript signer and this Python checker agree on one real proof."""

    def worker_inputs(self, secret=SECRET):
        """Run the Worker's `scheduled` with a fake fetch and return its dispatch inputs."""
        with tempfile.TemporaryDirectory() as folder:
            worker = Path(folder) / "index.mjs"
            worker.write_text(WORKER_CODE.read_text(encoding="utf-8"), encoding="utf-8")
            script = (
                'import { webcrypto } from "node:crypto";\n'
                "if (!globalThis.crypto || !globalThis.crypto.subtle) {\n"
                "  globalThis.crypto = webcrypto;\n"
                "}\n"
                "const worker = (await import(__WORKER__)).default;\n"
                "let captured = null;\n"
                "globalThis.fetch = async (url, options) => {\n"
                "  captured = JSON.parse(options.body);\n"
                "  return { status: 204 };\n"
                "};\n"
                "const log = console.log;\n"
                "console.log = () => {};\n"
                "await worker.scheduled({ scheduledTime: 0 }, {\n"
                '  GITHUB_DISPATCH_TOKEN: "test-token",\n'
                "  WORKER_HEARTBEAT_SECRET: __HEARTBEAT__,\n"
                "});\n"
                "console.log = log;\n"
                "process.stdout.write(JSON.stringify(captured.inputs));\n"
            )
            script = script.replace(
                "__WORKER__", json.dumps(worker.as_uri())
            ).replace("__HEARTBEAT__", json.dumps(secret))
            node = shutil.which("node")
            completed = subprocess.run(
                [node, "--input-type=module", "--eval", script],
                cwd=str(HERE.parent),
                capture_output=True,
                encoding="utf-8",
                text=True,
                timeout=60,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_the_python_checker_verifies_the_workers_signature(self):
        inputs = self.worker_inputs()
        self.assertEqual(inputs.get("dispatched_by"), "main-health-dispatch")
        worker_proof = inputs.get("worker_proof")
        parts = worker_proof.split(".") if isinstance(worker_proof, str) else []
        self.assertEqual(len(parts), 3, worker_proof)
        self.assertEqual(parts[0], dispatcher.PROOF_VERSION)
        self.assertTrue(parts[1].isdigit())
        self.assertEqual(len(parts[2]), 64)
        created = datetime.fromtimestamp(int(parts[1]), tz=timezone.utc)
        entry = run(worker=False, hours=0)
        entry["created_at"] = created.strftime(dispatcher.STAMP)
        entry["run_started_at"] = created.strftime(dispatcher.STAMP)
        entry["display_title"] = f"{dispatcher.WORKER_TITLE} {worker_proof}"
        self.assertTrue(dispatcher.valid_proof(entry, SECRET))
        fresh, line = dispatcher.verdict(
            [entry], created + timedelta(minutes=1), 3.0, secret=SECRET
        )
        self.assertIs(fresh, True)
        self.assertIn("signed with a valid Worker heartbeat", line)
        self.assertFalse(dispatcher.valid_proof(entry, OTHER_SECRET))
        last = "0" if worker_proof[-1] != "0" else "1"
        entry["display_title"] = f"{dispatcher.WORKER_TITLE} {worker_proof[:-1]}{last}"
        self.assertFalse(dispatcher.valid_proof(entry, SECRET))


class ReportTest(unittest.TestCase):
    """What the step prints, which the issue step reads."""

    def report(self, body=None, error=None, arguments=None, secret=SECRET):
        """Run the report against a fake read, and return its lines."""

        def reader(repo, token):
            return body, error

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            # An environment without a step summary cannot be written to, and the report
            # says only that: `summary` is held to that in its own case below.
            held = os.environ.pop(dispatcher.STEP_SUMMARY, None)
            try:
                code = dispatcher.main(
                    arguments or [], reader=reader, now=AT, secret=secret
                )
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
        self.assertNotIn("::warning", text)
        self.assertNotIn(SECRET, text)
        self.assertTrue(text.rstrip().endswith("state: complete"))

    def test_one_signed_dispatch_is_a_clear(self):
        code, text = self.report(body={"workflow_runs": [run(hours=0.03)]})
        self.assertEqual(code, 0)
        self.assertIn("ok: ", text)
        self.assertNotIn("stalled: ", text)
        self.assertTrue(text.rstrip().endswith("state: complete"))

    def test_a_missing_heartbeat_secret_is_unknown_when_recent(self):
        code, text = self.report(
            body={"workflow_runs": [run(hours=0.03)]}, secret=""
        )
        self.assertEqual(code, 0)
        self.assertIn("::warning::WORKER_HEARTBEAT_SECRET is not set", text)
        self.assertIn("unknown: ", text)
        self.assertNotIn("ok: ", text)
        self.assertNotIn("stalled: ", text)
        self.assertTrue(text.rstrip().endswith("state: incomplete"))

    def test_a_missing_heartbeat_secret_files_a_stop_after_the_bound(self):
        code, text = self.report(
            body={"workflow_runs": [run(hours=0.05), run(hours=4.0)]}, secret=""
        )
        self.assertEqual(code, 0)
        self.assertIn("::warning::WORKER_HEARTBEAT_SECRET is not set", text)
        self.assertIn("\nstalled: ", "\n" + text)
        self.assertIn("secret is missing", text)
        self.assertIn("missing secret", text)
        self.assertNotIn(SECRET, text)
        self.assertTrue(text.rstrip().endswith("state: complete"))

    def test_each_failed_proof_cause_reaches_the_log_and_summary(self):
        stale_issued = int((AT - timedelta(hours=4.0)).timestamp())
        old_issued = int((AT - timedelta(hours=2.0)).timestamp())
        cases = (
            (
                "recent stale",
                "stale timestamp",
                {"workflow_runs": [run(hours=0.05, proof_token=proof(stale_issued))]},
                SECRET,
            ),
            (
                "old stale",
                "stale timestamp",
                {"workflow_runs": [run(hours=4.0, issued=old_issued)]},
                SECRET,
            ),
            (
                "recent wrong",
                "wrong signature",
                {"workflow_runs": [run(hours=0.05, secret=OTHER_SECRET)]},
                SECRET,
            ),
            (
                "old wrong",
                "wrong signature",
                {"workflow_runs": [run(hours=4.0, secret=OTHER_SECRET)]},
                SECRET,
            ),
            (
                "recent missing",
                "missing secret",
                {"workflow_runs": [run(hours=0.05)]},
                "",
            ),
            (
                "old missing",
                "missing secret",
                {"workflow_runs": [run(hours=4.0)]},
                "",
            ),
        )
        for label, cause, body, secret in cases:
            with self.subTest(label=label):
                folder = tempfile.TemporaryDirectory()
                self.addCleanup(folder.cleanup)
                path = Path(folder.name) / "summary.md"
                held = os.environ.get(dispatcher.STEP_SUMMARY)
                os.environ[dispatcher.STEP_SUMMARY] = str(path)
                out = io.StringIO()
                try:
                    with contextlib.redirect_stdout(out):
                        dispatcher.main(
                            [],
                            reader=lambda repo, token, body=body: (body, None),
                            now=AT,
                            secret=secret,
                        )
                finally:
                    if held is None:
                        os.environ.pop(dispatcher.STEP_SUMMARY, None)
                    else:
                        os.environ[dispatcher.STEP_SUMMARY] = held
                text = out.getvalue()
                summary = path.read_text(encoding="utf-8")
                self.assertIn(cause, text)
                self.assertIn(cause, summary)
                for value in (SECRET, OTHER_SECRET):
                    self.assertNotIn(value, text)
                    self.assertNotIn(value, summary)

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
            dispatcher.main(
                ["--repo", "someone/else"], reader=reader, now=AT, secret=SECRET
            )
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

    def test_the_tool_holds_no_copy_of_the_token_name(self):
        # The source is read as text: a name written into this tool again is the drift.
        source = (HERE / "check-dispatcher.py").read_text(encoding="utf-8")
        self.assertNotIn("GITHUB_DISPATCH_TOKEN", source)

    def test_the_stalled_line_names_the_secret_the_worker_reads(self):
        name = dispatcher.binding_name()
        self.assertIsNotNone(name, dispatcher.CODE_NAME)
        _, line = dispatcher.verdict([run(hours=4.0)], AT, 3.0, secret=SECRET)
        self.assertIn(f"npx wrangler secret put {name}", line)

    def test_a_code_that_reads_another_name_moves_the_stalled_line(self):
        code = self.code(f"const token = env.{OTHER};\n")
        name = dispatcher.binding_name(code)
        self.assertEqual(name, OTHER)
        _, line = dispatcher.verdict(
            [run(hours=4.0)], AT, 3.0, binding=name, secret=SECRET
        )
        self.assertIn(f"npx wrangler secret put {OTHER}", line)
        self.assertNotIn("GITHUB_DISPATCH_TOKEN", line)

    def test_a_code_that_names_no_binding_gives_the_stalled_line_no_name(self):
        self.assertIsNone(dispatcher.binding_name(self.code("export default {};\n")))
        _, line = dispatcher.verdict(
            [run(hours=4.0)], AT, 3.0, binding=None, secret=SECRET
        )
        self.assertIn(dispatcher.CODE_NAME, line)
        self.assertNotIn("secret put None", line)

    def test_a_binding_in_code_that_cannot_be_read_is_no_name(self):
        self.assertIsNone(dispatcher.binding_name(HERE / "no-such-worker.js"))


if __name__ == "__main__":
    unittest.main()
