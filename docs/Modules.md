# Diagnostic Tools

The project ships two MCP servers that expose the **same five tools**. There is no
SwiftUI application, WARP module, DNSSEC module or resolver benchmark in this
repository — see [Planned tools](#planned-tools-not-implemented).

| Server | Runtime | Entry point | Dependencies |
|---|---|---|---|
| Node | Node.js 18+, ES module | `server/index.js` | none — `node:child_process`, `node:dns`, `node:net`, `node:url` only |
| Python | Python 3.8+ | `server/index.py` | none — standard library only |

Both implement JSON-RPC 2.0 over newline-delimited stdio (`initialize`, `ping`,
`tools/list`, `tools/call`); see [Architecture](./Architecture.md) for the transport
details. Every response is JSON-RPC and stdout carries nothing else; the servers
make no logging calls, so stderr stays empty unless startup fails.

## Tool summary

| Tool | Arguments | Result status values |
|---|---|---|
| `dns_check` | `domain` (string, required) | `ok`, `error` |
| `doh_test` | `url` (HTTP(S) URL, required) | `ok`, `error` |
| `trace_route` | `destination` (host or IP, required) | `ok`, `error`, `unavailable` |
| `health_score` | none | `healthy`, `degraded` |
| `export_results` | `format` (`json`\|`csv`), `results` (object) | `ok` |

All results carry `tool` and an ISO-8601 `timestamp` in UTC with milliseconds, for
example `2026-11-24T23:10:02.578Z`. Both servers emit that same shape;
`Tools/check-conformance.py` and `Tools/test_parity.py` assert the format instead of
ignoring the field.

---

## dns_check

Resolves a domain to IPv4 and IPv6 addresses.

- **Node:** `dns.promises.lookup` with `all` returns both families in one answer, the
  same `getaddrinfo` call Python makes; addresses are de-duplicated and sorted.
- **Python:** `socket.getaddrinfo` returns all address families.
- **Both:** addresses are de-duplicated and sorted, so the two servers report the same
  order and `Tools/test_parity.py` checks every list against a sorted copy of itself.
- **Both:** a Unicode domain is converted to ASCII before resolution. Case is lowered and
  the name is NFC-normalised first, then Python's `idna` codec (IDNA2003) and Node's
  `domainToASCII` (UTS#46) encode it. Most names come out the same (`münchen.test` is
  `xn--mnchen-3ya.test` on both), but the two standards map a few characters differently:
  `faß.test` is `fass.test` in Python and `xn--fa-hia.test` in Node, and `ς.test` is
  `xn--4xa.test` and `xn--3xa.test`. Each server reports the name it resolved. A name that
  needed conversion but is not a valid hostname (empty label, a label over 63 characters,
  a leading or trailing hyphen) is refused with `domain is not a valid hostname` and the
  name as typed, before any lookup. A plain ASCII name still goes to the resolver; if the
  resolver rejects it and the labels are malformed (an empty label, one over 63
  characters), both servers report the same `domain is not a valid hostname` result
  instead of the resolver's own wording, which differs between the two runtimes.
- Resolution is the system resolver's and carries no deadline of its own: a resolver that
  never answers holds the call for that resolver's timeout. The lever is the same one
  `doh_test` documents below — glibc's `RES_OPTIONS`, where `RES_OPTIONS=timeout:2
  attempts:1` caps the wait at about two seconds — and Windows and macOS have no
  equivalent, so there the resolver's default stands.

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call",
 "params":{"name":"dns_check","arguments":{"domain":"example.com"}}}
```

```json
{"tool":"dns_check","domain":"example.com","status":"ok",
 "addresses":["93.184.215.14"],"timestamp":"2026-11-24T23:10:02.578Z"}
```

A domain that resolves nothing returns `"status": "error"` with the shared error
`domain does not resolve`; the resolver's own wording (`queryA ENOTFOUND …` from c-ares,
`Name or service not known` from `getaddrinfo`) depends on the runtime and platform, so it
is not reported. A literal IPv4 or IPv6 address is its own answer on both servers, without
a DNS query — `0.0.0.0`, `127.0.0.1` and `::1` all report `ok`, an IPv6 literal in
canonical form (`2001:DB8::1` is reported as `2001:db8::1`). Both servers consult the hosts
file before DNS, as the system resolver does, so `localhost` and a hosts-file alias resolve
on both.
Only A/AAAA lookups are performed — MX, NS, SOA and TXT records are not queried.

