#!/usr/bin/env python3
"""Test the release-verification audit offline, with the shapes the API returns.

The live read is exercised by `.github/workflows/verify-release-audit.yml`; this file pins
what that run would mean, so a rule cannot stop firing — or an unverified release start
passing — without a `Validate` run saying so:

- a release with a `verify-release.yml` run for its exact tag, created after its publish,
  that concluded `success` passes, and the line names the run and both times; a run for
  another tag does not count, and a run's tag is read from its `display_title`;
- a release with no run at all fails, and the line says so rather than naming a
  conclusion: "never asked" and "asked and failed" need different fixes;
- a run created before the publish is not that release's verification, even when the API
  answered for it, and a run created in the publish's own second is: the dispatch happens
  after the publishing step, and both timestamps are second-precision;
- a red run after the publish does not count, and the line names its conclusion, so a
  release whose verifier failed reads differently from one nobody asked about;
- red then green passes, and the newest success is the run the line points at;
- a draft is skipped, since it is not served to anyone, while a prerelease is judged,
  since its assets are downloadable by anyone who asks;
- `--max-releases` limits which releases are judged, newest first, so an older unverified
  release past the limit is neither judged nor failed;
- releases and runs are read page by page, so a green run on the second page of runs
  verifies the release rather than reading as missing, and a runs list still full at the
  page limit is not judged rather than reported as having no run for the tag;
- a release with no readable `published_at`, a release with no tag, and an answer with no
  run list are not judged and not silently skipped;
- a refusal fails the audit with the reason instead of a traceback, a rate-limited 403 is
  not reported as a missing permission, and a spent quota is named as one;
- an invocation with no repository fails instead of judging nothing, and a negative
  `--max-releases` fails instead of judging everything.

    python3 Tools/test_check_verify_release.py

Stdlib only, and no network: every case patches the module's `api` with a mapping, or
fakes `urlopen` the way the other audits' self-tests do.
"""

import contextlib
import importlib.util
import io
import pathlib
import unittest
import urllib.error
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify = load("check_verify_release", "check-verify-release.py")

PUBLISHED = "2026-12-01T10:00:00Z"
LATER = "2026-12-01T10:00:41Z"
EARLIER = "2026-12-01T09:59:59Z"
RED_THEN_GREEN = "2026-12-01T10:05:00Z"


def release(
    tag="v1.0.1",
    published=PUBLISHED,
    draft=False,
    prerelease=False,
    url=None,
):
    """One release as the API lists it, in the fields this audit reads."""
    return {
        "tag_name": tag,
        "published_at": published,
        "draft": draft,
        "prerelease": prerelease,
        "html_url": url or f"https://github.com/o/r/releases/tag/{tag}",
    }


def run(
    created=LATER,
    conclusion="success",
    status="completed",
    number=9,
    tag="v1.0.1",
    display_title=None,
):
    """One verifier run as the API lists it."""
    return {
        "id": number,
        "created_at": created,
        "conclusion": conclusion if status == "completed" else None,
        "status": status,
        "display_title": (
            f"Verify release {tag}" if display_title is None else display_title
        ),
        "html_url": f"https://github.com/o/r/actions/runs/{number}",
    }


def job(name, conclusion="success", status="completed"):
    """One verifier job as the jobs API lists it."""
    return {
        "name": name,
        "conclusion": conclusion if status == "completed" else None,
        "status": status,
    }


def jobs(*entries):
    """A `jobs` answer holding `entries`."""
    return {"jobs": list(entries)}


class Server:
    """A fake API: the first fragment that appears in the path answers it.

    The fragments are checked in order and each is asserted to be answered, so a case
    cannot pass by reading a path this file never meant to answer.
    """

    def __init__(self, answers):
        self.answers = answers
        self.asked = []

    def __call__(self, _repo, path, _token=None):
        self.asked.append(path)
        for fragment, payload in self.answers:
            if fragment in path:
                return payload
        raise AssertionError(f"unexpected read: {path}")


