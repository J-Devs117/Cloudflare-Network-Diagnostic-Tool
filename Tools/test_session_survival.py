#!/usr/bin/env python3
"""One failed `tools/call` must not end the session.

A tool handler can fail in a way its own validation never sees. `doh_test` raised
`http.client.InvalidURL` for a host with a space in it — not an `OSError`, so the
handler's `(URLError, TimeoutError, OSError)` did not catch it — and that escaped
`process_message`'s `(TypeError, ValueError)`, terminated the Python process and left
every later request in that session unanswered. The Node server answered all of them,
so a client saw one server stop mid-stream with only a traceback on stderr.

This pins both halves of the fix:

- end to end, each server is driven through the URLs and arguments that used to end the
  run and must then answer `ping`, `tools/list` and a real `export_results` call, answer
  a deeply nested line with an error instead of dying on it, exit 0 at EOF and write
  nothing to stderr (which carries fatal startup errors only);
- at the dispatcher, a handler that raises something other than `TypeError`/`ValueError`
  is answered with -32602, and the next request still gets a result. That tool is
  injected in-process, because no shipped handler raises that way any more; the point is
  that one bad call cannot take the session with it on either side.

A handler that fails must answer, not only fail to crash: the audit that added the
resolver and argv cases below found Node's `dns_check` throwing `ERR_INVALID_ARG_VALUE`
out of the handler for a NUL byte in a domain, and Python's `trace_route` raising
`UnicodeEncodeError` for a lone surrogate destination as soon as a traceroute exists.
Both now answer a tool result, so the calls that reach a handler are required to return
one and the transcript runs with a `traceroute` shim first on `PATH`, which reaches the
spawn path without a live trace.

Nothing here needs an external network: the DoH encoding case uses a loopback
listener. The `core-checks` job in `ci.yml` and the daily macOS workflow run this
as `Test session survival after a failed tool call`.

Usage: python3 Tools/test_session_survival.py
"""

import importlib.util
import json
import os
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER_PY = REPO_ROOT / "server" / "index.py"
SERVER_JS = REPO_ROOT / "server" / "index.js"
DOH_ORIGIN_PLACEHOLDER = "DOH_ORIGIN"
DOH_ENCODING_CASE = "a DoH path the stdlib cannot encode"
# The listener accepts the connection and closes it without a response, so the request
# never completes and both servers must answer the shared message.
DOH_CLOSED_CASE = "a DoH connection the peer closes"

# (label, call params, outcome) for requests that fail. "result" means the handler itself
# must answer with a tool result — a -32602 there would mean an exception escaped it, which
# is what the audit looked for. "answer" means either is correct, because argument
# validation refuses the call on purpose, as it does on both servers.
HOSTILE_CALLS = [
    ("a space in the DoH host", {"name": "doh_test", "arguments": {"url": "http://exa mple.com/"}}, "answer"),
    ("a percent-encoded space in the DoH host", {"name": "doh_test", "arguments": {"url": "http://exa%20mple.com/"}}, "invalid_url"),
    (DOH_ENCODING_CASE, {"name": "doh_test", "arguments": {"url": f"{DOH_ORIGIN_PLACEHOLDER}/\u00e9"}}, "result"),
    (DOH_CLOSED_CASE, {"name": "doh_test", "arguments": {"url": f"{DOH_ORIGIN_PLACEHOLDER}/closed"}}, "result"),
    ("a NUL byte in the domain", {"name": "dns_check", "arguments": {"domain": "a\u0000b"}}, "result"),
    ("a control character in the domain", {"name": "dns_check", "arguments": {"domain": "a\u0001b"}}, "result"),
    ("a lone surrogate destination", {"name": "trace_route", "arguments": {"destination": "\ud800"}}, "result"),
    ("a wrong-typed domain", {"name": "dns_check", "arguments": {"domain": 42}}, "answer"),
    ("results that are not an object", {"name": "export_results", "arguments": {"format": "csv", "results": [1, 2]}}, "answer"),
    ("a destination with a newline", {"name": "trace_route", "arguments": {"destination": "127.0.0.1\n"}}, "answer"),
]

# Answered after all of the above: the session has to still be there.
FOLLOW_UPS = [
    ("ping", {"jsonrpc": "2.0", "id": "ping", "method": "ping"}),
    ("tools/list", {"jsonrpc": "2.0", "id": "tools/list", "method": "tools/list"}),
    ("a real export_results call", {
        "jsonrpc": "2.0", "id": "export", "method": "tools/call",
        "params": {"name": "export_results", "arguments": {"format": "json", "results": {"ok": True}}},
    }),
]

