#!/usr/bin/env python3
"""Differential test: both servers must answer a randomized corpus identically.

`Tools/check-conformance.py` pins 43 hand-written cases. That catches drift in the
behaviour someone thought to list, and nothing else. This drives both servers with a
seeded random corpus plus a fixed set of edge cases and fails on any difference in the
JSON-RPC responses, so validation rules, error wording, argument defaults, protocol
edge handling and export formatting cannot drift apart in ways nobody wrote down.

The corpus is deterministic: the seed defaults to 20261128 and `--seed` explores a
different one. Nothing here reaches the network, but the success and error paths that
normally need one are compared too: name resolution is stubbed in both runtimes from one
table (A, AAAA, both, neither), DoH is served by a loopback fixture (200, 404, 503, a
redirect that is not followed, empty, non-JSON, over the 64 KiB cap, a body nested
past the shared parse depth, and two bodies JSON does not define — `NaN`, which both
refuse as text, and `1e999`, which both read as `null`), `trace_route` runs a shim
`traceroute` that succeeds for one destination and exits 1 for another, so a completed
trace and a failed one are compared field by field (`check-conformance.py` keeps the
empty-PATH "unavailable" case), and `health_score` — which dials 1.1.1.1 — is not
generated; `check-conformance.py` stubs that probe and asserts both documented scores
instead. Timestamps record the instant a call ran, so they are compared by shape —
`YYYY-MM-DDTHH:MM:SS.mmmZ` on both servers — rather than ignored, the `doh_test` echo is
compared with the URL that was sent, including one endpoint addressed without a path, and
every `dns_check` address list is checked against a sorted copy of itself.

Usage: python3 Tools/test_parity.py [--seed N] [--count N]
"""

import argparse
import importlib.util
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SEED = 20261128
DEFAULT_COUNT = 300

# Values that fail `dns_check`'s own check, so no name is ever resolved.
BAD_DOMAINS = ["", " ", "\t", "\n", "\r\n  ", 42, 1.5, True, None, [], {}, ["example.com"]]

# URLs both servers reject before a request is made: no scheme, no host, a scheme
# other than HTTP(S), credentials, unparseable brackets, or a host neither parser will
# accept (a space in it). None of them can fetch.
BAD_URLS = [
    "", " ", ":", "http://", "https://", "http://[", "%%%",
    "ftp://example.com/dns-query", "file:///etc/passwd", "mailto:someone@example.com",
    "not a url", "data:text/plain,hi", "javascript:alert(1)", "//example.com/doh",
    "https://user:pw@example.com/", "https://user@example.com/",
    # A space in the host, percent-encoded or not: Node's URL parser refuses it, and
    # `http.client` used to raise InvalidURL out of `doh_test` — not an OSError, so it
    # escaped the handler and ended the Python session mid-stream.
    "http://exa mple.com/", "http://exa%20mple.com/",
    # A raw control character: Node's URL parser used to drop tab and newline and
    # percent-encode the rest, so it fetched a URL that Python refused as invalid.
    "http://127.0.0.1:1/\x00", "http://127.0.0.1:1/\x01", "http://127.0.0.1:1/\x7f",
    "http://exa\tmple.com/", "http://127.0.0.1:1\n/",
    # A port that is not a number, or is above 65535: Node refused these while Python
    # dialled them (a wrapped port, or a hostname carrying the extra colon).
    "http://127.0.0.1:99999/", "http://127.0.0.1:65536/", "http://127.0.0.1:1:2/",
    42, 1.5, True, None, [], {},
]

