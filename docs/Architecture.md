# Architecture

## Components

```
┌──────────────────────────┐        ┌──────────────────────────┐
│ MCP client (any)         │        │ Installers / CLI         │
│  · JSON-RPC 2.0 on stdio │        │  · shell, PowerShell,    │
└───────────┬──────────────┘        │    Python, Node CLI      │
            │                       └────────────┬─────────────┘
            │                                    │ copies server +
            ▼                                    ▼ writes mcp-*.json
┌──────────────────────────────────────────────────────────────┐
│ server/index.js (Node 18+, ESM)   server/index.py (3.8+)      │
│   protocol → tool dispatch → diagnostics → JSON result        │
└──────────────────────────────────────────────────────────────┘
```

There is no SwiftUI app, Cloudflare API layer, plugin system or AppMaker generator
in this repository; those were described by older documentation and are tracked as
planned work in [docs/ROADMAP.md](./ROADMAP.md). AppMaker has its own
[status page](./AppMaker.md).

## Transport and protocol

- JSON-RPC 2.0, one message per line, over stdio (stdin/stdout).
- Methods: `initialize` (reports `protocolVersion` and `capabilities.tools`),
  `notifications/initialized`, `ping`, `tools/list`, `tools/call`.
- Protocol version: both servers speak `2024-11-05`. `initialize` echoes that version
  when the client asks for it and answers with it for any other request — a newer or
  older MCP version, or a value that is not a string — so a client is never told a
  version the server does not speak.
- No MCP resources or prompts are served.
- Error codes: `-32700` parse error, `-32600` invalid request, `-32601` method not
  found, `-32602` invalid parameters. Notifications never receive a response.
- stdout carries protocol frames only. The servers make no logging calls, so
  stderr stays empty unless startup fails, or `CNDT_DEBUG` is set for a `doh_test`
  that failed with an unexpected transport error; timeouts, DNS failures and
  incomplete bodies print nothing.

## Tool dispatch

Each server keeps a table of tools with a description, an input schema and a
handler. `tools/call` validates the arguments, runs the handler and returns:

- `content[0].text` — the result serialised as JSON
- `structuredContent` — the same object, structured
- `isError` — true when the result's `status` is `"error"`

Tool behaviour and per-server differences are documented in [Modules](./Modules.md).

## Diagnostics

All diagnostics use the standard library or the operating system's utilities:

| Tool | Mechanism | Timeout |
|---|---|---|
| `dns_check` | `dns.lookup` (Node), `getaddrinfo` (Python) — hosts file, then DNS; IDNA-encoded first | resolver default |
| `doh_test` | `fetch` (Node), `urllib` (Python) | 5 s |
| `trace_route` | `traceroute`, then `tracepath`; `tracert -d -h 15 -w 300` on Windows | 20 s |
| `health_score` | TCP connect to `1.1.1.1:443` | 3 s |
| `export_results` | in-process string formatting | none |

## Hosting

The MCP servers run locally over stdio and are not hosted. On 2026-12-15 Vercel was
considered as a host for a proposed HTTP endpoint that would expose the same tools, and
it was turned down for four reasons:

- This repository already deploys to Cloudflare. `infra/main-health-dispatch` runs on a
  cron there, and [docs/Workers-Builds.md](./Workers-Builds.md) covers the two accounts.
- An account already answers `/api/dns`, `/api/ssl`, `/api/http` and `/api/health` with
  real diagnostics, so the proposed HTTP endpoint would have a host and a hostname to
  reuse.
- One toolchain: `wrangler`, one login, one set of secrets. Vercel adds a second account,
  a second token set and a second deploy path, and brings no tool the stack lacks.
- The network-bound diagnostics wait on the network rather than the CPU, and Workers
  bill CPU time per request, so the free plan's 10 ms limit is not the wall-clock bound
  Vercel's is.
  Vercel's Hobby plan is also for non-commercial use only, and this repository has a
  `LICENSE` and a release process.

`trace_route` is out of scope for either hosted option. It starts the system's
`traceroute`, which Workers cannot do at all and a Vercel function has no program for. A
hosted endpoint would report it as `unavailable`; the stdio servers keep it.

