#!/usr/bin/env python3
"""Check that CI and Copilot's setup run on the Node and Python versions README.md promises.

`README.md` states "Node.js 18+ **or** Python 3.8+", and a matrix leg executes those
versions. Nothing made the two agree: lowering a leg, deleting it, or editing the
requirement would leave the promise untested while every workflow stayed green, because
a matrix naming any versions at all is valid YAML. This check ties the two together.

It asserts eleven things:

1. the README's `## Requirements` list still names a Node.js and a Python minimum;
2. the `validate` job has a matrix whose legs each set `node` and `python`;
3. at least one leg runs the exact Node minimum and at least one the exact Python
   minimum — the same leg may cover both;
4. the setup steps read those values from the matrix, because a leg that names 18 and a
   step that hardcodes 20 tests neither;
5. the `core-checks` job in `ci.yml` — the legs the six shared checks run on — includes
   the README's Node and Python minimums as one pair, so the floor exercises those checks
   too instead of only the runtimes above it;
6. `core-checks` takes that list by alias (`*legs`) rather than carrying a copy: PyYAML
   hands an alias back as the same object, so a copy that would let the two matrices
   drift apart again is caught while the legs still look identical;
7. `.github/workflows/macos.yml` asks `core-checks.yml` for a node and python pair one of
   those legs runs, since the scheduled macOS run is the only one outside the gate and a
   pair nothing else exercises would check macOS on an untested runtime;
8. `.github/workflows/copilot-setup-steps.yml` installs a Node and Python pair one leg
   runs, because Copilot coding agent works on whatever that job installs and would
   otherwise prepare a runtime none of the checks were ever run against;
9. that workflow installs the same PyYAML `ci.yml` does, which its own comment claims,
   and so does every other file in the tree that installs the parser, pinned or not.
   Those files are found by scanning rather than listed, so a doc or a tool message
   written later cannot restate the pin — or name PyYAML with no pin at all, in a `pip`
   command or in a requirements-style line of its own, leaving pip to pick a version
   ci.yml never runs — without being compared. One pass over each file's lines decides
   all three shapes, so the pin, the unpinned command and the bare line cannot drift
   apart. Release notes are the exception and are skipped: they record what a version
   shipped with, so a command quoted in an old entry must not freeze it. `ci.yml`'s own
   install must also pass `--no-index`: `Validate` is required, so reaching an index on
   every pull request would let a registry outage block a merge nothing was wrong with;
10. every workflow in `.github/workflows` that pins an action `ci.yml` pins uses the
   commit `ci.yml` pins — the verifier, `core-checks.yml` and `release.yml` included —
   and `ci.yml` and `verify-release.yml` write an action more than one of their jobs uses
   once, as an anchored `uses:` value the other jobs alias. The actions are read from
   `ci.yml` rather than listed, so `actions/upload-artifact` and any pin added later is
   compared without this check changing. A copy parses as an equal but separate
   string, so the jobs could drift onto different commits while every pin still read as
   valid — a copy that keeps the same SHA passes every comparison of values, so only the
   arrangement catches it — and a pin bumped in one file but not the others would leave a
   workflow running an action commit no CI run tested;
11. `.github/workflows/codeql.yml` pins `github/codeql-action/init` and
   `github/codeql-action/analyze` to the same commit. The two actions are released
   together and the analyzer refuses a run whose steps disagree, but a per-pin verdict
   judges each pin against its own release comment — so a pair on two releases reads as
   two sound pins and fails the next CodeQL run. `Tools/check-pins.py` compares the pair
   too; this rule is the one that needs no network, so it fails on every pull request.

Every rule is pinned both ways by `Tools/test_check_runtimes.py`, which feeds mappings
rather than files, so it needs no PyYAML; this tool parses the workflows when it runs and
reports a missing PyYAML the way `check-dependabot.py` does.
"""

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
COPILOT_WORKFLOW = ROOT / ".github" / "workflows" / "copilot-setup-steps.yml"
COPILOT_JOB = "copilot-setup-steps"
MACOS_WORKFLOW = ROOT / ".github" / "workflows" / "macos.yml"
VERIFY_WORKFLOW = ROOT / ".github" / "workflows" / "verify-release.yml"
WORKFLOWS = ROOT / ".github" / "workflows"
# The job that calls the shared checks, and the workflow it calls.
CORE_JOB = "core-checks"
CHECKS_WORKFLOW = "core-checks.yml"
# CodeQL's two steps are released together, so a pair on two releases passes the per-pin
# audit — each comment resolves — and fails the run.
CODEQL_WORKFLOW = "codeql.yml"
CODEQL_ACTIONS = ("github/codeql-action/init", "github/codeql-action/analyze")