# Name resolution is stubbed in both runtimes from this table, so no query leaves the box.
DNS_TABLE = {
    "a.parity.test": {"v4": ["192.0.2.1"], "v6": []},
    "aaaa.parity.test": {"v4": [], "v6": ["2001:db8::1"]},
    "dual.parity.test": {"v4": ["192.0.2.9", "192.0.2.2"], "v6": ["2001:db8::9"]},
    "missing.parity.test": {"v4": [], "v6": []},
    "xn--mnchen-3ya.test": {"v4": ["198.51.100.7"], "v6": []},
    "xn--xample-9ua.test": {"v4": ["198.51.100.6"], "v6": []},
    "fass.test": {"v4": ["198.51.100.8"], "v6": []},
    "xn--fa-hia.test": {"v4": ["198.51.100.8"], "v6": []},
    "xn--4xa.test": {"v4": ["198.51.100.9"], "v6": []},
    "xn--3xa.test": {"v4": ["198.51.100.9"], "v6": []},
}
# Sent as written and converted by the server. Case and composition are normalised before
# the conversion, so these must all land on the ASCII names above.
UNICODE_HOSTS = ["münchen.test", "MÜNCHEN.test", "e\u0301xample.test", "münchen..test"]
# Structurally invalid ASCII names: the resolver is asked and rejects them, and both servers
# must report the shared message rather than the resolver's own wording (CPython raises
# UnicodeError here, c-ares answers EBADNAME).
INVALID_ASCII_HOSTS = ["a..b", "x" * 64 + ".test"]
# The two runtimes' IDNA standards cannot be reconciled with the standard library:
# CPython's idna codec is IDNA2003, Node's domainToASCII is UTS#46. These names encode
# differently; check_outcomes pins each server's exact result and compare() skips them,
# then asserts below that they really do still differ.
IDN_DIVERGENT = {
    "faß.test": ("fass.test", "xn--fa-hia.test"),
    "ς.test": ("xn--4xa.test", "xn--3xa.test"),
}

# DoH is served by the loopback fixture in main(); the port is filled in by main() too.
DOH_PORT_PLACEHOLDER = "DOH_PORT"
DOH_BASE = f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}"
DOH_PATHS = ["/ok", "/unicode", "/text", "/long-text", "/deep", "/empty", "/missing", "/error", "/redirect", "/over", "/nan", "/overflow"]
# Past the 100-level parse guard and past the depth `json.loads` recurses to on CPython
# 3.12 (2000 levels do not reach it), so without the guard the servers would answer
# differently (alert #8). Both must return the same raw text, truncated at 4096 characters.
DOH_DEEP_DEPTH = 20000
DOH_DEEP_BODY = "[" * DOH_DEEP_DEPTH + "]" * DOH_DEEP_DEPTH
DOH_DEEP_RAW = "[" * 4096
# JSON has no NaN, so `JSON.parse` refuses this body and the Python parser must too: both
# answer it as raw text, never as a bare `NaN` no JSON client can read. `1e999` overflows
# to infinity on both parses, and each writes it back as the `null` `JSON.stringify` gives.
DOH_NAN_BODY = '{"Status":0,"value":NaN}'
DOH_OVERFLOW_BODY = '{"Status":0,"value":1e999,"nested":[1e999]}'
# The same endpoint with no path at all. Node's URL parser adds the slash, so an echo of
# the parsed URL differs from the string that was sent; the echo is compared against it.
DOH_NO_PATH_ID = "doh:(no path)"
DOH_OVER_CAP = 65537
DOH_REDIRECTS = {"/redirect": "/ok"}
DOH_BODIES = {
    "/": (200, '{"Status":0,"note":"root"}'),
    "/ok": (200, '{"Status":0,"Answer":[{"name":"dual.parity.test.","type":1,"TTL":60,"data":"192.0.2.9"}]}'),
    "/unicode": (200, '{"Status":0,"note":"héllo 🙂"}'),
    "/text": (200, "parity fixture: not JSON"),
    "/long-text": (200, "x" * 5000),
    "/deep": (200, DOH_DEEP_BODY),
    "/empty": (200, ""),
    "/missing": (404, '{"Status":3}'),
    "/error": (503, '{"Status":2}'),
    "/over": (200, "x" * DOH_OVER_CAP),
    "/nan": (200, DOH_NAN_BODY),
    "/overflow": (200, DOH_OVERFLOW_BODY),
}
# A literal address never reaches the network: Python's getaddrinfo returns it and Node
# answers it before any lookup. Both report it in canonical form, so an uppercase IPv6
# literal is compared with its compressed lowercase spelling.
LITERAL_HOSTS = {
    "0.0.0.0": "0.0.0.0",
    "127.0.0.1": "127.0.0.1",
    "::1": "::1",
    "255.255.255.255": "255.255.255.255",
    "2001:DB8::1": "2001:db8::1",
}
DNS_VALUES = BAD_DOMAINS + list(DNS_TABLE) + ["münchen.test"] + list(LITERAL_HOSTS)
URL_VALUES = BAD_URLS + [DOH_BASE + path for path in DOH_PATHS]

