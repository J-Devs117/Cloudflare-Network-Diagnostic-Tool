#!/usr/bin/env python3
"""Self-test for the rules in Tools/check-pins.py, offline and both ways.

Every rule the audit applies is pinned here against fake registries, so a later change
that stops a wrong pin failing, or starts failing a sound one, fails this test instead
of only showing up on the next real audit: a matching tag passes while a pin whose tag
resolves elsewhere fails, an annotated tag is dereferenced before the comparison, a pin
without a release comment fails while a local workflow is skipped, and an image digest
passes only when the registry serves it. A skipped pin is printed with its file, line and
reason, and the count in the summary is tied to those lines, so a skip cannot go back to
being only a number. Transient failures are retried and permanent ones are not, pinned
the same way: a 503, 429 or the bare 400 Docker Hub sheds load with is asked again, a
404 or a body that does not parse is not, the attempts and their doubling pause are
bounded, and both live lookups — the GitHub API and the registry — are shown to go
through those retries, so a flaky registry cannot file an issue about a pin that was
fine. The pair rule is pinned too: two subpaths of one repository on one commit pass and
are printed, two commits fail and name both pins with their file and line, a third
subpath joins the rule, and the whole run exits 1 with the pair counted while each pin's
own release comment resolves. A 403 is not retried but is read: a quota-exhausted one — `x-ratelimit-remaining:
0`, `retry-after`, or a body that says "rate limit" — is reported as a rate limit that
judged nothing, so the `FAIL` line cannot read as a stale pin, while a permission 403
keeps the plain status. `Validate` runs this as `Self-test the pin
check`; the live audit needs network access and is not part of CI.

    python3 Tools/test_check_pins.py

Stdlib only.
"""

import contextlib
import importlib.util
import io
import json
import pathlib
import re
import tempfile
import time
import unittest
import urllib.error
from unittest import mock

TOOL = pathlib.Path(__file__).resolve().parent / "check-pins.py"
SPEC = importlib.util.spec_from_file_location("check_pins", TOOL)
check_pins = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_pins)

PINNED = "a" * 40
OTHER = "b" * 40
DIGEST = "c" * 64


def pin(target, comment="", where="probe.yml:1"):
    return check_pins.Pin(target=target, comment=comment, where=where)


def tags(mapping):
    def resolve(action, tag):
        key = (action, tag)
        if key not in mapping:
            raise LookupError(f"no tag {tag} in {check_pins.repo_of(action)}")
        return mapping[key]

    return resolve


def images(mapping):
    def resolve(image, reference):
        key = (image, reference)
        if key not in mapping:
            raise LookupError("registry returned HTTP 404")
        return mapping[key]

    return resolve


