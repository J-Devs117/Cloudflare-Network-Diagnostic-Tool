# Cloudflare Network Diagnostic Tool 

Network diagnostics over the Model Context Protocol (MCP). Two dependency-free
stdio servers — Node.js (`server/index.js`) and Python (`server/index.py`) — expose
the same five tools to any MCP client, with installers that place a server and a
ready-to-use client config in your home directory.

This repository contains the MCP servers, installers and documentation. It does
**not** contain a SwiftUI app, AppMaker generator or Cloudflare API integration —
those are tracked in [ROADMAP.md](./ROADMAP.md).

## Requirements

- Node.js 18+ **or** Python 3.8+ (either runtime is enough)
- An MCP-capable client, or `stdio` plus JSON-RPC

Neither server uses third-party packages, so no `npm install` or `pip install` is
involved.

Both minimums run in CI: the `Validate` job also runs on Node 18 and Python 3.8, so a
runtime that stops working at the floor fails before a release rather than after it.

## Installation

### macOS / Linux

```bash
# Python and/or Node, whichever is available (Python is preferred for the generated config)
bash installers/install-mcp-unified.sh

# or Python only
bash installers/install-mcp-server.sh
```

Everything lands under `~/.local/cloudflare-mcp/`:

```
server/python/index.py     # when Python was installed
server/node/index.js       # when Node was installed
config/mcp-server.json     # absolute paths for <runtime> <server script>
config/mcp-client.json     # same entry under servers.cloudflare-diagnostics
install.log                # written by install-mcp-unified.sh, the Python installer and the CLI
```

The single-runtime installers place the server at `server/index.py` or
`server/index.js` instead of the `python/` and `node/` subdirectories.

### Windows (PowerShell)

```powershell
.\installers\install-mcp-unified.ps1                        # Python and/or Node, default %APPDATA%\Cloudflare-MCP
.\installers\install-mcp-server.ps1                         # Python only
.\installers\install-mcp-unified.ps1 -InstallDir D:\tools\cloudflare-mcp
```

The Python installer and the Node CLI use that folder on Windows too, so
`node installers\cli.js status` reads the install a `.ps1` file wrote.

### Python installer

```bash
python3 installers/install-mcp-server.py install   # copies server/index.py, writes the configs
python3 installers/install-mcp-server.py status    # names the folder and checks both configs
```

### Node CLI

```bash
node installers/cli.js install   # copies server/index.js and writes both config files
node installers/cli.js status    # checks the installation
node installers/cli.js start     # runs the installed server on stdio
```

On Windows the CLI uses `%APPDATA%\Cloudflare-MCP`, the folder both `.ps1` installers
write, and not `%USERPROFILE%\.local`.

## Usage

Point your MCP client at `config/mcp-server.json`, or copy the equivalent entry
into the client's own configuration:

```json
{
  "mcpServers": {
    "cloudflare-diagnostics": {
      "command": "/usr/bin/python3",
      "args": ["/home/you/.local/cloudflare-mcp/server/python/index.py"],
      "env": { "PYTHONUNBUFFERED": "1" }
    }
  }
}
```

Paths must be absolute — clients resolve relative paths against their own working
directory, not against the config file.

You can also run a server directly and speak JSON-RPC over stdin:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"dns_check","arguments":{"domain":"example.com"}}}' \
  | node server/index.js
```

```json
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"{…}"}],
 "structuredContent":{"tool":"dns_check","domain":"example.com","status":"ok","addresses":["93.184.215.14"],"timestamp":"2026-11-24T23:10:02.578Z"},"isError":false}}