# `json.loads` recurses per level, so this used to be a RecursionError rather than a
# parse error, which also ended the run. 100k levels is well past the recursion limit.
NESTED_LINE = "[" * 100000 + "]" * 100000

# Calls both servers must answer identically, timestamp aside: the resolver and argv fixes
# were not only about each server answering, but about them answering the same thing.
MUST_MATCH = (
    "a NUL byte in the domain",
    "a control character in the domain",
    "a lone surrogate destination",
)

# A traceroute that always succeeds, so `trace_route` reaches its spawn path (and the
# argv encoding) without needing a live trace.
TRACE_SHIM = '''#!/bin/sh
echo "traceroute to $1, 1 hop"
exit 0
'''

PYTHON_HANDLER = """
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("session_survival_server", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def explode(**arguments):
    raise RuntimeError("boom")


server = module.DiagnosticServer()
server.tools["explode"] = {
    "description": "always fails",
    "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    "handler": explode,
}
call = server.process_message({"jsonrpc": "2.0", "id": "call", "method": "tools/call", "params": {"name": "explode", "arguments": {}}})
ping = server.process_message({"jsonrpc": "2.0", "id": "ping", "method": "ping"})
print(json.dumps({"call": call, "ping": ping}))
"""

# The same contract on the Node side: a tool handler that throws is -32602, and the next
# request is still answered.
NODE_HANDLER = """
const [serverPath] = process.argv.slice(1);
const { default: DiagnosticServer } = await import(serverPath);
const server = new DiagnosticServer();
server.tools.explode = {
  description: 'always fails',
  inputSchema: { type: 'object', properties: {}, additionalProperties: false },
  run: () => { throw new Error('boom'); },
};
const call = await server.processMessage({ jsonrpc: '2.0', id: 'call', method: 'tools/call', params: { name: 'explode', arguments: {} } });
const ping = await server.processMessage({ jsonrpc: '2.0', id: 'ping', method: 'ping' });
console.log(JSON.stringify({ call, ping }));
"""

failures = []


def expect(condition, description, detail):
    if condition:
        print(f"ok {description}")
    else:
        failures.append(description)
        print(f"FAIL {description}: {detail}", file=sys.stderr)


def run_server(command, payload, env):
    return subprocess.run(
        command,
        input=payload,
        capture_output=True,
        encoding="utf-8",
        text=True,
        cwd=REPO_ROOT,
        env=env,
        timeout=120,
    )


def responses_by_id(stdout):
    found = {}
    for line in stdout.splitlines():
        if not line.strip():
            continue
        message = json.loads(line)
        found[message.get("id")] = message
    return found


