#!/usr/bin/env python3
"""Test the merge-message judgement offline, with the rows and wording it judges.

`Tools/check-merge-message.py` holds the `Checks:` paragraph of a squash-merge message to
the rules in `CONTRIBUTING.md`: every row the ruleset requires, named as the ruleset spells
it, and each red row called out as not required. `main-health-audit.yml` judges the message
on the tip of `main` on every run, but a draft has no file in the tree and the rows come
from the GitHub API, so no `Validate` run has either to hand. Each case below hands the
judge a row list shaped like that API's answer and the wording a message uses, and pins
what it says:

- a paragraph naming all eight required rows with the two `Workers Builds:` rows called out
  passes, and says how many red rows it excused;
- a required row left out is named, and a grouped phrase leaves both of its rows out, which
  is why the rule refuses one;
- a red row the paragraph stays silent about is named, and the wording that says nothing
  requires it passes, whatever that wording is;
- a required row that concluded red is reported, since no honest sentence can excuse it;
- no `Checks:` paragraph at all is its own problem, not eight missing rows;
- an answer longer than the page read, one that is not JSON and one that carries a message
  instead of a check list each end in their own line, and each says `state: incomplete`,
  because the issue step in `main-health-audit.yml` closes its finding only on
  `state: complete` and must not read a failed read as a message that matched.

`main` is exercised end to end, from a saved rows file and a message file, so the flags
the doc gives a merger are read here too, and each run is checked for the `state: ` line
that a run reads it by.

    python3 Tools/test_check_merge_message.py

Stdlib only, and no network: the API read is never reached.
"""

import contextlib
import importlib.util
import io
import json
import pathlib
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
COMMIT = "1255323cf767d7a7228bc2c5a61129637ff1fee6"


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_merge_message = load("check_merge_message", "check-merge-message.py")
REQUIRED = check_merge_message.required_rows()
WORKERS_ONE = "Workers Builds: cloudflarediagnostictool-v1"
WORKERS_TWO = "Workers Builds: cloudflare-network-diagnostic-tool-v1-0"
CODEQL = "CodeQL"


def rows(*names, red=()):
    """A commit's rows: every name green unless it is in `red`."""
    return [(name, "failure" if name in red else "success") for name in names]


def message(checks, *others):
    """A message with one `Checks:` paragraph and anything after it."""
    parts = ["Say how a squash-merge message is written", "", "Why and what.", ""]
    parts += [checks, ""]
    parts += [part for other in others for part in (other, "")]
    return "\n".join(parts).rstrip("\n") + "\n"


def paragraph(*missing, excused=WORKERS_ONE, red_extra=""):
    """A `Checks:` paragraph naming every required row except `missing`."""
    lines = ["Checks: read on `1255323`, the merge commit."]
    for row in REQUIRED:
        if row not in missing:
            lines.append(f"`{row}` is success, and so is every other required row.")
    if excused:
        lines.append(
            f"`{excused}` is failure, which this repo never requires, and it is the only "
            "red row."
        )
    if red_extra:
        lines.append(red_extra)
    return "\n".join(lines)


def judge(text, red=(WORKERS_ONE, WORKERS_TWO)):
    """The problems the tool reports for one message and one row list."""
    return check_merge_message.judge(rows(*REQUIRED, *red, red=red), text, REQUIRED)


class Passes(unittest.TestCase):
    """The paragraph the rules ask for, and the one red family a message may excuse."""

    def test_every_required_row_named_passes(self):
        self.assertEqual(judge(message(paragraph())), [])

    def test_nothing_is_required_by_row_when_all_are_named_but_the_message_uses_each(self):
        text = message(
            "Checks: read on `1255323`. "
            + " ".join(f"`{row}` is success." for row in REQUIRED)
            + " The two Workers Builds: rows are failure, which this repo never requires, "
            "and they are the only red rows."
        )
        self.assertEqual(judge(text), [])

    def test_a_grouped_phrase_passes_nothing(self):
        # `both Validate legs` reads well and names neither row, which is the fault the
        # rule in CONTRIBUTING.md refuses; the judge must refuse it too.
        text = message(
            paragraph(
                "Validate (Node 18, Python 3.8)",
                "Validate (Node 20, Python 3.12)",
                red_extra="Both Validate legs are success.",
            )
        )
        problems = judge(text)
        self.assertEqual(
            sorted(problem.split("'")[1] for problem in problems),
            [
                "Validate (Node 18, Python 3.8)",
                "Validate (Node 20, Python 3.12)",
            ],
        )