# `${{ matrix.node }}` and `${{ matrix.python }}`, spelled exactly as the workflows need.
MATRIX_NODE = "${{ matrix.node }}"
MATRIX_PYTHON = "${{ matrix.python }}"
SETUP = {"node": ("actions/setup-node", "node-version"), "python": ("actions/setup-python", "python-version")}
# `pyyaml==6.0.3` in a pip line, quoted or not, with arbitrary spacing.
PYYAML_PIN = re.compile(r"\bpyyaml\s*==\s*([0-9][0-9A-Za-z.+*!_-]*)", re.IGNORECASE)
# A line running `pip install` and naming the parser with no `==` pin — bare, `>=6`, or a
# quoted specifier — leaves pip free to take whatever is newest, so no leg's parser is
# guaranteed. The lookahead keeps the `-stubs` package out of it.
UNPINNED_INSTALL = re.compile(
    r"\bpip3?\b[^\n]*\binstall\b[^\n]*\bpyyaml\b(?![0-9A-Za-z._-])(?!\s*==)",
    re.IGNORECASE,
)
# A requirements-style line: the parser alone, optionally with extras, a range instead of
# a `==` pin, and a trailing comment — `pyyaml`, `pyyaml>=6`, `pyyaml[libyaml]`. Matched
# one line at a time, so a sentence mentioning the parser is not an install.
PYYAML_ENTRY = re.compile(
    r"^[ \t]*[\"']?pyyaml(?:\[[^\]\n]*\])?"
    r"(?:\s*(?:>=|<=|~=|!=|>|<)[^\n#]*)?[\"']?[ \t]*(?:#[^\n]*)?$",
    re.IGNORECASE,
)
# Directories holding vendored, generated or cached files: never part of the repository's
# own prose, and reading them would only slow the scan down.
SKIP_DIRS = {".git", ".venv", "__pycache__", "dist", "node_modules", "venv"}
# Self-tests pin other versions on purpose, to prove the rule above fires.
TEST_FILE = re.compile(r"(^|/)test_[^/]*\.py$")
# The workflows are read as YAML by the rules above, so the scan leaves them to them.
YAML_SITES = {".github/workflows/ci.yml", ".github/workflows/copilot-setup-steps.yml"}
# Release notes record what a version shipped with: a command quoted in an old entry must
# keep that version, so a bump cannot be made to rewrite history.
HISTORY = {"CHANGELOG.md"}

problems = []


def fail(message):
    problems.append(message)


def requirements_section(text):
    """The lines under `## Requirements`, up to the next heading."""
    lines = text.splitlines()
    section = []
    inside = False
    for line in lines:
        if re.match(r"^##\s+Requirements\s*$", line):
            inside = True
            continue
        if inside and line.startswith("## "):
            break
        if inside:
            section.append(line)
    return "\n".join(section)


def minimums(text):
    """The Node and Python minimums the README promises, or None where it names none."""
    section = requirements_section(text)
    node = re.search(r"Node(?:\.js)?\s+(\d+(?:\.\d+)*)\s*\+", section)
    python = re.search(r"Python\s+(\d+(?:\.\d+)*)\s*\+", section)
    return {
        "node": node.group(1) if node else None,
        "python": python.group(1) if python else None,
    }


def validate_job(workflow):
    """The `validate` job, or {} when the workflow does not define one."""
    job = ((workflow or {}).get("jobs") or {}).get("validate")
    return job if isinstance(job, dict) else {}


