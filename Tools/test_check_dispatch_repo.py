#!/usr/bin/env python3
"""Self-test for Tools/check-dispatch-repo.py.

The check compares four hand-typed repository names with `GITHUB_REPOSITORY`: the
Worker's `OWNER` and `REPO` constants, the dispatch URL in the Worker's test,
`check-dispatcher.py`'s `DEFAULT_REPO`, and `check-workers-builds.py`'s `REPO`. Each way
a rename can leave one behind is pinned here against a throwaway tree, both with
`GITHUB_REPOSITORY` set and without it, so a later simplification that drops one of the
four places, or turns a failure into a note, fails this test.

    python3 Tools/test_check_dispatch_repo.py

Stdlib only. Nothing here reaches the network or writes outside a temporary directory.
"""

import contextlib
import importlib.util
import io
import pathlib
import shutil
import tempfile
import unittest

TOOL = pathlib.Path(__file__).resolve().parent / "check-dispatch-repo.py"
SPEC = importlib.util.spec_from_file_location("check_dispatch_repo", TOOL)
check_dispatch_repo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_dispatch_repo)

OWNER = "acme"
REPO = "widget"
SLUG = f"{OWNER}/{REPO}"


class CheckDispatchRepo(unittest.TestCase):
    def setUp(self):
        self.root = pathlib.Path(tempfile.mkdtemp(prefix="check-dispatch-repo-"))
        for target in (
            check_dispatch_repo.WORKER,
            check_dispatch_repo.TEST,
            check_dispatch_repo.DISPATCHER,
            check_dispatch_repo.WORKERS_BUILDS,
        ):
            self.write(OWNER, REPO, target)

    def tearDown(self):
        shutil.rmtree(self.root)

    def write(self, owner, name, target=check_dispatch_repo.WORKER):
        path = self.root / target
        path.parent.mkdir(parents=True, exist_ok=True)
        if target == check_dispatch_repo.WORKER:
            text = f'const OWNER = "{owner}";\nconst REPO = "{name}";\n'
        elif target == check_dispatch_repo.TEST:
            text = (
                "const url = "
                f'"https://api.github.com/repos/{owner}/{name}/actions/workflows/'
                'main-health-audit.yml/dispatches";\n'
            )
        elif target == check_dispatch_repo.DISPATCHER:
            text = f'DEFAULT_REPO = "{owner}/{name}"\n'
        else:
            text = f'REPO = "{owner}/{name}"\n'
        path.write_text(text, encoding="utf-8")

    def run_check(self, argv=(), environ=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_dispatch_repo.main(
                list(argv), environ={} if environ is None else environ, root=self.root
            )
        return code, out.getvalue(), err.getvalue()

    def test_a_consistent_tree_passes(self):
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 0, err)
        self.assertIn(SLUG, out)
        self.assertNotIn("FAIL", err)
        self.assertNotIn("note:", out)

    def test_a_worker_repo_that_differs_fails(self):
        self.write(OWNER, "widget-old")
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn("REPO", err)
        self.assertIn("widget-old", err)
        self.assertIn("GITHUB_REPOSITORY", err)
        self.assertIn('"widget"', err)

    def test_a_worker_owner_that_differs_fails(self):
        self.write("old-owner", REPO)
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn("OWNER", err)
        self.assertIn("old-owner", err)

    def test_a_test_url_that_differs_fails(self):
        self.write("old-owner", "widget-old", check_dispatch_repo.TEST)
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn(check_dispatch_repo.TEST, err)
        self.assertIn("old-owner/widget-old", err)
        self.assertIn(SLUG, err)

    def test_a_default_repo_that_differs_fails(self):
        self.write("old-owner", "widget-old", check_dispatch_repo.DISPATCHER)
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn(check_dispatch_repo.DISPATCHER, err)
        self.assertIn("DEFAULT_REPO", err)
        self.assertIn("old-owner/widget-old", err)

    def test_a_workers_builds_repo_that_differs_fails(self):
        self.write("old-owner", "widget-old", check_dispatch_repo.WORKERS_BUILDS)
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn(check_dispatch_repo.WORKERS_BUILDS, err)
        self.assertIn("REPO", err)
        self.assertIn("old-owner/widget-old", err)
        self.assertIn(SLUG, err)

    def test_without_github_repository_agreement_passes_with_a_note(self):
        code, out, err = self.run_check()
        self.assertEqual(code, 0, err)
        self.assertIn("note:", out)
        self.assertIn("GITHUB_REPOSITORY", out)

    def test_without_github_repository_disagreement_fails(self):
        self.write("old-owner", "widget-old", check_dispatch_repo.TEST)
        code, out, err = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("old-owner/widget-old", err)
        self.assertIn(SLUG, err)

    def test_without_github_repository_workers_builds_disagreement_fails(self):
        self.write("old-owner", "widget-old", check_dispatch_repo.WORKERS_BUILDS)
        code, out, err = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn(check_dispatch_repo.WORKERS_BUILDS, err)
        self.assertIn("old-owner/widget-old", err)
        self.assertIn(SLUG, err)

    def test_repo_option_compares_when_github_repository_is_unset(self):
        code, out, err = self.run_check(argv=("--repo", SLUG))
        self.assertEqual(code, 0, err)
        self.assertNotIn("note:", out)
        self.write("old-owner", "widget-old", check_dispatch_repo.DISPATCHER)
        code, out, err = self.run_check(argv=("--repo", SLUG))
        self.assertEqual(code, 1)
        self.assertIn("DEFAULT_REPO", err)

    def test_a_repo_option_without_a_slash_fails(self):
        code, out, err = self.run_check(argv=("--repo", "widget"))
        self.assertEqual(code, 1)
        self.assertIn("owner/name", err)

    def test_a_missing_worker_repo_constant_fails(self):
        (self.root / check_dispatch_repo.WORKER).write_text(
            'const OWNER = "acme";\n', encoding="utf-8"
        )
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn("REPO", err)

    def test_a_test_file_with_no_dispatch_url_fails(self):
        (self.root / check_dispatch_repo.TEST).write_text("// no url\n", encoding="utf-8")
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn(check_dispatch_repo.TEST, err)

    def test_a_default_repo_that_is_not_a_literal_fails(self):
        (self.root / check_dispatch_repo.DISPATCHER).write_text(
            'DEFAULT_REPO = os.environ.get("GITHUB_REPOSITORY")\n', encoding="utf-8"
        )
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn("DEFAULT_REPO", err)

    def test_a_workers_builds_file_with_no_repo_constant_fails(self):
        (self.root / check_dispatch_repo.WORKERS_BUILDS).write_text(
            "API = 'https://example.test'\n", encoding="utf-8"
        )
        code, out, err = self.run_check(environ={"GITHUB_REPOSITORY": SLUG})
        self.assertEqual(code, 1)
        self.assertIn(check_dispatch_repo.WORKERS_BUILDS, err)
        self.assertIn("REPO", err)


if __name__ == "__main__":
    unittest.main(verbosity=2)