A Vercel project is still a fair fit for a web page over these results, or for the notes
in `docs/`. That is a page, not an MCP endpoint, and no such project exists in this tree.

## Installation and configuration

Installers copy the server into a user-scoped directory and generate client
configuration with **absolute** paths (a relative path would be resolved against
the client's working directory):

| Installer | Platform | Installs | Config directory |
|---|---|---|---|
| `installers/install-mcp-server.sh` | macOS/Linux | Python server | `~/.local/cloudflare-mcp/config` |
| `installers/install-mcp-unified.sh` | macOS/Linux | Python and/or Node | same |
| `installers/install-mcp-server.ps1` | Windows | Python server | `%APPDATA%\Cloudflare-MCP\config` |
| `installers/install-mcp-unified.ps1` | Windows | Python and/or Node | same |
| `installers/install-mcp-server.py` | macOS/Linux, Windows | Python server, `install`/`status` | `~/.local/cloudflare-mcp/config`, or `%APPDATA%\Cloudflare-MCP\config` on Windows |
| `installers/cli.js` | macOS/Linux, Windows | Node server, `install`/`start`/`status` | same as the Python installer |

The Node server needs no dependencies; the unified installers write a
`{"type": "module"}` manifest beside `index.js` and never invoke `npm`.

## Verification

The suite is discovered, not written down: `Tools/run-tests.py` runs every
`Tools/test_*.py` and `Tools/check-*.py` in `Tools/`, and `ci.yml` names the runner
rather than the suite. The entries below describe what those checks enforce where there
is something worth knowing, not which files exist — a check with nothing distinctive to
say here still runs, and a check added tomorrow needs no entry here to run.

- `server/smoke_test.py` — protocol smoke test without network access.
- `Tools/check-conformance.py` — feeds the same requests to both servers and fails on
  any difference except the instant inside a timestamp (its format is asserted and
  compared) and the whitespace of the text copy of a result (its parsed payload is
  compared); `--live-trace` adds one real trace.
- `Tools/test_parity.py` — the same comparison over a seeded random corpus and a fixed
  edge list: odd argument types, missing and extra keys, nulls, malformed lines, bad DoH
  URLs, a NUL byte in a destination and non-ASCII exports. Name resolution is stubbed in
  both runtimes from one table, which also holds Unicode names: case and NFC variants that
  must encode identically, a malformed label both servers refuse, and `faß.test`/`ς.test`,
  which the two IDNA standards encode differently and the test pins as deliberate, plus
  structurally invalid ASCII names the resolver rejects and both servers must report with
  one shared message. DoH is served by a loopback fixture, so the success and
  error results that normally need a network are compared and asserted too. Timestamps are
  compared by shape (`YYYY-MM-DDTHH:MM:SS.mmmZ`) rather than ignored, each `doh_test`
  result's `url` is compared with the string that was sent, including a fixture endpoint
  addressed without a path, so a normalising echo fails, and every `dns_check` address
  list is compared with a sorted, de-duplicated copy of itself. Deterministic;
  `Validate` runs it as `Diff the servers on randomized requests`.
- `Tools/check-version.py` — `VERSION`, the twelve stamped sites and the newest changelog
  section agree, and the release notes exist and name that version.
- `Tools/validate-json.py` — JSON syntax validation.
- `Tools/check-dependabot.py` — `.github/dependabot.yml` parses and holds the keys
  Dependabot needs.
- `Tools/check-runtimes.py` and `Tools/test_check_runtimes.py` — the `validate` matrix is
  tied to the minimums `README.md` promises: a leg must run the exact Node minimum and a
  leg the exact Python minimum (the same leg may cover both), the setup steps must read the
  versions from the matrix rather than hardcode them, an unquoted `3.10` — which YAML
  reads back as `3.1` — is refused, the `core-checks` legs must include both minimums as
  one pair, so the six shared checks run on the floor too, `macos.yml` must pass
  `core-checks.yml` a `node-version`/`python-version` pair one of those legs runs, and
  `.github/workflows/copilot-setup-steps.yml` must
  install the Node and Python of one of those legs, so the runner the agent works on
  cannot drift onto a runtime CI never tests, and carry the same PyYAML pin as `ci.yml`,
  which every file restating it writes by hand — both workflows, `README.md`,
  `CONTRIBUTING.md`, `.github/copilot-instructions.md` and the three tools' "needs
  PyYAML" messages. Those files are found by scanning the tree for PyYAML installs, so
  one written later is compared without being listed. A single pass over each file's
  lines decides a pin, an unpinned `pip install` and a bare requirements-style line, so
  those rules cannot drift apart, and a mention with no pin at all fails rather than
  resolving to the newest release; `CHANGELOG.md` is skipped because it records what each
  release shipped with. `codeql.yml`'s `init` and `analyze` steps must carry one commit
  as well: the two actions are released together, so a pair on two releases passes the
  per-pin audit and fails the CodeQL run.
- `ci.yml` defines its two matrices once: `validate` anchors the leg list with `&legs` and
  `core-checks` aliases it with `*legs`, so the six shared checks run on exactly the
  runtimes the other job does. GitHub Actions accepts YAML anchors and aliases (but not
  the `<<` merge key). PyYAML returns one object for an alias, so `check-runtimes.py` fails
  when `core-checks` carries a copy instead — equal lists that are separate objects, the
  state that drifts — and its floor rule still holds `core-checks` to the README minimums.
  `ci.yml`'s own repeated pins and `verify-release.yml`'s two are read the same way: an
  action more than one job uses has to be anchored once and aliased elsewhere, a copy
  fails — including one that keeps the same SHA, which no comparison of values can see —
  and every other workflow pinning an action `ci.yml` pins must carry the commit `ci.yml`
  pins, so a bump in one file alone cannot leave `core-checks.yml`, `release.yml` or the
  verifier on an action no CI run tested. The set is read from `ci.yml` rather than listed
  in the check, so `actions/upload-artifact` and any pin added later is compared too.
- `Tools/check-workflows.py` and `Tools/test_check_workflows.py` — both workflow
  spellings GitHub accepts, `.yml` and `.yaml`, are enumerated for every generic rule, so
  a renamed file cannot drop out; the named rules keep requiring their exact filenames,
  since callers reach them by path; every pull request
  triggers a run, every job sets a timeout, every `uses:` is pinned, every checkout
  clears the job token from the clone it made with `persist-credentials: false`, no
  `run:` line
  hides a continuation character behind whitespace, no bash `run:` block pipes `gh`, `git`,
  `curl`, `npm`, `node`, `python`, `python3`, `pip` or a script run by path — a command
  whose failure the step exists to report — into any second command, `head` or `jq`, `wc`,
  `tee` or the `grep -q` an `if` branches on, without pipefail, since such a pipeline
  reports only the consumer's success and a refused lookup would read as an empty result,
  unless the block turns on `set -o pipefail` in code above the pipeline — a `set` in a
  here-document or below it is not one — or the step names `shell: bash`, which GitHub
  runs with `-eo pipefail {0}` while `bash {0}` and the unnamed default, run as
  `bash -e {0}`, do not count, since GitHub supplies their arguments, and a block under a
  template must turn on `errexit` as well, since pipefail alone still leaves the next
  command's success as the step's,
  the `concurrency.group` in `ci.yml`,
  `release.yml` and `verify-release.yml` names `github.run_id`, so each group is unique
  per run and the next push or dispatch cannot replace a run that is waiting for a
  runner, and `.github/workflows/copilot-setup-steps.yml` keeps its path, its
  `copilot-setup-steps` job name and at least one step that prepares the environment,
  because Copilot coding agent reads that one job and would otherwise run every task on a
  bare runner, and `.github/workflows/macos.yml` keeps its `schedule` and
  `workflow_dispatch` triggers, a macOS runner and a `run:` block for each of its six
  checks, because it is scheduled and gates nothing, so an emptied step list would leave
  every push green, and `ci.yml` and `release.yml` neither call it, wait on it through
  `on: workflow_run`, nor run a job that can land on a macOS runner — `runs-on` or a
  matrix value — so the capacity the schedule exists to keep out of the gate cannot come
  back in unnoticed, and every `run:` block there matches one in `ci.yml`, so the
  scheduled copies cannot drift from the gated steps, and `.github/workflows/pin-audit.yml`
  keeps a daily cron, its `workflow_dispatch` trigger, a timeout, a step that invokes
  `Tools/check-pins.py` with `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`, a step guarded by
  `if: failure()` that both opens and refreshes the issue, and a step guarded by
  `if: success()` that closes it, because nothing gates on it: a lost or literal token
  would put every pin back on the unauthenticated quota's `HTTP 403`, a dropped issue step
  would leave a failure as one red row in a tab nobody opens, a dropped closer would leave
  that row's issue open over a fault already fixed, and both issue steps must read the
  job-level `AUDIT_ISSUE`, since the title is the only thing either uses to find the issue
  and a copy in one step would be a second place to drift from, and the lookup also takes
  the author, one of the three logins the `github-actions` app renders as —
  `github-actions[bot]`, `app/github-actions` and `github-actions` — the account both steps
  write as. Each login is named one by one because a substring test would accept a
  participant's login that only holds the name, and an issue a participant files under the
  audit's title is
  neither written to nor closed as the audit's, and both must set
  `GH_TOKEN` to `${{ secrets.GITHUB_TOKEN }}` in their own env, since an unauthenticated
  `gh` refuses the write and the issue would be neither filed nor closed, and the reporter
  names `GH_REPO` from the context as well, since a failed checkout leaves `gh` no `origin`
  to infer and the reporter is the step that failure reaches, and both must run
  under `set -o pipefail`, since each reads the issue number through `gh issue list |
  head -1` and a pipeline reports its last command's status: a failed listing would read as
  "no issue open" and leave the step green with the issue untouched, and both read it
  through the one lookup pinned whole in `Tools/check-workflows.py`, whose `--limit 1000`
  is past the 30 newest issues `gh` answers with and keeps the audit issue — open since the
  first failure, and so the first off that page — on it, and whose author names the account
  that filed it, while a comment or a second lookup beside the pinned line fails rather
  than standing in for it, and a step that files prints, when its lookup keeps none, the
  login of the one open issue holding the title it searched for and the sentence saying the
  author test dropped it, pinned whole as `ISSUE_MISS_LOGINS` right after the lookup, so the
  next miss names the form `gh` printed rather than costing another guess, and a listing
  that fails gets a sentence of its own rather than reading as an empty page, and every
  step that files an issue carries that line rather than only the two of an audit's pair,
  each with the title it passes `--title` — main-health files four issues, so its
  deadline, pull-request and dispatcher steps are held to theirs —
  and every step that can close an issue reads the newest failure and resolution run ids
  the issue names. It leaves the issue open when a newer failure is newer than its own run
  and newer than the newest resolution, so an older pass cannot close a newer report or
  reopen an issue a newer pass resolved. It keeps only ids of at most 18 digits because a
  value past Bash's integer range makes the comparison error and an error closes the issue.
  Failure markers are anchored lines, and older unmarked reports are read from an audit or
  `Verifying` first line and the key-drift or verify-release failure comment wording.
  Comment reads page through every comment and keep only the three app logins, so a
  participant comment changes nothing and a report past the first hundred comments is still
  read.
  The reporter replaces the body only when its findings differ, because a comment per run
  would bury the set a reader comes for. A matching finding records its run as a one-line
  failure marker comment instead, so an older run cannot replace newer findings while
  refreshing its marker. `Tools/check-workflows.py` names each audit's form in its
  `SCHEDULED_AUDITS` entry and fails the other one. An entry that sets `body_compare` reads
  the quoted lines and the open body's newest failure marker. It records its observation
  time as `observed_at` and carries it, with `run_attempt`, in `run_marker`; it sets
  `run_id`, `observed_at` and `run_marker` before the freshness guard, compares the open
  body's newest `at=` (falling back to run ids for untimed legacy bodies), rewrites the body
  only when the findings differ and no newer observation is there, and records a matching
  run in a marker comment. Both paths have to sit inside the branch that admits an older
  body, so a newer body cannot be replaced.
  `.github/workflows/ruleset-audit.yml` keeps the same steps for the same reason, since
  nothing gates on it either: a daily cron, `workflow_dispatch` and a timeout; a step that
  hands `Tools/check-ruleset.py` to an interpreter with
  `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`; one issue whose title is the job-level
  `AUDIT_ISSUE`; a reporter guarded by `if: failure()` that both opens and refreshes it,
  and a closer guarded by `if: success()`, both with `GH_TOKEN` and `set -o pipefail`, and
  each carries a drill gated on its `boolean` `simulate_failure` input, which
  defaults to false: it writes a canned `FAIL: ` line to the log its reporter reads and
  fails, so the issue steps are exercised against real GitHub without needing a real fault,
  and it never gates the audit step, so a dispatch cannot skip the read, and both reporters
  ask that input before the wording they print for a real failure, so a drilled issue says
  on its first line that nothing was checked, and that wording must stay: a reworded
  sentence fails the rule instead of leaving the ordering with nothing to compare. The
  ruleset and main-health audits also carry a drift drill, `simulate_drift`, another
  boolean defaulting to false: it writes a canned `FAIL: ` line shaped like a finding, so
  the branch that prints the wording for a real drift — or for a check red on the tip of
  `main` — runs on a real dispatch, and the honest sentence is added alongside that wording
  rather than taken as a branch of its own — the rule holds the drift guard to sitting
  after the claim, or after the entry's `anchor` where that wording also opens the earlier
  branches, since ahead of it the drill would pass while the branch it exists to reach
  went untested, and holds the sentence to still being printed. The main-health audit also
  carries a closer drill, `simulate_partial`, because the weaker sentence needs a passing
  run that judged the tip while a required context was still queued or missing inside the
  grace window, and a settled `main` has no such context: its step runs after the audit,
  replaces the closer's log with a canned `state: partial` and succeeds, since the closer
  runs only on a pass, and the closer prefixes the sentence saying nothing was judged
  before it quotes the weaker one. It also carries a deadline drill in two halves,
  `simulate_escalation` and `simulate_cut_walk`: the first stages one `escalate: ` line so
  the last step files the deadline issue, the second stages one `walk: incomplete` line and
  no escalation so the step must leave that issue open. Both succeed after the audit, file
  under a `DEADLINE_DRILL_ISSUE` title of their own, and are closed by the next successful
  run that is not a drill, and the closer closes nothing on either because a staged log
  judged nothing. Its
  last two drills, `simulate_silence` and `simulate_traceback`, reach the branches a
  `FAIL: ` line cannot: the first leaves the log unwritten and the second writes a traceback
  naming no check, and the rule holds each drill to the shape that reaches its own branch
  and each sentence inside that branch, since one moved into the claim branch would print
  for a run that reached it for another reason. That body is composed by
  `Tools/ruleset-audit-issue.sh`, not in the step, so its branches are not reachable only
  by dispatch any more: `Tools/test_ruleset_audit_issue.py` feeds the shipped script a log
  per shape, so `Tools/run-tests.py` exercises all four on every run, and the step is held
  to running the script, passing `--log`, `--run-url` and each drill input on the command's
  own lines, and writing the body itself whenever the script composed none — the failure the
  step exists for — into the same file the issue commands read; and the body it writes is
  capped at what GitHub accepts, since an issue past 65,536 characters is refused with a 422
  and nothing is filed: `Tools/cap-issue-body.sh` keeps at most twenty lines of at most 500
  characters and names what was cut, and the pin and main-health reporters run that same
  script, so the five audits cut the same way; the rule holds each reporter that writes its
  own body to the guarded call and the composer to the same script. Each claim also names
  the trigger the run had — `scheduled`, `push-triggered` or `dispatch-triggered`, derived
  once from `github.event_name` and handed to the body script as `--trigger` — rather than
  opening every issue with "The scheduled … audit failed", which was wrong for a merge and
  a hand dispatch; the rule holds the mapping to the three events, the claim to the
  `trigger` word, and the step to passing it on. Main-health's closer is held to what the
  run judged as well: the audit ends a green run with `state: complete` or `state: partial`,
  the stronger sentence — every required check passed — sits in the branch for the first,
  and the second says nothing concluded red while some were still pending or missing inside
  the grace window. It also holds
  `.github/workflows/pin-review.yml` to a `pull_request` trigger filtered to the workflow
  directory, never `pull_request_target`, an interpreter invocation of the audit, its own
  `GITHUB_TOKEN` and `contents: read` only; its `push` trigger to `main` is not checked,
  since a push is no one's status check.
- `Tools/check-counts.py` and `Tools/test_check_counts.py` — every count the prose states
  about the conformance cases, the version sites and literals, the tools, the workflow
  checks and the shell scripts is compared with the code that defines it, and a claim
  whose sentence no longer matches fails instead of being skipped.
- `Tools/check-pins.py` and `Tools/test_check_pins.py` — every action's release comment
  resolves to its pinned commit through the GitHub API, and a `docker://image@sha256:…`
  reference's digest through Docker Hub. A transient registry failure — a connection that
  does not open, a timeout (including Python 3.8 `socket.timeout` during a read), or HTTP
  500, 502, 503, 504, 408, 425, 429 or the shedding 400 Docker Hub answers — is retried up
  to five times with a doubling pause from five seconds, while a 404, an unparseable body
  and a differing digest are not, so a flaky registry cannot file a pin-audit issue about a
  correct pin. A
  403 is read before it is reported: a quota-exhausted one — `x-ratelimit-remaining: 0`,
  `retry-after`, or a body that says "rate limit" — is named as a rate limit that judged
  nothing, since its plain `HTTP 403` read like a stale pin, while a refusal keeps the
  status. Both workflow spellings GitHub accepts are read, `.yml` and `.yaml`, so a workflow
  renamed to the other one is still audited. An anchored pin
  (`uses: &checkout owner/repo@<sha>`) is read once, and the `uses: *checkout` lines that
  alias it are skipped, so a pin `ci.yml` or `verify-release.yml` writes once is audited once
  instead of dropping out of the audit. A target the audit does not judge is named in the log
  — `skip <target> (<file>:<line>): <reason>` — rather than only counted, so every skip in
  the summary can be read back line by line, and `Tools/test_check_pins.py` fails when a skip
  goes unnamed. The audit needs network access, so `Validate` runs its self-test.
- `Tools/check-ruleset.py` and `Tools/test_check_ruleset.py` — the stored ruleset is read
  from the API and compared with the checks `main` pins, since nothing in the tree can see
  a context removed from it; it must also still target branches, since a ruleset moved to
  `tag` keeps every context and a `~ALL` condition that covers the default branch while
  enforcing on tags, so `main` would be blocked by nothing. The `pull_request` rule must
  also be there: it is what keeps a commit from being pushed straight to the default
  branch, the one route where neither the pin review nor the required checks are ever
  created. Each required context must also carry app `15368` (GitHub Actions): an entry
  without that pin is satisfied by a run any app posts under the name, so a stranger's run
  could stand in for the gate. The rule's approval settings are policy and only add gates,
  so they are not compared.
  The read is retried a bounded five times with a doubling pause from five seconds on a
  failure another attempt can survive — a connection that does not open, a timeout
  (including Python 3.8 `socket.timeout` during a read), or a 500, 502, 503 or 504, 408,
  425, 429 or the shedding 400 — while a 401, 403, 404, a body that does not parse and a
  ruleset that differs fail at once, so a flaky response cannot file a ruleset-audit
  issue about a ruleset that is sound. A 403 is read rather than assumed:
  the quota's `x-ratelimit-remaining: 0` or `retry-after` is reported as a rate limit that
  judged nothing, since blaming `RULESET_TOKEN` for it would point at the wrong fix.
- `Tools/test_retry_drift.py` — the three copies of the retry — `check-pins.py`,
  `check-ruleset.py` and `check-workflow-keys.py` — are read as source and compared,
  since a file in `Tools/` runs on its own and a shared module would tie one tool's landing
  to another's. The bounds, every statement of `with_retries` and the body of `retrieve`
  must match; the pins copy returning the response headers beside the body is reduced to a
  common shape, and type annotations and docstrings are not compared at all. A copy in
  `Tools/` that the test's own list does not name fails it instead of being compared with
  nothing.
- `Tools/test_injection.py` — a fake `traceroute` first on `PATH` records its argv and
  resolver stubs record names; flag-shaped and shell-shaped destinations and domains must
  be refused or arrive as one literal argument, never as extra flags or shell code.
- `Tools/test_windows_trace_route.py` — forces the `tracert` branch of `trace_route` in
  both servers with a shim on `PATH`, so its flags and its success, failure and missing
  outcomes are validated on Linux instead of only by the Windows job. It also pins what
  only that job used to catch: each harness quotes the `NODE_OPTIONS` preload so node
  reads the path back, and `trace_route` runs only a binary `PATH` names and can execute.
- `Tools/check-links.py` — relative documentation links resolve.
- `Tools/check-installers.py` / `Tools/check-installers.ps1` — run the shell,
  unified-shell, Python and Node CLI installers (or the two PowerShell installers) into
  a temporary directory and confirm the generated config launches the server.
- `.github/workflows/ci.yml` — `validate` job (version consistency, JSON, the pinned PyYAML
  with the runtime-matrix check and its self-test, the Dependabot check and its self-test,
  the workflow checks and their self-test, the version self-tests, the archive self-test,
  documentation links, installer configs, and the audit watchdog that fails when any
  scheduled audit's last success on `main` is more than a day and a half old and when a
  workflow the tree schedules has produced no run from its own cron within that cron's
  longest slot plus a day, counted from the first slot after the moment it reached `main` and
  failed at once when no such moment is recorded (`macos.yml` and `security-scan.yml` are
  watched that way); the repair press judges and dispatches the same ref) on a matrix that
  runs the release environment (Node 20, Python 3.12) and the floor the README promises (Node
  18, Python 3.8), a `core-checks` job (the six shared checks, called once per leg from
  `.github/workflows/core-checks.yml`), a `package` job (build the archive, check it, install
  from the extracted copy), a `lint` job (actionlint and shellcheck, each from a
  checksum-verified release tarball, over the workflows and then over `installers/*.sh` and
  `Tools/*.sh`), and a `windows` job (PowerShell parser, a real `tracert` trace, and the same
  archive installed with the `.ps1` installers).
- `.github/workflows/core-checks.yml` — a `workflow_call` workflow holding the six checks
  `ci.yml` and `macos.yml` both run (syntax checks, smoke test, conformance, differential
  test, injection test and session-survival test), with the runner and runtime pair passed
  in, so neither caller keeps a copy that can drift.
- `.github/workflows/macos.yml` — calls `core-checks.yml` on `macos-15`, scheduled
  daily and dispatchable instead of a job in `ci.yml`: a macOS runner GitHub has no
  capacity for cannot hold the release gate open. Two jobs beside that call run what only
  macOS can: `libressl` derives the archive's key with the system `/usr/bin/openssl`, and
  `trace` runs `--live-trace 127.0.0.1`, so the BSD `traceroute` is executed instead of
  stubbed.
- `.github/workflows/pin-audit.yml` — runs `Tools/check-pins.py` daily and on demand with
  the job's own `GITHUB_TOKEN`, since the audit's dozen lookups outrun the
  unauthenticated quota and a 403 from it reads like a stale pin. A failure opens an issue
  with the `FAIL` lines in the body, or comments on the open one, because a scheduled run
  that goes red is easy to miss in the Actions tab. It is the only check that can see a
  release tag move under a commit that already passed: everything else reads the tree,
  which such a move does not change.
- `.github/workflows/key-drift-audit.yml` — runs `Tools/check-workflow-keys.py` daily and
  on demand with the job's own `GITHUB_TOKEN`, reading `actions/runner`'s
  `workflow-v1.0.json` at a pinned commit and comparing its events, filters, entries and
  strategy keys with the four sets `Tools/check-workflows.py` holds by hand. A key GitHub
  adds later is a valid workflow the rule would fail, so the audit is the half the tree
  cannot be: it fails when the schema reads a key the rule does not accept, and the
  reading it keeps in `docs/Workflow-Keys.state` is what the offline self-test holds the
  rule to. A schema that lacks a definition the audit reads is refused before it is
  compared or recorded, so a partial reading cannot replace that file. The schema read is
  retried a bounded five times with a doubling pause from five seconds on a failure
  another attempt can survive — a connection that does not open, a timeout (including
  Python 3.8 `socket.timeout` during a read), or a 500, 502, 503 or 504, 408, 425, 429 or
  the shedding 400 — while a 401, 403, 404 and a body that does not parse fail at once, so
  a flaky response cannot file a key-audit issue about a schema that is sound.
- `.github/workflows/verify-release.yml` — applies the release contract to the bytes a
  release actually serves, on Linux and again on Windows. A verification that concludes
  red is filed as one issue from the `report` job, which waits on both with `if:
  always()`: the tag, both assets with their sizes, the digest the served archive hashes
  to against the one `SHA256SUMS` records, and which job was red, so the finding is in the
  issue rather than in a log. A later verification of the same tag closes it. Both
  verification jobs record their download interval inside the download step: `started_at`
  immediately before `gh release download` and `observed_at` immediately after it, and
  when the download fails the step records that finish time and re-exits with its failing
  status so the job output still carries when the missing asset was seen. Failure and
  resolution markers carry the interval; within each issue reconciliation ranks
  resolutions by earliest download start and failures by latest finish, then run id and
  attempt on ties, and closes an alert only when the pass's earliest download start
  follows the failure's latest finish, so a pass delayed after downloading older bytes
  cannot close it and a delayed failure download stays open. A marker with only `at=`
  uses that time as its start and is compared before run ids; run id and attempt decide
  only when both markers have no time. An untimed legacy failure is assigned time zero, so
  a timed resolution supersedes it even when the failure's download finished later, and a
  later reconcile leaves that failure closed. Reconcile rereads every open issue before
  its close loop and keeps an issue open when the resolution does not establish a later
  download. A failure appended after that reread and before the close can still land on a
  closed issue; a later successful reconcile reopens the issue holding the latest failure
  only if no recorded pass supersedes it. Each step reads the conclusions in
  `needs.<job>.result` rather than `failure()` and `success()`, which report the report
  job's own status and are green under `always()` — a drill against a published tag found
  the filing step skipped on the run it exists for.
  `Tools/check-workflows.py` holds every step in a job with `needs` and `always()` to that
  reading, so another reporter cannot repeat it. Both
  report steps are also the half a passing run never reaches, so the workflow carries a
  `simulate_failure` drill: a dispatch that sets the boolean — false by default, and one a
  release event cannot set at all — fails the Linux job with one canned `FAIL: ` line, and
  the issue it files opens by saying it was a drill rather than a verification that found
  something. The drill writes a distinct `<!-- failure-report-drill: ... -->` marker, and
  its body and legacy drill lines are excluded from failure history, so a drill cannot
  reopen or keep open a genuine tag alert.
- `.github/workflows/verify-release-audit.yml` — runs `Tools/check-verify-release.py`
  daily and on demand with the job's own `GITHUB_TOKEN`, asking for every published
  release's `verify-release.yml` runs and failing a release with none for its exact tag
  (matched through `display_title` from the top-level `run-name`), created at or after its
  publish, that concluded `success` or whose two verification jobs passed. It is the half
  `release.yml` cannot report: `gh workflow run` asks GitHub for a run and never learns
  whether one was created, so a refused dispatch, a red verifier or a release published
  by hand would otherwise leave the bytes users download unchecked and unmentioned.
- `.github/workflows/pin-review.yml` — runs `Tools/check-pins.py` on a pull request that
  changes a workflow, filtered to `.github/workflows/**`, with its own `GITHUB_TOKEN` and
  only `contents: read`, so a pin is judged at review instead of at the next daily run.
  It triggers on `pull_request`, not `pull_request_target`, which would run a fork's tree
  with the base repository's writable token, and on `push` to `main`, so a workflow pushed
  straight past review is judged within seconds rather than at the next scheduled run.
