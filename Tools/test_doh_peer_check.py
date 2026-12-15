#!/usr/bin/env python3
"""`doh_test` connects only to checked addresses, inside one deadline.

Python resolves a name once, removes every blocked answer and dials only the remaining
checked addresses, in resolver order, so a dual-stack name whose first checked answer has
no route still reaches the next. It does not look the name up again when it connects, so a
name that answers differently a moment later (DNS rebinding) cannot open a TCP connection
to a blocked peer. The peer check on the live socket stays as the backstop before the
request is written. What this file pins:

- a name whose one lookup returns a blocked answer beside the fixture's loopback connects
  only to the loopback answer the fixture origin allows, and opens no TCP connection to
  the blocked one;
- a name whose first lookup is public and whose second would be the fixture's loopback
  never makes that second lookup and opens no TCP connection to the blocked listener, over
  HTTP or HTTPS;
- a name with a public answer among blocked answers connects only to the public checked
  answer, never to the blocked one;
- a name whose first checked answer cannot be dialed still reaches the next checked one;
- an IP literal is dialed as written and never handed to the resolver;
- a name that does not resolve is the shared tool result and nothing is dialed;
- a TLS handshake failure is that request's result, not a reason to redial;
- the deadline still bounds the header phase and an error status's body.

The HTTPS rebinding case also runs the real Node server as well as the loaded Python
module. Node starts its TLS handshake when the transport connects, so a dial-time lookup
that kept a blocked answer would put the URL's name on the wire before the peer check
could refuse it. The Node section stubs both of its lookups from one table — public to the
pre-flight, loopback to the dial — and asserts the refused listener receives nothing.

Nothing here reaches the network: the fixture is a loopback HTTP server, and resolution and
unreachable test addresses are stubbed in-process or in each runtime, so every name
answers from this file alone.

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
CHECKED_MIXED_NAME = "checked-mixed.test"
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
        self.server.settimeout(0.5)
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
        self.thread.join(1)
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
    """Answers this file's names from the one lookup Python is allowed to make.

    Each name has a sequence of answers; the last one repeats. A second answer exists only
    so an old or regressed client that resolves again would be caught: Python must connect
    from the first lookup's checked answers.
    """

    def __init__(self, port):
        self.port = port
        self.calls = []
        self.index = {}
        self.table = {
            # Public to the one lookup, loopback if a client looked a second time.
            PEER_NAME: [[("192.0.2.9", socket.AF_INET)], [("127.0.0.1", socket.AF_INET)]],
            # Both blocked and public answers in one checked list; only public is allowed.
            MIXED_NAME: [[("127.0.0.1", socket.AF_INET), ("192.0.2.9", socket.AF_INET)], [("127.0.0.1", socket.AF_INET)]],
            # A blocked answer and the fixture's allowed loopback in one checked list.
            CHECKED_MIXED_NAME: [[("198.18.0.1", socket.AF_INET), ("127.0.0.1", socket.AF_INET)], [("198.18.0.1", socket.AF_INET)]],
            # Nothing listens on `::1`, so only trying the next checked answer reaches the
            # fixture.
            FALLBACK_NAME: [[("::1", socket.AF_INET6), ("127.0.0.1", socket.AF_INET)], [("::1", socket.AF_INET6), ("127.0.0.1", socket.AF_INET)]],
            # The same public/loopback pair for HTTPS: only the checked public answer is
            # dialed, never the blocked loopback listener.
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


class ConnectRecorder:
    """Record every socket connect, and refuse named test addresses without dialing.

    `192.0.2.9` is a documentation address a checked public answer can name; refusing it
    here keeps the test off the network while still recording whether the client tried
    the blocked loopback address instead. `198.18.0.1` is blocked and also refused if a
    regression ever tries to connect to it.
    """

    def __init__(self, refused=()):
        self.calls = []
        self.refused = set(refused)
        self.original = None

    def __enter__(self):
        recorder = self
        recorder.original = socket.socket.connect

        def connect(sock, address):
            host = address[0] if isinstance(address, tuple) else str(address)
            recorder.calls.append(host)
            if host in recorder.refused:
                raise OSError("test: unreachable checked address")
            return recorder.original(sock, address)

        socket.socket.connect = connect
        return self

    def __exit__(self, *exception):
        socket.socket.connect = self.original


def with_origin(origin):
    """Set the fixture switch for one call, and unset it whatever the call does."""

    class Switch:
        def __enter__(self):
            os.environ["CNDT_DOH_TEST_ORIGIN"] = origin

        def __exit__(self, *exception):
            os.environ.pop("CNDT_DOH_TEST_ORIGIN", None)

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
    """A rebinding name connects only to its checked first answer, never the blocked one."""
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution, ConnectRecorder({"192.0.2.9"}) as connects:
        _elapsed, error, result = timed(module, f"http://{PEER_NAME}:{port}/host")
    expect(error is None, "a checked public address that cannot be reached is a tool result, not an exception", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "the failed checked answer is an error result", json.dumps(result)[:200])
    expect(dials == [PEER_NAME], "the name is dialed once", repr(dials))
    expect(resolution.calls == [PEER_NAME], "the name is looked up once, before the request", repr(resolution.calls))
    expect(
        connects.calls == ["192.0.2.9"],
        "only the checked public answer is connected to, never the later loopback answer",
        repr(connects.calls),
    )
    expect(fixture.hits[before:] == [], "the blocked loopback listener receives no request", repr(fixture.hits[before:]))


def check_tls_rebinding(module):
    """A TLS dial connects only to its checked answer, never the blocked loopback listener."""
    with ByteRecorder() as listener, Resolution(listener.port) as resolution, ConnectRecorder({"192.0.2.9"}) as connects:
        _elapsed, error, result = timed(module, f"https://{TLS_PEER_NAME}:{listener.port}/host")
    expect(error is None, "a checked public TLS address that cannot be reached is a tool result, not an exception", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "the failed checked TLS answer is an error result", json.dumps(result)[:200])
    expect(resolution.calls == [TLS_PEER_NAME], "the TLS name is looked up once, before the request", repr(resolution.calls))
    expect(
        connects.calls == ["192.0.2.9"],
        "the TLS dial connects only to the checked public answer",
        repr(connects.calls),
    )
    expect(listener.accepted == 0, "no TCP connection is made to the blocked loopback listener", f"{listener.accepted} connections")
    expect(listener.received == b"", "the blocked TLS listener receives no bytes", repr(listener.received[:16]))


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
    """A mixed checked list connects only to its allowed public answer."""
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution, ConnectRecorder({"192.0.2.9"}) as connects:
        _elapsed, error, result = timed(module, f"http://{MIXED_NAME}:{port}/host")
    expect(error is None, "a mixed checked answer that cannot reach its public address is a tool result", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "the mixed checked answer is an error result", json.dumps(result)[:200])
    expect(resolution.calls == [MIXED_NAME], "the mixed answer is looked up once, before the request", repr(resolution.calls))
    expect(dials == [MIXED_NAME], "the mixed name is dialed once", repr(dials))
    expect(
        connects.calls == ["192.0.2.9"],
        "the blocked answer in the mixed list is never connected to",
        repr(connects.calls),
    )
    expect(fixture.hits[before:] == [], "the mixed name's blocked peer never receives the request", repr(fixture.hits[before:]))


def check_checked_mixed_answer(module, port, fixture):
    """One checked lookup with a blocked and allowed answer dials only the allowed one."""
    before = len(fixture.hits)
    with counting_dials(module) as dials, Resolution(port) as resolution, ConnectRecorder({"198.18.0.1"}) as connects, with_origin(f"http://{CHECKED_MIXED_NAME}:{port}"):
        _elapsed, error, result = timed(module, f"http://{CHECKED_MIXED_NAME}:{port}/host")
    expect(error is None, "a checked list with a blocked answer completes at its allowed answer", repr(error))
    result = result or {}
    expect(result.get("status") == "ok", "the allowed checked answer completes the request", json.dumps(result)[:200])
    expect(
        (result.get("response") or {}).get("host") == f"{CHECKED_MIXED_NAME}:{port}",
        "the Host header stays the URL's name",
        json.dumps(result.get("response")),
    )
    expect(resolution.calls == [CHECKED_MIXED_NAME], "the checked list is looked up once", repr(resolution.calls))
    expect(dials == [CHECKED_MIXED_NAME], "the mixed checked name is dialed once", repr(dials))
    expect(
        connects.calls == ["127.0.0.1"],
        "only the allowed checked loopback answer is connected to",
        repr(connects.calls),
    )
    expect(fixture.hits[before:] == ["/host"], "the fixture is reached once", repr(fixture.hits[before:]))


def check_transport_fallback(module, port, fixture):
    """An answer that cannot be dialed must not cost the next checked answer the fixture.

    The one lookup answers with `::1` first, where nothing listens, and the loopback
    fixture second. The connection tries every checked answer in resolver order.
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
    expect(dials == [FALLBACK_NAME], "the name is dialed once", repr(dials))
    expect(len(resolution.calls) == 1, "the fallback uses the one checked lookup", f"{len(resolution.calls)} lookups")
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
        with Resolution(port), with_origin(f"https://{FALLBACK_NAME}:{port}"):
            _elapsed, error, result = timed(module, f"https://{FALLBACK_NAME}:{port}/host")
    finally:
        module.CheckedHTTPSConnection = original
    expect(error is None, "a TLS failure is a tool result, not an exception", repr(error))
    result = result or {}
    expect(result.get("status") == "error", "a TLS failure is an error result", json.dumps(result)[:200])
    expect(
        "certificate verify failed" in (result.get("error") or ""),
        "the certificate error is the result",
        repr(result.get("error")),
    )
    expect(len(attempts) == 1, "a TLS failure does not dial again", f"{len(attempts)} attempts")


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
        check_checked_mixed_answer(module, port, fixture)
        check_transport_fallback(module, port, fixture)
        check_private_name(module, port)
        check_unresolved(module, port)
        check_literal_not_resolved(module, port, fixture)
        check_tls_failure(module, port)
        check_origin_ipv6_spelling(module)
        check_header_deadline(module, port)
        check_error_body_deadline(module, port)
    finally:
        fixture.shutdown()
        fixture.server_close()
    if failures:
        print(f"{len(failures)} peer-check check(s) failed", flush=True)
        return 1
    print("DoH peer check: only checked addresses are dialed and the connected peer is judged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