# The last three are valid and reach the shim traceroute; the rest fail validation.
DESTINATIONS = [
    "", " ", "\t", "\n", "\u00a0", "-oops", " -oops ", "two words", "a\x00b",
    42, 1.5, True, None, [], {}, "127.0.0.1", "example.com", "2001:db8::1",
]

# The corpus's traceroute: succeeds for any destination, and fails with a message on
# stderr for the one below, so a completed trace and a failed one are both compared.
# `--` comes first (both servers pass it), so the destination is the last argument.
TRACE_SHIM = '''#!/bin/sh
for last in "$@"; do :; done
case "$last" in
  trace-fail.parity.test)
    echo "hop 1"
    echo "trace failed" >&2
    exit 1
    ;;
  *)
    echo "traceroute to $last, 1 hop"
    exit 0
    ;;
esac
'''

TRACE_REQUESTS = [
    {"jsonrpc": "2.0", "id": f"trace:{case}", "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": f"trace-{case}.parity.test"}}}
    for case in ("ok", "fail")
]

FORMATS = ["json", "csv", "JSON", "CSV", "", "xml", None, 42, True, [], {}]

RESULTS = [
    {}, {"a": 1}, {"note": "a, b"}, {"line": "a\r\nb"}, {"quote": 'a "b"'},
    {"accent": "héllo"}, {"emoji": "🙂"}, {"none": None}, {"empty": ""},
    {"nested": {"hosts": ["1.1.1.1", "8.8.8.8"]}}, {"count": 2},
    {"count": 2, "trailing": 1230.0, "half": 0.5, "tiny": 1e-7, "e16": 1e16,
     "e21": 1e21, "negzero": -0.0, "nested": {"a": 1.0, "list": [1.0, 2]}},
    {"b": 0, "10": 1, "2": 2, "nested": {"b": 0, "10": 1, "2": 2}},
    {"huge": 10 ** 400},
    [1, 2], "text", 42, None, True,
]

KNOWN_TOOLS = ["dns_check", "doh_test", "trace_route", "export_results"]
ODD_NAMES = ["", "nope", "tools/list", "dns_check ", 42, 1.5, None, True, [], {"name": "dns_check"}]
PROTOCOL_METHODS = [
    "initialize", "ping", "tools/list", "notifications/initialized",
    "does/not/exist", "Initialize", "",
]
# The version both servers speak, and the only one they echo. `initialize` must answer
# with it for every request below that is not this exact string.
PROTOCOL_VERSION = "2024-11-05"
PROTOCOL_VERSION_CASES = [
    ("supported", PROTOCOL_VERSION),
    ("newer", "2025-06-18"),
    ("older", "2024-10-07"),
    ("malformed", 42),
]
PROTOCOL_VERSION_REQUESTS = [
    {"jsonrpc": "2.0", "id": f"init:{case}", "method": "initialize", "params": {"protocolVersion": requested}}
    for case, requested in PROTOCOL_VERSION_CASES
]
PARAMS = [{}, None, [], "x", 42, {"cursor": "c"}, {"name": "dns_check", "arguments": {"domain": ""}}]
IDS = [1, "text-id", None, 1.5, -3, 10**12, {"a": 1}, [1, 2]]

