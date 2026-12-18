#!/usr/bin/env python3
"""Test the `CNDT_*_TIMEOUT_MS` settings in both servers, with no network.

Each server reads three timeouts from its environment in whole milliseconds:
`CNDT_DOH_TIMEOUT_MS` (default 5000), `CNDT_TRACE_TIMEOUT_MS` (default 20000) and
`CNDT_HEALTH_TIMEOUT_MS` (default 3000). This holds the two readings to each other:

- the same set of strings is accepted, rejected and defaulted by both parsers, including
  the cases where the runtimes' own rules differ (`²` is a digit to Python's
  `str.isdigit`, U+FEFF is whitespace to JavaScript's `trim`);
- a rejected value writes the same one stderr line from both servers and keeps the
  default, and an unset or valid value writes nothing, so a normal start stays silent;
- a short `CNDT_DOH_TIMEOUT_MS` really bounds a request to a loopback endpoint that
  never answers, with the same message from both servers;
- a short `CNDT_TRACE_TIMEOUT_MS` really bounds a `traceroute` that never exits, as
  `status: "error"` with no `returnCode` from both servers.

`health_score` dials 1.1.1.1, so its timeout is covered by the parser cases only.

    python3 Tools/test_timeout_config.py

Stdlib plus node.
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER_PY = ROOT / "server" / "index.py"
SERVER_JS = ROOT / "server" / "index.js"
NAMES = ("CNDT_DOH_TIMEOUT_MS", "CNDT_TRACE_TIMEOUT_MS", "CNDT_HEALTH_TIMEOUT_MS")
# (raw value, the value both servers must read for a 5000 default, whether it warns)
CASES = (
    (None, 5000, False),
    ("", 5000, False),
    ("  \t", 5000, False),
    ("100", 100, False),
    ("120000", 120000, False),
    (" 2500\t", 2500, False),
    ("0100", 100, False),
    ("99", 5000, True),
    ("120001", 5000, True),
    ("0", 5000, True),
    ("-1", 5000, True),
    ("1.5", 5000, True),
    ("1e3", 5000, True),
    ("abc", 5000, True),
    ("1000ms", 5000, True),
    ("\u00b2", 5000, True),
    ("\ufeff5000", 5000, True),
    ("\u0661\u0660\u0660\u0660", 5000, True),
)
WARNING = "{name} ignored: expected whole milliseconds from 100 to 120000; using 5000"

failures = []


def expect(condition, label, detail=""):
    if condition:
        print(f"ok {label}")
    else:
        failures.append(f"{label}{': ' + detail if detail else ''}")


def run(command, env, timeout=30):
    full_env = {k: v for k, v in os.environ.items() if not k.startswith("CNDT_")}
    full_env.update(env)
    return subprocess.run(
        command, cwd=ROOT, env=full_env, capture_output=True, encoding="utf-8",
        errors="replace", timeout=timeout,
    )


def python_parse(name, raw):
    script = (
        "import importlib.util, json, sys\n"
        f"spec = importlib.util.spec_from_file_location('s', {str(SERVER_PY)!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        "name, raw = sys.argv[1], json.loads(sys.argv[2])\n"
        "print(json.dumps(m.timeout_setting(name, 5000, {} if raw is None else {name: raw})))\n"
    )
    return run([sys.executable, "-c", script, name, json.dumps(raw, ensure_ascii=True)], {})


def node_parse(name, raw):
    # The parser is not exported, so the harness reads it from the module's own source:
    # what is tested is the function the server runs, not a copy of it.
    script = (
        "const fs = require('node:fs');\n"
        f"const src = fs.readFileSync({json.dumps(str(SERVER_JS))}, 'utf8');\n"
        "const start = src.indexOf('const TIMEOUT_MIN_MS');\n"
        "const end = src.indexOf('const TRACE_TIMEOUT_MS');\n"
        "const timeoutSetting = new Function(src.slice(start, end) + 'return timeoutSetting;')();\n"
        "const [name, encoded] = process.argv.slice(1);\n"
        "const raw = JSON.parse(encoded);\n"
        "console.log(JSON.stringify(timeoutSetting(name, 5000, raw === null ? {} : { [name]: raw })));\n"
    )
    return run(["node", "-e", script, name, json.dumps(raw, ensure_ascii=True)], {})


def parser_checks():
    for name in NAMES:
        for raw, expected, warns in CASES:
            label = f"{name}={raw!a}"
            results = {"python": python_parse(name, raw), "node": node_parse(name, raw)}
            warning = WARNING.format(name=name) + "\n" if warns else ""
            for runtime, completed in results.items():
                expect(completed.returncode == 0, f"{runtime} {label} runs", completed.stderr[:300])
                expect(completed.stdout.strip() == str(expected), f"{runtime} {label} reads {expected}", completed.stdout.strip())
                expect(completed.stderr == warning, f"{runtime} {label} stderr", repr(completed.stderr))


def call_python(method, argument, env):
    script = (
        "import importlib.util, json, sys\n"
        f"spec = importlib.util.spec_from_file_location('s', {str(SERVER_PY)!r})\n"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)\n"
        f"print(json.dumps(getattr(m.DiagnosticServer(), {method!r})(sys.argv[1])))\n"
    )
    return run([sys.executable, "-c", script, argument], env)


def call_node(method, argument, env, directory):
    harness = Path(directory) / f"{method}.mjs"
    harness.write_text(
        f"import DiagnosticServer from {json.dumps(SERVER_JS.as_uri())};\n"
        f"const result = await new DiagnosticServer().{method}(process.argv[2]);\n"
        "process.stdout.write(JSON.stringify(result));\n",
        encoding="utf-8",
    )
    return run(["node", str(harness), argument], env)


def timed(label, call):
    started = time.monotonic()
    completed = call()
    elapsed = time.monotonic() - started
    expect(completed.returncode == 0, f"{label} runs", completed.stderr[:300])
    try:
        return json.loads(completed.stdout), elapsed
    except ValueError:
        failures.append(f"{label}: no JSON result: {completed.stdout[:300]!r}")
        return {}, elapsed


def doh_checks(directory):
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    held = []
    stop = threading.Event()

    def accept():
        listener.settimeout(0.2)
        while not stop.is_set():
            try:
                held.append(listener.accept()[0])
            except OSError:
                pass

    thread = threading.Thread(target=accept, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{listener.getsockname()[1]}"
    env = {"CNDT_DOH_TEST_ORIGIN": origin, "CNDT_DOH_TIMEOUT_MS": "400"}
    url = origin + "/dns-query?name=example.com&type=A"
    try:
        py, py_elapsed = timed("python doh_test", lambda: call_python("doh_test", url, env))
        js, js_elapsed = timed("node dohTest", lambda: call_node("dohTest", url, env, directory))
    finally:
        stop.set()
        thread.join()
        for connection in held:
            connection.close()
        listener.close()
    for runtime, result, elapsed in (("python", py, py_elapsed), ("node", js, js_elapsed)):
        expect(result.get("status") == "error", f"{runtime} stalled DoH is an error", json.dumps(result))
        expect(result.get("error") == "DoH request exceeded 0.4 seconds", f"{runtime} DoH message", json.dumps(result))
        expect(elapsed < 4, f"{runtime} DoH bounded by the setting", f"{elapsed:.1f}s")


def trace_checks(directory):
    bin_dir = Path(directory) / "bin"
    bin_dir.mkdir()
    shim = bin_dir / "traceroute"
    shim.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    shim.chmod(0o755)
    env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}", "CNDT_TRACE_TIMEOUT_MS": "500"}
    py, py_elapsed = timed("python trace_route", lambda: call_python("trace_route", "127.0.0.1", env))
    js, js_elapsed = timed("node traceRoute", lambda: call_node("traceRoute", "127.0.0.1", env, directory))
    for runtime, result, elapsed in (("python", py, py_elapsed), ("node", js, js_elapsed)):
        expect(result.get("status") == "error", f"{runtime} hung trace is an error", json.dumps(result))
        expect("returnCode" not in result, f"{runtime} hung trace has no returnCode", json.dumps(result))
        expect(elapsed < 10, f"{runtime} trace bounded by the setting", f"{elapsed:.1f}s")


def main():
    parser_checks()
    with tempfile.TemporaryDirectory() as directory:
        doh_checks(directory)
        if os.name != "nt":
            trace_checks(directory)
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print("timeout settings agree across both servers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