def core_job(workflow):
    """The `core-checks` job, or {} when the workflow does not define one."""
    job = ((workflow or {}).get("jobs") or {}).get(CORE_JOB)
    return job if isinstance(job, dict) else {}


def leg_pairs(found):
    """(node, python) for every leg that names both, as strings, in file order."""
    return [
        (str(leg.get("node")), str(leg.get("python")))
        for leg in found
        if isinstance(leg, dict)
    ]


def copilot_job(workflow):
    """The `copilot-setup-steps` job, or {} when the workflow does not define one."""
    job = ((workflow or {}).get("jobs") or {}).get(COPILOT_JOB)
    return job if isinstance(job, dict) else {}


def legs(job):
    """The matrix legs as a list of mappings; [] when there is no `include` matrix."""
    matrix = (job.get("strategy") or {}).get("matrix")
    include = matrix.get("include") if isinstance(matrix, dict) else None
    return include if isinstance(include, list) else []


def setup_step(job, kind):
    """The step that installs one runtime, matched by the action it uses."""
    action = SETUP[kind][0]
    for step in job.get("steps") or []:
        if isinstance(step, dict) and str(step.get("uses", "")).startswith(action + "@"):
            return step
    return None


def check(minimums_by_runtime, job):
    """Every rule above, against parsed values. Returns nothing; appends to `problems`."""
    for kind in ("node", "python"):
        if minimums_by_runtime[kind] is None:
            fail(f"README.md no longer states a {kind.capitalize()} minimum in ## Requirements")

    found = legs(job)
    if not found:
        fail("the validate job has no strategy.matrix.include legs, so no runtime is chosen")
        return

    for index, leg in enumerate(found):
        if not isinstance(leg, dict):
            fail(f"matrix leg {index}: must be a mapping with node and python")
            continue
        label = f"matrix leg {index} ({leg.get('name', 'unnamed')})"
        for kind in ("node", "python"):
            value = leg.get(kind)
            if not isinstance(value, str) or not value.strip():
                # An unquoted 3.10 is a float and reads back as 3.1, which would silently
                # test the wrong interpreter, so the type is part of the rule.
                fail(f"{label}: {kind} must be a quoted version string, got {value!r}")
            elif not re.fullmatch(r"\d+(\.\d+)*", value):
                fail(f"{label}: {kind} is not a version: {value!r}")

    for kind in ("node", "python"):
        wanted = minimums_by_runtime[kind]
        if wanted is None:
            continue
        available = sorted(str(leg.get(kind)) for leg in found if isinstance(leg, dict))
        if wanted not in available:
            fail(
                f"no validate leg runs {kind.capitalize()} {wanted}, the minimum README.md "
                f"promises; the matrix has {', '.join(available) or 'none'}"
            )

    for kind, (_, key) in SETUP.items():
        step = setup_step(job, kind)
        wanted = MATRIX_NODE if kind == "node" else MATRIX_PYTHON
        if step is None:
            fail(f"the validate job has no step using {SETUP[kind][0]}, so a leg installs nothing")
            continue
        value = (step.get("with") or {}).get(key)
        if value != wanted:
            fail(
                f"the {SETUP[kind][0]} step sets {key} to {value!r}, not {wanted!r}, "
                "so the matrix versions are not the ones installed"
            )


def check_core_legs(minimums_by_runtime, workflow):
    """The shared six checks must run on the README floor pair as one leg.

    Those checks are called from a job of their own, so the `validate` matrix covering
    the minimums says nothing about them: a `core-checks` matrix that dropped the floor
    leg would leave every shared check running only on the newer runtimes while the other
    rules here stayed green.
    """
    before = len(problems)
    found = legs(core_job(workflow))
    if not found:
        fail(
            "ci.yml has no core-checks strategy.matrix.include legs, so the shared checks "
            "run on no runtime"
        )
        return
    node = minimums_by_runtime["node"]
    python = minimums_by_runtime["python"]
    if node is None or python is None:
        return  # README rule already failed, nothing to compare against
    available = leg_pairs(found)
    if (node, python) not in available:
        listed = ", ".join(f"{pair[0]}/{pair[1]}" for pair in available) or "none"
        fail(
            f"no core-checks leg runs Node {node} with Python {python}, the pair README.md "
            f"promises, so the shared checks never run on the floor; the matrix has "
            f"{listed}"
        )
        return
    if len(problems) == before:
        print(f"ok core-checks runs the shared checks on Node {node} / Python {python}")


