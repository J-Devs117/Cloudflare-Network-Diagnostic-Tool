#!/usr/bin/env python3
"""Test the secret-name check offline, on the real tree and on trees built to drift.

The check holds the Worker's code, its README and the two runbook notes that copy the
name by hand together, and the fault it exists for is one name edited on one side only.
Nothing in a deploy, a dashboard save or a cron says so: the Worker keeps throwing a line
naming a secret the README never gives, and a runbook note keeps naming a secret the
Worker no longer reads. The rule is therefore pinned here, case by case: the tree as it
is, a name changed in the prose, in a command and in the quoted error line, the name
dropped from that quote, a throw that names no secret, two throws of which only one does,
a README with no quote at all, a credential-shaped name that is not this secret, a
`secret put` command naming a suffixless, lowercase, quoted or continued name or no name
at all, a reworded error quote beside a correct one, each stale quote on its own, a bare
property reference, a reworded quote with that property, and a runbook note whose copy is
stale, one of its two copies stale, or missing.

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
DOC_NAME = "docs/Workers-Builds.md"


def load(name, filename):
    """A tool beside this file, loaded by path because its name is not an identifier."""
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = load("check_worker_secret", "check-worker-secret.py")
# The name the fixtures below are built around is the one the Worker's code reads, so a
# rename in `src/index.js` moves it here too and no copy is left to edit by hand.
BINDING_NAME = checker.binding_name(checker.CODE.read_text(encoding="utf-8"))
# A credential-shaped name that differs from the Worker's, kept distinct after a rename.
STALE_NAME = "STALE_NAME_" + BINDING_NAME

CODE = (
    "async function dispatch(env) {\n"
    "  const token = env." + BINDING_NAME + ";\n"
    "  if (!token) {\n"
    "    throw new Error(\n"
    '      "' + BINDING_NAME + ' is not set: add it with `npx wrangler secret put ' + BINDING_NAME + '`"\n'
    "    );\n"
    "  }\n"
    "}\n"
)
README = (
    "The Worker needs a GitHub token, stored as the secret `" + BINDING_NAME + "`.\n"
    "\n"
    "```sh\n"
    "npx wrangler secret put " + BINDING_NAME + "\n"
    "```\n"
    "\n"
    "A failed run shows `outcome: exception` with `" + BINDING_NAME + " is not set`.\n"
)
DOC = (
    "**The dispatch cron still throws the token error.**\n"
    "`main-health-dispatch` has no `" + BINDING_NAME + "` secret, so every run ends in an\n"
    "exception carrying `" + BINDING_NAME + " is not set`.\n"
)


class AgreementTest(unittest.TestCase):
    """What one Worker and one README say to each other."""

    def test_the_tree_as_it_is_passes(self):
        docs = [(name, path.read_text(encoding="utf-8")) for name, path in checker.DOCS]
        self.assertEqual(
            checker.check(
                checker.CODE.read_text(encoding="utf-8"),
                checker.README.read_text(encoding="utf-8"),
                docs,
            ),
            [],
        )

    def test_a_name_in_the_code_and_the_readme_agrees(self):
        self.assertEqual(checker.check(CODE, README), [])

    def test_a_second_binding_and_its_readme_name_pass(self):
        second = "WORKER_HEARTBEAT_SECRET"
        code = CODE.replace(
            "  const token = env." + BINDING_NAME + ";",
            "  const token = env." + BINDING_NAME + ";\n"
            "  const key = env." + second + ";",
        )
        readme = README.replace(
            "stored as the secret `" + BINDING_NAME + "`.",
            "stored as the secrets `" + BINDING_NAME + "` and `" + second + "`.",
        )
        self.assertEqual(checker.check(code, readme), [])

    def test_one_stale_name_in_the_prose_is_a_finding_at_its_line(self):
        stale = README.replace(BINDING_NAME, STALE_NAME, 1)
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:1", findings[0])
        self.assertIn(STALE_NAME, findings[0])
        self.assertIn(BINDING_NAME, findings[0])

    def test_a_quoted_error_line_with_another_name_is_one_finding(self):
        stale = README.replace("`" + BINDING_NAME + " is not set", "`" + STALE_NAME + " is not set")
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:7", findings[0])
        self.assertIn(STALE_NAME, findings[0])

    def test_a_quoted_error_line_without_the_name_is_a_finding(self):
        # The sentence the log carries names the secret; a quote of the rest of it
        # leaves a reader no name to look for.
        stale = README.replace("`" + BINDING_NAME + " is not set", "`is not set`")
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:7", findings[0])
        self.assertIn("is not set", findings[0])

    def test_a_reworded_quote_beside_a_correct_quote_is_a_finding(self):
        stale = README + "Another run shows `" + BINDING_NAME + " is missing`.\n"
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:8", findings[0])
        self.assertIn(BINDING_NAME + " is missing", findings[0])
        self.assertIn(BINDING_NAME + " is not set", findings[0])

    def test_each_stale_error_quote_has_its_own_finding(self):
        stale = README + (
            "Another run shows `" + BINDING_NAME + " is missing`.\n"
            "A third run shows `" + BINDING_NAME + " is absent`.\n"
        )
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 2)
        self.assertIn(f"{checker.README_NAME}:8", findings[0])
        self.assertIn(BINDING_NAME + " is missing", findings[0])
        self.assertIn(f"{checker.README_NAME}:9", findings[1])
        self.assertIn(BINDING_NAME + " is absent", findings[1])

    def test_an_env_property_reference_is_not_an_error_quote(self):
        text = README + "The Worker reads `env." + BINDING_NAME + "`.\n"
        self.assertEqual(checker.check(CODE, text), [])

    def test_a_reworded_env_quote_is_a_finding(self):
        stale = README + "Another run shows `env." + BINDING_NAME + " is missing`.\n"
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:8", findings[0])
        self.assertIn("env." + BINDING_NAME + " is missing", findings[0])
        self.assertIn(BINDING_NAME + " is not set", findings[0])

    def test_a_readme_with_no_quote_is_a_finding(self):
        unquoted = README.split("A failed run")[0]
        findings = checker.check(CODE, unquoted)
        self.assertEqual(len(findings), 1)
        self.assertIn("quotes no", findings[0])
        self.assertIn(BINDING_NAME, findings[0])

    def test_a_code_with_no_binding_is_one_finding(self):
        findings = checker.check("export default {};\n", README)
        self.assertEqual(len(findings), 1)
        self.assertIn(checker.CODE_NAME, findings[0])
        self.assertIn("reads no env", findings[0])

    def test_a_code_that_names_no_secret_in_a_throw_is_one_finding(self):
        code = CODE.replace(
            '"' + BINDING_NAME + " is not set: add it with `npx wrangler secret put " + BINDING_NAME + '`"',
            '"the token is not set"',
        )
        findings = checker.check(code, README)
        self.assertEqual(len(findings), 1)
        self.assertIn("throws no line naming " + BINDING_NAME, findings[0])

    def test_another_throw_ahead_of_the_token_guard_is_not_read(self):
        # A failed dispatch throws its own message, which names a workflow, not the
        # secret: the guard's message is the one a missing secret prints.
        code = CODE.replace(
            "async function dispatch(env) {",
            "async function dispatch(env) {\n"
            '  throw new Error("could not dispatch main-health-audit.yml on main");',
        )
        self.assertEqual(checker.check(code, README), [])

    def test_an_id_that_is_not_a_secret_name_is_not_compared(self):
        # `CLOUDFLARE_ACCOUNT_ID` has a name of its own and is not this checker.
        text = README + "No `CLOUDFLARE_ACCOUNT_ID` export is needed.\n"
        self.assertEqual(checker.check(CODE, text), [])

    def test_every_copy_of_the_right_name_passes(self):
        text = README + "`" + BINDING_NAME + "` is set and `wrangler secret list` shows it.\n"
        self.assertEqual(checker.check(CODE, text), [])

    def test_a_secret_put_command_with_an_unrelated_suffix_is_a_finding(self):
        # The argument is compared with the binding whatever shape it has.
        stale = README.replace("put " + BINDING_NAME, "put DISPATCH_CREDENTIAL")
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:4", findings[0])
        self.assertIn("DISPATCH_CREDENTIAL", findings[0])
        self.assertIn(BINDING_NAME, findings[0])

    def test_a_secret_put_command_in_lowercase_is_a_finding(self):
        stale = README.replace("put " + BINDING_NAME, "put " + BINDING_NAME.lower())
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:4", findings[0])
        self.assertIn(BINDING_NAME.lower(), findings[0])

    def test_a_secret_put_command_with_no_argument_is_not_compared(self):
        text = README + "`npx wrangler secret put` asks for the value on stdin.\n"
        self.assertEqual(checker.check(CODE, text), [])

    def test_a_quoted_secret_put_argument_is_compared(self):
        for quoted in ('"DISPATCH_CREDENTIAL"', "'DISPATCH_CREDENTIAL'"):
            stale = README.replace("put " + BINDING_NAME, "put " + quoted)
            findings = checker.check(CODE, stale)
            self.assertEqual(len(findings), 1)
            self.assertIn(f"{checker.README_NAME}:4", findings[0])
            self.assertIn("DISPATCH_CREDENTIAL", findings[0])

    def test_a_quoted_right_argument_passes(self):
        for quoted in ('"' + BINDING_NAME + '"', "'" + BINDING_NAME + "'"):
            text = README.replace("put " + BINDING_NAME, "put " + quoted)
            self.assertEqual(checker.check(CODE, text), [])

    def test_a_continued_secret_put_command_passes(self):
        text = README.replace(
            "npx wrangler secret put " + BINDING_NAME,
            "npx wrangler secret put \\\n  " + BINDING_NAME,
        )
        self.assertEqual(checker.check(CODE, text), [])

    def test_a_continued_secret_put_command_with_a_wrong_name_is_a_finding(self):
        stale = README.replace(
            "npx wrangler secret put " + BINDING_NAME,
            "npx wrangler secret put \\\n  DISPATCH_CREDENTIAL",
        )
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:4", findings[0])
        self.assertIn("DISPATCH_CREDENTIAL", findings[0])

    def test_a_continued_quoted_wrong_argument_is_a_finding(self):
        stale = README.replace(
            "npx wrangler secret put " + BINDING_NAME,
            'npx wrangler secret put \\\n  "DISPATCH_CREDENTIAL"',
        )
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{checker.README_NAME}:4", findings[0])
        self.assertIn("DISPATCH_CREDENTIAL", findings[0])

    def test_a_stale_secret_put_command_in_a_doc_is_a_finding(self):
        doc = DOC + "Run `npx wrangler secret put DISPATCH_CREDENTIAL` to fix it.\n"
        findings = checker.check(CODE, README, [(DOC_NAME, doc)])
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{DOC_NAME}:4", findings[0])
        self.assertIn("DISPATCH_CREDENTIAL", findings[0])

    def test_a_quoted_continued_secret_put_command_in_a_doc_is_compared(self):
        doc = DOC + (
            "Run `npx wrangler secret put \\\n  \"DISPATCH_CREDENTIAL\"` to fix it.\n"
        )
        findings = checker.check(CODE, README, [(DOC_NAME, doc)])
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{DOC_NAME}:4", findings[0])
        self.assertIn("DISPATCH_CREDENTIAL", findings[0])

    def test_a_continued_quoted_right_argument_in_a_doc_passes(self):
        doc = DOC + (
            "Run `npx wrangler secret put \\\n  \"" + BINDING_NAME + "\"` to fix it.\n"
        )
        self.assertEqual(checker.check(CODE, README, [(DOC_NAME, doc)]), [])

    def test_two_stale_copies_are_two_findings_in_line_order(self):
        stale = README.replace(BINDING_NAME, STALE_NAME)
        findings = checker.check(CODE, stale)
        self.assertEqual(len(findings), 3)
        self.assertIn(f"{checker.README_NAME}:1", findings[0])
        self.assertIn(f"{checker.README_NAME}:4", findings[1])
        self.assertIn(f"{checker.README_NAME}:7", findings[2])

    def test_a_doc_naming_the_secret_twice_passes(self):
        self.assertEqual(checker.check(CODE, README, [(DOC_NAME, DOC)]), [])

    def test_a_stale_name_in_a_doc_is_a_finding_at_each_line(self):
        stale = DOC.replace(BINDING_NAME, STALE_NAME)
        findings = checker.check(CODE, README, [(DOC_NAME, stale)])
        self.assertEqual(len(findings), 2)
        self.assertIn(f"{DOC_NAME}:2", findings[0])
        self.assertIn(f"{DOC_NAME}:3", findings[1])
        self.assertIn(STALE_NAME, findings[0])
        self.assertIn(BINDING_NAME, findings[0])

    def test_one_stale_name_in_a_doc_leaves_the_good_copy_passing(self):
        stale = DOC.replace(BINDING_NAME, STALE_NAME, 1)
        findings = checker.check(CODE, README, [(DOC_NAME, stale)])
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{DOC_NAME}:2", findings[0])
        self.assertIn(STALE_NAME, findings[0])

    def test_a_doc_with_no_name_is_a_finding(self):
        findings = checker.check(CODE, README, [(DOC_NAME, "No secret is set here.\n")])
        self.assertEqual(len(findings), 1)
        self.assertIn(f"{DOC_NAME} names no {BINDING_NAME}", findings[0])

    def test_a_credential_in_a_paragraph_naming_no_worker_is_left_alone(self):
        # Part G's `API_TOKEN` is a placeholder for the Cloudflare API, not this secret.
        other = "Part G calls the API with `Bearer <API_TOKEN>`.\n"
        self.assertEqual(checker.check(CODE, README, [(DOC_NAME, DOC + "\n" + other)]), [])


class MainTest(unittest.TestCase):
    """What the command prints, and the status the suite reads."""

    def run_main(self, code_text, readme_text, doc_text=DOC):
        """Run `main` against three files written to a temporary directory."""
        with tempfile.TemporaryDirectory() as folder:
            code = Path(folder) / "index.js"
            readme = Path(folder) / "README.md"
            doc = Path(folder) / "Workers-Builds.md"
            code.write_text(code_text, encoding="utf-8")
            readme.write_text(readme_text, encoding="utf-8")
            doc.write_text(doc_text, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = checker.main(code=code, readme=readme, docs=[(DOC_NAME, doc)])
            return status, out.getvalue()

    def test_a_tree_that_agrees_says_ok_and_exits_zero(self):
        status, text = self.run_main(CODE, README)
        self.assertEqual(status, 0)
        self.assertTrue(text.startswith("ok "), text)
        self.assertNotIn("finding", text)

    def test_a_tree_that_drifts_exits_one_and_names_the_count(self):
        status, text = self.run_main(CODE, README.replace(BINDING_NAME, STALE_NAME, 1))
        self.assertEqual(status, 1)
        self.assertIn(f"{checker.README_NAME}:1", text)
        self.assertIn("1 finding(s)", text)
        self.assertIn("must be the name", text)

    def test_a_doc_that_drifts_exits_one_and_names_the_doc_line(self):
        status, text = self.run_main(CODE, README, DOC.replace(BINDING_NAME, STALE_NAME, 1))
        self.assertEqual(status, 1)
        self.assertIn(f"{DOC_NAME}:2", text)
        self.assertIn("1 finding(s)", text)

    def test_the_real_tree_exits_zero(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = checker.main()
        self.assertEqual(status, 0, out.getvalue())
        self.assertIn("and 2 docs", out.getvalue())


if __name__ == "__main__":
    unittest.main()
