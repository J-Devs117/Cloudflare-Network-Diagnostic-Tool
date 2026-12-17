#!/usr/bin/env python3
"""Regression check for the MCP installers.

Every installer must write config files whose "command" and first "args" entry
point at a real, absolute script that answers a JSON-RPC session. The installers
once wrote a relative "index.py", which MCP clients resolved against their own
working directory and could not launch.

Each installer must also write both config files, naming one server. They share a
folder, so an installer that wrote only one of them left the second install's
"mcp-server.json" beside the earlier "mcp-client.json", and a client that read the
client file launched the server the other file had replaced. The pass below runs
the installers a second time into one folder to hold that.

The unified installer must skip a `python3` older than the server's 3.8 floor and
install the Node server instead, because either runtime runs the server. A pass with
a fake 3.7 first on `PATH` holds that, so an old interpreter cannot block a working
Node install or leave a config for a server that will not start.

`installers/install-mcp-server.py` runs on Python alone, so it has no other runtime to
fall back to: its own source must open `main()` with a 3.8 floor guard that prints
FLOOR_MESSAGE to stderr and returns non-zero before it does any work, and this check reads
that source to hold the comparison, refusal body and message in place. `installers/cli.js`
likewise runs on Node alone: its source must test the 18 floor, a pass with a version
preload standing in for Node.js 16 holds the refusal, and `status` must verify that both
configs name one installed server. `status` accepts the server layouts the other
installers write, and changing either config file alone must still be refused. `status`
and `start` read the same config entry, so start runs the server that status checked and
passes the config `env` to it, and a directory, non-executable file or missing file is not
accepted as a launcher.

The two unified installers must also give the same error when neither runtime is
found, and that text must name both floors. The shell one named the 3.8 floor while the
Windows one still said "Python 3", so the two texts are compared here instead of being
trusted to stay equal, and both installers must test the Node.js 18 floor before they
use Node. A pass with a fake Node.js 16 on `PATH` holds that the shell one refuses it.
The Windows PowerShell installers probe candidates from `PATH`, so their source must
check an executable's signature before running the version probe; an unsigned file
later on `PATH` must never run with the installer's rights.

By default the installers in this repository are checked. Pass --installers-root
to check the copy inside an extracted release archive instead:

    python3 Tools/check-archive.py dist/v1.0.0/mcp-installer-pack.tar.gz
                                   --extract-to dist/pack
    python3 Tools/check-installers.py --installers-root dist/pack

With --installers-root the check keeps to the archive contract: it runs each packaged
installer, checks the configs that installer writes and handshakes the server. Packs older
than 1.0.2 use the single-config CLI contract they shipped and may print one startup
log line on stdout before JSON-RPC replies, so an intact older release pack can still be
verified. The source policy checks, floor refusal passes and CLI status layout checks run
only against this repository.
"""

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLIENT_ENTRY = ("servers", "cloudflare-diagnostics")
CONFIG_FILES = ("mcp-server.json", "mcp-client.json")
# Where the install lands under the home folder the check gives it. Windows keeps it
# under %APPDATA%, which the CLI and the Python installer read from that variable.
INSTALL_DIR = Path("Cloudflare-MCP") if os.name == "nt" else Path(".local") / "cloudflare-mcp"
PROTOCOL = "2024-11-05"
EXPECTED_TOOLS = ["dns_check", "doh_test", "trace_route", "health_score", "export_results"]
# The lowest version of each runtime the server runs on. Both unified installers print
# these two floors in one error, and both must test the Node.js one before they use Node.
PYTHON_FLOOR = "3.8"
NODE_FLOOR = "18"
# The line that opens the no-runtime branch of each unified installer. The check finds the
# message by that branch, so a rewording is compared and not missed by a stale literal.
NO_RUNTIME_BRANCHES = (
    ("install-mcp-unified.sh", 'PYTHON_AVAILABLE}" = false ] &&'),
    ("install-mcp-unified.ps1", "-not $python -and -not $node"),
)
SESSION = "".join(
    json.dumps(message) + "\n"
    for message in (
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": PROTOCOL,
                "capabilities": {},
                "clientInfo": {"name": "check-installers", "version": "0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "ping"},
    )
)

tree_root = REPO_ROOT
failures = []


def fail(message):
    print(f"FAIL: {message}", file=sys.stderr)
    failures.append(message)


def handshake(label, launcher, script):
    completed = subprocess.run(
        [launcher, script],
        input=SESSION,
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=30,
    )
    replies = {}
    for line in completed.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "id" in message:
            replies[message["id"]] = message

    result = replies.get(1, {}).get("result") or {}
    if result.get("protocolVersion") != PROTOCOL:
        return fail(
            f"{label}: answered protocol {result.get('protocolVersion')!r}, expected {PROTOCOL}"
        )
    tools = sorted(
        tool.get("name") for tool in (replies.get(2, {}).get("result") or {}).get("tools", [])
    )
    if tools != sorted(EXPECTED_TOOLS):
        return fail(f"{label}: tools/list returned {tools}, expected {EXPECTED_TOOLS}")
    if "result" not in replies.get(3, {}):
        return fail(f"{label}: ping failed")
    print(f"ok {label}: {launcher} {script} ({len(tools)} tools)")


def check_config(label, path, keys=()):
    if not path.is_file():
        return fail(f"{label}: {path} was not written")
    if path.read_bytes().startswith(b"\xef\xbb\xbf"):
        return fail(f"{label}: {path} starts with a UTF-8 byte order mark, which JSON parsers reject")
    entry = json.loads(path.read_text(encoding="utf-8"))
    for key in keys:
        entry = entry[key]

    launcher, script = entry["command"], entry["args"][0]
    if not Path(script).is_absolute():
        return fail(f"{label}: args[0] must be an absolute path, got {script!r}")
    if not Path(script).is_file():
        return fail(f"{label}: args[0] does not exist: {script}")
    if not (shutil.which(launcher) or os.access(launcher, os.X_OK)):
        return fail(f"{label}: command is not executable: {launcher}")

    handshake(label, launcher, script)


def check_cli_start(label, home, extra_env=None, allow_startup_log=False):
    """`cli.js start` hands its stdout to the server, so every line on it must be JSON-RPC.

    Packs older than 1.0.2 print one startup log line on stdout before the server starts,
    so archive mode allows one such line before the first reply. handshake() skips lines
    that are not JSON, which is how a log line printed before the server started went
    unnoticed: a client reads that line as its first message.
    """
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    completed = subprocess.run(
        [shutil.which("node"), "installers/cli.js", "start"],
        cwd=tree_root,
        env={
            **os.environ,
            "HOME": str(home),
            "USERPROFILE": str(home),
            "APPDATA": str(home),
            **(extra_env or {}),
        },
        input=SESSION,
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=30,
    )
    if completed.returncode != 0:
        return fail(f"{label}: exited {completed.returncode}: {completed.stderr.strip()[:200]}")
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    replies = 0
    startup_logs = 0
    for line in lines:
        try:
            message = json.loads(line)
        except ValueError:
            message = None
        if isinstance(message, dict) and message.get("jsonrpc") == "2.0":
            replies += 1
            continue
        if allow_startup_log and replies == 0 and startup_logs == 0:
            startup_logs += 1
            continue
        return fail(f"{label}: stdout carried non-JSON-RPC output: {line[:100]!r}")
    if replies != 3:
        return fail(f"{label}: expected 3 replies on stdout, got {replies}")
    if allow_startup_log:
        print(f"ok {label}: one startup log line is allowed, then JSON-RPC replies on stdout")
    else:
        print(f"ok {label}: stdout is JSON-RPC only")


def check_agreement(label, config_dir):
    """Both config files must name the same launcher and the same server script."""
    try:
        server = json.loads((config_dir / "mcp-server.json").read_text(encoding="utf-8"))
        client = json.loads((config_dir / "mcp-client.json").read_text(encoding="utf-8"))
        for key in CLIENT_ENTRY:
            client = client[key]
        server_entry = (server.get("command"), list(server.get("args") or []))
        client_entry = (client.get("command"), list(client.get("args") or []))
    except (OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        return fail(f"{label}: cannot compare the two config files: {error}")

    if server_entry != client_entry:
        return fail(
            f"{label}: mcp-server.json names {server_entry[0]} {server_entry[1]}, "
            f"mcp-client.json names {client_entry[0]} {client_entry[1]}"
        )
    print(f"ok {label}: both config files name one server")


def run_installer(label, command, home, path=None, client_config=True, agreement=True):
    home.mkdir(parents=True, exist_ok=True)
    environment = {**os.environ, "HOME": str(home)}
    if path is not None:
        environment["PATH"] = path
    if os.name == "nt":
        # Every installer reads %APPDATA% on Windows, so point that at the same folder
        # and the run writes nothing to the real profile.
        environment["APPDATA"] = str(home)
    completed = subprocess.run(
        command,
        cwd=tree_root,
        env=environment,
        capture_output=True,
        encoding="utf-8",
        text=True,
    )
    if completed.returncode != 0:
        return fail(f"{label}: installer exited {completed.returncode}: {completed.stderr.strip()}")

    config_dir = home / INSTALL_DIR / "config"
    check_config(f"{label} server config", config_dir / "mcp-server.json")
    if client_config:
        check_config(f"{label} client config", config_dir / "mcp-client.json", CLIENT_ENTRY)
    if agreement:
        check_agreement(label, config_dir)
    return config_dir


def no_runtime_message(name, anchor):
    """The text the installer's no-runtime branch prints, taken from its source."""
    path = tree_root / "installers" / name
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        return fail(f"{name}: cannot read the installer: {error}")
    for index, line in enumerate(lines):
        if anchor not in line:
            continue
        for following in lines[index + 1 :]:
            quoted = re.search(r'"([^"]*)"', following)
            if quoted:
                return quoted.group(1)
    return fail(f"{name}: found no message in the no-runtime branch")


def check_node_floor_is_probed(name):
    """A runtime found on `PATH` is not enough: each installer must test the 18 floor."""
    path = tree_root / "installers" / name
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        return fail(f"{name}: cannot read the installer: {error}")
    for line in lines:
        if "process.versions.node" in line and NODE_FLOOR in line:
            return
    return fail(f"{name}: it uses Node.js without testing the {NODE_FLOOR} floor")


def check_windows_candidates_are_trusted(name, functions):
    """A Windows installer must verify a candidate's signature before probing it.

    A later `PATH` entry can hold an unsigned `node.exe` or `python.exe`. The version
    probe executes the file, so checking the version result afterwards is too late; the
    trust check must come before each `& $candidate.Source` invocation.
    """
    path = tree_root / "installers" / name
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        return fail(f"{name}: cannot read the installer: {error}")
    if not any("Get-AuthenticodeSignature" in line for line in lines) or not any(
        "Status -eq" in line and "Valid" in line for line in lines
    ):
        return fail(f"{name}: it probes PATH candidates without checking their signature")
    for function in functions:
        try:
            start = next(
                index for index, line in enumerate(lines) if line.startswith(f"function {function}")
            )
            end = next(index for index in range(start + 1, len(lines)) if lines[index] == "}")
        except StopIteration:
            return fail(f"{name}: cannot find the {function} function")
        block = "\n".join(lines[start:end])
        trust_at = block.find("Test-TrustedExecutable")
        probe_at = block.find("& $candidate.Source")
        if trust_at < 0 or probe_at < 0 or trust_at > probe_at:
            return fail(f"{name}: {function} can run a PATH candidate before checking trust")
        if function == "Find-Python":
            resolved_at = block.find("sys.executable")
            check_at = block.find("Test-TrustedExecutable $resolved")
            probe_resolved_at = block.find("& $resolved")
            return_at = block.find("return [System.IO.Path]::GetFullPath($resolved)")
            if (
                resolved_at < 0
                or check_at < resolved_at
                or probe_resolved_at < check_at
                or return_at < probe_resolved_at
            ):
                return fail(
                    f"{name}: {function} does not check the signature of the interpreter a py.exe candidate resolves"
                )
    print(f"ok {name}: it checks candidate and resolved Python signatures before probing")


def check_cli_node_floor_is_probed(name):
    """The Node CLI has no other runtime, so its source must test the 18 floor first.

    Like the Python-only installer, the floor is one constant and one comparison, and the
    message must name the floor, so a removed or reworded check fails here instead of
    reaching a user.
    """
    path = tree_root / "installers" / name
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        return fail(f"{name}: cannot read the installer: {error}")
    if not any("process.versions.node" in line and "NODE_FLOOR" in line for line in lines):
        return fail(f"{name}: it runs without testing the Node.js {NODE_FLOOR} floor")
    if not any(re.search(r"\bNODE_FLOOR\s*=\s*18\b", line) for line in lines):
        return fail(f"{name}: its floor constant is not Node.js {NODE_FLOOR}")
    message = next((line for line in lines if "FLOOR_MESSAGE" in line and "=" in line), "")
    if f"Node.js {NODE_FLOOR}" not in message:
        return fail(f"{name}: its floor message does not name Node.js {NODE_FLOOR}")
    print(f"ok {name}: it tests the Node.js {NODE_FLOOR} floor before it runs")


NEGATIVE_FLOOR_SOURCE = '''\
PYTHON_FLOOR = (3, 8)
FLOOR_MESSAGE = "Python 3.8 or newer is required."

def main(argv):
    args = argv[1:]
    return install(args)

def install(args):
    if sys.version_info < PYTHON_FLOOR:
        print(FLOOR_MESSAGE, file=sys.stderr)
        return 1
    return 0
'''

EMPTY_FLOOR_SOURCE = '''\
PYTHON_FLOOR = (3, 8)
FLOOR_MESSAGE = "Python 3.8 or newer is required."

def main(argv):
    if sys.version_info < PYTHON_FLOOR:
        pass
    return install(argv)
'''

WRONG_FLOOR_SOURCE = NEGATIVE_FLOOR_SOURCE.replace(
    "PYTHON_FLOOR = (3, 8)", "PYTHON_FLOOR = (3, 7)"
)


def is_nonzero_int(node):
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, int)
        and not isinstance(node.value, bool)
        and node.value != 0
    )


