#!/usr/bin/env python3
"""Conformance check: the Python and Node servers must answer identically.

Both entry points in server/ implement the same MCP stdio surface, and they had
drifted: one accepted arguments its own input schema forbade, exported CSV in a
different dialect, described tools differently, and rejected URLs with another
message. This script feeds the same requests to both servers and fails on any
difference except the instant inside a timestamp (its shape is asserted and compared;
the value cannot match because the servers run at different moments) and the text copy
of a tool result, which the runtimes serialize with different whitespace; its payload
is compared instead.

No request reaches the internet. Everything except `health_score` and the `doh_test`
cases is answered without any network access at all: the arguments are
rejected before a lookup, or PATH is emptied so trace_route reports that no
traceroute tool exists. The `doh_test` cases talk only to the loopback fixture this
script starts for itself (see below). `health_score` probes 1.1.1.1:443, so the check
replaces that connect() in both runtimes (a sitecustomize stub for Python, a
--require stub for Node) and asks twice. The stubs answer the first probe as
reachable and the second as blocked, so the documented mapping is asserted in both
directions - 95/healthy then 64/degraded - instead of accepting whichever way a
real network happened to go. Each stub names the outcome it handed back on stderr,
and the check counts those markers, so a changed probe target fails instead of
silently falling back to the network.
`--live-trace DEST` adds one real trace and asserts it succeeds on both servers,
which is how the Windows job exercises the tracert path and the macOS `trace` job the
traceroute macOS ships.

The DoH cases are served by a loopback HTTP fixture listening on 127.0.0.1:0: it
returns JSON bodies of exactly 64 KiB and one byte more,
a body nested 20,000 levels deep, and a
302, so the shared body cap, the shared parse depth and the refused redirect are asserted
without contacting a DoH provider. `CNDT_DOH_TEST_ORIGIN` names that fixture's origin, so
the session also proves a second private target is still refused with the switch set.
Every range in the expected set is probed with one literal from it, and each server's
declared list is compared with that set, so neither a one-sided nor a both-sided change
can pass unnoticed.
The rebinding case answers a blocked loopback address to Python's single lookup and a
public answer then a blocked loopback to Node's two lookups, so both refuse before a
request is written. A separate Python case answers one checked address list holding a
blocked private address and the fixture's loopback address, then records every blocked
connect attempt, so Python must dial only the checked loopback answer and open no TCP
connection to the blocked one. A second fixture completes the TCP
connect and then dribbles TLS handshake records without finishing one, so a handshake that
never completes — the one stage no dripped header or body reaches — is asserted to come
back as the shared deadline message on both servers. A third fixture answers with the
first bytes of a body and then resets the connection, so a body the peer cuts with a TCP
reset — rather than ending short of a clean end of stream — is asserted to come back as the
shared incomplete-body message on both servers. A fourth serves the same cut over TLS,
so the shared answer is asserted after a real handshake as well as on a plaintext
connection: the fixture certificate is one each server is told to trust for that session
alone, so no certificate check is disabled. The DoH fixture the main session
fetches listens on an ephemeral port, which `check_doh_any_port` turns into the pin on the
any-port policy `docs/Modules.md` records: a server that restricted ports to 80 and 443
could not answer it.
"""

import argparse
import difflib
import ipaddress
import json
import os
import re
import shutil
import socket
import socketserver
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_SERVER = [sys.executable, str(REPO_ROOT / "server" / "index.py")]
NODE = shutil.which("node")
NODE_SERVER = [NODE, str(REPO_ROOT / "server" / "index.js")] if NODE else None

