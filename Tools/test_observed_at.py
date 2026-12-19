#!/usr/bin/env python3
"""Self-test for Tools/observed_at.py, the audit observation-time helper.

    python3 Tools/test_observed_at.py

Stdlib only, and nothing here reaches the network.
"""

import importlib.util
import pathlib
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("observed_at", HERE / "observed_at.py")
observed_at = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(observed_at)

DATE = "Fri, 19 Dec 2026 12:34:56 GMT"
EPOCH = 1797683696


class Header(unittest.TestCase):
    def test_a_github_date_header_becomes_epoch_seconds(self):
        for header in ("Date", "date"):
            with self.subTest(header=header):
                self.assertEqual(
                    observed_at.epoch_of({header: "  " + DATE + "\r "}), EPOCH
                )

    def test_a_missing_empty_or_malformed_header_has_no_time(self):
        for headers in (None, {}, {"Date": ""}, {"Date": "not a date"}):
            with self.subTest(headers=headers):
                self.assertIsNone(observed_at.epoch_of(headers))


class Record(unittest.TestCase):
    def setUp(self):
        observed_at.reset()
        self.addCleanup(observed_at.reset)

    def record_with(self, headers, destination):
        with mock.patch.dict(observed_at.os.environ, {"GITHUB_ENV": str(destination)}):
            return observed_at.record(headers)

    def test_the_first_response_date_is_appended_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "github-env"
            path.write_text("OTHER=1\n", encoding="utf-8")
            self.assertEqual(self.record_with({"Date": DATE}, path), EPOCH)
            self.assertIsNone(self.record_with({"Date": "Sat, 20 Dec 2026 00:00:00 GMT"}, path))
            self.assertEqual(
                path.read_text(encoding="utf-8"), f"OTHER=1\nOBSERVED_AT={EPOCH}\n"
            )

    def test_a_response_without_a_date_does_not_block_the_next(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "github-env"
            self.assertIsNone(self.record_with({}, path))
            self.assertFalse(path.exists())
            self.assertEqual(self.record_with({"Date": DATE}, path), EPOCH)

    def test_reset_lets_the_next_run_record_its_own_response(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "github-env"
            self.record_with({"Date": DATE}, path)
            observed_at.reset()
            later = "Sat, 20 Dec 2026 00:00:00 GMT"
            self.assertEqual(
                self.record_with({"Date": later}, path),
                EPOCH + 11 * 3600 + 25 * 60 + 4,
            )


class Wiring(unittest.TestCase):
    AUDIT_SCRIPTS = (
        "check-main-health.py",
        "check-pins.py",
        "check-ruleset.py",
        "check-verify-release.py",
        "check-workflow-keys.py",
    )
    WORKFLOWS = {
        "key-drift-audit.yml": 2,
        "main-health-audit.yml": 5,
        "pin-audit.yml": 2,
        "ruleset-audit.yml": 2,
        "verify-release-audit.yml": 2,
    }
    REQUIRED = (
        ': "${OBSERVED_AT:?the audit recorded no observation time from a GitHub '
        'API response header}"'
    )

    def test_each_audit_script_records_its_own_response_date(self):
        for name in self.AUDIT_SCRIPTS:
            with self.subTest(script=name):
                source = (HERE / name).read_text(encoding="utf-8")
                self.assertIn("import observed_at", source)
                self.assertIn("observed_at.reset()", source)
                self.assertIn("observed_at.record(", source)

    def test_every_audit_workflow_requires_observed_at_in_issue_steps(self):
        root = HERE.parent / ".github" / "workflows"
        for name, expected in self.WORKFLOWS.items():
            with self.subTest(workflow=name):
                source = (root / name).read_text(encoding="utf-8")
                self.assertEqual(source.count(self.REQUIRED), expected)
                self.assertNotIn("rate_limit", source)


if __name__ == "__main__":
    unittest.main()
