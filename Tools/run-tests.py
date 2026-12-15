#!/usr/bin/env python3
"""Run every tool check and self-test beside this file, discovered rather than listed.

`ci.yml` used to name each one in its own step, so a check that landed without a step was
never run and nothing said so. This runs the whole suite from the directory listing: every
`test_*.py` and `check-*.py` here, in sorted order, one child process each, every failure
reported at the end rather than at the first one. Each child runs inside a `::group::` pair
named for its file, so each step that runs it still reads as a section per check; a child
that exits non-zero also emits an `::error` annotation naming it and its status, because a
folded group leaves the failure invisible in the annotations. Each child is also given a
timeout and its own session: a check that hangs is killed with everything it started and
annotated as a hang, so one stuck file cannot hold the job until its `timeout-minutes`
and leave every file after it unrun.

`NOT_HERE` is the one place a file may be named and not run, and each entry says what it
needs instead — the network, a container image, a built archive, a path on the command
line. A script in neither family is named there too, since running it takes an argument
this runner has none of, and naming it is what says so. `Tools/check-workflows.py` fails
when that table goes stale (a name with no file beside it, a reason that says nothing or
names no workflow, a table it cannot read as literals), when a workflow names a file this
runner already runs, because a second list is a list that drifts, and when a script in
`Tools/` is in neither family and named nowhere.

One package is needed: `check-dependabot.py` imports PyYAML, and so does a workflow check
that reads a file. `suite_python()` runs the suite with the interpreter it was started
with when that interpreter has PyYAML, and otherwise builds `.venv` beside the checkout
from the wheels committed under `Tools/wheels` — `--no-index`, the same pin `ci.yml`
installs — and runs the suite inside it, so a host with no package index still runs every
check. A build or install that fails is named and the suite runs anyway, because only the
files that read YAML need the parser and their own messages say so.

Those wheels carry the tags of CI's two legs, CPython 3.8 and 3.12 on manylinux x86_64,
so they are not every host a contributor uses. When none of them is one this interpreter
could install, the runner says so and names the tags it has, rather than building an
environment that cannot work and leaving the two files that read YAML to fail without that
reason beside them.
"""

import os
import pathlib
import signal
import subprocess
import sys
import sysconfig

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
FAMILIES = ("test_*.py", "check-*.py")
# Seconds one file may run. The Validate job that calls this allows fifteen minutes for
# checkout, its packages and the whole suite, so a hung child is cut well inside that and
# the annotation naming it can still be written.
TIMEOUT = 300
# Named here and run somewhere else, with what that somewhere has. Anything else in the two
# families runs below, so a new check or self-test needs no edit here to be run.
NOT_HERE = {
    "check-archive.py": "checks a built archive; ci.yml's package and Windows jobs pass one",
    "check-audit-runs.py": (
        "asks the Actions API for each audit's last success and its runs at the tip of "
        "main; ci.yml's validate job asks on every pull request, and "
        "dispatch-stale-audits.yml dispatches what it finds stale"
    ),
    "check-dispatcher.py": (
        "asks the Actions API when the Cloudflare Worker last started the main health "
        "audit; main-health-audit.yml asks it on every run a dispatch did not start and "
        "files one issue when the timer has stopped"
    ),
    "check-conformance.py": (
        "compares the two servers; core-checks.yml runs it on both runtimes and, called "
        "with a macOS runner, on macOS"
    ),
    "check-main-health.py": (
        "asks the GitHub API for the tip of main; main-health-audit.yml judges it on "
        "every push to main and on demand, and dates its cron in its header"
    ),
    "check-merge-message.py": (
        "judges a squash-merge message against the check rows on its commit; "
        "main-health-audit.yml judges the message of the tip of main on every run and "
        "files an issue when it does not match, and a merger runs it on a draft"
    ),
    "check-pins.py": "asks GitHub and Docker Hub; pin-audit.yml runs it daily",
    "check-workflow-keys.py": (
        "reads actions/runner's workflow schema over the network; key-drift-audit.yml "
        "runs it daily and on demand"
    ),
    "check-pr-runs.py": (
        "asks the GitHub API for each open pull request's head and the workflow runs "
        "on it; main-health-audit.yml asks on every run and files one issue for a head "
        "that missed a gate workflow or whose run waits for approval"
    ),
    "check-ruleset.py": (
        "asks the GitHub API for a stored ruleset; ruleset-audit.yml runs it daily and "
        "on demand"
    ),
    "check-security-alerts.py": (
        "asks the code-scanning API what it holds; security-scan.yml runs it on every "
        "push to main, weekly by cron, on demand and report-only for a pull request "
        "that changes the register"
    ),
    "check-verify-release.py": (
        "asks the Actions API for every published release's verifier run; "
        "verify-release-audit.yml reads them on every push to main and on demand"
    ),
    "check-workers-builds.py": (
        "judges one commit's check list from the GitHub API and takes the commit to "
        "judge and one from before the disconnect on its command line, which no "
        "workflow has; Part C of docs/Workers-Builds.md is where it runs, and "
        "NOT_IN_CI says why"
    ),
    "test_injection.py": (
        "drives the MCP servers; core-checks.yml runs it on both runtimes and, called "
        "with a macOS runner, on macOS, and ci.yml runs it with the C locale"
    ),
    "test_parity.py": (
        "diffs the two servers; core-checks.yml runs it on both runtimes and, called "
        "with a macOS runner, on macOS, and ci.yml runs it with the C locale"
    ),
    "test_session_survival.py": (
        "drives the MCP servers; core-checks.yml runs it on both runtimes and, called "
        "with a macOS runner, on macOS, and ci.yml runs it with the C locale"
    ),
    "validate-json.py": (
        "validates the JSON under a path given on the command line; ci.yml runs it as "
        "`Tools/validate-json.py .`"
    ),
}
# The one package the suite needs, and where it comes from. The wheels are the files the
# PyPI project publishes for that release, committed here, so an install asks no index and
# a registry outage cannot turn a local run red. `.venv` is the environment built from them.
PIN = "pyyaml==6.0.3"
WHEELS = HERE / "wheels"
VENV = ROOT / ".venv"


