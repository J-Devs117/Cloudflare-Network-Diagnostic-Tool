#!/usr/bin/env python3
"""Test the account-id check offline, on the real tree and on trees built to drift.

The check holds two files together, and the fault it exists for is a copy of a 32-character
hex string edited on one side only. Nothing in a deploy or a dashboard visit says so, so the
rule is pinned here, case by case: the tree as it is, one README id standing in for another,
the key removed, the README left without the id, two ids where one is stale, the two
spellings of the value, a key indented under a table, an unindented key under a table
header, a root key with leading spaces, a value that is not an account id, a run of hex one
character too long to be one, and dashboard links with a stale id, a 33-character id, a
non-hex segment, or an empty segment.

`main` is held to its printed line and its status as well, because `Tools/run-tests.py`
reads only the status: a check that reported nothing and a check that found nothing have to
be told apart by what it prints.
"""

import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PINNED = "28812e930e353da2e817e82da88582f1"
OTHER = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"


def load(name, filename):
    """A tool beside this file, loaded by path because its name is not an identifier."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


account = load("check_worker_account", "check-worker-account.py")

CONFIG = f'name = "main-health-dispatch"\naccount_id = "{PINNED}"\n'
README = (
    "1. Select the account id `" + PINNED + "`.\n"
    "2. Open <https://dash.cloudflare.com/" + PINNED + "/workers/services/view/x>.\n"
    "`wrangler.toml` pins `account_id` to `" + PINNED + "`.\n"
)


class AgreementTest(unittest.TestCase):
    """What one config and one README say to each other."""

    def test_the_tree_as_it_is_passes(self):
        self.assertEqual(
            account.check(
                account.CONFIG.read_text(encoding="utf-8"),
                account.README.read_text(encoding="utf-8"),
            ),
            [],
        )

    def test_an_id_in_the_config_and_the_readme_agrees(self):
        self.assertEqual(account.check(CONFIG, README), [])

    def test_one_stale_id_in_the_readme_is_a_finding_at_its_line(self):
        stale = README.replace("`" + PINNED + "`", "`" + OTHER + "`", 1)
        findings = account.check(CONFIG, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{account.README_NAME}:1", findings[0])
        self.assertIn(OTHER, findings[0])
        self.assertIn(PINNED, findings[0])

    def test_a_linked_id_counts_like_a_quoted_one(self):
        # The entry link holds the id in its path, and a stale link opens the wrong
        # account's page whatever the prose beside it says.
        stale = README.replace(
            "dash.cloudflare.com/" + PINNED, "dash.cloudflare.com/" + OTHER
        )
        findings = account.check(CONFIG, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{account.README_NAME}:2", findings[0])

    def test_a_dashboard_link_with_a_33_character_id_is_a_finding(self):
        # Valid references on other lines must not mask a malformed account segment.
        text = README.replace(
            "dash.cloudflare.com/" + PINNED, "dash.cloudflare.com/" + PINNED + "a"
        )
        findings = account.check(CONFIG, text)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{account.README_NAME}:2", findings[0])
        self.assertIn(PINNED + "a", findings[0])
        self.assertIn(PINNED, findings[0])

    def test_a_dashboard_link_with_a_non_hex_segment_is_a_finding(self):
        text = README.replace(
            "dash.cloudflare.com/" + PINNED, "dash.cloudflare.com/not-an-account-id"
        )
        findings = account.check(CONFIG, text)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{account.README_NAME}:2", findings[0])
        self.assertIn("not-an-account-id", findings[0])

    def test_a_dashboard_link_with_an_empty_segment_is_a_finding(self):
        text = README.replace("dash.cloudflare.com/" + PINNED, "dash.cloudflare.com/")
        findings = account.check(CONFIG, text)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{account.README_NAME}:2", findings[0])
        self.assertIn("''", findings[0])

    def test_the_dashboard_link_segment_is_a_link_not_a_second_id(self):
        self.assertEqual(account.dashboard_links(README), [(2, PINNED)])
        self.assertEqual([line for line, _ in account.named(README)], [1, 3])

    def test_two_ids_where_one_differs_names_only_that_line(self):
        text = README + "A note naming `" + OTHER + "`.\n"
        findings = account.check(CONFIG, text)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{account.README_NAME}:4", findings[0])

    def test_a_config_with_no_key_is_a_finding(self):
        findings = account.check('name = "main-health-dispatch"\n', README)
        self.assertEqual(len(findings), 1)
        self.assertIn(account.CONFIG_NAME, findings[0])
        self.assertIn("pins no account_id", findings[0])

    def test_an_indented_key_belongs_to_a_table_and_is_not_read(self):
        # `wrangler` reads `account_id` at the top level; one under a table pins nothing.
        text = '[vars]\n  account_id = "' + PINNED + '"\n'
        self.assertIsNone(account.account_id(text))
        findings = account.check(text, README)
        self.assertIn("pins no account_id", findings[0])

    def test_an_unindented_key_under_a_table_header_is_not_read(self):
        # TOML scopes keys by table header, not by indentation.
        text = '[triggers]\naccount_id = "' + PINNED + '"\n'
        self.assertIsNone(account.account_id(text))
        findings = account.check(text, README)
        self.assertEqual(len(findings), 1)
        self.assertIn("pins no account_id", findings[0])

    def test_a_root_key_with_leading_spaces_is_read(self):
        text = '  account_id = "' + PINNED + '"\n[vars]\nother = 1\n'
        self.assertEqual(account.account_id(text), PINNED)
        self.assertEqual(account.check(text, README), [])

    def test_both_spellings_and_a_trailing_comment_are_read(self):
        for text in (
            "account_id = '" + PINNED + "'\n",
            'account_id = "' + PINNED + '"  # the Worker\'s account\n',
        ):
            self.assertEqual(account.account_id(text), PINNED)

    def test_a_value_that_is_not_an_account_id_is_a_finding(self):
        findings = account.check('account_id = "someone-elses-account"\n', README)
        self.assertEqual(len(findings), 1)
        self.assertIn("not a 32-character account id", findings[0])

    def test_a_readme_with_no_id_is_a_finding(self):
        findings = account.check(CONFIG, "1. Open the dashboard.\n")
        self.assertEqual(len(findings), 1)
        self.assertIn("names no account id", findings[0])

    def test_a_longer_run_of_hex_is_not_an_id(self):
        # 33 characters is not an account id, so it is not a second copy to compare.
        longer = "A note naming `" + PINNED + "a`.\n"
        self.assertEqual(account.named(longer), [])
        self.assertIn("names no account id", account.check(CONFIG, longer)[0])


class MainTest(unittest.TestCase):
    """What the command prints, and the status the suite reads."""

    def run_main(self, config_text, readme_text):
        """Run `main` against two files written to a temporary directory."""
        with tempfile.TemporaryDirectory() as folder:
            config = Path(folder) / "wrangler.toml"
            readme = Path(folder) / "README.md"
            config.write_text(config_text, encoding="utf-8")
            readme.write_text(readme_text, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = account.main(config=config, readme=readme)
            return code, out.getvalue()

    def test_a_tree_that_agrees_says_ok_and_exits_zero(self):
        code, text = self.run_main(CONFIG, README)
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("ok "), text)
        self.assertNotIn("finding", text)

    def test_a_tree_that_drifts_exits_one_and_names_the_count(self):
        code, text = self.run_main(CONFIG, README.replace(PINNED, OTHER, 1))
        self.assertEqual(code, 1)
        self.assertIn(f"{account.README_NAME}:1", text)
        self.assertIn("1 finding(s)", text)
        self.assertIn("pin one account id", text)

    def test_every_stale_copy_is_counted(self):
        code, text = self.run_main(CONFIG, README.replace(PINNED, OTHER))
        self.assertEqual(code, 1)
        self.assertIn("3 finding(s)", text)

    def test_the_real_tree_exits_zero(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = account.main()
        self.assertEqual(code, 0, out.getvalue())


if __name__ == "__main__":
    unittest.main()
