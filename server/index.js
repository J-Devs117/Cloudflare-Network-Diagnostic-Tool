#!/usr/bin/env node

/** Cloudflare network diagnostics over newline-delimited JSON-RPC on stdio. */
import { spawnSync } from 'node:child_process';
import dns from 'node:dns';
import http from 'node:http';
import https from 'node:https';
import net from 'node:net';
import { domainToASCII, pathToFileURL } from 'node:url';
import { Worker } from 'node:worker_threads';

const PROTOCOL_VERSION = '2024-11-05';
// The only version this server speaks. `initialize` echoes it when a client asks for it
// and answers with it for anything else, so a client is never told a version the server
// cannot speak.
const SUPPORTED_PROTOCOL_VERSIONS = new Set([PROTOCOL_VERSION]);
const TRACE_TIMEOUT_MS = 20000;
const MAX_DOH_BYTES = 65536;
const MAX_RAW_CHARS = 4096;
// A `CNDT_DEBUG` line is escaped and capped, so remote text stays one short ASCII line;
// the same bound as server/index.py.
const MAX_DEBUG_CHARS = 1024;
// One request line, in UTF-8 bytes. A client that never sends a newline would otherwise
// grow the line buffer until the process runs out of memory.
const MAX_REQUEST_LINE = 1 << 20;
// One message, and the same string in server/index.py, for a line past that cap.
const REQUEST_LINE_MESSAGE = 'request line exceeded 1 MiB limit';
// Depth either server will parse. Past it a body is answered as raw text instead, so a
// deeply nested document cannot exhaust the parser's stack (both servers cap it, so the
// same body gets the same answer).
const MAX_DOH_JSON_DEPTH = 100;
// The whole request, connect and headers included; the same deadline server/index.py runs.
const DOH_TIMEOUT_MS = 5000;
// One message, and the same string in server/index.py, for a request over its deadline.
const dohTimeoutMessage = () => `DoH request exceeded ${DOH_TIMEOUT_MS / 1000} seconds`;
// A body that stops before it is complete: a Content-Length it does not fill, a chunked
// stream that ends before its last chunk, or a connection the peer resets with the body
// unfinished. The stream leaves `complete` false for each; the shared message says what
// happened and matches server/index.py.
const DOH_INCOMPLETE_MESSAGE = 'DoH response ended before its body was complete';
// Every request that never completed is answered with this one message. The stream's own
// text names the endpoint, the certificate and the platform: detail for an operator, not
// for a caller.
const DOH_REQUEST_FAILED_MESSAGE = 'Request failed';

// A timer that fired, a socket the guard closed, a lookup raced against the deadline and
// a stream destroyed by the abort all mean the same thing: the deadline ended the request,
// not the endpoint.
const dohTimedOut = (error, signal) =>
  signal.aborted ||
  ['TimeoutError', 'AbortError'].includes(error?.name) ||
  error?.code === 'ABORT_ERR' ||
  error?.message === dohTimeoutMessage();
const timestamp = () => new Date().toISOString();
const DNS_INVALID = 'domain is not a valid hostname';
// c-ares words "no addresses" as `queryA ENOTFOUND …` where Python's getaddrinfo says
// "Name or service not known", so both servers report this one message instead.
const DNS_NO_ANSWER = 'domain does not resolve';
// A cell a spreadsheet would evaluate as a formula starts with one of these. The payload
// is caller-supplied, so an export opened in Excel or LibreOffice must not run it
// (CWE-1236); both servers prefix the same apostrophe so the documents stay identical.
const FORMULA_PREFIXES = ['=', '+', '-', '@', '\t', '\r'];
const csvText = (text) => (FORMULA_PREFIXES.some((prefix) => text.startsWith(prefix)) ? `'${text}` : text);