# Sizes served by the loopback DoH fixture: exactly the cap, and one byte over it.
DOH_CAP = 65536
DOH_BODIES = (DOH_CAP, DOH_CAP + 1)
DOH_PORT_PLACEHOLDER = "DOH_PORT"
DOH_AT_CAP_ID = 26
DOH_OVER_CAP_ID = 27
HOSTS_NAME_ID = 28
EXPECTED_DOH_OVER_CAP = {"status": "error", "statusCode": 200, "error": "DoH response exceeded 64 KiB limit"}
# A 200 whose body stops before it is complete. Python's `read1` sees a short
# Content-Length body without raising while Node's stream reports `aborted`, so the two used
# to disagree on whether the request succeeded. Both must answer the shared incomplete-body
# error, whether the body is framed by a Content-Length or by chunks.
DOH_TRUNCATED_ID = 47
DOH_CHUNKED_TRUNCATED_ID = 48
EXPECTED_DOH_TRUNCATED = {"status": "error", "error": "DoH response ended before its body was complete"}
# The same cut made by a TCP reset instead of a clean end of stream. Python's body read
# raises the platform's own `ConnectionResetError` for it, which used to reach the caller
# as the tool's error while Node answered the shared incomplete-body message, so the two
# servers disagreed on the answer to the same cut. The fixture writes part of a
# `Content-Length` body, and part of a chunked one, then resets the connection.
DOH_RESET_ID = 49
DOH_CHUNKED_RESET_ID = 50
DOH_RESET_PING_ID = 51
# The reset fixture waits this long after the first bytes before it resets, so the reader
# has taken the headers: a reset discards what the peer has not read yet, and Windows then
# reports the lost headers instead of a body cut short (see ResetFixtureHandler).
RESET_SETTLE_SECONDS = 0.5
# The pause can still be lost on a loaded machine: the reset throws away whatever the peer
# has not read, so the headers can go with the cut and the attempt sees a refused
# connection instead of a short body. That is the fixture losing its race, not the servers
# disagreeing, so the check repeats the attempt and asserts the shared message unchanged;
# only a cut that survives every attempt fails.
RESET_ATTEMPTS = 3
# The same cut over TLS. An https body is read through the TLS layer, where a reset can
# surface as a different exception than it does on a plaintext connection, so the shared
# answer is pinned there too. The fixture completes a real handshake
# with the certificate below
# and cuts the body inside it. The certificate is a loopback test certificate (`CN` and
# SAN `IP:127.0.0.1`, valid to 2126); each server is told to trust it for this session
# alone, through `SSL_CERT_FILE` and `NODE_EXTRA_CA_CERTS`, so no check is turned off.
DOH_TLS_RESET_ID = 52
DOH_TLS_RESET_PING_ID = 53
TLS_RESET_CERT = Path(__file__).resolve().with_name("doh-tls-reset-cert.pem")
TLS_RESET_KEY = Path(__file__).resolve().with_name("doh-tls-reset-key.pem")
# The CSV cases with numbers and a lone surrogate in them: `compare()` proves both
# servers' text is identical, and `check_csv_numbers` pins the direction a shared
# mistake would hide. The ids are labels, not an order: `compare()` pairs the servers
# by position in REQUESTS, and every check above selects its result by id.
CSV_NUMBERS_ID = 25
CSV_SURROGATE_ID = 29
CSV_FORMULA_ID = 30
# What `check_csv_formula` requires: an apostrophe before the formula trigger, then the
# usual quoting. Written down rather than only compared, since both servers shared the
# vulnerable text before the guard and would share an omission again.
CSV_FORMULA_EXPECTED = {
    # The guarded key: a caller's key becomes a cell too.
    "'=cmd": "v",
    "equals": "'=1+1",
    "plus": "'+1",
    "minus": "'-1",
    "at": "'@SUM(A1)",
    # Tab is a trigger too, and quoting does not touch it, so it stays a bare text cell.
    "tab": "'\t=1+1",
    "safe": "a=b",
    "quoted": "\"'=a, b\"",
}
# A guarded carriage return is quoted as well, so it sits inside one CSV line and
# `splitlines()` cannot be used to read it back: the whole quoted cell is asserted.
CSV_FORMULA_GUARDED_CR = "\"'\r=1+1\""
DOH_REDIRECT_ID = 31
DOH_UPGRADE_ID = 45
DOH_IDENTITY_ID = 46
DOH_REDIRECT_TARGET = "/redirect-target"
# The fixture records requests to the redirect target. The 302 has a payload of its own
# that would replace the expected empty raw body if read.
EXPECTED_DOH_REDIRECT = {"status": "error", "statusCode": 302, "response": {"raw": ""}}
DOH_BLOCKED_MESSAGE = "url must not target a loopback, private or link-local address"
DOH_VALID_URL_MESSAGE = "url must be a valid HTTP(S) URL"
DOH_NO_ANSWER = "domain does not resolve"
# A body nested this deep is past both servers' parse depth, so it is answered as raw
# text: Python's parse used to raise RecursionError, which the handler surfaced as a
# JSON-RPC error, while Node parsed it into a nested value. The ping
# after it proves the session still answers, and the scope case targets another private
# address in the same session, which names only the fixture origin.
DOH_DEEP_ID = 32
DOH_DEEP_PING_ID = 33
DOH_SCOPE_ID = 34
# 20000 brackets a side is 40 KB, inside the 64 KiB cap, and past the depth Python's
# parser can recurse on this platform (2000 does not overflow it; 20000 does, while V8
# parses 100000 without complaint). This is the depth at which the two servers disagreed:
# Python raised out of the handler and Node answered a nested value. The answer is the
# shared raw text, which is the first 4096 characters of the body — all opening brackets.
DOH_DEEP_DEPTH = 20000
EXPECTED_DOH_DEEP_RAW = "[" * 4096
DOH_SCOPE_URL = "http://10.0.0.1/dns-query"
# A status line and headers that never arrive, then a ping: only a deadline covering them
# can end the request, and the session must still answer after it.
DOH_STALL_ID = 35
DOH_STALL_PING_ID = 36
DOH_TIMEOUT_MESSAGE = "DoH request exceeded 5 seconds"
# A name that rebinds: the lookup made before the request is answered with a public
# address, so nothing refuses the name, and the lookup the transport makes when it connects
# is answered with the fixture's loopback address. Only a server that judges the address it
# actually connected to refuses it, and the fixture records every request, so a server that
# wrote the request to the refused address fails here.
REBIND_HOST = "rebind.conformance.test"
REBIND_PREFLIGHT_MARKER = "conformance-rebind: preflight"
REBIND_MARKER = "conformance-rebind: connect"
REBIND_ID = 37
REBIND_PING_ID = 38
# A literal-IP target must be dialed as written: the stubs answer `127.0.0.1` itself with a
# TEST-NET address, so a server that sends the literal to the resolver never reaches the
# fixture. Node's `net` skips the lookup for an IP literal, and Python dials one directly.
LITERAL_HOST = "127.0.0.1"
LITERAL_MARKER = "conformance-literal: resolved"
LITERAL_ID = 39
LITERAL_PING_ID = 40
# A dual-stack name: its first answer cannot be dialed (nothing listens on `::1`), so only
# a server whose transport tries the next answer reaches the fixture. The lookup made
# before the request is answered with a public address, so the name is dialed.
FALLBACK_HOST = "fallback.conformance.test"
FALLBACK_PREFLIGHT_MARKER = "conformance-fallback: preflight"
FALLBACK_MARKER = "conformance-fallback: connect"
FALLBACK_ID = 41
FALLBACK_PING_ID = 42
# The fixture switch names one origin, and every fixture in the tree listens on loopback.
# This case points the switch at a private literal in the benchmarking range, to prove it
# excuses only a loopback peer: a server that excused this origin would dial it and answer
# a network failure instead of the blocked message.
FIXTURE_SCOPE_HOST = "198.18.0.1"
FIXTURE_SCOPE_ID = 54
FIXTURE_SCOPE_PING_ID = 55
# The fixture switch also excuses IPv4-mapped loopback. The URL parser writes
# `::ffff:127.0.0.1` as `::ffff:7f00:1`, so a loopback check that only names `::1` refuses
# the fixture in Node while Python admits it.
MAPPED_FIXTURE_HOST = "::ffff:127.0.0.1"
MAPPED_FIXTURE_ID = 58
MAPPED_FIXTURE_PING_ID = 59
# A name whose one lookup returns a blocked benchmarking address and the fixture's
# loopback address. The fixture origin names this host and port, so the loopback answer
# is allowed and the benchmarking one is not. Python must dial only the checked loopback
# answer from that lookup; a second lookup or a connection to the blocked answer is
# recorded by the stub and fails here.
CHECKED_HOST = "checked.conformance.test"
CHECKED_BLOCKED_HOST = "198.18.0.1"
CHECKED_PREFLIGHT_MARKER = "conformance-checked: preflight"
CHECKED_RELOOKUP_MARKER = "conformance-checked: relookup"
CHECKED_BLOCKED_CONNECT_MARKER = "conformance-checked: blocked connect"
CHECKED_ID = 60
CHECKED_PING_ID = 61
# TCP connects and the TLS handshake starts, but the peer dribbles handshake records and
# never finishes one: the socket is up, the status line is never reached, and only a
# deadline covering the handshake ends the request. The ping after it proves the session
# is not held by it, and the fixture records the accepted connection, so a server that
# skipped the handshake fails here rather than passing on a connect error.
TLS_DRIP_ID = 43
TLS_DRIP_PING_ID = 44
# Neither case may hold a session past the five second deadline; this leaves room for the
# process to start and stop around it.
DOH_BOUNDED_SECONDS = 8
# Targets a second session, run without the fixture switch, must refuse before connecting.
BLOCKED_DOH_TARGETS = (
    f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/doh/1",
    "http://169.254.169.254/latest/meta-data/",
    "http://[64:ff9b::a00:1]/dns-query",
    "http://localhost/dns-query",
)
# A trailing-dot name's failure message is the platform's answer, so either of these is
# accepted for it. An answer that is neither still fails, so a server that answered nothing
# at all cannot pass by matching the other's silence.
PLATFORM_DOH_MESSAGES = (DOH_BLOCKED_MESSAGE, DOH_NO_ANSWER)
# Spellings of private addresses the two URL parsers read differently unless both are held
# to one answer. Each is (url, the message both servers must fail with), except the
# trailing-dot name, which accepts either platform outcome (see its entry). The numeric
# forms name 127.0.0.1: WHATWG parses them as IPv4 and Python does the same arithmetic, so
# both must judge the address rather than send the spelling to the resolver. Backslashes
# and IPv6 zone ids are not read the same way by both parsers, so both refuse them as
# invalid rather than guessing at an address.
HOSTILE_DOH_URLS = (
    (f"http://2130706433:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://017700000001:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://0177.0.0.1:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://0x7f000001:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://0x7f.0.0.1:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://127.0x.0.1:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://127.1:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://127.0.0.01:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://127.0.0.1.:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://%31%32%37.0.0.1:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://127.0.0.1%2e:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://[::ffff:127.0.0.1]:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://[0:0:0:0:0:0:0:1]:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    (f"http://LOCALHOST:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_BLOCKED_MESSAGE),
    # Whether a trailing dot still resolves is the platform's answer: macOS, where this
    # check also runs, answers `localhost.` from its own resolver, and Linux usually does
    # not. So either refusal is accepted, but one of them must be present: a server that
    # answered nothing at all fails here, and a server that read the name differently from
    # the other still fails the agreement check below.
    (f"http://localhost.:{DOH_PORT_PLACEHOLDER}/dns-query", PLATFORM_DOH_MESSAGES),
    (f"http://127.0.0.1\\:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_VALID_URL_MESSAGE),
    (f"http://127.0.0.1\\foo:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_VALID_URL_MESSAGE),
    (f"http://[::1%25lo]:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_VALID_URL_MESSAGE),
    (f"http://[fe80::1%25lo]:{DOH_PORT_PLACEHOLDER}/dns-query", DOH_VALID_URL_MESSAGE),
)
# The ranges both servers must refuse, written down here so a range cannot disappear from
# both lists unnoticed: the probes come from this set, and each server's list is compared
# with it. Keep it in step with a deliberate change to both servers.
EXPECTED_DOH_RANGES = (
    "0.0.0.0/8",
    "10.0.0.0/8",
    "100.64.0.0/10",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "172.16.0.0/12",
    "192.0.0.0/24",
    "192.168.0.0/16",
    "198.18.0.0/15",
    "224.0.0.0/4",
    "240.0.0.0/4",
    "::/128",
    "::1/128",
    "::ffff:0:0/96",
    "64:ff9b::/96",
    "64:ff9b:1::/48",
    "2001:db8::/32",
    "2002::/16",
    "fc00::/7",
    "fe80::/10",
    "ff00::/8",
)
# A numeric spelling of a public address: 134744072 is 8.8.8.8. The corpus above is every
# private spelling, so a numeric parser that refused each of them — or answered no address
# at all — would pass it while breaking every numeric URL a caller can legitimately use.
# This is the spelling that must still canonicalise and stay eligible.
PUBLIC_NUMERIC_HOST = "134744072"
PUBLIC_NUMERIC_ADDRESS = "8.8.8.8"
# Each server's own parser is read directly, not through a request: this URL is public, so
# requesting it would leave the loopback fixture the whole check otherwise stays inside.
PYTHON_NUMERIC_PROBE = '''\
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("cndt_server", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
host = module.numeric_doh_host(sys.argv[2])
print(json.dumps({"host": host, "blocked": None if host is None else module.blocked_doh_address(host)}))
'''
NODE_NUMERIC_PROBE = "process.stdout.write(new URL('http://{}/').hostname)"


def source_block(path, start, end):
    """The text between two markers, or a finding when a server's declaration moved."""
    source = (REPO_ROOT / path).read_text(encoding="utf-8")
    _, marker, rest = source.partition(start)
    block, separator, _ = rest.partition(end)
    if not marker or not separator:
        fail(f"{path} no longer declares its blocked ranges between {start!r} and {end!r}")
        return ""
    return block


def declared_doh_ranges():
    """The blocked ranges each server declares, as canonical networks."""
    python_block = source_block("server/index.py", "BLOCKED_DOH_NETWORKS = tuple(", "\n)")
    node_block = source_block("server/index.js", "const BLOCKED_DOH_RANGES = [", "\n];")
    python = {
        str(ipaddress.ip_network(cidr))
        for cidr in re.findall(r'"([^"]+/[0-9]+)"', python_block)
    }
    node = {
        str(ipaddress.ip_network(f"{address}/{prefix}"))
        for address, prefix in re.findall(r"\['([^']+)', (\d+),", node_block)
    }
    return python, node


def blocked_doh_targets():
    """Every URL both servers must refuse: one per expected range, then the named cases."""
    targets = []
    for cidr in EXPECTED_DOH_RANGES:
        network = ipaddress.ip_network(cidr)
        address = network.network_address if network.num_addresses == 1 else network.network_address + 1
        host = f"[{address}]" if network.version == 6 else str(address)
        targets.append(f"http://{host}/dns-query")
    return targets + list(BLOCKED_DOH_TARGETS)


def doh_list_findings(python, node):
    """One finding per server whose declared ranges differ from the expected set."""
    expected = {str(ipaddress.ip_network(cidr)) for cidr in EXPECTED_DOH_RANGES}
    findings = []
    for label, declared in (("server/index.py", python), ("server/index.js", node)):
        if declared != expected:
            findings.append(
                f"{label} declares blocked DoH ranges that differ from the expected set: "
                f"missing {sorted(expected - declared)}, unexpected {sorted(declared - expected)}"
            )
    return findings


def check_doh_lists():
    """Each server must declare exactly the expected ranges, or the lists have drifted."""
    for finding in doh_list_findings(*declared_doh_ranges()):
        fail(finding)


def check_public_numeric_spelling():
    """A numeric spelling of a public address must still be read as that address.

    A parser taught only to refuse would pass the hostile corpus, so the other direction is
    asserted: each server's parser reads `134744072` as `8.8.8.8`, Python's does not judge
    it blocked, and both agree on the canonical form.
    """
    completed = run([sys.executable, "-c", PYTHON_NUMERIC_PROBE, str(REPO_ROOT / "server" / "index.py"), PUBLIC_NUMERIC_HOST], dict(os.environ), None)
    try:
        answer = json.loads(completed.stdout)
    except json.JSONDecodeError:
        answer = None
        fail(f"server/index.py: numeric_doh_host could not be run on {PUBLIC_NUMERIC_HOST} (exit {completed.returncode}): {(completed.stderr or completed.stdout).strip()[:300]}")
    if answer is not None:
        if answer.get("host") != PUBLIC_NUMERIC_ADDRESS:
            fail(f"server/index.py: numeric_doh_host({PUBLIC_NUMERIC_HOST!r}) answered {answer.get('host')!r}, expected {PUBLIC_NUMERIC_ADDRESS!r}, so a public numeric URL would not reach its address")
        elif answer.get("blocked"):
            fail(f"server/index.py: {PUBLIC_NUMERIC_ADDRESS} spelled {PUBLIC_NUMERIC_HOST} is judged blocked, so a public numeric URL would be refused")
    if NODE_SERVER is None:
        return
    completed = run([NODE, "-e", NODE_NUMERIC_PROBE.format(PUBLIC_NUMERIC_HOST)], dict(os.environ), None)
    host = completed.stdout.strip()
    if host != PUBLIC_NUMERIC_ADDRESS:
        fail(f"server/index.js: new URL('http://{PUBLIC_NUMERIC_HOST}/') answered hostname {host!r} (exit {completed.returncode}), expected {PUBLIC_NUMERIC_ADDRESS!r}: the servers no longer read this spelling alike")

# Both servers stamp results the same way: UTC, milliseconds, `Z`. The value differs on
# every call and between the servers; the shape must not, so it is compared.
TIMESTAMP_FORMAT = re.compile(r"\A\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z\Z")
TIMESTAMP_PLACEHOLDER = "<timestamp>"

# A payload nested past the shared export cap (100 levels) and one exactly at it. Nested
# by a loop so the depth is counted, not typed out. Without the cap Python's recursive
# writer raised where Node's answered; with it both must refuse alike and still export
# the deepest payload that fits.
EXPORT_DEEP_ID = 56
EXPORT_EDGE_ID = 57
EXPORT_DEPTH = 100
EXPORT_DEEP_MESSAGE = f"results is nested deeper than {EXPORT_DEPTH} levels"


def nested_payload(depth):
    """`{"a": {"a": ...}}` nested exactly `depth` levels, the way an exported result can be."""
    value = {}
    for _ in range(depth - 1):
        value = {"a": value}
    return value


EXPORT_EDGE_CONTENT = json.dumps(nested_payload(EXPORT_DEPTH), indent=2)

REQUESTS = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    {"jsonrpc": "2.0", "id": 3, "method": "ping", "params": {}},
    {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "json", "results": {"ok": True, "count": 2, "nested": {"hosts": ["1.1.1.1", "8.8.8.8"]}}}}},
    {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "csv", "results": {"ok": True, "count": 2, "nested": {"hosts": ["1.1.1.1", "8.8.8.8"]}, "note": "a, b"}}}},
    {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "xml", "results": {}}}},
    {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "json", "results": [1, 2]}}},
    {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "dns_check", "arguments": {"domain": ""}}},
    {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "dns_check", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "dns_check", "arguments": {"domain": "example.com", "verbose": True}}},
    {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": ":"}}},
    {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": "http://"}}},
    {"jsonrpc": "2.0", "id": 13, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": "ftp://example.com/dns-query"}}},
    {"jsonrpc": "2.0", "id": 14, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": 42}}},
    {"jsonrpc": "2.0", "id": 15, "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": "-oops"}}},
    {"jsonrpc": "2.0", "id": 16, "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": "two words"}}},
    {"jsonrpc": "2.0", "id": 17, "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": 42}}},
    # Empty PATH: both servers must report the same "no traceroute tool" result.
    {"jsonrpc": "2.0", "id": 18, "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": "127.0.0.1"}}},
    {"jsonrpc": "2.0", "id": 19, "method": "tools/call", "params": {"name": "nope", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 20, "method": "tools/call", "params": {"name": "export_results", "arguments": "not an object"}},
    {"jsonrpc": "2.0", "id": 21, "method": "does/not/exist", "params": {}},
    {"jsonrpc": "2.0", "id": 22, "method": "ping", "params": None},
    # The only network calls, stubbed: the first probe succeeds, the second fails,
    # so both documented score/status pairs are asserted.
    {"jsonrpc": "2.0", "id": 23, "method": "tools/call", "params": {"name": "health_score", "arguments": {}}},
    {"jsonrpc": "2.0", "id": 24, "method": "tools/call", "params": {"name": "health_score", "arguments": {}}},
    # Carriage returns must be quoted like every other CSV special, or the row
    # splits when the export is read back.
    {"jsonrpc": "2.0", "id": CSV_NUMBERS_ID, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "csv", "results": {"note": "a\rb", "crlf": "a\r\nb", "comma": "a, b", "quote": "a \"b\"", "count": 2, "trailing": 1230.0, "half": 0.5, "tenth": 0.1, "tiny": 1e-7, "e16": 1e16, "e21": 1e21, "negzero": -0.0, "nested": {"a": 1.0}}}}},
    # A lone surrogate reaches a CSV cell through a nested value: at the top level both
    # servers copy a string verbatim, while a nested one goes through each runtime's JSON
    # writer, where Python needs `JSON.stringify`'s escape to match.
    {"jsonrpc": "2.0", "id": CSV_SURROGATE_ID, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "csv", "results": {"surrogate": {"lone": "\ud800"}}}}},
    # An exported cell a spreadsheet would evaluate as a formula is prefixed with an
    # apostrophe (CWE-1236), whether it is a key or a value and whichever trigger starts
    # it, while a string that only holds one further in is untouched and the row is still
    # quoted for its comma. `check_csv_formula` asserts every one of them.
    {"jsonrpc": "2.0", "id": CSV_FORMULA_ID, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "csv", "results": {"=cmd": "v", "equals": "=1+1", "plus": "+1", "minus": "-1", "at": "@SUM(A1)", "tab": "\t=1+1", "cr": "\r=1+1", "safe": "a=b", "quoted": "=a, b"}}}},
    # An exported payload past the 100-level cap is refused with the shared message, while
    # one exactly at it still exports, identically on both servers (`check_export_depth`).
    {"jsonrpc": "2.0", "id": EXPORT_DEEP_ID, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "json", "results": nested_payload(EXPORT_DEPTH + 1)}}},
    {"jsonrpc": "2.0", "id": EXPORT_EDGE_ID, "method": "tools/call", "params": {"name": "export_results", "arguments": {"format": "json", "results": nested_payload(EXPORT_DEPTH)}}},
    # Served by the loopback fixture in main(); the port is filled in by payload().
    {"jsonrpc": "2.0", "id": 26, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/doh/{DOH_CAP}"}}},
    {"jsonrpc": "2.0", "id": 27, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/doh/{DOH_CAP + 1}"}}},
    # Answered from the hosts file by the system resolver, not by DNS: the one lookup both
    # servers must make through getaddrinfo. `check_hosts_name` asserts the answer below.
    {"jsonrpc": "2.0", "id": HOSTS_NAME_ID, "method": "tools/call", "params": {"name": "dns_check", "arguments": {"domain": "localhost"}}},
    {"jsonrpc": "2.0", "id": DOH_UPGRADE_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/upgrade"}}},
    # A body that promises 100 bytes and sends 10: a cut response, not a short success.
    {"jsonrpc": "2.0", "id": DOH_TRUNCATED_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/truncated"}}},
    # The same cut on a chunked body: one chunk, then the stream ends without its last one.
    {"jsonrpc": "2.0", "id": DOH_CHUNKED_TRUNCATED_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/truncated-chunked"}}},
    {"jsonrpc": "2.0", "id": DOH_IDENTITY_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/identity"}}},
    # The fixture records hits to the 302's target.
    {"jsonrpc": "2.0", "id": DOH_REDIRECT_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/redirect"}}},
    # A body nested past the shared parse depth, then a ping: the raw text must come back
    # and the session must still answer (alert #8).
    {"jsonrpc": "2.0", "id": DOH_DEEP_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{DOH_PORT_PLACEHOLDER}/deep"}}},
    {"jsonrpc": "2.0", "id": DOH_DEEP_PING_ID, "method": "ping", "params": {}},
    # Another private target while this session names the fixture origin: the switch must
    # open that one origin, not the address check.
    {"jsonrpc": "2.0", "id": DOH_SCOPE_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": DOH_SCOPE_URL}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
]
MALFORMED_LINE = "{not json"
# The stubs answer the probes in this order, so the results are asserted exactly.
HEALTH_SCORE_EXPECTED = (
    {"reachable": True, "score": 95, "status": "healthy"},
    {"reachable": False, "score": 64, "status": "degraded"},
)
# Printed to stderr by both stubs; the count proves the probe really was stubbed.
PROBE_MARKER = "conformance-probe:"
LIVE_TRACE_REQUESTS = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
]

# Prepended to PYTHONPATH; `site` imports it before the server does anything.
PYTHON_PROBE_STUB = '''\
"""Stub the health_score probe for Tools/check-conformance.py."""

import socket
import sys

_calls = 0
_original = socket.create_connection


def create_connection(address, *args, **kwargs):
    global _calls
    if tuple(address[:2]) != ("1.1.1.1", 443):
        return _original(address, *args, **kwargs)
    _calls += 1
    print("conformance-probe: " + ("reachable" if _calls == 1 else "blocked"), file=sys.stderr)
    if _calls == 1:
        return socket.socketpair()[0]
    raise OSError("conformance check: probe blocked")


socket.create_connection = create_connection
'''

# Loaded with `node --require`; patches the connect the server makes.
NODE_PROBE_STUB = """\
'use strict';
// Stub the health_score probe for Tools/check-conformance.py.
const net = require('node:net');
const { EventEmitter } = require('node:events');

let calls = 0;
const original = net.createConnection;

net.createConnection = function createConnection(options, ...rest) {
  if (!options || options.host !== '1.1.1.1' || options.port !== 443) {
    return original.apply(net, [options, ...rest]);
  }
  calls += 1;
  const reachable = calls === 1;
  process.stderr.write(`conformance-probe: ${reachable ? 'reachable' : 'blocked'}\\n`);
  const socket = new EventEmitter();
  socket.destroy = () => {};
  process.nextTick(() => {
    if (reachable) socket.emit('connect');
    else socket.emit('error', new Error('conformance check: probe blocked'));
  });
  return socket;
};
"""

# Prepended to PYTHONPATH for the peer-check sessions. Each name answers twice: the first
# lookup is the one the server makes before the request, the second is the transport's own
# when it connects, which is how a rebinding name is spelled.
PEER_PYTHON_STUB = '''\
"""Answer the DoH address names for Tools/check-conformance.py."""

import socket
import sys

_original = socket.getaddrinfo
_original_connect = socket.socket.connect
_rebind_calls = 0
_fallback_calls = 0
_checked_calls = 0


def answer(address, port, family=socket.AF_INET):
    return [(family, socket.SOCK_STREAM, 6, "", (address, port, 0, 0) if family == socket.AF_INET6 else (address, port))]


def getaddrinfo(host, port, *args, **kwargs):
    global _rebind_calls, _fallback_calls, _checked_calls
    if str(host) == "127.0.0.1":
        # A literal must never reach the resolver: this answer would send it elsewhere.
        print("conformance-literal: resolved", file=sys.stderr)
        return answer("192.0.2.9", port)
    if str(host) == "rebind.conformance.test":
        _rebind_calls += 1
        if _rebind_calls == 1:
            print("conformance-rebind: preflight", file=sys.stderr)
            return answer("127.0.0.1", port)
        print("conformance-rebind: connect", file=sys.stderr)
        return answer("127.0.0.1", port)
    if str(host) == "fallback.conformance.test":
        _fallback_calls += 1
        if _fallback_calls == 1:
            print("conformance-fallback: preflight", file=sys.stderr)
        else:
            print("conformance-fallback: connect", file=sys.stderr)
        # Two answers in resolver order: nothing listens on ::1, so only a connection
        # that tries the next checked answer reaches the fixture.
        return answer("::1", port, socket.AF_INET6) + answer("127.0.0.1", port)
    if str(host) == "checked.conformance.test":
        _checked_calls += 1
        if _checked_calls == 1:
            print("conformance-checked: preflight", file=sys.stderr)
            return answer("198.18.0.1", port) + answer("127.0.0.1", port)
        print("conformance-checked: relookup", file=sys.stderr)
        return answer("198.18.0.1", port)
    return _original(host, port, *args, **kwargs)


def connect(sock, address):
    host = address[0] if isinstance(address, tuple) else str(address)
    if host == "198.18.0.1":
        print("conformance-checked: blocked connect", file=sys.stderr)
        raise OSError("conformance check: blocked peer connect")
    return _original_connect(sock, address)


socket.getaddrinfo = getaddrinfo
socket.socket.connect = connect
'''

# Loaded with `node --require` for the same sessions, and answers the names the same way:
# `dns.promises.lookup` is the lookup made before the request, `dns.lookup` is the one the
# transport makes when it connects.
PEER_NODE_STUB = """\
'use strict';
const dns = require('node:dns');
let rebindCalls = 0;
let fallbackCalls = 0;
const reply = (options, callback, answers) => {
  if (options && options.all) return callback(null, answers);
  callback(null, answers[0].address, answers[0].family);
};
dns.promises.lookup = async (host, options) => {
  if (host === '127.0.0.1') {
    // A literal must never reach the resolver: this answer would send it elsewhere.
    process.stderr.write('conformance-literal: resolved\\n');
    const literal = [{ address: '192.0.2.9', family: 4 }];
    return options && options.all ? literal : literal[0];
  }
  if (host === 'rebind.conformance.test') {
    rebindCalls += 1;
    process.stderr.write('conformance-rebind: preflight\\n');
    return [{ address: '192.0.2.9', family: 4 }];
  }
  if (host === 'fallback.conformance.test') {
    fallbackCalls += 1;
    process.stderr.write('conformance-fallback: preflight\\n');
    return [{ address: '192.0.2.9', family: 4 }];
  }
  throw Object.assign(new Error(`peer stub: unexpected lookup ${host}`), { code: 'ENOTFOUND' });
};
dns.lookup = (host, options, callback) => {
  if (typeof options === 'function') {
    callback = options;
    options = {};
  }
  if (host === '127.0.0.1') {
    process.stderr.write('conformance-literal: resolved\\n');
    return reply(options, callback, [{ address: '192.0.2.9', family: 4 }]);
  }
  if (host === 'rebind.conformance.test') {
    rebindCalls += 1;
    process.stderr.write('conformance-rebind: connect\\n');
    return reply(options, callback, [{ address: '127.0.0.1', family: 4 }]);
  }
  if (host === 'fallback.conformance.test') {
    fallbackCalls += 1;
    process.stderr.write('conformance-fallback: connect\\n');
    return reply(options, callback, [{ address: '::1', family: 6 }, { address: '127.0.0.1', family: 4 }]);
  }
  callback(Object.assign(new Error(`peer stub: unexpected lookup ${host}`), { code: 'ENOTFOUND' }));
};
"""

failures = []


def fail(message):
    if message in failures:
        return
    print(f"FAIL: {message}", file=sys.stderr)
    failures.append(message)


def payload(doh_port):
    """The stdin every server gets; the fixture's ephemeral port is filled in here."""
    lines = [json.dumps(request) for request in REQUESTS] + [MALFORMED_LINE]
    return "\n".join(lines).replace(DOH_PORT_PLACEHOLDER, str(doh_port)) + "\n"


def run(command, env, stdin):
    return subprocess.run(command, input=stdin, capture_output=True, encoding="utf-8", text=True, env=env, timeout=180)


def responses(completed):
    return [json.loads(line) for line in completed.stdout.splitlines() if line.strip()]


def normalize(value):
    if isinstance(value, dict):
        normalized = {}
        for key, item in value.items():
            if key == "timestamp":
                # The value is the instant the call ran, which can never match between two
                # servers. The shape must: a timestamp in any other format is kept verbatim,
                # so the diff fails, and timestamp_problems() names the reason.
                normalized[key] = TIMESTAMP_PLACEHOLDER if isinstance(item, str) and TIMESTAMP_FORMAT.match(item) else item
                continue
            normalized[key] = [normalize_content(entry) for entry in item] if key == "content" and isinstance(item, list) else normalize(item)
        return normalized
    if isinstance(value, list):
        return [normalize(item) for item in value]
    return value


def normalize_content(entry):
    """The text entry duplicates structuredContent; compare its payload, not its spacing."""
    if isinstance(entry, dict) and isinstance(entry.get("text"), str):
        try:
            return {"type": entry.get("type"), "payload": normalize(json.loads(entry["text"]))}
        except json.JSONDecodeError:
            return normalize(entry)
    return normalize(entry)


def timestamps(value):
    """Every timestamp value in a decoded response, including nested payloads."""
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "timestamp":
                yield item
            else:
                yield from timestamps(item)
    elif isinstance(value, list):
        for item in value:
            yield from timestamps(item)


def timestamp_problems(label, responses):
    """Every timestamp must use the shared format, and there must be some to check.

    Comparing the value would be wrong — the servers run at different instants — but
    comparing only the shape is right, and a server that silently changes format while
    the other matches it must still fail.
    """
    problems = []
    seen = 0
    for response in responses:
        for stamp in timestamps(response):
            seen += 1
            if not isinstance(stamp, str) or not TIMESTAMP_FORMAT.match(stamp):
                problems.append(f"{label}: timestamp {stamp!r} is not the shared format YYYY-MM-DDTHH:MM:SS.mmmZ")
    if not seen:
        problems.append(f"{label}: answered no timestamps, so the shared format was not exercised")
    return problems


def diff_text(expected, actual):
    left = json.dumps(expected, indent=1, sort_keys=True).splitlines()
    right = json.dumps(actual, indent=1, sort_keys=True).splitlines()
    return "\n".join(list(difflib.unified_diff(left, right, "server/index.py", "server/index.js", lineterm="", n=1))[:60])


def compare(expected, actual):
    if len(expected) != len(actual):
        return fail(f"response count: server/index.py answered {len(expected)}, server/index.js answered {len(actual)}")
    for index, (left, right) in enumerate(zip(expected, actual)):
        if left != right:
            return fail(f"response {index + 1} (id {left.get('id')}) differs\n{diff_text(left, right)}")
    if not failures:
        print(f"ok {len(expected)} responses match")


def build_env(workdir, doh_port):
    """Empty PATH (so trace_route finds no tool) plus the probe stubs."""
    env = {**os.environ}
    env["PATH"] = str(workdir / "empty")
    # The DoH fixture is loopback; never let a proxy setting intercept it.
    env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
    # The fixture the main session fetches is loopback, which the servers refuse by
    # default; this names that one origin, which is all the check opens (docs/Modules.md).
    # `check_doh_blocks` runs a second session without it, and `check_doh_scope` proves a
    # different private target is refused while it is set.
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://127.0.0.1:{doh_port}"
    env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(workdir / "python"), env.get("PYTHONPATH"))))
    # A Windows path goes in with forward slashes: NODE_OPTIONS is split with shell-like
    # quoting, so a backslash inside the quotes is an escape and node looks for
    # `D:aTemp...stub.cjs` ("Cannot find module"), exiting before it reads a request.
    # as_posix() leaves a path node resolves unchanged on every platform.
    stub = (workdir / "node-probe-stub.cjs").as_posix()
    env["NODE_OPTIONS"] = " ".join(filter(None, (env.get("NODE_OPTIONS"), f'--require "{stub}"')))
    return env


def check_probe_stub(label, stderr):
    """Both probes must have been answered by the stub, not by the network."""
    answered = stderr.count(PROBE_MARKER)
    if answered != len(HEALTH_SCORE_EXPECTED):
        fail(f"{label}: the health_score probe stub answered {answered} of {len(HEALTH_SCORE_EXPECTED)} probes (probe target or stubbing changed)")


def check_health_scores(label, normalized):
    """Both documented outcomes must come back exactly, in request order."""
    results = []
    for response in normalized:
        result = response.get("result")
        structured = result.get("structuredContent") if isinstance(result, dict) else None
        if isinstance(structured, dict) and structured.get("tool") == "health_score":
            results.append(structured)
    if len(results) != len(HEALTH_SCORE_EXPECTED):
        return fail(f"{label}: answered {len(results)} health_score results, expected {len(HEALTH_SCORE_EXPECTED)}")
    for index, (result, expected) in enumerate(zip(results, HEALTH_SCORE_EXPECTED), start=1):
        actual = {key: result.get(key) for key in expected}
        if actual != expected:
            fail(f"{label}: health_score probe {index} returned {actual}, expected {expected}")


class DohFixtureHandler(BaseHTTPRequestHandler):
    """Answer `/doh/<bytes>` with a JSON body of exactly that many bytes."""

    def do_GET(self):
        # Every request that reaches the fixture is recorded, so a hostile spelling that
        # escaped the address check is visible even when it also fails to answer.
        self.server.requests.append(self.path)
        if self.path == "/stall":
            # Accept the connection and write nothing: only a deadline covering the status
            # line and the headers can end this request.
            time.sleep(30)
            return
        if self.path == "/fallback":
            # Reached only if the second address the name returned was tried.
            body = b'{"fallback":"reached"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/dns-json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/rebind":
            # Reached only by a request written to the address the peer check refused, which
            # is what the rebinding session asserts never happens.
            self.server.rebind_requests.append(self.path)
            body = b'{"rebind":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/dns-json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/deep":
            # Brackets only: valid JSON nested past both servers' parse depth.
            body = b"[" * DOH_DEEP_DEPTH + b"]" * DOH_DEEP_DEPTH
            self.send_response(200)
            self.send_header("Content-Type", "application/dns-json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/upgrade":
            # Keep the upgraded socket open so closing it is the client's job.
            self.protocol_version = "HTTP/1.1"
            self.connection.settimeout(DOH_BOUNDED_SECONDS)
            self.close_connection = False
            self.send_response(101)
            self.send_header("Connection", "Upgrade")
            self.send_header("Upgrade", "conformance")
            self.end_headers()
            return
        if self.path in (DOH_REDIRECT_TARGET, "/identity"):
            if self.path == DOH_REDIRECT_TARGET:
                self.server.redirect_requests.append(self.path)
            elif self.headers.get("Accept-Encoding") != "identity":
                return self.send_error(406)
            body = b'{"answer":true}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/redirect":
            # A body on the 3xx itself, so a server that reads a redirect's payload
            # instead of dropping it fails the check rather than passing unseen.
            body = b'{"redirect":true}'
            self.send_response(302)
            self.send_header("Location", DOH_REDIRECT_TARGET)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in ("/truncated", "/truncated-chunked"):
            # End the body before it is complete: 10 bytes of the 100 a Content-Length
            # promises, or one chunk of a chunked body with no last chunk. Only a server
            # that notices the missing end reports a failed request, not a short success.
            body = b'{"Status":'
            chunked = self.path == "/truncated-chunked"
            if chunked:
                # Chunked framing is HTTP/1.1; the connection still closes after the bytes.
                self.protocol_version = "HTTP/1.1"
            self.send_response(200)
            self.send_header("Content-Type", "application/dns-json")
            if chunked:
                self.send_header("Transfer-Encoding", "chunked")
            else:
                self.send_header("Content-Length", "100")
            self.end_headers()
            if chunked:
                self.wfile.write(b"%x\r\n" % len(body) + body + b"\r\n")
            else:
                self.wfile.write(body)
            self.wfile.flush()
            self.close_connection = True
            return
        try:
            size = int(self.path.rsplit("/", 1)[-1])
        except ValueError:
            return self.send_error(404)
        if size not in DOH_BODIES:
            return self.send_error(404)
        prefix, suffix = b'{"pad":"', b'"}'
        body = prefix + b"a" * (size - len(prefix) - len(suffix)) + suffix
        self.send_response(200)
        self.send_header("Content-Type", "application/dns-json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def start_doh_fixture():
    server = ThreadingHTTPServer(("127.0.0.1", 0), DohFixtureHandler)
    server.daemon_threads = True
    server.redirect_requests = []
    server.rebind_requests = []
    server.requests = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def check_doh_cap(label, normalized):
    """Both sizes must be handled as documented, not merely identically."""
    results = {response.get("id"): response for response in normalized}
    at_cap = (results.get(DOH_AT_CAP_ID) or {}).get("result") or {}
    structured = at_cap.get("structuredContent") or {}
    pad = (structured.get("response") or {}).get("pad")
    expected_pad = DOH_CAP - len(b'{"pad":""}')
    if structured.get("status") != "ok" or not isinstance(pad, str) or len(pad) != expected_pad:
        size = len(pad) if isinstance(pad, str) else "no"
        fail(f"{label}: the {DOH_CAP} byte DoH body was not accepted (status {structured.get('status')!r}, {size} pad characters, expected {expected_pad})")
    over_cap = results.get(DOH_OVER_CAP_ID) or {}
    result = over_cap.get("result")
    if not isinstance(result, dict):
        return fail(f"{label}: the {DOH_CAP + 1} byte DoH body returned a JSON-RPC error, not a tool result: {over_cap.get('error')}")
    structured = result.get("structuredContent") or {}
    actual = {key: structured.get(key) for key in EXPECTED_DOH_OVER_CAP}
    if actual != EXPECTED_DOH_OVER_CAP:
        fail(f"{label}: the {DOH_CAP + 1} byte DoH body returned {actual}, expected {EXPECTED_DOH_OVER_CAP}")
    elif not result.get("isError"):
        fail(f"{label}: the {DOH_CAP + 1} byte DoH body is not marked isError")


def check_doh_truncated(label, normalized):
    """A body that stops before it is complete must be the shared error result.

    Comparing the servers is not enough here: they used to disagree, so the expected result
    is written down as well. The fixture cuts a Content-Length body short, and ends a
    chunked body after one chunk, and both must answer the same way.
    """
    cases = (
        ("a body cut short of its Content-Length", DOH_TRUNCATED_ID),
        ("a chunked body cut short", DOH_CHUNKED_TRUNCATED_ID),
    )
    for name, request_id in cases:
        response = next((item for item in normalized if item.get("id") == request_id), None)
        result = (response or {}).get("result")
        if not isinstance(result, dict):
            return fail(f"{label}: {name} returned a JSON-RPC error, not a tool result: {json.dumps(response)[:220]}")
        structured = result.get("structuredContent") or {}
        actual = {key: structured.get(key) for key in EXPECTED_DOH_TRUNCATED}
        if actual != EXPECTED_DOH_TRUNCATED:
            fail(f"{label}: {name} returned {actual}, expected {EXPECTED_DOH_TRUNCATED}")
        elif not result.get("isError"):
            fail(f"{label}: {name} is not marked isError")


def check_hosts_name(label, normalized):
    """Both servers must answer a hosts-file name the way `getaddrinfo` does.

    Node asked DNS directly, so `localhost` was ENOTFOUND there while Python resolved it
    from the hosts file; this asserts the hosts file is consulted, not merely that the two
    servers agree with each other.
    """
    response = next((item for item in normalized if item.get("id") == HOSTS_NAME_ID), None)
    structured = ((response or {}).get("result") or {}).get("structuredContent") or {}
    try:
        expected = sorted({entry[4][0] for entry in socket.getaddrinfo("localhost", None)})
    except OSError:
        # A host with no entry for `localhost` cannot be compared: the two servers could
        # agree on a failure and the hosts-file path would go untested, which is the gap
        # this check exists to close. Fail instead of passing silently.
        fail(f"{label}: this host has no localhost entry in its hosts file, so the hosts-file answer cannot be asserted")
        return
    actual = structured.get("addresses")
    if structured.get("status") != "ok" or actual != expected:
        fail(f"{label}: localhost returned {actual!r} with status {structured.get('status')!r}, expected the hosts-file answer {expected}")


def check_export_depth(label, normalized):
    """The export depth cap is one answer, and the deepest allowed payload still exports.

    Both servers agreeing is not enough: the refused depth is asserted from the shared
    message, and the accepted one from the exact document, so two servers sharing a wrong
    cap fail here as well.
    """
    deep = next((item for item in normalized if item.get("id") == EXPORT_DEEP_ID), None)
    message = ((deep or {}).get("error") or {}).get("message")
    if message != EXPORT_DEEP_MESSAGE:
        fail(f"{label}: an export nested past the cap returned {json.dumps(deep)[:200]}, expected {EXPORT_DEEP_MESSAGE!r}")
    edge = next((item for item in normalized if item.get("id") == EXPORT_EDGE_ID), None)
    structured = ((edge or {}).get("result") or {}).get("structuredContent") or {}
    if structured.get("status") != "ok" or structured.get("content") != EXPORT_EDGE_CONTENT:
        fail(f"{label}: an export nested exactly at the cap returned {json.dumps(structured)[:200]}")


def check_doh_redirect(label, normalized):
    """A redirect must come back as its status, not be followed to its target."""
    response = next((item for item in normalized if item.get("id") == DOH_REDIRECT_ID), None)
    structured = ((response or {}).get("result") or {}).get("structuredContent") or {}
    actual = {key: structured.get(key) for key in EXPECTED_DOH_REDIRECT}
    if actual != EXPECTED_DOH_REDIRECT:
        fail(f"{label}: a redirected DoH endpoint returned {actual}, expected {EXPECTED_DOH_REDIRECT} (the redirect must not be followed)")


def check_doh_deep(label, normalized):
    """A body past the shared parse depth is raw text, and the session is still there.

    Both servers agreeing is not enough: the depth is asserted from the raw text, so a
    server that parsed it anyway or returned something else fails here, as does one that
    stopped answering the ping that follows.
    """
    response = next((item for item in normalized if item.get("id") == DOH_DEEP_ID), None)
    structured = ((response or {}).get("result") or {}).get("structuredContent") or {}
    expected = {"status": "ok", "statusCode": 200, "response": {"raw": EXPECTED_DOH_DEEP_RAW}}
    actual = {key: structured.get(key) for key in expected}
    if actual != expected:
        detail = json.dumps(actual)[:240]
        fail(f"{label}: a body nested {DOH_DEEP_DEPTH} deep returned {detail}, expected the raw text")
    after = next((item for item in normalized if item.get("id") == DOH_DEEP_PING_ID), None)
    # A ping's result is an empty object, so presence, not truthiness, is the answer.
    if not after or "result" not in after:
        fail(f"{label}: the session did not answer ping after a {DOH_DEEP_DEPTH} deep DoH body: {json.dumps(after)[:240]}")


def check_doh_scope(label, normalized):
    """The fixture origin is the only private target the test switch opens.

    This session names the fixture in `CNDT_DOH_TEST_ORIGIN`, so a second private address
    being refused here proves the switch names one origin instead of turning the address
    check off for every target.
    """
    response = next((item for item in normalized if item.get("id") == DOH_SCOPE_ID), None) or {}
    message = (response.get("error") or {}).get("message")
    if message != DOH_BLOCKED_MESSAGE:
        fail(f"{label}: {DOH_SCOPE_URL} was not refused while the fixture origin was named: {json.dumps(response)[:240]}")


def check_csv_numbers(label, normalized):
    """The CSV rows holding numbers must use `JSON.stringify`'s rendering, not Python's."""
    response = next((item for item in normalized if item.get("id") == CSV_NUMBERS_ID), None)
    structured = ((response or {}).get("result") or {}).get("structuredContent") or {}
    rows = dict(line.partition(",")[::2] for line in (structured.get("content") or "").splitlines()[1:])
    for key in ("count", "trailing", "half", "tenth", "tiny", "e16", "e21", "negzero", "nested"):
        if re.search(r"\.0(?=$|[,}\]])", rows.get(key, "")):
            fail(f"{label}: CSV row {key!r} kept a trailing .0: {rows.get(key)!r}")


def check_csv_formula(label, normalized):
    """A formula-shaped cell must be prefixed, not passed through to a spreadsheet.

    Both servers agreeing is not the assertion: they agreed on the unguarded text too,
    so every expected row is written down here as well as compared.
    """
    response = next((item for item in normalized if item.get("id") == CSV_FORMULA_ID), None)
    structured = ((response or {}).get("result") or {}).get("structuredContent") or {}
    content = structured.get("content") or ""
    rows = dict(line.partition(",")[::2] for line in content.splitlines()[1:])
    for key, expected in CSV_FORMULA_EXPECTED.items():
        if rows.get(key) != expected:
            fail(f"{label}: CSV row {key!r} is {rows.get(key)!r}, expected {expected!r}")
    if CSV_FORMULA_GUARDED_CR not in content:
        fail(f"{label}: the guarded carriage-return cell {CSV_FORMULA_GUARDED_CR!r} is missing from {content!r}")


def run_server(command, workdir, label, doh_fixture):
    doh_port = doh_fixture.server_address[1]
    redirect_count = len(doh_fixture.redirect_requests)
    completed = run(command, build_env(workdir, doh_port), payload(doh_port))
    try:
        decoded = responses(completed)
    except RecursionError:
        # A server that parsed a body nested past its own limit answers a line this
        # checker cannot decode. Report it rather than dying in the decoder.
        fail(f"{label}: answered a line nested too deeply to decode, so it parsed a body it should have answered as raw text")
        return []
    if not decoded:
        # A server that answered nothing is the failure that reads worst, because the
        # only symptom is a response count; name the exit code and what it printed. This
        # is what a mis-quoted preload path looks like.
        fail(f"{label}: answered no responses (exit {completed.returncode}): {(completed.stderr or completed.stdout).strip()[:400]}")
        return []
    try:
        for problem in timestamp_problems(label, decoded):
            fail(problem)
        normalized = normalize(decoded)
    except RecursionError:
        # The shared walkers recurse per level, so a response carrying a parsed over-deep
        # body hits the checker's own limit. That is the bug this check exists for, so it
        # is named here instead of surfacing as a traceback.
        fail(f"{label}: a response body was nested too deeply to compare, so the server parsed a body it should have answered as raw text")
        return []
    check_probe_stub(label, completed.stderr)
    check_health_scores(label, normalized)
    check_doh_cap(label, normalized)
    check_doh_redirect(label, normalized)
    check_doh_truncated(label, normalized)
    if len(doh_fixture.redirect_requests) != redirect_count:
        fail(f"{label}: the redirect target received requests")
    results = {response.get("id"): response for response in normalized}
    for request_id, expected in (
        (DOH_UPGRADE_ID, {"status": "error", "statusCode": 101, "response": {"raw": ""}}),
        (DOH_IDENTITY_ID, {"status": "ok", "statusCode": 200, "response": {"answer": True}}),
    ):
        structured = ((results.get(request_id) or {}).get("result") or {}).get("structuredContent") or {}
        actual = {key: structured.get(key) for key in expected}
        if actual != expected:
            fail(f"{label}: DoH case {request_id} returned {actual}, expected {expected}")
    check_doh_deep(label, normalized)
    check_doh_scope(label, normalized)
    check_hosts_name(label, normalized)
    check_csv_numbers(label, normalized)
    check_csv_formula(label, normalized)
    check_export_depth(label, normalized)
    return normalized


def blocked_doh_payload(doh_port):
    """The stdin for the session that runs without the fixture switch."""
    requests = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}]
    for index, url in enumerate(blocked_doh_targets(), start=2):
        requests.append({"jsonrpc": "2.0", "id": index, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": url.replace(DOH_PORT_PLACEHOLDER, str(doh_port))}}})
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def check_doh_blocks(label, command, workdir, doh_port):
    """Every private target must be refused by its message, in a session left unswitched.

    The loopback entry is the same fixture the main session fetches successfully, so a
    server that merely failed to connect would answer with a network error and fail here
    rather than pass by accident. This session clears the switch a user's server has unset.
    """
    env = build_env(workdir, doh_port)
    env.pop("CNDT_DOH_TEST_ORIGIN", None)
    answers = {response.get("id"): response for response in responses(run(command, env, blocked_doh_payload(doh_port)))}
    for index, url in enumerate(blocked_doh_targets(), start=2):
        response = answers.get(index) or {}
        message = (response.get("error") or {}).get("message")
        if message != DOH_BLOCKED_MESSAGE:
            fail(f"{label}: {url} was not refused with {DOH_BLOCKED_MESSAGE!r}: {json.dumps(response)[:220]}")


def fixture_scope_payload(doh_port):
    """The stdin for the session that points the switch at a private literal origin."""
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": FIXTURE_SCOPE_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://{FIXTURE_SCOPE_HOST}:{doh_port}/dns-query"}}},
        {"jsonrpc": "2.0", "id": FIXTURE_SCOPE_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def check_fixture_scope(label, command, workdir, doh_port):
    """The switch excuses only a loopback peer, not a private origin it names.

    The blocked message is written down rather than compared with the other server, so two
    servers sharing the hole still fail here. The ping after the refusal proves the session
    survives it.
    """
    env = build_env(workdir, doh_port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://{FIXTURE_SCOPE_HOST}:{doh_port}"
    answers = {response.get("id"): response for response in responses(run(command, env, fixture_scope_payload(doh_port)))}
    answer = answers.get(FIXTURE_SCOPE_ID) or {}
    message = (answer.get("error") or {}).get("message")
    if message != DOH_BLOCKED_MESSAGE:
        fail(f"{label}: an origin set to {FIXTURE_SCOPE_HOST} was not refused with {DOH_BLOCKED_MESSAGE!r}: {json.dumps(answer)[:220]}")
    if "result" not in (answers.get(FIXTURE_SCOPE_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after a refused fixture origin")


def mapped_fixture_payload(doh_port):
    """The stdin for the session that names an IPv4-mapped loopback fixture origin."""
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": MAPPED_FIXTURE_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://[{MAPPED_FIXTURE_HOST}]:{doh_port}/identity"}}},
        {"jsonrpc": "2.0", "id": MAPPED_FIXTURE_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def check_mapped_fixture(label, command, workdir, doh_port):
    """An IPv4-mapped loopback fixture origin must be accepted on both servers.

    Both servers must not refuse the request as blocked. A platform that cannot connect
    to the mapped address may return a tool failure instead, so the success body is
    asserted when the fixture is reached and the ping proves the session survives either
    way.
    """
    env = build_env(workdir, doh_port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://[{MAPPED_FIXTURE_HOST}]:{doh_port}"
    answers = {response.get("id"): response for response in responses(run(command, env, mapped_fixture_payload(doh_port)))}
    answer = answers.get(MAPPED_FIXTURE_ID) or {}
    if doh_failure_message(answer) == DOH_BLOCKED_MESSAGE:
        fail(f"{label}: an IPv4-mapped loopback fixture was refused as {DOH_BLOCKED_MESSAGE!r}: {json.dumps(answer)[:220]}")
    if "result" not in answer:
        fail(f"{label}: an IPv4-mapped loopback fixture returned {json.dumps(answer)[:220]}, expected a tool result")
    structured = (answer.get("result") or {}).get("structuredContent") or {}
    if structured.get("status") == "ok" and (structured.get("response") or {}).get("answer") is not True:
        fail(f"{label}: an IPv4-mapped loopback fixture returned {json.dumps(structured)[:220]}, expected its identity body")
    if "result" not in (answers.get(MAPPED_FIXTURE_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after an IPv4-mapped loopback fixture")


def hostile_doh_payload(doh_port):
    """The stdin for the session that runs the hostile-URL corpus."""
    requests = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}]
    for index, (url, _) in enumerate(HOSTILE_DOH_URLS, start=2):
        requests.append({"jsonrpc": "2.0", "id": index, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": url.replace(DOH_PORT_PLACEHOLDER, str(doh_port))}}})
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def doh_failure_message(response):
    """What a doh_test call failed with, whether a JSON-RPC error or a tool result."""
    if response.get("error"):
        return response["error"].get("message")
    structured = (response.get("result") or {}).get("structuredContent") or {}
    return structured.get("error")


def check_hostile_doh_urls(workdir, doh_port, fixture):
    """Every spelling fails as expected, both servers agree, and none reaches the network.

    The expected message is written down rather than only compared with the other server,
    so both servers agreeing on the wrong answer still fails. The trailing-dot name accepts
    either platform outcome, but must still answer with a failure and still agree with the
    other server, because whether the platform resolves it differs. The session runs with
    the fixture switch off and every URL naming the fixture's own port, so a spelling that
    escaped the address check would connect and be counted; none may.
    """
    reached = len(fixture.requests)
    outcomes = {}
    for label, command in (("server/index.py", PYTHON_SERVER), ("server/index.js", NODE_SERVER)):
        if command is None:
            fail("server/index.js: node was not found on PATH")
            continue
        env = build_env(workdir, doh_port)
        env.pop("CNDT_DOH_TEST_ORIGIN", None)
        answers = {response.get("id"): response for response in responses(run(command, env, hostile_doh_payload(doh_port)))}
        outcomes[label] = {}
        for index, (url, expected) in enumerate(HOSTILE_DOH_URLS, start=2):
            message = doh_failure_message(answers.get(index) or {})
            outcomes[label][url] = message
            allowed = (expected,) if isinstance(expected, str) else expected
            if message not in allowed:
                expected_text = " or ".join(repr(candidate) for candidate in allowed)
                fail(f"{label}: {url} returned {message!r}, expected {expected_text}")
    python, node = outcomes.get("server/index.py", {}), outcomes.get("server/index.js", {})
    for url, _ in HOSTILE_DOH_URLS:
        if python.get(url) != node.get(url):
            fail(f"the servers disagree on {url}: Python {python.get(url)!r}, Node {node.get(url)!r}")
    hit = len(fixture.requests) - reached
    if hit:
        fail(f"{hit} hostile URL spelling(s) reached the fixture: {fixture.requests[reached:]}")


def stall_payload(doh_port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": DOH_STALL_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{doh_port}/stall"}}},
        {"jsonrpc": "2.0", "id": DOH_STALL_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def check_doh_stall(label, command, workdir, doh_port):
    """A status line and headers that never arrive must be cut at the deadline.

    A socket timeout cannot do this on its own: each byte that never comes is one blocking
    read inside its own window. One deadline covers the whole request, so the answer comes
    back in five seconds with the shared message, and the session answers the ping after it.
    """
    started = time.monotonic()
    completed = run(command, build_env(workdir, doh_port), stall_payload(doh_port))
    elapsed = time.monotonic() - started
    answers = {response.get("id"): response for response in responses(completed)}
    structured = ((answers.get(DOH_STALL_ID) or {}).get("result") or {}).get("structuredContent") or {}
    if structured.get("status") != "error" or structured.get("error") != DOH_TIMEOUT_MESSAGE:
        fail(f"{label}: a stalled header phase returned {json.dumps(structured)[:200]}, expected {DOH_TIMEOUT_MESSAGE!r}")
    if elapsed > DOH_BOUNDED_SECONDS:
        fail(f"{label}: a stalled header phase held the server {elapsed:.1f}s, expected the five second deadline")
    # `ping` answers with an empty result object, which is falsy: presence is the test.
    if "result" not in (answers.get(DOH_STALL_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after a stalled header phase")


def rebind_payload(doh_port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": REBIND_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://{REBIND_HOST}:{doh_port}/rebind"}}},
        {"jsonrpc": "2.0", "id": REBIND_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def peer_env(workdir, doh_port):
    """The fixture switch is off, so the address check judges the targets themselves."""
    env = build_env(workdir, doh_port)
    env.pop("CNDT_DOH_TEST_ORIGIN", None)
    env["PYTHONPATH"] = str(workdir / "peer-python")
    env["NODE_OPTIONS"] = f'--require "{(workdir / "peer-node.cjs").as_posix()}"'
    return env


def check_doh_peer_check(label, command, workdir, doh_port, fixture):
    """A blocked answer is refused before a request is written.

    Python's single lookup is answered with the blocked loopback address, so it refuses
    before any connect. Node's pre-flight lookup is answered with a public address and its
    transport lookup with the fixture's loopback address; its transport filter removes the
    blocked answer and refuses it as well. The fixture records requests to `/rebind`, so a
    server that wrote the request to a refused address leaves a hit behind and fails here.
    A refused target is a JSON-RPC error, as a refused literal is, not a tool result.
    """
    started = time.monotonic()
    before = len(fixture.rebind_requests)
    completed = run(command, peer_env(workdir, doh_port), rebind_payload(doh_port))
    elapsed = time.monotonic() - started
    answers = {response.get("id"): response for response in responses(completed)}
    response = answers.get(REBIND_ID) or {}
    message = (response.get("error") or {}).get("message")
    if message != DOH_BLOCKED_MESSAGE:
        fail(f"{label}: a rebinding name returned {json.dumps(response)[:220]}, expected {DOH_BLOCKED_MESSAGE!r}")
    if "result" in response:
        fail(f"{label}: a refused peer is a JSON-RPC error, not a tool result: {json.dumps(response)[:220]}")
    if completed.stderr.count(REBIND_PREFLIGHT_MARKER) != 1:
        fail(f"{label}: the pre-flight refusal path answered the rebinding name {completed.stderr.count(REBIND_PREFLIGHT_MARKER)} times, expected once")
    lookups = completed.stderr.count(REBIND_MARKER)
    expected_lookups = 0 if label == "server/index.py" else 1
    if lookups != expected_lookups:
        fail(f"{label}: the target had {lookups} connect-time lookups, expected {expected_lookups} (Python dials only its checked pre-flight answers; Node filters its transport lookup)")
    if len(fixture.rebind_requests) != before:
        fail(f"{label}: the rebinding target reached the fixture: the request was written to the address the check refused")
    if elapsed > DOH_BOUNDED_SECONDS:
        fail(f"{label}: a refused peer held the server {elapsed:.1f}s, expected the deadline")
    if "result" not in (answers.get(REBIND_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after a refused peer")


def fallback_payload(doh_port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": FALLBACK_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://{FALLBACK_HOST}:{doh_port}/fallback"}}},
        {"jsonrpc": "2.0", "id": FALLBACK_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def fallback_env(workdir, doh_port):
    """The fixture's own origin is named, so the check accepts the peer it connects to."""
    env = peer_env(workdir, doh_port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://{FALLBACK_HOST}:{doh_port}"
    return env


def check_doh_fallback(label, command, workdir, doh_port):
    """An answer that cannot be dialed must not cost the next one the check accepted.

    The name answers with `::1` first — nothing listens there, so the connect fails before
    the request is sent — and with the fixture's loopback address second. Python tries
    both checked pre-flight answers in order; Node's transport tries both from its own
    lookup, which removes blocked answers before connecting. A server that dials only one
    answer returns an error; one that tries them in order reaches the fixture's body.
    """
    completed = run(command, fallback_env(workdir, doh_port), fallback_payload(doh_port))
    answers = {response.get("id"): response for response in responses(completed)}
    structured = ((answers.get(FALLBACK_ID) or {}).get("result") or {}).get("structuredContent") or {}
    body = structured.get("response") or {}
    if structured.get("status") != "ok" or body.get("fallback") != "reached":
        fail(f"{label}: a dual-stack name whose first answer cannot be dialed returned {json.dumps(structured)[:220]}")
    preflights = completed.stderr.count(FALLBACK_PREFLIGHT_MARKER)
    if preflights != 1:
        fail(f"{label}: the fallback target was resolved {preflights} times before the request, expected once")
    lookups = completed.stderr.count(FALLBACK_MARKER)
    expected_lookups = 0 if label == "server/index.py" else 1
    if lookups != expected_lookups:
        fail(f"{label}: the fallback target had {lookups} connect-time lookups, expected {expected_lookups}")
    if "result" not in (answers.get(FALLBACK_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after an address fallback")


def checked_payload(doh_port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": CHECKED_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://{CHECKED_HOST}:{doh_port}/identity"}}},
        {"jsonrpc": "2.0", "id": CHECKED_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def checked_env(workdir, doh_port):
    """Name the checked host's fixture origin so its loopback answer is allowed."""
    env = peer_env(workdir, doh_port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://{CHECKED_HOST}:{doh_port}"
    return env


def check_python_checked_address(label, command, workdir, doh_port):
    """Python must connect only to the addresses its one lookup checked.

    The stub answers the lookup with the blocked benchmarking address first and the
    fixture's loopback address second. The fixture origin names the URL's host, so the
    loopback answer is allowed and the benchmarking one is not. Python must remove the
    blocked answer, reach the fixture at the allowed one, and never look the name up
    again or open a TCP connection to the blocked address. The stub records both, so an
    old or regressed server that connected to the blocked answer fails here.
    """
    completed = run(command, checked_env(workdir, doh_port), checked_payload(doh_port))
    answers = {response.get("id"): response for response in responses(completed)}
    structured = ((answers.get(CHECKED_ID) or {}).get("result") or {}).get("structuredContent") or {}
    body = structured.get("response") or {}
    if structured.get("status") != "ok" or body.get("answer") is not True:
        fail(f"{label}: a checked address list containing a blocked answer returned {json.dumps(structured)[:220]}")
    preflights = completed.stderr.count(CHECKED_PREFLIGHT_MARKER)
    if preflights != 1:
        fail(f"{label}: the checked host was resolved {preflights} times before the request, expected once")
    relookups = completed.stderr.count(CHECKED_RELOOKUP_MARKER)
    if relookups:
        fail(f"{label}: the checked host was resolved again {relookups} time(s) when connecting, so the dial was not pinned to the checked address")
    blocked_connects = completed.stderr.count(CHECKED_BLOCKED_CONNECT_MARKER)
    if blocked_connects:
        fail(f"{label}: Python opened a TCP connection to the blocked address {CHECKED_BLOCKED_HOST} {blocked_connects} time(s) before the check closed it")
    if "result" not in (answers.get(CHECKED_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after a checked address list with a blocked answer")


def literal_payload(doh_port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": LITERAL_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://{LITERAL_HOST}:{doh_port}/identity"}}},
        {"jsonrpc": "2.0", "id": LITERAL_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def literal_env(workdir, doh_port):
    """The fixture's own literal origin is named, so the check accepts that one target."""
    env = peer_env(workdir, doh_port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"http://{LITERAL_HOST}:{doh_port}"
    return env


def check_doh_literal(label, command, workdir, doh_port):
    """A literal-IP target is dialed as itself, with no resolver answer in the way.

    `net` connects to an IP literal without asking its lookup and Python dials one without
    `getaddrinfo`, so the address checked is the literal. The stubs answer `127.0.0.1` with a
    TEST-NET address: a server that sent the literal through the name path would dial that
    instead and never answer from the fixture.
    """
    completed = run(command, literal_env(workdir, doh_port), literal_payload(doh_port))
    answers = {response.get("id"): response for response in responses(completed)}
    structured = ((answers.get(LITERAL_ID) or {}).get("result") or {}).get("structuredContent") or {}
    body = structured.get("response") or {}
    if structured.get("status") != "ok" or body.get("answer") is not True:
        fail(f"{label}: a literal-IP DoH target returned {json.dumps(structured)[:220]}")
    resolutions = completed.stderr.count(LITERAL_MARKER)
    if resolutions:
        fail(f"{label}: the literal target was sent to the resolver {resolutions} times, expected none")
    if "result" not in (answers.get(LITERAL_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after a literal-IP target")


def live_trace(destination):
    requests = LIVE_TRACE_REQUESTS + [{"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "trace_route", "arguments": {"destination": destination}}}]
    stdin = "\n".join(json.dumps(request) for request in requests) + "\n"
    for label, command in (("server/index.py", PYTHON_SERVER), ("server/index.js", NODE_SERVER)):
        if command is None:
            fail(f"{label}: node was not found on PATH")
            continue
        completed = run(command, dict(os.environ), stdin)
        try:
            result = responses(completed)[-1]["result"]["structuredContent"]
        except (IndexError, KeyError, json.JSONDecodeError):
            fail(f"{label}: no trace_route result for {destination} (exit {completed.returncode}): {completed.stderr.strip()[:300]}")
            continue
        output = result.get("output") or ""
        if result.get("status") != "ok":
            detail = result.get("error") or result.get("message") or (output.splitlines()[0] if output else "no output")
            fail(f"{label}: trace_route {destination} returned {result.get('status')}: {detail}")
        elif result.get("returnCode") not in (None, 0):
            fail(f"{label}: trace_route {destination} exited {result['returnCode']}")
        elif not output.strip():
            fail(f"{label}: trace_route {destination} produced no trace")
        elif destination not in output:
            fail(f"{label}: trace_route {destination} output does not mention the destination: {output[:300]}")
        else:
            print(f"ok {label}: traced {destination} in {len(output.splitlines())} lines")


class TlsDribbleHandler(socketserver.BaseRequestHandler):
    """Read the ClientHello, then dribble a handshake record that never completes."""

    def handle(self):
        self.server.connections.append(True)
        try:
            self.request.recv(4096)
            # A record header promising 64 more bytes, then one byte every 100 ms: every
            # read returns inside the per-socket window, so only the request's own deadline
            # can end the handshake.
            self.request.sendall(b"\x16\x03\x03\x00\x40")
            for _ in range(500):
                time.sleep(0.1)
                self.request.sendall(b"\x00")
        except OSError:
            return


def start_tls_dribble():
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), TlsDribbleHandler)
    server.daemon_threads = True
    server.connections = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class ResetFixtureHandler(socketserver.BaseRequestHandler):
    """Answer with the start of a body, then reset the connection under the reader.

    `SO_LINGER` 0 makes `close()` send a TCP reset instead of ending the stream, so the
    bytes that were written are discarded and the read reports the reset itself. That is
    what an endpoint, or anything between it and the tool, does when it drops a connection
    mid-body, and it must not decide the tool's answer.

    The reset is sent after `RESET_SETTLE_SECONDS`: a reset throws away whatever the peer
    has not read yet, and Windows otherwise loses the headers with it, so the tool there
    reports a refused connection rather than a body cut short. The reader is already
    blocked in a read when the first bytes arrive, so the pause is what makes the cut land
    mid-body on every platform.
    """

    def handle(self):
        request = b""
        while b"\r\n\r\n" not in request:
            chunk = self.request.recv(4096)
            if not chunk:
                break
            request += chunk
        target = request.split(b" ")[1] if b" " in request else b"/"
        self.server.requests.append(target.decode("ascii", "replace"))
        if target == b"/reset-chunked":
            self.request.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/dns-json\r\n"
                b"Transfer-Encoding: chunked\r\n\r\n"
            )
            body = b'{"Status":'
            self.request.sendall(b"%x\r\n" % len(body) + body + b"\r\n")
        else:
            self.request.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Type: application/dns-json\r\n"
                b"Content-Length: 100\r\n\r\n"
            )
            self.request.sendall(b'{"Status":')
        time.sleep(RESET_SETTLE_SECONDS)
        self.request.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        self.request.close()


def start_reset_fixture():
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), ResetFixtureHandler)
    server.daemon_threads = True
    server.requests = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def reset_payload(port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": DOH_RESET_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{port}/reset"}}},
        {"jsonrpc": "2.0", "id": DOH_CHUNKED_RESET_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"http://127.0.0.1:{port}/reset-chunked"}}},
        {"jsonrpc": "2.0", "id": DOH_RESET_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def reset_cut_failures(label, command, env, stdin, fixture, cuts, ping_id):
    """One reset session; returns the problems it found, if any."""
    before = len(fixture.requests)
    completed = run(command, env, stdin)
    answers = {response.get("id"): response for response in responses(completed)}
    messages = []
    for name, request_id in cuts:
        result = (answers.get(request_id) or {}).get("result")
        if not isinstance(result, dict):
            messages.append(f"{label}: {name} returned a JSON-RPC error, not a tool result: {json.dumps(answers.get(request_id))[:220]}")
            continue
        structured = result.get("structuredContent") or {}
        actual = {key: structured.get(key) for key in EXPECTED_DOH_TRUNCATED}
        if actual != EXPECTED_DOH_TRUNCATED:
            messages.append(f"{label}: {name} returned {actual}, expected {EXPECTED_DOH_TRUNCATED}")
        elif not result.get("isError"):
            messages.append(f"{label}: {name} is not marked isError")
    if len(fixture.requests) == before:
        messages.append(f"{label}: the reset fixture received no request, so no body was reset")
    if "result" not in (answers.get(ping_id) or {}):
        messages.append(f"{label}: the session did not answer ping after a reset body")
    return messages


def check_reset_attempts(label, attempt):
    """Run a reset attempt, retrying while the fixture may have lost the race.

    A reset discards bytes the peer has not read, so a loaded machine can lose the headers
    with the cut and the attempt reports a refused connection rather than a short body.
    That is the fixture losing its race, so the attempt is repeated; the expected result is
    asserted unchanged and only the last attempt's problems are reported.
    """
    for attempt_number in range(1, RESET_ATTEMPTS + 1):
        messages = attempt()
        if not messages:
            return
        if attempt_number < RESET_ATTEMPTS:
            print(f"retrying {label} after a lost reset race: {messages[0]}")
    for message in messages:
        fail(message)


def check_doh_reset(label, command, workdir, fixture):
    """A body a reset cuts must be the shared incomplete-body result.

    Comparing the servers is not enough: they disagreed, so the expected result is written
    down as well. Python's body read let the platform's own `ConnectionResetError` through
    while Node answered the incomplete-body message, so the tool's answer depended on the
    runtime and the platform's socket. The fixture serves a `Content-Length` body and a
    chunked one, resetting the connection after the first bytes of each, and the session
    must still answer a ping afterwards.
    """
    port = fixture.server_address[1]
    env = build_env(workdir, port)
    stdin = reset_payload(port)
    cuts = (
        ("a body cut by a reset", DOH_RESET_ID),
        ("a chunked body cut by a reset", DOH_CHUNKED_RESET_ID),
    )
    check_reset_attempts(label, lambda: reset_cut_failures(label, command, env, stdin, fixture, cuts, DOH_RESET_PING_ID))


class TlsResetHandler(ResetFixtureHandler):
    """The plaintext reset fixture's cut, made inside a TLS session.

    The handshake is real: the cut is only reached by a server that trusts the fixture
    certificate, so a certificate error cannot stand in for the body cut. `wrap_socket`
    then hands the same framing to `ResetFixtureHandler`, which writes the first bytes of
    the body and closes under `SO_LINGER` 0 without a TLS `close_notify`, so both fixtures
    cut a body identically apart from the transport.
    """

    def handle(self):
        try:
            self.request = self.server.context.wrap_socket(self.request, server_side=True)
        except (ssl.SSLError, OSError):
            return
        super().handle()


def start_tls_reset_fixture():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(TLS_RESET_CERT), str(TLS_RESET_KEY))
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), TlsResetHandler)
    server.daemon_threads = True
    server.requests = []
    server.context = context
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def tls_reset_env(workdir, port):
    """The HTTPS reset session: one trusted fixture origin, no certificate check disabled."""
    env = build_env(workdir, port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"https://127.0.0.1:{port}"
    env["SSL_CERT_FILE"] = str(TLS_RESET_CERT)
    env["NODE_EXTRA_CA_CERTS"] = str(TLS_RESET_CERT)
    return env


def tls_reset_payload(port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": DOH_TLS_RESET_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"https://127.0.0.1:{port}/reset"}}},
        {"jsonrpc": "2.0", "id": DOH_TLS_RESET_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def check_doh_tls_reset(label, command, workdir, fixture):
    """A body a reset cuts over HTTPS must be the same shared incomplete-body result.

    The plaintext check proves the mapping, but an https target reads its body through the
    TLS layer, where a reset can surface as a different exception. The fixture completes a
    handshake the servers verify against a certificate they are told to trust, writes the
    first bytes of a `Content-Length` body and resets, and the answer must be the shared
    message — not the TLS layer's own error — with the session still answering ping.

    CPython reports an aborted TLS stream as an end of stream (an `SSLEOFError` that
    `http.client` suppresses), not as the socket's reset, so this case pins the answer both
    servers give over HTTPS. The `ConnectionResetError` mapping itself stays pinned by the
    plaintext case and by `Tools/test_doh_deadline.py`.
    """
    port = fixture.server_address[1]
    env = tls_reset_env(workdir, port)
    stdin = tls_reset_payload(port)
    cuts = (("a body cut by a reset over HTTPS", DOH_TLS_RESET_ID),)
    check_reset_attempts(label, lambda: reset_cut_failures(label, command, env, stdin, fixture, cuts, DOH_TLS_RESET_PING_ID))


def tls_drip_payload(port):
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": TLS_DRIP_ID, "method": "tools/call", "params": {"name": "doh_test", "arguments": {"url": f"https://127.0.0.1:{port}/dns-query"}}},
        {"jsonrpc": "2.0", "id": TLS_DRIP_PING_ID, "method": "ping", "params": {}},
    ]
    return "\n".join(json.dumps(request) for request in requests) + "\n"


def tls_drip_env(workdir, port):
    """The dribbler's own https origin is named, so the check accepts that one target."""
    env = build_env(workdir, port)
    env["CNDT_DOH_TEST_ORIGIN"] = f"https://127.0.0.1:{port}"
    return env


def check_doh_tls_stall(label, command, workdir, fixture):
    """A TLS handshake that never completes must be cut at the deadline.

    The fixture completes the TCP connect and then sends handshake bytes that never finish
    a record, so a server that only bounded each socket read would wait for the next byte
    inside its own window and never answer. The deadline has to cover the handshake — the
    one stage of the request no dripped header or body exercises — for the shared message
    to come back in five seconds.
    """
    port = fixture.server_address[1]
    started = time.monotonic()
    before = len(fixture.connections)
    completed = run(command, tls_drip_env(workdir, port), tls_drip_payload(port))
    elapsed = time.monotonic() - started
    answers = {response.get("id"): response for response in responses(completed)}
    structured = ((answers.get(TLS_DRIP_ID) or {}).get("result") or {}).get("structuredContent") or {}
    if structured.get("status") != "error" or structured.get("error") != DOH_TIMEOUT_MESSAGE:
        fail(f"{label}: a dribbled TLS handshake returned {json.dumps(structured)[:200]}, expected {DOH_TIMEOUT_MESSAGE!r}")
    if elapsed > DOH_BOUNDED_SECONDS:
        fail(f"{label}: a dribbled TLS handshake held the server {elapsed:.1f}s, expected the five second deadline")
    if len(fixture.connections) == before:
        fail(f"{label}: the TLS dribble fixture accepted no connection, so the handshake was never attempted")
    if "result" not in (answers.get(TLS_DRIP_PING_ID) or {}):
        fail(f"{label}: the session did not answer ping after a dribbled TLS handshake")


def check_doh_any_port(label, normalized, doh_port):
    """The fixture on an ephemeral port must complete on both servers.

    That port is the pin on the any-port policy: a server that accepted only 80 and 443
    would answer this request with an error. The policy's reasoning is in
    `docs/Modules.md`, next to the rule.
    """
    if doh_port in (80, 443):
        fail(f"{label}: the fixture was given port {doh_port}, so the any-port policy was not exercised")
    answers = {response.get("id"): response for response in normalized}
    structured = ((answers.get(DOH_AT_CAP_ID) or {}).get("result") or {}).get("structuredContent") or {}
    if structured.get("status") != "ok":
        fail(f"{label}: the fixture on port {doh_port} returned {json.dumps(structured)[:200]}, expected a completed request")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--live-trace", metavar="DESTINATION", help="also assert a real trace succeeds on both servers (CI uses 127.0.0.1)")
    args = parser.parse_args()

    doh_fixture = start_doh_fixture()
    tls_fixture = start_tls_dribble()
    reset_fixture = start_reset_fixture()
    tls_reset_fixture = None
    try:
        with tempfile.TemporaryDirectory() as temporary:
            workdir = Path(temporary)
            (workdir / "empty").mkdir()
            (workdir / "python").mkdir()
            (workdir / "python" / "sitecustomize.py").write_text(PYTHON_PROBE_STUB, encoding="utf-8")
            (workdir / "node-probe-stub.cjs").write_text(NODE_PROBE_STUB, encoding="utf-8")
            (workdir / "peer-python").mkdir()
            (workdir / "peer-python" / "sitecustomize.py").write_text(PEER_PYTHON_STUB, encoding="utf-8")
            (workdir / "peer-node.cjs").write_text(PEER_NODE_STUB, encoding="utf-8")
            tls_reset_fixture = start_tls_reset_fixture()
            doh_port = doh_fixture.server_address[1]
            check_doh_lists()
            check_public_numeric_spelling()

            expected = run_server(PYTHON_SERVER, workdir, "server/index.py", doh_fixture)
            if NODE_SERVER is None:
                fail("node was not found on PATH")
            else:
                answered = run_server(NODE_SERVER, workdir, "server/index.js", doh_fixture)
                compare(expected, answered)
                check_doh_any_port("server/index.js", answered, doh_port)
            check_doh_any_port("server/index.py", expected, doh_port)

            check_doh_blocks("server/index.py", PYTHON_SERVER, workdir, doh_port)
            check_fixture_scope("server/index.py", PYTHON_SERVER, workdir, doh_port)
            check_mapped_fixture("server/index.py", PYTHON_SERVER, workdir, doh_port)
            check_hostile_doh_urls(workdir, doh_port, doh_fixture)
            check_doh_stall("server/index.py", PYTHON_SERVER, workdir, doh_port)
            check_doh_peer_check("server/index.py", PYTHON_SERVER, workdir, doh_port, doh_fixture)
            check_python_checked_address("server/index.py", PYTHON_SERVER, workdir, doh_port)
            check_doh_fallback("server/index.py", PYTHON_SERVER, workdir, doh_port)
            check_doh_tls_stall("server/index.py", PYTHON_SERVER, workdir, tls_fixture)
            check_doh_reset("server/index.py", PYTHON_SERVER, workdir, reset_fixture)
            check_doh_tls_reset("server/index.py", PYTHON_SERVER, workdir, tls_reset_fixture)
            if NODE_SERVER is not None:
                check_doh_blocks("server/index.js", NODE_SERVER, workdir, doh_port)
                check_fixture_scope("server/index.js", NODE_SERVER, workdir, doh_port)
                check_mapped_fixture("server/index.js", NODE_SERVER, workdir, doh_port)
                check_doh_stall("server/index.js", NODE_SERVER, workdir, doh_port)
                check_doh_peer_check("server/index.js", NODE_SERVER, workdir, doh_port, doh_fixture)
                check_doh_fallback("server/index.js", NODE_SERVER, workdir, doh_port)
                check_doh_tls_stall("server/index.js", NODE_SERVER, workdir, tls_fixture)
                check_doh_reset("server/index.js", NODE_SERVER, workdir, reset_fixture)
                check_doh_tls_reset("server/index.js", NODE_SERVER, workdir, tls_reset_fixture)
            check_doh_literal("server/index.py", PYTHON_SERVER, workdir, doh_port)
            if NODE_SERVER is not None:
                check_doh_literal("server/index.js", NODE_SERVER, workdir, doh_port)
    finally:
        doh_fixture.shutdown()
        doh_fixture.server_close()
        tls_fixture.shutdown()
        tls_fixture.server_close()
        reset_fixture.shutdown()
        reset_fixture.server_close()
        if tls_reset_fixture is not None:
            tls_reset_fixture.shutdown()
            tls_reset_fixture.server_close()

    if args.live_trace:
        live_trace(args.live_trace)

    if failures:
        sys.exit(f"{len(failures)} conformance check(s) failed")

    print("Python and Node servers answer identically")


if __name__ == "__main__":
    main()