def targets(directory=HERE):
    """Every file to run, in order, and every file left to `NOT_HERE`."""
    found = sorted({path.name for family in FAMILIES for path in directory.glob(family)})
    return (
        [directory / name for name in found if name not in NOT_HERE],
        [directory / name for name in sorted(NOT_HERE) if (directory / name).is_file()],
    )


def annotate(path, outcome):
    """Name a failed child in the run's annotations, where a folded group cannot hide it.

    `file=` makes GitHub link the script itself. A path from outside this repository — the
    self-test's temporary tree — is named rather than linked, since an absolute path here
    would point at a file the reader cannot open.
    """
    try:
        shown = path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        shown = path.name
    print(f"::error file={shown}::{shown} {outcome}", flush=True)


def stop(child):
    """Kill a hung child and everything it started.

    A check can start a server of its own, and killing only the Python process would leave
    that server writing into the step's log — after its group closed and beside the files
    that follow. `start_new_session` makes the child a session and process-group leader,
    so one signal to the group takes its children with it: SIGTERM first, SIGKILL for a
    child that ignores it. Windows starts no session, so there the child itself is killed.
    """
    kill_group = getattr(os, "killpg", None)
    for how in (signal.SIGTERM, signal.SIGKILL):
        try:
            if kill_group is None:
                child.kill()
            else:
                kill_group(child.pid, how)
        except ProcessLookupError:
            break
        try:
            child.wait(timeout=10)
            break
        except subprocess.TimeoutExpired:
            continue
    return child.returncode is not None


def last_line(output):
    """The last line a child wrote, so a failure reads as one line in the log."""
    lines = output.decode("utf-8", "replace").strip().splitlines()
    return lines[-1] if lines else "it wrote nothing"


def has_pyyaml(python):
    """Whether `python` can import the parser the workflow checks read YAML with."""
    done = subprocess.run([python, "-c", "import yaml"], capture_output=True)
    return done.returncode == 0


def venv_python():
    """The interpreter of the environment built beside the checkout."""
    folder, name = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return VENV / folder / name


def host_python_tag():
    """This interpreter's wheel tag: `cp312` on CPython 3.12."""
    return "cp{}{}".format(*sys.version_info[:2])


def host_platform_tag():
    """This machine's platform tag as a wheel writes it: `macosx_14_0_arm64`, `win_amd64`."""
    return sysconfig.get_platform().replace("-", "_").replace(".", "_")


# The platform families pip treats as one host: a manylinux wheel is a Linux wheel. Not
# `FAMILIES`, which is the file-name families above.
PLATFORM_FAMILIES = {"linux": ("linux", "manylinux", "musllinux")}


def tag_version(tag, prefix):
    """`(major, minor or None)` for a tag like `cp312` or `py3`; None for another prefix."""
    if not tag.startswith(prefix):
        return None
    digits = tag[len(prefix) :]
    if not digits.isdigit():
        return None
    return int(digits[0]), (int(digits[1:]) if len(digits) > 1 else None)


def interpreter_fits(tag, abi, host):
    """Whether one wheel interpreter tag, with its ABI tag, names this CPython."""
    if tag == host:
        return True
    wanted, current = tag_version(tag, "cp"), tag_version(host, "cp")
    if wanted and wanted[1] is not None and abi == "abi3":
        # An abi3 wheel built for an older minor loads in every later one.
        return wanted[0] == current[0] and wanted[1] <= current[1]
    if abi != "none":
        return False
    pure = tag_version(tag, "py")
    if pure is None or pure[0] != current[0]:
        return False
    return pure[1] is None or pure[1] <= current[1]


def platform_fits(tag, host):
    """Whether one wheel platform tag names this machine, by family and architecture."""
    if tag in (host, "any"):
        return True
    family = host.split("_", 1)[0]
    architecture = host.rsplit("_", 1)[-1]
    if family == "macosx" and tag.endswith("_universal2"):
        return True
    families = PLATFORM_FAMILIES.get(family, (family,))
    return tag.endswith("_" + architecture) and tag.startswith(families)


