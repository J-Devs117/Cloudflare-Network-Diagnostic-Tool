#!/usr/bin/env python3
"""Test the ruleset audit's rules offline, with the shapes the API returns.

The live read is exercised by `.github/workflows/ruleset-audit.yml`; this file pins what
that run would mean, so a rule cannot stop firing (and a sound ruleset cannot start
failing) without a `Validate` run saying so:

- the shipped shape — every check `main` pins, the seven from `REQUIRED_CONTEXTS` and the
  pin review named by `REVIEW_CHECK`, plus the Copilot review rule the same ruleset
  carries — passes, whatever order the API lists the contexts in;
- a context the ruleset drops fails, naming it, because that check stops blocking merges;
- a required context the ruleset does not pin to app `15368` fails, naming the context
  and the id it needs, because a run any app posts under that name would satisfy it; one
  pinned to another app fails too, and a context pinned once and listed twice passes,
  since the pinned entry is what blocks the merge;
- a ruleset without a `pull_request` rule fails, because that absence reopens direct
  pushes, where the pin review and the required checks never run; a rule that is present
  passes whatever its approval settings, since those only add gates;
- a ruleset with no `required_status_checks` rule, and one whose `enforcement` is not
  `active`, each fail while keeping their own message;
- a ruleset retargeted to tags fails, and so does one with no `target` at all, because
  `~ALL` still covers the default branch: every other rule in this file passes while the
  checks enforce on tags and a merge into `main` is blocked by nothing;
- a `bypass_actors` entry fails, naming the actor, and so does a `ref_name` condition that
  has moved off the default branch or excludes it; a wider glob, the explicit
  `refs/heads/main` and `~DEFAULT_BRANCH` itself still pass, so the rule is about coverage
  and not about one spelling, and a missing condition fails because nothing else confirms
  the ruleset applies to `main`;
- the required list really comes from `Tools/check-workflows.py`, so the comparison cannot
  drift onto a copy of the names;
- a refused read names `Administration: read` and `RULESET_TOKEN`, because a workflow's
  `permissions:` cannot grant the permission a private repository would need, while a
  quota-exhausted 403 (flagged by `x-ratelimit-remaining: 0`, `retry-after` or a body
  that says "rate limit") is reported as the quota and never mentions the permission —
  the two share a status but not a fix;
- a transient read failure is retried and a refusal is not: HTTP 500, 502, 503 or 504,
  408, 425, 429 or the shedding 400 is asked again, a 401, 403 or 404 is reported at once,
  the pause doubles, the attempts are bounded and the last failure keeps its code, while
  a body that does not parse is read once because asking again returns the same bytes,
  and an HTTPS-to-HTTP redirect is refused before it is followed.

    python3 Tools/test_check_ruleset.py

Stdlib only, and no network: every case feeds `compare()` a mapping, and the retry cases
fake `urlopen` the way the other audits' self-tests do.
"""

import contextlib
import copy
import importlib.util
import io
import json
import pathlib
import time
import unittest
import urllib.error
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_ruleset = load("check_ruleset", "check-ruleset.py")
check_workflows = load("check_workflows", "check-workflows.py")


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


def http_error(code, body=b'{"message": "error"}', headers=None):
    return urllib.error.HTTPError(
        "https://api.github.com/", code, "error", headers or {}, io.BytesIO(body)
    )


def connection_error(reason="connection refused"):
    return urllib.error.URLError(OSError(reason))