```

## Tools

| Tool | Purpose |
|---|---|
| `dns_check` | Resolve IPv4 and IPv6 addresses for a domain |
| `doh_test` | Send a request to a DNS-over-HTTPS endpoint |
| `trace_route` | Run the system `traceroute`, `tracepath` or `tracert` |
| `health_score` | TCP reachability probe to `1.1.1.1:443` |
| `export_results` | Format a result object as JSON or CSV |

Arguments, result fields, statuses and timeouts are documented in
[docs/Modules.md](./docs/Modules.md).

## Checks

```bash
node --check server/index.js
node --check installers/cli.js
python3 -m compileall -q server installers Tools
bash -n installers/*.sh Tools/*.sh
python3 server/smoke_test.py        # protocol smoke test, no network access
python3 Tools/validate-json.py .    # JSON syntax
python3 -m pip install --quiet pyyaml==6.0.3   # the only package the checks need
python3 Tools/run-tests.py          # every check and self-test, by discovery
```

`Tools/run-tests.py` discovers every `Tools/test_*.py` and `Tools/check-*.py` from the
directory listing, so a check added tomorrow runs without an edit here: the suite is not
listed by hand, in this file or in `ci.yml`. A file that needs the network or a built
archive is named in its `NOT_HERE` table with what it needs
instead, and `Tools/check-workflows.py` fails when that table goes stale, when a reason
names a workflow that does not run the file — another workflow mentioning it backs
nothing — when a script in `Tools/` is in neither family and named nowhere, or when a
workflow step — or a command in this file or in `.github/copilot-instructions.md` — runs a
file the runner already runs with no argument of its own.

The `Validate` job runs those lines on Linux in that order, and a `core-checks` job runs
the six checks that need no Linux tooling — syntax checks, smoke test, conformance,
differential test, injection test and session survival — from the one copy in
`.github/workflows/core-checks.yml`, once per matrix leg so the Node 18 / Python 3.8 floor
runs them too. A `package` job then builds the release archive and installs from the
extracted copy, `lint` runs actionlint and the pinned shellcheck over the workflows and
shell scripts, a Windows job parses the PowerShell installers, runs a real `trace_route`
through `tracert`, and installs from the archive the Linux job built. The same six checks
run daily on `macos-15` through `.github/workflows/macos.yml`, outside the release
gate, so a macOS runner GitHub cannot place never holds a tag's release open; a `libressl`
job in that workflow checks that macOS's system LibreSSL (`/usr/bin/openssl`) accepts the
encrypted archive's key-derivation flags and derives the OpenSSL 3 key from a fixed test
vector, and a `trace` job runs a real `trace_route` through the `traceroute` macOS ships,
which the shared comparison stubs.

`Tools/check-pins.py` re-runs the pin audit against the GitHub API and Docker Hub, which is
why it needs network access and only its self-test is part of CI;
`.github/workflows/pin-audit.yml` runs the audit itself daily and on demand, with the job's
own `GITHUB_TOKEN` so the lookups are not capped by the unauthenticated quota. A failed run
opens an issue carrying the pins it could not confirm, and refreshes the open one instead of
filing another, so a red scheduled row is not the only sign — including when the job fails
before the audit itself runs, where the issue points at the run log instead of a pin; a
passing run closes it again. A schedule that stops firing reports nothing at all, so
`Tools/check-audit-runs.py` asks the Actions API for each audit's last success on `main` from
`ci.yml` and fails once it is more than a day and a half old (the repair asks and dispatches
on the same ref, `main` unless `--ref` says otherwise): GitHub disables a `schedule` in a
public repository after sixty days without activity, and the tab keeps the last green row
either way. `--dispatch-stale`, run by `.github/workflows/dispatch-stale-audits.yml` on a
hand dispatch, starts a run for an audit that is stale or that has never succeeded and skips
one that already has a run queued or working on the ref it would start it on, naming every
such run's address and the ref they are on — or saying one carries none, when the answer
gives no usable one — so the log says which runs held the dispatch (each run it does start is
named the same way), and both lines carry the finding that made the audit stale: how old its
last success is, the moment that is measured from and the bound it passed, so a press that
leaves an audit alone still records why, and every line it prints is appended to the run's
step summary, because a hand dispatch's log is read by whoever finds that run afterwards and
the summary is what its page keeps. That summary leads with the ref the press judged, since
every count in it is a count there, and counts what it left stale apart from what a run is
already holding, so a held audit does not read as nothing stale; starting a run is
`actions: write`, which is why it is a workflow of its own and the required `Validate` job
keeps `actions: read`. The same press starts the schedules the audits' lines do not cover —
`codeql.yml`'s scan and every workflow the tree schedules, `codeql-cron-watch.yml`,
`macos.yml` and `security-scan.yml` today — where the workflow carries a `workflow_dispatch`,
and says on the line that a started run is not a `schedule` run, so the cron's question is
still open and the line repeats until it fires again. The dispatch takes a
`max_age_hours` input, defaulting to the script's own 36 hours, so a press with `0` judges
every audit stale and exercises the
lookup and the dispatch even when all three are current — and all three successes it starts
are fresh to the watchdog, so a real fault appearing in the next 36 hours is reported only
once they age past the bound. A press below the default bound is refused while any audit is
already past it, since starting that one would spend a finding already on the record for the
next day and a half; `0` is a drill on a fresh tree, not a repair. Every press shares one
concurrency group, so a second press waits for the first and then skips the runs it started
that are still queued or working; one that finished while it waited is started again. The
failure line names that workflow, so a red check hands the reader the repair instead of an
instruction to dispatch by hand. `.github/workflows/codeql-cron-watch.yml` runs daily on
its own `schedule` and asks only for the newest run `codeql.yml`'s `schedule` created, so
a dead CodeQL cron is visible without a press: past 72 hours without one, it fails and
opens one issue (or refreshes the open one), and a passing run closes it. The workflow can
be dispatched with `simulate_failure` to drill those issue steps, and its
`--check-codeql-cron` mode is the focused read `Tools/check-audit-runs.py` provides for
it. A check that cannot read the API prints `unknown` and exits zero, and that run leaves
any open issue open. A pull request that changes a workflow runs the same audit
through `.github/workflows/pin-review.yml` with its own read-only token, so a pin is judged
at review instead of at the next scheduled run — and the same job also runs on a push to
`main` that changes a workflow, so a workflow pushed straight past review is judged within
seconds rather than in the morning. That job's check,
`Audit the pins a pull request changes`, is required on `main`, so it reports on every pull
request (the filter for `.github/workflows/**` sits in the job, since a path-filtered
workflow creates no run at all and a required check that never appears stays pending) and a
pin change cannot merge unaudited. The seven checks `ci.yml` reports are required on `main`
too — the two `Validate` legs, both `Core checks` composites, and `Validate release package`,
`Validate Windows installers` and `Lint workflows and shell` — and `Tools/check-workflows.py`
recomputes their names from the jobs, the matrix legs and `core-checks.yml`'s job: the two
`Core checks` ones are `Core checks (…) / Core checks (…)`, built from both files, so a
rename cannot leave a pull request waiting on a check nothing reports. `lint` installs both
of its linters from their release tarballs, each checked against the sha256 written beside
its version, so what lints the workflows is pinned without a container image the repository's
Actions policy would have to allow. `Tools/test_windows_trace_route.py` forces the Windows
`tracert` branch on Linux with a shim, so the command shape and the three outcomes are
checked on every pull request rather than only in the Windows job. `Tools/test_injection.py`
puts a logging fake `traceroute` first on `PATH` and stubs the resolver in both runtimes,
then sends flag-shaped and shell-shaped destinations and domains: a value must be refused or
arrive as one literal argument, and a marker file aimed at by every payload must never
appear. `Tools/test_session_survival.py` sends a DoH URL `http.client` refuses to put on the
wire, a NUL byte and a control character in a domain, a lone surrogate destination,
wrong-typed arguments and a deeply nested line, with a `traceroute` shim first on `PATH`,
then requires `ping`, `tools/list` and a real export to be answered, a clean exit and an
empty stderr from both servers, and checks that the two servers report the same status for
every failed call — a call that reaches a handler must answer a tool result, and a handler
raising something other than `TypeError`/`ValueError` must be answered with `-32602` instead
of ending the run. `Tools/test_parity.py` widens the hand-written conformance cases into a
seeded random corpus of odd arguments, malformed lines and hostile values, and fails on any
response that differs between the two servers — including the success and error results of
DNS and DoH, which it reaches through a stubbed resolver and a loopback DoH fixture.

## Documentation

- [docs/README.md](./docs/README.md) — documentation index
- [docs/Architecture.md](./docs/Architecture.md) — components, protocol, configuration
- [docs/Modules.md](./docs/Modules.md) — the five tools
- [docs/Export.md](./docs/Export.md) — `export_results` formats
- [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md) — common issues and error codes
- [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) ·
  [ROADMAP.md](./ROADMAP.md)

## License

See [LICENSE](./LICENSE) — personal, non-commercial use.
