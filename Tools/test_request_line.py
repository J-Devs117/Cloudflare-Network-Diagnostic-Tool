#!/usr/bin/env python3
"""One request line is capped at 1 MiB of UTF-8 bytes on both servers.

A stdio client that never sends a newline used to grow the Python reader's line and the
Node loop's buffer without limit, so one client could make either process hold a line of
any size. Both now answer one over-cap line with `-32600` and drop the rest of it up to
the newline, then keep serving.

This pins the boundary from both sides: a line of exactly 1 MiB is answered, and one byte
more is refused with the shared message. The accepted line ends with CRLF, so its
terminator does not count against the cap. A second pair puts the bytes in a multi-byte
string, so a cap counted in characters would accept the over-cap line and fail here.

One more case covers the discard path on its own: an over-cap line arrives in a write
that ends with no newline, the line is finished in a later write, and a ping follows. It
must get one refusal and then the ping's answer — the newline that ends the dropped line
must not become an empty or stray request.

Usage: python3 Tools/test_request_line.py
"""

import json
import shutil
# qlty-ignore(bandit:B404): the test starts each server as a child process.
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER_PY = REPO_ROOT / "server" / "index.py"
SERVER_JS = REPO_ROOT / "server" / "index.js"
CAP = 1 << 20
MESSAGE = "request line exceeded 1 MiB limit"
PROTOCOL_VERSION = "2024-11-05"
MULTIBYTE = "\u00e9"

failures = []


def expect(condition, label, detail=""):
    if condition:
        print(f"ok {label}")
    else:
        print(f"FAIL {label}" + (f": {detail}" if detail else ""))
        failures.append(label)


def ping(request_id):
    return json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "ping"}, separators=(",", ":"))


def padded(line, size):
    """`line` plus spaces to exactly `size` UTF-8 bytes; the line must be ASCII."""
    return line + " " * (size - len(line.encode("utf-8")))


def initialize(request_id, value):
    return json.dumps(
        {"jsonrpc": "2.0", "id": request_id, "method": "initialize", "params": {"protocolVersion": value}},
        separators=(",", ":"),
    )


def payload():
    """Six lines: three around the byte boundary, then a ping after each refusal."""
    prefix = '{"jsonrpc":"2.0","id":"multi","method":"initialize","params":{"protocolVersion":"'
    suffix = '"}}'
    # Two bytes per `é`: the accepted line is padded to the cap, the refused one gains
    # one more character and therefore two more bytes, while staying far under the cap in
    # characters.
    count = (CAP - len(prefix.encode("utf-8")) - len(suffix.encode("utf-8"))) // 2
    multi_at_cap = padded(prefix + MULTIBYTE * count + suffix, CAP)
    multi_over = prefix + MULTIBYTE * (count + 1) + suffix
    return (
        padded(ping("at-cap"), CAP) + "\r\n"
        + padded(ping("over-cap"), CAP + 1) + "\n"
        + ping("after") + "\n"
        + multi_at_cap + "\n"
        + multi_over + "\n"
        + ping("final") + "\n"
    )


def run_no_newline(command):
    """A line over the cap whose newline arrives in a later write, then a ping."""
    over = padded(ping("no-newline"), CAP + 2)
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        text=True,
        cwd=REPO_ROOT,
    )
    try:
        # No newline here: the cap is crossed while the line is still open.
        process.stdin.write(over)
        process.stdin.flush()
        # Finish the dropped line, then send the request that must still be answered.
        stdout, stderr = process.communicate("\n" + ping("after-no-newline") + "\n", timeout=120)
    except subprocess.TimeoutExpired:
        process.kill()
        process.communicate()
        raise
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def run_server(command, stdin):
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    return subprocess.run(
        command,
        input=stdin,
        capture_output=True,
        encoding="utf-8",
        text=True,
        cwd=REPO_ROOT,
        timeout=120,
    )


def check(label, completed):
    expect(completed.returncode == 0, f"{label} exits 0 at EOF", f"exit {completed.returncode}")
    expect(not completed.stderr.strip(), f"{label} writes nothing to stderr", completed.stderr.strip()[:400])
    responses = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
    expect(len(responses) == 6, f"{label} answers each line once", f"{len(responses)} responses")
    if len(responses) != 6:
        return

    expect(
        responses[0].get("id") == "at-cap" and responses[0].get("result") == {},
        f"{label} answers a line of exactly the cap",
        json.dumps(responses[0])[:200],
    )
    for index, what in ((1, "an ASCII line one byte over the cap"), (4, "a multi-byte line over it in bytes")):
        error = responses[index].get("error") or {}
        expect(
            responses[index].get("id") is None and error.get("code") == -32600 and error.get("message") == MESSAGE,
            f"{label} refuses {what}",
            json.dumps(responses[index])[:200],
        )
    expect(
        responses[2].get("id") == "after" and responses[2].get("result") == {},
        f"{label} answers the request after a refused line",
        json.dumps(responses[2])[:200],
    )
    expect(
        (responses[3].get("result") or {}).get("protocolVersion") == PROTOCOL_VERSION,
        f"{label} answers a multi-byte line of exactly the cap",
        json.dumps(responses[3])[:200],
    )
    expect(
        responses[5].get("id") == "final" and responses[5].get("result") == {},
        f"{label} answers the request after the multi-byte refusal",
        json.dumps(responses[5])[:200],
    )


def check_no_newline(label, completed):
    expect(completed.returncode == 0, f"{label} exits 0 after a no-newline over-cap line", f"exit {completed.returncode}")
    expect(not completed.stderr.strip(), f"{label} writes nothing to stderr", completed.stderr.strip()[:400])
    responses = [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]
    expect(
        len(responses) == 2,
        f"{label} answers the no-newline line once and then the ping",
        f"{len(responses)} responses",
    )
    if len(responses) != 2:
        return
    error = responses[0].get("error") or {}
    expect(
        responses[0].get("id") is None and error.get("code") == -32600 and error.get("message") == MESSAGE,
        f"{label} refuses a line over the cap with no newline yet",
        json.dumps(responses[0])[:200],
    )
    expect(
        responses[1].get("id") == "after-no-newline" and responses[1].get("result") == {},
        f"{label} keeps serving after the no-newline line is dropped",
        json.dumps(responses[1])[:200],
    )


def main():
    node = shutil.which("node")
    if node is None:
        expect(False, "node is on PATH for the request-line cases", "node was not found")
        return 1
    stdin = payload()
    for label, command in (
        ("server/index.py", [sys.executable, str(SERVER_PY)]),
        ("server/index.js", [node, str(SERVER_JS)]),
    ):
        check(label, run_server(command, stdin))
        check_no_newline(label, run_no_newline(command))
    if failures:
        print(f"{len(failures)} request-line check(s) failed", flush=True)
        return 1
    print("Request line: 1 MiB is answered, one byte more is refused, and the session continues")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
