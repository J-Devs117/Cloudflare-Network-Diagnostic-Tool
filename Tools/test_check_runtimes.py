#!/usr/bin/env python3
"""Self-test for the rules in Tools/check-runtimes.py.

The matrix and the README's stated minimums have to stay in step, and neither breaks
loudly on its own: a workflow naming any runtimes is valid YAML, and a README edit is
just prose. Every rule is pinned here both ways — a matrix that drops the minimum, a
setup step that hardcodes a version, an unquoted `3.10` or a README that stops stating
a minimum must each fail, and a matrix that covers both minimums must stay quiet. The
Copilot setup is held to the same choices: a pair no leg runs, a pair split across two
legs, or a setup step that disappears must fail, and a pair one leg runs must stay quiet.
The shared checks are held the same way: the `core-checks` legs must include the README's
minimums as one pair, or the six checks never run on the floor, `core-checks` must take the
legs by alias rather than carrying a copy — a copy parses as an equal but separate list, so
the rule reads identity, and one test parses a real anchor to show PyYAML returns one object
— and `macos.yml` must ask `core-checks.yml` for a pair one of those legs runs, because the
scheduled macOS run is the only one outside the gate. The pins are held the same way in
`ci.yml` and in `verify-release.yml`: an action more than one job uses must be written
once and aliased, since a copy parses as an equal but separate string — and a copy that
keeps the same SHA passes every comparison of values, so the alias itself is what the
rule reads — and every other workflow pinning an action `ci.yml` pins — `core-checks.yml`
and `release.yml` included, with the set read from `ci.yml` rather than listed, so
`actions/upload-artifact` and any pin added later is compared — must pin the commit
`ci.yml` pins, or a bump reaching one file leaves it on an action no CI run tested.
`codeql.yml`'s `init` and `analyze` steps are held to one commit too: the two actions are
released together, so a pair on two releases reads as two sound pins and fails the run.
`Tools/check-pins.py` compares the pair as well, and this rule is the offline one.
So is the PyYAML pin both workflows carry by hand, which its comment claims ci.yml owns,
and every other hand-typed copy of it, found by scanning the tree for PyYAML installs:
whatever a doc or a tool message states must be the version ci.yml installs, a command
that names PyYAML with no pin at all fails too, whether it runs an install command or
sits on a requirements-style line of its own, and a file written later is picked up
without anything being added to a list. The changelog is the exception: it records what
each version shipped with, so its text is never compared.

    python3 Tools/test_check_runtimes.py

Stdlib only; the tool imports PyYAML inside main(), so this runs without it.
"""

import contextlib
import importlib.util
import io
import pathlib
import shutil
import tempfile
import unittest

try:  # the rest of this file runs without PyYAML; one class parses real YAML when it can
    import yaml
except ModuleNotFoundError:  # pragma: no cover - exercised on a stdlib-only interpreter
    yaml = None

TOOL = pathlib.Path(__file__).resolve().parent / "check-runtimes.py"
SPEC = importlib.util.spec_from_file_location("check_runtimes", TOOL)
check_runtimes = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_runtimes)

PROMISED = {"node": "18", "python": "3.8"}


def leg(node, python, name="leg"):
    return {"name": name, "node": node, "python": python}


def job(*legs, node=check_runtimes.MATRIX_NODE, python=check_runtimes.MATRIX_PYTHON, drop=None):
    steps = [
        {"uses": "actions/setup-node@0d9bb1b1a5b0e5e0a0d0c0b0a090807060504030", "with": {"node-version": node}},
        {"uses": "actions/setup-python@0d9bb1b1a5b0e5e0a0d0c0b0a090807060504030", "with": {"python-version": python}},
    ]
    if drop:
        steps = [step for step in steps if not step["uses"].startswith(drop)]
    return {"strategy": {"matrix": {"include": list(legs)}}, "steps": steps}


def copilot(node="20", python="3.12", drop=None):
    steps = [
        {"uses": "actions/checkout@0d9bb1b1a5b0e5e0a0d0c0b0a090807060504030"},
        {"uses": "actions/setup-node@0d9bb1b1a5b0e5e0a0d0c0b0a090807060504030", "with": {"node-version": node}},
        {"uses": "actions/setup-python@0d9bb1b1a5b0e5e0a0d0c0b0a090807060504030", "with": {"python-version": python}},
    ]
    if drop:
        steps = [step for step in steps if not step["uses"].startswith(drop)]
    return {"jobs": {check_runtimes.COPILOT_JOB: {"runs-on": "ubuntu-latest", "steps": steps}}}


def scripts(*runs):
    return {"jobs": {"validate": {"steps": [{"run": run} for run in runs]}}}


class Base(unittest.TestCase):
    def setUp(self):
        check_runtimes.problems.clear()

    def failures(self, promised, value):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check(promised, value)
        return check_runtimes.problems

    def assert_sound(self, promised, value):
        self.assertEqual(self.failures(promised, value), [])

    def assert_fails(self, promised, value, expected):
        problems = self.failures(promised, value)
        self.assertTrue(problems, "expected a failure")
        self.assertTrue(
            any(expected in problem for problem in problems),
            f"{expected!r} not in {problems}",
        )


class Minimums(Base):
    def test_readme_requirement_bullet(self):
        text = "# Tool\n\n## Requirements\n\n- Node.js 18+ **or** Python 3.8+ (either one)\n"
        self.assertEqual(check_runtimes.minimums(text), {"node": "18", "python": "3.8"})

    def test_patch_version_and_spacing(self):
        text = "## Requirements\n\n- Node.js 20.11+ or Python 3.12.1+\n"
        self.assertEqual(check_runtimes.minimums(text), {"node": "20.11", "python": "3.12.1"})

    def test_missing_python_minimum(self):
        text = "## Requirements\n\n- Node.js 18+\n"
        self.assertEqual(check_runtimes.minimums(text), {"node": "18", "python": None})

    def test_minimum_outside_the_requirements_section_is_ignored(self):
        text = "## Requirements\n\n- Node.js 18+\n\n## Checks\n\nPython 3.8+ is enough.\n"
        self.assertEqual(check_runtimes.minimums(text), {"node": "18", "python": None})

    def test_readme_without_the_section(self):
        self.assertEqual(check_runtimes.minimums("# Tool\n"), {"node": None, "python": None})


