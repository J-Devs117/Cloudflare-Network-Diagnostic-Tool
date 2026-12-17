#!/usr/bin/env python3
"""Cloudflare network diagnostics over newline-delimited JSON-RPC on stdio."""

import decimal
import http.client
import ipaddress
import json
import math
import os
import socket
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.parse
from datetime import datetime, timezone

PROTOCOL_VERSION = "2024-11-05"
# The only version this server speaks. `initialize` echoes it when a client asks for
# it and answers with it for anything else, so a client is never told a version the
# server cannot speak.
SUPPORTED_PROTOCOL_VERSIONS = (PROTOCOL_VERSION,)
MAX_DOH_BYTES = 65536
# Non-JSON bodies are kept only this far, so a remote endpoint cannot stuff the result.
MAX_RAW_CHARS = 4096
# One request line, in UTF-8 bytes. `for line in sys.stdin` grows its buffer until a
# newline arrives, so one client could make the process hold a line of any size.
MAX_REQUEST_LINE = 1 << 20
# One message, and the same string in server/index.js, for a line past that cap.
REQUEST_LINE_MESSAGE = "request line exceeded 1 MiB limit"
# The formatted export document, in UTF-8 bytes, capped in both servers. Pretty
# printing a deep or wide value can be many times its input size, and the response
# carries the document twice, so the pretty JSON formatter refuses an oversized export
# once its output passes the cap. CSV builds its full document and then checks its size.
MAX_EXPORT_BYTES = 1 << 20
EXPORT_LIMIT_MESSAGE = "export output exceeded 1 MiB limit"
# Depth either server will parse. Past it a body is answered as raw text instead, so a
# deeply nested document cannot exhaust the parser's stack (both servers cap it, so the
# same body gets the same answer).
MAX_DOH_JSON_DEPTH = 100
DNS_INVALID = "domain is not a valid hostname"
# The resolver's own wording is platform- and locale-specific: `getaddrinfo` says
# "Name or service not known" where c-ares says `queryA ENOTFOUND …`. One message for
# "no addresses" keeps the two servers' answers identical.
DNS_NO_ANSWER = "domain does not resolve"
DOH_BLOCKED_MESSAGE = "url must not target a loopback, private or link-local address"
# A body that stops before it is complete: a Content-Length it does not fill, or a chunked
# stream that ends before its last chunk. Node's stream reports both as `aborted`; one
# message keeps the two servers' answers identical and says what happened.
DOH_INCOMPLETE_MESSAGE = "DoH response ended before its body was complete"
# The connect, status line, headers and body, after the name is resolved; see
# read_with_deadline() and docs/Modules.md.
DOH_TIMEOUT_SECONDS = 5
# Where a caller-supplied URL must not lead: loopback, RFC1918/ULA private, link-local,
# "this network", CGNAT, IPv4-mapped and NAT64 addresses. Listed explicitly, and mirrored
# in server/index.js, so both servers refuse exactly the same targets (CWE-918).
BLOCKED_DOH_NETWORKS = tuple(
    ipaddress.ip_network(cidr)
    for cidr in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::/128",
        "::1/128",
        "::ffff:0:0/96",
        "64:ff9b::/96",
        "64:ff9b:1::/48",
        "fc00::/7",
        "fe80::/10",
    )
)


def doh_timeout_message():
    """One message, and the same string in server/index.js, for a request
    over its deadline."""
    return f"DoH request exceeded {DOH_TIMEOUT_SECONDS} seconds"


class BlockedDoHTarget(ValueError):
    """A connection reached an address the tool must not send to.

    Raised with the connection up and before anything is written to it, so it is a refused
    target — a protocol error, as a refused literal is — rather than a request that failed.
    """


class CheckedHTTPConnection(http.client.HTTPConnection):
    """A connection that judges the address it actually reached, before writing to it.

    The address check used to resolve the name itself and dial one of its answers, so it
    carried the answer list, walked it as a fallback and decided whether a failure after
    the TCP connect belonged to the address or to the request. The transport now resolves
    and connects as it always does — `socket.create_connection` walks `getaddrinfo`'s
    answers, so a dual-stack name whose first answer has no route still reaches the next —
    and the address that answered is checked here, on the live socket, before the request
    (or, for the TLS subclass, the handshake) is written. A name that answers with a
    different address a moment later (DNS rebinding) therefore cannot reach a private
    target: no address is trusted until it is the one connected to. The URL's name stays on
    the connection for the Host header, and the TLS subclass keeps it for the certificate
    check. A redirect is never followed, so the 3xx is the result rather than a dial.
    """

    deadline = None
    fixture = False
    guard = None

    def open_socket(self, timeout):
        """A connected TCP socket: a literal dialed as itself,
        a name through the resolver."""
        try:
            literal = ipaddress.ip_address(self.host)
        except ValueError:
            literal = None
        if literal is None:
            return socket.create_connection((self.host, self.port), timeout)
        # A literal is dialed as written. `create_connection` would ask the resolver for an
        # address that is already one, and a resolver answer must not decide where a
        # literal leads; Node's `net` skips that lookup for the same reason.
        family = socket.AF_INET6 if literal.version == 6 else socket.AF_INET
        address = (str(literal), self.port, 0, 0) if literal.version == 6 else (str(literal), self.port)
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            sock.connect(address)
        except BaseException:
            sock.close()
            raise
        return sock

    def dial(self):
        """Connect under the deadline, then refuse a peer the tool must not reach."""
        sock = self.open_socket(max(self.deadline - time.monotonic(), 0.001))
        try:
            if not self.fixture and blocked_doh_address(sock.getpeername()[0]):
                raise BlockedDoHTarget(DOH_BLOCKED_MESSAGE)
            if self.guard is not None:
                # The connect is done; the deadline must now cut the status line, the
                # headers and the body, including a TLS handshake in the subclass.
                self.guard.watch(sock)
            return sock
        except BaseException:
            sock.close()
            raise

    def connect(self):
        self.sock = self.dial()