def session_survives(label, command, env):
    """Drive one server through every hostile call, then require it to keep answering.

    Returns the tool result each failed call was answered with, timestamp aside, so the two
    servers can be compared: one of them answering a protocol error where the other reports
    a result is exactly the leak this test exists to catch.
    """
    messages = [
        {"jsonrpc": "2.0", "id": f"bad:{index}", "method": "tools/call", "params": params}
        for index, (_, params, _) in enumerate(HOSTILE_CALLS)
    ] + [message for _, message in FOLLOW_UPS]
    payload = "".join(json.dumps(message) + "\n" for message in messages) + NESTED_LINE + "\n"
    completed = run_server(command, payload.replace(DOH_ORIGIN_PLACEHOLDER, env["CNDT_DOH_TEST_ORIGIN"]), env)
    expect(completed.returncode == 0, f"{label} exits 0 at EOF", f"exit {completed.returncode}")
    expect(not completed.stderr.strip(), f"{label} writes nothing to stderr", completed.stderr.strip()[:400])

    responses = responses_by_id(completed.stdout)
    answered = {message.get("id") for message in messages}
    missing = answered - set(responses)
    expect(not missing, f"{label} answers every request in the transcript", f"no response for {sorted(missing)}")

    answers = {}
    for index, (description, _, outcome) in enumerate(HOSTILE_CALLS):
        response = responses.get(f"bad:{index}") or {}
        structured = dict((response.get("result") or {}).get("structuredContent") or {})
        structured.pop("timestamp", None)
        answers[description] = structured or {"status": "protocol error"}
        if outcome == "result":
            expect(
                "status" in structured,
                f"{label} answers a failed call with a tool result ({description})",
                json.dumps(response)[:300],
            )
        elif outcome == "invalid_url":
            expect(
                response.get("error", {}).get("code") == -32602,
                f"{label} rejects an invalid URL ({description})",
                json.dumps(response)[:300],
            )
        else:
            expect(
                "error" in response or "result" in response,
                f"{label} answers a failed call ({description})",
                json.dumps(response)[:300],
            )

    expect(
        responses.get("ping", {}).get("result") == {},
        f"{label} still answers ping after the failed calls",
        json.dumps(responses.get("ping"))[:300],
    )
    expect(
        {tool["name"] for tool in (responses.get("tools/list", {}).get("result") or {}).get("tools", [])}
        >= {"dns_check", "doh_test", "trace_route", "health_score", "export_results"},
        f"{label} still lists its tools after the failed calls",
        json.dumps(responses.get("tools/list"))[:300],
    )
    exported = (responses.get("export", {}).get("result") or {}).get("structuredContent") or {}
    expect(
        exported.get("status") == "ok" and exported.get("content") == "{\n  \"ok\": true\n}",
        f"{label} still runs a real tool after the failed calls",
        json.dumps(exported)[:300],
    )
    # The two runtimes answer this one differently, and both answers are correct: Python's
    # `json.loads` cannot parse that depth, so it is -32700, while Node parses a valid
    # array and rejects it as a request with -32600. What matters is that either server
    # answers it and keeps serving, which the checks above already require.
    nested = responses.get(None) or {}
    expect(
        nested.get("error", {}).get("code") in (-32700, -32600),
        f"{label} answers a deeply nested line with an error",
        json.dumps(nested)[:300],
    )
    return answers


def python_dispatcher():
    result = subprocess.run(
        [sys.executable, "-c", PYTHON_HANDLER, str(SERVER_PY)],
        capture_output=True,
        encoding="utf-8",
        text=True,
        cwd=REPO_ROOT,
        timeout=60,
    )
    if result.returncode != 0:
        expect(False, "python dispatcher answers a raising handler", result.stderr.strip()[:400])
        return
    payload = json.loads(result.stdout)
    expect(
        payload["call"].get("error", {}).get("code") == -32602 and "boom" in payload["call"]["error"]["message"],
        "python dispatcher answers a raising handler with -32602",
        json.dumps(payload["call"])[:300],
    )
    expect(
        payload["ping"].get("result") == {},
        "python dispatcher answers the request after it",
        json.dumps(payload["ping"])[:300],
    )


def node_dispatcher():
    result = subprocess.run(
        ["node", "--input-type=module", "-e", NODE_HANDLER, SERVER_JS.as_uri()],
        capture_output=True,
        encoding="utf-8",
        text=True,
        cwd=REPO_ROOT,
        timeout=60,
    )
    if result.returncode != 0:
        expect(False, "node dispatcher answers a raising handler", result.stderr.strip()[:400])
        return
    payload = json.loads(result.stdout)
    expect(
        payload["call"].get("error", {}).get("code") == -32602 and "boom" in payload["call"]["error"]["message"],
        "node dispatcher answers a raising handler with -32602",
        json.dumps(payload["call"])[:300],
    )
    expect(
        payload["ping"].get("result") == {},
        "node dispatcher answers the request after it",
        json.dumps(payload["ping"])[:300],
    )


def stdin_session(command, env, chunks, pause=0.3):
    """Write `chunks` (bytes) to a server's stdin with a pause between them; return stdout.

    The pause matters: a request split across two writes arrives as two chunks, which is
    how a multi-byte character ends up straddling a boundary on a real pipe.
    """
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    for index, chunk in enumerate(chunks):
        process.stdin.write(chunk)
        process.stdin.flush()
        if index < len(chunks) - 1:
            time.sleep(pause)
    process.stdin.close()
    stdout = process.stdout.read().decode("utf-8")
    stderr = process.stderr.read().decode("utf-8", errors="replace")
    process.wait(timeout=20)
    process.stdout.close()
    process.stderr.close()
    return stdout, stderr


def export_content(stdout):
    """The `content` an `export_results` answer carries, or None when it is not one."""
    try:
        return json.loads(stdout.splitlines()[0])["result"]["structuredContent"]["content"]
    except (IndexError, KeyError, TypeError, ValueError):
        return None


