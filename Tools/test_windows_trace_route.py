#!/usr/bin/env python3
"""Test the Windows branch of `trace_route`, and the quoting the harnesses hand node,
without Windows.

Both servers pick `tracert` only when the platform is Windows, so on Linux — which is
where every pull request is validated — the command shape the Windows CI job runs is
never exercised until that job starts. This test forces the branch and puts a fake
`tracert` on `PATH`, so it runs on every pull request with no network:

- a shim that prints a real three-line `tracert` transcript must make both servers return
  `status: ok` with the destination in the output, and must be invoked as exactly
  `tracert -d -h 15 -w 300 <destination>` — the flags bound reverse DNS and the run;
- a shim that exits 1 with the message Windows writes when the route fails must surface
  as `status: error` in both servers, with `returnCode: 1` and the text in `output`, so
  both outcomes carry the same keys;
- with no `tracert` on `PATH` at all, both servers must say `unavailable` rather than
  claim a trace;
- every harness that preloads a stub through `NODE_OPTIONS` must quote a Windows-shaped
  path with forward slashes, because `NODE_OPTIONS` is split with shell-like quoting and
  a backslash inside the quotes is an escape — node then looks for `D:a...stub.cjs`,
  exits with `Cannot find module` and reads no request at all;
- `trace_route` must run only a binary `PATH` names and can execute, so a `tracert` the
  working directory holds, or a file on `PATH` that is not executable, is `unavailable`
  rather than a trace or an error. Windows' `CreateProcess` searches the working
  directory and its own `System32`, which is how the Python server traced where the Node
  server reported `unavailable`.
- a utility that exists but cannot start must return the shared `Request failed` message
  on both servers. Without `CNDT_DEBUG`, stderr stays empty; with it, the detailed error
  is written to stderr instead of caller output.

What it does not prove, and the Windows job still has to: a real `tracert` on a real
Windows host, Windows PowerShell 5.1 parsing the installers, and the runner's own
`pwsh`. The quoting and `PATH` cases run here against Windows-shaped paths rather than
a Windows host. `Validate` runs this as `Test the Windows tracert branch`.

    python3 Tools/test_windows_trace_route.py

Stdlib plus node, which `Validate` sets up.
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parent.parent
SERVER_PY = ROOT / "server" / "index.py"
SERVER_JS = ROOT / "server" / "index.js"
DESTINATION = "127.0.0.1"
EXPECTED_ARGV = ["-d", "-h", "15", "-w", "300", DESTINATION]
GOOD_OUTPUT = (
    "Tracing route to 127.0.0.1 over a maximum of 15 hops\n"
    "  1     0 ms     0 ms     0 ms  127.0.0.1\n"
    "Trace complete."
)
FAILURE_TEXT = "tracert: write error: The semaphore timeout period has expired."

# A Windows temporary directory, which `str()` renders with backslashes and `as_posix()`
# with forward slashes. The harnesses see a real one on the Windows job; PureWindowsPath
# produces the same two renderings on Linux, so the quoting is pinned here.
WINDOWS_WORKDIR = PureWindowsPath("D:/a/_temp/1a2b3c")

# Each harness that hides node's surroundings behind a stubbed preload, and the stub it
# names. The builder takes the workdir and its DoH fixture's port, plus the log paths
# test_injection.py records to.
HARNESSES = (
    ("Tools/check-conformance.py", "node-probe-stub.cjs", lambda module: module.build_env(WINDOWS_WORKDIR, 4444)),
    ("Tools/test_parity.py", "node-dns-stub.cjs", lambda module: module.build_env(WINDOWS_WORKDIR, 4444)),
    ("Tools/test_injection.py", "node-resolver-stub.cjs", lambda module: module.build_env(WINDOWS_WORKDIR, "trace.log", "dns.log")),
)

failures = []


def expect(condition, label, detail=""):
    if condition:
        print(f"ok {label}")
    else:
        failures.append(f"{label}{': ' + detail if detail else ''}")
        print(f"FAIL {label}{': ' + detail if detail else ''}", file=sys.stderr)


def shim(directory, body):
    path = directory / "tracert"
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def trace_with_python_captured(platform="win32"):
    """`trace_route` from the Python server, with its stderr and platform forced."""
    spec = importlib.util.spec_from_file_location("diagnostic_server", SERVER_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original = sys.platform
    stderr = io.StringIO()
    sys.platform = platform
    try:
        with contextlib.redirect_stderr(stderr):
            result = module.DiagnosticServer().trace_route(DESTINATION)
    finally:
        sys.platform = original
    return result, stderr.getvalue()


def trace_with_python(platform="win32"):
    """`trace_route` from the Python server, with the platform forced for the call."""
    return trace_with_python_captured(platform)[0]


def trace_with_node(directory, with_stderr=False):
    harness = directory / "harness.mjs"
    harness.write_text(
        "import DiagnosticServer from "
        + json.dumps(SERVER_JS.as_uri())
        + ";\n"
        "Object.defineProperty(process, 'platform', { value: 'win32' });\n"
        "const result = await new DiagnosticServer().traceRoute("
        + json.dumps(DESTINATION)
        + ");\n"
        "process.stdout.write(JSON.stringify(result));\n",
        encoding="utf-8",
    )
    completed = subprocess.run(
        ["node", str(harness)],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=60,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"node harness exited {completed.returncode}: {completed.stderr.strip()[:400]}"
        )
    result = json.loads(completed.stdout)
    return (result, completed.stderr) if with_stderr else result


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def node_options_checks():
    """A preload quoted from a Windows path must survive node's `NODE_OPTIONS` parser.

    `NODE_OPTIONS` is split with shell-like quoting, so a backslash inside the quotes is
    an escape: `--require "D:\\a\\stub.cjs"` sends node after `D:astub.cjs`, which exits
    with `Cannot find module` before it reads a single request. On the Windows job that
    looked like a trace failure, in the step named after `tracert`.
    """
    for relative, stub, build in HARNESSES:
        try:
            module = load_module("harness_" + Path(relative).stem.replace("-", "_"), ROOT / relative)
            options = build(module)["NODE_OPTIONS"]
        except Exception as error:  # a harness that cannot build its environment is it
            expect(False, f"{relative} builds NODE_OPTIONS", f"{type(error).__name__}: {error}")
            continue
        expected = f'--require "{WINDOWS_WORKDIR.as_posix()}/{stub}"'
        expect(options.endswith(expected), f"{relative} preloads its stub with forward slashes", options)
        expect("\\" not in options, f"{relative} leaves no backslash for NODE_OPTIONS to unescape", options)


def path_resolution_checks():
    """`trace_route` must run only what `PATH` names and can execute, as Node does.

    Both cases are visible on Linux, so this fails here rather than on the next push:
    spawning a file `PATH` names but cannot execute raises, while the resolver skips it,
    and a bare name only the working directory holds is not found at all — which is
    exactly where Windows' `CreateProcess` differs.
    """
    server = load_module("windows_trace_server", SERVER_PY)
    if not hasattr(server, "find_on_path"):
        expect(False, "trace_route resolves its binary through PATH", "server/index.py has no find_on_path")
        return
    original_path = os.environ["PATH"]
    original_platform = sys.platform
    original_cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        named = root / "named"
        elsewhere = root / "elsewhere"
        named.mkdir()
        elsewhere.mkdir()
        shim(elsewhere, GOOD_OUTPUT)
        sys.platform = "win32"
        try:
            os.environ["PATH"] = str(named)
            os.chdir(elsewhere)
            hidden = server.DiagnosticServer().trace_route(DESTINATION)
            expect(
                hidden.get("status") == "unavailable",
                "a tracert PATH does not name is unavailable",
                json.dumps(hidden),
            )
            expect(
                server.find_on_path("tracert") is None,
                "find_on_path ignores the working directory",
                str(server.find_on_path("tracert")),
            )
            os.chdir(original_cwd)

            # Named by PATH, but not runnable: spawning it would raise, so it is no
            # candidate.
            not_runnable = named / "tracert"
            not_runnable.write_text("#!/bin/sh\necho should not have run\n", encoding="utf-8")
            not_runnable.chmod(0o644)
            expect(
                server.find_on_path("tracert") is None,
                "find_on_path skips a file it cannot execute",
                str(server.find_on_path("tracert")),
            )
            unrunnable = server.DiagnosticServer().trace_route(DESTINATION)
            expect(
                unrunnable.get("status") == "unavailable",
                "trace_route does not spawn a file it cannot execute",
                json.dumps(unrunnable),
            )

            # PATHEXT: on Windows the binary is tracert.EXE, and the bare name is no file.
            not_runnable.unlink()
            executable = named / "tracert.EXE"
            executable.write_text("#!/bin/sh\nprintf '%s\\n' '" + DESTINATION + "'\n", encoding="utf-8")
            executable.chmod(0o755)
            expect(
                server.find_on_path("tracert") == str(executable),
                "PATHEXT finds tracert.EXE",
                str(server.find_on_path("tracert")),
            )
            traced = server.DiagnosticServer().trace_route(DESTINATION)
            expect(
                traced.get("status") == "ok" and traced.get("returnCode") == 0 and DESTINATION in traced.get("output", ""),
                "the tracert.EXE on PATH is run",
                json.dumps(traced),
            )
        finally:
            os.environ["PATH"] = original_path
            sys.platform = original_platform
            os.chdir(original_cwd)


def spawn_failure_checks():
    """A utility that cannot start returns the shared message, and logs only for CNDT_DEBUG."""
    if os.name == "nt":
        return
    server = load_module("windows_trace_failure_server", SERVER_PY)
    original_path = os.environ["PATH"]
    saved_debug = os.environ.pop("CNDT_DEBUG", None)

    def python_trace(bindir):
        os.environ["PATH"] = f"{bindir}{os.pathsep}{original_path}"
        try:
            return trace_with_python_captured()
        finally:
            os.environ["PATH"] = original_path

    def node_trace(directory, bindir):
        os.environ["PATH"] = f"{bindir}{os.pathsep}{original_path}"
        try:
            return trace_with_node(directory, with_stderr=True)
        finally:
            os.environ["PATH"] = original_path

    def expect_shared(result, label):
        expect(
            result.get("status") == "error" and result.get("error") == server.REQUEST_FAILED_MESSAGE,
            label,
            json.dumps(result),
        )

    try:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            bindir = directory / "bin"
            bindir.mkdir()
            tracert = bindir / "tracert"

            # Python: an executable file in an invalid format makes spawn raise.
            tracert.write_bytes(b"\x7fELFnotreally")
            tracert.chmod(0o755)
            python_failed, python_stderr = python_trace(bindir)
            expect_shared(python_failed, "python trace failure returns the shared message")
            expect(python_stderr == "", "python trace failure is quiet without CNDT_DEBUG", repr(python_stderr[:300]))
            os.environ["CNDT_DEBUG"] = "1"
            python_failed, python_stderr = python_trace(bindir)
            os.environ.pop("CNDT_DEBUG", None)
            expect_shared(python_failed, "python trace failure returns the shared message with CNDT_DEBUG")
            expect(
                "trace_route failed:" in python_stderr and "Exec format error" in python_stderr,
                "python trace failure logs the detailed error with CNDT_DEBUG",
                repr(python_stderr[:300]),
            )

            # Node: a non-executable tracert on PATH makes spawnSync report EACCES.
            tracert.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            tracert.chmod(0o644)
            node_failed, node_stderr = node_trace(directory, bindir)
            expect_shared(node_failed, "node trace failure returns the shared message")
            expect(node_stderr == "", "node trace failure is quiet without CNDT_DEBUG", repr(node_stderr[:300]))
            os.environ["CNDT_DEBUG"] = "1"
            node_failed, node_stderr = node_trace(directory, bindir)
            os.environ.pop("CNDT_DEBUG", None)
            expect_shared(node_failed, "node trace failure returns the shared message with CNDT_DEBUG")
            expect(
                "trace_route failed:" in node_stderr and "EACCES" in node_stderr,
                "node trace failure logs the detailed error with CNDT_DEBUG",
                repr(node_stderr[:300]),
            )
    finally:
        os.environ["PATH"] = original_path
        if saved_debug is None:
            os.environ.pop("CNDT_DEBUG", None)
        else:
            os.environ["CNDT_DEBUG"] = saved_debug


def main():
    if shutil.which("node") is None:
        print("FAIL: node is not on PATH; Validate sets it up", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        bindir = directory / "bin"
        bindir.mkdir()
        log = directory / "argv.log"
        original_path = os.environ["PATH"]

        # 1. A working tracert: both servers trace, with the Windows flags.
        shim(
            bindir,
            'echo "$@" >> ' + str(log) + "\ncat <<'OUT'\n" + GOOD_OUTPUT + "\nOUT",
        )
        os.environ["PATH"] = f"{bindir}{os.pathsep}{original_path}"
        try:
            python_ok = trace_with_python()
            node_ok = trace_with_node(directory)
        finally:
            os.environ["PATH"] = original_path
        argv_calls = [line.strip() for line in log.read_text(encoding="utf-8").splitlines()]
        expect(
            len(argv_calls) == 2 and all(call == " ".join(EXPECTED_ARGV) for call in argv_calls),
            "both servers invoke tracert with the Windows flags",
            f"argv was {argv_calls}",
        )
        expect(
            python_ok.get("status") == "ok" and python_ok.get("returnCode") == 0,
            "python trace succeeds",
            json.dumps(python_ok),
        )
        expect(
            DESTINATION in python_ok.get("output", ""),
            "python output mentions the destination",
            json.dumps(python_ok),
        )
        expect(
            node_ok.get("status") == "ok" and node_ok.get("returnCode") == 0 and DESTINATION in node_ok.get("output", ""),
            "node trace succeeds",
            json.dumps(node_ok),
        )
        expect(
            set(python_ok) == set(node_ok),
            "both success results carry the same keys",
            f"{sorted(python_ok)} / {sorted(node_ok)}",
        )

        # 2. A tracert that fails: both servers report the failure, not a trace.
        shim(bindir, f'echo "{FAILURE_TEXT}" >&2\nexit 1')
        os.environ["PATH"] = f"{bindir}{os.pathsep}{original_path}"
        try:
            python_failed = trace_with_python()
            node_failed = trace_with_node(directory)
        finally:
            os.environ["PATH"] = original_path
        expect(
            python_failed.get("status") == "error" and python_failed.get("returnCode") == 1,
            "python reports the failed trace",
            json.dumps(python_failed),
        )
        expect(
            FAILURE_TEXT in python_failed.get("output", ""),
            "python surfaces tracert's message",
            json.dumps(python_failed),
        )
        expect(
            node_failed.get("status") == "error"
            and node_failed.get("returnCode") == 1
            and FAILURE_TEXT in node_failed.get("output", ""),
            "node reports the failed trace with its message",
            json.dumps(node_failed),
        )
        expect(
            set(python_failed) == set(node_failed),
            "both failure results carry the same keys",
            f"{sorted(python_failed)} / {sorted(node_failed)}",
        )

        # 3. No tracert at all: both say unavailable rather than inventing a trace.
        (bindir / "tracert").unlink()
        os.environ["PATH"] = f"{bindir}{os.pathsep}{original_path}"
        try:
            python_missing = trace_with_python()
            node_missing = trace_with_node(directory)
        finally:
            os.environ["PATH"] = original_path
        expect(
            python_missing.get("status") == "unavailable"
            and node_missing.get("status") == "unavailable",
            "both servers say unavailable when tracert is missing",
            f"{json.dumps(python_missing)} / {json.dumps(node_missing)}",
        )

    node_options_checks()
    path_resolution_checks()
    spawn_failure_checks()

    if failures:
        print(f"{len(failures)} failure(s)", file=sys.stderr)
        return 1
    print("Windows branch: flags, outcomes, spawn failure, preload quoting and PATH resolution agree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