def python_floor_refusal_problem(body):
    """Why a floor-guard body does not refuse the interpreter, or None."""
    prints_message = False
    returns_nonzero = False
    for statement in body:
        if isinstance(statement, ast.Return) and is_nonzero_int(statement.value):
            returns_nonzero = True
        if not isinstance(statement, ast.Expr) or not isinstance(statement.value, ast.Call):
            continue
        call = statement.value
        if not (isinstance(call.func, ast.Name) and call.func.id == "print"):
            continue
        names = {arg.id for arg in call.args if isinstance(arg, ast.Name)}
        destination = next((kw.value for kw in call.keywords if kw.arg == "file"), None)
        if (
            "FLOOR_MESSAGE" in names
            and isinstance(destination, ast.Attribute)
            and isinstance(destination.value, ast.Name)
            and destination.value.id == "sys"
            and destination.attr == "stderr"
        ):
            prints_message = True
    if not prints_message:
        return "its floor guard does not print FLOOR_MESSAGE to stderr"
    if not returns_nonzero:
        return "its floor guard does not return a non-zero exit code"
    return None


def python_floor_guard_problem(source):
    """Why `main()` does not open with the Python floor guard, or None."""
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return f"it does not parse as Python: {error.msg}"
    main_function = next(
        (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main"),
        None,
    )
    if main_function is None:
        return "it has no main() function"
    if not main_function.body:
        return "its main() is empty"
    guard = main_function.body[0]
    test = guard.test if isinstance(guard, ast.If) else None
    compare = test if isinstance(test, ast.Compare) else None
    left = compare.left if compare is not None else None
    if (
        compare is None
        or not isinstance(left, ast.Attribute)
        or not isinstance(left.value, ast.Name)
        or left.value.id != "sys"
        or left.attr != "version_info"
        or not any(isinstance(op, ast.Lt) for op in compare.ops)
        or not any(
            isinstance(comparator, ast.Name) and comparator.id == "PYTHON_FLOOR"
            for comparator in compare.comparators
        )
    ):
        return "its main() does not open with a sys.version_info < PYTHON_FLOOR guard"
    return python_floor_refusal_problem(guard.body)


def python_floor_value_problem(source):
    """Why the module-level PYTHON_FLOOR tuple is not the floor this check holds, or None."""
    expected = tuple(int(part) for part in PYTHON_FLOOR.split("."))
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return f"it does not parse as Python: {error.msg}"
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "PYTHON_FLOOR"
            for target in node.targets
        ):
            continue
        value = node.value
        if (
            isinstance(value, ast.Tuple)
            and all(
                isinstance(element, ast.Constant) and type(element.value) is int
                for element in value.elts
            )
        ):
            floor = tuple(element.value for element in value.elts)
            if floor == expected:
                return None
            return f"its PYTHON_FLOOR constant is {floor}, not Python {PYTHON_FLOOR}"
    return f"it has no PYTHON_FLOOR = {expected} constant"