# Fixed oddities every seed runs, so a change of seed never drops them.
EDGE_MESSAGES = [
    None, 42, 1.5, True, "text", [], {},
    {"jsonrpc": "2.0"},
    {"method": "ping"},
    {"jsonrpc": "1.0", "id": 1, "method": "ping"},
    {"jsonrpc": "2.0", "id": 1},
    {"jsonrpc": "2.0", "id": 1, "method": 42},
    {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": []},
    {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": None},
    {"jsonrpc": "2.0", "id": 1, "method": "ping", "params": 42},
    [{"jsonrpc": "2.0", "id": 1, "method": "ping"}],
    [{}],
    {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "dns_check"}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": 42}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "json", "results": {"accent": "héllo", "trailing": 1230.0, "tiny": 1e-7, "e16": 1e16, "e21": 1e21, "negzero": -0.0, "nested": {"a": 1.0}}}}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "csv", "results": {"accent": "héllo", "emoji": "🙂"}}}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "json", "results": None}}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": "export_results", "arguments": None}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": "a\x00b"}}},
    {"jsonrpc": "2.0", "id": "id", "method": "tools/call", "params": {"name": "dns_check", "arguments": {"domain": ""}}},
]

# Not JSON, or JSON that is not a request: both servers must answer each the same way.
MALFORMED_LINES = [
    "{not json", "{", "[]", "null", "123", '"text"', "true", "[{}]  ",
    # A request line carrying `NaN` is not JSON either: both answer a Parse error rather
    # than echo the float back as a literal no JSON client can read.
    '{"jsonrpc": "2.0", "id": NaN, "method": "ping"}',
]

# Every stub outcome, so no seed can skip one.
NETWORK_REQUESTS = [
    {"jsonrpc": "2.0", "id": f"dns:{host}", "method": "tools/call", "params": {"name": "dns_check", "arguments": {"domain": host}}}
    for host in list(DNS_TABLE) + UNICODE_HOSTS + INVALID_ASCII_HOSTS + list(IDN_DIVERGENT) + list(LITERAL_HOSTS)
] + [
    {"jsonrpc": "2.0", "id": f"doh:{path}", "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": DOH_BASE + path}}}
    for path in DOH_PATHS
] + [
    {"jsonrpc": "2.0", "id": DOH_NO_PATH_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": DOH_BASE}}}
]

# Answer name resolution from DNS_TABLE in both runtimes; an unknown host is an error,
# never a real lookup, so a typo in a pool cannot reach the network.
PYTHON_DNS_STUB = '''\
"""Answer `dns_check` for Tools/test_parity.py from its table; never resolve for real."""
import ipaddress
import socket

TABLE = %s
_original = socket.getaddrinfo


def getaddrinfo(host, port, *args, **kwargs):
    # CPython encodes a non-ASCII name to punycode before asking the resolver.
    # CPython IDNA-encodes every name, ASCII included, before asking the resolver, so a
    # label it rejects (empty, too long) raises UnicodeError here exactly as the real
    # getaddrinfo does; the server must turn that into a tool result.
    name = str(host).encode("idna").decode("ascii")
    entry = TABLE.get(name)
    if entry is None:
        try:
            ipaddress.ip_address(str(host))
        except ValueError:
            raise socket.gaierror("parity.test stub: unknown host " + name)
        return _original(host, port, *args, **kwargs)
    if not entry["v4"] and not entry["v6"]:
        raise socket.gaierror(name + " not found")
    answers = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 0)) for address in entry["v4"]]
    answers += [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", (address, 0, 0, 0)) for address in entry["v6"]]
    return answers


socket.getaddrinfo = getaddrinfo
''' % json.dumps(DNS_TABLE, indent=4)

NODE_DNS_STUB = """\
'use strict';
// Answer `dns_check` for Tools/test_parity.py from its table; never resolve for real.
const dns = require('node:dns');
const table = %s;

// The server asks `lookup`, the same getaddrinfo call the Python stub intercepts.
dns.promises.lookup = async (host, options) => {
  // getaddrinfo takes an ASCII name; the raw UTF-8 label is not one.
  if (/[^\x00-\x7F]/.test(host)) throw new Error(`${host} not found`);
  const entry = table[host];
  if (!entry) throw new Error(`parity.test stub: unknown host ${host}`);
  const answers = entry.v4.map((address) => ({ address, family: 4 }))
    .concat(entry.v6.map((address) => ({ address, family: 6 })));
  if (!answers.length) throw new Error(`${host} not found`);
  return options && options.all ? answers : answers[0];
};
""" % json.dumps(DNS_TABLE)


def load_conformance():
    """The conformance module, so both checks normalize and diff the same way."""
    path = Path(__file__).with_name("check-conformance.py")
    spec = importlib.util.spec_from_file_location("check_conformance", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_arguments(rng, name):
    """Arguments for one known tool: mostly valid shapes, sometimes a hostile one."""
    if name == "dns_check":
        arguments = {"domain": rng.choice(DNS_VALUES)} if rng.random() < 0.9 else {}
    elif name == "doh_test":
        arguments = {"url": rng.choice(URL_VALUES)} if rng.random() < 0.9 else {}
    elif name == "trace_route":
        arguments = {"destination": rng.choice(DESTINATIONS)} if rng.random() < 0.9 else {}
    else:
        arguments = {}
        if rng.random() < 0.8:
            arguments["format"] = rng.choice(FORMATS)
        if rng.random() < 0.8:
            arguments["results"] = rng.choice(RESULTS)
    if rng.random() < 0.2:
        arguments[rng.choice(["verbose", "timeout", "", "name"])] = rng.choice([1, None, "x", True])
    if rng.random() < 0.1:
        return rng.choice([None, [], "text", 42])
    return arguments


def tool_call(rng, request_id):
    if rng.random() < 0.72:
        name = rng.choice(KNOWN_TOOLS)
        arguments = build_arguments(rng, name)
    else:
        name = rng.choice(ODD_NAMES)
        arguments = rng.choice([{}, {"domain": ""}, None, [], "x", 42])
    params = {"name": name}
    if arguments is not None or rng.random() < 0.5:
        params["arguments"] = arguments
    return {"jsonrpc": "2.0", "id": request_id, "method": "tools/call", "params": params}


def protocol_request(rng):
    message = {"jsonrpc": "2.0", "id": rng.choice(IDS), "method": rng.choice(PROTOCOL_METHODS)}
    if rng.random() < 0.8:
        message["params"] = rng.choice(PARAMS)
    return message


def corpus(seed, count):
    """A fixed edge list followed by a seeded mix of tool calls, protocol calls and junk."""
    rng = random.Random(seed)
    messages = list(EDGE_MESSAGES) + list(NETWORK_REQUESTS) + list(TRACE_REQUESTS) + list(PROTOCOL_VERSION_REQUESTS)
    for index in range(count):
        roll = rng.random()
        if roll < 0.7:
            messages.append(tool_call(rng, 1000 + index))
        elif roll < 0.9:
            messages.append(protocol_request(rng))
        else:
            messages.append(rng.choice(EDGE_MESSAGES))
    return messages


class DohFixtureHandler(BaseHTTPRequestHandler):
    """Serve the DoH outcomes in DOH_BODIES, and one redirect, on loopback."""

    def do_GET(self):
        if self.path in DOH_REDIRECTS:
            self.send_response(302)
            self.send_header("Location", DOH_REDIRECTS[self.path])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if self.path not in DOH_BODIES:
            return self.send_error(404)
        status, text = DOH_BODIES[self.path]
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def start_fixture():
    server = ThreadingHTTPServer(("127.0.0.1", 0), DohFixtureHandler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def build_env(workdir, doh_port):
    """Stub name resolution and the tracer, keep the fixture off any proxy, and hide
    every other binary."""
    env = {**os.environ}
    env["PATH"] = str(workdir / "bin")
    env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
    # The DoH fixture is loopback, which the servers refuse by default: this names that
    # one origin, the documented test-only switch (docs/Modules.md).
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://127.0.0.1:{doh_port}"
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(workdir / "python"), env.get("PYTHONPATH"))))
    # Forward slashes: a quoted backslash path in NODE_OPTIONS loses its separators to
    # the option parser, so node would exit before reading a request (see build_env in
    # check-conformance.py).
    stub = (workdir / "node-dns-stub.cjs").as_posix()
    env["NODE_OPTIONS"] = " ".join(filter(None, (env.get("NODE_OPTIONS"), f'--require "{stub}"')))
    return env