def ruleset(
    contexts=None,
    enforcement="active",
    rule=True,
    pull_request=True,
    extra_rules=(),
    bypass_actors=(),
    target="branch",
    conditions={"ref_name": {"exclude": [], "include": ["~DEFAULT_BRANCH"]}},  # noqa: B006 - copied below
    app_id=check_ruleset.REQUIRED_APP_ID,
):
    """A ruleset shaped like the API's, defaulting to a sound one."""
    if contexts is None:
        contexts = check_ruleset.expected_contexts()
    rules = [
        {"type": "copilot_code_review", "parameters": {"review_on_push": False}},
    ]
    if pull_request:
        rules.append(
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 0,
                    "dismiss_stale_reviews_on_push": False,
                    "require_code_owner_review": False,
                    "require_last_push_approval": False,
                    "required_review_thread_resolution": False,
                    "require_extra_approval_for_unattributed_changes": False,
                    "allowed_merge_methods": ["merge", "squash", "rebase"],
                },
            }
        )
    if rule:
        rules.append(
            {
                "type": "required_status_checks",
                "parameters": {
                    "do_not_enforce_on_create": False,
                    "strict_required_status_checks_policy": False,
                    "required_status_checks": [
                        {"context": context, "integration_id": app_id}
                        if app_id is not None
                        else {"context": context}
                        for context in contexts
                    ],
                },
            }
        )
    rules.extend(extra_rules)
    data = {"id": 27486599, "enforcement": enforcement, "rules": rules}
    if target is not None:
        data["target"] = target
    data["bypass_actors"] = list(bypass_actors)
    if conditions is not None:
        data["conditions"] = copy.deepcopy(conditions)  # not the shared default
    return data