def check_shared_legs(workflow):
    """`core-checks` must alias `validate`'s leg list, not repeat it.

    One anchored list is what keeps the two jobs on the same runtimes; a copy parses as an
    equal but separate list, so the legs would look identical until someone edited one of
    them. PyYAML returns the same object for both uses of an alias, which makes identity
    the test.
    """
    before = len(problems)
    validate_legs = legs(validate_job(workflow))
    core_legs = legs(core_job(workflow))
    # A missing matrix is its own rule's failure, not a copy.
    if not validate_legs or not core_legs:
        return
    if core_legs is not validate_legs:
        fail(
            "core-checks carries its own copy of the legs instead of aliasing the "
            "`validate` list (`include: *legs`), so the two matrices can drift apart"
        )
        return
    if len(problems) == before:
        print(
            f"ok core-checks aliases the validate leg list, so the two matrices cannot "
            f"drift apart ({len(validate_legs)} leg(s))"
        )


def action_steps(workflow):
    """(job name, action, `uses` value) for every step using an action, in file order."""
    found = []
    jobs = (workflow or {}).get("jobs")
    for name, job in jobs.items() if isinstance(jobs, dict) else []:
        steps = job.get("steps") if isinstance(job, dict) else None
        for step in steps if isinstance(steps, list) else []:
            uses = step.get("uses") if isinstance(step, dict) else None
            if isinstance(uses, str) and "@" in uses:
                found.append((str(name), uses.split("@", 1)[0], uses))
    return found


def check_aliased_pins(workflow, label):
    """A pin more than one job uses must be written once and aliased, not copied.

    PyYAML hands an alias back as the same string object, so a copy — equal but a
    separate object, and the state that drifts when only one of them is bumped — is
    visible as identity. A copy that keeps the same SHA is invisible to every comparison
    of values, which is why the arrangement is checked and not only the bytes.
    """
    anchors = {}
    for job_name, action, uses in action_steps(workflow):
        anchor_job, anchor_uses = anchors.setdefault(action, (job_name, uses))
        if anchor_uses is not uses:
            fail(
                f"{label}'s {job_name} job writes its own {action} pin instead of "
                f"aliasing the one written once in the {anchor_job} job, so the jobs "
                "can drift apart and a bump is more than one edit"
            )


