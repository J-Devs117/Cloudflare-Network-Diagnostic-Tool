#!/usr/bin/env python3
"""`doh_test` must judge the address it actually reached, inside one deadline.

The address check used to resolve the name itself and pin the dial to the answers it had
accepted, which carried an answer list, a fallback loop and a rule for which failure after
the TCP connect belonged to the address. The request is now connected by the transport —
`socket.create_connection` walks `getaddrinfo`'s answers, so a dual-stack name whose first
answer has no route still reaches the next — and the peer is judged on the live socket
before the request is written. What this file pins:

- a name whose pre-flight answer is public and whose connection-time answer is the
  fixture's loopback is refused on the peer, with nothing written to the fixture (DNS
  rebinding cannot reach a private target, because no address is trusted until it is the
  one connected to), and the same name over HTTPS is refused before the handshake, so the
  refused address receives no ClientHello carrying the URL's name;
- a name with a public answer among its answers is dialed rather than refused up front;
  only when every answer is blocked is the name refused before anything connects;
- a name whose first answer cannot be dialed still reaches the next one, without this code
  walking the list;
- an IP literal is dialed as written and never handed to the resolver;
- a name that does not resolve is the shared tool result and nothing is dialed;
- a TLS handshake failure is that request's result, not a reason to redial, and it carries
  the shared `Request failed` message rather than the certificate's own text;
- the fixture origin switch grants nothing unless `CNDT_ENV=test` is also set, on both
  servers;
- the deadline still bounds the header phase and an error status's body, and keeps the
  shared timeout message rather than the generic one.

The HTTPS rebinding case runs the real Node server as well as the loaded Python module.
Node starts its TLS handshake when the transport connects, so a dial-time lookup that kept
a blocked answer would put the URL's name on the wire before the peer check could refuse
it. The Node section stubs both of its lookups from one table — public to the pre-flight,
loopback to the dial — and asserts the refused listener receives nothing.

Nothing here reaches the network: the fixture is a loopback HTTP server, and resolution is
stubbed in each runtime, so every name answers from this file alone.

Usage: python3 Tools/test_doh_peer_check.py
"""

import importlib.util
import json
import os
import shutil
import socket
import ssl
# qlty-ignore(bandit:B404): the test starts the server as a child process.
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SERVER = Path(__file__).resolve().parent.parent / "server" / "index.py"
NODE_SERVER = Path(__file__).resolve().parent.parent / "server" / "index.js"
# Pre-flight answers are public and the connection-time answers are the fixture's loopback.
PEER_NAME = "peer.test"
MIXED_NAME = "mixed.test"
FALLBACK_NAME = "fallback.test"
TLS_PEER_NAME = "tls-peer.test"
PRIVATE_NAME = "private.test"
UNRESOLVED_NAME = "unresolved.test"

# The Node server is driven over stdio with this preload: its pre-flight lookup answers
# public and its dial-time lookup answers loopback, the pair a rebinding name is made of.
NODE_TLS_STUB = """\
'use strict';
const dns = require('node:dns');
const HOST = '%s';

// The request's pre-flight read: public, so the name is dialed rather than refused.
dns.promises.lookup = async (hostname, options) => {
  if (hostname !== HOST) throw new Error(`unexpected host ${hostname}`);
  const answer = { address: '192.0.2.9', family: 4 };
  return options && options.all ? [answer] : answer;
};

// The transport's own dial: loopback, which is exactly what a rebinding name answers.
dns.lookup = (hostname, options, callback) => {
  if (typeof options === 'function') {
    callback = options;
    options = {};
  }
  if (hostname !== HOST) {
    const error = new Error(`unexpected host ${hostname}`);
    error.code = 'ENOTFOUND';
    return process.nextTick(callback, error);
  }
  const answers = [{ address: '127.0.0.1', family: 4 }];
  return process.nextTick(callback, null, options && options.all ? answers : answers[0].address, 4);
};
""" % TLS_PEER_NAME