class Retries(unittest.TestCase):
    """A read that fails once is asked again; one that is refused is believed."""

    def setUp(self):
        self.calls = 0
        self.slept = []

    def then(self, errors, value=b"{}"):
        """An action that raises each of `errors` in turn, then returns `value`."""
        queue = list(errors)

        def action():
            self.calls += 1
            if queue:
                raise queue.pop(0)
            return value

        return action

    def run_retries(self, action, **kwargs):
        return check_ruleset.with_retries(action, sleep=self.slept.append, **kwargs)

    def test_every_retry_status_is_retried(self):
        for code in sorted(check_ruleset.RETRY_STATUSES):
            with self.subTest(code=code):
                self.calls = 0
                self.slept.clear()
                self.assertEqual(
                    self.run_retries(self.then([http_error(code)])), b"{}"
                )
                self.assertEqual(self.calls, 2, code)
                self.assertEqual(self.slept, [check_ruleset.RETRY_DELAY], code)

    def test_a_refusal_is_not_retried(self):
        for code in (401, 403, 404):
            with self.subTest(code=code):
                self.calls = 0
                self.slept.clear()
                with self.assertRaises(urllib.error.HTTPError):
                    self.run_retries(self.then([http_error(code)]))
                self.assertEqual(self.calls, 1)
                self.assertEqual(self.slept, [])

    def test_a_connection_that_does_not_open_is_retried(self):
        self.assertEqual(self.run_retries(self.then([connection_error()])), b"{}")
        self.assertEqual(self.calls, 2)

    def test_a_timeout_is_retried(self):
        self.assertEqual(self.run_retries(self.then([TimeoutError("slow")])), b"{}")
        self.assertEqual(self.calls, 2)

    def test_attempts_are_bounded_and_the_pause_doubles(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_retries(self.then([http_error(502)] * check_ruleset.ATTEMPTS))
        self.assertEqual(self.calls, check_ruleset.ATTEMPTS)
        self.assertEqual(
            self.slept,
            [check_ruleset.RETRY_DELAY * 2**n for n in range(check_ruleset.ATTEMPTS - 1)],
        )

    def test_the_pauses_outlast_the_shedding_window_that_failed_lint(self):
        """The 400 that turned `lint` red came back on every attempt of six seconds."""
        pauses = [
            check_ruleset.RETRY_DELAY * 2**n for n in range(check_ruleset.ATTEMPTS - 1)
        ]
        self.assertGreaterEqual(sum(pauses), 60, pauses)
        self.assertLessEqual(sum(pauses), 120, pauses)

    def test_the_last_failure_is_raised_unchanged(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.run_retries(self.then([http_error(503)] * check_ruleset.ATTEMPTS))
        self.assertEqual(caught.exception.code, 503)

    def test_one_attempt_means_one_call(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_retries(self.then([http_error(503)]), attempts=1)
        self.assertEqual(self.calls, 1)


class ReadRuleset(unittest.TestCase):
    """The read goes through the retry, and a body that does not parse is not asked again."""

    def setUp(self):
        self.asked = []
        self.slept = []
        self.handlers = []
        self.addCleanup(mock.patch.stopall)

    def patched(self, *answers):
        """Point the opener at `answers` in turn and record every URL asked for."""
        queue = list(answers)
        opener = mock.Mock()

        def open_request(request, timeout=None):
            self.asked.append(request.full_url)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def build_opener(*handlers):
            self.handlers.extend(handlers)
            return opener

        opener.open.side_effect = open_request
        mock.patch.object(
            check_ruleset.urllib.request, "build_opener", build_opener
        ).start()
        mock.patch.object(check_ruleset.time, "sleep", self.slept.append).start()

    def handler(self):
        self.patched(Answer(b"{}"))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertEqual((data, problem), ({}, None))
        self.assertEqual(len(self.handlers), 1)
        return self.handlers[0]

    def test_an_https_to_http_redirect_is_refused(self):
        handler = self.handler()
        request = check_ruleset.urllib.request.Request("https://api.github.com/x")
        with self.assertRaisesRegex(LookupError, "refused redirect to non-HTTPS"):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://api.github.com/x"
            )

    def test_an_https_redirect_is_followed(self):
        handler = self.handler()
        request = check_ruleset.urllib.request.Request("https://api.github.com/x")
        redirect = handler.redirect_request(
            request, None, 302, "Found", {}, "https://api.github.com/y"
        )
        self.assertEqual(redirect.full_url, "https://api.github.com/y")

    def test_a_refused_redirect_is_reported(self):
        self.patched(LookupError("refused redirect to non-HTTPS URL http://example.test"))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(data)
        self.assertIn("refused redirect to non-HTTPS URL", problem)
        self.assertEqual(len(self.asked), 1)

    def test_a_transient_failure_then_the_ruleset_is_read(self):
        self.patched(
            http_error(502), Answer(json.dumps({"id": 27486599}).encode())
        )
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(problem)
        self.assertEqual(data["id"], 27486599)
        self.assertEqual(len(self.asked), 2)
        self.assertEqual(self.slept, [check_ruleset.RETRY_DELAY])

    def test_a_refused_read_is_reported_at_once(self):
        self.patched(http_error(404, b'{"message": "Not Found"}'))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(data)
        self.assertIn("HTTP 404", problem)
        self.assertIn("RULESET_TOKEN", problem)
        self.assertEqual(len(self.asked), 1)

    def test_a_status_that_never_clears_is_reported_by_its_code(self):
        self.patched(*[http_error(503) for _ in range(check_ruleset.ATTEMPTS)])
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(data)
        self.assertIn("HTTP 503", problem)
        self.assertEqual(len(self.asked), check_ruleset.ATTEMPTS)

    def test_a_body_that_does_not_parse_is_not_retried(self):
        self.patched(Answer(b"not json"))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(data)
        self.assertIn("could not read", problem)
        self.assertEqual(len(self.asked), 1)

    def test_a_rate_limited_403_is_not_reported_as_a_permission_problem(self):
        self.patched(http_error(403, b'{"message": "API rate limit exceeded"}'))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(data)
        self.assertIn("rate-limited", problem)
        self.assertIn("nothing is known about the checks it requires", problem)
        self.assertIn("not a permissions problem", problem)
        self.assertNotIn("Administration: read", problem)
        self.assertEqual(len(self.asked), 1)

    def test_the_quota_headers_identify_a_rate_limit_without_a_body(self):
        # A 403 whose body says nothing useful is still the quota when the headers say so.
        reset = 1764800000
        headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(reset)}
        self.patched(http_error(403, b"", headers=headers))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        moment = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(reset))
        self.assertIn(f"the quota resets at {moment}", problem)
        self.assertNotIn("Administration: read", problem)

    def test_a_secondary_limit_is_reported_with_its_wait(self):
        body = b'{"message": "You have exceeded a secondary rate limit"}'
        self.patched(http_error(403, body, headers={"retry-after": "60"}))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIn("rate-limited", problem)
        self.assertIn("60-second wait", problem)

    def test_a_permission_403_still_blames_the_token(self):
        body = b'{"message": "Resource not accessible by integration"}'
        self.patched(http_error(403, body))
        data, problem = check_ruleset.read_ruleset("owner/name", 27486599)
        self.assertIsNone(data)
        self.assertIn("Administration: read", problem)
        self.assertNotIn("rate-limited", problem)