class Legs(Base):
    def test_include_matrix(self):
        self.assertEqual(check_runtimes.legs(job(leg("18", "3.8"))), [leg("18", "3.8")])

    def test_matrix_without_include(self):
        self.assertEqual(check_runtimes.legs({"strategy": {"matrix": {"node": ["18"]}}}), [])

    def test_job_without_strategy(self):
        self.assertEqual(check_runtimes.legs({}), [])


class Coverage(Base):
    def test_one_leg_covering_both_minimums(self):
        self.assert_sound(PROMISED, job(leg("18", "3.8")))

    def test_both_minimums_covered_on_separate_legs(self):
        self.assert_sound(PROMISED, job(leg("20", "3.12"), leg("18", "3.8")))

    def test_missing_node_minimum(self):
        self.assert_fails(PROMISED, job(leg("20", "3.12")), "no validate leg runs Node 18")

    def test_missing_python_minimum(self):
        self.assert_fails(PROMISED, job(leg("18", "3.12")), "no validate leg runs Python 3.8")

    def test_no_legs_at_all(self):
        self.assert_fails(PROMISED, job(), "no strategy.matrix.include legs")

    def test_readme_without_a_minimum(self):
        self.assert_fails({"node": None, "python": "3.8"}, job(leg("18", "3.8")), "README.md no longer states a Node minimum")


class LegShape(Base):
    def test_leg_without_python(self):
        self.assert_fails(PROMISED, job({"name": "leg", "node": "18"}), "python must be a quoted version string")

    def test_unquoted_float_version(self):
        self.assert_fails(PROMISED, job(leg("18", 3.8)), "python must be a quoted version string")

    def test_version_that_is_not_a_version(self):
        self.assert_fails(PROMISED, job(leg("18.x", "3.8")), "node is not a version")

    def test_leg_that_is_not_a_mapping(self):
        self.assert_fails(PROMISED, job("18/3.8"), "must be a mapping with node and python")


class SetupWiring(Base):
    def test_hardcoded_node_version(self):
        self.assert_fails(PROMISED, job(leg("18", "3.8"), node="20"), "so the matrix versions are not the ones installed")

    def test_hardcoded_python_version(self):
        self.assert_fails(PROMISED, job(leg("18", "3.8"), python="3.12"), "so the matrix versions are not the ones installed")

    def test_missing_setup_python_step(self):
        self.assert_fails(PROMISED, job(leg("18", "3.8"), drop="actions/setup-python"), "no step using actions/setup-python")


def core_workflow(*legs):
    return {
        "jobs": {
            check_runtimes.CORE_JOB: {
                "uses": "./.github/workflows/core-checks.yml",
                "strategy": {"matrix": {"include": list(legs)}},
            }
        }
    }


def macos_workflow(node="20", python="3.12", uses="./.github/workflows/core-checks.yml",
                   with_inputs=True):
    job = {"uses": uses}
    if with_inputs:
        job["with"] = {
            "runner": "macos-latest",
            "node-version": node,
            "python-version": python,
        }
    return {"jobs": {"checks": job}}


CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1"
SETUP_NODE = "actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0"
SETUP_PYTHON = "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0"
# The same actions at the release before: the SHAs a drift test pins.
OLDER_CHECKOUT = "actions/checkout@0000000000000000000000000000000000000000 # v7.0.0"
OLDER_SETUP_NODE = "actions/setup-node@3333333333333333333333333333333333333333 # v7.1.0"
OLDER_SETUP_PYTHON = "actions/setup-python@1111111111111111111111111111111111111111 # v7.0.0"
# A pin outside the three the rule used to name, so the set read from ci.yml is exercised.
UPLOAD = "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2"
OLDER_UPLOAD = "actions/upload-artifact@9999999999999999999999999999999999999999 # v7.0.0"
# CodeQL's two steps, which must carry one commit because the actions ship together.
CODEQL_INIT = "github/codeql-action/init@915412ff23e8b7659517e607487dbeae018f2934 # v4.39.5"
CODEQL_ANALYZE = "github/codeql-action/analyze@915412ff23e8b7659517e607487dbeae018f2934 # v4.39.5"
OLDER_CODEQL_ANALYZE = (
    "github/codeql-action/analyze@aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa # v4.39.4"
)


def copy_of(text):
    """An equal string that is a different object, which is how a repeated pin parses."""
    return "".join([text[:-1], text[-1]])


def ci_pins(checkout=CHECKOUT, setup_python=SETUP_PYTHON, setup_node=SETUP_NODE, upload=None):
    validate = [
        {"uses": checkout},
        {"uses": setup_node},
        {"uses": setup_python},
    ]
    if upload is not None:
        validate.append({"uses": upload})
    return {
        "jobs": {
            "validate": {"steps": validate},
            "package": {
                "steps": [
                    {"uses": checkout},
                    {"uses": setup_python},
                    {"uses": setup_node},
                ]
            },
        }
    }


def workflow_with(*uses):
    """A one-job workflow carrying the given `uses` strings, like the other files."""
    return {"jobs": {"checks": {"steps": [{"uses": value} for value in uses]}}}