def run_server(command, stdin, env):
    return subprocess.run(
        command,
        input=stdin,
        capture_output=True,
        encoding="utf-8",
        text=True,
        env=env,
        timeout=180,
    )


def check_outcomes(label, normalized):
    """The stubbed outcomes must be the documented ones, not merely equal."""
    results = {response["id"]: (response.get("result") or {}).get("structuredContent") for response in normalized if isinstance(response.get("id"), str)}
    problems = []

    def expect(key, fields):
        result = results.get(key) or {}
        actual = {field: result.get(field) for field in fields}
        if actual != fields:
            problems.append(f"{label}: {key} returned {actual}, expected {fields}")

    expect("dns:a.parity.test", {"status": "ok", "addresses": ["192.0.2.1"]})
    expect("dns:aaaa.parity.test", {"status": "ok", "addresses": ["2001:db8::1"]})
    expect("dns:dual.parity.test", {"status": "ok", "addresses": ["192.0.2.2", "192.0.2.9", "2001:db8::9"]})
    # The shared message, not the stub's (or a real resolver's) own wording.
    expect("dns:missing.parity.test", {"status": "error", "addresses": [], "error": "domain does not resolve"})
    for host, address in LITERAL_HOSTS.items():
        expect(f"dns:{host}", {"status": "ok", "addresses": [address]})
    expect("trace:ok", {"status": "ok", "returnCode": 0})
    expect("trace:fail", {"status": "error", "returnCode": 1})
    for key, expected_output in (("trace:ok", "traceroute to trace-ok.parity.test, 1 hop"), ("trace:fail", "hop 1")):
        output = (results.get(key) or {}).get("output")
        if output != expected_output:
            problems.append(f"{label}: {key} returned output {output!r}, expected {expected_output!r}")
    expect("dns:münchen.test", {"status": "ok", "domain": "xn--mnchen-3ya.test", "addresses": ["198.51.100.7"]})
    expect("dns:MÜNCHEN.test", {"status": "ok", "domain": "xn--mnchen-3ya.test", "addresses": ["198.51.100.7"]})
    expect("dns:e\u0301xample.test", {"status": "ok", "domain": "xn--xample-9ua.test", "addresses": ["198.51.100.6"]})
    expect("dns:münchen..test", {"status": "error", "domain": "münchen..test", "addresses": [], "error": "domain is not a valid hostname"})
    for host in INVALID_ASCII_HOSTS:
        expect(f"dns:{host}", {"status": "error", "domain": host, "addresses": [], "error": "domain is not a valid hostname"})
    for host, (python_name, node_name) in IDN_DIVERGENT.items():
        name = node_name if label == "server/index.js" else python_name
        addresses = DNS_TABLE[name]["v4"]
        expect(f"dns:{host}", {"status": "ok", "domain": name, "addresses": addresses})
    expect("doh:/ok", {"status": "ok", "statusCode": 200, "response": {"Status": 0, "Answer": [{"name": "dual.parity.test.", "type": 1, "TTL": 60, "data": "192.0.2.9"}]}})
    expect("doh:/unicode", {"status": "ok", "statusCode": 200, "response": {"Status": 0, "note": "héllo 🙂"}})
    expect("doh:/text", {"status": "ok", "statusCode": 200, "response": {"raw": "parity fixture: not JSON"}})
    expect("doh:/empty", {"status": "ok", "statusCode": 200, "response": {"raw": ""}})
    expect("doh:/missing", {"status": "error", "statusCode": 404, "response": {"Status": 3}})
    expect("doh:/error", {"status": "error", "statusCode": 503, "response": {"Status": 2}})
    expect("doh:/redirect", {"status": "error", "statusCode": 302})
    expect("doh:/deep", {"status": "ok", "statusCode": 200, "response": {"raw": DOH_DEEP_RAW}})
    expect("doh:/over", {"status": "error", "statusCode": 200, "error": "DoH response exceeded 64 KiB limit"})
    # `NaN` is read as raw text on both servers, and an overflow is read as `null`.
    expect("doh:/nan", {"status": "ok", "statusCode": 200, "response": {"raw": DOH_NAN_BODY}})
    expect("doh:/overflow", {"status": "ok", "statusCode": 200, "response": {"Status": 0, "value": None, "nested": [None]}})
    expect(DOH_NO_PATH_ID, {"status": "ok", "statusCode": 200})
    long_raw = (results.get("doh:/long-text") or {}).get("response", {}).get("raw")
    if long_raw != "x" * 4096:
        problems.append(f"{label}: doh:/long-text kept {len(long_raw) if isinstance(long_raw, str) else 'no'} raw characters, expected 4096")
    return problems


