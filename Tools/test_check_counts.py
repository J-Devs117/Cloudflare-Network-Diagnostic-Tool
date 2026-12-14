#!/usr/bin/env python3
"""Self-test for the rules in Tools/check-counts.py.

Each rule is pinned both ways: a claim whose number matches the measurement stays quiet,
and every way a claim can stop being true — a wrong count, a reworded sentence, a word
that is not a number, a subject nothing measures, a file that cannot be read — fails with
a message naming the file and both numbers. A pattern that matches more than once is
checked at every match, so a correct first sentence cannot cover a stale later one. The
number reader is pinned separately, since a claim written as "twelve" and one written as
"12" must compare the same.

    python3 Tools/test_check_counts.py

Stdlib only, and nothing here touches the repository: claims, measurements and file
contents are passed in.
"""

import importlib.util
import pathlib
import tempfile
import unittest

TOOL = pathlib.Path(__file__).resolve().parent / "check-counts.py"
SPEC = importlib.util.spec_from_file_location("check_counts", TOOL)
check_counts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_counts)


def run(claims, measurements, files):
    return check_counts.check(claims, measurements, lambda path: files[path])


class Number(unittest.TestCase):
    def test_words(self):
        self.assertEqual(check_counts.number("twelve"), 12)
        self.assertEqual(check_counts.number("Twelve"), 12)
        self.assertEqual(check_counts.number("five"), 5)

    def test_digits(self):
        self.assertEqual(check_counts.number("29"), 29)
        self.assertEqual(check_counts.number("0"), 0)

    def test_not_a_count(self):
        self.assertIsNone(check_counts.number("many"))
        self.assertIsNone(check_counts.number("-"))
        self.assertIsNone(check_counts.number("twenty-one"))