// Where a caller-supplied URL must not lead: loopback, RFC1918/ULA private, link-local,
// "this network", CGNAT, IPv4-mapped and NAT64 addresses. Listed explicitly, and mirrored
// in server/index.py, so both servers refuse exactly the same targets (CWE-918).
const BLOCKED_DOH_RANGES = [
  ['0.0.0.0', 8, 'ipv4'],
  ['10.0.0.0', 8, 'ipv4'],
  ['100.64.0.0', 10, 'ipv4'],
  ['127.0.0.0', 8, 'ipv4'],
  ['169.254.0.0', 16, 'ipv4'],
  ['172.16.0.0', 12, 'ipv4'],
  ['192.168.0.0', 16, 'ipv4'],
  ['::', 128, 'ipv6'],
  ['::1', 128, 'ipv6'],
  ['::ffff:0:0', 96, 'ipv6'],
  ['64:ff9b::', 96, 'ipv6'],
  ['64:ff9b:1::', 48, 'ipv6'],
  ['fc00::', 7, 'ipv6'],
  ['fe80::', 10, 'ipv6'],
];
// One list per family: `BlockList` matches an IPv6 subnet against an IPv4 `check(…,
// 'ipv4')`, so the IPv4-mapped range (`::ffff:0:0/96`) in a shared list refused every
// IPv4 target, public ones included.
const blockedDohV4 = new net.BlockList();
const blockedDohV6 = new net.BlockList();
for (const [address, prefix, family] of BLOCKED_DOH_RANGES) {
  (family === 'ipv4' ? blockedDohV4 : blockedDohV6).addSubnet(address, prefix, family);
}
const DOH_BLOCKED_MESSAGE = 'url must not target a loopback, private or link-local address';

const isBlockedDohAddress = (address) => {
  const family = net.isIP(address);
  // An address `net.isIP` cannot read is refused rather than guessed at.
  if (family === 0) return true;
  return family === 4 ? blockedDohV4.check(address, 'ipv4') : blockedDohV6.check(address, 'ipv6');
};

// How deeply brackets nest in `text`, counting only outside string literals. A document
// nested past this is not parsed: an endpoint chooses the body, and a recursive parse of
// it is a stack that a remote answer can spend. Measuring first keeps both servers on the
// same answer for the same body, rather than on each parser's own recursion limit.
const jsonBracketDepth = (text) => {
  let depth = 0;
  let deepest = 0;
  let inString = false;
  let escaped = false;
  for (const ch of text) {
    if (inString) {
      if (escaped) escaped = false;
      else if (ch === '\\') escaped = true;
      else if (ch === '"') inString = false;
    } else if (ch === '"') {
      inString = true;
    } else if (ch === '[' || ch === '{') {
      depth += 1;
      if (depth > deepest) {
        deepest = depth;
        if (deepest > MAX_DOH_JSON_DEPTH) return deepest;
      }
    } else if (ch === ']' || ch === '}') {
      depth -= 1;
    }
  }
  return deepest;
};

// `slice` counts UTF-16 units, so it can cut an emoji in half and leave an unpaired
// surrogate where Python, slicing a str by code point, keeps the whole character at the
// same count. Truncating by code point keeps both servers' `raw` text identical.
const truncateRaw = (text) => Array.from(text).slice(0, MAX_RAW_CHARS).join('');

// The decoded body as JSON, or `{"raw": …}` when it is not JSON we will parse. Nesting
// past `MAX_DOH_JSON_DEPTH` is refused above, so the catch below covers only text that is
// not valid JSON.
const parseDohBody = (text) => {
  if (jsonBracketDepth(text) > MAX_DOH_JSON_DEPTH) return { raw: truncateRaw(text) };
  try {
    return JSON.parse(text);
  } catch {
    return { raw: truncateRaw(text) };
  }
};

// The one origin a loopback test fixture may be reached at, or null. Naming one origin is
// the point: a switch that turned the check off would leave every private target
// reachable whenever a deployment's environment happened to carry it, while this one
// still refuses a different scheme, host or port, and every other private address. A
// value that is not an HTTP(S) origin without credentials grants nothing, and so does one
// named outside a test run: the switch also requires CNDT_ENV=test.
const dohTestOrigin = () => {
  // Test-only: an origin named in a deployment's environment must grant nothing unless
  // that deployment also says it is a test run.
  if ((process.env.CNDT_ENV || '').trim() !== 'test') return null;
  const raw = (process.env.CNDT_DOH_TEST_ORIGIN || '').trim();
  if (!raw) return null;
  try {
    const origin = new URL(raw);
    if (!['http:', 'https:'].includes(origin.protocol) || origin.username || origin.password) return null;
    return origin.origin;
  } catch {
    return null;
  }
};