## doh_test

Sends a GET request to a caller-supplied DNS-over-HTTPS endpoint.

- Accepts `http` and `https` only; URLs containing credentials are rejected.
- A URL containing a raw control character (NUL, tab, newline, any C0 control or DEL) is
  rejected with `url must be a valid HTTP(S) URL` rather than stripped or percent-encoded,
  and so is a port that is not a number or is above 65535. A backslash, or an IPv6 zone id
  (`[fe80::1%25eth0]`), is rejected the same way: the WHATWG parser Node uses would read a
  backslash as a path separator, and Python's resolver would read a zone id as part of the
  address, so neither is accepted as a spelling of a host.
- Legacy numeric IPv4 spellings are canonicalised before the address is judged: decimal
  (`2130706433`), octal (`0177.0.0.1`), hex (`0x7f000001`, where a bare `0x` part counts as
  zero in `127.0x.0.1`), one to four parts with the last filling the remaining bytes
  (`127.1`), and one optional trailing dot. Node's URL parser already does this and Python
  does the same arithmetic, so both refuse the spelling as the private address it names
  rather than leaving it to the platform's resolver.
- Sends `Accept: application/dns-json`, `Accept-Encoding: identity` and
  `User-Agent: Cloudflare-Diagnostic-Tool/1.0`.