class Rule(unittest.TestCase):
    def test_matching_count_stays_quiet(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        self.assertEqual(run(claims, {"tools": 5}, {"a.md": "the five tools"}), [])

    def test_matching_digits_stay_quiet(self):
        claims = [("a.md", r"pins (\w+) cases", "conformance cases")]
        self.assertEqual(
            run(claims, {"conformance cases": 29}, {"a.md": "pins 29 cases"}), []
        )

    def test_wrong_word_count_fails(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        problems = run(claims, {"tools": 6}, {"a.md": "the five tools"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("a.md", problems[0])
        self.assertIn("'the five tools'", problems[0])
        self.assertIn("6 tools", problems[0])

    def test_wrong_digit_count_fails(self):
        claims = [("a.md", r"pins (\w+) cases", "conformance cases")]
        problems = run(claims, {"conformance cases": 30}, {"a.md": "pins 29 cases"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("29", problems[0])
        self.assertIn("30 conformance cases", problems[0])

    def test_reworded_claim_fails(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        problems = run(claims, {"tools": 5}, {"a.md": "the tools are listed below"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer states tools", problems[0])

    def test_unparsable_token_fails(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        problems = run(claims, {"tools": 5}, {"a.md": "the many tools"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("is not a count", problems[0])

    def test_unmeasured_subject_fails(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        problems = run(claims, {}, {"a.md": "the five tools"})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("nothing measures tools", problems[0])

    def test_unreadable_file_fails(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]

        def missing(path):
            raise FileNotFoundError(2, "No such file or directory", path)

        problems = check_counts.check(claims, {"tools": 5}, missing)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("cannot be read", problems[0])

    def test_every_claim_is_reported(self):
        claims = [
            ("a.md", r"the (\w+) tools", "tools"),
            ("b.md", r"the (\w+) sites", "version sites"),
        ]
        problems = run(claims, {"tools": 5, "version sites": 12},
                       {"a.md": "the six tools", "b.md": "the eleven sites"})
        self.assertEqual(len(problems), 2, problems)

    def test_a_stale_later_occurrence_fails(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        problems = run(
            claims,
            {"tools": 5},
            {"a.md": "the five tools are documented, the six tools are shipped"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'the six tools'", problems[0])
        self.assertIn("5 tools", problems[0])

    def test_repeated_matching_occurrences_stay_quiet(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        self.assertEqual(
            run(
                claims,
                {"tools": 5},
                {"a.md": "the five tools, then again the five tools"},
            ),
            [],
        )

    def test_each_stale_occurrence_is_reported(self):
        claims = [("a.md", r"the (\w+) tools", "tools")]
        problems = run(
            claims,
            {"tools": 5},
            {"a.md": "the six tools, then again the seven tools"},
        )
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("'the six tools'", problems[0])
        self.assertIn("'the seven tools'", problems[1])


class RuleCounts(unittest.TestCase):
    """A prose count of the workflow rules is a claim like any other."""

    def test_the_changelog_rule_count_is_a_claim(self):
        self.assertIn(
            ("CHANGELOG.md", r"asserting the (\w+) rules", "workflow checks"),
            check_counts.CLAIMS,
        )

    def test_a_stale_rule_count_fails(self):
        claims = [("CHANGELOG.md", r"asserting the (\w+) rules", "workflow checks")]
        problems = run(
            claims,
            {"workflow checks": 6},
            {"CHANGELOG.md": "asserting the five rules that fail silently"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'asserting the five rules'", problems[0])
        self.assertIn("6 workflow checks", problems[0])

    def test_a_digit_rule_count_passes(self):
        claims = [("CHANGELOG.md", r"asserting the (\w+) rules", "workflow checks")]
        self.assertEqual(
            run(
                claims,
                {"workflow checks": 7},
                {"CHANGELOG.md": "asserting the 7 rules that fail silently"},
            ),
            [],
        )


    def test_the_contributing_rule_count_is_claimed_and_checked(self):
        claims = [
            claim
            for claim in check_counts.CLAIMS
            if claim[0] == "CONTRIBUTING.md" and claim[2] == "workflow checks"
        ]
        self.assertEqual(len(claims), 1, claims)
        problems = run(
            claims,
            {"workflow checks": 6},
            {"CONTRIBUTING.md": "asserts five things that fail silently on GitHub"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'asserts five things'", problems[0])
        self.assertIn("6 workflow checks", problems[0])


    def test_the_changelog_transition_count_is_claimed_and_checked(self):
        claim = ("CHANGELOG.md", r"count (?:from \w+ )?to (\w+)", "workflow checks")
        self.assertIn(claim, check_counts.CLAIMS)
        text = "follows the count from five to six"
        self.assertEqual(
            run([claim], {"workflow checks": 6}, {"CHANGELOG.md": text}), []
        )
        problems = run([claim], {"workflow checks": 7}, {"CHANGELOG.md": text})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'count from five to six'", problems[0])
        self.assertIn("7 workflow checks", problems[0])

    def test_a_count_that_did_not_move_is_read(self):
        claim = ("CHANGELOG.md", r"count (?:from \w+ )?to (\w+)", "workflow checks")
        text = "follows the count to nine, unchanged"
        self.assertEqual(run([claim], {"workflow checks": 9}, {"CHANGELOG.md": text}), [])
        problems = run([claim], {"workflow checks": 8}, {"CHANGELOG.md": text})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("8 workflow checks", problems[0])


class SharedGroupCounts(unittest.TestCase):
    """A prose count of the shared concurrency groups is a claim like any other."""

    def test_the_workflow_rule_count_is_a_claim(self):
        self.assertIn(
            (
                "Tools/check-workflows.py",
                r"one of the (\w+) here not keyed",
                "shared groups",
            ),
            check_counts.CLAIMS,
        )

    def test_a_stale_shared_group_count_fails(self):
        claims = [("a.md", r"one of the (\w+) here not keyed", "shared groups")]
        problems = run(
            claims,
            {"shared groups": 6},
            {"a.md": "one of the five here not keyed on `github.run_id`"},
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'one of the five here not keyed'", problems[0])
        self.assertIn("6 shared groups", problems[0])

    def test_a_group_a_run_keys_on_is_not_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workflows = root / ".github" / "workflows"
            workflows.mkdir(parents=True)
            (workflows / "a.yml").write_text(
                "concurrency:\n"
                "  group: a-${{ github.run_id }}\n"
                "  cancel-in-progress: true\n"
                "jobs:\n"
                "  b:\n"
                "    concurrency:\n"
                "      group: b\n"
                "    steps:\n"
                "      - run: echo 'group: not a concurrency block'\n",
                encoding="utf-8",
            )
            self.assertEqual(check_counts.shared_groups(root), 1)

    def test_a_group_in_a_yaml_workflow_is_counted_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workflows = root / ".github" / "workflows"
            workflows.mkdir(parents=True)
            (workflows / "a.yaml").write_text(
                "concurrency:\n  group: a\n  cancel-in-progress: false\n",
                encoding="utf-8",
            )
            self.assertEqual(check_counts.shared_groups(root), 1)

    def test_both_suffixes_are_counted_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            workflows = root / ".github" / "workflows"
            workflows.mkdir(parents=True)
            for name in ("a.yml", "b.yaml"):
                (workflows / name).write_text(
                    "concurrency:\n  group: shared\n", encoding="utf-8"
                )
            self.assertEqual(check_counts.shared_groups(root), 2)


class KeySetCounts(unittest.TestCase):
    """A prose count of the key sets the schema audit compares is a claim like any other."""

    CLAIM = (
        ".github/workflows/key-drift-audit.yml",
        r"so the (\w+) sets agree",
        "key sets",
    )

    def test_the_count_is_claimed_where_it_is_written(self):
        claims = [claim for claim in check_counts.CLAIMS if claim[2] == "key sets"]
        self.assertEqual(len(claims), 13, claims)
        self.assertIn(self.CLAIM, claims)
        self.assertIn(
            (".github/workflows/key-drift-audit.yml", r"Audit the (\w+) key sets",
             "key sets"),
            claims,
        )
        self.assertIn(
            ("Tools/check-workflows.py", r"audits the (\w+) key sets daily", "key sets"),
            claims,
        )
        self.assertIn(
            ("docs/Architecture.md", r"keys with the (\w+) sets", "key sets"),
            claims,
        )
        self.assertIn(
            ("CHANGELOG.md", r"with the (\w+) sets", "key sets", "Unreleased"), claims
        )

    def test_the_rule_comments_are_claimed_and_checked(self):
        claims = [
            claim
            for claim in check_counts.CLAIMS
            if claim[0] == "Tools/check-workflow-keys.py" and claim[2] == "key sets"
        ]
        self.assertEqual(len(claims), 5, claims)
        problems = run(
            claims,
            {"key sets": 4},
            {
                "Tools/check-workflow-keys.py": (
                    "the same five sets from it\n"
                    "# Where each of the five sets lives\n"
                    '"""The five sets as `actions/runner`\n'
                    '"""The five sets as `Tools/\n'
                    "# What each of the five sets is called\n"
                )
            },
        )
        self.assertEqual(len(problems), 5, problems)
        self.assertIn("'the same five sets'", problems[0])
        self.assertIn("4 key sets", problems[0])

    def test_a_stale_key_set_count_fails(self):
        problems = run(
            [self.CLAIM],
            {"key sets": 4},
            {
                ".github/workflows/key-drift-audit.yml":
                    "so the five sets agree with the schema at the pinned commit"
            },
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'so the five sets agree'", problems[0])
        self.assertIn("4 key sets", problems[0])

    def test_the_count_is_measured_from_the_tuple(self):
        module = check_counts.load_module(
            check_counts.ROOT / "Tools" / "check-workflow-keys.py"
        )
        measured = check_counts.measure(check_counts.ROOT)
        self.assertEqual(measured["key sets"], len(module.THE_GROUPS))


class UnreleasedClaim(unittest.TestCase):
    """A claim on a sentence in the Unreleased notes ends when that section ships."""

    CLAIM = ("CHANGELOG.md", r"with the (\w+) sets", "key sets", "Unreleased")
    RELEASED = "## [Unreleased]\n\n## [1.0.2] - 2026-12-01\n\n- with the five sets\n"
    UNRELEASED = "## [Unreleased]\n\n- with the five sets\n\n## [1.0.2] - 2026-12-01\n"

    def test_the_count_in_the_unreleased_notes_is_checked(self):
        problems = run([self.CLAIM], {"key sets": 4}, {"CHANGELOG.md": self.UNRELEASED})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("'with the five sets'", problems[0])
        self.assertIn("4 key sets", problems[0])

    def test_a_matching_count_in_the_unreleased_notes_stays_quiet(self):
        text = "## [Unreleased]\n\n- with the four sets\n"
        self.assertEqual(run([self.CLAIM], {"key sets": 4}, {"CHANGELOG.md": text}), [])

    def test_the_same_sentence_under_a_dated_heading_is_not_checked(self):
        self.assertEqual(
            run([self.CLAIM], {"key sets": 4}, {"CHANGELOG.md": self.RELEASED}), []
        )

    def test_a_reworded_sentence_still_fails(self):
        text = "## [Unreleased]\n\n- holds every set to one tuple\n"
        problems = run([self.CLAIM], {"key sets": 4}, {"CHANGELOG.md": text})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no longer states key sets", problems[0])

    def test_a_shipped_copy_beside_the_unreleased_one_stays_quiet(self):
        text = (
            "## [Unreleased]\n\n- with the four sets\n\n"
            "## [1.0.2] - 2026-12-01\n\n- with the three sets\n"
        )
        self.assertEqual(run([self.CLAIM], {"key sets": 4}, {"CHANGELOG.md": text}), [])

    def test_a_missing_unreleased_heading_fails(self):
        text = "## [1.0.2] - 2026-12-01\n\n- with the four sets\n"
        problems = run([self.CLAIM], {"key sets": 4}, {"CHANGELOG.md": text})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no `## [Unreleased]` section", problems[0])


class Repository(unittest.TestCase):
    def test_measurements_cover_every_subject_in_the_claims(self):
        measured = check_counts.measure(check_counts.ROOT)
        claimed = {claim[2] for claim in check_counts.CLAIMS}
        self.assertEqual(sorted(claimed - set(measured)), [])

    def test_repository_claims_hold(self):
        measured = check_counts.measure(check_counts.ROOT)
        problems = check_counts.check(
            check_counts.CLAIMS,
            measured,
            lambda path: (check_counts.ROOT / path).read_text(encoding="utf-8"),
        )
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