// A target the request must not reach. Thrown rather than returned, because a refused
// target is a protocol error like a refused literal, while a request that never completed
// is a tool result.
class BlockedDoHTarget extends TypeError {}

// The addresses a name has, or an empty list when it does not resolve. This lookup runs
// before the request only to refuse a name whose every answer is one the tool must not
// reach; the transport looks the name up again when it connects, and the address that
// actually connects is the one checked before anything is written (`requestDoh`).
// `dns.lookup` has no timeout of its own, so resolution is bounded by the system resolver,
// as `dns_check` is: the request's five seconds start after it (docs/Modules.md).
const lookupDoh = async (host) => {
  try {
    const answers = await dns.promises.lookup(host, { all: true, verbatim: true });
    return answers.map((answer) => answer.address);
  } catch {
    return [];
  }
};

// The address an established socket reached, without IPv4-mapped framing, or null when the
// socket has none.
const socketPeer = (socket) => {
  const address = socket.remoteAddress;
  if (!address) return null;
  return address.startsWith('::ffff:') ? address.slice(7) : address;
};

// The addresses a name may be dialed at: the resolver's answers with every blocked one
// removed, so a refused address is never connected to at all. The transport still connects
// as it always does — `autoSelectFamily` tries each answer left, so a dual-stack name whose
// first answer has no route still reaches the next — and the peer is checked again on the
// connected socket before the request is written, so a name that answers differently a
// moment later (DNS rebinding) cannot reach a private target. Without the filter the TLS
// handshake had already started when the peer check ran, so a refused address still
// received a ClientHello carrying the URL's name.
const dohLookup = (fixture) => (hostname, options, callback) => {
  dns.lookup(hostname, { ...options, all: true }, (error, answers) => {
    if (error) return callback(error);
    const usable = fixture ? answers : answers.filter((answer) => !isBlockedDohAddress(answer.address));
    if (!usable.length) {
      const blocked = new BlockedDoHTarget(DOH_BLOCKED_MESSAGE);
      // Named so the catch below can tell a refused answer from a resolver failure.
      blocked.code = 'EBLOCKED_DOH_TARGET';
      return callback(blocked);
    }
    // `autoSelectFamily` asks for every answer; a lookup that asked for one gets the first.
    if (options?.all) return callback(null, usable);
    return callback(null, usable[0].address, usable[0].family);
  });
};

// One request, judged on the address it is allowed to reach and again on the address it
// reached. Node keeps the URL's name for the Host header and the certificate check. The
// signal covers connect, status line, headers and body, and a redirect is never followed,
// so the 3xx comes back as the result.
const requestDoh = (url, fixture, signal) => new Promise((resolve, reject) => {
  const transport = url.protocol === 'https:' ? https : http;
  const hostname = url.hostname.replace(/^\[|\]$/g, '');
  const request = transport.request({
    hostname,
    port: url.port || undefined,
    path: `${url.pathname || '/'}${url.search}`,
    method: 'GET',
    headers: { Accept: 'application/dns-json', 'Accept-Encoding': 'identity', 'User-Agent': 'Cloudflare-Diagnostic-Tool/1.0' },
    signal,
    // A fresh connection: a socket the agent pooled for this origin could otherwise carry
    // the request to an address this call did not choose.
    agent: false,
    // The dial may only use an answer this check allows; the socket check below remains the
    // backstop for a name that answers differently a moment later.
    lookup: dohLookup(fixture),
    // Node 18.13 and later, the two versions CI runs: the transport tries every resolved
    // address itself, rather than this code walking a list and deciding when to retry.
    autoSelectFamily: true,
  }, resolve);
  request.on('socket', (socket) => {
    socket.once('connect', () => {
      const peer = socketPeer(socket);
      if (!fixture && peer && isBlockedDohAddress(peer)) {
        // Refuse the address that answered, before Node flushes the request to it.
        socket.destroy();
        reject(new BlockedDoHTarget(DOH_BLOCKED_MESSAGE));
      }
    });
  });
  request.on('upgrade', (response, socket) => {
    socket.destroy();
    resolve(response);
  });
  request.on('error', reject);
  request.end();
});
// The same ASCII label rules the Python server applies, so both refuse the same names:
// before resolution for a converted name, and on a resolver rejection for an ASCII one.
const validHostname = (name) =>
  name.length <= 253 &&
  /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*\.?$/.test(name);