- 5 second deadline by default (`CNDT_DOH_TIMEOUT_MS`, see [Timeouts](#timeouts); the
  message below names the configured value) over the connection, the TLS handshake an
  `https` target makes, the
  status line, the headers and the body. It starts once the name is resolved, because
  resolution is the system resolver's to bound, as it is for `dns_check`: `getaddrinfo` and
  `dns.lookup` have no timeout of their own, so a resolver that never answers can hold the
  call for the resolver's own timeout. That is
  the price of the peer check below, which no longer needs a resolver thread to stop
  waiting for. A deployment that wants the bound tighter sets it on the resolver rather
  than in the server: glibc honours `RES_OPTIONS`, and both servers inherit it because
  both reach the resolver through `getaddrinfo`, as does `dns_check`.
  `RES_OPTIONS=timeout:2 attempts:1` caps the wait at about two seconds; the total is the
  timeout times the attempts, so `timeout:1` alone still waits two of them. Windows and
  macOS have no equivalent lever, so there the resolver's default is the bound. Everything
  after the lookup is inside the five seconds: Python gives each
  stage the time left and closes the socket when the deadline passes, and Node aborts the
  request on its signal. An endpoint that drips a byte at a time — handshake, header or
  body — therefore cannot hold the synchronous server open, and a connect that outlives the
  deadline, a handshake that never finishes and a stalled body all come back as the shared
  `DoH request exceeded 5 seconds`. `Tools/check-conformance.py` asserts the handshake case
  on both servers, since it is the one stage no dripped header or body reaches. The body is
  parsed as JSON; a non-JSON body is returned as a `raw` string, and both servers keep
  at most the first 4096 characters of it. A body nesting objects or arrays more than 100
  levels deep is not parsed either: it comes back as that same `raw` text, so a hostile
  endpoint cannot exhaust the parser's stack, and both servers answer such a body
  identically. A body that stops before it is complete — a `Content-Length` it does not
  fill, a chunked stream that ends before its last chunk, or a connection the peer resets
  with the body unfinished — is a failed request rather than a short success: both servers
  return `DoH response ended before its body was complete`, so a reset cannot surface as
  the platform's own error on one of them. `Tools/check-conformance.py` serves a
  `Content-Length` body and a chunked one cut short from its loopback fixture, resets both
  from another, resets a third over TLS after a handshake the servers verify, and asserts
  the result on each server.
- A URL whose host is a loopback, private or link-local address is rejected with
  `url must not target a loopback, private or link-local address`. That covers
  `127.0.0.0/8`, `::1`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
  `100.64.0.0/10`, `169.254.0.0/16`, `fc00::/7`, `fe80::/10`, `0.0.0.0/8`, `::`,
  IPv4-mapped addresses and NAT64 (`64:ff9b::/96`, `64:ff9b:1::/48`). Addresses outside
  those ranges, including documentation
  addresses such as `192.0.2.9`, are eligible.
  An IP literal is judged before anything is dialed, and dialed as written rather than
  being sent to the resolver. A name is looked up before the request: one with no
  answer is a `domain does not resolve` tool result, and one whose every answer is blocked
  is refused before it connects. A name that also has a public answer is dialed, and the
  address it actually connects to is judged on the live socket before the request — or a
  TLS handshake — is written. That is the check the request is guaranteed by, so a name
  that answers with a private address only when the transport looks it up again (DNS
  rebinding) is refused there. Two consequences follow, and they are deliberate: such a
  mixed name may reach its public address, and the second lookup is bounded by the system
  resolver rather than the five second deadline. Dual-stack fallback is the transport's
  own — `socket.create_connection` walks every answer and Node's `autoSelectFamily` tries
  them — so a first answer with no route still reaches the next, and a failure after the
  TCP connect (a certificate error, say) is that request's result rather than a reason to
  dial another address. The Host header, and over TLS the certificate check, stay the
  URL's name. The request does not go through an environment proxy: a proxy dials the
  target itself, where this check cannot hold. Node opens a fresh connection for each
  request, so a socket pooled for the origin cannot carry it to an address that call did
  not choose. The check screens the address, not the port: a port the URL names is dialed
  on that address, and no port is refused. That is deliberate. A self-hosted resolver often
  serves DoH on 8443 or 8053, which is exactly the endpoint this tool gets pointed at, so an
  allowlist of 80 and 443 would refuse a real target; and it would close nothing, because
  the boundary is the address check — a URL that names a private address is refused whatever
  port it carries, and a caller who can name a public endpoint can open that port without
  this tool. `Tools/check-conformance.py` pins the choice: its request to the fixture on an
  ephemeral port has to complete, so a later change that restricted ports would fail there.
- A redirect is not followed and its body is not read: the 3xx comes back as a result
  carrying its `statusCode` and an empty `raw`, so an allowed endpoint cannot point the
  server at a private target, and a 3xx payload cannot reach the caller or stall the
  request. An HTTP 101 protocol switch also returns its status and an empty `raw`.
- `CNDT_DOH_TEST_ORIGIN=http://127.0.0.1:PORT` names the single origin the loopback
  fixtures the checks run against are reached at. It opens that origin only: the same
  origin with another scheme, host or port, and every other private address, is still
  refused. Leave it unset otherwise — a switch that disabled the address check would
  leave every private target reachable if it were ever set in a deployment.
- Both servers stop reading at 64 KiB. A larger body returns a normal result with
  `"status": "error"`, the HTTP `statusCode` and the message
  `DoH response exceeded 64 KiB limit` — a tool result rather than a JSON-RPC error,
  because the body size is the remote endpoint's choice.

```json
{"name":"doh_test","arguments":{"url":"https://cloudflare-dns.com/dns-query?name=example.com&type=A"}}
```

The result includes `statusCode` and the decoded `response`. The echoed `url` is the
string the client sent, unchanged — `https://host` keeps no trailing slash — on both
servers. The tool accepts HTTP(S) endpoints beyond Cloudflare. No address the request
connects to may match a blocked range, and redirects are not followed.

## trace_route

Runs the platform's traceroute: `traceroute`, falling back to `tracepath` on
Linux/macOS, passing `--` before the destination, and `tracert -d -h 15 -w 300` on
Windows.

- 20 second timeout by default (`CNDT_TRACE_TIMEOUT_MS`, see [Timeouts](#timeouts)),
  argv array (no shell), destination must contain no whitespace
  and must not start with `-`.
- `status: "unavailable"` when the platform's utility is missing.

Both servers run the tracer to completion and return the same fields: `returnCode` and
`output` (stdout, else stderr, else `No output captured`). A non-zero exit is
`status: "error"` with those same fields. If the utility exists but cannot run — a
timeout, or a binary that cannot be executed — the result is `status: "error"` with
`error` instead of a return code.

## health_score

A single TCP connect to `1.1.1.1:443` with a 3 second timeout by default
(`CNDT_HEALTH_TIMEOUT_MS`, see [Timeouts](#timeouts)) — it is a reachability
probe, not a composite score:

```json
{"tool":"health_score","score":95,"status":"healthy","reachable":true,"timestamp":"…"}
```

`95`/`healthy` when the connection succeeds, `64`/`degraded` when it fails. No DNS
latency, WARP status or location data feeds into this value.

## export_results

Formats a caller-supplied result object. It never writes files — the formatted text
is returned in `content`. See [Export](./Export.md).

---

## Timeouts

Each bound is read once at startup from the server's environment, in whole milliseconds:

| Variable | Bounds | Default |
| --- | --- | --- |
| `CNDT_DOH_TIMEOUT_MS` | `doh_test`, everything after the name is resolved | `5000` |
| `CNDT_TRACE_TIMEOUT_MS` | `trace_route`, the whole tracer run | `20000` |
| `CNDT_HEALTH_TIMEOUT_MS` | `health_score`, the TCP connect to `1.1.1.1:443` | `3000` |

Set them in the client config's `env` block beside `PYTHONUNBUFFERED`, for example
`"env": {"CNDT_TRACE_TIMEOUT_MS": "45000"}`. Both servers read a value the same way:
spaces and tabs around it are trimmed, an unset or blank value is the default, and anything
else must be ASCII digits from `100` to `120000`. A value outside that rule — `1.5`, `5s`,
`0`, `-1`, `200000` — keeps the default and writes one line to stderr, identical from both
servers, for example
`CNDT_DOH_TIMEOUT_MS ignored: expected whole milliseconds from 100 to 120000; using 5000`.
The server still starts, so a typo cannot take the tools away, and no value means "no
timeout". The DoH message names the configured value: `2500` reports
`DoH request exceeded 2.5 seconds` on both servers.

On Windows, `tracert -d -h 15 -w 300` can take about 14 seconds on its own, so a trace
timeout below that may end a run that would have completed. The Node server runs the
tracer synchronously, so a longer trace timeout also holds later requests in the session
for that long. `Tools/test_timeout_config.py` holds the two parsers to each other and
checks that a short DoH and trace timeout really end a stalled call on both servers.

## Behavioural differences between the two servers

Both servers accept the same requests and return the same result shape, and no result
field differs between them: `doh_test` echoes the URL as supplied, `dns_check`
de-duplicates and sorts addresses, `timestamp` has one format, and `trace_route` reports
`returnCode`/`output` or `error` the same way on both.

Two differences remain in values the servers produce themselves:

| Area | Node | Python |
|---|---|---|
| `format: json` holding a float | `JSON.stringify`, so `1.0` renders as `1` and `1e16` as `10000000000000000` | `json.dumps`, so `1.0` renders as `1.0` and `1e16` as `1e+16` |
| `dns_check` with `ß` or `ς` | UTS#46: `xn--fa-hia.test`, `xn--3xa.test` | IDNA2003: `fass.test`, `xn--4xa.test` |

The JSON one is the document `export_results` returns for `format: json`: a float
written as `1.0` in Python is `1` in Node. Node also parses every request number as a
double, so an integer above 2^53 has lost precision before a tool sees it. The CSV form
matches on both servers cell for cell, nested objects included — see
[Export](./Export.md). The IDNA difference is described under [`dns_check`](#dns_check).

Error text a failed call passes through from the resolver, the DoH endpoint or the
operating system is returned verbatim, so it differs between the runtimes and the parity
corpus only compares failures it can make deterministic.

## Planned tools (not implemented)

The following appeared in earlier versions of this documentation and have **no code
in the repository**: DNSSEC validation, resolver benchmarking, WARP diagnostics,
MX/NS/SOA queries, Cloudflare API/WAF/Radar/Zero Trust integration, plugin manifests
and a composite health score. They are tracked as future work in
[docs/ROADMAP.md](./ROADMAP.md) and are not available from either server.