def pin_problems(ci, *others):
    """`check_pins` over ci.yml plus the given (label, workflow) pairs."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        check_runtimes.check_pins(ci, [("ci.yml", ci), *others])
    return check_runtimes.problems


def verifier(checkout=CHECKOUT, windows_checkout=None, setup_python=SETUP_PYTHON, extra=None):
    """verify-release.yml shaped like the real one: two jobs sharing two actions."""
    windows = checkout if windows_checkout is None else windows_checkout
    # Separate steps sharing the same `uses` strings, which is what an alias parses as.
    linux = [{"uses": checkout}, {"uses": setup_python}]
    other = [{"uses": windows}, {"uses": setup_python}]
    if extra is not None:
        # The same object in both jobs, so only the ci.yml half of the rule can fire.
        linux.append(extra)
        other.append(extra)
    return {"jobs": {"verify": {"steps": linux}, "verify-windows": {"steps": other}}}


class VerifyReleasePins(Base):
    """verify-release.yml must alias its repeated pins and pin ci.yml's commits."""

    def failures(self, workflow, ci=None):
        return pin_problems(
            ci_pins() if ci is None else ci, ("verify-release.yml", workflow)
        )

    def test_aliased_pins_shared_with_ci_pass(self):
        self.assertEqual(self.failures(verifier()), [])

    def test_a_copied_checkout_fails(self):
        problems = self.failures(verifier(windows_checkout=copy_of(CHECKOUT)))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("verify-windows job writes its own actions/checkout pin", problems[0])
        self.assertIn("the one written once in the verify job", problems[0])

    def test_a_copy_that_already_differs_fails(self):
        # Both faults are real and each says something the other does not: the copy is what
        # lets the two jobs drift, and the value it carries is already a commit CI never ran.
        problems = self.failures(verifier(windows_checkout=OLDER_CHECKOUT))
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("verify-windows job writes its own actions/checkout pin", problems[0])
        self.assertIn("verify-release.yml pins actions/checkout to 0000000", problems[1])

    def test_a_copied_python_setup_fails(self):
        workflow = verifier()
        workflow["jobs"]["verify-windows"]["steps"][1]["uses"] = copy_of(SETUP_PYTHON)
        problems = self.failures(workflow)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("writes its own actions/setup-python pin", problems[0])

    def test_a_checkout_commit_ci_does_not_pin_fails(self):
        problems = self.failures(verifier(), ci_pins(checkout=OLDER_CHECKOUT))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "verify-release.yml pins actions/checkout to 3d3c42e5", problems[0]
        )
        self.assertIn("ci.yml pins 0000000", problems[0])

    def test_a_python_commit_ci_does_not_pin_fails(self):
        problems = self.failures(verifier(), ci_pins(setup_python=OLDER_SETUP_PYTHON))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "verify-release.yml pins actions/setup-python to 6d4fd22b", problems[0]
        )
        self.assertIn("ci.yml pins 1111111", problems[0])

    def test_a_copied_pin_in_ci_fails(self):
        # The gap this rule had to close: a copy that keeps the same SHA, which no
        # comparison of values can see.
        ci = ci_pins()
        ci["jobs"]["package"]["steps"][0]["uses"] = copy_of(CHECKOUT)
        problems = self.failures(verifier(), ci)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml's package job writes its own actions/checkout pin", problems[0])
        self.assertIn("the one written once in the validate job", problems[0])

    def test_a_copied_pin_in_ci_that_already_differs_fails(self):
        ci = ci_pins()
        ci["jobs"]["package"]["steps"][0]["uses"] = OLDER_CHECKOUT
        problems = self.failures(verifier(), ci)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml's package job writes its own actions/checkout pin", problems[0])

    def test_a_copied_python_setup_in_ci_fails(self):
        ci = ci_pins()
        ci["jobs"]["package"]["steps"][1]["uses"] = copy_of(SETUP_PYTHON)
        problems = self.failures(verifier(), ci)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml's package job writes its own actions/setup-python pin", problems[0])

    def test_an_action_ci_does_not_pin_is_left_to_the_audit(self):
        extra = {"uses": "actions/github-script@2222222222222222222222222222222222222222"}
        self.assertEqual(self.failures(verifier(extra=extra)), [])

    def test_a_workflow_without_pins_fails(self):
        problems = self.failures({"jobs": {"verify": {"steps": [{"run": "true"}]}}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("pins no action, so no pin is shared", problems[0])


class OtherWorkflowPins(Base):
    """Every other workflow pinning an action ci.yml pins must pin its commit."""

    def test_matching_workflows_pass(self):
        self.assertEqual(
            pin_problems(
                ci_pins(),
                ("core-checks.yml", workflow_with(CHECKOUT, SETUP_NODE, SETUP_PYTHON)),
                ("release.yml", workflow_with(CHECKOUT, SETUP_PYTHON)),
                ("verify-release.yml", verifier()),
            ),
            [],
        )

    def test_a_stale_checkout_in_core_checks_fails(self):
        problems = pin_problems(
            ci_pins(),
            ("core-checks.yml", workflow_with(OLDER_CHECKOUT, SETUP_NODE, SETUP_PYTHON)),
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("core-checks.yml pins actions/checkout to 0000000", problems[0])
        self.assertIn("ci.yml pins 3d3c42e5", problems[0])

    def test_a_stale_python_in_release_fails(self):
        problems = pin_problems(
            ci_pins(), ("release.yml", workflow_with(CHECKOUT, OLDER_SETUP_PYTHON))
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("release.yml pins actions/setup-python to 1111111", problems[0])

    def test_a_stale_node_in_another_workflow_fails(self):
        problems = pin_problems(
            ci_pins(), ("security-scan.yml", workflow_with(CHECKOUT, OLDER_SETUP_NODE))
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("security-scan.yml pins actions/setup-node to 3333333", problems[0])

    def test_every_stale_workflow_is_named(self):
        problems = pin_problems(
            ci_pins(),
            ("core-checks.yml", workflow_with(OLDER_CHECKOUT)),
            ("release.yml", workflow_with(OLDER_CHECKOUT)),
        )
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("core-checks.yml", problems[0])
        self.assertIn("release.yml", problems[1])

    def test_two_stale_copies_in_one_workflow_fail_once(self):
        workflow = {
            "jobs": {
                "one": {"steps": [{"uses": OLDER_CHECKOUT}]},
                "two": {"steps": [{"uses": OLDER_CHECKOUT}]},
            }
        }
        problems = pin_problems(ci_pins(), ("release.yml", workflow))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("release.yml pins actions/checkout", problems[0])

    def test_an_action_ci_does_not_pin_is_left_to_the_audit(self):
        upload = "actions/upload-artifact@4444444444444444444444444444444444444444 # v7.0.0"
        self.assertEqual(
            pin_problems(ci_pins(), ("release.yml", workflow_with(CHECKOUT, upload))),
            [],
        )

    def test_a_workflow_without_a_shared_action_is_ignored(self):
        codeql = "github/codeql-action/init@5555555555555555555555555555555555555555 # v4"
        self.assertEqual(pin_problems(ci_pins(), ("codeql.yml", workflow_with(codeql))), [])

    def test_ci_moves_the_expected_commit(self):
        # Nothing is hardcoded: the rule compares against whatever ci.yml pins.
        ci = ci_pins(checkout=OLDER_CHECKOUT)
        self.assertEqual(
            pin_problems(ci, ("core-checks.yml", workflow_with(OLDER_CHECKOUT))), []
        )

    def test_an_action_added_to_ci_is_compared_without_a_list(self):
        cache = "actions/cache@6666666666666666666666666666666666666666 # v4.0.0"
        older = "actions/cache@7777777777777777777777777777777777777777 # v3.0.0"
        problems = pin_problems(
            ci_pins(upload=cache), ("release.yml", workflow_with(older))
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("release.yml pins actions/cache to 7777777", problems[0])
        self.assertIn("ci.yml pins 6666666", problems[0])

    def test_a_stale_upload_artifact_fails(self):
        problems = pin_problems(
            ci_pins(upload=UPLOAD), ("release.yml", workflow_with(OLDER_UPLOAD))
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("release.yml pins actions/upload-artifact to 9999999", problems[0])
        self.assertIn("ci.yml pins cf430e0", problems[0])

    def test_a_matching_upload_artifact_passes(self):
        self.assertEqual(
            pin_problems(ci_pins(upload=UPLOAD), ("release.yml", workflow_with(UPLOAD))), []
        )

    def test_an_action_ci_pins_that_nobody_else_uses_is_not_a_failure(self):
        self.assertEqual(
            pin_problems(ci_pins(upload=UPLOAD), ("core-checks.yml", workflow_with(CHECKOUT))),
            [],
        )

    def test_ci_without_any_action_pin_fails(self):
        ci = {"jobs": {"validate": {"steps": [{"run": "true"}]}}}
        problems = pin_problems(ci, ("core-checks.yml", workflow_with(CHECKOUT)))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml pins no action", problems[0])

    def test_no_other_workflow_pinning_an_action_is_not_a_failure(self):
        ci = ci_pins()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_pins(ci, [("ci.yml", ci), ("quiet.yml", workflow_with())])
        self.assertEqual(check_runtimes.problems, [])
        self.assertIn("no other workflow pins an action ci.yml pins", output.getvalue())


class CodeqlPair(Base):
    """codeql.yml's init and analyze steps must pin one commit."""

    def failures(self, workflow):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_codeql_pair(workflow)
        return check_runtimes.problems

    def test_a_matching_pair_passes(self):
        self.assertEqual(self.failures(workflow_with(CODEQL_INIT, CODEQL_ANALYZE)), [])

    def test_an_analyze_step_behind_fails(self):
        problems = self.failures(workflow_with(CODEQL_INIT, OLDER_CODEQL_ANALYZE))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("more than one commit", problems[0])
        self.assertIn("init: 915412ff", problems[0])
        self.assertIn("analyze: aaaaaaaa", problems[0])

    def test_a_missing_analyze_step_fails(self):
        problems = self.failures(workflow_with(CODEQL_INIT))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pin github/codeql-action/analyze", problems[0])

    def test_a_missing_init_step_fails(self):
        problems = self.failures(workflow_with(CODEQL_ANALYZE))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pin github/codeql-action/init", problems[0])

    def test_two_analyze_steps_on_different_commits_fail(self):
        problems = self.failures(
            workflow_with(CODEQL_INIT, CODEQL_ANALYZE, OLDER_CODEQL_ANALYZE)
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("analyze: 915412ff", problems[0])
        self.assertIn("aaaaaaaa", problems[0])

    def test_an_unrelated_codeql_action_is_ignored(self):
        sarif = "github/codeql-action/upload-sarif@915412ff23e8b7659517e607487dbeae018f2934 # v4.39.5"
        self.assertEqual(
            self.failures(workflow_with(CODEQL_INIT, CODEQL_ANALYZE, sarif)), []
        )

    def test_a_workflow_without_either_step_fails(self):
        problems = self.failures(workflow_with(CHECKOUT))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pin github/codeql-action/init", problems[0])

    def test_a_missing_workflow_fails(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("codeql.yml is missing", problems[0])

    @unittest.skipUnless(yaml, "PyYAML is needed to parse the real workflow")
    def test_the_real_codeql_pair_shares_a_commit(self):
        path = (
            check_runtimes.ROOT
            / ".github"
            / "workflows"
            / check_runtimes.CODEQL_WORKFLOW
        )
        self.assertEqual(
            self.failures(yaml.safe_load(path.read_text(encoding="utf-8"))), []
        )


class CoreLegs(Base):
    """The shared checks must include the README floor pair as one leg."""

    def failures(self, promised, workflow):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_core_legs(promised, workflow)
        return check_runtimes.problems

    def test_floor_pair_alone_passes(self):
        self.assertEqual(self.failures(PROMISED, core_workflow(leg("18", "3.8"))), [])

    def test_floor_pair_beside_another_leg_passes(self):
        self.assertEqual(
            self.failures(
                PROMISED, core_workflow(leg("20", "3.12"), leg("18", "3.8"))
            ),
            [],
        )

    def test_missing_floor_leg_fails(self):
        problems = self.failures(PROMISED, core_workflow(leg("20", "3.12")))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no core-checks leg runs Node 18 with Python 3.8", problems[0])
        self.assertIn("20/3.12", problems[0])

    def test_floor_split_across_two_legs_fails(self):
        problems = self.failures(
            PROMISED, core_workflow(leg("18", "3.12"), leg("20", "3.8"))
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no core-checks leg runs Node 18 with Python 3.8", problems[0])

    def test_no_legs_fails(self):
        problems = self.failures(PROMISED, core_workflow())
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no core-checks strategy.matrix.include legs", problems[0])

    def test_a_readme_without_a_minimum_is_left_to_the_other_rule(self):
        self.assertEqual(
            self.failures({"node": None, "python": None}, core_workflow(leg("20", "3.12"))),
            [],
        )


def leg_workflow(leg_list, shared=True):
    """A workflow whose two jobs carry the same legs, either aliased or copied."""
    core_list = leg_list if shared else [dict(item) for item in leg_list]
    return {
        "jobs": {
            "validate": {"strategy": {"matrix": {"include": leg_list}}, "steps": []},
            "core-checks": {
                "uses": "./.github/workflows/core-checks.yml",
                "strategy": {"matrix": {"include": core_list}},
            },
        }
    }


class SharedLegs(Base):
    """core-checks must alias validate's leg list, not carry its own copy."""

    def failures(self, workflow):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_shared_legs(workflow)
        return check_runtimes.problems

    def test_the_alias_passes(self):
        self.assertEqual(
            self.failures(leg_workflow([leg("20", "3.12"), leg("18", "3.8")])), []
        )

    def test_a_copy_fails(self):
        problems = self.failures(
            leg_workflow([leg("20", "3.12"), leg("18", "3.8")], shared=False)
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("carries its own copy of the legs", problems[0])
        self.assertIn("include: *legs", problems[0])

    def test_a_copy_that_already_differs_fails(self):
        problems = self.failures(
            {
                "jobs": {
                    "validate": {
                        "strategy": {
                            "matrix": {"include": [leg("20", "3.12"), leg("18", "3.8")]}
                        }
                    },
                    "core-checks": {
                        "uses": "./.github/workflows/core-checks.yml",
                        "strategy": {"matrix": {"include": [leg("20", "3.12")]}},
                    },
                }
            }
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("carries its own copy of the legs", problems[0])

    def test_a_missing_matrix_is_left_to_its_own_rule(self):
        # Neither side having legs is its own rule's failure, not a copy.
        self.assertEqual(
            self.failures(
                {
                    "jobs": {
                        "validate": {
                            "strategy": {"matrix": {"include": [leg("20", "3.12")]}}
                        },
                        "core-checks": {"uses": "./.github/workflows/core-checks.yml"},
                    }
                }
            ),
            [],
        )
        self.assertEqual(self.failures({
            "jobs": {
                "validate": {"steps": []},
                "core-checks": {
                    "uses": "./.github/workflows/core-checks.yml",
                    "strategy": {"matrix": {"include": [leg("20", "3.12")]}},
                },
            }
        }), [])


@unittest.skipUnless(yaml, "PyYAML is needed to parse an anchor")
class AliasParsing(Base):
    """A real anchor and its alias come back as one object, which is what the rule reads."""

    ANCHORED = """
jobs:
  validate:
    strategy:
      matrix:
        include: &legs
          - name: Node 20, Python 3.12
            node: '20'
            python: '3.12'
  core-checks:
    uses: ./.github/workflows/core-checks.yml
    strategy:
      matrix:
        include: *legs
"""

    COPIED = ANCHORED.replace(
        "        include: *legs",
        "        include:\n"
        "          - name: Node 20, Python 3.12\n"
        "            node: '20'\n"
        "            python: '3.12'",
    )

    def test_an_alias_parses_as_one_list(self):
        workflow = yaml.safe_load(self.ANCHORED)
        self.assertIs(
            check_runtimes.legs(workflow["jobs"]["core-checks"]),
            check_runtimes.legs(workflow["jobs"]["validate"]),
        )
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            check_runtimes.check_shared_legs(workflow)
        self.assertEqual(check_runtimes.problems, [])

    def test_a_copied_list_parses_as_two(self):
        workflow = yaml.safe_load(self.COPIED)
        self.assertIsNot(
            check_runtimes.legs(workflow["jobs"]["core-checks"]),
            check_runtimes.legs(workflow["jobs"]["validate"]),
        )
        check_runtimes.check_shared_legs(workflow)
        self.assertEqual(len(check_runtimes.problems), 1, check_runtimes.problems)
        self.assertIn("carries its own copy of the legs", check_runtimes.problems[0])


@unittest.skipUnless(yaml, "PyYAML is needed to parse an anchor")
class VerifyPinParsing(Base):
    """A real anchored `uses:` and its alias come back as one object, which the rule
    reads."""

    ANCHORED = """
jobs:
  verify:
    steps:
      - uses: &checkout {checkout}
  verify-windows:
    steps:
      - uses: *checkout
""".format(checkout=CHECKOUT)

    COPIED = ANCHORED.replace("- uses: *checkout", "- uses: " + CHECKOUT)

    CI = """
jobs:
  validate:
    steps:
      - uses: {checkout}
""".format(checkout=CHECKOUT)

    def pins(self, workflow, ci):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_pins(
                ci, [("ci.yml", ci), ("verify-release.yml", workflow)]
            )
        return check_runtimes.problems

    def test_an_alias_parses_as_one_pin(self):
        workflow = yaml.safe_load(self.ANCHORED)
        self.assertIs(
            workflow["jobs"]["verify"]["steps"][0]["uses"],
            workflow["jobs"]["verify-windows"]["steps"][0]["uses"],
        )
        self.assertEqual(self.pins(workflow, yaml.safe_load(self.CI)), [])

    def test_a_copied_pin_parses_as_two(self):
        workflow = yaml.safe_load(self.COPIED)
        self.assertIsNot(
            workflow["jobs"]["verify"]["steps"][0]["uses"],
            workflow["jobs"]["verify-windows"]["steps"][0]["uses"],
        )
        problems = self.pins(workflow, yaml.safe_load(self.CI))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("writes its own actions/checkout pin", problems[0])

    CI_ANCHORED = """
jobs:
  validate:
    steps:
      - uses: &checkout {checkout}
  package:
    steps:
      - uses: *checkout
""".format(checkout=CHECKOUT)

    CI_COPIED = CI_ANCHORED.replace("- uses: *checkout", "- uses: " + CHECKOUT)

    def test_a_copied_ci_pin_parses_as_two(self):
        problems = self.pins(
            yaml.safe_load(self.ANCHORED), yaml.safe_load(self.CI_COPIED)
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml's package job", problems[0])

    def test_an_aliased_ci_pin_parses_as_one(self):
        self.assertEqual(
            self.pins(yaml.safe_load(self.ANCHORED), yaml.safe_load(self.CI_ANCHORED)),
            [],
        )

    def read_workflows(self):
        return [
            (label, yaml.safe_load(path.read_text(encoding="utf-8")))
            for label, path in check_runtimes.workflow_files()
        ]

    def test_the_real_workflows_share_their_pins(self):
        parsed = self.read_workflows()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_pins(dict(parsed)["ci.yml"], parsed)
        self.assertEqual(check_runtimes.problems, [])
        # The files the rule is meant to reach are read, not skipped for being absent.
        self.assertIn("core-checks.yml", dict(parsed))
        self.assertIn("release.yml", dict(parsed))

    def test_a_stale_pin_in_a_real_workflow_fails(self):
        parsed = self.read_workflows()
        for job in dict(parsed)["core-checks.yml"]["jobs"].values():
            for step in job.get("steps") or []:
                if str(step.get("uses", "")).startswith("actions/checkout@"):
                    step["uses"] = OLDER_CHECKOUT
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_pins(dict(parsed)["ci.yml"], parsed)
        self.assertEqual(len(check_runtimes.problems), 1, check_runtimes.problems)
        self.assertIn("core-checks.yml pins actions/checkout", check_runtimes.problems[0])


class MacOSScheduledPair(Base):
    """macos.yml must ask for a runtime pair a core-checks leg runs."""

    LEGS = [("20", "3.12"), ("18", "3.8")]

    def failures(self, workflow, legs=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_macos_pair(
                self.LEGS if legs is None else legs, workflow
            )
        return check_runtimes.problems

    def test_default_pair_passes(self):
        self.assertEqual(self.failures(macos_workflow()), [])

    def test_second_leg_passes(self):
        self.assertEqual(self.failures(macos_workflow(node="18", python="3.8")), [])

    def test_pair_no_leg_runs_fails(self):
        problems = self.failures(macos_workflow(node="22"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("which no ci.yml leg runs", problems[0])
        self.assertIn("Node 22 and Python 3.12", problems[0])
        self.assertIn("20/3.12, 18/3.8", problems[0])

    def test_split_pair_fails(self):
        problems = self.failures(macos_workflow(node="18", python="3.12"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("which no ci.yml leg runs", problems[0])

    def test_missing_inputs_fail(self):
        problems = self.failures(macos_workflow(with_inputs=False))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pass node-version and python-version", problems[0])

    def test_unquoted_float_version_fails(self):
        problems = self.failures(macos_workflow(python=3.12))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("does not pass node-version and python-version", problems[0])

    def test_workflow_without_the_call_fails(self):
        problems = self.failures({"jobs": {"checks": {"runs-on": "macos-latest"}}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("has no job calling core-checks.yml", problems[0])

    def test_missing_workflow_fails(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("has no job calling core-checks.yml", problems[0])


class CopilotSetup(Base):
    """The Copilot setup job must install a pair a validate leg runs."""

    LEGS = [leg("20", "3.12"), leg("18", "3.8")]

    def copilot_failures(self, value, matrix_legs=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_copilot(
                self.LEGS if matrix_legs is None else matrix_legs, value
            )
        return check_runtimes.problems

    def test_matching_pair_passes(self):
        self.assertEqual(self.copilot_failures(copilot()), [])

    def test_either_leg_passes(self):
        self.assertEqual(self.copilot_failures(copilot(node="18", python="3.8")), [])

    def test_version_no_leg_runs_fails(self):
        problems = self.copilot_failures(copilot(node="22"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("which no validate leg runs", problems[0])
        self.assertIn("Node 22 and Python 3.12", problems[0])

    def test_pair_split_across_two_legs_fails(self):
        problems = self.copilot_failures(copilot(node="18", python="3.12"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("which no validate leg runs", problems[0])
        self.assertIn("20/3.12, 18/3.8", problems[0])

    def test_missing_job_fails(self):
        problems = self.copilot_failures({"jobs": {"setup": {}}})
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("has no 'copilot-setup-steps' job", problems[0])

    def test_missing_workflow_fails(self):
        problems = self.copilot_failures(None)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("has no 'copilot-setup-steps' job", problems[0])

    def test_missing_setup_step_fails(self):
        problems = self.copilot_failures(copilot(drop="actions/setup-python"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("no step uses actions/setup-python", problems[0])

    def test_unquoted_float_version_fails(self):
        problems = self.copilot_failures(copilot(python=3.12))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("not a quoted version string", problems[0])


class PyYamlPin(Base):
    """Both workflows and every copied command must carry CI's PyYAML pin."""

    PIP = "python -m pip install --quiet --no-index --find-links Tools/wheels pyyaml==6.0.3"
    SITES = (
        "README.md",
        "CONTRIBUTING.md",
        ".github/copilot-instructions.md",
        "Tools/check-runtimes.py",
        "Tools/check-dependabot.py",
        "Tools/check-workflows.py",
    )

    def pin_failures(self, ci, copilot, copies=()):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            check_runtimes.check_pyyaml(ci, copilot, copies)
        return check_runtimes.problems

    def copies(self, stale=None, version="6.0.4", pin="6.0.3"):
        """One text per hand-typed site, `stale` left at a version ci.yml does not pin."""
        return [
            (path, f"python3 -m pip install --quiet pyyaml=={version if path == stale else pin}")
            for path in self.SITES
        ]

    def test_same_pin_passes(self):
        self.assertEqual(self.pin_failures(scripts(self.PIP), scripts(self.PIP)), [])

    def test_drift_fails(self):
        problems = self.pin_failures(
            scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
            scripts("python -m pip install pyyaml==6.0.4"),
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("installs PyYAML 6.0.4, but ci.yml installs 6.0.3", problems[0])

    def test_spacing_and_case_still_match(self):
        self.assertEqual(
            self.pin_failures(
                scripts("pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
                scripts("python -m pip install PyYAML == 6.0.3"),
            ),
            [],
        )

    def test_quoted_pin_is_read(self):
        self.assertEqual(
            self.pin_failures(
                scripts('python -m pip install --no-index --find-links Tools/wheels "pyyaml==6.0.3"'),
                scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
            ),
            [],
        )

    def test_pin_inside_a_longer_script_is_found(self):
        self.assertEqual(
            self.pin_failures(
                scripts(
                    "python -m pip install requests\n"
                    "python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"
                ),
                scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
            ),
            [],
        )

    def test_ci_with_an_unpinned_install_fails(self):
        problems = self.pin_failures(
            scripts("python -m pip install pyyaml"),
            scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml installs PyYAML without a version", problems[0])

    def test_copilot_with_an_unpinned_install_fails(self):
        problems = self.pin_failures(
            scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
            scripts("python -m pip install pyyaml"),
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "copilot-setup-steps.yml installs PyYAML without a version", problems[0]
        )

    def test_copilot_without_pyyaml_fails(self):
        problems = self.pin_failures(
            scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"), scripts("echo nothing")
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("copilot-setup-steps.yml installs no PyYAML", problems[0])

    def test_ci_without_pyyaml_fails(self):
        problems = self.pin_failures(scripts("echo nothing"), scripts("echo nothing"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml installs no PyYAML", problems[0])

    def test_ci_reaching_an_index_fails(self):
        problems = self.pin_failures(
            scripts("python -m pip install --quiet pyyaml==6.0.3"),
            scripts(self.PIP),
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("ci.yml installs PyYAML without --no-index", problems[0])

    def test_two_pins_in_ci_fail(self):
        problems = self.pin_failures(
            scripts(
                "python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3",
                "python -m pip install pyyaml==6.0.4",
            ),
            scripts("python -m pip install --no-index --find-links Tools/wheels pyyaml==6.0.3"),
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("more than one PyYAML", problems[0])


    def test_every_copy_matching_passes(self):
        self.assertEqual(
            self.pin_failures(scripts(self.PIP), scripts(self.PIP), self.copies()), []
        )

    def test_readme_drift_fails(self):
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), self.copies("README.md"))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md states PyYAML 6.0.4, but ci.yml installs 6.0.3", problems[0])

    def test_contributing_drift_fails(self):
        problems = self.pin_failures(
            scripts(self.PIP), scripts(self.PIP), self.copies("CONTRIBUTING.md")
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "CONTRIBUTING.md states PyYAML 6.0.4, but ci.yml installs 6.0.3", problems[0]
        )

    def test_agent_instructions_drift_fails(self):
        problems = self.pin_failures(
            scripts(self.PIP), scripts(self.PIP), self.copies(".github/copilot-instructions.md")
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            ".github/copilot-instructions.md states PyYAML 6.0.4, but ci.yml installs 6.0.3",
            problems[0],
        )

    def test_runtime_check_message_drift_fails(self):
        problems = self.pin_failures(
            scripts(self.PIP), scripts(self.PIP), self.copies("Tools/check-runtimes.py")
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "Tools/check-runtimes.py states PyYAML 6.0.4, but ci.yml installs 6.0.3", problems[0]
        )

    def test_dependabot_check_message_drift_fails(self):
        problems = self.pin_failures(
            scripts(self.PIP), scripts(self.PIP), self.copies("Tools/check-dependabot.py")
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "Tools/check-dependabot.py states PyYAML 6.0.4, but ci.yml installs 6.0.3",
            problems[0],
        )

    def test_workflow_check_message_drift_fails(self):
        problems = self.pin_failures(
            scripts(self.PIP), scripts(self.PIP), self.copies("Tools/check-workflows.py")
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "Tools/check-workflows.py states PyYAML 6.0.4, but ci.yml installs 6.0.3",
            problems[0],
        )

    def test_unpinned_install_fails(self):
        copies = self.copies()
        copies[0] = ("README.md", "python3 -m pip install --quiet pyyaml")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md installs PyYAML without a version", problems[0])
        self.assertIn("ci.yml pins 6.0.3", problems[0])

    def test_an_unpinned_install_and_a_stale_pin_both_fail(self):
        copies = self.copies()
        copies[0] = ("README.md", "pip install pyyaml\npip install pyyaml==6.0.4")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("README.md installs PyYAML without a version", problems[0])
        self.assertIn("README.md states PyYAML 6.0.4, but ci.yml installs 6.0.3", problems[1])

    def test_bare_requirement_line_fails(self):
        copies = self.copies()
        copies[0] = ("README.md", "python3 -m pip install -r requirements.txt\n\npyyaml")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md installs PyYAML without a version", problems[0])
        self.assertIn("ci.yml pins 6.0.3", problems[0])

    def test_bare_requirement_with_a_range_fails(self):
        copies = self.copies()
        copies[0] = ("README.md", "pyyaml>=6  # the parser")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md installs PyYAML without a version", problems[0])

    def test_a_sentence_mentioning_the_parser_is_not_a_requirement(self):
        copies = self.copies()
        copies[0] = ("README.md", "PyYAML is installed before the checks run")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md no longer states the PyYAML pin", problems[0])

    def test_a_bare_requirement_and_a_stale_pin_both_fail(self):
        copies = self.copies()
        copies[0] = ("README.md", "pyyaml\n\npython3 -m pip install pyyaml==6.0.4")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("README.md installs PyYAML without a version", problems[0])
        self.assertIn("README.md states PyYAML 6.0.4", problems[1])

    def test_range_install_fails(self):
        copies = self.copies()
        copies[0] = ("README.md", 'python3 -m pip install "pyyaml>=6"')
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md installs PyYAML without a version", problems[0])

    def test_an_unrelated_package_is_not_a_pyyaml_install(self):
        copies = self.copies()
        copies[0] = ("README.md", "python3 -m pip install pyyaml-stubs")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md no longer states the PyYAML pin", problems[0])

    def test_copy_that_stops_stating_a_pin_fails(self):
        copies = self.copies()
        copies[0] = ("README.md", "the checks need a parser, install it first")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md no longer states the PyYAML pin", problems[0])

    def test_two_versions_in_one_copy_fail(self):
        copies = self.copies()
        copies[0] = ("README.md", "pyyaml==6.0.3 or pyyaml==6.0.4")
        problems = self.pin_failures(scripts(self.PIP), scripts(self.PIP), copies)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("README.md states PyYAML 6.0.4", problems[0])


class Findings(Base):
    """One pass decides the pins, the unpinned commands and the bare lines together."""

    def test_a_pin_is_read(self):
        self.assertEqual(check_runtimes.pyyaml_findings("pip install pyyaml==6.0.3"), ["6.0.3"])

    def test_an_unpinned_command_is_none(self):
        self.assertEqual(check_runtimes.pyyaml_findings("pip install pyyaml"), [None])

    def test_a_bare_line_is_none(self):
        self.assertEqual(check_runtimes.pyyaml_findings("requests\npyyaml>=6\n"), [None])

    def test_every_line_is_read_in_order(self):
        findings = check_runtimes.pyyaml_findings(
            "pip install pyyaml==6.0.3\n\npyyaml\n\npip install pyyaml==6.0.4\n"
        )
        self.assertEqual(findings, ["6.0.3", None, "6.0.4"])

    def test_prose_is_not_an_install(self):
        self.assertEqual(check_runtimes.pyyaml_findings("PyYAML is installed first"), [])


class Scan(Base):
    """The sites are found by scanning, so a file added later cannot escape the rule."""

    def tree(self, *files):
        """A temp tree holding the given (path, text) pairs, removed after the test."""
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory)
        root = pathlib.Path(directory)
        for path, text in files:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        return root

    def found(self, root):
        return [path for path, _ in check_runtimes.pyyaml_sites(root)]

    def test_a_doc_added_later_is_found(self):
        root = self.tree(("docs/NEW.md", "python3 -m pip install pyyaml==6.0.3"))
        self.assertEqual(self.found(root), ["docs/NEW.md"])

    def test_a_tool_message_added_later_is_found(self):
        root = self.tree(("Tools/check-thing.py", 'print("pip install pyyaml==6.0.3")'))
        self.assertEqual(self.found(root), ["Tools/check-thing.py"])

    def test_a_doc_with_an_unpinned_install_is_found(self):
        root = self.tree(("docs/NEW.md", "python3 -m pip install pyyaml"))
        self.assertEqual(self.found(root), ["docs/NEW.md"])

    def test_a_requirements_file_is_found(self):
        root = self.tree(("requirements.txt", "requests\npyyaml\n"))
        self.assertEqual(self.found(root), ["requirements.txt"])

    def test_self_tests_are_skipped(self):
        root = self.tree(
            ("Tools/test_check_runtimes.py", "pyyaml==6.0.4"),
            ("README.md", "pyyaml==6.0.3"),
        )
        self.assertEqual(self.found(root), ["README.md"])

    def test_build_output_and_git_are_skipped(self):
        root = self.tree(
            ("dist/notes.md", "pyyaml==6.0.3"),
            (".git/config", "pyyaml==6.0.3"),
            ("node_modules/x/index.js", "pyyaml==6.0.3"),
            ("README.md", "pyyaml==6.0.3"),
        )
        self.assertEqual(self.found(root), ["README.md"])

    def test_the_workflows_read_as_yaml_are_skipped(self):
        root = self.tree(
            (".github/workflows/ci.yml", "pyyaml==6.0.3"),
            (".github/workflows/copilot-setup-steps.yml", "pyyaml==6.0.3"),
            (".github/workflows/other.yml", "pyyaml==6.0.3"),
        )
        self.assertEqual(self.found(root), [".github/workflows/other.yml"])

    def test_the_changelog_is_skipped(self):
        root = self.tree(
            ("CHANGELOG.md", "## 1.2.3\n\n- pip install pyyaml==6.0.1\n"),
            ("README.md", "pyyaml==6.0.3"),
        )
        self.assertEqual(self.found(root), ["README.md"])

    def test_a_doc_with_the_changelog_name_is_still_a_site(self):
        root = self.tree(("docs/CHANGELOG.md", "pyyaml==6.0.1"))
        self.assertEqual(self.found(root), ["docs/CHANGELOG.md"])

    def test_a_file_without_the_pin_is_not_a_site(self):
        root = self.tree(("README.md", "PyYAML is installed before the checks run"))
        self.assertEqual(self.found(root), [])

    def test_a_binary_file_is_skipped(self):
        root = self.tree(("data/blob.bin", "placeholder"))
        (root / "data" / "blob.bin").write_bytes(b"\xff\xfepyyaml==6.0.3")
        self.assertEqual(self.found(root), [])

    def test_the_real_tree_still_finds_the_known_sites(self):
        found = self.found(check_runtimes.ROOT)
        for path in PyYamlPin.SITES:
            self.assertIn(path, found)


class WorkflowFiles(unittest.TestCase):
    """Both spellings are enumerated, so a renamed workflow cannot leave the pin rule."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = pathlib.Path(self.temporary.name)
        self.workflows = self.root / ".github" / "workflows"
        self.workflows.mkdir(parents=True)

    def touch(self, name):
        (self.workflows / name).write_text("jobs: {}\n", encoding="utf-8")

    def test_both_spellings_are_found(self):
        self.touch("probe.yml")
        self.touch("probe.yaml")
        self.assertEqual(
            [name for name, _ in check_runtimes.workflow_files(self.root)],
            ["probe.yaml", "probe.yml"],
        )

    def test_a_missing_directory_is_empty(self):
        self.assertEqual(
            check_runtimes.workflow_files(self.root / "absent"), []
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