const log = (...args) => console.error(...args);

// `CNDT_DEBUG` lines are written by one worker thread: `console.error` writes a pipe
// synchronously on Windows and a terminal synchronously on POSIX, so a stalled stderr
// reader would hold the reply. Only one line is in flight; a line arriving while the
// previous write is pending is dropped, as Python's `write_debug()` does. The worker is
// not referenced, so a blocked write cannot keep the process alive at EOF.
const DEBUG_LOG_WAIT_MS = 500;
const DEBUG_WRITER_SOURCE = `
const fs = require('node:fs');
const { parentPort } = require('node:worker_threads');
parentPort.on('message', (line) => {
  try { fs.writeSync(2, line); } catch {}
  parentPort.postMessage(true);
});
`;
let debugWorker = null;
let debugWorkerFailed = false;
let debugPending = false;
let debugWaiters = [];

const writeDebug = (line) => {
  if (debugPending || debugWorkerFailed) return;
  if (debugWorker === null) {
    try {
      const worker = new Worker(DEBUG_WRITER_SOURCE, { eval: true });
      const finish = () => {
        debugPending = false;
        for (const resolve of debugWaiters.splice(0)) resolve();
      };
      worker.on('message', finish);
      worker.on('error', () => {
        debugWorkerFailed = true;
        debugWorker = null;
        finish();
      });
      worker.on('exit', () => {
        debugWorker = null;
        finish();
      });
      worker.unref();
      debugWorker = worker;
    } catch {
      debugWorkerFailed = true;
      return;
    }
  }
  debugPending = true;
  try {
    debugWorker.postMessage(`${line}\n`);
  } catch {
    debugPending = false;
  }
};

// At EOF a pending line gets a short time to land on a normal stderr; after that the
// unreferenced worker cannot hold the process open.
const waitForDebug = () => {
  if (!debugPending) return Promise.resolve();
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, DEBUG_LOG_WAIT_MS);
    debugWaiters.push(() => {
      clearTimeout(timer);
      resolve();
    });
  });
};

// `getaddrinfo` hands back an IPv6 literal in canonical form (`2001:db8::1` for
// `2001:DB8::1`); `net.isIP` and `lookup` echo what was typed, so the URL host serialiser
// applies the same compression and lowercasing.
const canonicalAddress = (address) => {
  if (net.isIP(address) !== 6) return address;
  try {
    return new URL(`http://[${address}]/`).hostname.slice(1, -1);
  } catch {
    return address;
  }
};

// Windows ships tracert rather than traceroute. -d skips reverse DNS and -h/-w
// bound a full run well inside the timeout.
const traceCandidates = (platform = process.platform) => (platform === 'win32'
  ? [['tracert', ['-d', '-h', '15', '-w', '300']]]
  : [['traceroute', ['--']], ['tracepath', ['--']]]);

const isDirectExecution = () => {
  const argv1 = process.argv[1];
  if (!argv1) return false;
  try {
    return import.meta.url === pathToFileURL(argv1).href;
  } catch {
    return false;
  }
};

class DiagnosticServer {
  constructor() {
    this.version = '1.0.2';
    this.name = 'Cloudflare Network Diagnostic Tool';
    this.tools = {
      dns_check: {
        description: 'Resolve IPv4 and IPv6 addresses for a domain.',
        inputSchema: { type: 'object', properties: { domain: { type: 'string', description: 'Domain name to resolve' } }, required: ['domain'], additionalProperties: false },
        run: (args) => this.dnsCheck(args.domain),
      },
      doh_test: {
        description: 'Send a request to a DNS-over-HTTPS endpoint.',
        inputSchema: { type: 'object', properties: { url: { type: 'string', format: 'uri', description: 'HTTP(S) DoH endpoint URL' } }, required: ['url'], additionalProperties: false },
        run: (args) => this.dohTest(args.url),
      },
      trace_route: {
        description: 'Run traceroute or tracepath to a destination when available.',
        inputSchema: { type: 'object', properties: { destination: { type: 'string', description: 'Host or IP address' } }, required: ['destination'], additionalProperties: false },
        run: (args) => this.traceRoute(args.destination),
      },
      health_score: {
        description: 'Check TCP connectivity to Cloudflare DNS and return a basic health result.',
        inputSchema: { type: 'object', properties: {}, additionalProperties: false },
        run: () => this.healthScore(),
      },
      export_results: {
        description: 'Format diagnostic results as JSON or CSV.',
        inputSchema: { type: 'object', properties: { format: { type: 'string', enum: ['json', 'csv'] }, results: { type: 'object', description: 'Diagnostic payload to export' } }, additionalProperties: false },
        run: (args) => this.exportResults(args.format, args.results),
      },
    };
  }