def check_url_echo(label, normalized, doh_port):
    """`doh_test` must echo the URL exactly as supplied, on both servers.

    Comparing the two servers with each other is not enough: both could normalise the
    same way. Each `url` is compared with the string the request carried instead.
    """
    base = DOH_BASE.replace(DOH_PORT_PLACEHOLDER, str(doh_port))
    supplied = {f"doh:{path}": base + path for path in DOH_PATHS}
    supplied[DOH_NO_PATH_ID] = base
    echoed = {
        response.get("id"): ((response.get("result") or {}).get("structuredContent") or {}).get("url")
        for response in normalized
        if isinstance(response.get("id"), str)
    }
    problems = []
    for key, expected in supplied.items():
        if echoed.get(key) != expected:
            problems.append(f"{label}: {key} echoed {echoed.get(key)!r}, expected the supplied {expected!r}")
    return problems


def check_address_lists(label, normalized):
    """Every `dns_check` answer must be de-duplicated and sorted, like Python's.

    Comparing the servers with each other would accept both returning resolver order,
    so each list is checked against a sorted copy of itself.
    """
    problems = []
    for response in normalized:
        structured = (response.get("result") or {}).get("structuredContent") or {}
        if structured.get("tool") != "dns_check":
            continue
        addresses = structured.get("addresses")
        if not isinstance(addresses, list) or not all(isinstance(address, str) for address in addresses):
            problems.append(f"{label}: {response.get('id')} returned addresses {addresses!r}, expected a list of strings")
        elif addresses != sorted(set(addresses)):
            problems.append(f"{label}: {response.get('id')} returned addresses {addresses!r}, expected them de-duplicated and sorted")
    return problems