failures = []


def expect(condition, label, detail=""):
    if condition:
        print(f"ok {label}")
    else:
        print(f"FAIL {label}" + (f": {detail}" if detail else ""))
        failures.append(label)


def load_server():
    spec = importlib.util.spec_from_file_location("cndt_server_doh_peer", SERVER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Fixture(BaseHTTPRequestHandler):
    """Answer the Host header, stall before the status line, and drip an error body."""

    def do_GET(self):
        self.server.hits.append(self.path)
        if self.path == "/host":
            body = json.dumps({"host": self.headers.get("Host")}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/stall":
            # Drip an unterminated header a byte at a time. Each write returns inside the
            # per-socket window, so only a deadline covering the header phase ends it.
            self.wfile.write(b"HTTP/1.1 200 OK\r\nX-Drip: ")
            self.wfile.flush()
            for _ in range(300):
                time.sleep(0.1)
                try:
                    self.wfile.write(b"a")
                    self.wfile.flush()
                except OSError:
                    return
            return
        if self.path == "/drip-error":
            # An error status whose body is promised and then never finished. Reading it
            # used to raise out of the handler when it timed out.
            self.send_response(500)
            self.send_header("Content-Length", "10")
            self.end_headers()
            self.wfile.write(b"x")
            self.wfile.flush()
            time.sleep(30)
            return
        self.send_error(404)

    def log_message(self, *args):
        pass


def start_fixture():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
    server.daemon_threads = True
    server.hits = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class ByteRecorder:
    """Accept one TCP connection on loopback and keep every byte it receives.

    A plain listener is the point: it completes no handshake, so whatever a TLS client
    writes is recorded as bytes. A refused TLS peer must write none at all, which is a
    ClientHello that never reached the address the peer check blocked.
    """

    def __init__(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(1)
        self.server.settimeout(5)
        self.port = self.server.getsockname()[1]
        self.received = b""
        self.accepted = 0
        self.thread = threading.Thread(target=self._serve, daemon=True)

    def _serve(self):
        try:
            connection, _ = self.server.accept()
        except OSError:
            return
        self.accepted += 1
        try:
            connection.settimeout(2)
            while True:
                chunk = connection.recv(4096)
                if not chunk:
                    break
                self.received += chunk
        except OSError:
            pass
        finally:
            connection.close()

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exception):
        # The refused dial closes its socket, so the read loop ends on its own; the bound
        # only matters when the dial never reached this listener at all.
        self.thread.join(5)
        self.server.close()


def listen_once():
    """A loopback listener for the Node case, read after the child exits.

    The child is done before the queue is read, so no thread and no shared state are
    needed: a refused dial leaves nothing queued, and a dial that wrote a ClientHello
    leaves that byte stream waiting to be accepted.
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(0.5)
    return listener, listener.getsockname()[1]


def drain_once(listener):
    """Accept the child's queued connection, if any, and read every byte it sent."""
    received = b""
    accepted = 0
    try:
        connection, _ = listener.accept()
    except OSError:
        return accepted, received
    accepted += 1
    connection.settimeout(1)
    try:
        while True:
            chunk = connection.recv(4096)
            if not chunk:
                break
            received += chunk
    except OSError:
        pass
    finally:
        connection.close()
    return accepted, received


class Resolution:
    """Answers this file's names: the pre-flight lookup, then the transport's own.

    Each name has a sequence of answers; the last one repeats. So the first lookup is what
    the server does before the request and the second is what `create_connection` gets when
    it dials, which is exactly the pair a rebinding name is made of.
    """

    def __init__(self, port):
        self.port = port
        self.calls = []
        self.index = {}
        self.table = {
            # Public to the pre-flight, loopback to the dial: only a peer check refuses it.
            PEER_NAME: [[("192.0.2.9", socket.AF_INET)], [("127.0.0.1", socket.AF_INET)]],
            # A public answer among the private ones, so the name must be dialed rather
            # than refused before connecting.
            MIXED_NAME: [[("127.0.0.1", socket.AF_INET), ("192.0.2.9", socket.AF_INET)], [("127.0.0.1", socket.AF_INET)]],
            # Nothing listens on `::1`, so only the transport's own fallback reaches the
            # second answer.
            FALLBACK_NAME: [[("192.0.2.9", socket.AF_INET)], [("::1", socket.AF_INET6), ("127.0.0.1", socket.AF_INET)]],
            # The same rebinding pair for HTTPS: public to the pre-flight, loopback to the
            # dial, so only the peer check can keep the TLS handshake off that address.
            TLS_PEER_NAME: [[("192.0.2.9", socket.AF_INET)], [("127.0.0.1", socket.AF_INET)]],
            # Nothing but blocked answers: refused before anything is dialed.
            PRIVATE_NAME: [[("127.0.0.1", socket.AF_INET)]],
            # No answer at all.
            UNRESOLVED_NAME: [[]],
        }
        self.original = socket.getaddrinfo

    def __enter__(self):
        def getaddrinfo(host, port, *args, **kwargs):
            name = str(host)
            if name not in self.table:
                return self.original(host, port, *args, **kwargs)
            self.calls.append(name)
            position = self.index.get(name, 0)
            self.index[name] = position + 1
            sequence = self.table[name]
            answers = sequence[min(position, len(sequence) - 1)]
            return [
                (
                    family,
                    socket.SOCK_STREAM,
                    6,
                    "",
                    (address, port, 0, 0) if family == socket.AF_INET6 else (address, port),
                )
                for address, family in answers
            ]

        socket.getaddrinfo = getaddrinfo
        return self

    def __exit__(self, *exception):
        socket.getaddrinfo = self.original


def with_origin(origin, test_env=True):
    """Set the fixture switches for one call, and restore them whatever the call does."""

    class Switch:
        def __enter__(self):
            self.previous = {name: os.environ.get(name) for name in ("CNDT_ENV", "CNDT_DOH_TEST_ORIGIN")}
            os.environ["CNDT_DOH_TEST_ORIGIN"] = origin
            if test_env:
                os.environ["CNDT_ENV"] = "test"
            else:
                os.environ.pop("CNDT_ENV", None)

        def __exit__(self, *exception):
            for name, value in self.previous.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    return Switch()


def counting_dials(module):
    """Record every dial the connection makes, around a check that inspects it."""
    dials = []
    original = module.CheckedHTTPConnection.dial

    def dial(self):
        dials.append(self.host)
        return original(self)

    module.CheckedHTTPConnection.dial = dial

    class Dials:
        def __enter__(self):
            return dials

        def __exit__(self, *exception):
            module.CheckedHTTPConnection.dial = original

    return Dials()


def timed(module, url):
    started = time.monotonic()
    try:
        result = module.DiagnosticServer().doh_test(url)
    except Exception as error:  # noqa: BLE001 - an escaping exception is the finding
        return time.monotonic() - started, error, None
    return time.monotonic() - started, None, result


def check_peer_check(module, port, fixture):
    """A rebinding name is refused on the address it connected to, before the request."""
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution:
        _elapsed, error, result = timed(module, f"http://{PEER_NAME}:{port}/host")
    expect(
        isinstance(error, ValueError) and str(error) == module.DOH_BLOCKED_MESSAGE,
        "a name that connects to a blocked address is refused",
        repr(error) if error else json.dumps(result)[:200],
    )
    expect(result is None, "a refused peer is an exception, not a tool result", json.dumps(result)[:200])
    expect(dials == [PEER_NAME], "the refused name is dialed once, by the transport", repr(dials))
    expect(
        resolution.calls == [PEER_NAME, PEER_NAME],
        "the pre-flight and the connection each look the name up",
        f"{len(resolution.calls)} lookups",
    )
    expect(fixture.hits[before:] == [], "nothing is written to the address the check refused", repr(fixture.hits[before:]))


def check_tls_rebinding(module):
    """A TLS dial that rebinds is refused before the handshake is written."""
    with ByteRecorder() as listener, Resolution(listener.port) as resolution:
        _elapsed, error, result = timed(module, f"https://{TLS_PEER_NAME}:{listener.port}/host")
    expect(
        isinstance(error, ValueError) and str(error) == module.DOH_BLOCKED_MESSAGE,
        "a name that connects to a blocked address is refused over TLS",
        repr(error) if error else json.dumps(result)[:200],
    )
    expect(result is None, "a refused TLS peer is an exception, not a tool result", json.dumps(result)[:200])
    expect(
        resolution.calls == [TLS_PEER_NAME, TLS_PEER_NAME],
        "the TLS dial looks the name up as the plain one does",
        f"{len(resolution.calls)} lookups",
    )
    expect(listener.accepted == 1, "the dial connects before the peer is judged", f"{listener.accepted} connections")
    expect(listener.received == b"", "the refused TLS peer receives no ClientHello", repr(listener.received[:16]))


def check_node_tls_rebinding(module):
    """The Node transport must not write a ClientHello to the address it refuses."""
    node = shutil.which("node")
    if node is None:
        expect(False, "node is on PATH for the Node TLS rebinding case", "node was not found")
        return
    listener, port = listen_once()
    done = None
    try:
        with tempfile.TemporaryDirectory() as temporary:
            workdir = Path(temporary)
            (workdir / "node-dns-stub.cjs").write_text(NODE_TLS_STUB, encoding="utf-8")
            env = {**os.environ}
            # The real origin switch would excuse the blocked peer; this case needs it off.
            env.pop("CNDT_DOH_TEST_ORIGIN", None)
            stub = (workdir / "node-dns-stub.cjs").as_posix()
            env["NODE_OPTIONS"] = " ".join(filter(None, (env.get("NODE_OPTIONS"), f'--require "{stub}"')))
            request = {
                "jsonrpc": "2.0",
                "id": "node-tls-rebind",
                "method": "tools/call",
                "params": {"name": "doh_test", "arguments": {"url": f"https://{TLS_PEER_NAME}:{port}/host"}},
            }
            try:
                # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
                done = subprocess.run(
                    [node, str(NODE_SERVER)],
                    input=json.dumps(request) + "\n",
                    capture_output=True,
                    encoding="utf-8",
                    text=True,
                    env=env,
                    timeout=30,
                )
            except subprocess.TimeoutExpired:
                pass
        accepted, received = drain_once(listener)
    finally:
        listener.close()
    answers = []
    for line in (done.stdout if done else "").splitlines():
        try:
            answers.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    answer = next((response for response in answers if response.get("id") == "node-tls-rebind"), None)
    error = (answer or {}).get("error") or {}
    expect(
        error.get("code") == -32602 and error.get("message") == module.DOH_BLOCKED_MESSAGE,
        "the Node server refuses a name that rebinds to a blocked address",
        (repr(answer) if answer else "no answer") + (f"; stderr: {done.stderr[:120]!r}" if done and done.stderr else ""),
    )
    expect(
        received == b"",
        "the refused Node TLS peer receives no ClientHello",
        f"{len(received)} bytes: {received[:16]!r} (accepted {accepted})",
    )


def check_mixed_answer(module, port, fixture):
    """A name that also has a public answer is dialed, not refused before connecting."""
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution:
        _elapsed, error, result = timed(module, f"http://{MIXED_NAME}:{port}/host")
    expect(
        isinstance(error, ValueError) and str(error) == module.DOH_BLOCKED_MESSAGE,
        "the private peer of a mixed answer is refused",
        repr(error) if error else json.dumps(result)[:200],
    )
    expect(len(resolution.calls) == 2, "a mixed answer reaches the dial rather than the pre-flight", f"{len(resolution.calls)} lookups")
    expect(dials == [MIXED_NAME], "the mixed name is dialed once", repr(dials))
    expect(fixture.hits[before:] == [], "the mixed name's blocked peer never receives the request", repr(fixture.hits[before:]))


def check_transport_fallback(module, port, fixture):
    """An answer that cannot be dialed must not cost the next answer the fixture.

    The name answers with `::1` first, where nothing listens, and the loopback fixture
    second. `socket.create_connection` walks those answers itself, so this code no longer
    carries a fallback loop of its own.
    """
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution, with_origin(f"http://{FALLBACK_NAME}:{port}"):
        _elapsed, error, result = timed(module, f"http://{FALLBACK_NAME}:{port}/host")
    expect(error is None, "an address that cannot be dialed is not an exception", repr(error))
    result = result or {}
    expect(result.get("status") == "ok", "the answer after it completes the request", json.dumps(result)[:200])
    expect(
        (result.get("response") or {}).get("host") == f"{FALLBACK_NAME}:{port}",
        "the Host header stays the URL's name after the fallback",
        json.dumps(result.get("response")),
    )
    expect(dials == [FALLBACK_NAME], "the transport makes the one dial, not this code", repr(dials))
    expect(len(resolution.calls) == 2, "the fallback resolves through the transport's own lookup", f"{len(resolution.calls)} lookups")
    expect(fixture.hits[before:] == ["/host"], "the fixture is reached once", repr(fixture.hits[before:]))


def check_private_name(module, port):
    """A name with nothing but blocked answers is refused before anything connects."""
    with counting_dials(module) as dials, Resolution(port) as resolution:
        _elapsed, error, result = timed(module, f"http://{PRIVATE_NAME}:{port}/host")
    expect(
        isinstance(error, ValueError) and str(error) == module.DOH_BLOCKED_MESSAGE,
        "a name that resolves only to loopback is refused",
        repr(error) if error else json.dumps(result)[:200],
    )
    expect(dials == [], "nothing is dialed for a name the pre-flight refused", repr(dials))
    expect(resolution.calls == [PRIVATE_NAME], "the refusal is decided from one lookup", f"{len(resolution.calls)} lookups")


def check_unresolved(module, port):
    """A name with no answer is the shared tool result, and nothing is dialed."""
    with counting_dials(module) as dials, Resolution(port) as resolution:
        _elapsed, error, result = timed(module, f"http://{UNRESOLVED_NAME}:{port}/host")
    expect(error is None, "a name that does not resolve is a tool result, not an exception", repr(error))
    result = result or {}
    expect(result.get("error") == module.DNS_NO_ANSWER, "it carries the shared message", repr(result.get("error")))
    expect(dials == [], "nothing is dialed for a name with no answer", repr(dials))
    expect(resolution.calls == [UNRESOLVED_NAME], "the lookup is made once", f"{len(resolution.calls)} lookups")


def check_literal_not_resolved(module, port, fixture):
    """A literal is dialed as written, so the resolver is never asked about it."""
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution, with_origin(f"http://127.0.0.1:{port}"):
        _elapsed, error, result = timed(module, f"http://127.0.0.1:{port}/host")
    expect(error is None, "a literal target completes", repr(error))
    result = result or {}
    expect(result.get("status") == "ok", "the fixture answers the literal target", json.dumps(result)[:200])
    expect(resolution.calls == [], "the literal is never sent to the resolver", f"{resolution.calls} lookups")
    expect(dials == ["127.0.0.1"], "the literal is dialed as itself", repr(dials))
    expect(fixture.hits[before:] == ["/host"], "the fixture is reached once", repr(fixture.hits[before:]))


def check_tls_failure(module, port):
    """A TLS failure is reported for the request that made it, not retried."""
    attempts = []

    class FakeConnection:
        """Establishes the socket, then fails the handshake, as `wrap_socket` would."""

        def __init__(self, host, port, timeout=None):
            self.host = host
            self.port = port
            self.timeout = timeout
            self.sock = None

        def connect(self):
            attempts.append(self.host)
            self.sock = object()
            raise ssl.SSLError("certificate verify failed")

        def close(self):
            self.sock = None

    original = module.CheckedHTTPSConnection
    module.CheckedHTTPSConnection = FakeConnection
    try:
        with Resolution(port):
            _elapsed, error, result = timed(module, f"https://{FALLBACK_NAME}:{port}/host")
    finally:
        module.CheckedHTTPSConnection = original
    expect(error is None, "a TLS failure is a tool result, not an exception", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "a TLS failure is an error result", json.dumps(result)[:200])
    expect(
        result.get("error") == module.DOH_REQUEST_FAILED_MESSAGE,
        "the certificate detail is not returned to the caller",
        repr(result.get("error")),
    )
    expect(len(attempts) == 1, "a TLS failure does not dial again", f"{len(attempts)} attempts")


def check_doh_test_origin_requires_test_env(module, port, fixture):
    """The origin switch grants nothing unless CNDT_ENV=test is also set."""
    before = len(fixture.hits)
    with with_origin(f"http://127.0.0.1:{port}", test_env=False):
        expect(module.doh_test_origin() is None, "the origin is ignored outside a test run", repr(module.doh_test_origin()))
        _elapsed, error, result = timed(module, f"http://127.0.0.1:{port}/host")
    expect(
        isinstance(error, ValueError) and str(error) == module.DOH_BLOCKED_MESSAGE,
        "the fixture origin is refused when CNDT_ENV is not test",
        repr(error) if error else json.dumps(result)[:200],
    )
    expect(fixture.hits[before:] == [], "the refused origin receives nothing", repr(fixture.hits[before:]))


def check_doh_test_origin_allowed_in_test_env(module, port, fixture):
    """The same origin is reachable when the run says it is a test."""
    before = len(fixture.hits)
    with with_origin(f"http://127.0.0.1:{port}"):
        expect(
            module.doh_test_origin() == ("http", "127.0.0.1", port),
            "a test run opens the named origin",
            repr(module.doh_test_origin()),
        )
        _elapsed, error, result = timed(module, f"http://127.0.0.1:{port}/host")
    expect(
        error is None and (result or {}).get("status") == "ok",
        "the fixture answers in a test run",
        repr(error) if error else json.dumps(result)[:200],
    )
    expect(fixture.hits[before:] == ["/host"], "the fixture is reached once in a test run", repr(fixture.hits[before:]))


def node_doh(env, request_id, url):
    """Run the real Node server for one `doh_test` call and return its answer, or None."""
    node = shutil.which("node")
    if node is None:
        return None
    request = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "tools/call",
        "params": {"name": "doh_test", "arguments": {"url": url}},
    }
    try:
        # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
        done = subprocess.run(
            [node, str(NODE_SERVER)],
            input=json.dumps(request) + "\n",
            capture_output=True,
            encoding="utf-8",
            text=True,
            env=env,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return None
    for line in done.stdout.splitlines():
        try:
            answer = json.loads(line)
        except json.JSONDecodeError:
            continue
        if answer.get("id") == request_id:
            return answer
    return None


def check_node_test_origin_gate(module, port, fixture):
    """The Node server ignores the origin switch outside CNDT_ENV=test as well."""
    if shutil.which("node") is None:
        expect(False, "node is on PATH for the Node origin gate", "node was not found")
        return
    origin = f"http://127.0.0.1:{port}"
    closed = dict(os.environ, CNDT_DOH_TEST_ORIGIN=origin)
    closed.pop("CNDT_ENV", None)
    answer = node_doh(closed, "node-origin-closed", f"{origin}/host")
    expect(
        ((answer or {}).get("error") or {}).get("message") == module.DOH_BLOCKED_MESSAGE,
        "the Node server refuses the fixture origin when CNDT_ENV is not test",
        json.dumps(answer)[:200],
    )
    before = len(fixture.hits)
    opened = dict(closed, CNDT_ENV="test")
    answer = node_doh(opened, "node-origin-open", f"{origin}/host")
    result = ((answer or {}).get("result") or {}).get("structuredContent") or {}
    expect(
        result.get("status") == "ok" and fixture.hits[before:] == ["/host"],
        "the Node server reaches the fixture origin in a test run",
        json.dumps(answer)[:200],
    )


def check_origin_ipv6_spelling(module):
    """An expanded IPv6 literal names the same fixture origin as its compressed form."""
    with with_origin("http://[0:0:0:0:0:0:0:1]:9"):
        _elapsed, error, result = timed(module, "http://[::1]:9/dns-query")
    expect(
        error is None and (result or {}).get("error") != module.DOH_BLOCKED_MESSAGE,
        "an expanded IPv6 literal names the same fixture origin as its compressed form",
        repr(error) if error else json.dumps(result)[:200],
    )


def check_header_deadline(module, port):
    """A status line and headers that never arrive are cut at the deadline."""
    budget = 0.5
    module.DOH_TIMEOUT_SECONDS = budget
    try:
        with with_origin(f"http://127.0.0.1:{port}"):
            elapsed, error, result = timed(module, f"http://127.0.0.1:{port}/stall")
    finally:
        module.DOH_TIMEOUT_SECONDS = 5
    expect(error is None, "a stalled header phase is a tool result, not an exception", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "a stalled header phase is an error result", json.dumps(result)[:200])
    expect(
        result.get("error") == f"DoH request exceeded {budget} seconds",
        "the cut carries the shared timeout message",
        repr(result.get("error")),
    )
    expect(
        result.get("error") != module.DOH_REQUEST_FAILED_MESSAGE,
        "a deadline keeps its own message rather than the generic one",
        repr(result.get("error")),
    )
    expect(elapsed < 2, "the header wait ends at the deadline, not later", f"{elapsed:.2f}s")


def check_error_body_deadline(module, port):
    """A timeout while reading an error status's body is a tool result, not an escape."""
    budget = 0.5
    module.DOH_TIMEOUT_SECONDS = budget
    try:
        with with_origin(f"http://127.0.0.1:{port}"):
            elapsed, error, result = timed(module, f"http://127.0.0.1:{port}/drip-error")
    finally:
        module.DOH_TIMEOUT_SECONDS = 5
    expect(error is None, "a timed-out error body does not escape the handler", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "a timed-out error body is an error result", json.dumps(result)[:200])
    expect(
        result.get("error") == f"DoH request exceeded {budget} seconds",
        "the error-body cut carries the shared timeout message",
        repr(result.get("error")),
    )
    expect(elapsed < 2, "the error-body read ends at the deadline", f"{elapsed:.2f}s")


def main():
    module = load_server()
    fixture = start_fixture()
    port = fixture.server_address[1]
    try:
        check_peer_check(module, port, fixture)
        check_tls_rebinding(module)
        check_node_tls_rebinding(module)
        check_mixed_answer(module, port, fixture)
        check_transport_fallback(module, port, fixture)
        check_private_name(module, port)
        check_unresolved(module, port)
        check_literal_not_resolved(module, port, fixture)
        check_tls_failure(module, port)
        check_doh_test_origin_requires_test_env(module, port, fixture)
        check_doh_test_origin_allowed_in_test_env(module, port, fixture)
        check_node_test_origin_gate(module, port, fixture)
        check_origin_ipv6_spelling(module)
        check_header_deadline(module, port)
        check_error_body_deadline(module, port)
    finally:
        fixture.shutdown()
        fixture.server_close()
    if failures:
        print(f"{len(failures)} peer-check check(s) failed", flush=True)
        return 1
    print("DoH peer check: the address that connects is judged on both servers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