def check_pins(ci, workflows):
    """Every workflow pins ci.yml's commits, and a repeated pin is written once.

    `ci.yml` and the verifier use checkout, setup-node and setup-python in several jobs,
    so each of those pins is written once as an anchored `uses:` value and aliased
    elsewhere (`uses: *checkout`), the way `core-checks` takes `*legs`. A copy that keeps
    the same SHA would pass every comparison of values, so identity is the test there,
    and two jobs on separate pins drift apart the first time one of them is bumped.

    Every other workflow is typed by hand too: `core-checks.yml` runs the shared checks,
    `release.yml` publishes what they passed, and the verifier attests to it, so a pin of
    any action `ci.yml` pins must carry the commit `ci.yml` pins. The set is read from
    `ci.yml` rather than kept in a list here, so `actions/upload-artifact` and any pin
    added later is compared without this file changing. A bump reaching one file but not
    the others leaves a workflow running an action commit no CI run has tested. A
    workflow that pins none of those actions, or an action `ci.yml` does not pin, has
    nothing here to compare against and is left to the pin audit.
    """
    before = len(problems)
    check_aliased_pins(ci, "ci.yml")
    verifier = dict(workflows).get("verify-release.yml")
    if verifier is not None:
        if not action_steps(verifier):
            fail(
                "verify-release.yml pins no action, so no pin is shared between its jobs"
            )
        else:
            check_aliased_pins(verifier, "verify-release.yml")

    # Aliasing is what leaves one value per action, so the first one read is the pin.
    # Every action ci.yml pins is compared, not a list kept here: a pin added to ci.yml
    # is one the other workflows can mirror, and a list would be where the next one is
    # forgotten until it has already drifted.
    pins = {}
    for _, action, uses in action_steps(ci):
        pins.setdefault(action, uses)
    if not pins:
        fail("ci.yml pins no action, so the other workflows have no commit to mirror")
        return

    mirrored = []
    mirrored_actions = set()
    for label, workflow in workflows:
        if label == "ci.yml":
            continue
        found = False
        reported = set()
        for _, action, uses in action_steps(workflow):
            expected = pins.get(action)
            if expected is None:
                continue
            found = True
            mirrored_actions.add(action)
            # One message per distinct wrong value, however many jobs carry it.
            if uses == expected or (action, uses) in reported:
                continue
            reported.add((action, uses))
            fail(
                f"{label} pins {action} to {uses.split('@', 1)[1]}, but ci.yml pins "
                f"{expected.split('@', 1)[1]}, so the workflow runs an action commit "
                "no CI run has tested"
            )
        if found:
            mirrored.append(label)

    if len(problems) == before:
        if mirrored:
            print(
                "ok ci.yml and verify-release.yml write their repeated pins once, and "
                f"the {len(mirrored)} other workflow(s) pinning "
                f"{', '.join(sorted(mirrored_actions))} use ci.yml's commits"
            )
        else:
            print(
                "ok ci.yml and verify-release.yml write their repeated pins once, and "
                "no other workflow pins an action ci.yml pins"
            )


def check_codeql_pair(workflow):
    """`codeql.yml`'s init and analyze steps must pin one commit.

    The two actions are released together and the analyzer refuses a run whose steps
    disagree. `check-pins.py` judges each pin against its own release comment, so its
    per-pin verdict reads a split pair as two sound pins — which is why the audit compares
    the pair as well now. This rule is the one that runs on every pull request with no
    network and no token, so a split pair is named before the daily audit would.
    """
    before = len(problems)
    if not isinstance(workflow, dict):
        fail(f"{CODEQL_WORKFLOW} is missing, so its CodeQL pins cannot be compared")
        return

    # The action path differs by definition, so only the commit (and its release
    # comment) is compared: `init@<sha>` and `analyze@<sha>` are the same pin.
    pins = {action: [] for action in CODEQL_ACTIONS}
    for _, action, uses in action_steps(workflow):
        if action in pins:
            pin = uses.split("@", 1)[1]
            if pin not in pins[action]:
                pins[action].append(pin)

    missing = [action for action in CODEQL_ACTIONS if not pins[action]]
    if missing:
        fail(
            f"{CODEQL_WORKFLOW} does not pin {', '.join(missing)}, so its CodeQL steps "
            "have no pair to compare"
        )
        return

    if any(len(values) > 1 for values in pins.values()) or (
        pins[CODEQL_ACTIONS[0]][0] != pins[CODEQL_ACTIONS[1]][0]
    ):
        detail = ", ".join(
            f"{action.rsplit('/', 1)[1]}: " + ", ".join(pins[action])
            for action in CODEQL_ACTIONS
        )
        fail(
            f"{CODEQL_WORKFLOW} pins github/codeql-action init and analyze to more than "
            f"one commit ({detail}); the two are released together, so a run whose steps "
            "disagree fails even though each pin's release comment resolves"
        )
        return

    if len(problems) == before:
        print(
            "ok codeql.yml pins github/codeql-action/init and analyze to the same commit"
        )