class Parsing(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = pathlib.Path(self.temporary.name)
        (self.directory / "probe.yml").write_text(
            "\n".join(
                [
                    "jobs:",
                    "  probe:",
                    "    steps:",
                    f"      - uses: actions/checkout@{PINNED} # v4.4.0",
                    "      #   uses: actions/setup-example@v1",
                    f"      - uses: docker://rhysd/actionlint@sha256:{DIGEST}",
                    "      - uses: ./.github/workflows/ci.yml",
                    "      - uses: actions/setup-node@"
                    f"{OTHER}   #   v4.4.0  ",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

    def test_finds_every_pin_and_skips_commented_out_uses(self):
        pins = check_pins.pins_from_workflows(self.directory)
        self.assertEqual(
            [p.target for p in pins],
            [
                f"actions/checkout@{PINNED}",
                f"docker://rhysd/actionlint@sha256:{DIGEST}",
                "./.github/workflows/ci.yml",
                f"actions/setup-node@{OTHER}",
            ],
        )

    def test_comments_and_locations_are_recorded(self):
        pins = check_pins.pins_from_workflows(self.directory)
        self.assertEqual(pins[0].comment, "v4.4.0")
        self.assertEqual(pins[0].where, "probe.yml:4")
        self.assertEqual(pins[1].comment, "")
        self.assertEqual(pins[3].comment, "v4.4.0")


class YamlExtensions(unittest.TestCase):
    """Both workflow spellings are read, and a `.yaml` pin reaches a verdict."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = pathlib.Path(self.temporary.name)

    def write(self, name, sha=PINNED):
        (self.directory / name).write_text(
            "\n".join(
                [
                    "jobs:",
                    "  probe:",
                    "    steps:",
                    f"      - uses: actions/checkout@{sha} # v4.4.0",
                ]
            )
            + "\n",
            encoding="utf-8",
        )

    def test_a_mismatched_pin_in_a_yaml_workflow_fails(self):
        self.write("probe.yaml", sha=OTHER)
        pins = check_pins.pins_from_workflows(self.directory)
        self.assertEqual([p.where for p in pins], ["probe.yaml:4"])
        ok, message = check_pins.check_pin(
            pins[0], tags({("actions/checkout", "v4.4.0"): PINNED}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("v4.4.0", message)
        self.assertIn(OTHER, message)
        self.assertIn(PINNED, message)

    def test_both_spellings_are_audited(self):
        self.write("one.yml")
        self.write("two.yaml")
        self.assertEqual(
            [p.where for p in check_pins.pins_from_workflows(self.directory)],
            ["one.yml:4", "two.yaml:4"],
        )


class RepoOf(unittest.TestCase):
    def test_subpath_is_not_part_of_the_repository(self):
        self.assertEqual(check_pins.repo_of("github/codeql-action/init"), "github/codeql-action")
        self.assertEqual(check_pins.repo_of("github/codeql-action/analyze"), "github/codeql-action")
        self.assertEqual(check_pins.repo_of("actions/checkout"), "actions/checkout")


class AnchoredPins(unittest.TestCase):
    """An anchored pin is audited once; the aliases that point at it are skipped."""

    def workflow(self, *lines):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = pathlib.Path(temporary.name)
        (directory / "probe.yml").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return check_pins.pins_from_workflows(directory)

    def test_an_anchored_pin_is_read_once(self):
        pins = self.workflow(
            "jobs:",
            "  probe:",
            "    steps:",
            f"      - uses: &checkout actions/checkout@{PINNED} # v4.4.0",
            "        with:",
            "          fetch-depth: 0",
            "      - uses: *checkout",
            "      - uses: *checkout",
        )
        self.assertEqual([p.target for p in pins], [f"actions/checkout@{PINNED}"])
        self.assertEqual(pins[0].comment, "v4.4.0")
        self.assertEqual(pins[0].where, "probe.yml:4")

    def test_an_alias_on_its_own_is_not_a_pin(self):
        pins = self.workflow(
            "jobs:",
            "  probe:",
            "    steps:",
            "      - uses: *checkout",
            f"      - uses: actions/setup-node@{OTHER} # v4.4.0",
        )
        self.assertEqual([p.target for p in pins], [f"actions/setup-node@{OTHER}"])


class TagResolution(unittest.TestCase):
    def test_lightweight_tag_is_its_own_commit(self):
        ref = {"object": {"type": "commit", "sha": PINNED}}
        self.assertEqual(check_pins.commit_of_ref(ref, lambda sha: {}), PINNED)

    def test_annotated_tag_is_dereferenced(self):
        seen = []

        def fetch(sha):
            seen.append(sha)
            return {"object": {"type": "commit", "sha": PINNED}}

        ref = {"object": {"type": "tag", "sha": "d" * 40}}
        self.assertEqual(check_pins.commit_of_ref(ref, fetch), PINNED)
        self.assertEqual(seen, ["d" * 40])

    def test_tag_object_that_points_at_a_blob_fails(self):
        ref = {"object": {"type": "tag", "sha": "d" * 40}}
        with self.assertRaisesRegex(LookupError, "tag object points at a blob"):
            check_pins.commit_of_ref(ref, lambda sha: {"object": {"type": "blob", "sha": PINNED}})

    def test_ref_that_is_not_a_tag_or_commit_fails(self):
        ref = {"object": {"type": "tree", "sha": PINNED}}
        with self.assertRaisesRegex(LookupError, "points at a tree"):
            check_pins.commit_of_ref(ref, lambda sha: {})


class LookupShape(unittest.TestCase):
    """The API paths the live resolvers build, without a network call."""

    def test_tag_lookup_drops_the_subpath_and_the_pin(self):
        calls = []

        def fake(path, token=None):
            calls.append(path)
            return {"object": {"type": "commit", "sha": PINNED}}

        original = check_pins.github_json
        check_pins.github_json = fake
        try:
            resolved = check_pins.resolve_action_tag(f"github/codeql-action/init@{PINNED}", "v4.39.5")
        finally:
            check_pins.github_json = original
        self.assertEqual(resolved, PINNED)
        self.assertEqual(calls, ["/repos/github/codeql-action/git/ref/tags/v4.39.5"])

    def test_annotated_tag_lookup_dereferences_its_object(self):
        calls = []

        def fake(path, token=None):
            calls.append(path)
            if path.endswith("/git/ref/tags/v4.39.5"):
                return {"object": {"type": "tag", "sha": "d" * 40}}
            return {"object": {"type": "commit", "sha": PINNED}}

        original = check_pins.github_json
        check_pins.github_json = fake
        try:
            resolved = check_pins.resolve_action_tag(f"github/codeql-action/analyze@{PINNED}", "v4.39.5")
        finally:
            check_pins.github_json = original
        self.assertEqual(resolved, PINNED)
        self.assertEqual(
            calls,
            [
                "/repos/github/codeql-action/git/ref/tags/v4.39.5",
                f"/repos/github/codeql-action/git/tags/{'d' * 40}",
            ],
        )


class Answer:
    """A response shaped like the one `urlopen` returns, with headers that can be read."""

    def __init__(self, payload=b"{}", headers=None):
        self.payload = payload
        self.headers = headers or {}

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


class Retries(unittest.TestCase):
    """A registry that fails once is asked again; one that answers plainly is believed."""

    def setUp(self):
        self.calls = 0
        self.slept = []
        self.addCleanup(mock.patch.stopall)

    def then(self, errors, value=(b"{}", {})):
        """An action that raises each of `errors` in turn, then returns `value`."""
        queue = list(errors)

        def action():
            self.calls += 1
            if queue:
                raise queue.pop(0)
            return value

        return action

    def run_retries(self, action, **kwargs):
        return check_pins.with_retries(action, sleep=self.slept.append, **kwargs)

    def test_a_transient_status_is_retried(self):
        self.assertEqual(self.run_retries(self.then([http_error(503)])), (b"{}", {}))
        self.assertEqual(self.calls, 2)
        self.assertEqual(self.slept, [check_pins.RETRY_DELAY])

    def test_the_rate_limit_and_the_shedding_400_are_retried(self):
        for code in (400, 429):
            with self.subTest(code=code):
                self.calls, self.slept = 0, []
                self.run_retries(self.then([http_error(code)]))
                self.assertEqual(self.calls, 2, code)

    def test_a_plain_answer_is_not_retried(self):
        for code in (401, 403, 404, 416):
            with self.subTest(code=code):
                self.calls, self.slept = 0, []
                with self.assertRaises(urllib.error.HTTPError):
                    self.run_retries(self.then([http_error(code)]))
                self.assertEqual(self.calls, 1, code)
                self.assertEqual(self.slept, [], code)

    def test_a_dropped_connection_is_retried(self):
        self.run_retries(self.then([connection_error()]))
        self.assertEqual(self.calls, 2)

    def test_a_timeout_is_retried(self):
        self.run_retries(self.then([TimeoutError("timed out")]))
        self.assertEqual(self.calls, 2)

    def test_a_body_that_does_not_parse_is_not_retried(self):
        with self.assertRaises(ValueError):
            self.run_retries(self.then([ValueError("not JSON")]))
        self.assertEqual(self.calls, 1)

    def test_the_attempts_are_bounded_and_the_pause_doubles(self):
        error = http_error(503)
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.run_retries(self.then([error] * (check_pins.ATTEMPTS + 1)))
        self.assertIs(caught.exception, error)
        self.assertEqual(self.calls, check_pins.ATTEMPTS)
        self.assertEqual(
            self.slept,
            [check_pins.RETRY_DELAY * 2**n for n in range(check_pins.ATTEMPTS - 1)],
        )

    def test_the_pauses_outlast_the_shedding_window_that_failed_lint(self):
        """The 400 that turned `lint` red came back on every attempt of six seconds."""
        pauses = [
            check_pins.RETRY_DELAY * 2**n for n in range(check_pins.ATTEMPTS - 1)
        ]
        self.assertGreaterEqual(sum(pauses), 60, pauses)
        self.assertLessEqual(sum(pauses), 120, pauses)

    def test_one_attempt_asks_once(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_retries(self.then([http_error(503)]), attempts=1)
        self.assertEqual(self.calls, 1)
        self.assertEqual(self.slept, [])

    def patched(self, *answers):
        """Point `urlopen` at `answers` in turn and record every URL asked for."""
        asked = []
        queue = list(answers)

        def urlopen(request, timeout=None):
            asked.append(request.full_url)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        mock.patch.object(check_pins.urllib.request, "urlopen", urlopen).start()
        mock.patch.object(check_pins.time, "sleep", self.slept.append).start()
        return asked

    def test_the_github_lookup_is_retried(self):
        body = json.dumps({"object": {"type": "commit", "sha": PINNED}}).encode()
        asked = self.patched(http_error(502), Answer(body))
        ref = check_pins.github_json("/repos/actions/checkout/git/ref/tags/v4.4.0")
        self.assertEqual(ref["object"]["sha"], PINNED)
        self.assertEqual(len(asked), 2)
        self.assertEqual(self.slept, [check_pins.RETRY_DELAY])

    def test_the_registry_lookup_is_retried(self):
        digest = f"sha256:{DIGEST}"
        asked = self.patched(
            http_error(400),
            Answer(b'{"token": "registry-token"}'),
            Answer(headers={"Docker-Content-Digest": digest}),
        )
        self.assertEqual(check_pins.resolve_image_digest("rhysd/actionlint", digest), digest)
        self.assertEqual(len(asked), 3)
        self.assertIn("auth.docker.io", asked[0])
        self.assertEqual(asked[1], asked[0])
        self.assertIn("registry-1.docker.io", asked[2])
        self.assertEqual(self.slept, [check_pins.RETRY_DELAY])

    def test_a_rate_limited_github_read_says_so(self):
        self.patched(http_error(403, b'{"message": "API rate limit exceeded"}'))
        with self.assertRaises(LookupError) as caught:
            check_pins.github_json("/repos/actions/checkout/git/ref/tags/v4.4.0")
        message = str(caught.exception)
        self.assertIn("GitHub rate-limited the request (HTTP 403)", message)
        self.assertIn("not a stale pin", message)
        self.assertEqual(self.slept, [])

    def test_the_quota_headers_identify_a_rate_limit_without_a_body(self):
        reset = 1764800000
        headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(reset)}
        self.patched(http_error(403, b"", headers=headers))
        moment = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(reset))
        with self.assertRaises(LookupError) as caught:
            check_pins.github_json("/repos/actions/checkout/git/ref/tags/v4.4.0")
        self.assertIn(f"the quota resets at {moment}", str(caught.exception))

    def test_a_permission_403_keeps_the_plain_status(self):
        self.patched(http_error(403, b'{"message": "Bad credentials"}'))
        with self.assertRaisesRegex(LookupError, "api.github.com returned HTTP 403"):
            check_pins.github_json("/repos/actions/checkout/git/ref/tags/v4.4.0")

    def test_the_audit_line_says_rate_limited_rather_than_a_stale_pin(self):
        self.patched(http_error(403, b'{"message": "API rate limit exceeded"}'))
        ok, message = check_pins.check_pin(
            pin(f"actions/checkout@{PINNED}", "v4.4.0"),
            lambda action, tag: check_pins.resolve_action_tag(action, tag),
            images({}),
        )
        self.assertIs(ok, False)
        self.assertIn("cannot confirm v4.4.0: GitHub rate-limited", message)

    def test_a_status_that_never_clears_is_reported_with_its_code(self):
        self.patched(*[http_error(503)] * check_pins.ATTEMPTS)
        with self.assertRaisesRegex(LookupError, "api.github.com returned HTTP 503"):
            check_pins.github_json("/repos/actions/checkout/git/ref/tags/v4.4.0")
        self.assertEqual(len(self.slept), check_pins.ATTEMPTS - 1)


class ActionPins(unittest.TestCase):
    def test_matching_release_passes(self):
        ok, message = check_pins.check_pin(
            pin(f"actions/checkout@{PINNED}", "v4.4.0"),
            tags({("actions/checkout", "v4.4.0"): PINNED}),
            images({}),
        )
        self.assertIs(ok, True)
        self.assertIn("resolves to the pinned commit", message)

    def test_mismatched_release_fails_with_both_shas(self):
        ok, message = check_pins.check_pin(
            pin(f"actions/checkout@{PINNED}", "v4.4.0"),
            tags({("actions/checkout", "v4.4.0"): OTHER}),
            images({}),
        )
        self.assertIs(ok, False)
        self.assertIn(PINNED, message)
        self.assertIn(OTHER, message)
        self.assertIn("v4.4.0", message)

    def test_subpath_action_is_audited_against_its_repository(self):
        ok, message = check_pins.check_pin(
            pin(f"github/codeql-action/init@{PINNED}", "v4.39.5"),
            tags({("github/codeql-action/init", "v4.39.5"): PINNED}),
            images({}),
        )
        self.assertIs(ok, True)
        self.assertIn("v4.39.5", message)

    def test_missing_release_comment_fails(self):
        ok, message = check_pins.check_pin(
            pin(f"actions/checkout@{PINNED}"), tags({}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("no release comment", message)

    def test_comment_that_is_not_a_release_fails(self):
        ok, message = check_pins.check_pin(
            pin(f"actions/checkout@{PINNED}", "main"), tags({}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("not a release tag", message)

    def test_unknown_tag_fails(self):
        ok, message = check_pins.check_pin(
            pin(f"actions/checkout@{PINNED}", "v9.9.9"), tags({}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("cannot confirm v9.9.9", message)

    def test_reference_that_is_not_pinned_fails(self):
        ok, message = check_pins.check_pin(
            pin("actions/checkout@v4", "v4.4.0"), tags({}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("not owner/repo", message)

    def test_local_workflow_is_skipped(self):
        ok, message = check_pins.check_pin(
            pin("./.github/workflows/ci.yml"), tags({}), images({})
        )
        self.assertIsNone(ok)
        self.assertIn("nothing to pin", message)


class ImagePins(unittest.TestCase):
    def test_digest_that_the_registry_serves_passes(self):
        ok, message = check_pins.check_pin(
            pin(f"docker://rhysd/actionlint@sha256:{DIGEST}"),
            tags({}),
            images({("rhysd/actionlint", f"sha256:{DIGEST}"): f"sha256:{DIGEST}"}),
        )
        self.assertIs(ok, True)
        self.assertIn("digest resolves", message)

    def test_digest_the_registry_cannot_serve_fails(self):
        ok, message = check_pins.check_pin(
            pin(f"docker://rhysd/actionlint@sha256:{DIGEST}"), tags({}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("cannot reach rhysd/actionlint", message)

    def test_tag_resolves_to_the_pinned_digest(self):
        ok, message = check_pins.check_pin(
            pin(f"docker://rhysd/actionlint:1.7.12@sha256:{DIGEST}", "1.7.12"),
            tags({}),
            images({("rhysd/actionlint", "1.7.12"): f"sha256:{DIGEST}"}),
        )
        self.assertIs(ok, True)
        self.assertIn("(1.7.12)", message)

    def test_tag_that_resolves_elsewhere_fails(self):
        ok, message = check_pins.check_pin(
            pin(f"docker://rhysd/actionlint:1.7.12@sha256:{DIGEST}", "1.7.12"),
            tags({}),
            images({("rhysd/actionlint", "1.7.12"): "sha256:" + "e" * 64}),
        )
        self.assertIs(ok, False)
        self.assertIn("not sha256:", message)

    def test_image_comment_must_be_a_version(self):
        ok, message = check_pins.check_pin(
            pin(f"docker://rhysd/actionlint@sha256:{DIGEST}", "latest"), tags({}), images({})
        )
        self.assertIs(ok, False)
        self.assertIn("not a release tag", message)

    def test_registry_returning_another_digest_fails(self):
        ok, message = check_pins.check_pin(
            pin(f"docker://rhysd/actionlint@sha256:{DIGEST}"),
            tags({}),
            images({("rhysd/actionlint", f"sha256:{DIGEST}"): "sha256:" + "e" * 64}),
        )
        self.assertIs(ok, False)
        self.assertIn("not sha256:", message)


SUMMARY = re.compile(r"^(\d+) pin\(s\) audited, (\d+) skipped, (\d+) problem\(s\)$", re.MULTILINE)


def run_audit(pins, resolve_tag=None):
    """Run the whole audit over `pins`, offline, and return (code, stdout, stderr).

    `resolve_tag` stands in for the GitHub lookup when a pin's verdict should pass, so
    what the run reports is the rule under test and nothing else.
    """
    out, err = io.StringIO(), io.StringIO()
    original_pins = check_pins.pins_from_workflows
    original_tag = check_pins.resolve_action_tag
    check_pins.pins_from_workflows = lambda directory=None: pins
    if resolve_tag is not None:
        check_pins.resolve_action_tag = lambda action, tag, token=None: resolve_tag(action, tag)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_pins.main([])
    finally:
        check_pins.pins_from_workflows = original_pins
        check_pins.resolve_action_tag = original_tag
    return code, out.getvalue(), err.getvalue()


class Pairs(unittest.TestCase):
    """A repository pinned at more than one subpath must carry one commit."""

    def verdict(self, pins):
        return check_pins.check_pairs(pins)

    def test_two_subpaths_on_one_commit_pass(self):
        passed, problems = self.verdict(
            [
                pin(f"github/codeql-action/init@{PINNED}", "v4.39.6", where="codeql.yml:91"),
                pin(f"github/codeql-action/analyze@{PINNED}", "v4.39.6", where="codeql.yml:120"),
            ]
        )
        self.assertEqual(problems, [])
        self.assertEqual(
            passed, [f"github/codeql-action is pinned to one commit by analyze, init: {PINNED}"]
        )

    def test_two_subpaths_on_two_commits_fail_and_name_both(self):
        passed, problems = self.verdict(
            [
                pin(f"github/codeql-action/init@{PINNED}", "v4.39.6", where="codeql.yml:91"),
                pin(f"github/codeql-action/analyze@{OTHER}", "v4.39.5", where="codeql.yml:120"),
            ]
        )
        self.assertEqual(passed, [])
        self.assertEqual(len(problems), 1)
        self.assertIn("on 2 commits", problems[0])
        self.assertIn(f"init@{PINNED} (codeql.yml:91)", problems[0])
        self.assertIn(f"analyze@{OTHER} (codeql.yml:120)", problems[0])

    def test_a_third_subpath_joins_the_rule(self):
        _, problems = self.verdict(
            [
                pin(f"github/codeql-action/init@{PINNED}"),
                pin(f"github/codeql-action/analyze@{PINNED}"),
                pin(f"github/codeql-action/upload-sarif@{OTHER}"),
            ]
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("upload-sarif", problems[0])

    def test_a_repository_pinned_at_one_subpath_is_not_a_pair(self):
        self.assertEqual(
            self.verdict(
                [
                    pin(f"github/codeql-action/init@{PINNED}"),
                    pin(f"docker://rhysd/actionlint@sha256:{DIGEST}"),
                ]
            ),
            ([], []),
        )

    def test_different_repositories_are_not_compared(self):
        passed, problems = self.verdict(
            [pin(f"actions/checkout@{PINNED}"), pin(f"actions/setup-node@{OTHER}")]
        )
        self.assertEqual((passed, problems), ([], []))


class SkipReporting(unittest.TestCase):
    """A skip is named in the log, not only added to a total nobody can check."""

    def test_a_skip_is_named_with_its_file_line_and_reason(self):
        code, out, _ = run_audit([pin("./.github/workflows/ci.yml", where="probe.yml:7")])
        self.assertEqual(code, 0)
        self.assertIn(
            "skip ./.github/workflows/ci.yml (probe.yml:7): local workflow, nothing to pin",
            out.splitlines(),
        )

    def test_every_skip_is_named_so_the_summary_count_reconciles(self):
        pins = [
            pin("./.github/workflows/ci.yml", where="one.yml:3"),
            pin("./.github/workflows/core-checks.yml", where="two.yml:9"),
            # An unpinned reference fails on the shape alone, with no registry call, so
            # the run stays offline while still proving a failure does not swallow a skip.
            pin("actions/checkout@v4", "v4.4.0", where="one.yml:5"),
        ]
        code, out, err = run_audit(pins)

        summary = SUMMARY.search(out)
        self.assertIsNotNone(summary, out)
        self.assertEqual(int(summary.group(1)), 1)
        self.assertEqual(int(summary.group(2)), 2)
        self.assertEqual(int(summary.group(3)), 1)

        named = [line for line in out.splitlines() if line.startswith("skip ")]
        # The rule: the total is never the only record of a skip. Drop the printing and
        # this fails, whatever the count says.
        self.assertEqual(len(named), int(summary.group(2)))
        self.assertEqual(
            [line.split(" (")[1].split(")")[0] for line in named],
            ["one.yml:3", "two.yml:9"],
        )
        self.assertIn("not owner/repo", err)
        self.assertEqual(code, 1)


class PairReporting(unittest.TestCase):
    """The audit's exit code and summary carry a split pair, with the per-pin verdicts ok."""

    def test_a_split_pair_fails_the_run_and_is_counted(self):
        pins = [
            pin(f"github/codeql-action/init@{PINNED}", "v4.39.6", where="codeql.yml:91"),
            pin(f"github/codeql-action/analyze@{OTHER}", "v4.39.5", where="codeql.yml:120"),
        ]
        resolve = tags(
            {
                ("github/codeql-action/init", "v4.39.6"): PINNED,
                ("github/codeql-action/analyze", "v4.39.5"): OTHER,
            }
        )
        code, out, err = run_audit(pins, resolve)

        # Each pin's own comment resolves, which is why the per-pin verdict cannot see it.
        self.assertEqual(code, 1)
        self.assertEqual(len([line for line in out.splitlines() if line.startswith("ok ")]), 2)
        summary = SUMMARY.search(out)
        self.assertIsNotNone(summary, out)
        self.assertEqual(int(summary.group(1)), 2)
        self.assertEqual(int(summary.group(3)), 1)
        self.assertIn("github/codeql-action is on 2 commits", err)

    def test_a_pair_on_one_commit_is_printed_as_passing(self):
        pins = [
            pin(f"github/codeql-action/init@{PINNED}", "v4.39.6", where="codeql.yml:91"),
            pin(f"github/codeql-action/analyze@{PINNED}", "v4.39.6", where="codeql.yml:120"),
        ]
        resolve = tags(
            {
                ("github/codeql-action/init", "v4.39.6"): PINNED,
                ("github/codeql-action/analyze", "v4.39.6"): PINNED,
            }
        )
        code, out, _ = run_audit(pins, resolve)
        self.assertEqual(code, 0)
        self.assertIn("ok github/codeql-action is pinned to one commit by", out)
        self.assertIn("0 problem(s)", out)


if __name__ == "__main__":
    unittest.main()