def check_python_floor_is_probed(name):
    """The Python-only installer must test the 3.8 floor before it does any work.

    It runs on Python alone, so an old interpreter has nothing to fall back to. The
    floor is one constant and one comparison at the start of `main()`, followed by a
    refusal that prints the floor message to stderr and exits non-zero, so an old
    interpreter cannot reach --help, --version or status. Sources with the guard moved
    into `install()` and with a guard that only `pass`es are the negative controls.
    """
    path = tree_root / "installers" / name
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as error:
        return fail(f"{name}: cannot read the installer: {error}")
    lines = source.splitlines()
    if not any("sys.version_info" in line and "PYTHON_FLOOR" in line for line in lines):
        return fail(f"{name}: it runs without testing the Python {PYTHON_FLOOR} floor")
    problem = python_floor_guard_problem(source)
    if problem:
        return fail(f"{name}: {problem}; the floor must be checked before any command runs")
    problem = python_floor_value_problem(source)
    if problem:
        return fail(f"{name}: {problem}")
    if python_floor_guard_problem(NEGATIVE_FLOOR_SOURCE) is None:
        return fail(f"{name}: the Python floor check accepts a guard moved into install()")
    if python_floor_guard_problem(EMPTY_FLOOR_SOURCE) is None:
        return fail(f"{name}: the Python floor check accepts a guard with no refusal body")
    if python_floor_value_problem(WRONG_FLOOR_SOURCE) is None:
        return fail(f"{name}: the Python floor check accepts PYTHON_FLOOR = (3, 7)")
    message = next((line for line in lines if line.startswith("FLOOR_MESSAGE")), "")
    if f"Python {PYTHON_FLOOR}" not in message:
        return fail(f"{name}: its floor message does not name Python {PYTHON_FLOOR}")
    print(f"ok {name}: it tests the Python {PYTHON_FLOOR} floor at the start of main()")