def runs(*entries):
    """A `workflow_runs` answer holding `entries`."""
    return {"workflow_runs": list(entries)}


def releases(*entries):
    """A releases answer holding `entries`."""
    return list(entries)


class Audit:
    """A base that runs the audit against a fake API and captures the report."""

    def audit(self, answers, max_releases=verify.DEFAULT_MAX_RELEASES):
        server = Server(answers)
        with mock.patch.object(verify, "api", server):
            verdicts, problems = verify.audit("o/r", None, max_releases)
        return verdicts, problems, server

    def report(self, answers, argv=("--repo", "o/r")):
        server = Server(answers)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(verify, "api", server):
            with mock.patch.dict(verify.os.environ, {}, clear=True):
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    status = verify.main(list(argv))
        return status, out.getvalue(), err.getvalue(), server


class Accepted(Audit, unittest.TestCase):
    """The releases that are verified, and how the line names them."""

    def test_a_release_with_a_green_run_after_it_passes(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                ("/runs", runs(run())),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertEqual("", err)
        self.assertIn(
            "ok release v1.0.1: verify-release.yml concluded success on "
            "https://github.com/o/r/actions/runs/9 (2026-12-01T10:00:41Z, after the "
            "publish at 2026-12-01T10:00:00Z)",
            out,
        )
        self.assertIn(
            "ok 1 published release(s) in o/r: each has a green verification run "
            "created after its publish",
            out,
        )

    def test_a_run_created_in_the_publish_s_own_second_counts(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                ("/runs", runs(run(created=PUBLISHED))),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn("ok release v1.0.1", out)

    def test_red_then_green_passes_and_names_the_green_run(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/runs",
                    runs(
                        run(LATER, "failure", number=9),
                        run(RED_THEN_GREEN, "success", number=10),
                    ),
                ),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn(
            "concluded success on https://github.com/o/r/actions/runs/10", out
        )

    def test_the_newest_success_is_the_run_named(self):
        verdicts, problems, _server = self.audit(
            [
                ("/releases", releases(release())),
                (
                    "/runs",
                    runs(
                        run(LATER, "success", number=10),
                        run(RED_THEN_GREEN, "success", number=11),
                    ),
                ),
            ]
        )

        self.assertEqual([], problems)
        self.assertEqual(
            "https://github.com/o/r/actions/runs/11", verdicts[0].winner.url
        )

    def test_a_prerelease_is_judged(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release(tag="v2.0.0-rc.1", prerelease=True))),
                ("/runs", runs(run(tag="v2.0.0-rc.1"))),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn("ok release v2.0.0-rc.1", out)

    def test_both_verification_jobs_success_verify_a_failed_workflow_run(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/12/jobs",
                    jobs(
                        job("Verify published assets"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                ("/runs", runs(run(LATER, "failure", number=12))),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertEqual("", err)
        self.assertIn(
            "ok release v1.0.1: both verify-release.yml verification jobs concluded "
            "success on https://github.com/o/r/actions/runs/12 (workflow concluded "
            "failure; 2026-12-01T10:00:41Z, after the publish at 2026-12-01T10:00:00Z)",
            out,
        )

    def test_both_verification_jobs_success_verify_a_cancelled_workflow_run(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/13/jobs",
                    jobs(
                        job("Verify published assets (Windows)"),
                        job("Verify published assets"),
                    ),
                ),
                ("/runs", runs(run(LATER, "cancelled", number=13))),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn("workflow concluded cancelled", out)

    def test_a_green_run_for_another_tag_does_not_verify_the_release(self):
        status, out, err, server = self.report(
            [
                ("/releases", releases(release())),
                ("/runs", runs(run(tag="v1.0.2"))),
            ]
        )

        self.assertEqual(1, status)
        self.assertEqual("", out)
        self.assertIn(
            "FAIL: release v1.0.1 (published 2026-12-01T10:00:00Z) has no green "
            "verification run created after it: no run of the verifier for this tag "
            "was created after the publish",
            err,
        )
        self.assertFalse([path for path in server.asked if "/jobs" in path], server.asked)

    def test_successful_jobs_in_a_non_successful_wrong_tag_run_do_not_verify(self):
        status, out, err, server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/12/jobs",
                    jobs(
                        job("Verify published assets"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                (
                    "/runs",
                    runs(run(LATER, "failure", number=12, display_title="Verify release v1.0.2")),
                ),
            ]
        )

        self.assertEqual(1, status)
        self.assertEqual("", out)
        self.assertIn("for this tag was created after the publish", err)
        self.assertFalse([path for path in server.asked if "/jobs" in path], server.asked)

    def test_a_jobs_read_failure_does_not_hide_a_known_green_workflow_run(self):
        status, out, err, server = self.report(
            [
                ("/releases", releases(release())),
                ("/actions/runs/11/jobs", {"message": "nope"}),
                (
                    "/runs",
                    runs(
                        run(LATER, "success", number=10),
                        run(RED_THEN_GREEN, "failure", number=11),
                    ),
                ),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertEqual("", err)
        self.assertIn(
            "ok release v1.0.1: verify-release.yml concluded success on "
            "https://github.com/o/r/actions/runs/10",
            out,
        )
        self.assertTrue(any("/actions/runs/11/jobs" in path for path in server.asked))

    def test_a_newer_non_qualifying_run_does_not_hide_the_next_green_run(self):
        newest = "2026-12-01T10:10:00Z"
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/12/jobs",
                    jobs(
                        job("Verify published assets", "failure"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                (
                    "/actions/runs/11/jobs",
                    jobs(
                        job("Verify published assets"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                (
                    "/runs",
                    runs(
                        run(LATER, "success", number=10),
                        run(RED_THEN_GREEN, "failure", number=11),
                        run(newest, "failure", number=12),
                    ),
                ),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertEqual("", err)
        self.assertIn(
            "ok release v1.0.1: both verify-release.yml verification jobs concluded "
            "success on https://github.com/o/r/actions/runs/11",
            out,
        )
        self.assertNotIn("actions/runs/10", out)

    def test_a_newer_failed_verification_job_keeps_an_older_green_workflow_run(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/11/jobs",
                    jobs(
                        job("Verify published assets", "failure"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                (
                    "/runs",
                    runs(
                        run(LATER, "success", number=10),
                        run(RED_THEN_GREEN, "failure", number=11),
                    ),
                ),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertEqual("", err)
        self.assertIn(
            "ok release v1.0.1: verify-release.yml concluded success on "
            "https://github.com/o/r/actions/runs/10",
            out,
        )

    def test_a_newer_run_missing_a_verification_job_keeps_an_older_green_run(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/11/jobs",
                    jobs(job("Verify published assets")),
                ),
                (
                    "/runs",
                    runs(
                        run(LATER, "success", number=10),
                        run(RED_THEN_GREEN, "failure", number=11),
                    ),
                ),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertEqual("", err)
        self.assertIn(
            "ok release v1.0.1: verify-release.yml concluded success on "
            "https://github.com/o/r/actions/runs/10",
            out,
        )

    def test_a_failed_jobs_read_keeps_other_release_verdicts(self):
        status, out, err, _server = self.report(
            [
                (
                    "/releases",
                    releases(release(), release("v1.0.0", "2026-11-01T09:00:00Z")),
                ),
                ("created=%3E%3D2026-12-01", runs(run(LATER, tag="v1.0.1"))),
                (
                    "created=%3E%3D2026-11-01",
                    runs(run(LATER, "failure", number=20, tag="v1.0.0")),
                ),
                ("/actions/runs/20/jobs", {"message": "nope"}),
            ]
        )

        self.assertEqual(1, status)
        self.assertIn("ok release v1.0.1", out)
        self.assertIn("no jobs list", err)

    def test_a_successful_workflow_run_costs_no_jobs_read(self):
        status, out, err, server = self.report(
            [
                ("/releases", releases(release())),
                ("/runs", runs(run())),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn("ok release v1.0.1", out)
        self.assertFalse([path for path in server.asked if "/jobs" in path], server.asked)

    def test_an_older_failed_run_costs_no_jobs_read_after_a_newer_success(self):
        status, out, err, server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/runs",
                    runs(
                        run(LATER, "failure", number=9),
                        run(RED_THEN_GREEN, "success", number=10),
                    ),
                ),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn("actions/runs/10", out)
        self.assertFalse([path for path in server.asked if "/jobs" in path], server.asked)


class Refused(Audit, unittest.TestCase):
    """The releases that are not verified, and why the line says so."""

    def test_a_release_with_no_run_at_all_fails(self):
        status, out, err, _server = self.report(
            [("/releases", releases(release())), ("/runs", runs())]
        )

        self.assertEqual(1, status)
        self.assertIn(
            "FAIL: release v1.0.1 (published 2026-12-01T10:00:00Z) has no green "
            "verification run created after it: no run of the verifier for this tag "
            "was created after the publish",
            err,
        )
        self.assertIn("gh workflow run verify-release.yml -f tag=v1.0.1", err)
        self.assertIn(
            "1 of 1 published release(s) in o/r have no green verification run "
            "created after their publish: v1.0.1",
            err,
        )
        self.assertEqual("", out)

    def test_a_failed_run_is_named_with_its_conclusion(self):
        status, _out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/12/jobs",
                    jobs(
                        job("Verify published assets", "failure"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                ("/runs", runs(run(LATER, "failure", number=12))),
            ]
        )

        self.assertEqual(1, status)
        self.assertIn(
            "1 run(s) after the publish concluded: failure at 2026-12-01T10:00:41Z", err
        )
        # A red run is not the same finding as no run, and the line says which it is.
        self.assertNotIn("no run of the verifier", err)

    def test_a_workflow_failure_with_a_failed_verification_job_stays_unverified(self):
        status, _out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/12/jobs",
                    jobs(
                        job("Verify published assets", "failure"),
                        job("Verify published assets (Windows)"),
                    ),
                ),
                ("/runs", runs(run(LATER, "failure", number=12))),
            ]
        )

        self.assertEqual(1, status)
        self.assertIn("1 run(s) after the publish concluded: failure", err)
        self.assertIn("the bytes GitHub serves for this tag were never checked", err)

    def test_a_run_missing_a_verification_job_stays_unverified(self):
        status, _out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                (
                    "/actions/runs/12/jobs",
                    jobs(job("Verify published assets")),
                ),
                ("/runs", runs(run(LATER, "failure", number=12))),
            ]
        )

        self.assertEqual(1, status)
        self.assertIn("were never checked", err)

    def test_a_run_created_before_the_publish_is_not_counted(self):
        status, _out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                # The API's `created` filter is a request, not a promise: a run before the
                # publish that comes back anyway belongs to an earlier release.
                ("/runs", runs(run(EARLIER, "success", number=8))),
            ]
        )

        self.assertEqual(1, status)
        self.assertIn(
            "no run of the verifier for this tag was created after the publish", err
        )

    def test_every_published_release_is_judged_on_its_own(self):
        status, out, err, _server = self.report(
            [
                (
                    "/releases",
                    releases(release("v1.0.1"), release("v1.0.0", "2026-11-01T09:00:00Z")),
                ),
                ("created=%3E%3D2026-12-01", runs(run(LATER, tag="v1.0.1"))),
                ("created=%3E%3D2026-11-01", runs(run(LATER, tag="v1.0.0"))),
            ]
        )

        self.assertEqual(0, status, err)
        # Both releases read the same runs answer here, so the case pins that a second
        # release gets a line of its own rather than only the newest being judged.
        self.assertIn("ok release v1.0.1", out)
        self.assertIn("ok release v1.0.0", out)
        self.assertIn("ok 2 published release(s)", out)

    def test_an_unverified_older_release_is_the_one_failed(self):
        published = "2026-11-01T09:00:00Z"
        server_answers = [
            ("/releases", releases(release(), release("v1.0.0", published))),
            # Newest release's read first, then the older one's: the fake answers the
            # newest with the green run and older with none, which is what a per-release
            # read looks like.
            ("created=%3E%3D2026-12-01", runs(run(LATER, tag="v1.0.1"))),
            ("created=%3E%3D2026-11-01", runs()),
        ]
        status, out, err, _server = self.report(server_answers)

        self.assertEqual(1, status)
        self.assertIn("ok release v1.0.1", out)
        self.assertIn(
            "FAIL: release v1.0.0 (published 2026-11-01T09:00:00Z) has no green", err
        )
        self.assertNotIn("FAIL: release v1.0.1", err)

    def test_a_draft_is_not_judged(self):
        status, out, err, server = self.report(
            [
                ("/releases", releases(release(draft=True, published=None))),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn(
            "ok 0 published release(s) in o/r: each has a green verification run "
            "created after its publish",
            out,
        )
        # Nothing past the release list was read: a draft costs no runs request.
        self.assertEqual(["/releases?per_page=100&page=1"], server.asked)


class Limit(Audit, unittest.TestCase):
    """`--max-releases`, and what it leaves unjudged."""

    def test_the_limit_judges_the_newest_and_ignores_the_rest(self):
        answers = [
            (
                "/releases",
                releases(release("v1.1.0"), release("v1.0.0", "2026-11-01T09:00:00Z")),
            ),
            ("/runs", runs(run(tag="v1.1.0"))),
        ]
        status, out, err, _server = self.report(answers, argv=("--repo", "o/r", "--max-releases", "1"))

        self.assertEqual(0, status, err)
        self.assertIn("ok release v1.1.0", out)
        self.assertNotIn("v1.0.0", out)
        self.assertIn("ok 1 published release(s)", out)

    def test_a_negative_limit_fails_instead_of_judging_everything(self):
        status, out, err, server = self.report([], argv=("--repo", "o/r", "--max-releases", "-1"))

        self.assertEqual(1, status)
        self.assertIn("--max-releases takes a whole number of releases, not -1", err)
        self.assertEqual([], server.asked)
        self.assertEqual("", out)


class Pages(Audit, unittest.TestCase):
    """Every page is read, so a full first page cannot hide the run or the release."""

    def test_a_green_run_on_the_second_page_verifies_the_release(self):
        filler = [run(LATER, "failure", number=1000 + index) for index in range(verify.PAGE_SIZE)]
        status, out, err, server = self.report(
            [
                ("/releases", releases(release())),
                ("page=2", runs(run(RED_THEN_GREEN, "success", number=7))),
                ("/runs", runs(*filler)),
            ]
        )

        self.assertEqual(0, status, err)
        self.assertIn("https://github.com/o/r/actions/runs/7", out)
        self.assertTrue(
            any("page=2" in path for path in server.asked), server.asked
        )

    def test_a_release_on_the_second_page_is_judged(self):
        filler = [
            release(f"v1.0.{index}", draft=True, published=None)
            for index in range(verify.PAGE_SIZE)
        ]
        status, out, err, _server = self.report(
            [
                ("page=2", releases(release("v0.9.0", "2026-10-01T08:00:00Z"))),
                ("/releases", releases(*filler)),
                ("/runs", runs(run(tag="v0.9.0"))),
            ],
            # The release on page two is the hundred-and-first, so the default limit would
            # cut it off before it was judged: the case is about the read, not the limit.
            argv=("--repo", "o/r", "--max-releases", "200"),
        )

        self.assertEqual(0, status, err)
        self.assertIn("ok release v0.9.0", out)

    def test_a_run_history_full_at_the_page_limit_is_not_judged(self):
        # The tag filter runs in this script, so a full last page does not prove that no
        # run for the tag exists past it: the read fails closed instead of saying none ran.
        filler = runs(
            *[run(LATER, "failure", number=1000 + index) for index in range(verify.PAGE_SIZE)]
        )
        answers = [("/releases", releases(release()))]
        answers += [
            (f"page={page}", filler)
            for page in range(verify.MAX_PAGES, 0, -1)
        ]
        status, out, err, _server = self.report(answers)

        self.assertEqual(1, status, out)
        self.assertIn("which is the page limit", err)
        self.assertEqual("", out)


class Unreadable(Audit, unittest.TestCase):
    """An answer that cannot be judged is a failure, never a skip or a traceback."""

    def test_a_release_with_no_publish_time_is_not_judged(self):
        status, out, err, _server = self.report(
            [("/releases", releases(release(published=None)))]
        )

        self.assertEqual(1, status)
        self.assertIn("release v1.0.1 in o/r has no readable published_at", err)
        self.assertEqual("", out)

    def test_a_release_with_no_tag_is_not_judged(self):
        status, _out, err, _server = self.report(
            [("/releases", releases(release(tag="")))]
        )

        self.assertEqual(1, status)
        self.assertIn("no tag name", err)

    def test_an_answer_with_no_run_list_is_not_judged(self):
        status, _out, err, _server = self.report(
            [("/releases", releases(release())), ("/runs", {"message": "nope"})]
        )

        self.assertEqual(1, status)
        self.assertIn("no workflow_runs list", err)

    def test_an_answer_with_no_jobs_list_is_not_judged(self):
        status, out, err, _server = self.report(
            [
                ("/releases", releases(release())),
                ("/actions/runs/12/jobs", {"message": "nope"}),
                ("/runs", runs(run(LATER, "failure", number=12))),
            ]
        )

        self.assertEqual(1, status)
        self.assertIn("no jobs list", err)
        self.assertEqual("", out)

    def test_a_refusal_names_the_permissions_the_read_needs(self):
        refused = urllib.error.HTTPError(
            "https://api.github.com/x",
            403,
            "Forbidden",
            {"x-ratelimit-remaining": "42"},
            io.BytesIO(b'{"message": "Resource not accessible by integration"}'),
        )
        with mock.patch("urllib.request.urlopen", side_effect=[refused]):
            status, out, err = self._invoke(["--repo", "o/r"])

        self.assertEqual(1, status)
        self.assertIn("HTTP 403", err)
        self.assertIn("actions: read", err)
        self.assertIn("Resource not accessible", err)
        self.assertEqual("", out)

    def test_a_rate_limited_403_is_not_read_as_a_missing_permission(self):
        limited = urllib.error.HTTPError(
            "https://api.github.com/x",
            403,
            "Forbidden",
            {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1767225600"},
            io.BytesIO(b'{"message": "API rate limit exceeded"}'),
        )
        with mock.patch("urllib.request.urlopen", side_effect=[limited]):
            status, _out, err = self._invoke(["--repo", "o/r"])

        self.assertEqual(1, status)
        self.assertIn("rate-limited", err)
        self.assertIn("quota resets", err)
        self.assertNotIn("actions: read", err)

    def _invoke(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(verify.os.environ, {}, clear=True):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = verify.main(list(argv))
        return status, out.getvalue(), err.getvalue()


class Invocation(Audit, unittest.TestCase):
    """The command line fails rather than judging nothing."""

    def test_no_repository_fails_instead_of_judging_nothing(self):
        status, out, err, server = self.report([], argv=())

        self.assertEqual(1, status)
        self.assertIn("no repository", err)
        self.assertEqual("", out)
        self.assertEqual([], server.asked)


if __name__ == "__main__":
    unittest.main()