def check_macos_pair(matrix_pairs, workflow):
    """`macos.yml` must ask the shared checks for a runtime pair a ci.yml leg runs.

    The scheduled run passes `node-version` and `python-version` into `core-checks.yml`,
    so a pair no leg runs checks macOS on runtimes nothing else exercises — and a missing
    input would leave the callee to install whatever it likes, unnoticed.
    """
    before = len(problems)
    job = {}
    jobs = (workflow or {}).get("jobs")
    for candidate in jobs.values() if isinstance(jobs, dict) else []:
        if isinstance(candidate, dict) and str(candidate.get("uses", "")).endswith(
            CHECKS_WORKFLOW
        ):
            job = candidate
            break
    if not job:
        fail(
            f"macos.yml has no job calling {CHECKS_WORKFLOW}, so the runtimes it asks "
            "for cannot be read"
        )
        return

    inputs = job.get("with")
    node = inputs.get("node-version") if isinstance(inputs, dict) else None
    python = inputs.get("python-version") if isinstance(inputs, dict) else None
    # An unquoted 3.10 reads back as 3.1, as in a matrix leg, so the type is part of the
    # rule here too.
    if not isinstance(node, str) or not isinstance(python, str):
        fail(
            f"macos.yml does not pass node-version and python-version to "
            f"{CHECKS_WORKFLOW} as strings, so the macOS run installs runtimes no leg chose"
        )
        return

    pair = (node.strip(), python.strip())
    if pair not in matrix_pairs:
        listed = ", ".join(f"{pair[0]}/{pair[1]}" for pair in matrix_pairs) or "none"
        fail(
            f"macos.yml runs Node {pair[0]} and Python {pair[1]}, which no ci.yml leg runs "
            f"(the legs are {listed}); macOS would be checked on a runtime nothing else "
            "exercises"
        )
        return
    if len(problems) == before:
        print(f"ok macos.yml runs Node {pair[0]} and Python {pair[1]}, a pair a leg runs")


def check_copilot(matrix_legs, workflow):
    """Copilot's setup must install a runtime pair a validate leg actually runs.

    The agent gets the runner this job prepares, so a version no leg runs is a runtime
    every other check here refuses to accept from CI.
    """
    job = copilot_job(workflow)
    if not job:
        fail(
            f"copilot-setup-steps.yml has no {COPILOT_JOB!r} job, so the runtimes it "
            "installs cannot be read"
        )
        return

    installed = {}
    for kind, (action, key) in SETUP.items():
        step = setup_step(job, kind)
        if step is None:
            fail(
                f"copilot-setup-steps.yml: no step uses {action}, so the agent's "
                f"runner has no {kind} installed"
            )
            return
        value = (step.get("with") or {}).get(key)
        # An unquoted 3.10 reads back as 3.1, so the type is part of the rule here for
        # the same reason it is in a matrix leg.
        if not isinstance(value, str) or not re.fullmatch(r"\d+(\.\d+)*", value.strip()):
            fail(
                f"copilot-setup-steps.yml: the {action} step sets {key} to {value!r}, "
                "not a quoted version string"
            )
            return
        installed[kind] = value.strip()

    pairs = [
        (str(leg.get("node")), str(leg.get("python")))
        for leg in matrix_legs
        if isinstance(leg, dict)
    ]
    wanted = (installed["node"], installed["python"])
    if wanted not in pairs:
        listed = ", ".join(f"{node}/{python}" for node, python in pairs) or "none"
        fail(
            f"copilot-setup-steps.yml installs Node {wanted[0]} and Python {wanted[1]}, "
            f"which no validate leg runs (the matrix has {listed}); the agent would "
            "prepare runtimes CI never tests"
        )
        return

    print(
        f"ok copilot-setup-steps.yml installs Node {wanted[0]} and Python {wanted[1]}, "
        "a pair the validate matrix runs"
    )


def run_scripts(workflow):
    """Every `run:` string in every step of every job, in file order."""
    scripts = []
    jobs = (workflow or {}).get("jobs")
    if not isinstance(jobs, dict):
        return scripts
    for job in jobs.values():
        steps = job.get("steps") if isinstance(job, dict) else None
        for step in steps if isinstance(steps, list) else []:
            if isinstance(step, dict) and isinstance(step.get("run"), str):
                scripts.append(step["run"])
    return scripts