def check_protocol_versions(label, normalized):
    """`initialize` echoes the supported version and falls back to it otherwise.

    With one supported version the echoed and the fallback answer are the same string,
    so the `supported` row cannot tell the two apart. The newer, older and malformed
    rows are the ones that fail if a server echoes a version it does not speak, or if a
    version is added to SUPPORTED_PROTOCOL_VERSIONS without updating this table.
    """
    answered = {
        response.get("id"): (response.get("result") or {}).get("protocolVersion")
        for response in normalized
        if isinstance(response.get("id"), str) and response["id"].startswith("init:")
    }
    problems = []
    for case, requested in PROTOCOL_VERSION_CASES:
        actual = answered.get(f"init:{case}")
        if actual != PROTOCOL_VERSION:
            problems.append(f"{label}: initialize with {requested!r} answered {actual!r}, expected {PROTOCOL_VERSION!r}")
    return problems


def compare(check, expected, actual, ignore=()):
    """Every response, in order, must match once volatile fields are normalized."""
    if len(expected) != len(actual):
        print(f"FAIL: server/index.py answered {len(expected)} responses, server/index.js answered {len(actual)}", file=sys.stderr)
        return False
    for index, (left, right) in enumerate(zip(expected, actual), start=1):
        if isinstance(left.get("id"), str) and left.get("id") in ignore:
            continue
        if left != right:
            print(f"FAIL: response {index} (id {left.get('id')}) differs\n{check.diff_text(left, right)}", file=sys.stderr)
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"corpus seed (default {DEFAULT_SEED})")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help=f"random requests after the edge list (default {DEFAULT_COUNT})")
    args = parser.parse_args()

    node = shutil.which("node")
    if node is None:
        sys.exit("node was not found on PATH, so the two servers cannot be compared")
    python_server = [sys.executable, str(REPO_ROOT / "server" / "index.py")]
    node_server = [node, str(REPO_ROOT / "server" / "index.js")]

    lines = [json.dumps(message) for message in corpus(args.seed, args.count)]
    check = load_conformance()
    fixture = start_fixture()

    try:
        with tempfile.TemporaryDirectory() as temporary:
            workdir = Path(temporary)
            (workdir / "bin").mkdir()
            traceroute = workdir / "bin" / "traceroute"
            traceroute.write_text(TRACE_SHIM, encoding="utf-8")
            traceroute.chmod(0o755)
            (workdir / "python").mkdir()
            (workdir / "python" / "sitecustomize.py").write_text(PYTHON_DNS_STUB, encoding="utf-8")
            (workdir / "node-dns-stub.cjs").write_text(NODE_DNS_STUB, encoding="utf-8")
            env = build_env(workdir, fixture.server_address[1])
            stdin = "\n".join(lines + MALFORMED_LINES) + "\n"
            stdin = stdin.replace(DOH_PORT_PLACEHOLDER, str(fixture.server_address[1]))
            python_responses = check.responses(run_server(python_server, stdin, env))
            node_responses = check.responses(run_server(node_server, stdin, env))
            expected = check.normalize(python_responses)
            actual = check.normalize(node_responses)
            problems = (
                check.timestamp_problems("server/index.py", python_responses)
                + check.timestamp_problems("server/index.js", node_responses)
                + check_url_echo("server/index.py", expected, fixture.server_address[1])
                + check_url_echo("server/index.js", actual, fixture.server_address[1])
                + check_address_lists("server/index.py", expected)
                + check_address_lists("server/index.js", actual)
                + check_outcomes("server/index.py", expected)
                + check_outcomes("server/index.js", actual)
                + check_protocol_versions("server/index.py", expected)
                + check_protocol_versions("server/index.js", actual)
            )
    finally:
        fixture.shutdown()
        fixture.server_close()

    divergent = {f"dns:{host}" for host in IDN_DIVERGENT}
    matched = compare(check, expected, actual, ignore=divergent)
    # A pinned difference that stops differing means a runtime changed; the case belongs
    # back in the strict comparison rather than sitting in the ignored list for ever.
    python_by_id = {r.get("id"): r for r in expected if isinstance(r.get("id"), str)}
    node_by_id = {r.get("id"): r for r in actual if isinstance(r.get("id"), str)}
    for key in sorted(divergent):
        if python_by_id.get(key) == node_by_id.get(key):
            problems.append(f"{key} no longer differs between the servers; remove it from IDN_DIVERGENT")
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if not matched or problems:
        sys.exit(f"1 differential mismatch (seed {args.seed}, {len(lines) + len(MALFORMED_LINES)} requests)")
    print(f"ok {len(expected)} responses match (seed {args.seed}, {len(lines) + len(MALFORMED_LINES)} requests)")


if __name__ == "__main__":
    main()