def input_decoding(env):
    """stdin is UTF-8 on both servers, whatever the chunking or the platform's codepage.

    Three defects, each found by driving a real pipe:

    - Node decoded every chunk on its own, so a character split across two writes came
      back as two U+FFFD;
    - Python used the locale's encoding, so a cp1252 pipe (Windows) turned `é` into `Ã©`;
    - Python kept an invalid byte as a lone surrogate (surrogateescape) and wrote it back
      out, where Node answers U+FFFD.

    Python runs with `PYTHONIOENCODING=cp1252` to stand in for the Windows pipe.
    """

    def request(results):
        message = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "export_results", "arguments": {"format": "json", "results": results}},
        }
        return (json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8")

    text = "\u00e9\U0001F600\u65e5\u672c"
    whole = request({"k": text})
    cut = whole.index("\u00e9".encode("utf-8")) + 1  # inside the two-byte character
    bad = request({"k": "a\u0000b"}).replace(b"\\u0000", b"\xff")  # a raw byte no UTF-8 string holds
    cases = (
        ("a character split across two writes", [whole[:cut], whole[cut:]], {"k": text}),
        ("a non-ASCII request in one write", [whole], {"k": text}),
        ("an invalid byte", [bad], {"k": "a\ufffdb"}),
    )
    servers = (
        ("python", [sys.executable, str(SERVER_PY)], dict(env, PYTHONIOENCODING="cp1252")),
        ("node", ["node", str(SERVER_JS)], env),
    )
    for label, command, server_env in servers:
        for description, chunks, expected in cases:
            stdout, stderr = stdin_session(command, server_env, chunks)
            want = json.dumps(expected, indent=2, ensure_ascii=False)
            expect(
                export_content(stdout) == want and not stderr.strip(),
                f"{label} reads {description} as UTF-8",
                json.dumps({"stdout": stdout[:200], "stderr": stderr[:200]}),
            )

    # A name that is not a tool is "Unknown tool" on both; Node used to find
    # `Object.prototype` members and answer with an internal TypeError.
    for name in ("constructor", "__proto__", "toString", "hasOwnProperty"):
        probe = (json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": {}}}) + "\n").encode("utf-8")
        for label, command, server_env in servers:
            stdout, _ = stdin_session(command, server_env, [probe])
            try:
                message = json.loads(stdout.splitlines()[0])["error"]["message"]
            except (IndexError, KeyError, ValueError):
                message = stdout[:200]
            expect(message == f"Unknown tool '{name}'", f"{label} answers `{name}` as an unknown tool", message)


def trace_tool_runs(env):
    """`trace_route` runs the tool it finds, with `--` before the destination.

    The conformance runs empty PATH so both servers answer `unavailable`, which leaves the
    branch that runs a tool to the macOS job alone. A script that echoes its argv stands
    in for `traceroute` and `tracepath` here (POSIX only: Windows runs `tracert`).
    """
    if os.name == "nt":
        return
    node = shutil.which("node")
    servers = (("python", [sys.executable, str(SERVER_PY)]), ("node", [node, str(SERVER_JS)]))
    request = (json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": "example.com"}}}) + "\n").encode("utf-8")
    # PATH holds only the scratch directory, so the script sticks to shell builtins.
    script = '#!/bin/sh\nprintf "%s argv:" "${0##*/}"\nfor a in "$@"; do printf " [%s]" "$a"; done\nprintf "\\n"\nexit '
    cases = (
        ("traceroute", {"traceroute": 0}, {"status": "ok", "returnCode": 0, "output": "traceroute argv: [--] [example.com]"}),
        ("a failing traceroute", {"traceroute": 3}, {"status": "error", "returnCode": 3, "output": "traceroute argv: [--] [example.com]"}),
        ("tracepath when traceroute is absent", {"tracepath": 0}, {"status": "ok", "returnCode": 0, "output": "tracepath argv: [--] [example.com]"}),
    )
    for description, tools, expected in cases:
        with tempfile.TemporaryDirectory() as scratch:
            for name, code in tools.items():
                path = Path(scratch) / name
                path.write_text(script + str(code) + "\n", encoding="utf-8")
                path.chmod(0o755)
            for label, command in servers:
                stdout, _ = stdin_session(command, dict(env, PATH=scratch), [request])
                try:
                    result = json.loads(stdout.splitlines()[0])["result"]["structuredContent"]
                except (IndexError, KeyError, ValueError):
                    result = {"unparsed": stdout[:200]}
                got = {key: result.get(key) for key in expected}
                expect(got == expected, f"{label} runs {description} as `-- <destination>`", json.dumps(result)[:300])


def debug_stderr(env):
    """`CNDT_DEBUG` diagnostics stay one line and cannot change or stall a reply.

    The Python `doh_test` diagnostic carries the transport's own exception text, which
    quotes a malformed status line a remote endpoint sent. Both servers are driven
    through three paths: the line is one escaped ASCII record, a closed stderr pipe
    cannot turn the tool result into -32602, and a full stderr pipe nobody drains cannot
    hold the reply or the exit; Node's detached helper must not hold shutdown when its
    write is blocked. A fifth, Python-only probe makes `select` report a full pipe
    writable, as macOS can, and requires the immediate write to return.
    """
    def doh(message_id, origin):
        message = {
            "jsonrpc": "2.0",
            "id": message_id,
            "method": "tools/call",
            "params": {"name": "doh_test", "arguments": {"url": f"{origin}/"}},
        }
        return (json.dumps(message) + "\n").encode("utf-8")

    ping = (json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}) + "\n").encode("utf-8")
    servers = (
        ("python", [sys.executable, str(SERVER_PY)]),
        ("node", [shutil.which("node") or "node", str(SERVER_JS)]),
    )

    def shared_reply(stdout, description):
        """Assert the shared failure reply and the ping answer that follows it."""
        messages = [json.loads(line) for line in stdout.splitlines() if line.strip()]
        result = ((messages[0] if messages else {}).get("result") or {}).get("structuredContent") or {}
        expect(
            result.get("status") == "error" and result.get("error") == "Request failed",
            f"{description} answers the shared message",
            stdout[:300],
        )
        expect(
            messages[1:] == [{"jsonrpc": "2.0", "id": 2, "result": {}}],
            f"{description} answers the next request",
            stdout[:300],
        )

    # 1. A malformed status line with control characters reaches stderr through the
    # exception text, and must stay one escaped ASCII line.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.settimeout(10)
    listener.bind(("127.0.0.1", 0))
    listener.listen(len(servers))
    origin = f"http://127.0.0.1:{listener.getsockname()[1]}"

    def serve():
        for _ in servers:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            with connection:
                connection.recv(4096)
                connection.sendall(b"NOT-HTTP \x1b[31m\r\n\r\n")

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        for label, command in servers:
            stdout, stderr = stdin_session(command, dict(env, CNDT_DEBUG="1", CNDT_DOH_TEST_ORIGIN=origin), [doh(1, origin) + ping])
            shared_reply(stdout, f"{label} with a malformed status line")
            expect(
                stderr.startswith("doh_test: ") and stderr.count("\n") == 1,
                f"{label} writes one debug line",
                repr(stderr[:300]),
            )
            expect(
                "\x1b" not in stderr and all(ord(ch) < 128 for ch in stderr),
                f"{label} writes the debug line as escaped ASCII",
                repr(stderr[:300]),
            )
            if label == "python":
                expect("\\x1b" in stderr, "python escapes remote text on the debug line", repr(stderr[:300]))
    finally:
        listener.close()
        thread.join(timeout=1)

    # 2. With the stderr reader closed, the write raises BrokenPipeError; the call still
    # gets its tool result, not -32602, and ping is answered.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        closed = f"http://127.0.0.1:{probe.getsockname()[1]}"
    closed_env = dict(env, CNDT_DEBUG="1", CNDT_DOH_TEST_ORIGIN=closed)
    for label, command in servers:
        # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=closed_env)
        process.stderr.close()
        process.stdin.write(doh(1, closed) + ping)
        process.stdin.close()
        stdout = process.stdout.read().decode("utf-8")
        process.stdout.close()
        code = process.wait(timeout=20)
        shared_reply(stdout, f"{label} with a closed stderr pipe")
        expect(code == 0, f"{label} exits cleanly with a closed stderr pipe", str(code))

    # 3. A filled stderr pipe nobody reads must not block the reply or the session.
    if not hasattr(os, "set_blocking"):
        print("skip full stderr pipe probes: os.set_blocking is unavailable")
        return

    def full_stderr_pipe():
        read_end, write_end = os.pipe()
        os.set_blocking(write_end, False)
        try:
            while True:
                try:
                    os.write(write_end, b"x" * 4096)
                except BlockingIOError:
                    break
        finally:
            os.set_blocking(write_end, True)
        return read_end, write_end

    for label, command in servers:
        read_end, write_end = full_stderr_pipe()
        # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=write_end, env=closed_env)
        os.close(write_end)
        try:
            stdout, _ = process.communicate(input=doh(1, closed) + ping, timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
            expect(False, f"{label} answers with a full stderr pipe", "timed out")
            continue
        finally:
            os.close(read_end)
            if process.poll() is None:
                process.kill()
        shared_reply(stdout.decode("utf-8"), f"{label} with a full stderr pipe")
        expect(process.returncode == 0, f"{label} exits cleanly with a full stderr pipe", str(process.returncode))

    # 4. Node's debug helper is detached, so a write that never finishes must not hold
    # the reply or the exit. Make the helper's stderr write block in a preload, and send
    # two failed requests: both must be answered, the second debug line must be dropped,
    # and the process must exit while the helper is still blocked.
    block_helper = """
const fs = require('node:fs');
const marker = process.env.CNDT_TEST_DEBUG_BLOCK;
const release = process.env.CNDT_TEST_DEBUG_RELEASE;
if (marker && release) {
  const writeSync = fs.writeSync;
  fs.writeSync = (fd, ...args) => {
    if (fd !== 2) return writeSync.call(fs, fd, ...args);
    fs.appendFileSync(marker, 'blocked\\n');
    const wait = new Int32Array(new SharedArrayBuffer(4));
    while (!fs.existsSync(release)) Atomics.wait(wait, 0, 0, 25);
    return 0;
  };
}
"""
    with tempfile.TemporaryDirectory() as scratch:
        preload = Path(scratch) / "block-debug-helper.cjs"
        preload.write_text(block_helper, encoding="utf-8")
        marker = Path(scratch) / "blocked"
        release = Path(scratch) / "release"
        blocked_env = dict(
            closed_env,
            CNDT_TEST_DEBUG_BLOCK=str(marker),
            CNDT_TEST_DEBUG_RELEASE=str(release),
            NODE_OPTIONS=f'--require "{preload.as_posix()}"',
        )
        # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
        process = subprocess.Popen(
            dict(servers)["node"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=blocked_env,
        )
        process.stdin.write(doh(1, closed))
        process.stdin.flush()
        try:
            deadline = time.monotonic() + 10
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.02)
            expect(marker.exists(), "node debug helper starts and blocks its write", "marker missing")
            # Stdin stays open until the helper is blocked, so the server cannot exit at
            # EOF while the helper is still starting. Then send the second failure, ping
            # and EOF: the second debug line must be dropped while the first is pending.
            if process.poll() is None:
                process.stdin.write(doh(3, closed) + ping)
                process.stdin.flush()
            process.stdin.close()
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                expect(False, "node exits while the debug helper is blocked", "timed out")
                process.kill()
                process.wait(timeout=5)
            else:
                expect(code == 0, "node exits while the debug helper is blocked", str(code))
            stdout = process.stdout.read().decode("utf-8")
            messages = [json.loads(line) for line in stdout.splitlines() if line.strip()]
            failed = [
                ((message.get("result") or {}).get("structuredContent") or {})
                for message in messages
                if message.get("id") in (1, 3)
            ]
            expect(
                len(failed) == 2
                and all(result.get("status") == "error" and result.get("error") == "Request failed" for result in failed),
                "node answers both requests while the debug helper is blocked",
                stdout[:300],
            )
            expect(
                any(message.get("id") == 2 and message.get("result") == {} for message in messages),
                "node answers ping while the debug helper is blocked",
                stdout[:300],
            )
        finally:
            release.touch()
            stderr = process.stderr.read().decode("utf-8")
            expect(stderr == "", "blocked node debug helper writes nothing", repr(stderr[:200]))
            process.stderr.close()
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)
        marker_lines = marker.read_text(encoding="utf-8").splitlines() if marker.exists() else []
        expect(
            marker_lines == ["blocked"],
            "node drops a debug line while the previous write is pending",
            str(marker_lines)[:100],
        )

    # 5. On macOS `select` can report a full pipe writable while a write would still
    # block. Make it say so here and require the immediate write to return, with the
    # descriptor flags it found restored. Windows has no `fcntl`, so skip this probe.
    if importlib.util.find_spec("fcntl") is None:
        print("skip python writable-pipe probe: fcntl is unavailable")
        return
    read_end, write_end = full_stderr_pipe()
    probe = """
import fcntl
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("debug_probe", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.select.select = lambda readable, writable, exceptional, timeout=None: ([], list(writable), [])
before = fcntl.fcntl(2, fcntl.F_GETFL)
module.write_debug("writable pipe probe")
after = fcntl.fcntl(2, fcntl.F_GETFL)
print("ok" if before == after else "flags changed")
"""
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    process = subprocess.Popen(
        [sys.executable, "-c", probe, str(SERVER_PY)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=write_end,
        env=closed_env,
    )
    os.close(write_end)
    try:
        stdout = process.communicate(timeout=10)[0].decode("utf-8")
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
        expect(False, "python debug write does not block when select misreports", "timed out")
    else:
        expect(
            stdout.strip() == "ok" and process.returncode == 0,
            "python debug write returns and restores descriptor flags on a full pipe",
            f"{stdout.strip()!r} exit {process.returncode}",
        )
    finally:
        os.close(read_end)
        if process.poll() is None:
            process.kill()


def main():
    # BaseRequestHandler does nothing: TCPServer accepts and closes each connection.
    with tempfile.TemporaryDirectory() as scratch, socketserver.TCPServer(("127.0.0.1", 0), socketserver.BaseRequestHandler) as listener:
        shim = Path(scratch) / "traceroute"
        shim.write_text(TRACE_SHIM, encoding="utf-8")
        shim.chmod(0o755)
        # The unencodable path below is a loopback URL, which the servers refuse by
        # default; naming that one origin is the documented test-only switch
        # (docs/Modules.md), and the refusal of every other private target is pinned in
        # Tools/check-conformance.py.
        env = dict(
            os.environ,
            PATH=str(scratch) + os.pathsep + os.environ.get("PATH", ""),
            CNDT_DOH_TEST_ORIGIN=f"http://127.0.0.1:{listener.server_address[1]}",
            # The origin switch is test-only, so this session names itself a test run.
            CNDT_ENV="test",
        )
        # A developer's CNDT_DEBUG would put a line on stderr, which this session pins empty.
        env.pop("CNDT_DEBUG", None)
        thread = threading.Thread(target=listener.serve_forever)
        thread.start()
        try:
            python = session_survives("python", [sys.executable, str(SERVER_PY)], env)
            node = session_survives("node", ["node", str(SERVER_JS)], env)
        finally:
            listener.shutdown()
            thread.join()

    # Both servers answer a request that never completed with the one shared message, and
    # neither returns the transport's own text to the caller.
    for label, answers in (("python", python), ("node", node)):
        for case in (DOH_ENCODING_CASE, DOH_CLOSED_CASE):
            result = answers.get(case) or {}
            expect(
                result.get("status") == "error" and result.get("error") == "Request failed",
                f"{label} answers {case} with the shared message",
                json.dumps(result)[:300],
            )

    def status(answers, name):
        return (answers.get(name) or {}).get("status", "protocol error")

    differing = {name: (status(python, name), status(node, name)) for name in python if status(python, name) != status(node, name)}
    expect(
        not differing,
        "both servers report the same status for every failed call",
        json.dumps(differing)[:400],
    )
    # A transport failure used to differ by runtime (Node's `fetch failed` against the
    # stdlib's own wording); both now answer `Request failed`. The resolver and argv
    # answers above are the same result with the same fields, so they are compared whole
    # rather than by status.
    mismatched = {name: (python.get(name), node.get(name)) for name in MUST_MATCH if node.get(name) != python.get(name)}
    expect(
        not mismatched,
        "both servers answer the resolver and argv failures identically",
        json.dumps(mismatched)[:400],
    )
    expect(
        set(MUST_MATCH) <= set(python),
        "every call both servers must agree on is in the transcript",
        json.dumps(sorted(set(MUST_MATCH) - set(python))),
    )

    # Only the shim is needed here, not the loopback origin; the env is the same.
    input_decoding(env)
    trace_tool_runs(env)
    debug_stderr(env)

    python_dispatcher()
    node_dispatcher()

    if failures:
        print(f"{len(failures)} failure(s)", file=sys.stderr)
        return 1
    print("Session survival: a failed tools/call is answered and the server keeps serving")
    return 0


if __name__ == "__main__":
    sys.exit(main())