def pyyaml_findings(text):
    """The version of every PyYAML install a text states, None where it names none.

    One pass over the lines decides all three shapes — a `==` pin, an unpinned `pip
    install`, and a bare requirements-style line — so the rules cannot drift apart. A
    line that merely mentions the parser (`PyYAML is installed first`) is not an install.
    """
    findings = []
    for line in text.splitlines():
        pins = PYYAML_PIN.findall(line)
        if pins:
            findings.extend(pins)
        elif UNPINNED_INSTALL.search(line) or PYYAML_ENTRY.match(line):
            findings.append(None)
    return findings


def workflow_findings(workflow):
    """Every PyYAML install in a workflow's `run:` scripts, in file order."""
    findings = []
    for script in run_scripts(workflow):
        findings.extend(pyyaml_findings(script))
    return findings


def offline_installs(workflow):
    """Every `run:` script that installs PyYAML, for the flag keeping it off an index."""
    return [script for script in run_scripts(workflow) if pyyaml_findings(script)]


def pyyaml_problems(path, text, wanted):
    """The messages a file's PyYAML installs deserve, empty when they all match.

    Every shape arrives here, so the wording cannot drift: an unpinned command and a bare
    line both leave pip free to install a version ci.yml never runs, and a stale pin is
    its own fault. A file with both faults is reported for both.
    """
    findings = pyyaml_findings(text)
    if not findings:
        return [
            f"{path} no longer states the PyYAML pin, so a reader or a tool prints an "
            "install with no version"
        ]
    messages = []
    if None in findings:
        messages.append(
            f"{path} installs PyYAML without a version, so pip is free to pick one "
            f"ci.yml never runs; ci.yml pins {wanted}"
        )
    stale = sorted({version for version in findings if version and version != wanted})
    if stale:
        messages.append(f"{path} states PyYAML {', '.join(stale)}, but ci.yml installs {wanted}")
    return messages


def pyyaml_sites(root=None):
    """(path, text) for every file in the tree that installs PyYAML, pinned or not.

    Scanning rather than listing means a doc or a tool message added later cannot restate
    the pin without being compared. The two workflows are read as YAML by the rules above,
    the self-tests pin other versions on purpose, and the release notes record what each
    version shipped with, so all three are skipped.
    """
    root = Path(ROOT if root is None else root)
    sites = []
    for directory, names, files in os.walk(root):
        names[:] = sorted(name for name in names if name not in SKIP_DIRS)
        for name in sorted(files):
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            if relative in YAML_SITES or relative in HISTORY or TEST_FILE.search(relative):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if pyyaml_findings(text):
                sites.append((relative, text))
    return sites


def check_pyyaml(ci, copilot, copies):
    """Copilot's setup and every other site installing PyYAML must match `ci.yml`'s pin.

    Every pin is typed by hand and `python -m pip install` accepts any version, so a bump
    reaching only some files leaves the agent importing a parser no leg runs — or a
    command in the docs that installs another version than the one CI checks against, or
    none at all, which resolves to whatever is newest that day.

    `ci.yml` must also install its PyYAML with `--no-index`: `Validate` is a required
    check, so a command that consults an index turns a registry outage into a red merge
    box on a change nothing was wrong with. Dropping the flag is one word and every other
    assertion here still passes, which is why it is held separately.
    """
    ci_findings = workflow_findings(ci)
    if None in ci_findings:
        fail(
            "ci.yml installs PyYAML without a version, so there is no pin for the other "
            "files to mirror"
        )
        return
    wanted = list(dict.fromkeys(ci_findings))
    if not wanted:
        fail("ci.yml installs no PyYAML, so every pin that mirrors it is orphaned")
        return
    if len(wanted) > 1:
        fail(
            f"ci.yml installs more than one PyYAML ({', '.join(wanted)}), so which pin "
            "the other files should mirror is ambiguous"
        )
        return

    for script in offline_installs(ci):
        if "--no-index" not in script:
            fail(
                "ci.yml installs PyYAML without --no-index, so the required `Validate` "
                "checks consult an index on every pull request and a registry outage "
                "blocks merges; install the wheels committed under Tools/wheels with "
                "--no-index --find-links"
            )

    before = len(problems)
    copilot_findings = workflow_findings(copilot)
    installed = list(dict.fromkeys(copilot_findings))
    if None in copilot_findings:
        fail(
            "copilot-setup-steps.yml installs PyYAML without a version, so the agent "
            "gets a parser no leg runs"
        )
    elif not installed:
        fail(
            "copilot-setup-steps.yml installs no PyYAML, so the checks in Tools/ fail at "
            "their first import when Copilot runs them"
        )
    elif installed != wanted:
        fail(
            f"copilot-setup-steps.yml installs PyYAML {', '.join(installed)}, but ci.yml "
            f"installs {wanted[0]}; the agent would run the checks on a version no leg "
            "runs"
        )

    for path, text in copies:
        for message in pyyaml_problems(path, text, wanted[0]):
            fail(message)

    if len(problems) == before:
        print(
            f"ok PyYAML {wanted[0]}: ci.yml, copilot-setup-steps.yml and "
            f"{len(copies)} copied site(s) agree"
        )