class Problems(unittest.TestCase):
    """Each way a paragraph can disagree with the rows."""

    def test_a_required_row_left_out_is_named(self):
        text = message(paragraph("Validate release package"))
        problems = judge(text)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("Validate release package", problems[0])
        self.assertIn("not named in the `Checks:` paragraph", problems[0])

    def test_a_red_row_the_paragraph_is_silent_about_is_named(self):
        text = message(paragraph())
        problems = judge(text, red=(WORKERS_ONE, WORKERS_TWO, CODEQL))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(CODEQL, problems[0])
        self.assertIn("does not call it out as not required", problems[0])

    def test_every_excusing_wording_passes(self):
        for wording in (
            "not required",
            "not a required check",
            "this repo never requires it",
            "the ruleset does not require it",
            "the ruleset do not require it",
        ):
            text = message(
                paragraph(excused="") + f"\n`{CODEQL}` is failure, and {wording}."
            )
            self.assertEqual(judge(text, red=(CODEQL,)), [], wording)

    def test_a_required_row_that_is_red_is_reported(self):
        text = message(paragraph("Validate release package"))
        problems = check_merge_message.judge(
            rows(*REQUIRED, red=("Lint workflows and shell",)),
            text,
            REQUIRED,
        )
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("is not ready to merge", problems[0])
        self.assertIn("Lint workflows and shell", problems[0])

    def test_no_checks_paragraph_is_one_problem(self):
        text = "Say what it does\n\nWhy and what.\n\nChanges: `CONTRIBUTING.md` (+1/−0).\n"
        problems = judge(text)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no paragraph starts with `Checks:`", problems[0])

    def test_a_paragraph_that_is_not_the_first_is_still_read(self):
        text = message(paragraph(), "Locally, 45 of 45 passed.")
        self.assertEqual(judge(text), [])


class Answers(unittest.TestCase):
    """What a check-runs answer that cannot be judged says, without judging part of it."""

    def answer(self, text):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as exit:
                check_merge_message.rows_from(text)
        return exit.exception.code, stdout.getvalue(), stderr.getvalue()

    def test_a_list_longer_than_the_page_is_inconclusive(self):
        data = {"total_count": 150, "check_runs": [{"name": "x", "conclusion": "success"}]}
        code, out, _ = self.answer(json.dumps(data))
        self.assertIn("inconclusive, not a pass", code)
        self.assertIn("only the first 1", code)
        # The issue step closes its finding on `state: complete` alone, so a read that
        # could not judge must say so in the line that step reads.
        self.assertEqual(out, "state: incomplete\n")

    def test_an_answer_that_is_not_json(self):
        code, out, _ = self.answer("{")
        self.assertIn("the answer is not JSON", code)
        self.assertEqual(out, "state: incomplete\n")

    def test_an_answer_that_carries_a_message(self):
        code, out, _ = self.answer(json.dumps({"message": "Not Found"}))
        self.assertIn("instead of a check list", code)
        self.assertIn("Not Found", code)
        self.assertEqual(out, "state: incomplete\n")


class Command(unittest.TestCase):
    """The flags a merger is told to use, from a saved answer and a message file."""

    def run_main(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        code = None
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                check_merge_message.main(argv)
            except SystemExit as exit:
                code = exit.code
        return code, stdout.getvalue(), stderr.getvalue()

    def test_a_saved_answer_and_a_message_file(self):
        answer = {
            "total_count": len(REQUIRED) + 2,
            "check_runs": [
                {"name": name, "conclusion": "success"} for name in REQUIRED
            ]
            + [
                {"name": WORKERS_ONE, "conclusion": "failure"},
                {"name": WORKERS_TWO, "conclusion": "failure"},
            ],
        }
        with tempfile.TemporaryDirectory() as folder:
            rows_file = pathlib.Path(folder) / "rows.json"
            rows_file.write_text(json.dumps(answer), encoding="utf-8")
            message_file = pathlib.Path(folder) / "message.md"
            message_file.write_text(message(paragraph()), encoding="utf-8")
            code, out, err = self.run_main(
                [
                    COMMIT,
                    "--rows",
                    str(rows_file),
                    "--message",
                    str(message_file),
                ]
            )
        self.assertIsNone(code)
        self.assertEqual(err, "")
        self.assertIn(f"commit: {COMMIT} | rows: 10 | required: 8", out)
        self.assertIn("pass: every required row is named", out)
        self.assertIn("2 red row(s) are called out as not required", out)
        self.assertTrue(out.endswith("state: complete\n"), out)

    def test_a_bad_message_exits_with_its_problem(self):
        answer = {"total_count": 0, "check_runs": []}
        with tempfile.TemporaryDirectory() as folder:
            rows_file = pathlib.Path(folder) / "rows.json"
            rows_file.write_text(json.dumps(answer), encoding="utf-8")
            message_file = pathlib.Path(folder) / "message.md"
            message_file.write_text("Say what it does\n", encoding="utf-8")
            code, out, err = self.run_main(
                [COMMIT, "--rows", str(rows_file), "--message", str(message_file)]
            )
        self.assertIn("problem(s) in the merge message", code)
        self.assertIn("no paragraph starts with `Checks:`", err)
        # It judged, so the line says so even though it failed: the issue step reports the
        # failure and does not take it for a read that could not answer.
        self.assertTrue(out.endswith("state: complete\n"), out)

    def test_a_rows_file_that_cannot_be_read_is_incomplete(self):
        with tempfile.TemporaryDirectory() as folder:
            code, out, err = self.run_main(
                [COMMIT, "--rows", str(pathlib.Path(folder) / "missing.json")]
            )
        self.assertIn("cannot read the rows file", code)
        self.assertEqual(out, "state: incomplete\n")
        self.assertEqual(err, "")


if __name__ == "__main__":
    unittest.main()
