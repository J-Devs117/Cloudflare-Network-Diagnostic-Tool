#!/usr/bin/env python3
"""Self-test for `Tools/pin-runbook.py`: one read of the doc becomes both copies and the pin.

Every case is written into a temporary tree, and the guard runs inside it: the tool's job is
what the three files say afterwards, so a case that only read the tool's own summary would
pass while the record, the copy and the pin disagreed. The served text and the outline are
shaped as the app serves them, seals and all, so the seal and outline rules the tool borrows
from the guard are the ones a real read goes through.
"""

import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import pathlib
import tempfile
import unittest
from datetime import date, timedelta
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
ARTIFACT = "01a23e76-3a42-78c9-841f-846707705466"
BODY = "The runbook's first line.\n\nThe second paragraph.\n"


def load(name, filename):
    """A script beside this one, loaded by path because its name has a dash."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pin_runbook = load("pin_runbook", "pin-runbook.py")


def seal(name, kind, digest):
    """One trailing seal line, as the app writes it."""
    payload = json.dumps(
        {"id": name, "kind": kind, "hash": digest}, separators=(",", ":")
    ).encode("utf-8")
    return f'[//]: # "fb-suggestion: {base64.b64encode(payload).decode("ascii")}"'


class Pin(unittest.TestCase):
    """What the tool writes, and what it refuses to write."""

    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.root = pathlib.Path(tree.name)
        self.reads = 0

    def read(self, body=BODY, blocks=(("b-aaa", "0abc", "first"), ("b-bbb", "1def", "second"))):
        """Write one served text and the outline the app serves beside it; their paths."""
        self.reads += 1
        seals = [seal(name, "paragraph", digest) for name, digest, _ in blocks]
        served = self.root / f"served-{self.reads}.md"
        served.write_text(body + "\n" + "\n".join(seals) + "\n", encoding="utf-8")
        listed = [f"{len(blocks)} blocks."]
        for index, (name, digest, text) in enumerate(blocks, 1):
            listed.append(f"{index} paragraph {digest} id={name}: {text}")
        outline = self.root / f"outline-{self.reads}.txt"
        outline.write_text("\n".join(listed) + "\n", encoding="utf-8")
        return served, outline, served.read_text(encoding="utf-8")

    def pin(self, served, outline, revision="7", **given):
        with mock.patch.dict(os.environ):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
                io.StringIO()
            ):
                return pin_runbook.pin(
                    root=self.root,
                    served=str(served),
                    outline=str(outline),
                    revision=revision,
                    artifact=given.get("artifact", ARTIFACT),
                    recorded=given.get("recorded", date.today().isoformat()),
                )

    def files(self):
        return {
            name: (self.root / name).read_text(encoding="utf-8")
            for name in pin_runbook.COPIES
        }

    def test_a_read_is_written_to_both_copies_and_the_state(self):
        served, outline, text = self.read()
        self.assertEqual(self.pin(served, outline), 0)
        written = self.files()
        self.assertEqual(written[pin_runbook.RECORD], text)
        self.assertEqual(written[pin_runbook.DOC], BODY)
        self.assertNotIn("fb-suggestion", written[pin_runbook.DOC])
        self.assertEqual(
            written[pin_runbook.STATE].splitlines(),
            [
                f"artifact {ARTIFACT}",
                "revision 7",
                f"record {hashlib.sha256(text.encode('utf-8')).hexdigest()}",
                f"recorded {date.today().isoformat()}",
                f"outline {hashlib.sha256(outline.read_bytes()).hexdigest()}",
            ],
        )
        self.assertEqual(
            written[pin_runbook.OUTLINE], outline.read_text(encoding="utf-8")
        )
        self.assertTrue(written[pin_runbook.DOC].endswith(BODY))

    def test_an_older_revision_is_refused_and_nothing_is_written(self):
        served, outline, _ = self.read()
        self.assertEqual(self.pin(served, outline), 0)
        before = self.files()
        newer, newer_outline, _ = self.read()
        problems = self.pin(newer, newer_outline, revision="6")
        self.assertTrue(problems)
        self.assertIn("older than", problems[0])
        self.assertEqual(self.files(), before)

    def test_a_seal_the_outline_does_not_carry_is_refused(self):
        served, outline, text = self.read()
        outline.write_text(
            "1 blocks.\n1 paragraph 0abc id=b-aaa: first\n", encoding="utf-8"
        )
        problems = self.pin(served, outline)
        self.assertTrue(problems)
        self.assertIn("b-bbb", problems[0])
        self.assertFalse((self.root / pin_runbook.DOC).exists())

    def test_a_served_text_with_no_seals_is_refused(self):
        served = self.root / "served.md"
        served.write_text(BODY, encoding="utf-8")
        outline = self.root / "outline.txt"
        outline.write_text("1 blocks.\n", encoding="utf-8")
        problems = self.pin(served, outline)
        self.assertTrue(problems)
        self.assertIn("no app seal lines", problems[0])
        self.assertFalse((self.root / pin_runbook.RECORD).exists())

    def test_the_pin_keeps_the_artifact_it_was_given(self):
        served, outline, _ = self.read()
        self.assertEqual(self.pin(served, outline), 0)
        later, later_outline, text = self.read(body=BODY + "\nA step added later.\n")
        with mock.patch.dict(os.environ):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            with contextlib.redirect_stdout(io.StringIO()):
                result = pin_runbook.pin(
                    root=self.root,
                    served=str(later),
                    outline=str(later_outline),
                    revision="8",
                )
        self.assertEqual(result, 0)
        written = self.files()
        self.assertIn(f"artifact {ARTIFACT}", written[pin_runbook.STATE])
        self.assertIn("revision 8", written[pin_runbook.STATE])
        self.assertEqual(written[pin_runbook.RECORD], text)

    def test_the_record_passed_as_the_read_is_refused(self):
        served, outline, _ = self.read()
        self.assertEqual(self.pin(served, outline), 0)
        problems = self.pin(self.root / pin_runbook.RECORD, outline, revision="8")
        self.assertTrue(problems)
        self.assertIn("itself", problems[0])

    def test_the_summary_counts_characters_the_app_counts_as_two_units(self):
        # `totalChars` is UTF-16 code units, so a character past `U+FFFF` — the 2026-12-10
        # build log's `🪵` marker, say — is one more there than in the record, whose
        # characters are the app's own. The summary prints both counts, so a reader
        # holding the app's number can see which of the two it is.
        marker = '🪵  Logs were written to "/opt/buildhome/.config/wrangler.log"\n'
        served, outline, text = self.read(body=BODY + marker)
        typed = io.StringIO()
        with mock.patch.dict(os.environ):
            os.environ.pop("GITHUB_STEP_SUMMARY", None)
            with contextlib.redirect_stdout(typed), contextlib.redirect_stderr(
                io.StringIO()
            ):
                self.assertEqual(
                    pin_runbook.pin(
                        root=self.root,
                        served=str(served),
                        outline=str(outline),
                        revision="7",
                        artifact=ARTIFACT,
                        recorded=date.today().isoformat(),
                    ),
                    0,
                )
        record = self.files()[pin_runbook.RECORD]
        self.assertEqual(record, text)
        self.assertIn(marker, record)
        units = len(record.encode("utf-16-le")) // 2
        self.assertEqual(units, len(record) + 1)
        self.assertIn(f"{len(record):,} chars", typed.getvalue())
        self.assertIn(f"totalChars {units:,}", typed.getvalue())

    def test_a_recorded_date_that_is_not_a_day_is_refused(self):
        served, outline, _ = self.read()
        problems = self.pin(served, outline, recorded="09/12/2026")
        self.assertTrue(problems)
        self.assertIn("YYYY-MM-DD", problems[0])
        self.assertFalse((self.root / pin_runbook.DOC).exists())

    def test_a_recorded_date_after_today_is_refused(self):
        served, outline, _ = self.read()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        problems = self.pin(served, outline, recorded=tomorrow)
        self.assertTrue(problems)
        self.assertIn("after today", problems[0])
        self.assertFalse((self.root / pin_runbook.DOC).exists())

    def test_a_read_with_carriage_returns_is_refused(self):
        served, outline, text = self.read()
        served.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
        problems = self.pin(served, outline)
        self.assertTrue(problems)
        self.assertIn("carriage returns", problems[0])
        self.assertFalse((self.root / pin_runbook.RECORD).exists())

    def test_a_read_with_no_final_newline_is_refused(self):
        served, outline, text = self.read()
        served.write_bytes(text.rstrip("\n").encode("utf-8"))
        problems = self.pin(served, outline)
        self.assertTrue(problems)
        self.assertIn("does not end with a newline", problems[0])
        self.assertFalse((self.root / pin_runbook.RECORD).exists())


if __name__ == "__main__":
    unittest.main()