  async dnsCheck(domain) {
    if (typeof domain !== 'string' || !domain.trim()) throw new TypeError('domain must be a non-empty string');
    const typed = domain.trim();
    let host = typed;
    if (/[^\x00-\x7F]/.test(host)) {
      // domainToASCII is UTS#46 where Python's idna codec is IDNA2003: case and NFC are
      // normalised here so both start from the same name, but a few characters still
      // encode differently (ß, final sigma) — docs/Modules.md lists them.
      const normalized = host.normalize('NFC').toLowerCase();
      host = domainToASCII(normalized) || normalized;
      if (!validHostname(host)) {
        return { tool: 'dns_check', domain: typed, status: 'error', addresses: [], error: DNS_INVALID, timestamp: timestamp() };
      }
    }
    // A literal address is its own answer, the way Python's getaddrinfo returns it.
    if (net.isIP(host)) {
      return { tool: 'dns_check', domain: host, status: 'ok', addresses: [canonicalAddress(host)], timestamp: timestamp() };
    }
    // `lookup` is the getaddrinfo call Python's `socket.getaddrinfo` makes: the hosts file
    // first, then DNS, with both families in one answer. `resolve4`/`resolve6` only ask
    // DNS, so they could not answer a hosts-file name such as `localhost`.
    let addresses = [];
    try {
      const answers = await dns.promises.lookup(host, { all: true, verbatim: true });
      // Sorted and de-duplicated like the Python server, so both report one order.
      addresses = [...new Set(answers.map((answer) => canonicalAddress(answer.address)))].sort();
    } catch {
      // Not found, a name the resolver refuses — a synchronous throw for a NUL byte is
      // caught here too — or a resolver failure: Python's `OSError` branch, same outcome.
    }
    // c-ares rejects a malformed label with a code and message of its own; report the
    // shared message instead, the same one Python gives for the same name.
    if (!addresses.length && !validHostname(host)) {
      return { tool: 'dns_check', domain: host, status: 'error', addresses: [], error: DNS_INVALID, timestamp: timestamp() };
    }
    return { tool: 'dns_check', domain: host, status: addresses.length ? 'ok' : 'error', addresses, ...(addresses.length ? {} : { error: DNS_NO_ANSWER }), timestamp: timestamp() };
  }