def workflow_files(root=None):
    """(name, path) for every workflow in `.github/workflows`, in name order."""
    directory = Path(ROOT if root is None else root) / ".github" / "workflows"
    paths = [*directory.glob("*.yml"), *directory.glob("*.yaml")]
    return [(path.name, path) for path in sorted(paths)]


def parse(path):
    """(the parsed workflow, None), or (None, a message) when it will not read."""
    import yaml

    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")), None
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        return None, f"{path.relative_to(ROOT)} is not valid YAML{where}: {error}"


def main():
    try:
        import yaml  # noqa: F401 - the import is the check: it fails early when PyYAML is absent
    except ModuleNotFoundError:
        return (
            "check-runtimes.py needs PyYAML: python3 -m pip install pyyaml==6.0.3 "
            "(CI installs it before running this check)"
        )

    if not README.is_file():
        return "README.md is missing, so the promised minimums cannot be read"
    if not WORKFLOW.is_file():
        return f"{WORKFLOW.relative_to(ROOT)} is missing, so no matrix can run"
    if not MACOS_WORKFLOW.is_file():
        return (
            f"{MACOS_WORKFLOW.relative_to(ROOT)} is missing, so the scheduled macOS "
            "runtimes cannot be read"
        )
    if not COPILOT_WORKFLOW.is_file():
        return (
            f"{COPILOT_WORKFLOW.relative_to(ROOT)} is missing, so the Copilot setup "
            "installs nothing"
        )
    if not VERIFY_WORKFLOW.is_file():
        return (
            f"{VERIFY_WORKFLOW.relative_to(ROOT)} is missing, so the pins it shares "
            "with ci.yml cannot be read"
        )

    promised = minimums(README.read_text(encoding="utf-8"))
    files = workflow_files()
    if not files:
        return ".github/workflows holds no workflow, so no pin can be compared"
    parsed = {}
    for label, path in files:
        parsed[label], error = parse(path)
        if error:
            return error
    workflow = parsed[WORKFLOW.name]
    copilot = parsed[COPILOT_WORKFLOW.name]
    macos = parsed[MACOS_WORKFLOW.name]

    job = validate_job(workflow)
    check(promised, job)
    check_core_legs(promised, workflow)
    check_shared_legs(workflow)
    check_pins(workflow, list(parsed.items()))
    check_codeql_pair(parsed.get(CODEQL_WORKFLOW))
    check_macos_pair(leg_pairs(legs(core_job(workflow))), macos)
    check_copilot(legs(job), copilot)
    check_pyyaml(workflow, copilot, pyyaml_sites())

    if problems:
        for message in problems:
            print(f"FAIL: {message}", file=sys.stderr)
        return f"{len(problems)} problem(s) in the validate matrix"

    covered = ", ".join(
        f"{leg.get('node')}/{leg.get('python')}" for leg in legs(job) if isinstance(leg, dict)
    )
    print(
        f"ok the validate matrix runs Node {promised['node']} and Python {promised['python']} "
        f"as promised: {covered}"
    )
    return 0


if __name__ == "__main__":
    result = main()
    if isinstance(result, str):
        print(result, file=sys.stderr)
        sys.exit(1)
    sys.exit(result)