class CheckedHTTPSConnection(CheckedHTTPConnection, http.client.HTTPSConnection):
    """The same peer check, then a TLS handshake that verifies the URL's own host name."""

    def connect(self):
        self.sock = self.dial()
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(doh_timeout_message())
        self.sock.settimeout(remaining)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


class DeadlineGuard:
    """Shut the connection down when the request's whole deadline passes.

    A socket timeout bounds one blocking call, so an endpoint that sends a header byte
    every few seconds stays inside it indefinitely while the synchronous server answers
    nothing else. One timer closes the socket at the deadline, failing whichever connect,
    header or body read is in flight; `expired` says the failure came from the clock
    rather than from the endpoint, which is what the shared timeout message reports.
    """

    def __init__(self, expires):
        self.expires = expires
        self.expired = False
        self._socket = None
        self._timer = None

    def remaining(self):
        """Seconds left in the deadline; never negative, since a socket refuses one."""
        return max(0.0, self.expires - time.monotonic())

    def watch(self, sock):
        self._socket = sock
        self._timer = threading.Timer(self.remaining(), self._fire)
        self._timer.daemon = True
        self._timer.start()

    def _fire(self):
        self.expired = True
        try:
            self._socket.shutdown(socket.SHUT_RDWR)
        except (AttributeError, OSError):
            pass

    def stop(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None


def now():
    """UTC with milliseconds and a `Z`, the exact shape `new Date().toISOString()` gives.

    `isoformat()` defaults to microseconds and `+00:00`, which made the two servers'
    timestamps incomparable and forced the parity checks to ignore the field.
    """
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def trace_candidates():
    """Commands to try, in order, as (executable, fixed arguments) pairs."""
    if sys.platform.startswith("win"):
        # Windows ships tracert rather than traceroute. -d skips reverse DNS and
        # -h/-w bound a full run well inside the 20 second timeout.
        return [("tracert", ["-d", "-h", "15", "-w", "300"])]
    # `--` ends option parsing, so the destination can never be read as a flag even if the
    # leading-dash check above it is ever relaxed.
    return [("traceroute", ["--"]), ("tracepath", ["--"])]


def find_on_path(command):
    """`command` as `PATH` finds it, or None when no directory on `PATH` can run it.

    Resolving before spawning is what keeps the two servers in step: Windows'
    `CreateProcess` also searches its own System32 when `PATH` does not name it, so
    running the bare name traced a route where the Node server (whose spawn honours
    `PATH`) reported `unavailable`.

    `shutil.which` would be the obvious answer but it branches on the real
    `sys.platform`, and Tools/test_windows_trace_route.py forces the Windows branch while
    running on Linux; this searches `PATH`, plus `PATHEXT` when the platform is Windows,
    so the forced branch is testable off Windows.
    """
    names = [command]
    if sys.platform.startswith("win"):
        # PATHEXT is semicolon-separated whatever os.pathsep says, so the Windows branch
        # reads the same names when Tools/test_windows_trace_route.py forces it on Linux.
        extensions = os.environ.get("PATHEXT", ".EXE;.BAT;.CMD").split(";")
        names += [command + extension.strip() for extension in extensions if extension.strip()]
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        if not directory:
            continue
        for name in names:
            candidate = os.path.join(directory, name)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None



def valid_hostname(name):
    """The ASCII label rules the Node server applies, shared so both refuse the same
    converted names before resolution, and a plain ASCII name only after the resolver
    rejected it — a valid ASCII name is never held back by this check."""
    if not name.isascii() or len(name) > 253:
        return False
    labels = (name[:-1] if name.endswith(".") else name).split(".")
    return all(
        label
        and len(label) <= 63
        and not label.startswith("-")
        and not label.endswith("-")
        and all(ch.isalnum() or ch == "-" for ch in label)
        for label in labels
    )


# A cell a spreadsheet would evaluate as a formula starts with one of these. The payload
# is caller-supplied, so an export opened in Excel or LibreOffice must not run it
# (CWE-1236); both servers prefix the same apostrophe so the documents stay identical.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def blocked_doh_address(address):
    """Whether one resolved address is one the tool must not dial."""
    try:
        parsed = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return True  # unparseable is refused rather than guessed at
    return any(parsed in network for network in BLOCKED_DOH_NETWORKS if network.version == parsed.version)


def numeric_doh_host(host):
    """The dotted quad a legacy numeric IPv4 host names, or None.

    WHATWG's URL parser, which Node uses, accepts one to four decimal, octal (a leading
    zero) or hex (`0x`) parts, the last filling the remaining bytes, with one optional
    trailing dot, and canonicalises the result. Python leaves the spelling alone, and
    whether `getaddrinfo` accepts it is platform-specific, so the same URL was refused on
    one server and did not resolve on the other. This does the same arithmetic.
    """
    text = host[:-1] if host.endswith(".") else host
    parts = text.split(".")
    if not text or not 1 <= len(parts) <= 4:
        return None
    numbers = []
    for part in parts:
        base = 10
        if part.startswith(("0x", "0X")):
            base, part = 16, part[2:]
            if not part:
                # WHATWG reads a bare `0x` part as zero rather than as an empty part:
                # Node canonicalises `127.0x.0.1` to `127.0.0.1`. A genuinely empty part,
                # as in `127..0.1`, still fails the check below.
                numbers.append(0)
                continue
        elif len(part) > 1 and part.startswith("0"):
            base, part = 8, part[1:]
        digits = "0123456789abcdef" if base == 16 else "0123456789" if base == 10 else "01234567"
        if not part or any(ch not in digits for ch in part.lower()):
            return None
        numbers.append(int(part, base))
    if len(numbers) == 1:
        if numbers[0] > 0xFFFFFFFF:
            return None
        return str(ipaddress.IPv4Address(numbers[0]))
    if any(number > 255 for number in numbers[:-1]):
        return None
    if numbers[-1] >= 256 ** (5 - len(numbers)):
        return None
    value = 0
    for number in numbers[:-1]:
        value = (value << 8) | number
    value = (value << (8 * (5 - len(numbers)))) | numbers[-1]
    return str(ipaddress.IPv4Address(value))


def canonical_doh_host(host):
    """An IP literal in canonical form, or the lowercased name.

    An IPv6 literal has more than one spelling, and `ipaddress` canonicalises it just as
    the URL parser does in Node, so `http://[0:0:0:0:0:0:0:1]:PORT` and
    `http://[::1]:PORT` name the same fixture origin on both servers.
    """
    try:
        return str(ipaddress.ip_address(host.split("%", 1)[0]))
    except ValueError:
        return host.lower()


def doh_test_origin():
    """The one origin a test fixture may be reached at, or None.

    The loopback fixtures the checks run against cannot be fetched with the address check
    on, so they name their own origin in `CNDT_DOH_TEST_ORIGIN`. Naming one origin is the
    point: a switch that turned the check off would leave every private target reachable
    whenever a deployment's environment happened to carry it, while this one still refuses
    a different scheme, host or port, and every other private address. A value that is not
    an HTTP(S) origin without credentials grants nothing.
    """
    raw = os.environ.get("CNDT_DOH_TEST_ORIGIN", "").strip()
    if not raw:
        return None
    try:
        parts = urllib.parse.urlsplit(raw)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        return None
    if port is None:
        port = 443 if parts.scheme == "https" else 80
    return (parts.scheme, canonical_doh_host(parts.hostname), port)


def resolve_doh_host(host, port):
    """The addresses `host` has, or an empty list when it does not resolve.

    This lookup runs before the request only to refuse a name whose every answer is one the
    tool must not reach; the request itself is connected by the transport, which looks the
    name up again. So these answers decide no dial: `CheckedHTTPConnection` judges the
    address that actually connects, and a name that answers differently to the second
    lookup cannot reach a private target.

    `getaddrinfo` has no timeout of its own, so this lookup is bounded by the system
    resolver, the way `dns_check` is. The request's five seconds start after it, so a
    resolver that never answers can hold the call for the resolver's own timeout — the one
    trade the peer check makes for dropping the resolver thread (docs/Modules.md).
    """
    try:
        answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        return []
    return [answer[4][0] for answer in answers]


def read_with_deadline(response, deadline):
    """Read the DoH body under one overall deadline, not one timeout per socket call.

    A socket timeout bounds each blocking call, so an endpoint that sends a byte every few
    seconds keeps a read inside its window forever while the synchronous server answers
    nothing else. The socket's timeout is set to the time left before each chunk, so the
    whole body — not each read — is bound by `deadline`; `DeadlineGuard` covers the
    connect, the status line and the headers the same way.

    `http.client` offers no deadline of its own, so the socket is reached through the
    response's private `fp.raw._sock` chain; nothing public exposes it. When that chain is
    not there a read cannot be given a timeout, so it is made in a worker thread and
    waited for only as long as the deadline allows (`bounded_read`); the loop's own clock
    check also ends a body that arrives a chunk at a time.

    A connection the peer resets mid-body is raised as the cut it is —
    `http.client.IncompleteRead` — rather than as the platform's own `ConnectionResetError`,
    so the caller answers it with the shared incomplete-body message, the way it answers a
    body that ends short of its `Content-Length`.
    """
    read = getattr(response, "read1", None) or getattr(getattr(response, "fp", None), "read1", None)
    if read is None:
        try:
            return bounded_read(response.read, MAX_DOH_BYTES + 1, deadline)
        except ConnectionResetError:
            # A reset is the body stopping short, not a different answer: see the loop below.
            raise http.client.IncompleteRead(b"") from None
    chunks = []
    remaining_bytes = MAX_DOH_BYTES + 1
    ended = False
    while remaining_bytes > 0:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(doh_timeout_message())
        handle = getattr(getattr(response, "fp", None), "raw", None)
        handle = getattr(handle, "_sock", None)
        size = min(65536, remaining_bytes)
        try:
            if handle is not None:
                try:
                    handle.settimeout(remaining)
                except OSError:
                    pass
                chunk = read(size)
            else:
                # No socket to set a timeout on: the read is bounded by the clock instead.
                chunk = bounded_read(read, size, deadline)
        except ConnectionResetError:
            # The peer reset the connection with the body unfinished, and the platform's
            # error for that must not become the tool's answer: Node's stream reports the
            # same cut as an incomplete message. Raising it as the cut the `IncompleteRead`
            # arm in `doh_test` already answers gives both servers the shared message, with
            # the deadline still winning when the clock closed the socket.
            raise http.client.IncompleteRead(b"") from None
        if not chunk:
            ended = True
            break
        chunks.append(chunk)
        remaining_bytes -= len(chunk)
    # `read1` stops at a clean end of stream without raising, unlike `read()`: a body that
    # ended with bytes still promised by Content-Length is the cut `read()` would raise for.
    if ended and getattr(response, "length", None):
        raise http.client.IncompleteRead(b"")
    return b"".join(chunks)


def bounded_read(read, size, deadline):
    """One read, bounded by the deadline even when its socket cannot be reached.

    With the socket in hand the caller sets its timeout to the time left and the read
    returns or raises on its own. `http.client` exposes no public handle, so when the
    private `fp.raw._sock` chain is not there nothing can interrupt a read already
    blocked: it is made in a worker thread and waited for only as long as the deadline
    allows, and one that outlives it is abandoned with the shared timeout message.
    """
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError(doh_timeout_message())
    outcome = {}

    def run():
        try:
            outcome["chunk"] = read(size)
        except BaseException as exc:  # noqa: BLE001 - handed back to the caller below
            outcome["error"] = exc

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(remaining)
    if worker.is_alive():
        raise TimeoutError(doh_timeout_message())
    if "error" in outcome:
        raise outcome["error"]
    return outcome["chunk"]


def json_bracket_depth(text):
    """How deeply brackets nest in `text`, counting only outside string literals.

    `json.loads` recurses per level, so a document nested past the recursion limit raises
    `RecursionError` — not a parse error, which is what the handler used to catch — so
    the same body got two answers: an error response here, a parsed value in Node. The
    depth is measured before parsing so both servers refuse to parse the same bodies and
    answer them as raw text; a quote and its escapes are skipped, so a bracket inside a
    string is not counted.
    """
    depth = deepest = 0
    in_string = escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            depth += 1
            if depth > deepest:
                deepest = depth
                if deepest > MAX_DOH_JSON_DEPTH:
                    return deepest
        elif ch in "]}":
            depth -= 1
    return deepest


def reject_json_constant(name):
    """Refuse `NaN` and `Infinity`, the literals JSON does not have.

    Node's `JSON.parse` rejects both, so a request line or a body carrying one is a parse
    error there. Raising here gives the same answer, instead of a float Python writes
    back as a bare `NaN`, which no JSON client can read.
    """
    raise ValueError(f"{name} is not valid JSON")


def finite_json(value):
    """Non-finite floats as `None`, the value `JSON.stringify` writes for them.

    Python parses `1e999` as `inf` where Node parses it as `Infinity` and serialises that
    as `null`. A caller-supplied export or a remote DoH body can carry either, and the
    frame this server writes must stay JSON a client can parse (docs/Modules.md).
    The walk uses an explicit stack so a deeply nested value cannot hit the Python
    recursion limit.
    """
    if isinstance(value, (list, dict)):
        root = [] if isinstance(value, list) else {}
        stack = [(value, root)]
        while stack:
            source, target = stack.pop()
            items = enumerate(source) if isinstance(source, list) else source.items()
            for key, item in items:
                if isinstance(item, float) and not math.isfinite(item):
                    item = None
                elif isinstance(item, list):
                    child = []
                    stack.append((item, child))
                    item = child
                elif isinstance(item, dict):
                    child = {}
                    stack.append((item, child))
                    item = child
                if isinstance(target, list):
                    target.append(item)
                else:
                    target[key] = item
        return root
    return None if isinstance(value, float) and not math.isfinite(value) else value


def parse_doh_body(text):
    """The decoded body as JSON, or `{"raw": …}` when it is not JSON we will parse.

    A body nested deeper than `MAX_DOH_JSON_DEPTH` is not parsed: `json.loads` would
    recurse per level, and an endpoint chooses the body. The `RecursionError` arm is a
    belt for a future cap: without it, lowering the guess would revive the crash this
    limit exists to prevent. A body carrying `NaN`, `Infinity` or an overflow such as
    `1e999` is not JSON Node would answer the same way for, so it goes through
    `finite_json` and `reject_json_constant` first.
    """
    if json_bracket_depth(text) > MAX_DOH_JSON_DEPTH:
        return {"raw": text[:MAX_RAW_CHARS]}
    try:
        return finite_json(json.loads(text, parse_constant=reject_json_constant))
    except (json.JSONDecodeError, RecursionError, ValueError):
        return {"raw": text[:MAX_RAW_CHARS]}


def csv_text(text):
    """A string cell with a formula-shaped start defused for a spreadsheet reader.

    Only strings are guarded: a number is rendered by `js_number`, and a negative number
    is a value the reader should keep as one rather than a formula to evaluate.
    """
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def csv_cell(text):
    """A CSV cell quoted exactly as the Node server quotes it, on every Python version.

    `csv.writer` quotes a bare carriage return on 3.10+ and leaves it bare on 3.8, so the
    same result object produced two different documents depending on the runtime.
    """
    if any(ch in text for ch in (",", '"', "\n", "\r")):
        return '"' + text.replace('"', '""') + '"'
    return text


def js_string(text):
    """A JSON string body escaped the way `JSON.stringify` escapes it.

    `json.dumps` escapes the same characters JSON does — quote, backslash and the C0
    controls — and leaves everything else raw with `ensure_ascii=False`. The one gap is a
    lone surrogate, which `JSON.stringify` writes into the string as an escape while
    `dumps` would emit the raw character. `DiagnosticServer.run` serializes each response
    with `ensure_ascii` still at its default, so a raw surrogate would give a valid line
    all the same; escaping it here is not about avoiding a crash, it is so the cell text
    matches Node's, which carries the escape.
    """
    escaped = json.dumps(text, ensure_ascii=False)[1:-1]
    if not any(0xD800 <= ord(ch) <= 0xDFFF for ch in escaped):
        return escaped
    return "".join(
        f"\\u{ord(ch):04x}" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in escaped
    )


def js_number(value):
    """A number rendered the way `JSON.stringify` renders it.

    `repr` supplies the shortest round-tripping digits; the layout around them is the
    ECMAScript choice: plain notation for 1e-6 <= |x| < 1e21, exponent notation outside
    it, `0` for zero and `null` for a non-finite value. An integer too large for a
    double becomes `null` too, as `JSON.stringify` writes the Infinity Node parsed for it.
    """
    try:
        number = float(value)
    except OverflowError:
        return "null"
    if not math.isfinite(number):
        return "null"
    if number == 0:
        return "0"
    sign = "-" if number < 0 else ""
    _, digits, exponent = decimal.Decimal(repr(abs(number))).normalize().as_tuple()
    count = len(digits)
    point = exponent + count
    text = "".join(str(digit) for digit in digits)
    if count <= point <= 21:
        return sign + text + "0" * (point - count)
    if 0 < point <= 21:
        return sign + text[:point] + "." + text[point:]
    if -6 < point <= 0:
        return sign + "0." + "0" * -point + text
    power = point - 1
    mantissa = text[0] + ("." + text[1:] if count > 1 else "")
    return f"{sign}{mantissa}e{'+' if power >= 0 else '-'}{abs(power)}"


def js_property_order(keys):
    """Object keys in the order JavaScript enumerates them.

    `JSON.stringify` and `Object.entries` list integer-like own keys first in ascending
    numeric order, then the other keys in insertion order. Python keeps insertion order
    for both, so without this a key such as `"2"` would be written in a different place.
    """
    index_keys = []
    other_keys = []
    for key in keys:
        if (
            isinstance(key, str)
            and key.isascii()
            and key.isdigit()
            and (key == "0" or not key.startswith("0"))
            and len(key) <= 10
        ):
            number = int(key)
            if number < 0xFFFFFFFF:
                index_keys.append((number, key))
                continue
        other_keys.append(key)
    index_keys.sort(key=lambda pair: pair[0])
    return [key for _, key in index_keys] + other_keys


def js_items(mapping):
    """The mapping's key/value pairs in JavaScript property order."""
    return ((key, mapping[key]) for key in js_property_order(mapping))


def js_json(value):
    """A value as compact JSON, the way the Node server writes a CSV cell.

    The walk uses an explicit stack so a deeply nested value cannot hit the Python
    recursion limit.
    """
    parts = []
    stack = [("value", value)]
    while stack:
        kind, payload = stack.pop()
        if kind == "text":
            parts.append(payload)
        elif payload is None:
            parts.append("null")
        elif payload is True:
            parts.append("true")
        elif payload is False:
            parts.append("false")
        elif isinstance(payload, str):
            parts.append('"' + js_string(payload) + '"')
        elif isinstance(payload, (int, float)):
            parts.append(js_number(payload))
        elif isinstance(payload, list):
            if not payload:
                parts.append("[]")
                continue
            stack.append(("text", "]"))
            for index in range(len(payload) - 1, -1, -1):
                stack.append(("value", payload[index]))
                if index:
                    stack.append(("text", ","))
            parts.append("[")
        elif isinstance(payload, dict):
            if not payload:
                parts.append("{}")
                continue
            items = list(js_items(payload))
            stack.append(("text", "}"))
            for index in range(len(items) - 1, -1, -1):
                key, item = items[index]
                stack.append(("value", item))
                stack.append(("text", '"' + js_string(key) + '":'))
                if index:
                    stack.append(("text", ","))
            parts.append("{")
        else:
            raise TypeError(f"cannot render {type(payload).__name__} as JSON")
    return "".join(parts)


def js_pretty_json(value, level=0, limit=MAX_EXPORT_BYTES):
    """Pretty JSON with two-space indentation, as `JSON.stringify(value, null, 2)` writes it.

    `json.dumps` writes a float as `1.0` where `JSON.stringify` writes `1`, and `1e+16`
    where it writes `10000000000000000`. Building the document from `js_string` and
    `js_number` gives `format: json` the same number and string text as the Node server.
    The walk uses an explicit stack so a document nested as deeply as `json.loads`
    accepts cannot exhaust the Python call stack. Children are visited one at a time,
    and output is counted in UTF-8 bytes as it is produced, so a wide value cannot queue
    work for every child before `ValueError` is raised once the output passes `limit`.
    """
    step = "  "
    parts = []
    size = 0

    def append(text):
        nonlocal size
        size += len(text) if text.isascii() else len(text.encode("utf-8"))
        if limit is not None and size > limit:
            raise ValueError(EXPORT_LIMIT_MESSAGE)
        parts.append(text)

    stack = [("value", value, level, True)]
    while stack:
        kind, payload, depth, first = stack.pop()
        if kind == "text":
            append(payload)
        elif kind == "array":
            try:
                item = next(payload)
            except StopIteration:
                append("\n" + step * depth + "]")
                continue
            append(("\n" if first else ",\n") + step * (depth + 1))
            stack.append(("array", payload, depth, False))
            stack.append(("value", item, depth + 1, True))
        elif kind == "object":
            keys, mapping = payload
            try:
                key = next(keys)
            except StopIteration:
                append("\n" + step * depth + "}")
                continue
            append(("\n" if first else ",\n") + step * (depth + 1) + '"' + js_string(key) + '": ')
            stack.append(("object", payload, depth, False))
            stack.append(("value", mapping[key], depth + 1, True))
        elif payload is None:
            append("null")
        elif payload is True:
            append("true")
        elif payload is False:
            append("false")
        elif isinstance(payload, str):
            append('"' + js_string(payload) + '"')
        elif isinstance(payload, (int, float)):
            append(js_number(payload))
        elif isinstance(payload, list):
            if not payload:
                append("[]")
                continue
            append("[")
            stack.append(("array", iter(payload), depth, True))
        elif isinstance(payload, dict):
            if not payload:
                append("{}")
                continue
            append("{")
            stack.append(("object", (iter(js_property_order(payload)), payload), depth, True))
        else:
            raise TypeError(f"cannot render {type(payload).__name__} as JSON")
    return "".join(parts)


REQUEST_LINE_TOO_LONG = object()


def read_request_line(stream, limit=MAX_REQUEST_LINE):
    """One request line, bounded by `limit` UTF-8 bytes, or `REQUEST_LINE_TOO_LONG`.

    `for line in stream` reads until a newline, so a client that never sends one could
    make the process hold a line of any size. `readline` asks for at most `limit + 2`
    characters — enough for a line of `limit` bytes plus CRLF — and a line that fills the
    bound without a newline is drained, so the next request still starts at a line
    boundary. `None` at EOF.
    """
    raw = stream.readline(limit + 2)
    if raw == "":
        return None
    if raw.endswith("\n"):
        content = raw[:-1]
        if content.endswith("\r"):
            content = content[:-1]
    elif len(raw) == limit + 2:
        # The bound filled without a newline: this line is over the cap, whatever it
        # holds. Read the rest and drop it so the next read starts on a fresh line.
        while True:
            rest = stream.readline(limit + 2)
            if rest == "" or rest.endswith("\n"):
                break
        return REQUEST_LINE_TOO_LONG
    else:
        content = raw
    return REQUEST_LINE_TOO_LONG if len(content.encode("utf-8")) > limit else content


class DiagnosticServer:
    """MCP-style JSON-RPC stdio server with network diagnostic tools."""

    def __init__(self):
        self.version = "1.0.2"
        self.name = "Cloudflare Network Diagnostic Tool"
        self.tools = {
            "dns_check": {
                "description": "Resolve IPv4 and IPv6 addresses for a domain.",
                "inputSchema": {"type": "object", "properties": {"domain": {"type": "string", "description": "Domain name to resolve"}}, "required": ["domain"], "additionalProperties": False},
                "handler": self.dns_check,
            },
            "doh_test": {
                "description": "Send a request to a DNS-over-HTTPS endpoint.",
                "inputSchema": {"type": "object", "properties": {"url": {"type": "string", "format": "uri", "description": "HTTP(S) DoH endpoint URL"}}, "required": ["url"], "additionalProperties": False},
                "handler": self.doh_test,
            },
            "trace_route": {
                "description": "Run traceroute or tracepath to a destination when available.",
                "inputSchema": {"type": "object", "properties": {"destination": {"type": "string", "description": "Host or IP address"}}, "required": ["destination"], "additionalProperties": False},
                "handler": self.trace_route,
            },
            "health_score": {
                "description": "Check TCP connectivity to Cloudflare DNS and return a basic health result.",
                "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
                "handler": self.health_score,
            },
            "export_results": {
                "description": "Format diagnostic results as JSON or CSV.",
                "inputSchema": {"type": "object", "properties": {"format": {"type": "string", "enum": ["json", "csv"]}, "results": {"type": "object", "description": "Diagnostic payload to export"}}, "additionalProperties": False},
                "handler": self.export_results,
            },
        }

    def dns_check(self, domain):
        if not isinstance(domain, str) or not domain.strip():
            raise ValueError("domain must be a non-empty string")
        typed = domain.strip()
        domain = typed
        if not domain.isascii():
            # CPython's getaddrinfo encodes a Unicode name before resolving, but with
            # IDNA2003 where Node's domainToASCII uses UTS#46. Case and composition are
            # normalised here so both start from the same name; the encodings still
            # differ for a few characters (ß, final sigma) — docs/Modules.md lists them.
            domain = unicodedata.normalize("NFC", domain).lower()
            try:
                domain = domain.encode("idna").decode("ascii")
            except UnicodeError:
                pass  # the label check below refuses it, the same on both servers
            if not valid_hostname(domain):
                return {"tool": "dns_check", "domain": typed, "status": "error", "addresses": [], "error": DNS_INVALID, "timestamp": now()}
        try:
            addresses = sorted({entry[4][0] for entry in socket.getaddrinfo(domain, None)})
            return {"tool": "dns_check", "domain": domain, "status": "ok", "addresses": addresses, "timestamp": now()}
        except OSError:
            # Every resolver failure, not just `gaierror`: `herror` and the other
            # `OSError` subclasses the resolver can raise must be a tool result too, and
            # all of them report the message Node reports for the same outcome.
            error = DNS_NO_ANSWER
        except UnicodeError:
            # CPython IDNA-encodes the name before asking the resolver, so a label it
            # rejects (empty, too long) raises here instead of a gaierror.
            error = DNS_INVALID
        if error != DNS_INVALID and not valid_hostname(domain):
            error = DNS_INVALID
        return {"tool": "dns_check", "domain": domain, "status": "error", "addresses": [], "error": error, "timestamp": now()}

    def doh_test(self, url):
        if not isinstance(url, str):
            raise ValueError("url must be a valid HTTP(S) URL")
        # WHATWG treats a backslash as a path separator, so Node's parser can turn
        # `http://127.0.0.1\\x` into a loopback URL. Neither server accepts one: a URL
        # has no backslash, and refusing it keeps the two parsers on one answer.
        if "\\" in url:
            raise ValueError("url must be a valid HTTP(S) URL")
        try:
            parsed = urllib.parse.urlsplit(url)
        except ValueError as exc:
            raise ValueError("url must be a valid HTTP(S) URL") from exc
        if not parsed.scheme:
            raise ValueError("url must be a valid HTTP(S) URL")
        if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
            raise ValueError("url must use HTTP or HTTPS and must not contain credentials")
        if not parsed.netloc:
            raise ValueError("url must be a valid HTTP(S) URL")
        # A raw control character is refused rather than stripped or encoded. Node's URL
        # parser drops tab and newline and percent-encodes the rest, so the same string
        # reached the endpoint there and was rejected here.
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in url):
            raise ValueError("url must be a valid HTTP(S) URL")
        try:
            port = parsed.port
        except ValueError as exc:
            # A non-numeric or out-of-range port. Node's URL parser refuses both, so
            # neither server treats one as an address to dial.
            raise ValueError("url must be a valid HTTP(S) URL") from exc
        if port is not None and not 0 <= port <= 65535:
            raise ValueError("url must be a valid HTTP(S) URL")
        if not parsed.hostname:
            # Node's URL parser refuses a hostless authority too; without this the lookup
            # below would be handed None instead of a name.
            raise ValueError("url must be a valid HTTP(S) URL")
        default_port = 443 if parsed.scheme == "https" else 80
        # Reject whitespace exposed by percent decoding before it reaches the resolver.
        host = urllib.parse.unquote(parsed.hostname)
        if any(ch.isspace() for ch in host) or "\\" in host:
            raise ValueError("url must be a valid HTTP(S) URL")
        if "%" in host:
            # An IPv6 zone id. WHATWG refuses one, so Node's URL parser rejects the URL;
            # Python would otherwise hand `fe80::1%eth0` to the resolver.
            raise ValueError("url must be a valid HTTP(S) URL")
        host = numeric_doh_host(host) or host
        target_port = port if port is not None else default_port
        fixture = doh_test_origin() == (parsed.scheme, canonical_doh_host(host), target_port)
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            literal = None
        if literal is not None:
            # A literal is judged before dialing: nothing has to connect to know where it
            # leads, and a refused one is never dialed at all.
            if not fixture and blocked_doh_address(str(literal)):
                raise ValueError(DOH_BLOCKED_MESSAGE)
        else:
            answers = resolve_doh_host(host, target_port)
            if not answers:
                # Nothing to dial, so the request is a tool result with the shared message
                # rather than the transport's own resolver error.
                return {"tool": "doh_test", "url": url, "status": "error", "error": DNS_NO_ANSWER, "timestamp": now()}
            if not fixture and all(blocked_doh_address(answer) for answer in answers):
                # Every answer is one the tool must not reach: refuse before dialing. A name
                # that also has a public answer is dialed, and the address it reaches is
                # judged by the connection; see CheckedHTTPConnection and docs/Modules.md.
                raise ValueError(DOH_BLOCKED_MESSAGE)
        # The deadline starts after the lookup: resolution is the system resolver's to
        # bound, and the five seconds cover the connect, the status line, the headers and the
        # body (docs/Modules.md).
        deadline = time.monotonic() + DOH_TIMEOUT_SECONDS
        guard = DeadlineGuard(deadline)
        connection = None
        try:
            connection_class = CheckedHTTPSConnection if parsed.scheme == "https" else CheckedHTTPConnection
            connection = connection_class(host, target_port, timeout=max(guard.remaining(), 0.001))
            connection.deadline = deadline
            connection.fixture = fixture
            connection.guard = guard
            # The transport resolves and connects; the connection refuses a peer the check
            # forbids and starts the deadline's watchdog once the socket is up.
            connection.connect()
            # Status line, headers and body share the one deadline: the guard closes the
            # socket when it passes, so a drip cannot extend it.
            connection.sock.settimeout(max(guard.remaining(), 0.001))
            target = parsed.path or "/"
            if parsed.query:
                target = f"{target}?{parsed.query}"
            connection.request("GET", target, headers={"Accept": "application/dns-json", "Accept-Encoding": "identity", "User-Agent": "Cloudflare-Diagnostic-Tool/1.0"})
            response = connection.getresponse()
            if response.status == 101 or 300 <= response.status < 400:
                # Report protocol switches and redirects without reading their bodies.
                return self.doh_result(url, response.status, b"")
            payload = read_with_deadline(response, deadline)
            if guard.expired:
                # The guard closed the socket at the deadline; the read then sees the end of
                # the stream, so a short body is a cut request rather than a complete one.
                raise TimeoutError(doh_timeout_message())
            return self.doh_result(url, response.status, payload)
        except http.client.InvalidURL as exc:
            # A host `http.client` refuses to put on the wire (a space or an empty label
            # in it, a non-numeric port) is one the Node server's URL parser rejects too,
            # so this is an invalid URL rather than a failed request. It is not an OSError,
            # so before this it escaped the handler and ended the session.
            raise ValueError("url must be a valid HTTP(S) URL") from exc
        except BlockedDoHTarget:
            # The address that answered is one the tool must not reach. Like a refused
            # literal, that is a protocol error rather than a request that failed.
            raise
        except http.client.IncompleteRead:
            # The body stopped before it was complete: a Content-Length it did not fill, or a
            # chunked stream that ended before its last chunk. Both servers report that as a
            # failed request rather than a short success (docs/Modules.md). But when the
            # deadline closed the socket mid-body, the cut is the clock's rather than the
            # endpoint's, and the shared timeout message wins.
            error = doh_timeout_message() if guard.expired else DOH_INCOMPLETE_MESSAGE
            return {"tool": "doh_test", "url": url, "status": "error", "error": error, "timestamp": now()}
        except socket.gaierror:
            # The transport's own lookup failed — a name that stopped resolving, or one the
            # pre-flight read differently. The shared message, not the resolver's wording,
            # which differs between the two runtimes.
            return {"tool": "doh_test", "url": url, "status": "error", "error": DNS_NO_ANSWER, "timestamp": now()}
        except (http.client.HTTPException, TimeoutError, socket.timeout, OSError, ValueError) as exc:
            # `http.client` does not raise on 4xx/5xx, so everything here is a request
            # that never completed: a refused or timed-out connection, a body that broke
            # off mid-read, a read that outlived the deadline — on a 200 or on an error
            # status, which used to escape the handler and end the session — or a URL the
            # stdlib cannot encode. Node reports each as a tool result, so this must too.
            timed_out = guard.expired or isinstance(exc, (TimeoutError, socket.timeout))
            return {"tool": "doh_test", "url": url, "status": "error", "error": doh_timeout_message() if timed_out else str(exc), "timestamp": now()}
        finally:
            guard.stop()
            if connection is not None:
                connection.close()

    def doh_result(self, url, status, payload):
        """The tool result for a DoH response body; over-cap is an outcome, not -32602."""
        if len(payload) > MAX_DOH_BYTES:
            return {"tool": "doh_test", "url": url, "status": "error", "statusCode": status, "error": "DoH response exceeded 64 KiB limit", "timestamp": now()}
        text = payload.decode("utf-8", errors="replace")
        data = parse_doh_body(text)
        return {"tool": "doh_test", "url": url, "status": "ok" if 200 <= status < 300 else "error", "statusCode": status, "response": data, "timestamp": now()}

    def trace_route(self, destination):
        if not isinstance(destination, str) or not destination.strip() or any(ch.isspace() or ch == "\0" for ch in destination) or destination.strip().startswith("-"):
            raise ValueError("destination must be a non-empty host or IP without whitespace and must not start with '-'")
        destination = destination.strip()
        for command, fixed_args in trace_candidates():
            # Resolve first and run what was resolved, so PATH alone decides what this
            # server can run; see find_on_path(). The conformance comparison empties PATH
            # to get `unavailable` from both servers, and is what caught them disagreeing.
            resolved = find_on_path(command)
            if resolved is None:
                continue
            # A lone surrogate has no encoding as an argv on any platform. Node's spawn
            # substitutes U+FFFD for each one before the command line exists, so do the
            # same here and keep `destination` in the result, which is the value Node
            # echoes. (Encoding with "replace" would write `?`, and encoding the surrogate
            # and decoding it back would write one U+FFFD per byte.)
            argument = "".join("\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in destination)
            try:
                try:
                    # UTF-8 explicitly: Node decodes the child as UTF-8, so the locale's
                    # preferred encoding must not decide what this server reports.
                    completed = subprocess.run([resolved, *fixed_args, argument], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, check=False)
                except UnicodeEncodeError:
                    # A non-UTF-8 locale encodes argv with its own filesystem encoding,
                    # which cannot carry the U+FFFD above. Node writes UTF-8 bytes
                    # whatever the locale, so pass the same bytes it does.
                    completed = subprocess.run([resolved, *fixed_args, argument.encode("utf-8")], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, check=False)
            except FileNotFoundError:
                continue
            except (subprocess.TimeoutExpired, OSError, ValueError) as exc:
                # A binary that exists but cannot run (wrong format, permissions) is a
                # failed trace, not a reason to lose the rest of the session.
                return {"tool": "trace_route", "destination": destination, "status": "error", "error": str(exc), "timestamp": now()}
            output = completed.stdout.strip() or completed.stderr.strip() or "No output captured"
            return {"tool": "trace_route", "destination": destination, "status": "ok" if completed.returncode == 0 else "error", "returnCode": completed.returncode, "output": output, "timestamp": now()}
        return {"tool": "trace_route", "destination": destination, "status": "unavailable", "message": "No traceroute, tracepath or tracert utility available on this system.", "timestamp": now()}

    def health_score(self):
        try:
            with socket.create_connection(("1.1.1.1", 443), timeout=3):
                reachable = True
        except OSError:
            reachable = False
        return {"tool": "health_score", "score": 95 if reachable else 64, "status": "healthy" if reachable else "degraded", "reachable": reachable, "timestamp": now()}

    def export_results(self, format="json", results=None):
        if format not in ("json", "csv"):
            raise ValueError("format must be 'json' or 'csv'")
        if results is None:
            results = {}
        if not isinstance(results, dict):
            raise ValueError("results must be an object")
        if format == "json":
            content = js_pretty_json(results)
        else:
            rows = ["name,value"]
            for key, value in js_items(results):
                # A string is guarded against a formula shape and every other value is
                # compact JSON, matching the Node server. A nested string sits inside JSON
                # text in its cell, where a spreadsheet reads no formula.
                cell = csv_text(value) if isinstance(value, str) else js_json(value)
                rows.append(f"{csv_cell(csv_text(key))},{csv_cell(cell)}")
            content = "\n".join(rows)
        # Node's Buffer.byteLength counts a lone surrogate as the 3-byte U+FFFD that
        # UTF-8 substitutes for it; surrogatepass gives the same count without raising
        # UnicodeEncodeError on a CSV string or key that holds one.
        if len(content.encode("utf-8", "surrogatepass")) > MAX_EXPORT_BYTES:
            raise ValueError(EXPORT_LIMIT_MESSAGE)
        return {"tool": "export_results", "format": format, "status": "ok", "content": content, "timestamp": now()}

    def list_tools(self):
        return [{"name": name, "description": tool["description"], "inputSchema": tool["inputSchema"]} for name, tool in self.tools.items()]

    def process_message(self, message):
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            return {"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None, "error": {"code": -32600, "message": "Invalid Request"}}
        notification = "id" not in message
        msg_id = message.get("id")
        params = message.get("params", {})
        if not isinstance(params, dict):
            return None if notification else {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": "params must be an object"}}

        method = message["method"]
        if method == "notifications/initialized":
            return None
        if method == "initialize":
            requested = params.get("protocolVersion")
            version = requested if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS else PROTOCOL_VERSION
            result = {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": {"name": self.name, "version": self.version}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": self.list_tools()}
        elif method == "tools/call":
            try:
                name = params.get("name")
                if not isinstance(name, str):
                    raise ValueError("tool name must be a string")
                tool = self.tools.get(name)
                if tool is None:
                    raise ValueError(f"Unknown tool '{name}'")
                arguments = params.get("arguments", {})
                if not isinstance(arguments, dict):
                    raise ValueError("arguments must be a JSON object")
                schema = tool["inputSchema"]
                missing = [key for key in schema.get("required", []) if key not in arguments]
                if missing:
                    raise ValueError(f"Missing required argument '{missing[0]}'")
                extra = set(arguments) - set(schema.get("properties", {}))
                if schema.get("additionalProperties") is False and extra:
                    raise ValueError(f"Unexpected argument '{sorted(extra)[0]}'")
                output = tool["handler"](**arguments)
                result = {"content": [{"type": "text", "text": json.dumps(output)}], "structuredContent": output, "isError": output.get("status") == "error"}
            except Exception as exc:
                # The Node server answers any handler failure with -32602, and a handler
                # that raises something other than TypeError or ValueError would otherwise
                # escape this loop and take the whole session with it.
                return None if notification else {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": str(exc)}}
        else:
            return None if notification else {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

        return None if notification else {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def run(self):
        # JSON-RPC over stdio is UTF-8. Python would otherwise use the locale's encoding:
        # cp1252 on a Windows pipe turned `é` into `Ã©`, and under a UTF-8 locale a stray
        # invalid byte became a lone surrogate (surrogateescape) that was written back
        # out, where Node substitutes U+FFFD. `replace` gives both servers one answer.
        reconfigure = getattr(sys.stdin, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")
        while True:
            line = read_request_line(sys.stdin)
            if line is None:
                break
            if line is REQUEST_LINE_TOO_LONG:
                # One answer for one line; the rest was drained, so the next request
                # still starts at a line boundary. There is no id: it was never parsed.
                response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": REQUEST_LINE_MESSAGE}}
            else:
                line = line.strip()
                if not line:
                    continue
                try:
                    # `NaN` and `Infinity` are not JSON, so the Node server answers Parse
                    # error for a line carrying one; the constant check raises the same
                    # way, and `finite_json` turns an overflow (`1e999`) into the `null`
                    # Node writes.
                    message = finite_json(json.loads(line, parse_constant=reject_json_constant))
                except (json.JSONDecodeError, RecursionError, ValueError):
                    # A deeply nested request is unparseable rather than fatal: json.loads
                    # recurses per level, and the Node server answers such a line too.
                    response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
                else:
                    response = self.process_message(message)
            if response is not None:
                sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    DiagnosticServer().run()