  async dohTest(input) {
    // A raw control character or a backslash is refused before parsing. `new URL` drops
    // tab and newline, percent-encodes the rest, and treats a backslash as a path
    // separator, so `http://127.0.0.1\\x` became a loopback URL here while Python's
    // parser refused it. Neither server accepts either character.
    if (typeof input === 'string' && (/[\x00-\x1F\x7F]/.test(input) || input.includes('\\'))) {
      throw new TypeError('url must be a valid HTTP(S) URL');
    }
    // `url` is the parsed form used for the request only. Results echo `input` verbatim,
    // as the Python server does: `url.toString()` adds a path slash and normalises the
    // host, so the same request produced two different `url` values.
    let url;
    try {
      url = new URL(input);
    } catch {
      throw new TypeError('url must be a valid HTTP(S) URL');
    }
    if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password) {
      throw new TypeError('url must use HTTP or HTTPS and must not contain credentials');
    }
    // `new URL` already refuses a non-numeric or out-of-range port, which Python now does
    // too.
    const host = url.hostname.replace(/^\[|\]$/g, '');
    const fixture = url.origin === dohTestOrigin();
    if (net.isIP(host)) {
      // A literal is judged before dialing: nothing has to connect to know where it leads,
      // and a refused one is never dialed at all.
      if (!fixture && isBlockedDohAddress(host)) throw new TypeError(DOH_BLOCKED_MESSAGE);
    } else {
      const answers = await lookupDoh(host);
      if (!answers.length) {
        // Nothing to dial: the shared message rather than the resolver's own wording.
        return { tool: 'doh_test', url: input, status: 'error', error: DNS_NO_ANSWER, timestamp: timestamp() };
      }
      // A name with nothing but blocked answers is refused before it is dialed. One that
      // also has a public answer is dialed, and the address it reaches is checked before
      // the request is written (`requestDoh`): that check is the guarantee, this is what
      // refuses `localhost` and the other private-only names (docs/Modules.md).
      if (!fixture && answers.every(isBlockedDohAddress)) throw new TypeError(DOH_BLOCKED_MESSAGE);
    }
    // One deadline for everything after the lookup: resolution is the system resolver's to
    // bound, and this covers the connect, the status line, the headers and the body. A 3xx
    // is returned as the result instead of being followed, so an allowed endpoint cannot
    // redirect the server at a private target; Python does the same.
    const signal = AbortSignal.timeout(DOH_TIMEOUT_MS);
    let response;
    try {
      response = await requestDoh(url, fixture, signal);
      if (response.statusCode === 101 || (response.statusCode >= 300 && response.statusCode < 400)) {
        // Report protocol switches and redirects with their status and an empty body.
        // Neither an upgraded stream nor a 3xx body can stall the request.
        response.destroy();
        return { tool: 'doh_test', url: input, status: 'error', statusCode: response.statusCode, response: { raw: '' }, timestamp: timestamp() };
      }
      // Stop reading at the cap so a remote endpoint cannot make this process
      // buffer an unbounded body; the over-cap case is a tool result, not a
      // protocol error, the same way a timeout is.
      const chunks = [];
      let size = 0;
      for await (const chunk of response) {
        size += chunk.length;
        if (size > MAX_DOH_BYTES) {
          response.destroy();
          return { tool: 'doh_test', url: input, status: 'error', statusCode: response.statusCode, error: 'DoH response exceeded 64 KiB limit', timestamp: timestamp() };
        }
        chunks.push(chunk);
      }
      const body = Buffer.concat(chunks, size).toString('utf8');
      const ok = response.statusCode >= 200 && response.statusCode < 300;
      return { tool: 'doh_test', url: input, status: ok ? 'ok' : 'error', statusCode: response.statusCode, response: parseDohBody(body), timestamp: timestamp() };
    } catch (error) {
      if (error instanceof BlockedDoHTarget || error?.code === 'EBLOCKED_DOH_TARGET') throw new BlockedDoHTarget(DOH_BLOCKED_MESSAGE);
      if (error?.code === 'ENOTFOUND' || (typeof error?.code === 'string' && error.code.startsWith('EAI_'))) {
        // The connection-time lookup failed: the shared message, not the resolver's wording.
        return { tool: 'doh_test', url: input, status: 'error', error: DNS_NO_ANSWER, timestamp: timestamp() };
      }
      if (dohTimedOut(error, signal)) {
        return { tool: 'doh_test', url: input, status: 'error', error: dohTimeoutMessage(), timestamp: timestamp() };
      }
      // A response whose body stopped early, or whose connection was reset while the body
      // was still arriving: the stream sees an incomplete message, so the result is a
      // failed request rather than the stream's own error.
      if (response && response.complete === false) {
        return { tool: 'doh_test', url: input, status: 'error', error: DOH_INCOMPLETE_MESSAGE, timestamp: timestamp() };
      }
      // The detail stays out of the caller's answer: it names the endpoint, the
      // certificate and the platform. CNDT_DEBUG puts it on stderr for an operator.
      if ((process.env.CNDT_DEBUG || '').trim()) {
        const detail = `doh_test: ${error?.name || 'Error'}: ${error?.message || error}`
          .replace(/[^\x20-\x7E]/g, (char) => `\\u${char.codePointAt(0).toString(16).padStart(4, '0')}`)
          .slice(0, MAX_DEBUG_CHARS);
        writeDebug(detail);
      }
      return { tool: 'doh_test', url: input, status: 'error', error: DOH_REQUEST_FAILED_MESSAGE, timestamp: timestamp() };
    }
  }

  async traceRoute(destination) {
    if (typeof destination !== 'string' || !destination.trim() || /[\s\0]/.test(destination) || destination.trim().startsWith('-')) {
      throw new TypeError("destination must be a non-empty host or IP without whitespace and must not start with '-'");
    }
    const target = destination.trim();
    for (const [command, fixedArgs] of traceCandidates()) {
      // spawnSync, not execFileSync: a non-zero exit is an outcome rather than an
      // exception, and both streams come back, so a completed trace carries the same
      // `returnCode` and `output` fields as the Python server's.
      const child = spawnSync(command, [...fixedArgs, target], { encoding: 'utf8', timeout: TRACE_TIMEOUT_MS, stdio: ['ignore', 'pipe', 'pipe'] });
      if (child.error) {
        if (child.error.code === 'ENOENT') continue;
        // The utility exists but could not run (timeout, permissions): no exit code.
        return { tool: 'trace_route', destination: target, status: 'error', error: child.error.message, timestamp: timestamp() };
      }
      const output = (child.stdout || '').trim() || (child.stderr || '').trim() || 'No output captured';
      return { tool: 'trace_route', destination: target, status: child.status === 0 ? 'ok' : 'error', returnCode: child.status, output, timestamp: timestamp() };
    }
    return { tool: 'trace_route', destination: target, status: 'unavailable', message: 'No traceroute, tracepath or tracert utility available on this system.', timestamp: timestamp() };
  }

  async healthScore() {
    const reachable = await new Promise((resolve) => {
      const socket = net.createConnection({ host: '1.1.1.1', port: 443, timeout: 3000 });
      socket.once('connect', () => { socket.destroy(); resolve(true); });
      socket.once('timeout', () => { socket.destroy(); resolve(false); });
      socket.once('error', () => resolve(false));
    });
    return { tool: 'health_score', score: reachable ? 95 : 64, status: reachable ? 'healthy' : 'degraded', reachable, timestamp: timestamp() };
  }

  async exportResults(format = 'json', results = {}) {
    if (!['json', 'csv'].includes(format)) throw new TypeError("format must be 'json' or 'csv'");
    // `results: null` means "nothing to export", the same as omitting it.
    if (results === null) results = {};
    if (typeof results !== 'object' || Array.isArray(results)) throw new TypeError('results must be an object');
    let content;
    if (format === 'json') {
      content = JSON.stringify(results, null, 2);
    } else {
      // A string is guarded against a formula shape and every other value is compact
      // JSON, matching the Python server. A nested string sits inside JSON text in its
      // cell, where a spreadsheet reads no formula.
      const cell = (value) => {
        const text = typeof value === 'string' ? csvText(value) : JSON.stringify(value);
        return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
      };
      content = ['name,value', ...Object.entries(results).map(([key, value]) => `${cell(key)},${cell(value)}`)].join('\n');
    }
    return { tool: 'export_results', format, status: 'ok', content, timestamp: timestamp() };
  }

  async callTool(name, args) {
    if (typeof name !== 'string') throw new TypeError('tool name must be a string');
    // Own keys only: `this.tools['constructor']` is Object's function, which passed the
    // old truthiness test and then failed on `inputSchema` with an internal message.
    const tool = Object.hasOwn(this.tools, name) ? this.tools[name] : undefined;
    if (!tool) throw new Error(`Unknown tool '${name}'`);
    if (!args || typeof args !== 'object' || Array.isArray(args)) throw new TypeError('arguments must be a JSON object');
    for (const key of tool.inputSchema.required || []) {
      if (!(key in args)) throw new TypeError(`Missing required argument '${key}'`);
    }
    const allowed = new Set(Object.keys(tool.inputSchema.properties ?? {}));
    const unexpected = Object.keys(args).filter((key) => !allowed.has(key)).sort();
    if (unexpected.length) throw new TypeError(`Unexpected argument '${unexpected[0]}'`);
    return tool.run(args);
  }

  async processMessage(message) {
    if (!message || typeof message !== 'object' || Array.isArray(message) || message.jsonrpc !== '2.0' || typeof message.method !== 'string') {
      return { jsonrpc: '2.0', id: message?.id ?? null, error: { code: -32600, message: 'Invalid Request' } };
    }
    const notification = !Object.hasOwn(message, 'id');
    const id = message.id ?? null;
    const params = message.params === undefined ? {} : message.params;
    if (params === null || typeof params !== 'object' || Array.isArray(params)) {
      return notification ? null : { jsonrpc: '2.0', id, error: { code: -32602, message: 'params must be an object' } };
    }

    let result;
    try {
      switch (message.method) {
        case 'initialize': {
          const requested = params.protocolVersion;
          const version = typeof requested === 'string' && SUPPORTED_PROTOCOL_VERSIONS.has(requested) ? requested : PROTOCOL_VERSION;
          result = { protocolVersion: version, capabilities: { tools: {} }, serverInfo: { name: this.name, version: this.version } };
          break;
        }
        case 'notifications/initialized':
          return null;
        case 'ping':
          result = {};
          break;
        case 'tools/list':
          result = { tools: Object.entries(this.tools).map(([name, tool]) => ({ name, description: tool.description, inputSchema: tool.inputSchema })) };
          break;
        case 'tools/call': {
          // Only an omitted `arguments` is empty; an explicit null is not an object.
          const output = await this.callTool(params.name, params.arguments === undefined ? {} : params.arguments);
          result = { content: [{ type: 'text', text: JSON.stringify(output) }], structuredContent: output, isError: output.status === 'error' };
          break;
        }
        default:
          if (notification) return null;
          return { jsonrpc: '2.0', id, error: { code: -32601, message: `Method not found: ${message.method}` } };
      }
      return notification ? null : { jsonrpc: '2.0', id, result };
    } catch (error) {
      return notification ? null : { jsonrpc: '2.0', id, error: { code: -32602, message: error.message } };
    }
  }

  async run(input = process.stdin, output = process.stdout) {
    // Without an encoding each chunk is a Buffer, and `buffer += chunk` decodes it on its
    // own: a multi-byte character split across two chunks became two U+FFFD. The
    // stream's decoder carries the partial character to the next chunk.
    if (typeof input.setEncoding === 'function') input.setEncoding('utf8');
    // One line at a time, bounded. The loop used to append every chunk before looking
    // for a newline, so a client that never sent one could grow the buffer without
    // limit. A line over the cap is answered once and dropped up to its newline, so the
    // next request still starts at a line boundary.
    let pending = '';
    let discarding = false;
    for await (const chunk of input) {
      let start = 0;
      while (start < chunk.length) {
        const newline = chunk.indexOf('\n', start);
        if (discarding) {
          if (newline === -1) {
            start = chunk.length;
            break;
          }
          discarding = false;
          start = newline + 1;
          continue;
        }
        pending += chunk.slice(start, newline === -1 ? chunk.length : newline);
        if (newline === -1) {
          // One unit is held back for a `\r` that may sit before the newline.
          if (pending.length > MAX_REQUEST_LINE + 1) {
            await this.refuseOversizedLine(output);
            pending = '';
            discarding = true;
          }
          start = chunk.length;
          break;
        }
        if (pending.endsWith('\r')) pending = pending.slice(0, -1);
        if (Buffer.byteLength(pending, 'utf8') > MAX_REQUEST_LINE) await this.refuseOversizedLine(output);
        else await this.handleLine(pending, output);
        pending = '';
        start = newline + 1;
      }
    }
    if (!discarding && pending.length) {
      if (Buffer.byteLength(pending, 'utf8') > MAX_REQUEST_LINE) await this.refuseOversizedLine(output);
      else await this.handleLine(pending, output);
    }
  }

  async refuseOversizedLine(output) {
    // One answer for one line. There is no id to echo: the line was never parsed.
    output.write(`${JSON.stringify({ jsonrpc: '2.0', id: null, error: { code: -32600, message: REQUEST_LINE_MESSAGE } })}\n`);
  }

  async handleLine(line, output) {
    if (!line.trim()) return;
    let message;
    try {
      message = JSON.parse(line);
    } catch {
      output.write(`${JSON.stringify({ jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } })}\n`);
      return;
    }
    const response = await this.processMessage(message);
    if (response !== null) output.write(`${JSON.stringify(response)}\n`);
  }
}

if (isDirectExecution()) {
  new DiagnosticServer().run().then(waitForDebug).catch((error) => {
    log('Server error:', error);
    process.exitCode = 1;
  });
}

export default DiagnosticServer;