def wheel_fits(name, python_tag=None, platform_tag=None):
    """Whether a committed wheel is one this interpreter and platform could install.

    The wheel specification puts the interpreter, the ABI and the platform in the
    filename, and that is what is read here rather than asking pip, because the answer
    decides whether building `.venv` is worth a reader's wait: a "no" is what turns a
    silent fallback into a sentence naming the platform. A filename this cannot read
    counts as fitting, since a wrong "yes" only costs an install pip then refuses, while
    a wrong "no" would skip a wheel that works. The host tags are arguments so the rules
    can be pinned from a machine that is neither.
    """
    if not name.endswith(".whl"):
        return True
    parts = name[: -len(".whl")].split("-")
    if len(parts) < 5:
        return True
    interpreters, abi, platforms = parts[-3:]
    host_python = python_tag or host_python_tag()
    host_platform = platform_tag or host_platform_tag()
    if not any(interpreter_fits(tag, abi, host_python) for tag in interpreters.split(".")):
        return False
    return any(platform_fits(tag, host_platform) for tag in platforms.split("."))


def suite_python():
    """The interpreter to run the suite with, building `.venv` when PyYAML is missing.

    An interpreter that already has PyYAML runs the suite as it was started, which is what
    CI's legs and a host that installed the package both do. One that does not gets an
    environment filled from the wheels committed under `Tools/wheels`, so the command a
    reader is given works on a host with no index. Neither a failed build nor a failed
    install stops the run: every file that does not read YAML still runs, and the two that
    do name the package in their own message rather than this runner guessing for them.

    The one case that is said out loud before anything is built is a host no committed
    wheel covers — the wheels are the tags of CI's legs, not of every machine a
    contributor uses — since an install that cannot succeed only spends seconds and then
    leaves the two YAML readers to explain a parser missing for a reason they cannot see.
    """
    if has_pyyaml(sys.executable):
        return sys.executable
    python = venv_python()
    if python.exists() and has_pyyaml(str(python)):
        return str(python)
    found = sorted(path.name for path in WHEELS.glob("*.whl")) if WHEELS.is_dir() else []
    if not any(wheel_fits(name) for name in found):
        holds = "holds " + ", ".join(found) if found else "holds no wheel at all"
        print(
            f"PyYAML is missing and Tools/wheels has no wheel for {host_python_tag()} on "
            f"{host_platform_tag()}: it {holds}. Install {PIN} into this interpreter, or "
            "add that platform's wheel here, and the suite runs whole.",
            file=sys.stderr,
        )
        return sys.executable
    if not python.exists():
        built = subprocess.run(
            [sys.executable, "-m", "venv", str(VENV)], capture_output=True
        )
        if built.returncode != 0:
            print(
                f"PyYAML is missing and {VENV.name} could not be built: "
                + last_line(built.stderr),
                file=sys.stderr,
            )
            return sys.executable
    installed = subprocess.run(
        [
            str(python),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--quiet",
            "--no-index",
            "--find-links",
            str(WHEELS),
            PIN,
        ],
        capture_output=True,
    )
    if installed.returncode != 0:
        print(
            "PyYAML is missing and could not be installed from Tools/wheels: "
            + last_line(installed.stderr),
            file=sys.stderr,
        )
        return sys.executable
    print(f"PyYAML was missing: built {VENV.name} from Tools/wheels and run the suite in it")
    return str(python)


def run(path, timeout=TIMEOUT, python=None):
    """Run one file from the repository root; True when it passed.

    The group pair is GitHub's own log syntax, and it is closed in a `finally` so a child
    that dies still ends its section instead of swallowing every file after it. The
    annotation goes after the group ends: it is what the run's annotations show, and the
    group is what the log shows. A child still running at `timeout` is killed and
    annotated as a hang, which is the one failure that would otherwise leave no annotation
    at all and no file after it run.
    """
    print(f"::group::{path.name}", flush=True)
    hung = False
    try:
        child = subprocess.Popen(
            [python or sys.executable, str(path)],
            cwd=ROOT,
            start_new_session=hasattr(os, "killpg"),
        )
        try:
            status = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            hung = True
            stop(child)
            status = None
    finally:
        print("::endgroup::", flush=True)
    if hung:
        annotate(path, f"timed out after {timeout}s and was killed")
        return False
    if status != 0:
        annotate(path, f"exited with status {status}")
    return status == 0


def main(directory=HERE, python=None):
    ran, skipped = targets(directory)
    if not ran:
        print("no tool checks or self-tests found beside run-tests.py")
        return 1
    failures = [path.name for path in ran if not run(path, python=python)]
    for path in skipped:
        print(f"-- {path.name}: {NOT_HERE[path.name]}")
    print(f"{len(ran) - len(failures)} of {len(ran)} passed, {len(skipped)} left elsewhere")
    if failures:
        print("failed: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(python=suite_python()))