def check_no_runtime_message_agrees():
    """Both unified installers must give one no-runtime error, and name both floors."""
    for name, _ in NO_RUNTIME_BRANCHES:
        check_node_floor_is_probed(name)
    messages = [no_runtime_message(name, anchor) for name, anchor in NO_RUNTIME_BRANCHES]
    if None in messages:
        return
    shell, windows = messages
    if shell != windows:
        return fail(
            "install-mcp-unified.sh and install-mcp-unified.ps1 give different "
            f"no-runtime errors: {shell!r} and {windows!r}"
        )
    for floor in (f"Python {PYTHON_FLOOR}+", f"Node.js {NODE_FLOOR}+"):
        if floor not in shell:
            return fail(f"the no-runtime error does not name {floor}: {shell!r}")
    print(f"ok unified installers: both test the Node.js {NODE_FLOOR} floor")
    print(f"ok unified installers: both say {shell!r} when no runtime is found")


def check_old_python_falls_back_to_node(workdir):
    """A `python3` older than 3.8 must not stop the unified installer from using Node.

    The Python floor is a skip in this installer, not a failure: the Windows unified
    installer already drops an old Python, and either runtime runs the server. A shim
    that fails the version probe stands in for 3.7, so the branch is pinned without an
    old interpreter on the host.
    """
    label = "install-mcp-unified.sh with Python 3.7"
    if os.name == "nt":
        print(f"-- {label}: the shim is a POSIX shell script")
        return
    if not shutil.which("node"):
        print(f"-- {label}: node is missing, so there is no fallback to check")
        return
    home = workdir / "python-3.7"
    shims = home / "shims"
    shims.mkdir(parents=True)
    python = shims / "python3"
    python.write_text(
        "#!/bin/sh\n"
        "# Older than the server's floor: the probe fails, and --version names it.\n"
        "case \"$1\" in\n"
        "  --version) echo 'Python 3.7.9'; exit 0 ;;\n"
        "esac\n"
        "exit 1\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    path = f"{shims}{os.pathsep}{os.environ.get('PATH', '')}"
    config_dir = run_installer(
        label, ["bash", "installers/install-mcp-unified.sh"], home, path=path
    )
    if config_dir is None:
        return
    server = config_dir / "mcp-server.json"
    if not server.is_file():
        return
    script = json.loads(server.read_text(encoding="utf-8"))["args"][0]
    if not script.endswith("server/node/index.js"):
        return fail(f"{label}: it configured {script!r}, not the Node server")
    print(f"ok {label}: Python 3.7 was skipped and the Node server was configured")


def check_old_node_is_refused(workdir):
    """A `node` older than 18 must be refused, with the same error as no runtime at all.

    Node.js 16 cannot load the server, so the unified shell installer must not configure
    it. Shims stand in for a host with Python 3.7 and Node.js 16, so the branch is pinned
    without an old interpreter on this machine.
    """
    label = "install-mcp-unified.sh with Node.js 16"
    if os.name == "nt":
        print(f"-- {label}: the shim is a POSIX shell script")
        return
    expected = no_runtime_message("install-mcp-unified.sh", NO_RUNTIME_BRANCHES[0][1])
    if expected is None:
        return
    home = workdir / "node-16"
    shims = home / "shims"
    shims.mkdir(parents=True)
    python = shims / "python3"
    python.write_text(
        "#!/bin/sh\n"
        "# Older than the server's floor: the probe fails, and --version names it.\n"
        "case \"$1\" in\n"
        "  --version) echo 'Python 3.7.9'; exit 0 ;;\n"
        "esac\n"
        "exit 1\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    node = shims / "node"
    node.write_text(
        "#!/bin/sh\n"
        "# Node.js 16: the version probe fails, and --version names the old version.\n"
        "case \"$1\" in\n"
        "  --version) echo 'v16.20.2'; exit 0 ;;\n"
        "esac\n"
        "exit 1\n",
        encoding="utf-8",
    )
    node.chmod(0o755)
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    completed = subprocess.run(
        ["bash", "installers/install-mcp-unified.sh"],
        cwd=tree_root,
        env={**os.environ, "HOME": str(home), "PATH": f"{shims}{os.pathsep}{os.environ.get('PATH', '')}"},
        capture_output=True,
        encoding="utf-8",
        text=True,
    )
    if completed.returncode == 0:
        return fail(f"{label}: the installer accepted the old Node.js")
    if expected not in completed.stderr:
        return fail(f"{label}: it did not print {expected!r}: {completed.stderr.strip()[:200]}")
    if (home / INSTALL_DIR / "config").exists():
        return fail(f"{label}: it wrote config files for a runtime that cannot run")
    print(f"ok {label}: it refused the old Node.js and printed the no-runtime error")


def archive_cli_is_legacy():
    """Whether this extracted pack predates the two-config CLI contract of 1.0.2.

    A 1.0.1 pack has no root VERSION (the file first appears after that release), so a
    missing or unreadable VERSION is treated as pre-1.0.2 instead of silently selecting
    the current contract. Tools/check-archive.py rejects a pack without a valid VERSION
    before extraction, so this only affects a direct --installers-root run.
    """
    try:
        version = (tree_root / "VERSION").read_text(encoding="utf-8").strip().lstrip("v")
        parts = tuple(int(part) for part in version.split("."))
    except (OSError, ValueError):
        return True
    return parts < (1, 0, 2)


def cli_env(home):
    return {
        **os.environ,
        "HOME": str(home),
        "USERPROFILE": str(home),
        "APPDATA": str(home),
    }


def check_old_node_cli_is_refused(workdir):
    """A Node older than 18 must be refused by cli.js before it writes any config.

    A preload that renames `process.versions.node` stands in for Node.js 16, so the floor
    is held without an old Node on the host and without a second installation.
    """
    label = "cli.js with Node.js 16"
    node = shutil.which("node")
    if not node:
        print(f"-- {label}: node is missing, so the floor cannot be checked")
        return
    home = workdir / "cli-node-16"
    home.mkdir(parents=True, exist_ok=True)
    preload = home / "old-node.cjs"
    preload.write_text(
        "Object.defineProperty(process.versions, 'node', { value: '16.20.2' });\n",
        encoding="utf-8",
    )
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    completed = subprocess.run(
        [node, "--require", str(preload), "installers/cli.js", "install"],
        cwd=tree_root,
        env=cli_env(home),
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=30,
    )
    if completed.returncode == 0:
        return fail(f"{label}: the CLI accepted the old Node.js")
    expected = "Node.js 18 or newer is required."
    if expected not in completed.stderr:
        return fail(f"{label}: it did not print {expected!r}: {completed.stderr.strip()[:200]}")
    if (home / INSTALL_DIR / "config").exists():
        return fail(f"{label}: it wrote config files for a runtime that cannot run")
    print(f"ok {label}: it refused the old Node.js before writing configs")


def run_cli_status(node, home):
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    return subprocess.run(
        [node, "installers/cli.js", "status"],
        cwd=tree_root,
        env=cli_env(home),
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=30,
    )


def check_cli_status(label, home):
    """`cli.js status` must pass on its own install and refuse either config changed
    alone, as well as configs that agree on another server."""
    node = shutil.which("node")
    if not node:
        print(f"-- {label}: node is missing, so status cannot be checked")
        return
    completed = run_cli_status(node, home)
    if completed.returncode != 0:
        return fail(
            f"{label}: status exited {completed.returncode}: "
            f"{(completed.stderr or completed.stdout).strip()[:200]}"
        )
    if "Install folder:" not in completed.stdout:
        return fail(f"{label}: status did not print the install folder")

    config_dir = home / INSTALL_DIR / "config"
    original = {name: (config_dir / name).read_bytes() for name in CONFIG_FILES}

    def restore():
        for name, content in original.items():
            (config_dir / name).write_bytes(content)

    def edit_config(name, field, value):
        path = config_dir / name
        data = json.loads(original[name].decode("utf-8"))
        entry = data
        if name == "mcp-client.json":
            for key in CLIENT_ENTRY:
                entry = entry[key]
        entry[field] = value
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def point_somewhere_else(name):
        edit_config(name, "args", [str(home / "not-the-server.js")])

    mismatch = "The two config files name different servers"
    try:
        for name in CONFIG_FILES:
            restore()
            point_somewhere_else(name)
            completed = run_cli_status(node, home)
            if completed.returncode == 0:
                return fail(f"{label}: status accepted {name} pointing at another server")
            if mismatch not in completed.stdout + completed.stderr:
                return fail(f"{label}: status did not report the config mismatch for {name}")
            print(f"ok {label}: {name} alone is refused")

        restore()
        for name in CONFIG_FILES:
            point_somewhere_else(name)
        completed = run_cli_status(node, home)
        if completed.returncode == 0:
            return fail(f"{label}: status accepted configs pointing at another server")
        warning = "does not select an installed server"
        if warning not in completed.stdout + completed.stderr:
            return fail(f"{label}: status did not say {warning!r}")
        print(f"ok {label}: it verifies both configs name the installed server")

        restore()
        edit_config("mcp-server.json", "env", {"PYTHONUNBUFFERED": "0"})
        completed = run_cli_status(node, home)
        if completed.returncode == 0:
            return fail(f"{label}: status accepted a config env difference")
        if mismatch not in completed.stdout + completed.stderr:
            return fail(f"{label}: status did not report the config env mismatch")
        print(f"ok {label}: a config env difference is refused")

        restore()
        directory = home / "launcher-directory"
        directory.mkdir(parents=True, exist_ok=True)
        for name in CONFIG_FILES:
            edit_config(name, "command", str(directory))
        completed = run_cli_status(node, home)
        if completed.returncode == 0:
            return fail(f"{label}: status accepted a directory as the launcher")
        if warning not in completed.stdout + completed.stderr:
            return fail(f"{label}: status did not refuse a directory launcher with {warning!r}")
        print(f"ok {label}: a directory launcher is refused")

        restore()
        # A .cmd file needs a shell on Windows, and this file has no execute bit on POSIX.
        plain = home / "launcher.cmd"
        plain.write_text("not a directly runnable launcher\n", encoding="utf-8")
        if os.name != "nt":
            plain.chmod(0o644)
        for name in CONFIG_FILES:
            edit_config(name, "command", str(plain))
        completed = run_cli_status(node, home)
        if completed.returncode == 0:
            return fail(f"{label}: status accepted a non-executable file as the launcher")
        if warning not in completed.stdout + completed.stderr:
            return fail(f"{label}: status did not refuse a non-executable launcher")
        print(f"ok {label}: a non-executable launcher is refused")
    finally:
        restore()


def check_cli_status_layouts(label, workdir):
    """`cli.js status` must accept every server layout the other installers write.

    The unified installers write server/node or server/python, and the Python installers
    write server/index.py or server/python/index.py. A flat Node server left by `cli.js
    install` must not make status reject a config that names one of those files.
    """
    node = shutil.which("node")
    if not node:
        print(f"-- {label}: node is missing, so the layouts cannot be checked")
        return
    home = workdir / "cli-server-layouts"
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    install = subprocess.run(
        [node, "installers/cli.js", "install"],
        cwd=tree_root,
        env=cli_env(home),
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=30,
    )
    if install.returncode != 0:
        return fail(f"{label}: install exited {install.returncode}")
    config_dir = home / INSTALL_DIR / "config"
    original = {name: (config_dir / name).read_bytes() for name in CONFIG_FILES}
    def write_layout(command, script):
        for name in CONFIG_FILES:
            data = json.loads(original[name].decode("utf-8"))
            entry = data
            if name == "mcp-client.json":
                for key in CLIENT_ENTRY:
                    entry = entry[key]
            entry["command"] = command
            entry["args"] = [str(script)]
            (config_dir / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    layouts = (
        ("server/node/index.js", node),
        ("server/index.py", sys.executable),
        ("server/python/index.py", sys.executable),
    )
    for layout, launcher in layouts:
        if not Path(launcher).is_absolute():
            print(f"-- {label}: {launcher} is not absolute")
            continue
        script = home / INSTALL_DIR / layout
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("// installed server\n", encoding="utf-8")
        write_layout(launcher, script)
        completed = run_cli_status(node, home)
        if completed.returncode != 0:
            return fail(
                f"{label}: status rejected {layout}: "
                f"{(completed.stderr or completed.stdout).strip()[:200]}"
            )
        if "Install folder:" not in completed.stdout:
            return fail(f"{label}: status did not print the install folder for {layout}")
        print(f"ok {label}: it accepts the {layout} layout")

    # A flat Node install keeps working when status runs under another supported
    # executable than the Node path recorded in the two configs.
    flat = home / INSTALL_DIR / "server" / "index.js"
    write_layout(sys.executable, flat)
    completed = run_cli_status(node, home)
    if completed.returncode != 0:
        return fail(
            f"{label}: status rejected the configured executable for the flat layout: "
            f"{(completed.stderr or completed.stdout).strip()[:200]}"
        )
    print(f"ok {label}: it accepts the executable recorded in the flat Node configs")


def check_cli_start_uses_configured_server(label, workdir):
    """`cli.js start` must launch the entry the configs select, not a stale flat file."""
    node = shutil.which("node")
    if not node:
        print(f"-- {label}: node is missing, so start cannot be checked")
        return
    home = workdir / "cli-start-config"
    home.mkdir(parents=True, exist_ok=True)
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    completed = subprocess.run(
        [node, "installers/cli.js", "install"],
        cwd=tree_root,
        env=cli_env(home),
        capture_output=True,
        encoding="utf-8",
        text=True,
        timeout=30,
    )
    if completed.returncode != 0:
        return fail(f"{label}: install exited {completed.returncode}")
    config_dir = run_installer(
        f"{label} Python install",
        [sys.executable, "installers/install-mcp-server.py", "install"],
        home,
    )
    if config_dir is None:
        return
    # The Python install selected server/index.py; a stale flat Node server left by the
    # CLI must not be what `start` launches. Its configs set PYTHONUNBUFFERED=1, and the
    # check environment sets it to 0, so inheritance alone cannot satisfy the server.
    server = home / INSTALL_DIR / "server" / "index.py"
    first_line, separator, rest = server.read_text(encoding="utf-8").partition("\n")
    server.write_text(
        first_line
        + separator
        + "import os as _env_os\nimport sys as _env_sys\n"
        + "if _env_os.environ.get('PYTHONUNBUFFERED') != '1':\n"
        + "    print('config env was not passed to the server', file=_env_sys.stderr)\n"
        + "    _env_sys.exit(2)\n"
        + rest,
        encoding="utf-8",
    )
    flat = home / INSTALL_DIR / "server" / "index.js"
    flat.write_text("throw new Error('stale flat Node server ran');\n", encoding="utf-8")
    check_cli_start(label, home, extra_env={"PYTHONUNBUFFERED": "0"})


def main():
    global tree_root

    parser = argparse.ArgumentParser(description="Check that the installers write launchable configs.")
    parser.add_argument(
        "--installers-root",
        metavar="DIR",
        help="check the installers in this tree, for example an extracted release archive",
    )
    args = parser.parse_args()

    archive = args.installers_root is not None
    if archive:
        if not args.installers_root.strip():
            print("FAIL: --installers-root needs a directory", file=sys.stderr)
            return 1
        tree_root = Path(args.installers_root).resolve()
    if not (tree_root / "installers").is_dir():
        print(f"FAIL: {tree_root} has no installers directory", file=sys.stderr)
        return 1
    print(f"checking installers in {tree_root}")
    if not archive:
        check_no_runtime_message_agrees()
        check_windows_candidates_are_trusted("install-mcp-unified.ps1", ("Find-Python", "Find-Node"))
        check_windows_candidates_are_trusted("install-mcp-server.ps1", ("Find-Python",))
        check_cli_node_floor_is_probed("cli.js")
        check_python_floor_is_probed("install-mcp-server.py")

    # Packs older than 1.0.2 shipped a CLI that wrote only mcp-server.json and logged on
    # stdout at start; archive verification checks them against that single-config
    # contract instead of the current one.
    legacy_cli = archive and archive_cli_is_legacy()
    cli_options = {"client_config": False, "agreement": False} if legacy_cli else {}

    installers = [
        ("install-mcp-server.sh", ["bash", "installers/install-mcp-server.sh"]),
        ("install-mcp-unified.sh", ["bash", "installers/install-mcp-unified.sh"]),
        ("install-mcp-server.py", [sys.executable, "installers/install-mcp-server.py"]),
    ]
    node = shutil.which("node")
    if node:
        installers.append(("cli.js", [node, "installers/cli.js", "install"]))

    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        for label, command in installers:
            options = cli_options if label == "cli.js" else {}
            run_installer(label, command, workdir / "alone" / label, **options)

        if node:
            check_cli_start(
                "cli.js start",
                workdir / "alone" / "cli.js",
                allow_startup_log=legacy_cli,
            )
            if not archive:
                check_cli_status("cli.js status", workdir / "alone" / "cli.js")
                check_cli_status_layouts("cli.js status with installer layouts", workdir)
                check_cli_start_uses_configured_server("cli.js start uses the configured server", workdir)

        # One folder, one installer after another. The checks run after each install,
        # so an installer that overwrote only one of the two files fails here even
        # though the install alone passed above.
        print("installing every installer again into one folder")
        shared = workdir / "shared"
        for label, command in installers:
            options = cli_options if label == "cli.js" else {}
            run_installer(f"{label} into a used folder", command, shared, **options)

        if not archive:
            check_old_python_falls_back_to_node(workdir)
            check_old_node_is_refused(workdir)
            check_old_node_cli_is_refused(workdir)

    if failures:
        print(f"{len(failures)} installer check(s) failed", file=sys.stderr)
        return 1
    print("All installer configs point at a launchable server")
    return 0


if __name__ == "__main__":
    sys.exit(main())