class Compare(unittest.TestCase):
    def setUp(self):
        self.required = check_ruleset.expected_contexts()

    def test_the_shipped_ruleset_passes(self):
        self.assertEqual(check_ruleset.compare(ruleset(), self.required), [])

    def test_the_order_of_the_contexts_does_not_matter(self):
        reversed_rules = ruleset(list(reversed(self.required)))
        self.assertEqual(check_ruleset.compare(reversed_rules, self.required), [])

    def test_a_duplicate_context_is_not_two_failures(self):
        contexts = [*self.required, self.required[0]]
        self.assertEqual(check_ruleset.compare(ruleset(contexts), self.required), [])

    def test_every_required_context_is_pinned_to_the_actions_app(self):
        self.assertEqual(15368, check_ruleset.REQUIRED_APP_ID)
        entries = check_ruleset.entries_in(ruleset())
        self.assertEqual(len(self.required), len(entries))
        for entry in entries:
            self.assertEqual(check_ruleset.REQUIRED_APP_ID, entry["integration_id"])

    def test_an_unpinned_context_fails(self):
        problems = check_ruleset.compare(ruleset(app_id=None), self.required)
        self.assertEqual(len(self.required), len(problems), problems)
        for problem in problems:
            self.assertIn("from any app", problem)
            self.assertIn(
                f"set integration_id to {check_ruleset.REQUIRED_APP_ID}", problem
            )

    def test_one_unpinned_context_fails_alone(self):
        data = ruleset()
        for entry in check_ruleset.entries_in(data):
            if entry["context"] == "Lint workflows and shell":
                del entry["integration_id"]
        problems = check_ruleset.compare(data, self.required)
        self.assertEqual(1, len(problems), problems)
        self.assertIn("'Lint workflows and shell'", problems[0])
        self.assertIn("from any app", problems[0])
        self.assertIn("stand in for the app's own", problems[0])

    def test_a_context_pinned_to_another_app_fails(self):
        problems = check_ruleset.compare(ruleset(app_id=12345), self.required)
        self.assertEqual(len(self.required), len(problems), problems)
        self.assertIn("from app 12345, not from app 15368", problems[0])

    def test_a_context_listed_twice_with_one_pin_passes(self):
        data = ruleset()
        pinned = check_ruleset.entries_in(data)[0]
        check_ruleset.entries_in(data).append({"context": pinned["context"]})
        self.assertEqual(check_ruleset.compare(data, self.required), [])

    def test_the_pin_review_is_expected_too(self):
        # The ruleset requires it, and nothing in `ci.yml` reports it, so a comparison
        # built from `REQUIRED_CONTEXTS` alone would call the live ruleset wrong.
        self.assertIn(check_workflows.REVIEW_CHECK, self.required)

    def test_a_dropped_context_fails(self):
        dropped = "Lint workflows and shell"
        contexts = [context for context in self.required if context != dropped]
        problems = check_ruleset.compare(ruleset(contexts), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(f"does not require '{dropped}'", problems[0])

    def test_an_extra_context_fails(self):
        added = "Validate (Node 22, Python 3.13)"
        problems = check_ruleset.compare(
            ruleset([*self.required, added]), self.required
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            f"requires '{added}', which no workflow here is held to report", problems[0]
        )

    def test_a_ruleset_without_the_pull_request_rule_fails(self):
        problems = check_ruleset.compare(ruleset(pull_request=False), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no pull_request rule", problems[0])
        self.assertIn("never becomes a pull request", problems[0])

    def test_a_tightened_pull_request_rule_still_passes(self):
        # Approvals and review settings are policy, not the push gate: raising one must
        # not fail the audit the way dropping the rule does.
        tightened = [
            {
                "type": "pull_request",
                "parameters": {
                    "required_approving_review_count": 2,
                    "dismiss_stale_reviews_on_push": True,
                    "require_code_owner_review": True,
                    "require_last_push_approval": True,
                    "required_review_thread_resolution": True,
                },
            }
        ]
        data = ruleset(pull_request=False, extra_rules=tightened)
        self.assertEqual(check_ruleset.compare(data, self.required), [])

    def test_a_ruleset_without_the_rule_fails(self):
        problems = check_ruleset.compare(ruleset(rule=False), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no required_status_checks rule", problems[0])

    def test_an_unenforced_ruleset_fails(self):
        problems = check_ruleset.compare(ruleset(enforcement="evaluate"), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'evaluate', not 'active'", problems[0])

    def test_the_shipped_ruleset_targets_branches(self):
        self.assertEqual(ruleset()["target"], "branch")
        self.assertEqual(check_ruleset.compare(ruleset(), self.required), [])

    def test_a_ruleset_retargeted_to_tags_fails(self):
        problems = check_ruleset.compare(ruleset(target="tag"), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("targets 'tag', not 'branch'", problems[0])
        self.assertIn("block no merge into it", problems[0])

    def test_a_ruleset_without_a_target_fails(self):
        problems = check_ruleset.compare(ruleset(target=None), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("targets None, not 'branch'", problems[0])

    def test_a_bypass_actor_fails(self):
        actor = {
            "actor_id": 5,
            "actor_type": "RepositoryRole",
            "bypass_mode": "always",
        }
        problems = check_ruleset.compare(ruleset(bypass_actors=[actor]), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("lets RepositoryRole 5 bypass it", problems[0])
        self.assertIn("bypass_actors must be empty", problems[0])

    def test_a_narrowed_condition_fails(self):
        narrowed = {"ref_name": {"exclude": [], "include": ["refs/heads/release/*"]}}
        problems = check_ruleset.compare(ruleset(conditions=narrowed), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer covers the default branch", problems[0])

    def test_a_missing_condition_fails(self):
        problems = check_ruleset.compare(ruleset(conditions=None), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no ref_name condition", problems[0])

    def test_an_excluded_default_branch_fails(self):
        excluding = {
            "ref_name": {
                "exclude": ["refs/heads/main"],
                "include": ["~DEFAULT_BRANCH"],
            }
        }
        problems = check_ruleset.compare(ruleset(conditions=excluding), self.required)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("excludes the default branch", problems[0])

    def test_a_wider_glob_still_passes(self):
        wider = {"ref_name": {"exclude": [], "include": ["refs/heads/*"]}}
        self.assertEqual(check_ruleset.compare(ruleset(conditions=wider), self.required), [])

    def test_the_explicit_default_branch_ref_still_passes(self):
        explicit = {"ref_name": {"exclude": [], "include": ["refs/heads/main"]}}
        self.assertEqual(
            check_ruleset.compare(ruleset(conditions=explicit), self.required), []
        )

    def test_the_copilot_rule_is_left_alone(self):
        extra = [{"type": "creation"}]
        self.assertEqual(check_ruleset.compare(ruleset(extra_rules=extra), self.required), [])

    def test_the_expected_contexts_are_read_from_the_workflow_rules(self):
        self.assertEqual(
            check_ruleset.expected_contexts(),
            (*check_workflows.REQUIRED_CONTEXTS, check_workflows.REVIEW_CHECK),
        )

    def test_a_refused_read_names_the_permission_it_needs(self):
        message = check_ruleset.refused(404, '{"message": "Not Found"}')
        self.assertIn("Administration: read", message)
        self.assertIn("RULESET_TOKEN", message)
        self.assertIn("HTTP 404", message)

    def test_a_plain_http_error_keeps_its_detail(self):
        message = check_ruleset.refused(500, "boom")
        self.assertIn("HTTP 500", message)
        self.assertIn("boom", message)

    def test_no_repository_fails_before_reading_anything(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), contextlib.redirect_stdout(output):
            code = check_ruleset.main(["--repo", ""])
        self.assertEqual(code, 1)
        self.assertIn("GITHUB_REPOSITORY", output.getvalue())


if __name__ == "__main__":
    unittest.main()
