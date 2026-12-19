# Changelog
All notable changes to this project will be documented in this file.

The format is based on **Keep a Changelog**, and this project adheres to **Semantic
Versioning 2.0.0**.

Earlier revisions of this file listed a `1.1.0` release and a `0.1.0` prototype that
described a SwiftUI application, an AppMaker generator, a `cndt` CLI and a
Cloudflare API client. None of that was implemented, released or tagged, so those
entries have been removed. The first version in this repository is `1.0.0`.

---

## [Unreleased]

### Security
- Node's `CNDT_DEBUG` diagnostic now escapes remote text to one ASCII line and caps it
  at 1024 characters, matching Python. Python keeps at most one fallback diagnostic
  worker when `select` cannot check stderr, so a full pipe cannot add one thread per
  failed request. Documentation and the workflow checker now name the debug scope, the
  DoH fallback message and the checkout v6+ credential file accurately.
- Python's `CNDT_DEBUG` diagnostic for a failed `doh_test` is now escaped to one ASCII
  line and written by `write_debug()`, so it cannot change the reply or stall the
  session. The exception text can quote a malformed status line a remote endpoint sent;
  escaping keeps it one record. A closed stderr pipe used to raise `BrokenPipeError`
  out of the handler, and the dispatcher answered `-32602` instead of the `Request
  failed` tool result. A full stderr pipe nobody drained could block the reply and
  every later request. A descriptor `select` reports unwritable is skipped; where
  `select` cannot check it, a daemon thread tries the write and is joined for 50 ms.
- `CNDT_DOH_TEST_ORIGIN` now grants nothing unless `CNDT_ENV=test` is also set, so a
  deployment's stray environment cannot open a loopback DoH origin. Both servers check it
  in `doh_test_origin()`/`dohTestOrigin()`, and every fixture session now sets both.
- A `doh_test` request that never completes answers `Request failed` instead of the
  transport's own text, which named the endpoint, the certificate and the platform. The
  timeout, incomplete-body, resolver and blocked-target messages are unchanged, and the
  detail is written to stderr only when `CNDT_DEBUG` is set.
- `Tools/test_check_archive.py` now pins a tampered artefact, after `SHA256SUMS` is
  written, and an invalid checksum at the gate's CLI, beside the valid case.
- `Tools/check-workflows.py` now fails an `actions/checkout` step that does not set
  `persist-credentials: false`, so a new workflow cannot leave the job's token where
  every later step can read it. `Tools/test_check_workflows.py`
  covers a cleared checkout, a missing `with:`, another key alone, a truthy value and a
  quoted `'false'`, and holds every shipped workflow to the rule. Eight workflows kept
  the token until this change. This takes the workflow-check count from 30 to 32.

### Added
- `.github/workflows/main-health-audit.yml` now asks the Actions API when
  `infra/main-health-dispatch/` last started it with `workflow_dispatch`, and files one
  issue when that is older than three hours, rather than leaving the fault in the Worker's
  own Workers Logs. `Tools/check-dispatcher.py` prints the `stalled: ` line and the
  `state: ` the issue step reads, and `Tools/test_check_dispatcher.py` pins each answer
  against a held clock, so the reading runs on every `Tools/run-tests.py` without a
  network. The step runs on a run a dispatch did not start, since a run the dispatcher
  started proves the timer works, and `simulate_dispatcher` stages both branches of the
  issue step. A missing `GITHUB_DISPATCH_TOKEN` had been throwing once per cron, where
  nothing in this tree could see it: the audit's fallback cron kept its last success
  fresh, so every watch here stayed green.
- `Tools/check-workflows.py` holds the step that files and closes that issue to the script
  that composes it: the step must run `Tools/dispatcher-issue.sh` as a command of its own,
  pass it `--log`, `--run-url`, the `simulate_dispatcher` input and the three files it
  writes, and `Tools/test_dispatcher_issue.py` must sit beside it, name the script and
  launch it. The timer is a Worker outside this repository, so a step that stopped calling
  the script would file nothing, and nothing in the tree would say why. Each piece moved
  out is a case in `Tools/test_check_workflows.py`.
- `Tools/check-workflow-keys.py` reads `actions/runner`'s `workflow-v1.0.json` at a pinned
  commit and compares its events, filters, entries and strategy keys with the four sets
  `Tools/check-workflows.py` holds by hand, so a key GitHub adds later is caught before it
  fails a valid workflow and blocks a merge. The reading lives in
  `docs/Workflow-Keys.state`, `Tools/test_check_workflow_keys.py` holds the rule to it
  offline in `Validate`, and `.github/workflows/key-drift-audit.yml` runs it daily and on
  demand and files a difference as an issue. The first reading named three keys the rule
  was missing: `member` and `interactive_component` in the schema's event list, and
  `reuse-previous-outcome` in its relaxed event settings. The docs' event list names none
  of the three, so `Tools/check-workflows.py` accepts them on the schema's word alone, and
  a workflow that writes one does not fail.
- `Tools/check-workflows.py` fails a workflow that writes a key GitHub does not read at
  the level it sits: at the top level, in a job or in a step. A top-level `steps:` list
  parses, looks exactly like the steps every job has, and no job reads it, so the run is
  green and nothing under it happens. It also reports a mapping that writes one key twice
  at the line of the repeat, because the loader keeps the last and drops the first
  without a word. `Tools/test_check_workflows.py` covers each level, the repeated keys
  and the shipped workflows. This adds three workflow checks.
- `Tools/check-workflows.py` now holds the keys under `on:` and under a job's `strategy` to
  the same rule. A misspelled event (`pull_requests:`), a filter GitHub does not read
  (`pull_request: {branch: main}`), a `workflow_dispatch` input key, a `workflow_call`
  output or secret key, a schedule entry other than `cron`, and a strategy key other than
  `fail-fast`, `matrix` or `max-parallel` each fail. Every one parses and is dropped without
  a word, so the workflow never runs for the event, runs on every branch when a filter was
  meant, or runs with no matrix axis at all. The rule count does not change: these are the
  same rule's keys, one level deeper.
- `docs/Workers-Builds.outline.txt` is the block outline the app served beside the runbook
  at the pinned revision, and `docs/Workers-Builds.state` pins its digest in an `outline`
  line. `Tools/check-runbook-copies.py` reads it on every run with no flags — the run the
  required `Validate` job makes — and holds the record's 60 seals to the blocks it lists, so
  a seal naming a block, or a hash, the app never served fails there instead of waiting for
  a live read. An outline that moved alone is refused like a record that did, on the
  state's own line.   `Tools/pin-runbook.py` writes the file and the digest with the copies,
  so one read of the doc re-pins all four.
- `Tools/check-audit-runs.py` now prints a `record` line for `codeql.yml`'s own `schedule`:
  the newest run that cron created, whatever it concluded, aged and stamped. The weekly
  scan's line is aged from the newest success of any trigger, so a dispatch that reads the
  same code against the same queries clears it, and without this record a cron that had
  stopped firing left no mark in a run full of green lines. The line is a record and not a
  judgment: an answer this cannot read prints as an unreadable record and changes no
  verdict. `scan_record_note` composes it, and `Tools/test_check_audit_runs.py` pins the
  fired and unreadable answers.


### Changed
- `pin-audit.yml`, `ruleset-audit.yml`, `verify-release-audit.yml` and
  `main-health-audit.yml` now serialize their audit job with a shared group,
  `cancel-in-progress: false` and `queue: max`, so overlapping runs cannot both read the
  same older issue body and let the older edit replace a newer finding's marker. Each
  audit keeps one group for its real and drill titles, and `queue: max` retains up to
  100 pending runs instead of replacing the single pending slot. `Tools/check-workflows.py`
  requires the fixed group, the non-cancelling setting and `queue: max` for all four, and
  validates every `concurrency.queue` key and value; `Tools/test_check_workflows.py`
  covers missing and single-slot queues for each audit. The lint step tells actionlint
  1.7.12 to ignore only its unsupported-key message for `queue`, which the repository
  checker validates.
-   `Tools/check-verify-release.py` now judges a verifier run by the conclusions of its
  `verify` and `verify-windows` jobs when the workflow run itself did not conclude
  `success`, rather than treating a failed report or reconcile job as proof the bytes were
  never checked. It accepts a run only when its `display_title` is `Verify release <tag>`
  for the exact release tag, so a green run of another tag cannot verify this release; the
  workflow sets that top-level `run-name`. A jobs read that fails for a newer candidate
  keeps a known successful workflow run, and fails the audit closed only when no run
  proves verification; a read error on one release keeps the verdicts of the others. A
  failed or missing verification job leaves the release unverified only when no run
  proves verification; an older successful run for the same tag keeps the release
  verified.
  `Tools/check-workflows.py` pins the tag-bound top-level `run-name` and the two
  verification job names so a rename cannot hide a successful check, and
  `Tools/test_check_verify_release.py` covers both jobs passing on a failed or cancelled
  workflow, a failed verification job alone and behind an older successful run, a missing
  job alone and behind an older successful run, tag mismatch, a jobs read failure with
  and without known green proof, per-release isolation, and the skipped jobs read for an
  older failed run behind a newer success.
- `verify-release.yml` now serializes issue reconciliation per tag without dropping
  recorded reports or a pending run's verification conclusion. The report job records a
  failure as a comment or new issue and records a pass as a resolution comment on the open
  or newest closed tag issue, without changing issue state. Both verification jobs record
  their download interval inside the download step as `started_at` before
  `gh release download` and `observed_at` immediately after it, whether the download
  succeeds or fails, and on failure the step exits with the download's status so the job
  output still carries the finish time when the missing asset was seen rather than when
  the report job later runs. Failure and resolution markers carry the run attempt and the
  download interval: a failure uses the earliest start and latest finish among the failed
  jobs and falls back to the report time when no failed job recorded a timestamp, even if
  the other job did; a pass uses the earliest start and latest finish among both jobs and
  falls back only when neither job recorded one. Reconciliation picks the failure with the
  latest finish and the pass with the latest earliest start, then run id and attempt, and
  closes only when the pass's earliest start is after every failure's latest finish, so a
  retry of an older run id can supersede a pass recorded before that retry finished, a
  delayed pass over older assets cannot close a later failure's alert, and a delayed
  failure download stays open; legacy markers without a time order by run id and then run
  attempt with time zero, and a marker with only `at=` treats that time as its start. An
  untimed legacy failure is assigned time zero, so a timed resolution supersedes it even
  when the failure's download finished later, and a later reconcile leaves that failure
  closed. A new `reconcile` job
  needs the report job, runs under
  `if: ${{ !cancelled() && needs.report.result == 'success' }}` so a rejected failure
  write stops reconciliation before an older resolution can close the issue and a failed
  verification job does not skip reconciliation after the report succeeds, and has a
  concurrency group keyed on a SHA-256 hash of the exact tag published by the report job with
  `cancel-in-progress: false` and `queue: max`; tags that differ only in case do not share
  a queue, and up to 100 pending reconciles for a tag wait instead of replacing one
  another. Its issue lookups use paginated REST API reads instead of
  `gh issue list --limit 1000`, so every open and closed app-authored issue with the tag
  title is enumerated even past 1,000 issues, pull requests are ignored, and only the
  exact app logins are kept. The release lookup diagnostic also drops pull requests before
  naming an open issue under the searched title, so a same-title pull request is not blamed
  on the author filter. The newest reconcile reads the combined history: within each
  issue it ranks resolutions by earliest download start and failures by latest finish,
  then run id and attempt on ties, and closes every open issue only when the pass's
  earliest download start follows every failure's latest finish. Otherwise it reopens the
  closed issue holding the newest failure or keeps it open. Legacy markers without a time
  order by run id and attempt; a marker with only `at=` uses that time as its start and is
  compared before run ids, so run id and attempt decide only when both markers have no
  time. Before its close loop it rereads every open issue and keeps each one open when a
  failure appeared that the resolution does not establish as older. A failure appended
  after that reread and before the close can still land on a closed thread; a later
  successful reconcile reopens the issue holding the latest failure only if no recorded
  pass supersedes it. A drill writes a distinct `<!-- failure-report-drill: ... -->`
  marker and its drill body and legacy drill lines are excluded from failure history, so a
  drill cannot reopen or keep open a genuine tag alert. A pass that finds no issue records
  no resolution, so a delayed older failure can create an issue that stays open until a
  newer pass records a resolution.
  `Tools/check-workflows.py` requires the split, the case-safe concurrency group and
  `queue: max`, the matching report and reconcile titles, paginated author-filtered open
  and closed lookups, the exact app-login comment filter, the verification jobs'
  `started_at` and `observed_at` outputs, the download step's complete executable shape
  (directory setup, interval recording, download, failing-status re-exit and listing)
  with no condition or `continue-on-error` that suppresses failure, the complete marker
  formats with their arguments, the guarded report-time fallback after the complete
  interval selection block, the interval supersede rule in reconcile with resolutions
  ranked by download start and failures by finish plus run id and attempt tie-breakers,
  the winning failure's issue and state inside its `is_newer` branch, the reread before
  closing, the exact release-lookup diagnostic, the fail-closed history reads, and active
  close and reopen command lines;
  `Tools/test_check_workflows.py` covers the interleavings, pagination past the first
  page, pull-request filtering, a newer pass staying closed after an older reconcile runs,
  a delayed pass over older assets leaving a later successor failure open, a pass delayed
  after its download or overlapping the failure not closing it, a delayed failure
  download staying open against an older pass, a pass that started after the failure
  finished closing it, a later failure interval reopening a closed issue, the reread
  keeping open against a late failure the pass does not supersede, a qualifying pass on
  the same issue not displaced by a slower overlapping pass, a drill report not changing
  a genuine tag alert, distinct timestamps across two issues, a failure on a closed
  predecessor keeping an open successor from closing, download-failure observation and
  missing timestamps in both verification jobs, complete-marker format changes with
  unchanged arguments, fallback blocks moved above selection, a condition on the download
  step, an early exit before the interval and `continue-on-error` on both download steps,
  a marker without `$started_at`, a reconcile step without the interval rule, and both
  shipped download steps run with a stub `gh` and controlled clock for statuses 0 and 9.
- Scheduled audit failure reporters now reconcile an issue after a body edit or marker
  comment: they read its state, and when a pass closed it they reopen only if no newer
  resolution supersedes every failure report, re-reading history after the reopen and
  closing back if a newer pass resolved it in between. Both repair branches call
  `gh issue reopen` first and post the explanation in a separate `gh issue comment`, so a
  rejected comment cannot prevent the reopen or leave the issue closed. After a close they
  reread history and reopen when a newer failure appeared; if all three rereads fail, the
  helper checks that the reopen succeeded before attempting its recovery comment, logs and
  returns nonzero when either call fails, and each closer carries that failure to a final
  nonzero exit after every independent cleanup; the final active failure block must sit
  after all cleanup and exit nonzero. Every pass that finds an open issue also records its
  resolution comment before closing, so another run that already closed the issue cannot
  lose the new resolution; key-drift also records a resolution on the matching closed
  issue when its open lookup finds none, while the other scheduled audits' open-only
  lookups record none when the issue is already closed. The `main-health-audit.yml`
  pull-request drill clear now checks for a newer report before closing, its staging
  steps share their handlers' cancellation and audit-success policy and handlers require
  their own staging step to succeed, and the real pull-request path requires a successful
  watch and an explicit complete state before closing. Main-health's deadline and
  pull-request bodies now carry the timed marker as a standalone line rather than nesting
  a marker inside a marker. `Tools/check-workflows.py` pins each rule and
  `Tools/test_check_workflows.py` covers each mutation and behavior, including a rejected
  comment after a successful reopen, a transient post-close read failure, comments that
  hide a read and lookups whose spacing differs from the pinned line.
- The other audits' closers now do the same because they have the same race:
  `pin-audit.yml`, `ruleset-audit.yml`, `verify-release-audit.yml`, `key-drift-audit.yml`
  and the four closing steps of `main-health-audit.yml` read the issue again after every
  close and reopen it when a newer run id is there, with a comment saying why it came back.
  A report that lands between the read and the close was closed with the issue before, and
  nothing put it back.
  `Tools/check-workflows.py` requires each read in the place it runs and the reopen after
  it, as one rule per step, and `Tools/test_check_workflows.py` drops each in turn and
  expects the rule to name it. The closer rule is one function, `close_reopen_problems`,
  and it judges every step of every scheduled audit that closes an issue.
- The audits and `verify-release.yml` now end every failure report with a
  `<!-- failure-report: <run url> -->` line, and each closer reads only the run URL inside
  that marker. A passing run's close comment names its own run too, so the read counted it
  as a newer report and reopened an issue a second passing run had just closed. The read
  also accepts unmarked reports from earlier revisions: an audit or `Verifying` first line,
  or a key-drift or verify-release failure comment. It ignores indented diagnostics.
  `ISSUE_REPORT_MARKER` and `ISSUE_LEGACY_*` pin these reads, and
  `Tools/test_check_workflows.py` proves unmarked reports stay distinct from passing
  comments.
- Each closer now ends its close comment with a `<!-- resolution: <run url> -->` line and
  reads the newest resolution separately from failure reports. It reopens only when the
  newest failure is newer than its own run and newer than the newest resolution, so a
  newer pass supersedes an older failure instead of being undone by a delayed pass. The
  `verify-release.yml` reporter reads resolution history in a statement whose failure
  stops the step, reads the issue state after its comment, and reopens only in the branch
  for no newer resolution. The checker requires that fail-closed read and guarded reopen,
  and `VerifyReleaseIssueBehavior` captures the shipped closer's resolution marker and
  uses it in the reporter's reopen test.
- Every scheduled audit comment read now keeps only the three `github-actions` app logins,
  so a participant comment cannot keep or reopen an issue. `ISSUE_APP_COMMENT_FILTER`
  pins the filter and `Tools/test_check_workflows.py` drops it from each main-health step.
- Pin, ruleset and verify-release audit reporters now rewrite the open body only when its
  findings differ and no newer marker is there. A matching finding records its failure run
  as a one-line marker comment instead of rewriting the body, so an older run cannot
  replace newer findings while refreshing its marker. Main-health's deadline and
  pull-request steps do the same for their bullet lists. Failure and resolution markers
  in all five scheduled audits now carry the run attempt and observation time, including
  key-drift's failure marker. The shared reconciliation and close guards compare the
  `(at, run_id, attempt)` triple: time decides first when both markers carry one, then run
  id and attempt; untimed legacy markers fall back to run id and attempt. The body guard
  reads the open body's marker as the same triple (`body_key`), so a rerun of an older run
  id with a fresh observation can update the issue while an older observation cannot
  replace a newer report, and a later attempt of the same run supersedes its earlier one.
  `ISSUE_RUN_ATTEMPT`, `ISSUE_NEWER_FUNCTION`, `ISSUE_BODY_KEY`, `ISSUE_BODY_AT`,
  `ISSUE_BODY_ATTEMPT`, `ISSUE_OBSERVED_AT`, `ISSUE_RUN_MARKER`, `ISSUE_BODY_RUN`,
  `ISSUE_BODY_OLDER_GUARD`, `ISSUE_BODY_MARKER_ABSENT` and `ISSUE_BODY_MARKER_COMMENT` pin
  these lines, and `Tools/test_check_workflows.py` covers each, including same-run higher
  attempts and older run ids observed earlier.
- `VerifyReleaseIssueBehavior` now writes its script to a UTF-8 temporary file and runs
  Bash with the ASCII path, so the em dash in the release title does not fail under
  `LC_ALL=C`.
- `Tools/check-workflows.py` now requires every `SCHEDULED_AUDITS` entry to declare
  `newest`: the freshness rule runs only for an entry that declares it, so an audit added
  without the read and the guard passed `Validate` while `CONTRIBUTING.md` said it could
  not. `check_newest_declarations` names the entry, and
  `Tools/test_check_workflows.py` drops the declaration from one entry and expects the
  failure.
- `verify-release.yml`'s closer now leaves its report issue open when a newer run wrote
  on it, as every audit's closer does: it reads the newest run id the issue's body and
  comments `github-actions[bot]` wrote, paging through the comments, and closes only when
  that run is not newer than this verification. Only the bot's comments count, so a
  participant cannot steer the close, and the guard compares digit strings by length then
  order, so an out-of-range reference cannot make the shell numeric test fail open into
  the close branch. An older verification of a tag can finish after a newer one reported
  a failure, and the close took that report away. `Tools/check-workflows.py` holds that
  closer to `ISSUE_LAST_RUN`, `ISSUE_COMMENTS`, `ISSUE_RUN_ID` and `ISSUE_NEWER_REPORT` in
  `check_verify_report`, so a line dropped from it, a comments read that stops paging or
  keeps other accounts, or a limited-integer comparison fails `Validate`, and
  `Tools/test_check_workflows.py` gives its closer fixture the four lines and drops each
  one in turn.
- `docs/Architecture.md` now records the hosting decision: the MCP servers run locally
  over stdio and are not hosted. A proposed HTTP endpoint that would expose the same
  tools was not placed on Vercel. The note gives the four reasons — this repository
  already deploys a Worker there, an account already answers `/api/dns`, `/api/ssl`,
  `/api/http` and `/api/health`, network-bound tools fit the free plan's CPU limit, and
  Vercel's Hobby plan is for non-commercial use only — and the `trace_route` gap that
  applies to either host.
- Both servers cap one request line at 1 MiB of UTF-8 bytes. Python's
  `for line in sys.stdin` and Node's growing buffer read until a newline arrived, so one
  client could make either process hold a line of any size. A longer line now gets one
  `-32600` error and is dropped up to its newline, and the next request is still answered.
  `Tools/test_request_line.py` pins a line of exactly the cap, one byte past it, and a
  multi-byte line whose byte count is past the cap while its character count is not, on
  both servers. The performance guide no longer says there is no cap.
- `Tools/check-dispatcher.py`'s `stalled: ` line now takes the secret's name from
  `infra/main-health-dispatch/src/index.js` instead of holding a copy of its own, so the
  command it gives a reader cannot name a secret the Worker no longer reads. The copy was
  the one an instruction is worst to get wrong: it prints exactly when a missing secret is
  the fault. `Tools/test_check_dispatcher.py` holds the tool's source to that — it fails if
  the name is written inside the tool again — and a code file built to read another name
  moves the line with it.
- `infra/main-health-dispatch/README.md` now names the account that holds the Worker as
  fact, with its id and a link to that Worker's settings page, where step 1 carried a
  `**[unconfirmed: …]**` marker before: nothing in the tree tied the id to this script, so
  the step asked the reader to check the address bar. A read of the Workers API on
  2026-12-13 answered with that account and `main-health-dispatch`, and no script of that
  name sits in another account this login can see. The link opens the page the next four
  steps reach by hand, under the account a multi-account login has to pick first.
- `Tools/check-worker-account.py` fails when the account id in
  `infra/main-health-dispatch/wrangler.toml` and any id the dispatch Worker's README names
  part ways, and when the file pins none, since a copy edited on one side only leaves a
  deploy, a link and a reader on different accounts with nothing saying so.
  `Tools/test_check_worker_account.py` holds the rule to the tree as it is and to seven
  trees that drift, including the value's two spellings, a key indented under a table and
  a run of hex one character too long. `Tools/run-tests.py` discovers both by name.
- `Tools/check-worker-secret.py` fails when the secret
  `infra/main-health-dispatch/src/index.js` reads from `env` and the name the dispatch
  Worker's README gives part ways, in the prose, in either `wrangler secret put` command,
  or in the error line it quotes; that line is derived from the code's own `throw`, so a
  reworded message fails there too. A rename on one side leaves every cron logging a name
  the README never mentions, with its only record in Workers Logs.
  `Tools/test_check_worker_secret.py` holds the rule to the tree as it is and to the trees
  that drift, and `Tools/run-tests.py` discovers both by name. The two hand-written copies
  of the name in `docs/Workers-Builds.md` and its `.artifact.md` twin are held to the same
  binding in the paragraphs that name the Worker, and each note must name it there, so a
  rename in the Worker cannot leave them stale; another placeholder such as Part G's
  `API_TOKEN` sits in a paragraph that names no Worker and is left alone. The tests pin a
  stale doc line, one stale copy among two, a doc with no name at all, an unrelated
  credential beside a passing note and the real notes passing.
- `infra/main-health-dispatch/wrangler.toml` now pins `account_id` to the account that
  holds the Worker, so `npx wrangler deploy`, `npx wrangler secret put` and `npx wrangler
  tail` reach it whatever account `wrangler login` picked, and a login with no access to
  that account fails instead of writing to another one. The README's fallback steps drop
  the paragraph that said the file sets no `account_id` and told a reader to compare
  `npx wrangler whoami` or export `CLOUDFLARE_ACCOUNT_ID`.
- Every audit's issue lookup now takes the author as well as the title: the pinned
  `ISSUE_LOOKUP` reads `--json number,title,author` and keeps an issue one of the app's
  three logins filed, named one by one — `github-actions[bot]`, `app/github-actions` and
  `github-actions` — because an equality on the first made every issue step file a second
  issue instead of refreshing the open one on 2026-12-14, and a substring test would
  accept a participant's login such as `example-github-actions` — so an issue a participant
  files under an audit's title is neither commented on nor closed as the audit's own, and
  all six workflows' steps carry the line. The key audit's closer also
  leaves an open issue alone when a newer run has written on it, since an older run can
  finish after a newer one reported a failure: it
  reads the newest run id the issue's body and comments name, paging through the comments
  so a long thread's last report is read too, and closes only when that run is not newer
  than itself. `ISSUE_LAST_RUN`, `ISSUE_RUN_ID` and `ISSUE_NEWER_REPORT` pin the read, the
  id it compares against and the guard, and `Tools/test_check_workflows.py` covers a lookup
  without the author and a closer missing any of those lines. A step that files now also
  prints, when its lookup keeps none, the login of the one open issue holding the title it
  searched for and the sentence saying the author test dropped it, pinned whole as
  `ISSUE_MISS_LOGINS` right after the lookup: that test is a guess about how one login
  renders, so the next miss names the form `gh` printed instead of costing another guess
  at it. The same line prints a sentence of its own when the listing fails, so an empty
  answer to a refused read does not read as an empty page. The rule requires that line of
  every step that files an issue, not only the two steps of an audit's pair:
  `main-health-audit.yml` files four issues, so its deadline, pull-request and dispatcher
  steps could lose the line while the rule read only the pair, and a refused listing there
  read as an empty page with nothing said. Each is held to the line for the title it passes
  `--title`, and `Tools/test_check_workflows.py` drops the line from each of the three and
  expects the rule to name that step. `check_verify_report` now requires the same line of
  `verify-release.yml`'s report step, which the rule did not read before. Both rules also
  require the line after that step's lookup, since it tests `$number` and a copy moved
  above the lookup always reads an empty value.
- `verify-release.yml` now puts the tag in its issue title and reads the newest run the
  report names before it closes: one title for every release let a pass on one tag close a
  report another tag's failed verification filed, and the closer could close a report a
  newer verification of the same tag wrote after it started. `Tools/check-workflows.py`
  requires the title to carry the tag from both ways a verification starts, and the closer
  to read the newest run from the body and the paged comments, keep an id of its own and
  compare the two, so an older verification that finishes late leaves the newer report
  open. The rule also requires the call that runs that read, `ISSUE_READ_RUNS`, after the
  lookup it reads: a closer that defines the reader and never calls it compares a value it
  never read. A closer with a real issue and a drill issue needs one call for each, so
  losing the second cannot pass on the first. The read also keeps only ids the guard can
  compare, `ISSUE_REPORTED_RANGE`: Bash's `-gt` errors past its integer range, and a test
  that errors closes the issue, so a comment naming a 20-digit number would take away a
  newer report.
- The other four audits' closers now leave an issue open when a newer run wrote on it, as
  the key audit's closer already did: `pin-audit.yml`, `ruleset-audit.yml`,
  `verify-release-audit.yml` and each of `main-health-audit.yml`'s four closing steps read
  the newest run id the issue's body and comments name, paging through the comments, and
  close only when that run is not newer than this one. An older run can finish after a
  newer one has reported a failure, and a close there took that report away. Main-health's
  read sits in every step that closes an issue, because a close in any of them can lose a
  newer report.
- `Tools/check-workflows.py` holds every step that can close an issue to that guard, not
  only each audit's pass closer: `main-health-audit.yml`'s other three closing steps
  carried the read and the comparison, and no rule in the repository judged them, so a
  line dropped from one of them would have closed a newer report unnoticed. The rule finds
  every step whose script runs `gh issue close`, takes either the pass closer's read or the
  `issue_body`/`issue_comments` read the three steps that compose a body of their own use,
  and names the step that lost a line. The read, the run id and the comparison are one
  `NEWEST_RUN` dict that all five `SCHEDULED_AUDITS` entries declare as `newest`, so an
  audit added without it fails `Validate` instead of closing a newer report.
  `Tools/test_check_workflows.py` pins all five declarations, gives its shared closer
  fixture the same three lines, and drops each of the four main-health steps' three lines
  in turn, which is 6 new cases beside the 4 that cover the rule itself.
- Every audit closer now reads only issue comments written by `github-actions[bot]`, so a
  participant with comment access can no longer add a run link that keeps a resolved
  issue open or hides a genuine newer report. `ISSUE_COMMENTS` and
  `ISSUE_COMMENTS_KEPT` pin the filtered comment read, and run ids longer than 18 digits
  are ignored, so an oversized number in a link cannot become the newest report.
  `Tools/check-workflows.py` now requires the only `/comments` line in a closer to be
  the filtered pinned line, and `Tools/test_check_workflows.py` covers a second
  unfiltered read, a commented-out filter beside one, the `issue_comments` variant, the
  old unbounded read and the 18/19-digit boundary beside a newer run. `CONTRIBUTING.md`
  describes the trusted comment read and the 18-digit cap.
- `Tools/check-workflows.py` now holds a `body_compare` reporter's write inside the
  comparison: `gh issue edit` has to sit in the branch the comparison opens. That branch
  now also requires the new failure marker. It is not enough for the edit to sit somewhere
  in the step, since a step can keep the comparison, leave its
  branch empty and write beside it, and a matching set would still rewrite the body it just
  read as current. `Tools/test_check_workflows.py` moves the edit out of that branch to
  prove the pin fires, and `CONTRIBUTING.md` now names only the pin, ruleset and
  verify-release reporters as reading the open body, since main-health writes on every
  failing run.
- `Tools/check-workflows.py` now holds each `RECHECKS` entry to a workflow that really
  runs the file it names. The two entries that let `ci.yml` and `release.yml` re-run a
  suite file were checked only for a non-empty reason and a file beside the runner, so an
  entry could outlive the step it described and quietly allow a hand-run file back into a
  workflow. `Tools/test_check_workflows.py` pins both directions: the step that runs the
  file passes, and a dropped step, a comment that names the file, a workflow that is gone
  and a file the runner does not have each fail.
- `Tools/pin-runbook.py`'s docstring said the record's character count is the app's
  `totalChars`, and that holds only while the read holds no character past `U+FFFF`. That
  count is UTF-16 code units, so the `🪵` marker in the 2026-12-10 build log takes two of
  them: the app reports 132,180 for a record whose own character count is 132,179. The
  docstring now says the record holds the app's characters, and where the two numbers
  part. `CONTRIBUTING.md` repeated the claim, and now says where the two numbers part.
  `Tools/test_pin_runbook.py` pins it: a read holding that marker is pinned, and the
  test reads the record's text, the one-unit difference and both counts the summary now
  prints. The pin's success line gave one number only, so a reader comparing it with the
  app's `totalChars` saw a mismatch with no cause; it now prints the record's characters
  and the app's `totalChars` side by side.
- `.github/workflows/pin-audit.yml`, `ruleset-audit.yml` and `verify-release-audit.yml`
  now replace an open issue's body instead of commenting below it. Each body named the
  pins, the ruleset drift or the releases the first failure found, and every later run
  added its finding as a comment, so a second one was never in the body a reader arrives
  at. Each step reads the lines its body quotes and the open body's own, and writes only
  when the two differ, because the opening line names the run and an edit per run would
  rewrite the same set. `Tools/check-workflows.py` holds those three entries to
  `refresh: edit` and to that comparison, with 10 new tests in
  `Tools/test_check_workflows.py`.
- `ci.yml`'s `Validate Windows installers` job now runs `Tools/test_pre_push.py` on
  Windows, so the read this repository ships is judged on the platform its `os.fsdecode`
  fix was written for, rather than only on Linux where a bytes argument to git happens to
  work. The file stays in the suite `Validate` runs; the step is allowed by a new entry in
  `Tools/check-workflows.py`'s `RECHECKS` table, which records why one workflow runs a file
  the suite runs, so the rule that refuses a second list of the suite reads a reason
  instead.   `Tools/test_check_workflows.py` pins that entry, and `Tools/test_pre_push.py`
  builds its clone URL with `Path.as_uri()`, because `file://` beside a Windows path names
  no URL git can clone.
- The dispatcher watch's file-and-close shell in `.github/workflows/main-health-audit.yml`
  moved to `Tools/dispatcher-issue.sh`, the way the audit's issue body already lives in
  `Tools/main-health-issue.sh`. The script reads the log, decides whether to file, close or
  leave the issue open, and writes the body and the two closing comments to files, so
  `Tools/test_dispatcher_issue.py` runs all three branches on every `Tools/run-tests.py`
  run. The step keeps only the `gh` calls. Before this, the filing branch ran only when a
  real timer stopped, which a settled repository cannot stage.
- `Tools/check-audit-runs.py` no longer fails an audit the tree adds. A workflow that is
  only on a branch under review has no success on `main` to age and no run at its tip, so
  the pull request adding an audit could not pass the required `Validate` job: the merge is
  what creates its first run. One contents lookup asks whether GitHub holds the file at the
  commit being judged, asked only for an audit with no success on `main`, and a 404 makes it
  `waiting` with the merge named as what starts it. The answer is kept per commit, because
  the tip can move while the run judges it, and an audit that has succeeded before is never
  excused by it: its missing run at the tip is the fault this reports. The file lookup needs
  that success history to decide whether the audit belongs at the tip, so a read that fails
  leaves a confirmed missing run `unknown` rather than red, unless the file is at the tip:
  an unreadable answer is never a failure of the required check.
- `Tools/check-audit-runs.py --dispatch-stale` starts an audit whose file `main` does not
  carry when it has run on the ref being repaired. GitHub dispatches a workflow on a branch
  it has run on, whatever the default branch holds, so one run lookup on that ref decides it
  before the press skips the audit; the watchdog reads the same answer, so a red run there
  is reported instead of waiting, and the lowered-bound drill refuses a press that would
  start it rather than quietly starting nothing.
- `.github/FUNDING.yml` gives the funding button a real link, the Stripe payment page
  `https://buy.stripe.com/3cIcN70L1fjUcmG8jC5AQ04`, where the file held the placeholder
  `https://your-donation-link.com`. The other entries stay commented out.
- `infra/main-health-dispatch/README.md` names the dashboard path that sets
  `GITHUB_DISPATCH_TOKEN` — Workers & Pages, the Worker, Settings, Variables and Secrets,
  Add, Secret, Save — and the reload that shows whether the save stuck, where the file
  named only `npx wrangler secret put`. That page is the one a quiet failed save leaves
  empty, so the cron's `GITHUB_DISPATCH_TOKEN is not set` had no answer in the tree. Step 1
  marks the account **unconfirmed**: nothing in this tree places the Worker in one account,
  and no dashboard read or scoped token was to hand, so it names the account the runbook
  holds and says to check the id in the address bar. The fallback block now asks
  `npx wrangler whoami` for the account first, because `wrangler.toml` sets no `account_id`,
  and leaves `npx wrangler deploy` to a code change alone, since a deploy from an older
  checkout puts its code back. A `## Logs` section holds
  the other half: `[observability]` in `wrangler.toml` is what keeps Workers Logs on
  through a deploy, and a good cron writes the `dispatched …` line with no error row.

### Fixed
- The observation times in the five scheduled audits now come from the `Date` header of
  each audit script's own API response, not the runner's clock and not a separate
  `gh api --include rate_limit` request before or after the audit. The shared helper
  `Tools/observed_at.py` records the first usable header as `OBSERVED_AT` in
  `GITHUB_ENV`, and each audit script records it from its own request. Issue and close
  steps require `OBSERVED_AT` and fail when it is missing instead of asking GitHub
  again for a later time. `Tools/check-workflows.py` holds each audit script to the
  response-header record, rejects a `rate_limit` time or a step that sets `OBSERVED_AT`
  itself, and keeps the runner-clock check; `Tools/test_observed_at.py` covers header
  parsing and the one-time write, and `Tools/test_check_workflows.py` covers the failing
  issue steps and the new workflow rules.
- `Tools/check-workflows.py` now rejects an explicit `concurrency.queue: null` alongside
  values other than `single` or `max`, so the actionlint suppression for the newer key
  cannot hide an invalid value; `Tools/test_check_workflows.py` pins the null case.
- `.github/workflows/key-drift-audit.yml` now serializes its audit job with a shared
  concurrency group, `cancel-in-progress: false` and `queue: max`, as the other four
  issue-writing audits do, so overlapping runs cannot both miss the open issue and file
  duplicate audit issues.
- `.github/workflows/verify-release.yml` now falls back to the report time for a failure
  marker when any failed verification job recorded no finish timestamp, even when the
  other failed job recorded one; `Tools/check-workflows.py` holds the interval selection
  to that shape.
- `Tools/check-verify-release.py` now fails closed when the runs list still returns a full
  page at the ten-page limit instead of reading the capped history as having no run for
  the tag; `Tools/test_check_verify_release.py` pins the failure.
- `Tools/test_ruleset_audit_issue.py` now asserts that the failure marker is the final
  standalone line of the issue body, not text embedded in log output.
- `CONTRIBUTING.md` and `docs/Architecture.md` now split the release reconciliation rules
  into titled paragraphs and say a verification run created in the publish's own second
  counts, as `Tools/check-verify-release.py` implements and its tests pin.
- `Tools/check-dispatcher.py` now defaults to
  `hyrated117/Cloudflare-Network-Diagnostic-Tool` and names
  `.github/workflows/main-health-audit.yml` in its docstring.
  `Tools/test_check_dispatcher.py` checks both against the Worker and the tree.
- Every audit workflow's issue lookup now matches the Actions bot login `gh issue list
  --json author` returns, `app/github-actions`, as well as REST's `github-actions[bot]`.
  Matching only the REST form made every scheduled run miss the open issue and file a new
  copy. The shared `ISSUE_LOOKUP` accepts both and still excludes participant logins;
  `Tools/test_check_workflows.py` pins the two logins.
- `Tools/check-pr-runs.py` now reads each stalled pull request's merge state and names
  merge conflicts with `main` as the fault to fix first: GitHub does not start
  `pull_request` workflows while a branch has conflicts, so the finding says to merge
  `main` into the branch or rebase it instead of pushing an empty commit. The pull
  request's issue body names the same repair. `Tools/test_check_pr_runs.py` pins the
  conflict finding, its repair line and the fallback when the merge-state read fails.
- `server/index.js` filtered DNS answers at dial time, so a name whose first answer was
  public and whose second was loopback could still start a TLS handshake at the refused
  address: a ClientHello carrying the URL's name left the process before the connected
  peer was judged. The dial-time `dns.lookup` now removes every blocked address, and the
  peer check on the connected socket remains the backstop. `Tools/test_doh_peer_check.py`
  drives the same rebinding pair over HTTPS through the loaded Python module and the real
  Node server over stdio, and asserts the refused listener receives no bytes at all.
- Both servers now answer the two values a DoH body can carry that JSON does not define
  the same way: `NaN` (and `Infinity`) is read as raw text, as `JSON.parse` refuses it,
  and an overflow such as `1e999` is written as `null`, as `JSON.stringify` writes it.
  Python's `json.loads` accepted both and echoed a non-finite float no JSON client can
  read. `Tools/test_parity.py` serves both bodies from its fixture and pins each answer,
  and pins a Parse error for a request line carrying `NaN`.
- `.github/workflows/verify-release.yml` refuses a `tag` input that is not
  `vMAJOR.MINOR.PATCH` before `gh release download`: a dispatch input is text a person
  can type, and `gh` reads a leading `-` as an option, so `--repo=other/repo` would
  download and verify another repository's release. Both jobs carry the guard.
- `.github/workflows/copilot-setup-steps.yml` installs PyYAML from the committed wheels
  with `--no-index`, as `ci.yml` does, instead of fetching the pin from an index.
- `Tools/check-dispatcher.py` no longer reads a hand dispatch as the Cloudflare Worker
  starting the audit. A press of **Run workflow** and a drill create the same
  `workflow_dispatch` event the Worker's dispatch creates, and GitHub records no account on
  it, so the runs alone cannot say who asked. A clear now needs two dispatches inside the
  bound: the timer asks every fifteen minutes and leaves one run per ask, while a press
  leaves exactly one. One dispatch inside the bound prints as `unknown` with
  `state: incomplete`, so the issue step keeps an open finding and files nothing, and the
  comment that closes an issue names two dispatches. On 2026-12-12 a drill's hand dispatch,
  two minutes old, closed the real finding #399 that was 44.6h old, with "the timer is
  starting this workflow again"; that finding is reopened. `Tools/test_check_dispatcher.py`
  pins the one-dispatch answer, and `Tools/test_dispatcher_issue.py` pins that it closes
  nothing. `infra/main-health-dispatch/README.md` states the two-dispatch rule.

## [1.0.2] - 2026-12-10

### Added
- `Tools/test_session_survival.py` runs `trace_route` against stand-in `traceroute` and
  `tracepath` scripts on both servers, covering the branch that runs a tool, which the
  conformance runs skip by emptying PATH: the argv carries `--` before the destination, a
  non-zero exit is reported with its code, and `tracepath` is used when `traceroute` is
  absent. POSIX only. The fake traceroute in `Tools/test_parity.py` and the argv check in
  `Tools/test_injection.py` were updated for the new `--`.
- `Tools/check-pr-runs.py` reports an open pull request whose head never ran a workflow
  that requires it: it lists the open pull requests, reads the workflow runs on each head
  through the Actions runs API, and prints one `stalled: ` line for a head past a
  thirty-minute grace that did not start both `ci.yml` and `pin-review.yml`, since `main`'s
  required checks on it will wait for a status nothing sends. A head that started only one
  of the two is reported too, because a dispatch of `ci.yml` starts that half only; and a
  run GitHub holds for approval on a fork is not counted as started, since it posts no
  check, so the finding names the approval as the repair instead of a commit. The file
  that started a run is what is judged rather than the check runs it posts, because a run
  of `codeql.yml`, an audit or the dependency review posts check runs from the same
  `github-actions` app, and the app alone cannot tell the gate's jobs from them. It names
  the repairs — an empty commit on the branch, which starts both workflows, a dispatch of
  `ci.yml`, which starts that one only, or an approval for a run GitHub holds — and never
  fails a run: its last line says whether every head was read, and `main-health-audit.yml`
  files one issue from the stalled lines, closing it on a read that finds none. A draft is
  left out, and a read that cannot answer ends `state: incomplete` so the issue stays
  open. `Tools/test_check_pr_runs.py` pins every ending from replayed answers, with no
  network. The issue step itself carries two dispatch-only drills, `simulate_pr_stall` and
  `simulate_pr_clear`, which stage the log it reads after the real read and succeed: run
  back-to-back they file the drill's issue and then close it, and each says in its body
  that no head was read.
- `Tools/check-workers-builds.py` judges one commit by the check runs it carries: it names
  every `Workers Builds:` row and compares the other checks with the count on a commit
  from before the disconnect, so the two red rows, a list below that count and a read that
  stopped at the page limit each end in their own message instead of a count that reads
  clean. The read asks the GitHub API and takes the commit to judge and the before commit
  on the command line, so `Tools/run-tests.py` leaves it to Part C of
  `docs/Workers-Builds.md` and `Tools/check-workflows.py` names it as run by no workflow.
  `Tools/test_check_workers_builds.py` pins the pass, still-firing and short-list endings
  from replayed answers, with no network.
- `Tools/check-python-width.py` counts the prose lines of `Tools/*.py` and `server/*.py`
  that run past 93 columns: a line inside a docstring, or one that holds only a comment, is
  prose and is measured, while a code line is not however long it is, and neither is a
  trailing comment after code. It is a census rather than a
  gate — it prints every line past the limit, how many each file holds and the total, and
  exits 0 — because the tools are not wrapped yet and a check that failed would block the
  wrapping. `Tools/test_check_python_width.py` pins the reading, the scope and the status.
- `docs/Workers-Builds.md` names the audit that already reports its failures: the
  paragraph reading the sub-second build timestamps links `Tools/check-main-health.py`
  and `.github/workflows/main-health-audit.yml`, so a reader asking whether anything
  watches the streak sees that every `Main health` run names both checks with that
  zero-second duration, dates the streak against a seven-day deadline and files one issue
  once it passes it, without failing, since neither check is required.
- The main health audit's deadline step has a drill of its own, in two halves:
  `simulate_escalation` stages one `escalate: ` line so the step files its issue, and
  `simulate_cut_walk` stages one `walk: incomplete` line and no escalation, so the step
  must leave that issue open rather than read its silence as a clear. Both are
  dispatch-only booleans that default to false, stage the log after the audit and succeed;
  both file under a `DEADLINE_DRILL_ISSUE` title of their own, and the next successful run
  that is not a drill closes it. The closer closes nothing on either, because a staged log
  judged nothing. `Tools/check-workflows.py` holds both inputs, both staged lines, the
  title choice and that cleanup in place, and `Tools/test_check_workflows.py` drops each
  to prove it fails.
- A read that fails inside the main health audit's streak walk now prints one
  `walk: incomplete` line, as a stop on the walk's budget already did, so the workflow
  leaves the deadline issue open instead of reading the run's silence as a clear. The
  notices still keep the dates the walk reached and the audit still does not fail.
  `Tools/test_check_main_health.py` pins the line for a failed check-run read and for a
  failed page of the commit listing.
- A streak whose commit the listing carries no date for now prints the same
  `walk: incomplete` line, so the workflow leaves the deadline issue open instead of reading
  the run's silence as a clear: the notice has no date, so it can never escalate. The
  notice itself and the warning stay as they were and the audit still does not fail.
  `Tools/test_check_main_health.py` pins the line for that case too.
- `Tools/check-workflows.py` holds the alert-register guard to the three files it diffs and
  to `--report-only` on the line that runs the base branch's checker, so an edit that drops
  one path or the flag fails the pull request instead of leaving every run green with the
  comparison gone. The flag is held on the interpreter line rather than as a word anywhere
  in the step, because the step also asks whether the base copy knows it.
  `Tools/test_check_workflows.py` pins each dropped path, a guard whose diff is gone, a
  comparison without the flag, a flag named only in the probe and the shipped workflow.
- `Tools/check-workflows.py` fails a workflow step that reads `github.base_ref` unless its
  `if:` limits it to a pull request, since only a pull request has a base branch: a push,
  the cron and a dispatch leave the value empty, so the step reads nothing or fails on an
  empty path and no run says which. The read is an expression — the `${{ }}` bodies of a
  field, and the whole of an `if:` — so a message repeating the name reads nothing, and
  `github['base_ref']` is the same read as the dotted form. The limit is the alert
  register's guard limit, so a disjunction, a negation (also one around a conjunction), an
  ordering, a second event beside the pull request (a group around its value holds one
  just the same), or a comparison taken of the bracketed guard fail there too. An
  expression ends at its own `}}`, not at one a quoted string holds, so
  `format('{{a}}', github.base_ref)` is read. To meet the rule, `security-scan.yml` splits
  its comparison in two: the base copy's comparison runs on a pull request alone, and the
  merge's own check runs on every other event and reads no base. The change adds one rule
  to the workflow checks.
- The alert-register check runs on a pull request too, report-only:
  `Tools/check-security-alerts.py --report-only` compares the register with the
  code-scanning API exactly as the merge run does, prints each finding as a `::warning` on
  the file, writes the run's step summary and exits 0 whatever it finds, while every push
  to `main` still fails on the same findings. `.github/workflows/security-scan.yml` runs
  the job for a pull request that changes `docs/Security-Alerts.md`, the check or that
  workflow, so a register edited before merge is compared against the tab it describes
  without a green suite depending on an alert list another merge can move. The job decides
  that from a three-dot diff against its base branch rather than from a `paths:` filter,
  which scopes the whole workflow: listing the register there would also stop the
  dependency audit running on a pull request that changes a lockfile. The diff turns rename
  detection off, so moving the register away counts as changing it, and a pull request that
  touches none of the three writes a line to the step summary saying the comparison was
  skipped. The comparison a pull request gets runs the base branch's checker, because the
  job hands `security-events: read` to whatever it executes and the branch's own copy could
  read every alert record the repository holds. `Tools/test_check_security_alerts.py` pins
  the report-only verdict, its warning annotation, the `ok` line a matching register prints
  and a refused read passing as a warning.
- The main health audit keeps a non-required check's streak while the newest commit's run
  is still queued: `Tools/check-main-health.py` now leaves a run that has not concluded out
  of the streak instead of dropping the whole check, because a run still queued is neither
  red nor green and every push's first minutes carry one. Before this, a merge to `main`
  silenced both `Workers Builds` notices and their deadlines until their builds had
  concluded, and a run still queued on an older commit did the same.
  `Tools/test_check_main_health.py` pins the queued newest commit keeping its streak, the
  count of commits the notice says it covered, and a check whose only other run is still
  running not being a streak. The walk that dates a streak for its deadline now applies one
  rule on both sides of the window: it starts at the oldest commit that concluded the check
  red rather than the oldest one that only reported it, a commit that concluded it green or
  did not report it ends the walk, and a commit whose run is still queued dates nothing and
  ends nothing, as in the window. `Tools/test_check_main_health.py` pins the start and the
  queued commit that walk passes.
- The width checks exempt a run past the limit — a link whose URL alone is over — rather
  than the whole line, so the prose beside such a link is measured and wrapped and a
  sentence that is itself too long around one is fixed until only the link is over. The
  four lines in this tree whose only long run is a link still pass.
  `Tools/check-doc-width.py` also prints how many table rows are past the limit, counted
  out of the failure because a row is its table's format, and
  `Tools/test_check_doc_width.py` pins both.
- Both width checks take `--fix`, which writes the wrap instead of asking for it: each
  reported line is split between two atoms in `Tools/prose_width.py`, so the words, the
  code spans and the links come out as they went in, and `same_atoms()` is the comparison
  that says so. A line already inside the limit is never touched, so a wrap only adds
  breaks and never joins two, and a run past the limit is left whole on a line of its own,
  with the prose beside it wrapped until nothing else in the line is over.
  `Tools/test_check_doc_width.py` pins the atoms, the marker a list item and a quote keep,
  and that every covered file is already at the point where a second wrap changes nothing;
  `Tools/test_check_changelog_width.py` pins the same for the changelog itself.
- `Tools/run-tests.py` installs the one package the suite needs when the interpreter it
  starts under has none: it builds `.venv` beside the checkout from the wheels committed
  under `Tools/wheels` — `--no-index`, the pin `ci.yml` installs — and runs the suite
  inside it, so the command `CONTRIBUTING.md` gives is one command on a host with no
  package index. Where PyYAML is already installed the suite runs as it was started; a
  build or install that fails is named in one line and the suite still runs, because only
  the files that read YAML need the parser and their own messages say so. The wheels carry
  CI's two legs — `cp38` and `cp312`, both manylinux x86_64 — so a host neither covers is
  told which tags are there and what to install, instead of getting an environment that
  cannot work and two checks failing for a reason the runner never stated.
- `Tools/pre-push.py` reads a branch before it is pushed: whether every commit on it is
  already in `origin/main`, how many commits it has that `main` does not and how far
  behind it is, and whether `origin/<branch>` still exists. A branch GitHub deleted on
  merge is recreated by an ordinary push whose only sign is a `* [new branch]` line, so a
  change already on `main` could be pushed over the name the merge retired; the read
  touches no ref, and the remote column comes from the last fetch unless `--live` asks.
  Exit 1 is for work already in `main` or a remote branch the push would recreate and 2
  says nothing could be judged; a branch that is merely behind `main` is reported on an
  `ok` line, since a hook that refused being behind would block ordinary pushes. "Already
  in `main`" is read three ways, because a squash merge leaves the branch's commits where
  they were and writes one commit carrying their changes: by ancestry, by `git cherry`,
  and — where a pull request of several commits was merged as one squash commit, so that
  no branch commit's own patch is on `main` — by the branch's whole change read as one
  patch and matched against each commit on `main` since the branch diverged that touched
  those files. The patch travels as bytes, the names are read NUL-delimited and both reads
  of the patch ask for no colour, so a Latin-1 file, a name like `café.txt` or a
  `color.ui=always` setting is read as it is rather than failing the read, naming no file
  or yielding no patch id. Without those reads the case the tool exists for would report
  as work to push. A shallow checkout is refused rather than answered: a count or an
  ancestry test that stops at the shallow boundary is a guess, so the refusal names
  `git fetch --unshallow` and fetches nothing itself. A branch the merge retired is still
  read as retired when a commit has been added locally afterwards, because the last
  fetch's tracking ref is evidence that
  the name existed and that the work on it landed. `Tools/test_pre_push.py` builds
  throwaway repositories and pins a merged branch, a branch of several commits merged as
  one, one ahead, one behind, a branch whose remote is gone, a detached HEAD, a shallow
  clone, a hook's arguments and the flag that keeps colour out of a patch.
- `Tools/check-security-alerts.py` holds `docs/Security-Alerts.md` to the code-scanning API,
  so the register cannot drift again: it reads the `Open alerts` and `Dismissed` rows and
  every alert row, asks the API for that tool's alerts in each state, and fails naming the
  alert or the count row when the two disagree — an open alert with no row, a row for an
  alert the API does not hold, a dismissal that has not landed, or a reading table it can no
  longer parse. `.github/workflows/security-scan.yml` runs it on every push to `main`, on the
  weekly cron and on demand, with `security-events: read`; pull requests skip it because the
  register records GitHub's stored state rather than the commit under test. Each finding is
  also written as an `::error` annotation on the register and to the run's step summary, and
  a disagreement is read a second time so an alert dismissed between the two API reads is
  reported as a move rather than as drift; the state column is found by its header, so a
  column added after `State` cannot flip every row. The read's retry and rate-limit wording
  come from `Tools/check-ruleset.py` rather than a second copy, and
  `Tools/test_check_security_alerts.py` pins each disagreement offline beside the shipped
  register's own rows.
- The main health audit's dated notice and its `escalate: ` line are annotations on its
  check run as well as log lines: `Tools/check-main-health.py` prints each as a `::notice`
  or `::warning` workflow command, which GitHub shows on the run's page and answers from
  the check run's annotations endpoint without a token, where the log needed one. The
  command escapes a title's colon and a check's `%` or newline, so a check named to look
  like a command cannot end it early, and GitHub's ten-per-level cap is what stops a wider
  streak from writing more. `Tools/test_check_main_health.py` pins the notice, the
  escalation, the escapes and a run with nothing to report writing neither.
- The main health audit gives a non-required check a deadline rather than noticing it on
  every run forever: it walks back past the five-commit window while each commit ran the
  check red, dates the oldest commit that concluded it red, and past seven days
  (`--deadline-days`) prints one `escalate: ` line instead of the notice. The walk follows
  the listing onto its next page when the commits it was handed run out, because a bound of
  one page dated this repository's four-day `Workers Builds` streak as a few hours old and
  no run could ever have escalated it; it pays one check-run read per commit walked, shared
  by every check red there, stops at the first commit that concluded it green or did not
  report it and at `WALK_LIMIT` commits, and walks to that boundary rather than stopping at
  the first date old enough to escalate, since a commit's date is when it was written rather
  than when it landed.
  `.github/workflows/main-health-audit.yml` files one issue for those lines, found by its
  title, and closes it when a run prints none, so a run every fifteen minutes files one
  issue instead of ninety-six; it still does not fail the audit, since a check nothing
  requires cannot gate a merge and no push repairs a build that fails before it reads the
  tree. A listing that carries no date for the commit the walk reached leaves the notice
  as it was and warns, rather than failing a tip whose required checks are fine, and so
  does a read that fails in the walk: the notice keeps the dates the walk reached. Every
  page of that listing asks for the tip the audit judged rather than the branch name, so a
  push between two pages cannot shift the history under the walk and spend its bound on a
  commit it already read, and the walk stops at a wall-clock budget measured from the
  audit's start — `WALK_SECONDS`, seven of the job's ten minutes — keeping the dates it
  reached rather than leaving a slow API to have the runner cancel the job before the
  audit prints the tip it already judged. That budget holds one read's worst case back,
  since the walk reads its clock before a read rather than during one: the read it starts
  last can still time out and retry, and the room kept for it is counted from the attempts
  and the delay `Tools/check-ruleset.py` retries with, so a read begun at the end still
  lands inside the job. A commit's check runs can take several pages, so each page asks
  that clock before it is requested: a slow page stops the walk where it is instead of
  spending the job on the pages behind it, and the notices keep the dates it reached. A
  walk that stops on that budget says so in one `walk: incomplete` line, and the workflow
  leaves the deadline issue open on it instead of reading a run that escalated nothing as
  a clear: a walk that stopped short of the deadline never dated the streak past it, so the
  issue stays for a run that can. `Tools/test_check_main_health.py` pins the walk, its
  bound, the shared read for two reds, the pinned pages, the budget, the room one read
  needs inside it, the paged read it cuts there, the line a stopped walk prints, the
  failed-read fallback, the deadline and the undated case.
- `Tools/check-doc-width.py` holds the rest of the Markdown prose to the 93 columns the
  changelog is held to — `README.md`, `CONTRIBUTING.md`, the other notes at the root, every
  file under `docs/`, `.github/` with its issue and pull-request templates, each release's
  notes and the wheel note — and wraps the 29 paragraphs that had drifted past it, a release
  note among them, every word unchanged. The rules live in `Tools/prose_width.py`,
  which the changelog check now reads too: fenced code, table rows and headings cannot be
  wrapped, and a line holding one run longer than the limit — a link whose URL alone is past
  it — is left alone rather than broken. `docs/Workers-Builds.md` and the record beside it
  stay out, since that text is the app's and `Tools/check-runbook-copies.py` compares the two
  copies line by line. `Tools/test_check_doc_width.py` pins the exemptions, the scope and
  every covered file, and `Tools/run-tests.py` discovers both checks with no step of their
  own.
- `Tools/check-changelog-width.py` fails a `CHANGELOG.md` line past 93 columns, and
  `Tools/test_check_changelog_width.py` pins the boundary, the fenced-block exemption and
  the shipped file itself. The limit was the changelog's own, kept by hand, and thirty
  lines had drifted past it unnoticed; they are wrapped here with every word unchanged, so
  the rule now fails a run instead of waiting for a reader to notice. `Tools/run-tests.py`
  discovers the check, so it runs on both `Validate` legs with no step of its own.
- The five second deadline now covers the TLS handshake, and is tested rather than
  assumed: `Tools/check-conformance.py` connects to a fixture that dribbles handshake
  records it never finishes, and asserts both servers answer `DoH request exceeded 5
  seconds` and still answer a ping afterwards. The same session's ephemeral port pins the
  any-port policy, whose reasoning `docs/Modules.md` now records.
- `docs/Security-Alerts.md` records the 2026-12-08 dismissal of all ten `AI Scan` alerts
  (`#4`–`#13`), each fixed on `main` by PR #215, PR #220 or the commit that carries it: the
  open count is zero, and every dismissed row names its reason and the check that pins its
  fix.
- `Tools/check-conformance.py` now compares the two servers' DoH blocklists: it reads
  `BLOCKED_DOH_RANGES` from `server/index.js` and `BLOCKED_DOH_NETWORKS` from
  `server/index.py`, holds each to the check's own expected set and names any missing or
  unexpected range, then probes one literal from every expected range — including the NAT64
  prefixes `64:ff9b::/96` and `64:ff9b:1::/48` — and requires both servers to refuse it.
  The expected set is written down, so a range removed from both servers fails too.
- `Tools/test_check_conformance.py` pins that comparison: the shipped lists are the
  expected set, and a range removed from or added to one server or both produces a finding
  naming the server and the range, so a coordinated edit cannot pass either.
- Both servers refuse a URL containing a backslash or an IPv6 zone id with
  `url must be a valid HTTP(S) URL`, and Python canonicalises legacy numeric IPv4
  spellings — decimal, octal, hex (a bare `0x` part counts as zero), one to four parts, an
  optional trailing dot — the way Node's URL parser does, instead of leaving them to the
  platform resolver.
  `Tools/check-conformance.py` runs a corpus of those spellings plus percent-encoded hosts
  and canonical IPv6 forms: both servers must fail each with the same message, and none
  may reach the loopback fixture. The trailing-dot name `localhost.` may fail either way,
  since whether a platform resolves it differs — macOS answers it, Linux usually does
  not — but both servers must still return a failure and agree on it, and the check also
  reads each server's own numeric parser to require that a public spelling (`134744072`
  for `8.8.8.8`) is still canonicalised and stays eligible, so the parser cannot over-block.
- The Workers Builds runbook's Part G names the Builds API route that deletes the two build
  triggers no file in this repository can remove: `DELETE
  /accounts/<account id>/builds/triggers/<trigger_uuid>` with a token holding Workers CI
  Write, the two reads that find the trigger — the build's own record, keyed by the build
  id the check run carries as its `external_id`, or the Worker's trigger list — and the
  check that the trigger's `repo_connection.repo_name` is this repository before anything
  is deleted. The details Cloudflare's pages do not state are tagged **[unconfirmed]**, as
  the runbook's other unstated details are. A dated reading of `02d4c7c` records the two
  Workers Builds runs it carried, both failing in the same second, beside the eighteen
  other checks that ran on it. Both copies and the record's pin move together, and
  `Tools/check-runbook-copies.py` is what catches them parting.
- The ruleset and main-health audits' drill issues name every drill input the dispatch set,
  not only the branch that ran. With both `simulate_drift` and `simulate_failure` ticked,
  the issue used to say `(simulate_failure)` and nothing recorded that drift had been asked
  for too; both reporters now list the requested inputs in the order the workflow declares
  them, in the opening sentence and the closing sentence, so a combined dispatch reads as
  what it was. The canned `FAIL:` lines no longer name one input either, so the detail they
  quote cannot contradict the list above it. `Tools/ruleset-audit-issue.sh` derives the list
  from the flags it already receives, and `Tools/test_ruleset_audit_issue.py` pins a
  two-input run naming both while still printing only the first matching branch's wording.
- The main-health audit's issue body is composed in `Tools/main-health-issue.sh`, the way
  the ruleset audit's already was, so `Tools/test_main_health_issue.py` runs its four
  branches against fake logs on every `Tools/run-tests.py` instead of leaving three of
  them to a dispatch. The script derives the drill list from the flags it is handed,
  so a dispatch that ticks `simulate_failure` and `simulate_drift` names both in the
  opening and closing sentences, and one that adds `simulate_partial` names that too;
  the failure drill's sentence stays first, with the check-shaped drill's wording
  after it in the branch a real finding prints. The step keeps a body of its own for
  the run a failed checkout leaves no script at all, and `Tools/check-workflows.py`
  holds the invocation, its arguments, that fallback and each drill's sentence inside
  the branch it reaches.
- `Tools/check-runbook-copies.py` marks, in the step summary's diff, each of the doc's lines
  that no annotation holds: those lines are the only ones a pull request names nowhere, and
  the page printed them beside the annotated ones without saying which was which. Each
  `-` line past the step's ten errors and ten notices now ends in `← no annotation`, and the
  caption says what the mark means, so a divergence wider than the annotations can still be
  read line by line in one run. The mark is read off the hunk header that opens each run, so
  it stays on its own doc line where the unchanged lines split the diff, and the record's
  `+` lines are never marked — they are the text to copy. The count line above the diff no
  longer says those lines are left to the log alone: it says how many of them the summary's
  diff marks, so the page and the log are not read as two different sets of lines.
  `Tools/test_check_runbook_copies.py` (101 → 103 tests) pins the eight marks of a
  twenty-five-line divergence, the marks of the second hunk of a forty-line one, and that a
  fully annotated divergence carries no mark at all.
- `Tools/check-runbook-copies.py` spends its seven error annotations on a refused seal, a
  state line and a moved pin before any divergent doc line, so a divergence wide enough to
  fill the budget can no longer leave the fault that says the record is not the artifact's
  text unannotated. Those faults have no notice level behind the budget — only doc lines are
  promoted there — so a fifteen-line divergence beside a moved pin used to publish fifteen
  runbook annotations, leave the pin to the log, and count one fault as left out; the pin is
  now the first error, nine doc lines take the notices, and nothing is left out.
  `Tools/test_check_runbook_copies.py` (98 → 101 tests) pins the moved pin, the bad state
  line and the refused seal each ahead of a fifteen-line divergence.
- `Tools/check-runbook-copies.py` annotates and summarizes the failures that stop before the
  comparison: a symlinked, unreadable or non-UTF-8 copy, and a `--live` read without the
  revision it was read at. Each was refused with one line on stderr and nothing on the run
  page — no `::error`, no step summary — because the refusal returned before either was
  built, so the run could fail with an empty annotations list and no summary at all. Each is
  now annotated on the file that has to change — the copy, or the guard itself where the
  command line is the fault — and written to the step summary as a problem no diff carries.
  `Tools/test_check_runbook_copies.py` (94 → 98 tests) pins all four, annotation and summary
  both, including the path the guard names for its own command line.
- The scheduled audits are four everywhere the prose counts them, not three: the set
  `SCHEDULED_AUDITS` and the `*-audit.yml` files the watchdog reads include the
  verify-release audit, and `CONTRIBUTING.md`, `docs/Architecture.md`,
  `Tools/check-audit-runs.py`, `Tools/check-workflows.py`, `ci.yml`,
  `dispatch-stale-audits.yml` and their tests now say so. `Tools/check-counts.py` measures
  that number from `SCHEDULED_AUDITS`, so a fifth audit or a reworded sentence cannot put
  it back out of step, and the failures for a dropped cron or a dropped dispatch name the
  merge to `main` as the start that still runs the audit.
- `Tools/check-workflows.py` no longer says a dropped `schedule` or `workflow_dispatch`
  leaves a scheduled audit with no run at all: the audits also run on a push to `main`, so
  the header, `check_scheduled_audit`'s docstring and the failure it prints for a missing
  cron now name the cron and the hand start as what the loss takes away, with the push that
  keeps a run arriving either way.
- The prose that still treated a schedule's absence as something only `waiting` says where
  the recorded start now ends it: `Tools/check-audit-runs.py`'s header and `silence_note`
  no longer call the repository-wide scheduler reading the one thing that can tell a cron
  that has not come round from one GitHub is dropping, its dispatch comment scopes the
  same claim to a wait still running, `Tools/check-workflows.py`'s macOS rule no longer
  says nothing else watches that workflow (it leaves the list the watchdog ages once the
  trigger is gone), `docs/Architecture.md` gives the absence rule the start it is counted
  from, and `dispatch-stale-audits.yml`'s header names the schedule the press starts that
  never delivered a run at all.
- `Tools/check-workflows.py` and `CONTRIBUTING.md` no longer say a removed `codeql.yml`
  `schedule` leaves the weekly watch in `waiting` forever. It ages from the cron, the bound
  and the start point the file carries, so a file with no cron now fails that judged run
  itself — a `ci.yml` run later, naming the file rather than the edit. The header's claim
  that `codeql.yml` was the one schedule whose absence left its check passing went with the
  start point that ended it, and `check_codeql_schedule`'s docstring, its `CODEQL_WORKFLOW`
  note and its failure line now say what the check is for: holding the schedule where the
  removal lands, so the pull request that drops it fails instead of waiting for a later run
  to notice.
- `Tools/check-audit-runs.py` ages every schedule from a recorded start, not only the
  nightly: `SCHEDULE_SINCE` holds the moment each other `schedule:` reached `main`, the
  first slot of the cron the workflow carries is read forward from it, and a schedule that
  has never produced a run fails once that slot plus the bound has passed instead of
  sitting in `waiting` for good. A scheduled workflow with no record fails at once and names
  the constant to add it to, because an absence nothing can age is a schedule watched by
  nothing, and the press starts a schedule past that wait as it starts a stale one.
  `Tools/test_check_audit_runs.py` (171 → 183 tests) pins the record against the tree, each
  shipped cron's first slot, the fallback for a minute field the start reader does not
  evaluate, both ends of the wait, and the unrecorded failure in the judged run and in the
  press.
- `Tools/check-runbook-copies.py` spends the step's separate notice budget on the doc lines
  its seven error annotations cannot hold, and no longer takes an error slot away for the
  stale-pin `::warning`. GitHub counts errors, warnings and notices apart, so a doc changed
  on fifteen lines left eight of them unannotated while nine notice slots stood empty, and a
  warning cost a doc line the step had room for. The seven errors are still written first,
  with the runner's three lines left alone, and the next ten doc lines go out as `::notice`
  annotations on the same runbook lines; only doc lines are promoted that way — a refused
  seal or a moved pin stays counted in the log — and only what neither level holds is counted
  as left out. Every failure now writes the step summary, not only a doc-versus-record
  divergence: a state line that pins no key, a record that moved past its pin or a live read
  at a newer revision had nothing on the run page, and only the log named them. The summary
  counts the annotations by level and lists the problems no diff carries beside the whole
  diff, so a state-only failure gets that list where a divergence gets its diff.
  `Tools/test_check_runbook_copies.py` (88 → 94 tests) pins the notice count and the ten of
  its own level, the warning that costs no error slot, and the state-only,
  pin-beside-a-divergence and live summaries.
- `Tools/check-runbook-copies.py` says in one log line what it appended to
  `$GITHUB_STEP_SUMMARY`: the file's path, the bytes written, how many doc lines differ, how
  many faults it annotated and how many stayed in the log, and whether the whole diff went
  with them. GitHub shows a step summary on the run's page to a signed-in session, so the log
  had no way to say the write happened: a reader could see the guard fail and the summary
  claim in this file, and nothing that joined them. The line is plain text, not a `::notice`,
  so it takes none of the ten notice slots the divergent doc lines fill. The self-test (87 →
  88 tests) pins that one line and its numbers, and that neither a green run nor an
  unwritable summary prints it.
- `Tools/check-runbook-copies.py` stops three annotations short of GitHub's ten per step,
  so a large divergence no longer pushes the runner's own lines off the step. Ten was the
  whole budget and the step writes three of its own — `Tools/run-tests.py` names the guard
  and the self-test that re-runs it, one line each, and GitHub adds the step's own failure
  line — so ten changed doc lines filled the list and dropped all three, leaving a reader
  with diff lines and no script to open. The guard now annotates seven, one fewer when the
  pin's warning takes a slot of its own, and counts the rest in the log as before. The
  divergence is also appended to `$GITHUB_STEP_SUMMARY` when the step has one: the count of
  differing lines, faults annotated and faults left to the log, then the whole unified diff
  in a fence taller than any backtick run inside it, so every line past the cap stays
  readable without opening the log; a summary that cannot be written is a warning, not a
  second failure. `Tools/test_check_runbook_copies.py` (82 → 86 tests) pins the seven of
  ten, the warning's extra slot, the summary's count and all fifteen lines, a green run that
  writes no summary, and an unwritable summary.
- `Tools/check-workflows.py` holds `verify-release.yml`'s `tag` input to `required: true`.
  The report names the tag, and a dispatch sends only the inputs it is given, so an
  optional input lets a run start with none, verify nothing and file an issue naming no
  release; the flag was there but nothing in the tree said so, and dropping it left every
  check green. `Tools/test_check_workflows.py` adds a case for a missing input, one for
  `required: false` and one for an input that leaves the flag out, beside the shipped
  workflow's own.
- `Tools/check-audit-runs.py --dispatch-stale` starts the scheduled workflows the audits'
  lines do not cover, as well as the audits. A red line from `macos.yml`,
  `security-scan.yml` or `codeql.yml` named only the Actions tab, because the repair
  dispatched the four audits and nothing else: each is now judged by the newest run its own
  `schedule` created against the bound its cron allows, and started on the press's ref when
  it is past that and the file carries a `workflow_dispatch` — read from the `on:` block,
  and `codeql.yml` gains the trigger so the weekly scan can be started too. A workflow
  without that trigger fails the press and keeps the Actions-tab advice, and every line for
  one of these says what no dispatch can do: the run it starts is a `workflow_dispatch`, not
  a `schedule` run, so the cron's question is still open and the press counts it as started
  rather than repaired. A stale `macos.yml`, `security-scan.yml` or `codeql.yml` line now
  names that press, with the same caveat, instead of ending at the tab.
  `Tools/test_check_audit_runs.py` adds seventeen cases: the dispatch of a daily and a weekly
  schedule, the hold for a run already on its way, a schedule that never fired, one that
  cannot be read or aged, the refusal without a `workflow_dispatch`, the trigger read from
  `on:` in its block and flow shapes and not from a comment or a step, and that the press
  still reads neither the nightly nor the tip.
- `Tools/check-audit-runs.py` watches every workflow in the tree that carries a `schedule:`,
  instead of the audits by filename plus `ci.yml` and `codeql.yml` by name. `macos.yml`'s
  daily macOS checks and `security-scan.yml`'s weekly scan were scheduled and aged by
  nothing, so a cron that stopped left no trace anywhere; `security-scan.yml`'s last
  scheduled run was 138.9h old when this landed and nothing had reported it. Each is now
  judged by its newest `schedule` run, and a cron added to a new workflow is watched on the
  next run rather than waiting for a name to be added to the tool. The bound for those, and
  for `codeql.yml`'s weekly scan, is read from the cron itself — its longest slot plus a day
  — so the weekly scan is still judged against eight days while a daily cron is judged
  against two, and a cron whose slot cannot be read (a day of the month or a month) fails
  `Validate` instead of being aged against a number nothing derived.
  `Tools/test_check_audit_runs.py` adds seventeen cases: the derived set against the tree, a
  cron on a new workflow, a `cron:` printed inside a step, the slot arithmetic for daily,
  weekly and multi-day crons, the refusal of a month-shaped one, the two schedules that had
  no watch, and a daily `codeql.yml` cron moving the bound.
- `Tools/check-workflows.py` holds `codeql.yml` to a `schedule` whose cron fires at least
  weekly. `Tools/check-audit-runs.py` ages that cron's newest run against eight days, but a
  watch can only report a cron that stopped firing: with the `schedule` removed there is no
  run to age, and the weekly line printed `waiting` forever instead of failing. A dropped
  cron, a monthly one and one restricted to a single month now fail the check, while a
  weekly, several-days-a-week or daily cron passes; `Tools/test_check_workflows.py` adds
  nine cases, including the shipped workflow.
- `Tools/check-workflows.py` reads the guard mistake the verifier's first drill exposed in
  every workflow, not only `verify-release.yml`'s reporter. `failure()` and `success()`
  report the job the step runs in, and a job that waits on other jobs under `if: always()`
  is green however they concluded, so a step guarded on either is skipped on the run it
  exists for or runs when it should not. The new `check_needs_guards` rule fails such a
  guard and names `needs.<job>.result`, while a guard that already reads the conclusions,
  a job with `needs` but no `always()` and a job `always()` starts with no `needs` stay
  quiet; `Tools/test_check_workflows.py` pins each half. It takes the workflow-check count
  from 21 to 22.
- `Tools/check-runbook-copies.py --outline <file>` holds the record's trailing seal ids and
  hashes to the block outline the artifact serves. A text comparison cannot see a block the
  app re-sealed or renumbered: every word can still match while the record's seals name ids
  the doc no longer has, so the new mode requires each seal to resolve to a block with the
  hash it recorded, annotates a seal that does not on its own line, and also refuses an
  outline that does not say how many blocks it lists, lists a line that is not a block,
  gives one block twice, or counts them wrongly. It reads no text and writes nothing, so it
  is run beside `--live`, not instead of it. `Tools/test_check_runbook_copies.py` pins a
  matching outline, a re-sealed id, a renumbered hash, a block named by its default
  `b-<hash>`, the malformed outlines, and a run that checks both reads at once.
- `verify-release.yml`'s report steps are guarded on the verifications' conclusions rather
  than on `failure()` and `success()`. Those report the report job's own status, and a job
  that `if: always()` let start is green whatever its needs concluded, so a red
  verification skipped the filing step and ran the closer instead: the first
  `simulate_failure` drill against a published tag filed nothing and would have closed an
  open report. The filing step now runs when either verification concluded `failure` and
  the closer when both concluded `success`, and `Tools/check-workflows.py`'s
  `check_verify_report` reads each guard for both jobs' results in `needs.<job>.result` in
  place of the two functions, so a guard that cannot see the failure fails `Validate`.
  `Tools/test_check_workflows.py` adds two cases, one per step, that pin the old spelling
  failing.
- `Tools/check-audit-runs.py`'s dedupe lookup asks for runs on the ref the press dispatches
  on, beside the newest-run list it already read. The listing carried no branch, so a run
  queued or working on another ref counted as the audit's own and suppressed the dispatch
  `main` needed: the audit stayed stale while nothing was on its way there.
  `--dispatch-stale` dispatches on `--ref` (`main` by default), so the lookup now carries
  the same ref, and
  `open_runs_url` says why. `Tools/test_check_audit_runs.py` pins the URL the lookup builds
  for the default ref, records and checks the one the repair actually asks for, and pins
  that `--ref release` reads `release`'s runs rather than `main`'s.
- `Tools/check-audit-runs.py` reads each audit's last success on `main` rather than
  anywhere in the repository. The push and `schedule` triggers fire on `main` only, so a
  success on another ref — a pull request's branch, or a dispatch someone pointed
  elsewhere — proves that copy runs and says nothing about the audit this watches;
  counting it would let a `main` whose triggers have stopped read as fresh for another day
  and a half. The lookup
  carries `branch=main` beside `status=success`, and `--dispatch-stale` reads through the
  same call, so the drill, the repair and the required check all age the same row.
  `Tools/test_check_audit_runs.py` pins the URL the lookup builds and the one both modes
  ask for, and its run fixtures key the tip lookup by `head_sha` so a success answer cannot
  be read as a run at the tip.
- `Tools/check-audit-runs.py` refuses a `--dispatch-stale` press whose bound is below its
  own 36 hours while any audit is already past that bound. The `0` drill exists to reach
  the dedupe lookup and the dispatch POST on a tree whose audits are all fresh, and every
  run it starts becomes that audit's last success: an audit already past the bound would
  have its finding — a cron that has stopped, the one thing this watchdog exists to report
  — replaced by a fresh success for the next day and a half. The refusal is in the press
  because the rows cannot be told apart afterwards: a drill's audit run and a repair's are
  the same `workflow_dispatch` of the same workflow on the same ref by the same bot, and
  the inputs a dispatch carries are not on the run it creates, so leaving the drill's runs
  out of the last-success lookup would need a `run-name` in each of the three audits
  naming an input the dispatcher passes. A press at the default bound is unchanged and is
  what repairs a tree that is not fresh; the drill now runs only on one the watchdog calls
  fresh. `Tools/test_check_audit_runs.py` pins the refusal before any dispatch, every
  audit read once before it, a fresh tree still starting all three, a never-succeeded
  audit refused, a success exactly at the bound not refused, and an unreadable lookup
  leaving the drill passing.
- `Tools/check-runbook-copies.py --live <file> --revision <n>` holds the pinned revision and
  the recorded text to a read of the Freebuff doc itself. The tree can only compare the
  record and the pin with each other, so a doc edited after it was recorded left every check
  green while the copy a reader opens had moved; nothing in the repository can read the doc,
  and CI has no session to, so the read is the doc's text as the app serves it plus the
  revision the app shows, made by a maintainer or an agent with the doc open. A pass prints
  the revision and artifact the pin is current at; a text that moved is refused with the
  unified diff from the record to the read, a newer revision says whether the text moved
  with it, an older one says to reload the doc, and nothing is written either way.
  `Tools/test_check_runbook_copies.py` (55 → 64 tests) pins each of those, a read without
  the seal lines, and that a failing live run leaves the record and the state byte for byte
  as they were. `CONTRIBUTING.md` says where the read comes from and why CI cannot make it.
- The `max_age_hours` note in
  `.github/workflows/dispatch-stale-audits.yml`, `CONTRIBUTING.md`, `README.md` and
  `Tools/check-workflows.py` now records what a `0` press spends as well as
  what it proves. When nothing is stale it starts all three audits, and each success it
  starts is a fresh success to the watchdog, so a genuine fault appearing in the following
  36 hours — the bound a default press and the required `Validate` check use — is not
  reported until the drill's own successes age past it. The drill is a log to read, not a
  repair to run over a tree whose audits may already be red.
- `.github/workflows/verify-release.yml` reports a verification that fails in an issue
  instead of leaving it a red row on a tag nobody opens again. The `report` job waits on
  both verification jobs with `if: always()` — a job that `needs` them runs only when they
  pass, so the failure report would be the one thing never reached — and files from the
  step guarded by `if: failure()` the tag, both assets with their sizes and the digest the
  served archive hashes to against the one `SHA256SUMS` records: where the bytes diverged,
  so the issue is the finding rather than a pointer to a log, and which of the two jobs
  was red. The body quotes the download's error through `Tools/cap-issue-body.sh`, since a
  `gh` error is the one input nobody bounds, and a later verification of the same tag
  closes the issue from the step guarded by `if: success()`. `Tools/check-workflows.py`
  gains a `check_verify_report` rule, so a `verify-release.yml` that drops the reporter,
  the job's `always()` or its two guards, either verification from `needs`,
  `issues: write`, the title, the tag, a token or repository, pipefail, either asset, the
  digest comparison, the pinned lookup, the cap or the closer fails `Validate`.
- `verify-release.yml` carries a `simulate_failure` drill, so its report and close steps run
  on GitHub instead of waiting for a broken release. Both steps are the half a passing
  verification never reaches, and the only other way to reach them is a release whose
  served bytes are wrong — which is the fault the verifier exists to catch, so staging one
  would ship exactly the bytes nobody checked. A dispatch that sets the boolean, false by
  default and unsettable by a `release: published` event, fails the Linux job with one
  canned `FAIL: ` line before anything is downloaded; the reporter then files its issue and
  asks that input before it prints the wording a real failure uses, so a drilled issue
  opens by saying no release was verified rather than accusing one, and a later passing
  run can close a drill issue that is still open. The drill writes a distinct
  `<!-- failure-report-drill: ... -->` marker and its body and legacy drill lines are
  excluded from failure history, so a drill cannot reopen or keep open a genuine tag
  alert. `Tools/check-workflows.py`'s `check_verify_report` also holds the input to a
  boolean defaulting to false, the drill step to a job the report waits on and an exit
  that fails it, and the reporter to that ordering with the honest sentence inside the
  branch the input selects; `Tools/test_check_workflows.py` pins each half.
- `.github/workflows/verify-release-audit.yml` reads every published release back for a
  green `verify-release.yml` run created after it was published. The dispatch in
  `release.yml` only asks GitHub for a run: a refused dispatch, a verifier that concluded
  red, or a release published by hand leaves a live release whose served bytes nobody
  checked, and nothing else here reads a tag's runs, so the only trace was a red row in
  the Actions tab on a tag nobody opens again. `Tools/check-verify-release.py` asks for the
  newest published releases, skips drafts and judges prereleases, and for each release
  without a run created at or after its publish that concluded `success` prints how many
  runs came after the publish and what they concluded, so a red verifier reads differently
  from a missing one; it never compares a run's ref with the tag, because the verifier is
  dispatched on the default branch by design, and a release published before the audit
  existed is judged too rather than exempted. `Tools/check-workflows.py`'s
  `SCHEDULED_AUDITS` gains it as a fourth entry, so it keeps the cron, the merge trigger,
  the token, the issue that failures open, refresh and close, and the `simulate_failure`
  drill, and `Tools/check-audit-runs.py`'s `*-audit.yml` glob enrols it in the watchdog
  without naming it. `Tools/test_check_verify_release.py` pins the judgement and each way a
  release can be unverified.
- `.github/workflows/dispatch-stale-audits.yml` prints the address of every run it starts. A
  dispatch answers 204 with no body, so `Tools/check-audit-runs.py` reads the listing after
  it and names the newest run of that workflow on that ref whose id is past every id the
  lookup before the dispatch showed, read again a few times because GitHub writes the run a
  moment after the answer. A press's log is now the record of what it actually started rather
  than a count a reader matches against the Actions tab by hand; a run GitHub has not written
  yet is said so without failing the press, since the dispatch itself succeeded.
  `Tools/test_check_audit_runs.py` pins the printed address, the older run that must not be
  offered as the new one, an answer without `html_url`, and a listing that cannot be
  answered.
- `release.yml` dispatches `verify-release.yml` for its tag once the publish step has
  published it. A release published with the run's `GITHUB_TOKEN` starts no workflow — GitHub
  suppresses every event that token creates, `release: published` included — so v1.0.1's tag
  day went live with no verification run behind it and the served bytes were only checked
  once one was dispatched by hand. The dispatch names the default branch rather than the tag,
  so a fix to the verifier still applies to a release already published, and the job now
  holds `actions: write` for it. `Tools/check-workflows.py` fails a `release.yml` that loses
  the step, the tag input, the default-branch ref, the order after the publish or the
  permission, and `Tools/test_check_workflows.py` pins each half.
- `Tools/check-audit-runs.py` now also asks whether `ci.yml`'s own nightly run still
  happens. That `schedule` is the only run that judges a tip of `main` nothing else
  touches — the tip check leaves a merge younger than its grace to a later run, and a
  repository nothing else touches produces none of the others — so a cron GitHub stops
  creating would leave the tip unjudged with every check here still green: the audits'
  own last successes stay fresh, and the tip lookup reads the audits' runs at the tip
  rather than this workflow's schedule. The newest run the `schedule` event created is
  aged against the same bound as the audits, exclusive and for the same reason, and any
  conclusion counts, since the question is whether the cron fired and a red nightly
  reports itself as a required check on the tip. The lookup filters by `event=schedule`
  rather than reading the workflow's newest run, which would be a push or a pull request
  and would read as a fresh cron forever. A `schedule` that has never produced a run is
  `waiting` and not red, because a cron that has not come round yet looks exactly like one
  GitHub is dropping, and the line reports which of the two it can see: it reads the
  repository's own scheduled runs, where another workflow's cron firing means the
  scheduler is alive here and the silence is this workflow's, and nothing firing anywhere
  leaves the question one level out. Run against the live repository it prints `waiting`
  with "GitHub's scheduler is alive here", which is the state that prompted it:
  `ci.yml`'s cron has created no run while the macOS and pin audits' crons fired that
  morning. `Tools/test_check_audit_runs.py` pins a nightly that fired, one past the bound,
  one failed by a `--max-age-hours` it did not set, a red one that still proves the cron
  fires, both never-fired readings, an unreadable date, an unanswerable request, the
  repair mode not reading it at all, and the watched name held equal to the workflow the
  rules name their required checks in.
- The daily schedule in `ci.yml` records what it costs, in its own comment and in
  `CONTRIBUTING.md`: the measured price of the nightly `Validate` run — seven jobs, 133
  job-seconds (about 2.2 job-minutes) and 42 seconds wall on the CI run for `1c3e6be`, the
  watchdog step 1 second on each of the two `Validate` legs, the Windows live trace 3
  seconds and the release archive build under a second — beside the two alternatives
  weighed and not taken: a job-level `if:` that skips the rest on a schedule, refused by
  `Tools/check-workflows.py` on a required job because a required check that reports
  `skipped` passes, and a separate workflow running only the watchdog, which is a second
  copy of the command and a failure that only a red row in the Actions tab records. The
  schedule itself is unchanged at `23 5 * * *`: the note is what lets a reader judge
  whether repeating the suite every morning is still worth its runner time, rather than
  taking the choice on trust.
- `Tools/check-runbook-copies.py` fails when `docs/Workers-Builds.md` and the text the
  Workers Builds runbook artifact serves differ, naming the first line where they do with
  both lines. The artifact's text is kept beside the doc in
  `docs/Workers-Builds.artifact.md`, its trailing `[//]: # "fb-suggestion: …"` seal lines
  included, and `docs/Workers-Builds.state` pins the artifact, the revision the record was
  read at and the record's digest — so a record that moved after it was pinned is refused
  rather than compared with a doc edited beside it. An edit made to the doc, the record
  and the state together still passes: the pin catches one copy moving alone, not a hand
  made change to all three. Every seal has to decode to one block id, one kind and one
  hash, used once, because a record without them is the doc copied beside itself.
  `Tools/test_check_runbook_copies.py` pins the agreeing case and each way the two can
  differ.
- `.github/workflows/dispatch-stale-audits.yml` carries a concurrency group every press
  shares, so two presses take turns instead of both reading the dedupe lookup before either
  had dispatched and starting the same three runs. A press that waits skips the runs the
  first started that are still queued or working when its lookup runs; one that concluded
  while it waited is dispatched again — main-health finished in nine seconds during the drill
  — so the group narrows the overlap rather than removing it. It is the one group in the
  repository not keyed on `github.run_id`, because the point is for presses to queue behind
  each other, and `cancel-in-progress` stays false so a press is never stopped with part of
  the three started. `Tools/check-workflows.py` fails when the group is gone, keyed per run,
  nameless or given a `cancel-in-progress` that is not false.
- `.github/workflows/dispatch-stale-audits.yml` takes a `max_age_hours` input, defaulting to
  the script's 36 hours, and passes it as `--max-age-hours`. A hand dispatch with `0` makes
  every audit stale, which is the only way to exercise the rest of `--dispatch-stale` on
  GitHub: the fresh line returns before both the dedupe lookup and the dispatch POST, so a
  repository whose audits are all current never proves either works. The default keeps an
  unpressed value judging what the watchdog judged, and `Tools/check-workflows.py` fails
  when the input loses that default — which it reads from the script's own
  `MAX_AGE_HOURS`, rather than keeping a second copy that can part from it — when the step
  passes a literal bound, and when no `--max-age-hours` is passed at all.
- The stale-audit failure line names `.github/workflows/dispatch-stale-audits.yml` instead
  of telling the reader to dispatch "the workflow" by hand: the required `Validate` job
  that prints it holds `actions: read`, so the line is the only place a reader reaching it
  from a red check learns which file can start the missing run.
  `Tools/test_check_audit_runs.py` pins the path, the Actions-tab step and the absence of
  the wording it replaced.
- `Tools/check-audit-runs.py` now also fails when a merge to `main` produced no run for one
  of the three audits. Every audit carries a push-to-`main` trigger, and the merge is what
  keeps it fresh where the cron never fires — but GitHub creates no run at all for a commit
  whose message carries its skip token, and a squash merge can carry one in the body it
  concatenates, so a merge can land with none of the three asked and nothing in the Actions
  tab to say so. The required `Validate` job read only the last success before, which cannot
  see that: the success from before the merge is still a day and a half young. It now also
  reads the tip of `main` and asks each audit for a run there, whatever event created it,
  because a dispatch at that tip audits the same state a push there would have. The tip is
  judged rather than a window of commits because a run cannot be created for an old commit
  after the fact: dispatching the three audits closes an open tip, while a later run covers
  an older one. The push that landed the tip is not judged, since it is still creating the
  three runs the check looks for, and neither is a tag build: `release.yml` calls `ci.yml`,
  and a called workflow receives its caller's event and ref, so the tag's push arrives
  looking like a push and only the ref shows the commit being released is not `main`'s tip. A
  pull request, a dispatch or a later push judges it, and a failure is confirmed from a
  second read of `main`, so a tip that advances mid-check cannot fail it. The per-audit
  lookup filters by the tip's sha rather than listing runs, so a page of newer runs cannot
  hide it. A merge younger than `--grace-minutes` (5) is not judged yet — GitHub writes the
  three audit runs just after the push, so a `Validate` reading the new tip in that gap would
  be racing them. The commit does not move, so the next run against it judges it, and
  `Validate` now also runs on a daily schedule: the scheduled run starts on `main` against a
  tip hours old, with the audit runs long written, so a repository with no activity judges
  the tip the next morning, and a failure there reaches a reader through the main-health
  audit, which files an issue for a red required check on the tip.
  `Tools/check-workflows.py`'s nineteenth rule holds that cron, and
  `Tools/test_check_workflows.py` pins a dropped one and a cron that does not fire every day.
  The bound is measured again if the tip moves while a failure is confirmed, a committer date
  ahead of the clock counts as no age, and a negative, NaN or infinite bound is refused.
  `Tools/test_check_audit_runs.py` pins each way, the young tip included. `--dispatch-stale`
  does not judge the tip: a missing run there is not a stale audit that mode can dispatch.
- `Tools/check-audit-runs.py` can repair what it reports: `--dispatch-stale` starts a run for
  each audit it would have failed — one that is stale and one that has never succeeded — on
  `main` (or `--ref`), after asking whether that audit already has a run queued or working
  and leaving that one alone, because no audit carries a `concurrency:` group and a second
  run would conclude too and comment on the same issue. A dispatch GitHub refuses fails the
  mode, since the audit stays stale; a lookup it cannot answer is printed as `unknown` and
  passes with nothing started, since a guess could double a run. The mode is run by
  `.github/workflows/dispatch-stale-audits.yml`, a hand dispatch and nothing else: starting a
  run is `actions: write`, and the required `Validate` job runs for every pull request, so it
  keeps `actions: read` and the write lives where someone asked for it.
  `Tools/check-workflows.py`'s eighteenth rule holds the workflow to its one trigger, its
  single write scope, its command and the job's own token, holds `ci.yml` to `actions: read`,
  and fails when the flag appears in any other workflow; `Tools/test_check_audit_runs.py`
  pins the dispatch, the dedupe, the refused dispatch and the unknown lookup.
- The main-health audit has a second dispatch-only drill, `simulate_drift`, like the ruleset
  audit's: it writes a canned `FAIL: ` line shaped like a finding and fails, so the branch
  that reports a check red on the tip of `main` — and the closing text it prints — runs on
  real GitHub. The first drill's issue must not read as a fault, so it never reaches that
  branch, and the real wording had only ever been pinned offline. Its issue still opens with
  the sentence saying the failure was asked for, added ahead of the claim rather than taking
  a branch of its own. `Tools/check-workflows.py` holds it to a boolean input defaulting to
  false, its log, a `FAIL: ` line, an ungated audit step, a guard after the wording it
  reaches — after the entry's `anchor` for main-health, whose earlier branches open with the
  same sentence — and the honest sentence still printed; six cases pin it on the shipped
  workflow.
- The main-health audit's closer has a third dispatch-only drill, `simulate_partial`: a
  passing run while a required context is still queued or missing inside the grace window
  is a state a settled `main` cannot be made to produce, so the drill stages it. Its step
  runs after the audit — before it, the tip's judgment would overwrite the staged one —
  replaces `main-health.log` with one canned `state: partial` line and succeeds, because the
  closer runs only on a pass, and the comment the closer files opens with the sentence
  saying nothing was judged before quoting the weaker one. `Tools/check-workflows.py` holds
  the input to a boolean defaulting to false, the step to its marker, its log, that state
  line, no `exit 1` and a position after the audit, and the closer to that honest sentence
  inside the branch the input selects; eleven cases pin it on the shipped workflow.
- The scheduled-audit rule in `Tools/check-workflows.py` now also fails when
  `pin-audit.yml` or `ruleset-audit.yml` loses its push-to-`main` trigger, or keeps one
  that does not reach `main`: a `branches:` list naming only other branches, a
  `branches-ignore:` naming `main`, a filter on tags alone, or no `push:` at all. The
  merge is the run that keeps `Tools/check-audit-runs.py` green where GitHub does not
  create the cron's run, so the trigger is what the required `Validate` step depends on
  and what a later edit would remove without a word. The filter is read with GitHub's own
  pattern syntax and order — `*` and `**`, the `?` and `+` quantifiers, `[!x]` classes,
  and a leading `!` that a later pattern can undo — so `["*", "!main"]` fails while
  `["*", "!main", "main"]`, `ma+in` and a bare `push:` pass. `Tools/test_check_workflows.py`
  pins each way, and the daily cron the rule already required stays required beside it.
- That rule now covers `main-health-audit.yml` too: its cron had produced no run when that
  rule was written, so every run it had was a push or a hand dispatch, and
  `Tools/check-audit-runs.py` reads it from inside the required `Validate` job, so a merge
  to `main` keeps it fresh. Its first scheduled run came at 13:28:05Z on 2026-12-04, which
  the workflow header dates. The
  workflow already carried the trigger; the rule and
  `Tools/test_check_workflows.py`'s cases against the shipped file now keep it there, and
  `main-health-audit.yml`'s own comment says why. Those cases also cover a `paths:` or
  `paths-ignore:` filter, either of which can run nothing for a merge — `paths` unless
  every changed file matches, `paths-ignore` when all of them are ignored — and a `push:`
  that is neither a mapping nor null, which GitHub cannot read at all.
- `pin-audit.yml` and `ruleset-audit.yml` now run on a push to `main` as well as on their
  daily cron. `Tools/check-audit-runs.py` fails the required `Validate` job when a watched
  audit has not succeeded for a day and a half, and every run either audit had was a hand
  dispatch when this was written: moving the comment that sat between the `schedule:` key
  and its `- cron:` entry produced no run that afternoon either. The pin audit's cron
  produced its first scheduled run at 06:44:38Z on 2026-12-04 and main-health's at
  13:28:05Z; the ruleset audit's has still to arrive, and `Tools/check-audit-runs.py`
  prints the count on every judged run. A merge refreshes the two audits the watchdog
  reads, the way
  `main-health-audit.yml` already refreshes itself, so a schedule that GitHub does not
  create at its minute is not what makes the watchdog go red.
- `Tools/test_run_tests.py` now fails when a green run of the suite prints an `::error`
  annotation: a passing child adds only its `::group::` pair, so a line starting with
  `::error` says a run that did not fail is annotating anyway. The suite printed two of
  them on every green run until its own self-tests stopped letting the runner's output
  through, and nothing would have caught the next one.
- The ruleset audit's issue body now lives in `Tools/ruleset-audit-issue.sh` instead of the
  workflow step, so its four branches — a drilled run, a run that left no log, one whose
  output named no check, and one that found something — are run against fake logs by
  `Tools/test_ruleset_audit_issue.py` on every `Tools/run-tests.py` run instead of only by
  a dispatch. The step hands the script the log, the run URL and the four drill inputs
  unchanged, and writes the issue body itself whenever the script composed none — a failed
  checkout, an unreadable script, or one that exited nonzero — so that run still files an
  issue instead of dying before `gh`; it also names `GH_REPO` from the context, since a
  failed checkout leaves `gh` no `origin` to infer. `Tools/check-workflows.py` holds the
  step to starting the script as its own command (an `echo` beside it is a mention, not a
  run), to passing `--log`, `--run-url` and every drill input on the command's own lines,
  and to keeping that fallback and the file it writes, then holds the script to a branch
  per drill with that drill's sentence inside the guard that drill sets rather than merely
  inside the branch, the claim still printed, and the self-test still launching the script;
  the drill steps, their inputs and the dispatch-only shapes are unchanged, and a dispatch
  that ticks two drills files the first branch that matches instead of being refused.
- A sixteenth rule in `Tools/check-workflows.py`: every `uses:` must come from an owner
  the repository's Actions allow-list permits — `actions`, `github`, or the repository's
  own owner — and a `docker://` image is refused outright, because GitHub refuses the
  whole workflow at startup for a reference the policy does not allow, and the run then
  arrives with no job under it to read: no check that lives in a workflow can report it.
  A local `uses:` must be something GitHub can execute for the same reason — a step's
  action directory under `.github/` holding `action.yml` or `action.yaml`, a job's
  existing reusable workflow under `.github/workflows/` — and the path is resolved first,
  so one written with `..` cannot climb out of `.github/` and pass as an allowed path.
  Verification cannot be read from a reference, so a third-party action is
  refused rather than assumed and the owner list is the one place to record an exception.
  `Tools/test_check_workflows.py` pins each shape and the shipped tree. The sweep that
  prompted it found one offender: the `softprops/action-gh-release` step in
  `release.yml`, whose Marketplace listing reports `isVerifiedOwner: false`, so the
  Release workflow would have failed to start on the next tag.
- `.github/workflows/release.yml` publishes with `gh` instead of that action: the job
  already holds `contents: write` and the runner ships `gh`, so the step needs no action
  at all and the release no longer depends on one the allow-list refuses. A dispatch for
  a tag whose release already exists edits that release and re-uploads its assets with
  `--clobber`, which is what the action did; `gh release create` alone would have failed
  on the existing tag. The step decides that from the releases list rather than from one
  by-tag call: `/releases/tags/{tag}` is documented to return published releases only,
  and the draft `gh release view` can additionally reach comes from a second lookup
  inside the CLI, so a draft left by a run that stopped between the create and its upload
  could read as absent and the create that followed was refused because the tag already
  had a release.
  The list holds drafts for a token that can write, a lookup that fails now fails the
  step instead of reading as "nothing there", and a published release is left published
  instead of being asked to publish again. `Tools/test_release_publish.py` runs the
  step's own `run:` block against a fake `gh` for each state — the create, the update,
  and the draft published last — so the recovery path is exercised on every suite run
  instead of on the tag it exists for.
- That step now publishes a leftover draft only after reading its assets back: before
  `--draft=false` it lists the draft's own assets from the same releases list and fails,
  leaving the draft a draft, unless both `mcp-installer-pack.tar.gz` and `SHA256SUMS` are
  there. The flip to published is one-way and the release page is what users and
  `verify-release.yml` read, and until now it rested on `gh release upload`'s exit status:
  a draft left by a run that stopped between its create and its uploads holds only the
  files that arrived, and publishing it puts the pack up with no checksum beside it, which
  the verifier only reports after the fact. The readback is filtered to the draft, so a
  published release is not asked for its assets and is left published. A failed readback
  ends the step rather than publishing anyway. `Tools/test_release_publish.py` pins the
  missing-asset, empty-draft and failed-lookup cases beside the existing ones.
- Two more drills in `.github/workflows/ruleset-audit.yml`, the last the reporter has:
  `simulate_silence` fails the job without writing the log the reporter reads, so its
  branch for a run that printed nothing runs on real GitHub, and `simulate_traceback`
  writes a traceback holding no `FAIL: ` line, so the branch for an audit that stopped
  before naming a check runs too. Both are booleans defaulting to false, neither reads the
  stored ruleset, and each branch prefixes the sentence saying the failure was asked for to
  the wording it prints rather than taking a branch of its own. `Tools/check-workflows.py`
  holds each drill to its input, to the shape that reaches its branch — no log for the
  first, a log with no `FAIL: ` line for the second — keeps the audit step ungated on it,
  and holds the honest sentence *inside* that branch, with `Tools/test_check_workflows.py`
  pinning each way.
- `Tools/check-audit-runs.py` watches the two scheduled audits from inside the required
  `Validate` job: GitHub disables a `schedule` in a public repository after sixty days
  without activity and drops scheduled runs when their minute is busy, and the Actions tab
  keeps the last green row either way, so a schedule that stopped firing is the one
  failure the audits cannot report themselves. It asks the Actions API for each audit's
  newest successful run and fails when that run is older than a day and a half
  (`--max-age-hours`, exclusive), when the audit has never succeeded, or when no
  `*-audit.yml` is found to watch; the age is read from when the run concluded, and the
  line names the event, so a dispatch that proves the workflow works is not mistaken for
  the cron still firing. A refused, unreachable or unreadable answer prints `unknown` and
  passes, because a required check must not be blocked by an outage in the API that
  reports on the audits. `Tools/test_check_audit_runs.py` pins both sides of the bound, the
  never-succeeded and unknown paths, and the watched list, which it holds equal to
  `SCHEDULED_AUDITS` in `Tools/check-workflows.py` so a third audit cannot land unwatched.
- The scheduled-audit rule now also fails when a reporter posts its issue body from a file
  it never writes: `gh issue create` and `gh issue comment` read `--body-file`, so a name
  no redirection writes makes the post fail and files nothing — and the run it is filed
  for is the one that already left no log, which is the silence the rule exists to break.
  The check is independent of the sentence each drill branch prints, since a branch keeps
  its wording while the write it depends on can move to another file, with
  `Tools/test_check_workflows.py` pinning the mismatch.
- That rule now also holds the write to coming *before* the post that reads it: `gh` reads
  `--body-file` when the command runs, so a redirection below `gh issue create` or `gh
  issue comment` hands it a name that is not there yet. The write is in the step and the
  issue is still never filed — the same silence as a name nothing writes, one line further
  down — so the reporter has to write the file above the command that posts it,
  `Tools/test_check_workflows.py` pinning that case beside the missing-file one.
- `.github/workflows/pin-review.yml` now also triggers on `push` to `main`, so a workflow
  — and any pin in it — pushed straight to the branch is audited within seconds of
  landing instead of at 06:43 the next morning. A push is not a status check, so this
  trigger carries the `branches: [main]` filter the `pull_request` one must not, and the
  changed-file gate diffs the push's own range (`github.event.before` … `github.event.after`,
  or the whole commit on a branch's first push) rather than a pull request's. The job name
  — and so the check required on `main` — is unchanged, and the audit still runs only when
  a file under `.github/workflows/` changed.
- A second drill in `.github/workflows/ruleset-audit.yml`: `workflow_dispatch` declares
  `simulate_drift`, another boolean defaulting to false, and a dispatch that sets it writes
  one canned `FAIL: ` line shaped like a drift finding and fails the job, so the reporter's
  branch for a real drift is exercised against real GitHub and not only in unit tests. Its
  issue still opens with the sentence saying the failure was asked for, which the reporter
  prefixes to that wording rather than replacing it with a branch of its own, and nothing
  is read from the stored ruleset. `Tools/check-workflows.py` holds the drift step to its
  input, its log and a `FAIL: ` line, holds the input to a boolean defaulting to false,
  keeps the audit step ungated on it, and holds the reporter to reading it after the claim
  and to still printing that honest sentence, with `Tools/test_check_workflows.py` pinning
  each way.
- The scheduled-audit rule now fails when the reporter stops printing the wording its
  drill branch is ordered against, instead of treating a missing sentence as "nothing to
  compare" and passing: rewording that claim fails loudly and names the `SCHEDULED_AUDITS`
  entry to update with it. Both workflows are pinned both ways — the claim dropped, the
  claim ahead of the drill branch, and the claim after it.
- `Tools/test_retry_drift.py` compares the copies of `with_retries` and `retrieve` —
  `check-pins.py` and `check-ruleset.py` — as source, since
  each tool runs on its own and cannot import a shared module: the retry bounds
  (`ATTEMPTS`, `RETRY_DELAY`, `RETRY_STATUSES`), every statement of `with_retries` and the
  body of `retrieve` must match, so a fix that lands in one copy alone fails the suite
  naming the file instead of coming back as the same flake in the tools that were not
  edited. The two intended differences — the pins copy returning the response headers
  beside the body, and the ruleset copy defaulting its timeout — are reduced to a common
  shape, while a copy of either helper in `Tools/` that the list does not name fails the
  test rather than being compared with nothing
- `Tools/check-ruleset.py` judges the stored ruleset's `pull_request` rule as well: a
  ruleset that carries no such rule reopens direct pushes, where a commit never becomes a
  pull request and neither the pin review nor the required checks are ever created for it.
  A rule that is present passes whatever its approval settings, since those only add gates
  rather than lift one, so the audit holds the push gate and not the review policy; the
  message names the missing rule, and `Tools/test_check_ruleset.py` pins both halves
- The same dispatch-only drill in `.github/workflows/pin-audit.yml`, and both scheduled
  audits' reporters now ask `simulate_failure` before they print the wording a real failure
  uses: a drilled run's issue opens by saying no check was judged, so it no longer accuses a
  pin or a ruleset of a fault that was never found. `Tools/check-workflows.py` holds both
  workflows to the drill — its boolean input defaulting to false, the log it writes, the
  `FAIL: ` line it prints, the audit step never gated on the input, and the reporter asking
  first — and every drill self-test runs against both workflows
- A dispatch-only drill in `.github/workflows/ruleset-audit.yml`: `workflow_dispatch`
  declares `simulate_failure`, a boolean that defaults to false, and a dispatch that sets
  it writes one canned `FAIL: ` line to the log the reporter reads and fails the job, so the
  issue steps — opened by the first failure, commented on by later ones and closed when the
  audit passes — are exercised against real GitHub without editing the ruleset, which the
  drill neither reads nor changes. `Tools/check-workflows.py` holds the drill to that input
  and that log, to a `FAIL: ` line, and to never gating the audit step itself, with
  both-ways self-tests for each
- `.github/workflows/ruleset-audit.yml` reports a failure the way the pin audit does: one
  issue, opened by the first failed run with the `FAIL` lines in the body, refreshed by
  each later one and closed again when the audit passes, so a ruleset drift is read
  instead of sitting as a red scheduled row. The workflow asks for `issues: write` for it,
  and `Tools/check-workflows.py` holds both scheduled audits to the same steps — a daily
  cron, `workflow_dispatch`, a timeout, the script handed to an interpreter with
  `GITHUB_TOKEN`, a reporter guarded by `if: failure()`, a closer guarded by
  `if: success()`, one job-level `AUDIT_ISSUE`, `GH_TOKEN` and `set -o pipefail` — with
  both-ways self-tests over each workflow's own script and issue title
- A `trace` job in `.github/workflows/macos.yml` that runs `Tools/check-conformance.py
  --live-trace 127.0.0.1`, so both servers trace a route with the `traceroute` macOS ships
  instead of only the stub every other runner puts first on PATH. The check requires a
  completed, non-empty trace that names the destination on each server, and the step before
  it writes the binary the runner has and what it prints to the log, so a failure says what
  macOS did rather than only that no trace came back. The seventh rule in
  `Tools/check-workflows.py` keeps the job on a macOS runner and keeps the `--live-trace`
  argument, and its self-test pins a missing job, a job without the flag and a job on
  another runner.
- A `libressl` job in `.github/workflows/macos.yml`, with `Tools/check-libressl-vector.py`,
  which checks that the system LibreSSL on `macos-latest` accepts `-aes-256-cbc -pbkdf2 -iter
  600000 -md sha256` and derives the key OpenSSL 3 derives: a fixed passphrase, salt and
  plaintext make the ciphertext a test vector. The job names `/usr/bin/openssl` and passes
  `--expect-libressl`, because the image puts Homebrew's OpenSSL 4 first on PATH and a bare
  `openssl` would test that instead; a runner whose system binary is no longer LibreSSL fails
  rather than passing while the claim goes unchecked. `Tools/check-workflows.py` keeps the
  job in place, on macOS, with the flag and with that path, and its self-test pins each of
  those failures.
- `lint` runs `Tools/check-actionlint-image.py`, the last file in `Tools/` no workflow
  ran. The script verifies the bytes behind the actionlint digest that job already pulls —
  the pinned index, each layer's sha256, the extracted `actionlint` and `shellcheck` run
  from the repository root — so the image the required `lint` check uses is checked on
  every push instead of by hand. `NOT_IN_CI` in `Tools/check-workflows.py` is now empty,
  and the skip's reason in `Tools/run-tests.py` names the job that runs it, which is what
  `check_skipped_are_run` holds a reason to
- `Tools/check-ruleset.py` and `.github/workflows/ruleset-audit.yml`, daily and on demand:
  the ruleset that makes the required checks block lives in GitHub, not in the tree, so a
  context removed from it — or replaced by a name no workflow reports — left every check here
  green and the merge button back. The script compares the stored `required_status_checks`
  with the checks `main` pins (`REQUIRED_CONTEXTS` plus the pin review) and fails on a
  context the ruleset drops, one it carries that nothing pins (it can wait forever), a
  missing rule, a ruleset that is not `active`, a ruleset whose `target` is not `branch` (it
  then enforces on tags while `main` is blocked by nothing, since `~ALL` still covers the
  default branch), a `bypass_actors` entry, and a `ref_name` condition that no longer covers
  the default branch or excludes it. The read needs no secret on a public repository; a
  private one would need `Administration: read`, which a workflow cannot request and would
  have to come from a fine-grained token stored as `RULESET_TOKEN`. Its self-test pins each
  failure and each sound shape offline
- `Validate` installs PyYAML from two wheels committed under `Tools/wheels` with
  `--no-index`, instead of fetching the pinned `pyyaml==6.0.3` from PyPI on every pull
  request. `Validate` is a required check, so an index outage would have blocked a merge over
  a change with nothing wrong in it; the wheels carry the interpreter and platform tags of
  the two matrix legs (`cp38` on `ubuntu-22.04`, `cp312` on `ubuntu-latest`, both manylinux
  x86_64), and pip is told not to consult an index at all. `Tools/check-runtimes.py` grew the
  other half of the rule — `ci.yml`'s PyYAML install must pass `--no-index` — with a case for
  the flag and one for its absence, so the dependency cannot come back by dropping a single
  option
- The `Validate` and `Core checks` checks are required on `main` alongside the pin review,
  and so are `Validate release package`, `Validate Windows installers` and `Lint workflows
  and shell`. `ci.yml` reports all seven on every pull request — its `pull_request` trigger
  carries no `paths`, `branches` or `types` filter, no required job has an `if:`, and the
  matrix legs are the only thing that names the matrix ones — so requiring them leaves
  nothing pending. `windows` needs `package`, so a failed `package` reports it `skipped`,
  which GitHub counts as success; `package` is required too, so a skip only arrives beside
  a red required check. The names are the part worth writing down: each of the two `Core
  checks` ones is `Core checks (<leg>) / Core checks (<runner>)`, half of it built from
  `core-checks.yml`, so a rename in either file would report a check nothing requires while
  every pull request waited on one that is never created. The trigger rule in
  `Tools/check-workflows.py` now recomputes the names from the jobs, the matrix legs and the
  shared job's name, and fails on a leg renamed, dropped or added, a required job renamed or
  removed, a job-level `if:`, and a filter on the trigger; its self-test pins each failure
  and each sound case
- `Tools/run-tests.py`, a discovery runner: every `Tools/test_*.py` and `Tools/check-*.py`
  runs from the directory listing instead of a step named by hand in `ci.yml`, so a check
  added tomorrow runs without an edit, and a file that needs the network, a container image
  or a built archive is named in its `NOT_HERE` table with what it needs instead. A
  thirteenth rule in `Tools/check-workflows.py` holds that table to the tree — no stale
  name, no entry without a reason — requires a step to call the runner, and fails when a
  workflow names a file the runner already runs unless it passes an argument of its own,
  because a second list of the suite is the list that drifts; `release.yml`'s re-check of
  the tagged commit is the one named exception. Its self-test pins each failure and each
  sound case, and a further test reads `check-workflows.py` itself: every `check_`
  function must be called from `main()`, so a rule defined and never wired reads as
  coverage and is now a failure. Each file runs inside a `::group::` pair named for it, so
  the single step CI runs still keeps a section per check instead of one wall of output,
  and a `NOT_HERE` this rule cannot read as literals is reported for the shape it has — a
  call, a comprehension, another name — instead of claiming there is no table at all. A
  child that exits non-zero emits an `::error` annotation naming the script and its exit
  status, so the one step's red X carries the failing file in the annotations instead of
  leaving it folded inside its group. Each child also gets 300 seconds and a session of its
  own: a hang is killed with the processes it started and annotated as a hang, so one stuck
  check cannot hold the job to its `timeout-minutes` and leave every file after it unrun. A
  fourteenth rule holds each skip in that table to the tree, because a reason is prose that
  reads the same after the step it names is deleted: a workflow's `run:` block must name the
  file, and a file no workflow can run is named in the check's `NOT_IN_CI` with why, which
  keeps the exception one visible line
- The pin review now blocks merges: `Audit the pins a pull request changes` is a required
  status check on `main`, and `.github/workflows/pin-review.yml` reports it on every pull
  request. A `paths` filter on the trigger would have defeated that, because GitHub creates
  no run at all for a pull request that changes something else, leaving the required check
  pending forever — so the filter moved into the job: one step asks `git diff` which files
  the pull request changes, the audit and its Python setup are gated on that step's output,
  and the job has no `if:` of its own to skip it. The audit therefore runs only where a pin
  can change. The pin-review rule in `Tools/check-workflows.py` was rewritten for that shape:
  a trigger-level `paths` or `paths-ignore`, a job not named for the required check, a
  job-level `if:`, an ungated audit, an audit in another job and a gate step that no longer
  names `.github/workflows/**` each fail, while the shipped job and gate pass
- A twelfth rule in `Tools/check-workflows.py`: no bash `run:` block may pipe a command
  whose failure the step exists to report — `gh` above all — into a second command without
  pipefail. A pipeline reports its last command, so `number=$(gh issue list … |
  head -1)` reported `head`'s success: a refused or failed lookup left the variable empty
  and the step green, which is how the pin audit's closer passed over an issue it never
  closed. The guard is `set -o pipefail` in the block, or the `shell: bash` keyword, which
  GitHub runs as `bash --noprofile --norc -eo pipefail {0}`; the unnamed default shell
  (`bash -e {0}`) and a template such as `bash {0}` do not count, and a `|` inside a quoted
  jq expression, a comment or a here-document is literal text rather than a pipeline. Its
  self-test pins both halves: `gh`, `git` and the other watched commands piped into `head`,
  `jq`, `wc` or an `if`'s `grep -q` fail, over a split continuation line or after a `&&`
  too, as does a script run by path (`./Tools/x.py`) or handed to a shell (`bash
  Tools/x.py`), while the same pipeline under `set -o pipefail`, `set -euo pipefail` or
  `shell: bash` passes, and so does one whose producer is `printf`/`cat`
- A tenth rule in `Tools/check-workflows.py`: `.github/workflows/pin-audit.yml` must keep
  its `schedule` with a cron that fires every day, its `workflow_dispatch` trigger, a
  positive `timeout-minutes`, and a step that hands `Tools/check-pins.py` to a python
  interpreter — `echo`ing the path is not an audit — with `GITHUB_TOKEN` set to exactly
  `${{ secrets.GITHUB_TOKEN }}`, since any other value authorises different lookups or
  none. Nothing gates on that workflow, so any of them can go while every run stays green;
  a token that is wrong or literal puts every pin back on the unauthenticated quota, where
  each fails with `HTTP 403` and reads like a stale pin. `Tools/test_check_workflows.py`
  pins each of them, a weekly cron, an `echo` of the path, a literal token, a dropped issue
  step, a failure report with no `if: failure()`, a dropped close step, a closer with no
  `if: success()`, a job with no `AUDIT_ISSUE`, an issue step that reads a title of its own
  and either issue step without `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` included, or without
  `set -o pipefail`, where a failed `gh issue list` reads as "no issue open" and the step
  passes with the issue left as it was
- `.github/workflows/pin-audit.yml` runs `Tools/check-pins.py` daily and on demand with the
  job's own `GITHUB_TOKEN`, which the script reads from the environment. The audit makes a
  dozen lookups across repositories and registries, past the unauthenticated GitHub API
  quota on a shared runner, where every pin failed with `HTTP 403` — a message that reads
  like a stale pin and says nothing about the tree. The token lifts the cap, so the audit
  answers about the pins, and it is the only check that can see a release tag move under a
  commit that already passed. A failed run opens an issue, or comments on the open one it
  filed before, with the failing pins and the run's URL in the body — a red scheduled row
  in a list nobody watches is how an audit stops auditing unnoticed; a run that fails
  before judging any pin reports the tail of its output instead. A passing run closes that
  issue again, so it does not outlive the fault it describes and get re-read as current;
  the next failure opens it afresh rather than commenting on a closed one. The failure
  step reads its log only if there is one: a checkout or setup-python failure leaves no
  `pin-audit.log`, and a missing file under `set -o errexit` would have killed the step
  before it filed anything, which is the failure that most needs filing. Both steps find
  the issue by title, so it lives once in the job-level `AUDIT_ISSUE` both read: a copy in a
  step is a second place to edit, one character apart from a closer that then searches for
  an issue nobody filed. Both steps carry `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` of their
  own, because `gh` with no token refuses the write, so a step without it files and closes
  nothing, and both run under `set -o pipefail`, because each reads the issue number
  through `gh issue list | head -1`: a pipeline reports only its last command's status, so
  without it a failed listing would look like "no issue open" and the closer would go
  green over an issue it never closed. That is why the workflow asks for `issues: write`
- `Tools/check-counts.py`, run in `Validate` as `Check documented counts match the code`,
  with `Tools/test_check_counts.py` as its self-test. Every hand-typed count in the prose —
  the conformance cases the parity docstring names, the version sites and literals, the tool
  count, the workflow-rule count and the shell scripts — is compared with the code that
  defines it: the modules' constants, a `tools/list` from `server/index.py`, the rule
  functions in `Tools/check-workflows.py` and the paths on disk. The workflow-rule count is
  also read from the prose that names it, this file's own count included, so adding a rule
  and updating only one statement fails instead of passing unread. A claim whose sentence was
  reworded fails too, so the guarantee cannot be retired by dropping the number
- A sixth rule in `Tools/check-workflows.py`: `.github/workflows/copilot-setup-steps.yml`
  must keep its path, its job must stay named `copilot-setup-steps` and it must keep at
  least one step that prepares the environment — an action other than a checkout, or a
  `run:` that is not only `echo`, `true` or `exit 0`. Copilot coding agent reads that one
  job name from that one file and ignores the rest, so a deleted file, a renamed job, an
  emptied step list, a lone `echo` or nothing but `actions/checkout` left a repository
  GitHub accepted while every task started on a bare runner with no red run to show it.
  `Tools/test_check_workflows.py` pins both halves
- `Tools/check-runtimes.py`, run in `Validate` as `Check the runtime matrix covers the
  README minimums`, with `Tools/test_check_runtimes.py` as its self-test. It reads the
  minimums out of `README.md`'s `## Requirements` list and fails when no `validate` leg
  runs that exact Node or Python version, when a leg's version is not a quoted version
  string, or when `setup-node`/`setup-python` stop reading `${{ matrix.node }}` and
  `${{ matrix.python }}`. The matrix is the only thing that executes the floor, and a
  workflow naming any runtimes at all is valid YAML, so without this check lowering a leg
  or editing the README requirement left the promise untested with everything green
- `Tools/check-runtimes.py` now also holds
  `.github/workflows/copilot-setup-steps.yml` to that matrix: the Node and Python it
  installs must be a pair one `validate` leg runs, and a pair split across two legs, a
  version no leg runs or a missing setup step fails. Copilot coding agent works on the
  runner that job prepares and nothing tied those versions to the matrix, so the agent's
  setup could quietly drift onto a runtime CI never tests. `Tools/test_check_runtimes.py`
  pins every one of those failures
- `Tools/check-runtimes.py` also fails when `.github/workflows/copilot-setup-steps.yml`
  installs a PyYAML other than the `ci.yml` pin, or installs none at all: both files carry
  `6.0.3` by hand and `copilot-setup-steps.yml` states it mirrors CI's, but nothing compared
  them, so a bump could land in one file and leave the agent's checks importing a parser no
  leg runs. The same rule covers every hand-typed copy of the pin, found by scanning the tree
  for `pyyaml==` rather than by listing files — `README.md`, `CONTRIBUTING.md`,
  `.github/copilot-instructions.md` and the "needs PyYAML" message in `check-runtimes.py`,
  `check-dependabot.py` and `check-workflows.py` today, and any doc or message written later
  — so a bump has to reach all of them. A command that names the parser with no pin at all —
  in a `pip install` command or on a requirements-style line of its own — fails the same
  rule, since it resolves to whichever release is newest. One pass over each file decides all
  three shapes, so they cannot drift apart, and a file with more than one of these problems
  is reported for each. This file is the one exemption: it records what each release shipped
  with, so a command quoted in an old entry must not follow a later bump.
  `Tools/test_check_runtimes.py` pins the drift in each site, the case and spacing that must
  still match, a site that stops stating a version, and the two-pin ambiguity
- A `Validate` matrix: the job now runs on the runtimes the project promises as well as the
  one it releases from — Node 18 with Python 3.8 next to Node 20 and Python 3.12. The floor
  was a README claim with nothing executing it. PyYAML is pinned to `6.0.3` because `6.0.4`
  requires Python 3.10 and cannot install on that leg
- `VERSION` at the repository root as the one place the version is written, plus
  `Tools/stamp-version.py`, which stamps it into all sixteen hand-maintained literals in
  twelve files, including both `package-lock.json` files npm would otherwise rewrite.
  `Tools/check-version.py` now fails when any site drifts from `VERSION`, so a bump is one
  edit and one command instead of sixteen edits
- `Tools/check-dependabot.py` plus a `Validate` step that parse
  `.github/dependabot.yml` and assert the parts that matter: `version: 2`, a
  `package-ecosystem`, exactly one of `directory` or `directories`, a known `schedule`
  interval, and a `github-actions` entry at `/` whenever the workflows use actions.
  Unrecognized keys are warnings, not failures, since GitHub adds keys this check will
  not know about. GitHub reads that file only from the default branch and reports
  nothing when it is wrong, so a typo would silently stop the updates. Every rule is
  pinned both ways by `Tools/test_check_dependabot.py`, which `Validate` runs as
  `Self-test the Dependabot check`: a bad `version`, a bad `directory`/`directories`
  pair, an unknown interval, a `cron` interval without a `cronjob` and a missing
  `github-actions` entry for `/` each fail, while a sound config and an unrecognized key
  (a warning, not a failure) pass
- `installers/package-lock.json` and `server/package-lock.json`. Neither package
  declares a dependency today, so each lockfile lists only the package itself; they
  are committed so the tree is pinned the moment a dependency is added, `npm ci` can
  enforce that a manifest edit carries its lockfile, and Dependabot has something to
  update
- A `lint` CI job that runs `actionlint` (pinned by the digest of the 1.7.12 image's
  multi-arch index, so the tag cannot be repointed under it) over the workflows —
  its image bundles `shellcheck`, so the shell inside every `run:` block is checked —
  and `shellcheck` 0.11.0 at its default severity over the installer and tool scripts,
  which are clean today so any finding fails the job. `shellcheck` is installed in the
  job from its pinned release tarball and checked against the asset's SHA-256, so the
  runner image cannot move it
- `Tools/check-workflows.py` plus a `Validate` step, asserting the 32 rules that fail
  silently on GitHub. It fails when `ci.yml`, `codeql.yml`, `dependency-review.yml` or
  `security-scan.yml` puts a `branches`/`branches-ignore` filter back on `pull_request` or
  drops the trigger (a filter only matches a listed base branch, so it skips a pull request
  based elsewhere while the file still parses and no run is created); when a job in any
  workflow has no `timeout-minutes`, or a value that is not a positive whole number, so the
  six-hour default cannot return unnoticed; and when a `uses:` is not pinned to a commit SHA
  or an image digest, so the pinning rule is enforced instead of maintained by hand; and when
  a `run:` block ends a line of code with a continuation character followed by whitespace — a
  backtick in pwsh, a backslash in bash — which ends the line instead of continuing it, so
  the rest of the command runs as its own statement: a break only the runner would report, at
  run time; and when `ci.yml`, `release.yml` or `verify-release.yml` gives its runs a shared
  group instead of one keyed on `github.run_id` — a shared group keeps one pending run, and
  the next push or dispatch replaces it, so a run waiting for a runner is cancelled unseen.
  Only code counts, so quoted text, comments, here-documents and here-strings are masked
  first and a literal character inside them is not reported. The rules' masking is held in
  place by `Tools/test_check_workflows.py`, which the `Validate` job runs as `Self-test the
  workflow checks`: a here-document body and a trailing comment must stay quiet while a real
  break in either shell must still fail. The trigger, timeout, pin, concurrency and Copilot
  setup rules are pinned the same way — a filtered `pull_request`, a missing or non-numeric
  `timeout-minutes`, a tag-pinned `uses:`, a ref-keyed `concurrency.group`, a renamed
  `copilot-setup-steps` job, one whose steps only `echo` and one that keeps only a checkout
  each fail while an unfiltered trigger, a positive timeout, a SHA- or digest-pinned `uses:`,
  a run-id-keyed group and the named job with a preparing step pass
- `Tools/test_check_version.py` and `Tools/test_stamp_version.py`, and a `Validate` step
  `Self-test the version checks` that runs both. The first pins every failure
  `check-version.py` promises — a drifted site, two sites that disagree, a `VERSION`
  that is missing or not MAJOR.MINOR.PATCH, a newest changelog section that names
  another version, and release notes that are missing or do not name the version — and
  the second pins the stamper: a clean tree changes nothing under `--dry-run`, a bump
  rewrites all twelve files and reads back consistent, a second run is a no-op, and a bad
  `VERSION` or a site with the wrong number of literals fails before anything is
  written. Both work on a temporary copy of the tree, so they never touch the checkout
- `verify-release.yml`, in two jobs — `Verify published assets` on Linux and `Verify
  published assets (Windows)` — on `release: published` or when dispatched for an
  existing tag. The Linux job downloads `mcp-installer-pack.tar.gz` and `SHA256SUMS`
  from the release and applies `Tools/check-release-assets.sh` to them — checksum,
  required files, an archive stamped with the tag's version, extraction and the
  installer handshake, the same script `Tools/dry-run-verify-release.sh` runs on a
  locally built pack. The Windows job downloads the same two assets, checks the archive
  with `check-archive.py` and hands the extracted pack to `Tools/check-installers.ps1`,
  so the PowerShell installers are handshaked against published bytes instead of only
  inside the packaging job. The publishing job only proves the local archive before
  upload; this proves the served bytes, so an upload that truncated, replaced or
  mismatched an asset fails a check instead of a user
- `Tools/check-pins.py`, which audits the one thing the offline checks cannot: it asks
  the GitHub API whether each `owner/repo[/subpath]@SHA  # vX.Y.Z` resolves to that
  commit — splitting a subpath such as `github/codeql-action/init` from the repository
  and dereferencing annotated release tags — and asks Docker Hub whether the actionlint
  digest is the image the tag serves, so a pin whose comment names the wrong release
  fails. `Tools/test_check_pins.py` pins its rules offline against fake registries and
  `Validate` runs it as `Self-test the pin check`; the audit itself needs the network and
  takes `GITHUB_TOKEN` when the unauthenticated quota is not enough
- `Tools/check-actionlint-image.py`, which closes the gap the lint job left on a machine
  without Docker: it reads the image digest `ci.yml` pins, fetches the OCI index and the
  `linux/amd64` manifest, verifies every layer's sha256, extracts the image's own
  `actionlint` and `shellcheck` binaries and runs them from the repository root, so the
  exact bytes CI lints with are exercised. `Tools/test_check_actionlint_image.py` pins
  its rules offline and `Validate` runs it as `Self-test the image check`
- `Tools/test_windows_trace_route.py`, which closes the last branch that ran only on
  Windows: it forces `trace_route` down the `tracert` path in both servers and puts a
  fake `tracert` on `PATH`, so `Validate` asserts the exact flags
  (`-d -h 15 -w 300 <destination>`), a successful trace, a failed one (`error` with the
  message) and a missing binary (`unavailable`) on every pull request
- `Tools/check-installers.py` also runs `installers/install-mcp-server.py`, so the
  Python server installer's config is handshaked like the shell, unified-shell and Node
  CLI ones instead of only being described in the docs
- `Tools/test_check_archive.py`, which builds its own packs, both ways for every rule
  the release gate asserts: a missing required file, build junk, a `VERSION` that is not
  MAJOR.MINOR.PATCH or matches neither server nor installer, a half-bumped stamp against
  `--expect-version` and a missing, wrong or unreadable `SHA256SUMS` each fail, while a
  sound pack passes and extracts. A `SHA256SUMS` with fewer than two fields, a pack with
  no `VERSION` and a missing versioned site now report a failure instead of raising, and
  `Validate` runs the test as `Self-test the archive check`
- `Tools/test_parity.py` and a `Validate` step that diff the two servers on a seeded
  random corpus plus a fixed edge list — odd argument types, missing and extra keys,
  nulls, malformed lines, credentials and non-HTTP schemes in a DoH URL, a NUL byte in a
  destination, non-ASCII exports — so drift the hand-written conformance cases never
  listed fails. Deterministic (`--seed`, `--count`) and offline: name resolution is
  stubbed in both runtimes from one table, DoH is served by a loopback fixture (200, 404,
  503, a redirect, empty, non-JSON, over the 64 KiB cap) with each outcome asserted,
  `trace_route` runs a shim traceroute and `health_score` is never generated. It found
  eleven server differences: ten are fixed below, and the eleventh — IDNA2003 in Python
  against UTS#46 in Node — is documented and pinned as deliberate
- `Tools/test_injection.py` and a `Validate` step that keep caller input out of the
  command line: a fake `traceroute` first on `PATH` logs its exact argv and resolver stubs
  log every name, then flag-shaped destinations (`-n`, `--help`, a trailing `-n 1`) must
  be refused while shell-shaped ones (`;`, `&&`, `|`, `$(...)`, backticks, `${IFS}`) must
  arrive as one literal argument. Every payload aims a `touch` at a marker file that must
  never appear, so a shell in either server fails the test
- `Tools/test_parity.py` sends Unicode domains: `münchen.test`, an upper-case and an
  NFD-composed form must all encode to `xn--mnchen-3ya.test`, a malformed name that needs
  conversion must be refused by both servers, and `faß.test`/`ς.test` — which Python's
  IDNA2003 and Node's UTS#46 encode differently — are pinned per server in `IDN_DIVERGENT`,
  kept out of the strict diff and failed if they ever stop differing, so the remaining gap is
  deliberate rather than silent
- `Tools/test_windows_trace_route.py` pins the two defects the Windows job found, on
  Linux: every harness that preloads a stub through `NODE_OPTIONS` must quote a
  Windows-shaped path with forward slashes, and `trace_route` must run only a binary
  `PATH` names and can execute, so a `tracert` in the working directory or an
  unexecutable one on `PATH` is `unavailable` rather than a trace or an error. Both cases
  failed before the fix — the quoting one through `PureWindowsPath`, the lookup one
  through an unexecutable file — so neither waits for a push to `main` again
- `macos.yml`, a scheduled macOS workflow that runs the syntax checks, the Python smoke
  test, conformance, the differential test, the injection test and the session-survival
  test on `macos-latest` through `core-checks.yml` (see Changed for why it is no longer a
  job in `ci.yml`). macOS
  is claimed support, but every other job runs on Linux or Windows, so the platform the
  README and installers promise was never executed
- A seventh rule in `Tools/check-workflows.py`: `.github/workflows/macos.yml` must keep
  its `schedule` and `workflow_dispatch` triggers, a job on a macOS runner and a `run:`
  block for each of its six checks. Nothing else watched that file: it is scheduled and
  gates no push, so emptying its steps kept every run green, while an emptied workflow
  still parses, a dropped `schedule` means GitHub never creates the run, and a dropped
  `workflow_dispatch` leaves no way to ask for one from the Actions tab.
  `Tools/test_check_workflows.py` pins both halves
- An eighth rule in `Tools/check-workflows.py`: `ci.yml` and `release.yml` must not call
  `.github/workflows/macos.yml` — as a job's `uses:`, or from a step — must not run a job
  on a macOS runner, including a label only its matrix or another expression supplies,
  and must not wait on the macOS workflow through `on: workflow_run`. Moving macOS onto a
  schedule only helps while the gate stays free of it, and re-adding any of those is a
  quiet edit that leaves every other rule and every push green until the next tag waits
  on a runner GitHub has not placed.
  `Tools/test_check_workflows.py` pins both halves
- `.github/workflows/core-checks.yml`, a reusable workflow holding the six checks `ci.yml`
  and `macos.yml` both run, with the runner and runtime pair passed in, so neither caller
  keeps a copy and the hand-kept parity rule that compared those copies is gone: one rule
  for the shared workflow takes its place, failing when the workflow stops being callable,
  loses a check, or when `macos.yml` drops the call or moves it off macOS.
  `Tools/test_check_workflows.py` pins both halves, and `Tools/check-counts.py` follows
  the workflow-check count, which that swap left unchanged
- `Tools/test_session_survival.py` plus a `Validate` step, `Test session survival after a
  failed tool call`: it drives both servers through the DoH URLs `http.client` rejects or
  cannot encode, wrong-typed arguments and a deeply nested line, then requires `ping`,
  `tools/list` and a real `export_results` call to be answered, a clean exit at EOF and
  nothing on stderr. It also injects a handler that raises `RuntimeError`/`Error` in
  each runtime and requires `-32602` for that call and a result for the next one, so the
  dispatcher catch-all is pinned rather than only described. The `core-checks` job and the
  daily macOS workflow both run it
- An eleventh rule in `Tools/check-runtimes.py`: `.github/workflows/codeql.yml` must pin
  `github/codeql-action/init` and `github/codeql-action/analyze` to the same commit. The
  two actions are released together and the analyzer refuses a run whose steps disagree,
  but `Tools/check-pins.py` judges each pin against its own release comment, so a pair on
  two releases passes the daily audit — both comments resolve — and fails the next CodeQL
  run, which nothing in the tree reported. `Tools/test_check_runtimes.py` pins a matching
  pair passing, an analyze step one release behind failing, either half missing, two
  analyze steps on different commits, an unrelated CodeQL action ignored, a missing
  workflow, and the real `codeql.yml` sharing one commit
- `.github/workflows/pin-review.yml`, which runs `Tools/check-pins.py` on a pull request
  that changes a workflow, with the job's own `GITHUB_TOKEN` and only `contents: read`.
  The daily audit answers at 06:43, so a pin merged in a pull request was on `main` before
  anything asked what its SHA resolves to; the review asks on the pull request itself,
  and the filter for `.github/workflows/**` keeps it off pull requests that cannot change
  a pin. It triggers on `pull_request`, never `pull_request_target`, which would run a
  fork's tree with a writable token. An eleventh rule in `Tools/check-workflows.py` keeps
  the trigger, the changed-file filter, the interpreter invocation, the token and the
  read-only scope, and
  `Tools/test_check_workflows.py` pins each of them — a changed path, a literal token,
  `pull_request_target`, a write scope and the shipped file included
- The measurement the audits' crons have been missing, recorded in `CONTRIBUTING.md`
  instead of argued from their run lists: a probe workflow merged to `main` on 2026-12-04 at
  03:51:30Z with one `schedule` trigger (`*/5 * * * *`), no action, no checkout and no
  token produced no run over seven due slots — 03:55 through 04:25Z — while its own
  `state` read `active`, so the three audits' cron lines are valid, on the default branch
  and untouched by the documented auto-disable causes, and the dispatcher is what is not
  delivering. The scheduled-audit rule keeps requiring each audit's daily cron anyway:
  a cron costs nothing to declare, it is the only route back to a daily run if the
  dispatcher recovers, and a rule that stopped asking would let a deleted `schedule` pass
  unnoticed. The probe was removed the same day, once that answer was recorded, and a
  decision to stop expecting a daily run would have to move
  `Tools/check-audit-runs.py`'s bound with it, since a bound of a day and a half assumes the
  cron carries the cadence
- Subprocess captures and file reads in `Tools/` decode as UTF-8 instead of the locale's
  encoding, so a non-ASCII byte no longer raises `UnicodeDecodeError` under `LC_ALL=C`:
  the issue bodies' ellipsis, the cap test's multi-byte feed, the installers' emoji and the
  parity fixtures each carry one. `Tools/check-workflows.py` gains `check_text_encoding`,
  which reads every `Tools/*.py` with `ast` and fails a `subprocess` call that asks for
  text, an `open()` without a binary mode, and a `Path.read_text`/`write_text` when none
  names an encoding, so a new capture cannot reintroduce the flaw where a UTF-8 machine —
  CI included — would never show it. It flagged `validate-json.py`'s `open(path, 'r')`,
  now UTF-8, and `ci.yml` runs the suite a second time under `LC_ALL=C` with
  `PYTHONCOERCECLOCALE=0` and `PYTHONUTF8=0`, so this class of bug fails in CI instead of
  only in a manual strict-locale run. The three server tests the runner leaves to
  `core-checks.yml` run under the same locale in a step of their own: that caught the
  Python server encoding its traceroute argv with the locale's filesystem encoding, which
  cannot carry the U+FFFD it substitutes for a lone surrogate, so it answered an error
  where Node answered `ok`. It now passes UTF-8 bytes and decodes the child as UTF-8, as
  Node does. `check_strict_locale` is the 25th rule: it fails when the strict step, one of
  its three variables, or one of the three server tests is dropped.
- `Tools/check-audit-runs.py` fails when a scheduled workflow's cron changes without its
  recorded start: each `SCHEDULE_SINCE` entry now holds the moment a `schedule:` reached
  `main` beside the cron that landed with it, because the wait a schedule with no run is
  given is the first slot of that cron read forward from that moment. A cron edited alone
  left that wait ending before the new cron had its first slot, or after it — before the
  edit had a slot at all — so the run now names both crons and the moment, says which
  constant to re-record, and fails rather than aging against a trigger the file no longer
  carries. It is read once for both modes, so a press fails and counts the record in its
  summary as the judged run does. `Tools/test_check_audit_runs.py` (186 → 190 tests) pins
  each shipped pair to its file, the failure a cron edited alone prints in `Validate` and in
  `--dispatch-stale`, and a re-recorded pair passing.
- `Tools/check-audit-runs.py` gives the nightly's record the same two halves. `NIGHTLY_SINCE`
  now holds the moment `ci.yml`'s `schedule:` reached `main` beside the daily cron that
  landed with it, and `nightly_drift` reports both crons and the moment, names the constant
  to re-record, and fails the run when the file carries another — a moved cron alone would
  otherwise age the wait from a start that landed with a different hour. The comparison is
  with the daily cron the wait is read from, normalised so spacing is not a difference, and
  a file with no daily cron still leaves that to `Tools/check-workflows.py` and to the
  `waiting` line, which name it. `nightly_cron_text` is the read both of them share, so the
  cron the wait counts to and the cron the record is held against cannot differ.
  `Tools/test_check_audit_runs.py` (190 → 193 tests) pins the shipped pair, a moved cron
  failing the judged run with its summary clause, and a re-recorded pair passing.
- The recorded starts name the commit their moment came from, so the moment is a pinned
  claim rather than the one number nothing checked: `SCHEDULE_SINCE` and `NIGHTLY_SINCE`
  entries are now `(moment, cron, commit)`, and `Tools/test_check_audit_runs.py` holds each
  to that commit's own committer date and to the newest commit that set the cron, using
  `git log -S` and `git show`, so a date typed a minute out or a commit that did not set
  the cron fails instead of moving the wait. `ci.yml`'s `Validate` checkout fetches the full
  history for this, and a shallow checkout fails there rather than skipping, so the pin
  cannot quietly stop being checked. The check found one record already stale:
  `security-scan.yml`'s moment was the file's first commit, which carried a daily cron the
  next day replaced with the weekly one the entry names, so it now dates the commit that
  set it (2026-06-18T20:15:30Z) instead of `bb01c0d`. Each record spells that commit out in
  full rather than as a prefix, which names the commit only while nothing else in the
  checkout shares it, and the check resolves it once with `rev-parse --verify^{commit}` so
  the rest of the reads are of that identity. The date is read from the commit object's own
  header (`git cat-file commit`) rather than from a `--format` of `git show`, so a checkout
  that answers with a header of its own leaves a missing object to report rather than a
  date that cannot be parsed, and a pin that fails now says what git said.
  Which commit set a cron is read by comparing the `schedule:` block each commit that
  touched the file declares with the revision before it, rather than by counting how often
  the cron appears in the file: a count cannot tell a comment quoting the cron from the
  trigger, does not change when a move lands on a value the old cron's text already
  contains (`10 2 * * *` to `0 2 * * *`), and can be held steady by a commit that drops the
  cron while quoting it, so each of those credited the wrong commit or rejected the right
  one. A restored cron is a second arrival, so it belongs to the commit that restored it.
  Because the pinned commit has to survive in the history being read, `CONTRIBUTING.md` and
  the tool's repair text now also say what moving a watched cron costs: a squash or rebase
  merge makes a commit nobody can name beforehand, and a change that moves the cron without
  re-recording it fails `Validate` on the drift, so a pinned cron is moved by a change that
  keeps the commit that set it.
  `Tools/test_check_audit_runs.py` (193 → 206 tests) pins the shipped triples, the check's
  verdict on a known history, and a wrong moment, a commit that did not carry the cron, a
  cron no later commit restored, a commit the checkout does not have, a comment quoting the
  cron, a cron whose text another cron contains, a move that quotes the cron it moved off,
  a restored cron, and the same pin spelled out and shortened.
- The Windows CI job runs `node installers/cli.js install` and then
  `node installers/cli.js status`, and then `installers/install-mcp-server.py` with
  `install` and `status`, so the folder both pick from `APPDATA` is proved on a real
  Windows runner rather than under a faked platform. Each pass then checks that its
  server, both config files and the log landed in
  `%APPDATA%\Cloudflare-MCP`, so a change that writes the old `%USERPROFILE%\.local` path
  again fails there. `install-mcp-server.py` gains the `status` command the CLI already
  has: it names the folder, checks that both config files name one server, and that
  they start the installed `server/index.py` with this Python, so a Node install left
  on top of it fails the check. The step reads `$LASTEXITCODE` after each of its four
  native commands, so a later success cannot hide an earlier failure.

### Removed
- `.github/workflows/schedule-probe.yml`, the temporary probe whose own note said to remove
  it once the answer was recorded: a `schedule` in this repository does produce runs, its
  first at 13:51:30Z on 2026-12-04, ten hours after the file landed, so a cron declared for
  the cadence is worth declaring and the dispatcher is slow rather than absent. The answer
  it produced stays in `CONTRIBUTING.md`, and nothing else read the workflow — one job, no
  action, no checkout, no token
- `Tools/check-stack.py` and its self-test. Every branch in the stack is merged into
  `main`, so the guard had nothing left to rehearse and printed its own retire signal;
  the tool, `Tools/test_check_stack.py`, the `Self-test the stack check` step in
  `Validate` and the entries that described them are gone

### Changed
- The `Main health` audit asks for one daily run beside its quarter-hourly one:
  `.github/workflows/main-health-audit.yml` adds `- cron: '13 5 * * *'` after
  `- cron: '7,22,37,52 * * * *'`, so a day the dispatcher fills with no quarter-hour run
  still gets one scheduled run. The reading behind it, taken on 2026-12-09, found 15
  scheduled runs in 5.4 days against the 96 a day the cron asks for, with gaps of 5.0 to
  13.0 hours. Both entries stay: the daily one is the floor, and the quarter-hourly one
  judges a red tip within the quarter-hour when GitHub places it.
  `Tools/check-audit-runs.py` reads both and keeps its 36-hour bound, since the longest
  slot either declares is a day, and `Tools/check-workflows.py` still finds a daily cron.
  The workflow header and `CONTRIBUTING.md` now name both entries rather than the
  quarter-hourly one alone.
- `.github/workflows/codeql.yml` sets `permissions: contents: read` at the top, as the other
  workflows do, so a job added later starts read-only. `analyze` keeps its own block, which
  replaces the default for that job.
- Lint findings in `Tools/` are cleared: an unused import, f-strings with no placeholder,
  unused loop variables, and a `noqa` that says why `check-runtimes.py` imports `yaml`
  without using it. `test_check_ruleset.py` copies its default `conditions` instead of
  handing every test the same dict.
- `server/index.js` drops a `port` constant in `dohTest` that nothing read; the request
  takes the port from the URL itself.
- `server/index.py` no longer configures `logging`: the module set up a logger at import
  that nothing used.
- `Tools/check-audit-runs.py` accepts a recorded start that names only its cron, and dates it
  from the commit that carried it: the newest commit whose parsed `schedule:` gained that
  cron, read from the checkout's history, with that commit's own committer date as the
  moment. A watched cron can be moved again. A pinned date alone could not carry a move —
  the commit that sets a new cron is the one a squash merge creates, so it does not exist
  while the change is written, and a record naming the old one already failed `Validate` on
  the drift — and the two spellings claim the same thing: a pinned entry is still held to
  its commit's date and to the history that set its cron, a derived one has no date to type
  at all, and an entry naming one half without the other fails rather than aging from a date
  nothing checks. A checkout whose history cannot answer leaves the wait unstarted rather
  than dating it from a guess — the other schedules fail with no start point, and the
  nightly stays `waiting` with its line naming what could not be read — and a shallow
  checkout's oldest row is not read as an arrival, since its parent lies outside the clone
  and the cron may have arrived here or before it, which is why
  `dispatch-stale-audits.yml` fetches the full history as `Validate` does.
  `Tools/test_check_audit_runs.py` (207 → 214 tests) pins a moved cron landing on the
  derived entry and being aged from its commit, the latest arrival being the one a restored
  cron is dated by, a cron no commit carried leaving the start unreadable, a half-written
  entry being refused, an entry too short to name a cron failing instead of raising, a
  shallow checkout leaving a derived start unreadable, and the judged run stating the wait
  end to end.
- The failures a scheduled audit prints for a dropped cron or a dropped dispatch no longer
  restate the trigger their lead-in just named. A missing cron now reads "… has no schedule
  cron, so a moved tag goes unnoticed until the next merge to `main` or a hand dispatch",
  and a missing `workflow_dispatch` names only when a run reaches the audit now: "… no
  longer triggers on workflow_dispatch, so a red tip goes unnoticed until the next
  scheduled run or a merge to `main`". `Tools/test_check_workflows.py` holds both, failing
  if either sentence says its trigger twice.
- `Tools/check-main-health.py` reads the newest five commits of `main`, not only the tip,
  and names a non-required check that concluded red on every one of them that ran it, with
  the app and how many of the window's commits it covered. The tip-only rule saw a
  non-required red only when it lasted zero seconds, so a check that took time and failed
  on every commit was reported by nothing: the two `Workers Builds` runs are the ones it
  was written for. A check must have reported on at least two of the commits, and a pass, a
  run still queued or a required context is not a streak. The notice still does not fail
  the audit — a check nobody requires cannot gate a merge — and is written to the step
  summary as well; `Tools/test_check_main_health.py` (67 tests) pins the window, each way a
  check falls out of it, and the report.
- `Tools/check-audit-runs.py --dispatch-stale` states the ref on its `queued` line and in the
  summary it ends with. Both were about one ref without naming it: the runs the lookup found
  are on the ref the press judged, and every count in the summary is a count there, so a
  press with `--ref release` read as one on `main` that had held an audit or found nothing
  stale. The line now reads `a run is already queued on release`, and the summary leads with
  `on release:` before its counts. `Tools/test_check_audit_runs.py` pins both on a press for
  another ref.
- `Tools/check-audit-runs.py --dispatch-stale` names every run that held a dispatch in its
  `queued` line. The lookup reads ten runs because one queued behind a working one is still
  on its way, but the line named only the first: `a run is already queued` and one address,
  as if the second were not there. It now reads `runs are already in_progress and queued`
  with each run's address, or `one the API gave no address for` in place of one the answer
  cannot address, so a reader asking whether this audit's fault was already going to be
  reported sees every run that says yes. States are deduplicated and kept in listing order,
  so two queued runs read `runs are already queued` and not `queued and queued`, and a
  completed run beside an open one is not named. `Tools/test_check_audit_runs.py` pins two
  open runs, two where one carries no address, two in one state, and the completed one.
- `Tools/check-audit-runs.py --dispatch-stale` appends what it printed to
  `$GITHUB_STEP_SUMMARY`, so a press's record outlives the log it was read in: the line for
  each audit, the summary counts, and the refusal a lowered bound prints with the finding
  behind it. The lines go in a fenced block one backtick longer than any run they carry, so
  an answer the API quoted cannot close it and write the rest of the page. Writing is best
  effort: a file that cannot be written is a warning and never a failure, because the
  press's verdict is about the audits. `Tools/test_check_audit_runs.py` pins the lines a
  dispatch, a held audit and a refusal write, the longer fence, and a summary that cannot
  be written leaving the press passing and dispatching.
- `Tools/check-audit-runs.py --dispatch-stale` prints the finding that made an audit stale
  on the line for the audit it leaves alone, as the line for one it starts already did:
  `queued pin-audit.yml: it last succeeded 40.0h ago (2026-12-01T20:00:00Z), past the 36h
  bound, and a run is already queued, …`. `dispatch_note` names the moment the age is
  measured from, so both press lines quote one date, and the summary counts what the press
  left stale and what a run is already holding instead of calling both `stale`: a press
  that held all three used to end `0 stale`, which reads as nothing stale on the tree
  while all three still were. `Tools/test_check_audit_runs.py` pins both lines and a held
  audit that has never succeeded
- `Tools/check-audit-runs.py --dispatch-stale` judges each audit on the ref it dispatches
  on. The last-success lookup was pinned to `main` while the dispatch took `--ref`, so a
  press with `--ref release` read `main`'s successes, started a run on `release`, and
  reported it as a repair — leaving `main` exactly as stale as it found it. `runs_url` now
  takes the ref, the press passes the one it dispatches on, and the three lookups it makes
  (last success, dedupe, started run) all name that ref. The default press is unchanged:
  `main` is still what the watchdog judges, and `--ref` is now explicitly the branch to
  judge and dispatch. `Tools/test_check_audit_runs.py` pins the URL for both refs and that
  a press on `release` reads `release`'s successes, and its fake now answers by the parsed
  query so a run queued on one ref can be shown not to hold a dispatch on another.
- `--dispatch-stale` names the run that held a dispatch in its `queued` line, as its
  `dispatched` line already named the run it started: `the run holding it is <address>`,
  falling back to saying the run carries no address, so a press's log says which run was
  already on its way rather than only that one was. `Tools/test_check_audit_runs.py` pins
  the address and the fallback, and a press where one stale audit is held by a run while
  another is started, so the two lines are shown apart rather than the whole press reading
  as either.
- The three workflow headers that explain their own `schedule` triggers — `pin-audit.yml`,
  `verify-release-audit.yml` and `ci.yml` — said GitHub drops a scheduled run when its minute
  is busy, which the measured cadence contradicts; they now say the dispatcher skips their
  slot, "most of them here", matching `CONTRIBUTING.md`
- `Tools/check-audit-runs.py` watches the weekly `codeql.yml` scan: the newest run its
  `schedule` created is aged against 192 hours, whatever conclusion it reached, and the run
  fails when it is past that. The cron is not that workflow's only run — every push and pull
  request scans — so nothing goes unjudged when it stops, but it is the only run that
  re-reads unchanged code against CodeQL's current queries and advisory data, and a red
  weekly scan opens no issue, so the silence was reported nowhere at all. `--max-age-hours`
  stays the daily bound and does not move this one, and a `schedule` that has never produced
  a run is `waiting` rather than red, since its first Friday may not have come round.
  `Tools/test_check_audit_runs.py` (100 → 112 tests) pins each state, both sides of the
  eight-day bound, that the flag leaves it alone, and that the watched name is the file
  `Tools/check-runtimes.py` pins
- `CONTRIBUTING.md` and `Tools/check-audit-runs.py` described the scheduled dispatcher as
  slow to start and as dropping a run when its minute was busy, and read the 36-hour bound
  as one late daily run being survivable while two in a row were not. The measured cadence
  is sparser than that: `main-health-audit.yml`'s quarter-hourly cron produced two runs in
  a day, eight hours apart, leaving thirty-one of the thirty-two slots between them empty.
  Both now say sparse rather than slow, the bound is described as the age worth reporting
  rather than a line between a late run and a stopped one, and every line that blamed a
  busy minute names the skipped slot instead; `Tools/test_check_audit_runs.py` holds the
  failure line to that
- `CHANGELOG.md`'s `[Unreleased]` section held two `### Changed` groups and two `### Fixed`
  groups, so the same kind of change sat in two places and a reader could not see them
  together. They are folded into one of each, and `Tools/check-version.py` now fails when a
  release section repeats a `###` heading, which is how the split went unnoticed
- `docs/Workers-Builds.state` records the date its pin was last held to a read of the
  Freebuff doc, and `Tools/check-runbook-copies.py` posts a `::warning` on that line once
  the date is more than 30 days old instead of waiting for a maintainer to remember the
  read: a green tree only says the record and the pin agree with each other, so an old
  date is the prompt that the doc may have moved while every run stayed quiet. The warning
  does not fail the run — an old pin is not evidence the record is wrong — a live read that
  passes says to record today's date there, and a date that is not `YYYY-MM-DD` or is after
  today is refused, since it would never come due. `Tools/test_check_runbook_copies.py`
  (64 → 72 tests) holds a date at the interval and one day past it, both quiet and warning
  cases, the live read that asks for today's date, and each refused date.
- A main-health drill no longer files under the issue a real finding is filed in. With one
  title for the three drills and the reporter, a `simulate_failure` or `simulate_drift`
  dispatch on a red `main` replaced the open finding's body with canned text, and the
  `simulate_partial` pass that followed closed it — ending a fault nobody had fixed and
  losing the report of it. The job now holds a second title, `AUDIT_DRILL_ISSUE`, which each
  issue step chooses inside its drill input's branch and before the lookup that names the
  issue; the closer closes the drill's issue on a staged pass and the real one otherwise,
  and closes a drill's issue left behind by a passing run that is not a drill.
  `Tools/check-workflows.py` holds both titles, both choices and the closer's second
  lookup, and `Tools/test_check_workflows.py` drops and merges them and unpins that lookup
  in cases that each fail.
- The pin, ruleset and verify-release audits' drills no longer write into the issue a real
  finding is reported in. Their reporter comments a body onto the open issue, and a drill
  reaches it: with one title, a `simulate_failure` dispatch — or, on the ruleset audit, any
  of its four drills — while a fault was really open added its canned reading to the thread
  someone repairs from, and one that ran with nothing open filed the finding's issue under
  drill text a later real failure then commented on. Each job now holds
  `AUDIT_DRILL_ISSUE`, chosen inside every drill input's branch and before the lookup that
  names the issue, and each closer looks the drill title up after closing the real one, so
  a drill's issue left behind does not outlive it. `Tools/check-workflows.py` requires both
  of every audit with a second title — a guard missing one of the ruleset audit's four
  drills is a failure of its own — and `Tools/test_check_workflows.py` drops, merges,
  unguards and mis-orders them in cases that each fail.
- A drill's own title could still be chosen under a flipped or always-true guard. The rule
  held each step to choosing `AUDIT_DRILL_ISSUE` inside the branch that named its drill
  input, and a comparison flipped to `'false'`, or one joined to `[ 1 = 1 ]`, names the
  input and opens that branch too: every real failure would have filed under the drill's
  title and every drill under the finding's, the fault the two titles exist to prevent.
  `Tools/check-workflows.py` now pins the branch header whole — each drill input tested for
  `'true'` and joined by `||` — for the reporter in all four audits and for main-health's
  staged-pass closer, and `Tools/test_check_workflows.py` flips, widens and renames that
  comparison in each of them, with the closer's own two cases on main-health.
- A main-health drill's issue said "the next run without the input" closes it, but the
  `simulate_partial` pass carries an input and closes the drill's issue, so the sentence
  promised a run that might never come. It now says a passing run closes it, and
  `Tools/check-workflows.py` fails either the old wording or a body that stops naming the
  passing run, with `Tools/test_check_workflows.py` putting each back in a failing case.
- `CONTRIBUTING.md`'s watchdog paragraph no longer says `ci.yml`'s zero scheduled runs are
  "the cron not having come round" as though that held for good: its first slot at
  2026-12-05T05:23Z passes on its own, and the sentence would have read as a settled answer
  within hours of being written. It is now a reading taken on 2026-12-05, with the slot
  named as the moment the wait ends and 2026-12-06T17:23Z as the moment the bound turns the
  silence red, so the same words hold before and after the slot. No rule, test or count in
  the tree changes with it.
- `CONTRIBUTING.md`'s dispatcher trial now records what the crons have actually done:
  the ruleset audit's first slot at 06:27Z was still empty when the trial was written up,
  but its run came at 15:05:49Z on 2026-12-04, 22h49m after its file landed, so that
  sentence no longer leaves it reading as a cron that never fired. The first-run list
  carries the ruleset audit's 23 hours, and the macOS figure is 28 rather than 39,
  measured the way the others are — from the commit that added the workflow to the first
  `schedule` run the Actions API returned for it — which makes the range ten to thirty
  hours rather than ten to forty. `verify-release-audit.yml` is named as the one audit
  with no first run yet: it landed at 15:27:19Z on 2026-12-04 and its first slot, 07:26Z
  the next morning, had not come round when the paragraph was last read, on 2026-12-05.
  No rule, test or count in the tree changes with it.
- `main-health-audit.yml`'s header now records both runs its cron has produced rather than
  one: the Actions API shows a `schedule` run at 2026-12-04T13:28Z and a second at 21:36Z,
  with the thirty-two quarter-hour slots between them empty, so the dated paragraph no
  longer reads as a cron that fired once and the trigger note no longer credits "the cron's
  one run" with the merge's job. The count stays a dated reading — a later run makes the
  paragraph early, not wrong, and `Tools/check-audit-runs.py` prints the current one on
  every judged run — so no rule, test or count in the tree changes with it.
- `main-health-audit.yml`'s header no longer claims `CONTRIBUTING.md` says only what a merge
  does, because its dispatcher trial records this workflow's first run arriving thirteen
  hours after the file landed. The claim covers that reading now: the trial is a dated
  measurement of the same kind as the paragraph above it, a time rather than a count kept
  current, so the measurement stays where it was written and the sentence holding it is
  literally true.
- The claim in `main-health-audit.yml`'s header that the tool docstrings say only what a
  merge does is true again, and `CONTRIBUTING.md`'s pin rule with them: the pin rule said
  the dispatcher "started these runs late", `check_tip_schedule`'s docstring ended with
  main-health's first scheduled run coming thirteen hours after the file landed,
  `check_scheduled_audit`'s `nopush` paragraph opened with GitHub starting the crons late
  "and by no cadence", and the module docstring above it still said GitHub "has never
  created a scheduled run" for the audits here. Each now says what a merge does and leaves
  what a cron has produced to the header that dates it and the count
  `Tools/check-audit-runs.py` prints, which is what the header claims for itself.
- When the runbook's copies diverge, `Tools/check-runbook-copies.py` prints the whole
  difference as a `difflib.unified_diff` in the log, the doc as `---` and the record as
  `+++`. GitHub keeps ten annotations per step, so a doc changed on more lines than that
  said nothing about the rest of them in the annotations; the log is not capped, so every
  change is readable in one run. The diff is printed only when the doc and the record
  differ — a moved pin or a refused seal leaves the copies agreeing and prints none — and
  it is the same trimmed, seal-free text `compare` compared, so the diff and the faults
  cannot disagree. `Tools/test_check_runbook_copies.py` (49 → 55 tests) pins a changed line
  both ways, a line the record lacks, the fifteenth change still visible beside ten
  annotations, and no diff when only the pin moved.
- `Tools/check-runbook-copies.py` lines the runbook's two copies up by content rather than by
  line number: `difflib.SequenceMatcher` finds the lines they share, so a step inserted in
  the doc is one annotation on the line inserted instead of a difference on every line below
  it — which spent the ten annotations on lines that were not wrong and pushed the seal and
  pin refusals out of the budget. A changed line is still paired with the line it replaced,
  so one edit is one annotation rather than a deletion and an insertion, and `autojunk` is
  off because it drops the blank lines a long runbook repeats. Each annotation now quotes
  the record's line as the text to copy onto the doc's, through a `visible` rendering that
  writes a tab and a non-breaking space as their escapes and marks trailing, leading and
  repeated spaces with `·`; a pair that differs in nothing else says "only in whitespace",
  so two lines that look the same no longer read as one. `Tools/test_check_runbook_copies.py`
  (44 → 49 tests) pins an inserted line annotating that one line, the record's line in the
  message, and both whitespace renderings.
- `Tools/check-runbook-copies.py` annotates every line where the doc and the record
  differ, not only the first, so a doc with two edits is fixed in one red run rather than
  two: each annotation names the doc's own line, and `Fault(DOC, line, …)` carries it with
  the refusals. GitHub keeps ten annotations per step, so the guard writes at most
  `STEP_LIMIT` (10), doc lines first, and counts the rest in the log; the runner's own
  `::error` for the failed child is the annotation GitHub may drop once all ten are used.
  `Comparison` carries the divergent doc lines as `doc_faults` beside the refused seals,
  the doc-ending-early case still has no line to annotate, and
  `Tools/test_check_runbook_copies.py` (42 → 44 tests) pins two annotations for two edits
  and the cap on a doc changed on fifteen lines.
- The record of the scheduled runs here now agrees with itself. `main-health-audit.yml`'s
  cron produced its first run at 13:28:05Z on 2026-12-04, thirteen hours after its file
  landed and fifty-three quarter-hour slots late, and the pin audit's at 06:44:38Z that
  morning; the ruleset audit's is still the one with none. The workflow header dates that
  and `Tools/check-audit-runs.py` prints the count, but the pin rule in `CONTRIBUTING.md`,
  two `Tools/check-workflows.py` docstrings and the probe's note still said no scheduled
  run had ever been created here. They now say what the crons did, and name the ruleset
  audit as the only one whose cron has produced nothing, so nothing in the tree
  contradicts the header.
- `Tools/check-runbook-copies.py` annotates a refusal that sits on one line on the file
  and line that hold it, so those failures point at the text to fix instead of only at
  this script: a refused seal or a record with no seal on its line in
  `docs/Workers-Builds.artifact.md`, a state line that is not `<key> <value>` or pins a
  key twice on that line in `docs/Workers-Builds.state`, a missing key on the file, a
  malformed artifact id, revision or record digest on the line that pins it, and a record
  that moved since it was pinned on the `record` line. A divergent doc line is still
  annotated with the doc's text, `%`, CR and LF escaped, and a doc that ends before the
  record still has no line and no annotation, and a state that pins no key is annotated
  on the file since no line holds it. `Fault` carries the file, the line (or None) and the
  message, `refused` writes the log line and the fault together, `read_state` also
  returns the line each key sits on, and `Tools/test_check_runbook_copies.py`
  (29 → 42 tests) pins every annotation's file and the line it sits on, the file-level
  one included.
- What `main-health-audit.yml`'s cron has produced now lives in one place, dated: the
  workflow header records the one `schedule` run the Actions API shows — 2026-12-04T13:28Z,
  about thirteen hours after the workflow landed, GitHub having skipped the new cron's first
  slots — and `CONTRIBUTING.md`, `Tools/check-main-health.py`, `Tools/check-workflows.py`'s
  docstring and passing line, `Tools/run-tests.py` and `Tools/test_check_workflows.py` say
  only what a merge does and point at the header. `Tools/check-audit-runs.py` prints, on
  every judged run, how many runs each audit was given by `schedule`, asked with
  `event=schedule`, so the count is read from the API rather than repeated in prose that had
  already gone wrong the first time a scheduled run arrived, earlier that day.
- `Tools/check-audit-runs.py`'s nightly watch no longer waits forever for a `ci.yml`
  `schedule` that has never produced a run. The absence is decided against a recorded
  start: `NIGHTLY_SINCE` holds the moment the cron reached `main` (2026-12-04T10:02:30Z,
  the merge of #109), the hour is read from the cron in the workflow itself rather than
  copied beside the date, and the first slot after that moment is the first time GitHub
  could have created the run. The audits' bound is measured from there, so the line
  printed while waiting now ends with the date it turns red — 2026-12-06T17:23Z for this
  schedule — and past it the nightly fails in a state of its own, naming the recorded
  start, the first slot, the bound and `NIGHTLY_SINCE` to update if the schedule was
  removed and re-added, instead of passing as `waiting` on every `Validate` run forever. A
  cron or a start point the tool cannot read leaves the wait `waiting` and says which half
  was missing, because a start it could not compute is not evidence that GitHub dropped
  anything and `Tools/check-workflows.py` is where a missing daily cron fails.
  `Tools/test_check_audit_runs.py` (69 → 76 tests) pins the start point read from the
  shipped workflow, the first slot on both sides of its landing, both sides of the new
  bound, the red line's wording, the flag moving that date, and the unreadable cron.
- `ci.yml`'s schedule produces no run because it has not been due yet, not because GitHub
  is dropping it, and `CONTRIBUTING.md` now records the measurement that says so: the cron
  reached `main` at 2026-12-04T10:02:30Z, after that day's 05:23 slot had passed, so its
  first slot is 2026-12-05T05:23Z. The crons that do have runs were already a day old, and
  every cron added to this repository has had its first slot skipped and its first run
  arrive ten to forty hours after its file landed — the probe ten hours, main-health
  thirteen, the pin audit twenty-eight, the macOS cron thirty-nine — with the ruleset
  audit's first slot still empty, which is the `schedule` event GitHub documents as best
  effort with no upper bound on its delay and no row left by a dropped occurrence. The
  audits' crons, their push trigger and the watchdog's bound all stay as they are.
- `Tools/check-workflows.py`'s `check_tip_schedule` docstring no longer says main-health
  judges the tip every fifteen minutes either: it names the run a merge starts, and points
  at the header that dates the cron. The same file's module docstring was corrected with
  the header it describes.
- The remaining copies of that claim say the same: `ci.yml`'s note on why it keeps a
  daily schedule, `main-health-audit.yml`'s step that replaces the issue body,
  `Tools/check-main-health.py`'s docstring, the reason `Tools/run-tests.py` gives for not
  running it, `docs/Architecture.md` and the two test comments that explain the refresh
  form no longer tell a reader the audit judges the tip every fifteen minutes.
- `main-health-audit.yml`'s header no longer promises that a red tip is seen within fifteen
  minutes. No run of it had been created by `schedule` when that was written, so the
  paragraph says the push a merge starts judges the tip within seconds of that merge, and
  that a tip which goes red without one waits for the next push to `main` or the next
  scheduled run; the cron stays declared because each run it gets judges the same tip, not
  as a promise a reader can count on. The header now dates what it has produced. The
  body-refresh reason keeps its point without the false cadence. `CONTRIBUTING.md` carries
  the same account, and `Tools/check-workflows.py` says the same in its docstring and in the
  line it prints when the workflow passes.
- `main-health-audit.yml`'s `simulate_partial` note now gives the closer to the run that
  actually closes a drill: the push a merge to `main` starts. It points at the header for
  what the cron has produced and says a scheduled run only comes at its own minute, so a
  reader is not told to expect one to do it; the header records that the cron was meant to
  repeat the merge's judgment. `CONTRIBUTING.md` carries the same account, and its
  paragraph is unchanged around it.
- The three scheduled audits' issues name how the run that filed them was started —
  `scheduled`, `push-triggered` or `dispatch-triggered`, from `github.event_name` — instead
  of opening every claim with "The scheduled … audit failed". A merge and a hand dispatch
  were filed as scheduled failures that may never have happened, so the record could not
  tell the cadence anyone worries about from the run that just landed. The word is derived
  once per reporter into `trigger` and every branch prints it;
  `Tools/ruleset-audit-issue.sh` is handed it as `--trigger` and refuses to compose without
  it. `Tools/check-workflows.py` pins the mapping (all three events and the fallback) and the
  claims, and `Tools/test_check_workflows.py` mutates the shipped workflows to show that a
  reverted claim, a dropped or mis-mapped trigger, a body that lost the word and a step that
  stopped passing `--trigger` all fail.
- The main-health audit's closer says "every required check on the tip of main passed" only
  when the run judged every one of them. A passing run can leave a required context queued
  or missing inside the grace window, and it used to make that claim regardless — the same
  tolerance that lets a merge's push run pass could close an issue over checks it never
  saw. `Tools/check-main-health.py` now ends a green run with `state: complete` or
  `state: partial`, and the closer reads that line: the stronger sentence sits inside the
  branch for a complete judgment, the weaker one says no required check had concluded in a
  failure state and names the grace window, and a log the closer cannot read takes the weak
  sentence. `Tools/check-workflows.py` holds both sentences and the state line in place, and
  three cases mutate the shipped closer to prove an unconditional claim, a dropped weak
  sentence and a closer that never reads the log all fail.
- The issue-lookup rule in `Tools/check-workflows.py` now pins the exact lookup line every
  audit's reporter and closer carry, instead of stripping comments and splitting commands
  to find one: a comment naming `gh issue list` is no longer read as a lookup, a command
  wrapped over two lines is not the pinned line, and the rule stops at the pinned
  `--limit 1000` command rather than guessing what a second lookup meant. The in-step
  comments that named the command in each of the three audits say "a failed lookup"
  instead, and `Tools/test_check_workflows.py` pins each mismatch — a dropped limit, one at
  `gh`'s default, a second lookup, a continued command and a comment naming it.
- `ci.yml`'s `lint` job no longer runs `docker://rhysd/actionlint@sha256:…`: this
  repository's Actions policy allows an action only from a repository its owner holds, one
  GitHub publishes, or one verified in the Marketplace, so every run — on `main` and on a
  pull request alike — concluded `startup_failure` before creating a single job. actionlint
  now comes from its release tarball, pinned by version and by the sha256 of that release's
  asset, the way the shellcheck step beside it already was; the tarball bundles no
  shellcheck, so the pinned one is installed and actionlint picks it up from `PATH`, and the
  two lint steps report what they always did. `Tools/check-actionlint-image.py` went with
  the image — it reproduced the image's bytes from the registry, and the checksum-verified
  download is the same guarantee without a daemon or a second pull — and its self-test, its
  `NOT_HERE` entry, its copy in `Tools/test_retry_drift.py`'s list and the paragraphs that
  described it are gone with it, so that test now holds the two remaining copies of the
  retry.
- `Tools/check-pins.py` and `Tools/check-ruleset.py`
  wait long enough for a shed to pass instead of giving up inside it. The bare 400 Docker
  Hub answers while it sheds anonymous load turned `lint` red on `b01f932` on a sound
  tree: three attempts from a two-second pause covered six seconds, all three came back
  400, and the job failed. Both copies of that retry now use five attempts from five
  seconds, so the pauses are five, ten, twenty and forty seconds — longer than a shed
  lasts and still small beside a job's timeout. Their self-tests pin the window itself,
  the sum of the pauses at both ends, rather than only that each pause doubles, so
  shortening one again has to fail a test instead of passing review; two files that
  each carry the helper is why `Tools/test_retry_drift.py` compares them, and it was its
  failure that showed the first attempt to widen only one copy was half a fix.
- `Tools/check-ruleset.py` and `Tools/check-pins.py` now tell a rate-limited 403 apart from
  a permission 403. GitHub answers an exhausted request quota with 403 — the
  unauthenticated 60-an-hour limit and a secondary limit — so the ruleset audit used to
  blame `RULESET_TOKEN` and `Administration: read` for something that token cannot fix,
  and the pin audit printed `api.github.com returned HTTP 403` beside every pin, which
  reads like a stale pin. Both reads now look at `x-ratelimit-remaining: 0`,
  `retry-after` and a body that says "rate limit", and report a rate-limited read as one
  that judged nothing, with the reset time or the requested wait; a 403 carrying none of
  those still means a refusal and keeps its message. Neither is retried: a second attempt
  inside the quota window fails the same way, and the fix is the token or the reset.
  `Tools/test_check_pins.py` and `Tools/test_check_ruleset.py` pin both readings, the
  headers-only case and the audit line that must not read as a stale pin.
- `Tools/check-ruleset.py` now survives a transient failure from GitHub instead of
  reporting a ruleset drift: `read_ruleset` goes through the same bounded retry the pin
  audit and the image check use, so a connection that does not open, a timeout, or a
  status in `RETRY_STATUSES` (5xx, 408, 425, 429 and the bare 400 GitHub answers while it
  sheds load) is asked again, up to three times with a pause doubling from two seconds.
  Before this, one flaky response failed the audit and, because a failed run files an
  issue, opened an issue about a ruleset that was sound. A 401, 403 or 404 and a body
  that does not parse are still not retried — a second attempt fails the same way — and
  the last failure is reported unchanged so the line names the status that never cleared.
  `Tools/test_check_ruleset.py` pins it: which statuses are and are not retried, a
  dropped connection and a timeout, the three-attempt bound and its doubling pause, and
  that the live read takes that path
- `Tools/check-pins.py` now survives a transient failure from GitHub or Docker Hub
  instead of reporting a pin audit failure: `github_json` and `resolve_image_digest` go
  through the same bounded retry the image check uses, so a connection that does not
  open, a timeout, or a status in `RETRY_STATUSES` (5xx, 408, 425, 429 and the bare 400
  Docker Hub answers instead of 429 while it sheds anonymous load) is asked again, up to
  three times with a pause doubling from two seconds. Before this, one flaky response
  failed the audit and, because a failed run files an issue, opened an issue about a pin
  that was correct. A 401, 403, 404 or 416, a body that does not parse and a digest that
  differs are still not retried — a second attempt fails the same way — and the last
  failure is raised unchanged so the line names the status that never cleared.
  `Tools/test_check_pins.py` pins it: which statuses are and are not retried, a dropped
  connection and a timeout, the three-attempt bound and its doubling pause, and that both
  live lookups take that path
- The three jobs in `.github/workflows/macos.yml` are pinned to `macos-15` instead of
  `macos-latest`, including the `runner` input the `checks` job passes to
  `core-checks.yml`, because `macos-latest` left three dispatches unplaced and cancelled
  on 2026-12-03. It is a hold, not a new baseline: the checks give up the macOS 26
  coverage those earlier runs had until that label is placed again
- `Tools/check-actionlint-image.py` retries a transient registry failure instead of
  failing the required `lint` job on it: a connection that does not open, a timeout, or a
  status in `RETRY_STATUSES` (5xx, 408, 425, 429 and the bare 400 Docker Hub answers
  instead of 429 while it sheds anonymous load) is tried up to three times, with a pause
  that doubles from two seconds. The check failed once exactly that way on `main` — a
  bare `HTTP Error 400: Bad Request` in a quarter of a second on a tree that passed every
  other run — and a re-run was the only recourse. A 404, a body that does not parse and a
  digest that does not match are never retried, since a second attempt fails the same way
  and would only hide the reason, and the last failure is raised unchanged so the message
  still names the status that never cleared. `Tools/test_check_actionlint_image.py` pins
  the retries offline: which statuses are retried and which are not, a dropped
  connection and a timeout, the three-attempt bound and its doubling pause, and that
  `fetch` and `token_for` go through them
- A skip's reason is now held to the workflows it names, not to the tree: every `.yml`
  a `NOT_HERE` reason mentions must exist and must run that file in a `run:` block, and a
  reason that names no workflow fails. "core-checks.yml runs it on both runtimes" used to
  pass as long as any workflow anywhere mentioned the file, so the job it named could
  drop the step and the reason stayed green; the failure now says which workflow never
  mentions it, and which other one does. The shipped reasons were rewritten to name
  `ci.yml`, `core-checks.yml`, `pin-audit.yml` and `ruleset-audit.yml` accordingly, and
  `Tools/run-tests.py` gained `validate-json.py` as a skip: `ci.yml` runs it with the path
  it needs, which the runner has none of
- A fifteenth rule in `Tools/check-workflows.py`: every `Tools/*.py` must be in a
  discovered family, named in `NOT_HERE` with the workflow that runs it, or named in
  `NOT_CHECKS` with what it is instead. The runner finds the suite by two filename
  families, so a `lint-*.py` or `audit_*.py` added tomorrow would be run by nothing and
  no existing rule would mention it — the gap the runner closed, one naming convention
  over. `NOT_CHECKS` holds `stamp-version.py` (writes a version bump; the release
  procedure runs it by hand) and `version_sites.py` (a module the version tools import,
  not a script); the runner itself needs no entry. Both halves are pinned by
  `Tools/test_check_workflows.py`, including an entry that is also a skip and one for a
  file that is not there
- `Tools/check-counts.py` measures the prose that counts the checks required on `main`
  too, from `REQUIRED_CONTEXTS` in `Tools/check-workflows.py`, so the three sentences in
  `README.md`, `CHANGELOG.md` and `CONTRIBUTING.md` fail when a required check is added or
  removed and they are not updated. That number gated merges while it was hand-typed, and
  drifting it is the kind of change nobody notices without opening the branch-protection
  page
- `CONTRIBUTING.md`'s checks, `docs/Architecture.md`'s verification section and the
  `Validate` line in `IMPLEMENTATION-CHECKLIST.md` no longer enumerate the suite either.
  `CONTRIBUTING.md` names `Tools/run-tests.py` and keeps only the commands that take an
  argument of their own — the archive build, `check-archive.py <pack>` and
  `check-installers.py --installers-root`; `docs/Architecture.md` now says the suite is
  discovered and that its entries describe rules rather than membership, so a check with
  nothing to say there still runs; and the checklist names the runner instead of listing
  the checks `Validate` happens to run today, so a check added later needs no edit to it.
  `check_suite_runner` holds `CONTRIBUTING.md` beside `README.md` and the Copilot
  instructions, and its self-test pins a contributing guide listing a file by hand and one
  that never names the runner
- `README.md`'s Checks section points at `Tools/run-tests.py` too, for the same reason the
  Copilot instructions do: the hand-kept list was the other place a check added tomorrow
  went missing. The syntax, JSON and package commands stay, and so does anything the runner
  cannot make on its own — `check-installers.py` without `--installers-root` is now the
  runner's job and gone from the list. The `check_suite_runner` rule holds both documents
  the way it holds a workflow step, names the file and line in its message, and
  `Tools/test_check_workflows.py` pins a README listing a file by hand, a README without the
  runner, a missing README, and an invocation with an argument of its own
- `.github/copilot-instructions.md` points its testing section at `Tools/run-tests.py`
  instead of naming every check by hand. The hand-kept list was the other place a check
  added tomorrow went missing: CI ran it and the agent following the instructions did not.
  The syntax, JSON and package commands the runner does not cover stay, and the archive
  commands keep their arguments — `check-archive.py` needs the built pack and
  `check-installers.py --installers-root` needs the extracted copy, which the runner has
  no path for. The `check_suite_runner` rule holds the guide the way it holds a workflow
  step: it must name the runner, and a suite file invoked with nothing after it fails
  unless the runner leaves that file elsewhere or the line passes an argument of its own;
  `Tools/test_check_workflows.py` pins a missing guide, a guide without the runner, a
  hand-listed file, and the two sound cases
- `Tools/check-workflows.py` enumerates `.github/workflows/*.yaml` as well as `*.yml`, so
  a workflow renamed to the other spelling is still held to the trigger, timeout, pin and
  line-continuation rules instead of dropping out of the generic half of the check. The
  named rules still require their exact filenames, because `release.yml` calls `ci.yml`
  and both `ci.yml` and `macos.yml` call `core-checks.yml` by path. Its self-test finds
  both spellings in a temporary directory and runs the whole script against a copy of the
  tree with an extra `.yaml` workflow, once breaking a rule and once satisfying them;
  `Tools/check-runtimes.py`, which already enumerated both, now has a test for it too
- `Tools/check-runtimes.py` reads the actions it compares from `ci.yml` instead of a
  hardcoded list of three: every action `ci.yml` pins — `actions/upload-artifact` and
  `actions/download-artifact` today, and any pin added later — must carry the same commit
  in every other workflow that uses it, so a new shared pin is covered without the check
  changing. A pin of an action `ci.yml` does not carry is still left to the daily audit.
  `Tools/test_check_runtimes.py` pins a stale `upload-artifact` failing, a matching one
  passing, an action added to `ci.yml` being compared with no list edit, and a `ci.yml`
  with no action pin failing
- `Tools/check-pins.py` and `Tools/check-dependabot.py` read both workflow spellings
  GitHub accepts, `.yml` and `.yaml`. Both globbed only `*.yml`, so a workflow renamed to
  `.yaml` dropped out of the daily pin audit and out of the rule that insists Dependabot
  covers every workflow using an action, with every check still green. Their self-tests
  put a `.yaml` file beside a `.yml` one and require both to be read
- `ci.yml` writes each of its three repeated action pins once: the first `checkout`,
  `setup-node` and `setup-python` step anchors its `uses:` value (`&checkout`,
  `&setup-node`, `&setup-python`) and the three other jobs alias it, so a bump is one edit
  instead of one per job. `Tools/check-pins.py` reads the anchored shape and skips the
  `*alias` lines, so the daily audit still checks each SHA against its release comment —
  once, where the pin is written — rather than losing the three actions it could not match
- `.github/workflows/verify-release.yml` writes its two repeated pins the same way: the
  Linux job anchors `checkout` and `setup-python` with `&checkout` and `&setup-python` and
  the Windows job aliases them, so a bump is one edit instead of one per job. `setup-node`
  appears in only one job, so it stays a plain pin
- `Tools/check-runtimes.py` fails when a pin `ci.yml` or `verify-release.yml` repeats
  across jobs is written more than once: an action more than one job uses must be anchored
  once and aliased, because a copy parses as an equal but separate string and the jobs
  would drift apart the first time one was bumped — and a copy that keeps the same SHA
  passes every comparison of values, so the arrangement is what the rule reads, which
  closed the same gap in `ci.yml`'s three pins. The same three pins are compared by commit
  in every other workflow that carries them — `core-checks.yml`, `release.yml`, the
  verifier and the rest — so a bump reaching one file but not the others cannot leave a
  workflow on an action commit no CI run tested. `Tools/test_check_runtimes.py` pins an
  aliased pair passing, a copy of either pin failing, a drift from `ci.yml` failing on
  each shared action, a stale pin in another workflow failing, and a real anchor parsing
  to one object
- `Tools/check-runtimes.py` fails when `ci.yml`'s `core-checks` job stops aliasing the
  `validate` leg list: a copy parses as an equal but separate list, so replacing `*legs`
  with the same legs would let the two matrices drift again with every other rule quiet.
  The check compares the two lists by identity, which is what PyYAML returns for an alias,
  and its self-tests pin an aliased list passing, a copy failing and a real anchor parsing
  to one object
- `ci.yml` writes its worker-runtime matrix once: `validate` anchors the leg list with
  `&legs` and the `core-checks` job aliases the same list with `*legs`, instead of the two
  jobs each carrying a copy. Both legs now name their runner with `runner:` so one list
  serves both. The parity rule added for the copies is retired with them: there is nothing
  left to compare, and the floor rule still holds `core-checks` to the README minimums.
  GitHub Actions has accepted YAML anchors and aliases since September 2025
- `Tools/check-runtimes.py` holds the two workflows that call the shared checks to the
  matrix as well: `ci.yml`'s `core-checks` legs must include the README floor pair — Node
  18 with Python 3.8 — as one leg, or the six shared checks never run on the floor, and
  `macos.yml` must pass `core-checks.yml` a `node-version`/`python-version` pair one of
  those legs runs, or the scheduled macOS run is checked on a runtime nothing else
  exercises. `Tools/test_check_runtimes.py` pins both: splitting the floor pair across
  two legs fails, and so does a macOS pair no leg runs
- Every action still on a Node 20 release moved to the one that runs on Node 24:
  `actions/checkout` v7.0.1 (from v4.4.0), `actions/setup-node` v7.2.0 (v4.4.0),
  `actions/setup-python` v7.1.0 (v5.6.0), `actions/upload-artifact` v7.0.2 (v4.6.2),
  `actions/download-artifact` v8.0.2 (v4.3.0),
  `actions/dependency-review-action` v5.0.1 (v4.9.0) and
  `softprops/action-gh-release` v3.0.5 (v2.6.2). GitHub forced each of those onto Node 24
  and annotated the job that ran it with a deprecation warning, so the pin named a
  runtime the action no longer ran on; every workflow, the CodeQL one included, now
  carries the same release of each. `github/codeql-action` v4.39.5 was already on Node 24
  and is the newest release, so it stayed put
- `ci.yml` and `macos.yml` call `.github/workflows/core-checks.yml` instead of each
  carrying the six checks: `ci.yml` calls it from a `core-checks` job once per matrix leg,
  so the Node 18 / Python 3.8 floor still runs those checks, and `macos.yml` calls it on
  `macos-latest`. A command now lives in one place, which is why the parity rule that
  compared the two copies is retired rather than kept in step
- macOS checks moved out of `ci.yml` into `.github/workflows/macos.yml`, scheduled daily
  and dispatchable instead of running on every push, pull request and tag. macOS runners
  are the ones GitHub runs short of: the job has sat queued with no runner assigned while
  every other leg finished, and a job inside `ci.yml` keeps that run from concluding, so
  `release.yml` — which gates publishing on it — could wait on a runner GitHub had not
  placed. `continue-on-error` cannot fix that, because a job no runner starts never
  reaches a conclusion; keeping macOS out of the gate is the policy that cannot hold a
  release open. Linux and Windows still block every change, and a macOS-only regression
  now waits for the next daily run instead
- `Tools/check-counts.py` checks every occurrence a claim's pattern matches, not only the
  first: a file that repeated a count had its second sentence read by nothing, so a
  correct first statement covered a stale one. `Tools/test_check_counts.py` pins a
  repeated matching pair staying quiet, a stale later occurrence failing and two stale
  occurrences each reported
- `release.yml` calls the `ci.yml` workflow as a `checks` job and gates publishing on it,
  so a tag whose commit fails the smoke test, the Node/Python conformance comparison,
  lint or the packaging checks cannot create a release; the jobs are called, not copied
- `ci.yml` triggers on `main` pushes and on pull requests, so a branch push is checked
  once instead of once by `push` and again by `pull_request` for the same commit; a tag
  still runs each check once, through `release.yml`'s `checks` job. `workflow_dispatch`
  covers a branch that has no pull request yet, which the narrower `push` trigger would
  otherwise leave unchecked
- `codeql.yml`, `dependency-review.yml` and `security-scan.yml` run on every pull
  request instead of only those targeting `main`: a `branches:` filter only matches a
  listed base branch, so the workflows used to skip a pull request based elsewhere
  while it was in review
- `security-scan.yml` installs from the committed lockfile with `npm ci
  --ignore-scripts` before `npm audit`, instead of generating a throwaway lockfile per
  run, so the audit covers the tree the repository ships rather than one resolved at
  audit time, and a dependency edit without its lockfile fails the job
- `.github/dependabot.yml` also tracks `npm` for `/installers` and `/server`, weekly,
  beside the `github-actions` entry; it stays quiet until a dependency exists
- `ci.yml` gives every run a `concurrency` group of its own, keyed on `github.run_id`, so
  no run is cancelled or replaced while it waits for a runner, and every CI job now has a
  `timeout-minutes`
  instead of the six-hour default — 15 for `validate`, `package` and `lint`, and 30 for
  the Windows job, which runs the live trace; `release.yml`'s release job has one too
- `release.yml` refuses a tag that disagrees with `VERSION`, and both must be a bare
  `MAJOR.MINOR.PATCH` (a `-rc1` suffix is rejected), builds `dist/v<version>` from
  `VERSION`, runs `check-version.py` before packaging and `check-archive.py` on the
  built pack before uploading, so a release cannot publish a pack whose name and
  stamped sites disagree
- `release.yml` runs the release job on a pinned Python 3.12 (`actions/setup-python`)
  instead of the image's `python3`, so the version check, the archive builder and
  `check-archive.py` behave on tag day the way they do in CI
- Every action in every workflow is pinned to a commit SHA with its release in a
  comment — `actions/checkout` v7.0.1, `actions/setup-node` v7.2.0,
  `actions/setup-python` v7.1.0, `actions/upload-artifact` v7.0.2,
  `actions/download-artifact` v8.0.2,
  `actions/dependency-review-action` v5.0.1, `github/codeql-action` v4.39.5 and
  `softprops/action-gh-release` v3.0.5 — and a new `.github/dependabot.yml` opens a
  weekly `github-actions` PR that moves the SHA and the comment together, so a
  re-tagged action cannot change what an already cut tag runs
- The release archive ships `VERSION`, and `Tools/check-archive.py` fails when it
  disagrees with the version in the packaged server and unified installer, so an
  archive cannot be published under a stale version
- The copy guard writes a GitHub `::error` annotation on the divergent line of
  `docs/Workers-Builds.md`, so a pull request's annotations point at the runbook text
  instead of only at `Tools/check-runbook-copies.py`. The message carries the doc's own
  line, with `%`, CR and LF escaped so a runbook line cannot become another workflow
  command, and no annotation is written when the doc has no line to point at (it ends
  before the record); faults in the record and the pin are annotated on their own lines,
  recorded under Changed.
  `Tools/test_check_runbook_copies.py` pins the annotated line, an extra doc line, the
  early-ending doc, the escaping and the quiet passing tree.

- `initialize` negotiates the protocol version instead of answering `2024-11-05`
  regardless of what the client asked for. Both servers echo `2024-11-05` when it is
  requested and answer `2024-11-05` for any other value — a newer or older MCP version,
  or one that is not a string — so a client is never told a version the server does not
  speak. `Tools/test_parity.py` pins the supported, newer, older and malformed cases on
  both servers; with a single supported version the echoed and the fallback answers are
  the same string, so the unsupported rows are what catch a version being echoed that
  the server does not speak

### Fixed
- The PowerShell installers choose a `python.exe` or `py.exe` that actually runs Python 3.8
  or newer. They took the first `python.exe` on PATH, which on a stock Windows machine is
  often the Microsoft Store alias: it prints a notice and exits non-zero, so the installer
  wrote a config whose command could never start the server. `Find-Python` runs each
  candidate and skips one that fails; with none left the installer says so and stops.
- `cloudflare-mcp start` no longer writes its log line to stdout. The server it launches
  inherits stdout and speaks JSON-RPC on it, so the `Starting MCP server` line reached an
  MCP client as its first, malformed message. `start` now logs to stderr.
  `Tools/check-installers.py` runs `cli.js start` and fails on any stdout line that is not
  JSON-RPC; its handshake skips such lines, which is how this went unnoticed.
- The PowerShell installers write their JSON files as UTF-8 without a byte order mark.
  Windows PowerShell 5.1 writes one for `Set-Content -Encoding utf8`, and Node's
  `JSON.parse` and Python's `json` both reject a file that starts with one.
  `Tools/check-installers.ps1` now reads the bytes, because `ConvertFrom-Json` accepts a
  mark that those parsers do not; `Tools/check-installers.py` does the same check.
- Both servers read stdin as UTF-8 whatever the platform or the chunking. The Node server
  decoded each chunk on its own, so a character split across two pipe writes came back as
  two U+FFFD. The Python server used the locale's codepage, so a cp1252 pipe (Windows)
  turned `é` into `Ã©`, and a stray invalid byte became a lone surrogate that was written
  back out where Node answers U+FFFD. Node now sets the stream's encoding and Python
  reconfigures stdin to UTF-8 with `replace`; `Tools/test_session_survival.py` drives both
  with a split character, a cp1252 pipe and an invalid byte.
- A `tools/call` naming an `Object.prototype` member (`constructor`, `__proto__`,
  `toString`) is answered `Unknown tool '<name>'` by the Node server, as the Python server
  already did. It looked the name up on the tools object itself, found Object's own
  members, and answered with an internal `Cannot read properties of undefined` message.
- Part G's step 2 now says the trigger listing carries the same `repo_connection.repo_name`
  as the build record, not a `repo_name` of its own: the listing route's result nests it
  under `repo_connection` — Cloudflare's API reference and its own Workers Builds types both
  show that shape — so an operator following the step was looking for a field the answer
  does not carry. The stop check is unchanged. Both copies and the record's pin move
  together, and `Tools/check-runbook-copies.py` is what catches them parting.
- `Tools/check-audit-runs.py` dates a moved cron from the commit that actually carried it on
  the checked first-parent line. An ordinary merge that integrates a branch's cron move no
  longer takes the credit from the branch commit that set it; a merge that puts an older
  cron back, which no branch commit set, is itself where the cron came back; a branch that
  changed and restored a cron before integration never reached the checked line and is not
  an arrival; and a workflow absent from a readable commit is a commit carrying no cron,
  not an unreadable history. The pinned records are held to the same walk, so a record
  naming the branch commit of an ordinary merge passes and one naming the merge fails, and
  `Tools/test_check_audit_runs.py` (214 → 219 tests) pins all four shapes plus fixture
  assertions that a conflict merge really started (`MERGE_HEAD`, two parents).
- `Tools/check-runbook-copies.py` counts the doc lines it marks in the step summary from the
  doc's own faults, not by skipping `len(noticed)` positions in the fault list. A notice is
  only ever a doc line, so a refused seal or a state line that fell in the notice range
  started the marks that many faults too early and re-marked doc lines that already had a
  notice: with eight unreadable state lines ahead of a twenty-five-line divergence, the
  eighth was left to the log and the page marked sixteen lines, doc line 10 among them,
  while only the fifteen past the notices were unannotated. The count sentence above the
  diff named that same inflated number. `Tools/test_check_runbook_copies.py` (103 → 104
  tests) pins the ordering: seven errors, ten notices, sixteen faults left to the log, and
  exactly the fifteen doc lines past the notices marked.
- `Tools/check-audit-runs.py` reads a workflow's `schedule:` past a comment-only line
  instead of ending the block there. A `#` line is not a key, but read as the first
  unindented line it closed the schedule before its `- cron:` entries, so a workflow that
  declared a cron with a comment above or between its entries was judged as carrying none
  and its pin failed on a tree that was correct. `Tools/test_check_audit_runs.py` pins both
  directions: a comment inside the block leaves the entries read, and one below it cannot
  swallow the key that really ends it.
- `Tools/check-audit-runs.py --dispatch-stale` reads a held run's `status` only when the
  listing gave it as a non-empty string, and calls the run `open` otherwise. The status is
  prose in the `queued` line, so a listing that answered with an object or a number put its
  repr there — `runs are already {'state': 'queued'} and 42 on main` — while the same
  listing's addresses were still read through an id. `Tools/test_check_audit_runs.py` pins
  that line for both shapes.
- `Tools/test_check_runbook_copies.py` no longer posts the copy guard's annotations twice
  when the shipped pair parts. The repository case runs the guard with its output captured
  and puts the message in the assertion, so the guard's own stdout posts nothing — but
  `unittest` prints that assertion message into the job log, and the `::error` commands it
  carried were posted again, six of the seven (the first having the failure text glued to
  it), taking the slots the runner keeps for its two failed children and the step's failure
  line. Ten divergent lines therefore still ended with the self-test's child annotation and
  the step's line dropped, while `annotations_count: 10` read as success because two doc
  annotations were repeats. Each captured command line is now prefixed with a backslash,
  which leaves it readable and cannot start a command even after GitHub trims the line's
  leading spaces — a space could not, as a ten-line probe showed the space-prefixed lines
  taking the slots again — and the self-test pins a failing capture whose every line starts
  no command.
- The Workers Builds runbook's Part A now says to pick the account whose id ends in
  `582f1`, not `852f1`: `28812e930e353da2e817e82da88582f1` ends in the former, and a reader
  matching the wrong suffix is how the other account gets opened. The Short version shortens
  the same id, and the Part C paragraph now says to save the block above as `part-c.sh`
  before running `bash part-c.sh …`, which the text had assumed. Both copies and the
  record's pin move together, and `Tools/check-runbook-copies.py` is what catches them
  parting.
- The main-health audit's issue now reports the current state of the failing checks instead
  of one comment per run. It runs every fifteen minutes, so a red `main` was stacking dozens
  of near-identical comments a day over an issue whose body still described the first
  failure; each failing run now replaces the body, which always names the newest run, and
  a passing run closes the issue with one comment as before. `Tools/check-workflows.py`
  names the refresh form in each audit's `SCHEDULED_AUDITS` entry and holds every reporter
  to its own — a comment for the daily pin and ruleset audits, `gh issue edit` for
  main-health — and fails the other form, so neither can drift into the other's way of
  writing.
- The main-health audit now fails when a required context has no check run on the tip of
  `main`, or is still queued, once the tip is older than thirty minutes: a required check
  that nothing reports — a job renamed out of the name the stored ruleset still requires —
  leaves every merge waiting for a status nothing sends, and no check ever concludes red
  for the audit to name. The age is read from the commit date, since a context with no run
  has no timestamp of its own, the push run's first minutes still read as early, and
  `--grace-minutes` moves the bound. `Tools/test_check_main_health.py` pins both states,
  both sides of the bound and the commit date that measures it.
- The pin and main-health reporters now name `GH_REPO: ${{ github.repository }}` in their
  own env, as the ruleset audit's already did. A failed checkout leaves `gh` no `origin` to
  infer the repository from, and the reporter guarded by `if: failure()` is the step such a
  run reaches: without the name it wrote a body and `gh` filed nothing, which is the
  silence those steps exist to break. `Tools/check-workflows.py` now holds every audit's
  reporter to that exact value, not only the one whose body is composed in a script, and
  `Tools/test_check_workflows.py` pins a missing `GH_REPO` and one taken from another
  context.
- The ruleset audit's issue body is capped at what GitHub accepts, so a huge log can no
  longer make the report file nothing. `gh issue create` refuses a body past 65,536
  characters with a 422, and the step then exits under `set -o errexit` having filed
  nothing at all — the silence the reporter exists to break — while the log is the one
  input whose size nobody controls: a minified API response or a traceback holding a whole
  body is a single line. `Tools/ruleset-audit-issue.sh` now quotes at most its first twenty
  lines, each cut to 500 characters, and says on a line of its own what it left out and
  where the rest is, so a short list is not read as the whole finding; the count in the
  opening sentence still counts every `FAIL: ` line the run printed.
  `Tools/test_ruleset_audit_issue.py` files a 200,000-character line, a forty-five-line log
  and both at once, and holds each body under the limit GitHub refuses.
- The pin and main-health audits' issue bodies are capped the way the ruleset audit's is.
  `Tools/cap-issue-body.sh` keeps the first twenty lines of output, each cut to 500
  characters, and says on a line of its own what it left out, so a log holding one huge
  line cannot make `gh issue create` refuse the body and file nothing. The ruleset composer
  runs that same script instead of keeping its own copy of the cap, a checkout that leaves
  the script out composes nothing and the step writes its fallback body, and
  `Tools/test_cap_issue_body.py` pins both cuts, the UTF-8 boundary, the exit status and
  the 65,536-character bound. `Tools/check-workflows.py` holds each reporter that writes
  its own body to the guarded call, so a later edit cannot drop the cap.
- The issue steps of every scheduled audit now tell `gh issue list` how much of the list to
  read. `gh` answers with the 30 newest issues unless it is given `--limit`, so as a
  repository's issue list fills, the audit issue — open since the first failure — is the
  first to fall off that page: the reporter reads it as "no issue open" and files a second
  issue, and the closer closes nothing, both exiting 0. Each of the six lookups passes
  `--limit 1000`, and `Tools/check-workflows.py` fails any lookup that carries none, or a
  value no larger than `gh`'s default, with `Tools/test_check_workflows.py` pinning the
  missing and at-the-default cases in both steps of every audit.
- CI runs are no longer cancelled while they wait for a runner. `ci.yml` shared one
  concurrency group per ref, and GitHub keeps only one pending run in a group: each new
  push or dispatch replaced the queued run, so the pushes on 2026-12-02 produced runs that
  were all cancelled before starting (the one push run that did start was cancelled by the
  dispatch that arrived twelve seconds later). Every run now has a group keyed on
  `github.run_id` that nothing can join, including a superseded pull request run, which
  runs in full beside the newer one. `release.yml` and `verify-release.yml` had the same
  shape for a tag — the tag push and every dispatch for it shared one group — so each now
  has a run-keyed group too, and `Tools/check-workflows.py` fails any of the three if its
  group stops naming `github.run_id`
- `dns_check` consults the hosts file on both servers. Node used `dns.promises.resolve4`
  and `resolve6`, which only query DNS, so `localhost` and a hosts-file alias reported
  `domain does not resolve` there while Python resolved them; Node now uses
  `dns.promises.lookup`, the same `getaddrinfo` call Python makes. An IPv6 literal is
  reported in canonical form (`2001:db8::1` for `2001:DB8::1`), as `getaddrinfo` reports
  it, and `Tools/check-conformance.py` asserts the hosts-file answer for `localhost`
- The handler audit left four parity gaps that the corpus did not cover. `doh_test`
  classified a raw NUL (and every other C0 control or DEL) in the URL and a non-numeric
  or out-of-range port differently on the two servers: one refused the URL with -32602
  while the other dialled it, and a tab in the host made Node fetch a URL Python rejected.
  Both now refuse such a URL with `url must be a valid HTTP(S) URL`. A name that resolves
  nothing reports the shared `domain does not resolve` instead of `getaddrinfo`'s or
  c-ares's wording, and a literal IPv4/IPv6 address (`0.0.0.0`, `127.0.0.1`, `::1`) is its
  own answer on both, where Node used to report ENOTFOUND. `Tools/test_parity.py` pins
  every case
- Two more handler-level leaks turned up in the same audit. Node's `dns_check` threw
  `ERR_INVALID_ARG_VALUE` synchronously out of `dns.promises.resolve4` for a domain with
  a NUL byte in it, so the call answered -32602 with a Node-internal message where Python
  reported `domain is not a valid hostname`; a synchronous throw is now a rejection and
  the name is judged like any other resolver failure. Python's `trace_route` raised
  `UnicodeEncodeError` for a destination holding a lone surrogate once a traceroute was
  on `PATH`, because `subprocess` cannot put one into an argv; the surrogate is now
  substituted with U+FFFD exactly as Node's spawn does, and an encoding failure is a tool
  result. Python's `dns_check` also treats every resolver `OSError` — `herror`, not only
  `gaierror` — as a result. `Tools/test_session_survival.py` now runs with a `traceroute`
  shim first on `PATH`, requires a tool result rather than a protocol error from these
  calls, and compares the status each server reports for every failed call
- A malformed `doh_test` URL no longer ends the Python server's session. `http.client`
  raises `InvalidURL` — not an `OSError`, so the handler's `(URLError, TimeoutError,
  OSError)` did not catch it — for a host with a space or an empty label in it or a
  non-numeric port, and `ValueError`/`UnicodeError` for a URL it cannot encode (a
  non-ASCII path, a newline in the port). Each escaped `process_message`'s `(TypeError,
  ValueError)` and terminated the process mid-stream, so every later request in that
  session got no answer, while the Node server returned a tool result for the same URL.
  A host `http.client` will not put on the wire is now the shared `url must be a valid
  HTTP(S) URL` error the Node parser gives, and the remaining send failures are tool
  results. The handler no longer assumes its own exception types either: `tools/call`
  answers any handler failure with -32602, as the Node dispatcher does, so one bad call
  cannot take the session with it. `Tools/test_parity.py` sends both space-in-host URLs
  to both servers, and a deeply nested line is a parse error rather than the
  `RecursionError` that also killed the Python server
- `trace_route` agrees between the two servers on Windows again: `server/index.py`
  spawned `tracert` by bare name, and Windows' `CreateProcess` searches its own `System32`
  even when `PATH` does not name it, so the Python server reported a real trace where the
  Node server reported `unavailable` — which is what `docs/TROUBLESHOOTING.md` says an
  empty `PATH` should produce. Both search `PATH` for the binary before running it
  (`PATHEXT` decides the extension on Windows), which is the split the Windows job's
  conformance comparison saw once its request path was fixed
- `Validate Windows installers` failed in a step named after `tracert`, but the trace was
  fine: both servers printed `traced 127.0.0.1 in 5 lines`, and the comparison run of the
  same step failed with `server/index.js answered 0`. The harness preloads its probe stub
  through `NODE_OPTIONS`, and a Windows path quoted there loses its backslashes to the
  option parser (`Cannot find module 'D:aTemp...'`), so node exited before reading a
  request. The stub path now goes in with forward slashes — in `check-conformance.py` and
  in the two other harnesses that preload a stub the same way — and a server that answers
  nothing fails with its exit code and stderr instead of only a response count
- The Node 18 / Python 3.8 leg ran on `ubuntu-22.04` instead of `ubuntu-latest`: that
  image is Ubuntu 26.04 now and its `python-versions` manifest carries no 3.8 build, so
  the floor leg failed in `Set up Python` before it ran a check. The leg names its own
  `os` in the matrix and the job runs on `${{ matrix.os }}`, so the release leg stays on
  `ubuntu-latest`
- `CodeQL Advanced` no longer fails on every push: the repository's default code-scanning
  setup was enabled while `.github/workflows/codeql.yml` (advanced configuration) also
  uploaded SARIF, and GitHub refuses that combination with "CodeQL analyses from advanced
  configurations cannot be processed when the default setup is enabled". Default setup is
  off, so the pinned workflow is the one scanning
- `dns_check` now converts a Unicode domain on both servers instead of leaving it to the
  resolver. Node's `dns` module rejected the raw UTF-8 label (`münchen.test not found`)
  while Python's `getaddrinfo` encoded and resolved it, so one server returned addresses
  and the other an error for the same domain. Both lowercase and NFC-normalise first, so
  case and composition no longer matter, and both refuse a name that is not a valid
  hostname with the same `domain is not a valid hostname` result and the name as typed,
  while a plain ASCII name is still left to the resolver as before; `faß.test` and `ς.test`
  still encode differently by standard, and both are documented and pinned rather than
  quietly disagreeing. An invalid ASCII name no longer surfaces as a `-32602` protocol
  error from CPython's `UnicodeError` on one server and a c-ares `EBADNAME` tool error on
  the other: both report `domain is not a valid hostname`, and the parity corpus covers
  `a..b` and an over-long label
- `release.yml` no longer appends the repository's whole history to a first tag's
  release body: with no earlier tag the curated notes stand alone and a notice is
  logged, and otherwise only the commits since that tag are listed
- `Tools/check-links.py` checks the Markdown files git tracks, so ignored build output
  and untracked scratch trees no longer fail the link check or change its count
- The release documentation no longer claims that no tag exists: the v1.0.1 notes, the
  v1.0.0 notes header, the 1.0.0 entry below and the release checklist record that
  v1.0.0 was never tagged, so publishing v1.0.1 cannot make them false
- Differences between the two servers that the fixed conformance cases missed, found by
  `Tools/test_parity.py`: the Python `export_results` escaped non-ASCII characters in
  JSON output where Node wrote them raw; Python rejected `results: null` while Node
  treated it as `{}`; Node treated `arguments: null` as omitted where Python rejected it;
  a NUL byte in `destination` reached `subprocess` in Python and failed with "embedded
  null byte" instead of the validation message; a non-string or missing tool name was
  reported as `'None'` by Python and `'null'`/`'undefined'` by Node; and the two servers
  chose different messages for a DoH URL whose scheme was missing, non-HTTP or carried
  credentials
- Results that only differ against a live network, found once the parity test stubbed the
  resolver and served DoH locally: Python raised on a 4xx/5xx DoH response and lost its
  status and body instead of returning them as a tool result; Python kept an unbounded
  non-JSON body where Node caps it at 4096 characters; Node listed resolved addresses in
  resolution order where Python sorts them; and Node repeated a failed lookup's message
  once per address family where Python reports it once. The parity corpus now checks every
  `dns_check` list against a sorted, de-duplicated copy of itself, not only the pinned
  dual-stack case
- A `traceroute`/`tracepath` that exists but cannot execute (wrong format, permissions)
  no longer kills the Python server: it returns a failed trace, the way Node does, instead
  of raising out of the request loop
- The suite's own self-tests no longer annotate a green run. `Tools/test_run_tests.py` ran
  the discovery runner over a temporary tree holding a failing `test_bad.py` and let its
  stdout through, so the runner's `::error file=test_bad.py::test_bad.py exited with
  status 3` reached the step log and became two annotations on every run of both
  `Validate` legs, passing or not, naming a file that only ever existed in a temporary
  directory. Those cases now read the runner's output through one helper that redirects
  stdout, so the `::error` lines that annotate a real failure are still written by a real
  run and by nothing else

- The Python server's `export_results` CSV depended on the runtime: `csv.writer` quotes a
  bare carriage return on 3.10+ and leaves it bare on 3.8, where Node always quotes it, so
  the same result object produced two different documents. Cells are now quoted by the
  Node server's rule on every version. Found by running the checks on 3.8
- `Tools/check-archive.py` used `str.removeprefix` (3.9+) and
  `Tools/check-actionlint-image.py` annotated with `dict[...]` and `str | None` (3.9+/3.10+),
  so the archive and image self-tests failed on the Python 3.8 floor. The first is sliced
  and the second takes its annotations from `__future__`
- The two servers stamped results differently — `…Z` in Node, `…+00:00` with
  variable-length microseconds in Python — so the parity and conformance comparisons had
  to drop `timestamp` before diffing. Both now emit `YYYY-MM-DDTHH:MM:SS.mmmZ`, and
  `Tools/check-conformance.py` / `Tools/test_parity.py` assert that shape instead of
  ignoring the field, so a server that changes format fails the comparison
- `doh_test` echoed different URLs: Node returned `url.toString()`, which adds the path
  slash and normalises the host, where Python returned the string supplied. Both echo the
  request verbatim now, and `Tools/test_parity.py` compares each echo with the URL it
  sent, including a fixture endpoint addressed without a path
- `trace_route` returned different fields: Node reported a completed trace with only
  `output` and turned a non-zero exit into `error`, where Python returned `returnCode`
  beside `output`. Node now runs the tracer with `spawnSync`, so any run that completed —
  successful or not — carries `returnCode` and the captured `output` on both servers, and
  only a utility that could not run gives `error`. The parity corpus runs a shim
  traceroute that succeeds for one destination and exits 1 for another, and asserts both
- `export_results` wrote numbers in CSV cells differently: Python used `json.dumps`, so
  `1230.0` came out as `1230.0` where the Node server's `JSON.stringify` gives `1230`,
  and a nested `1.0` differed the same way. Python now renders every non-string cell
  itself — shortest round-tripping digits, with `JSON.stringify`'s rule for the plain
  and exponent forms — so the two CSV documents match. `Tools/check-conformance.py`
  exports a result holding floats and a lone surrogate and asserts no numeric row
  keeps a `.0`
- The step summary escaped everything a table cell reads as markup except the backtick,
  so a non-required check whose name held a backtick pair opened a code span inside the
  one wrapping the name and GitHub rendered the pair as markup, dropping both characters.
  `cell()` maps the backtick to its entity after the ampersand, which would otherwise
  escape the entity itself
- The step summary wrapped the check name in a code span but left the app name bare, and
  a code span is no shelter on GitHub: a third-party integration whose name held a link,
  a strike-through or emphasis rendered Markdown of its own in that column. `cell()`
  escapes brackets, a backslash, emphasis, strike-through and the colon that autolinks a
  bare URL as entities, and the app cell is a code span like the check's
- A commit whose committer date was ahead of the audit's clock made the tip's age a
  negative number, so a required context that never reported was never overdue and the
  audit passed a gate it had not judged. The age is clamped at zero, and a stamp that far
  ahead is named as a finding while a required context has not concluded
- The main-health audit wrote its step summary only on a passing run, and only for the
  non-required checks that reported red in zero seconds, so the run the workflow files an
  issue about left its own page empty and a reader had to open the log to learn why. The
  summary now carries every finding — a red required context, one that never reported, a
  read that failed, a tip stamped in the future — beside the cosmetic notices and the
  run's counts, written in a single block before any of the failing returns; a passing
  run with nothing to notice still writes nothing
- A non-required check run whose app reported no page for it made the step summary write
  `[build]()`, a link to nowhere that GitHub renders as the bare word "build", so the
  Run column silently lost the run. The cell is a link only when the API supplied a page
  and says `no run link` otherwise
- The main-health audit judged a required context from whichever run of that name was
  newest, whichever app posted it, so a check run another app posted under a `Validate` or
  `Lint` name could hide the GitHub Actions run and decide the verdict. Each context is now
  judged only from a run whose `app.slug` is `github-actions`, check runs are read with
  `filter=all` so a stranger's newer run cannot push the real one out of the answer, and a
  context whose only run came from another app is missing with that app named in the
  finding, so a wrong slug shows itself
- The ruleset audit compared only the names of the checks the ruleset requires, so a
  context unpinned from the GitHub Actions app read as enforced while a run any other app
  posted under that name could satisfy the merge gate. Each required context is now held
  to that app's id, and an unpinned context — or one pinned to another app — is reported
  with the id it needs
- `doh_test` reports a response whose body stops before it is complete as a failed request
  on both servers. Python's `read1` saw a short `Content-Length` body without raising and
  answered `status: "ok"` with the partial body, while Node answered the bare stream error
  `aborted`; both now return `DoH response ended before its body was complete`, for a body
  framed by `Content-Length` and for a chunked body that ends before its last chunk.
  `Tools/check-conformance.py` serves both cuts from its loopback fixture and asserts the
  result on each server.
- `doh_test` reports a body the peer cuts with a TCP reset as the same failed request as a
  body that stops short on both servers. Python's body read let the platform's
  `ConnectionResetError` through, so the result carried `[Errno 104] Connection reset by
  peer` while Node answered `DoH response ended before its body was complete`; a reset is
  now raised as the cut the `IncompleteRead` arm already answers, with the deadline still
  winning when the clock closed the socket. `Tools/check-conformance.py` resets a
  `Content-Length` body and a chunked one from a raw loopback fixture, resets a third over
  TLS with a certificate the session is told to trust, and asserts the shared message on
  each server; `Tools/test_doh_deadline.py` pins the mapping where
  the socket chain is reachable and where it is not.
- Every installer writes both `config/mcp-server.json` and `config/mcp-client.json` from
  one entry, so a second install into the same folder cannot leave the two naming different
  servers. `installers/cli.js` wrote only the server config, which left the client config
  of whichever installer ran before it, aimed at the server the new install had replaced;
  it writes both now, and `cloudflare-mcp status` reads both and fails when they disagree
  rather than only checking that the server config exists. `Tools/check-installers.py`
  installs every installer a second time into one folder and compares the two entries
  after each.
- `installers/cli.js` and `installers/install-mcp-server.py` keep the install under
  `%APPDATA%\Cloudflare-MCP` on Windows, the folder both `.ps1` installers write, so
  `cloudflare-mcp status` reads a PowerShell install instead of an empty folder under
  `%USERPROFILE%\.local`. Both read the folder from `APPDATA` and stop with a message
  when that variable is unset. `Tools/check-installers.py` points `APPDATA` and its
  expected config directory at the temporary folder on Windows, so the check writes
  nothing to the profile it runs in.

### Security
- `SECURITY.md` says what `Tools/doh-tls-reset-key.pem` is: the key of a self-signed
  loopback test certificate that only `Tools/check-conformance.py` loads, and that no
  server, installer or release artifact reads. `.github/secret_scanning.yml` excludes it from
  GitHub secret scanning so a scanner's report of it is not mistaken for a leak. It stays
  committed rather than generated, because generating it would need `openssl` on every CI
  runner, and only the macOS job names one.
- `Tools/check-archive.py --extract-to` no longer extracts unchecked on a Python without
  `tarfile`'s `filter` argument (before 3.8.17, 3.9.17, 3.10.12, 3.11.4 and 3.12). The
  fallback now refuses links, special files, and any member that would land outside the
  destination, and extracts nothing if one is found. `extract()` returns whether it did.
- `trace_route` passes `--` before the destination in both servers on Linux and macOS, so a
  destination can never be read as an option by `traceroute` or `tracepath`, even if the
  leading-dash check is ever relaxed. `tracert` on Windows is unchanged.
- `export_results` defuses CSV formula injection (CWE-1236) in both servers: a string cell
  that starts with `=`, `+`, `-`, `@`, a tab or a carriage return is prefixed with an
  apostrophe, so an export opened in Excel or LibreOffice reads it as text instead of
  evaluating it as a formula. The payload is caller-supplied, and the two servers had
  agreed on the unsafe form, so `Tools/check-conformance.py` carries a 31st case whose
  rows are asserted against written-down text, not only compared server to server: it
  pins a formula-shaped key and the tab and carriage-return triggers as well as the
  `=`, `+`, `-` and `@` ones, so a guard dropped from both servers together still fails.
- `doh_test` refuses a target that is, or resolves to, a loopback, private or link-local
  address, and no longer follows a redirect: the 3xx comes back as the result with an
  empty body, its own payload left unread, so an allowed endpoint cannot point the server
  at `localhost`, a LAN service or a cloud metadata address (CWE-918). Both servers
  apply the same list of ranges, kept per address
  family so the IPv4-mapped and NAT64 ranges are checked only against IPv6 addresses. The
  address a request actually connects to is
  judged on the live socket, before the request or a TLS handshake is written: the
  transport resolves and connects as it always does — `socket.create_connection` walks
  every answer, and Node's `autoSelectFamily` tries them — so a dual-stack name whose
  first answer has no route still reaches the next, and a name that answers with a public
  address to the lookup made before the request and a private one when the transport looks
  it up again (DNS rebinding) is refused on the address it reached. A name whose every
  answer is blocked is refused before it connects, an IP literal is dialed as written and
  never sent to the resolver, and a name with no answer is a `domain does not resolve`
  tool result. A name that also has a public answer is dialed and may reach it; only the
  address that connects decides. That peer check replaces the pinned dial and its answer
  list, the fallback loop and the TLS-retry rule that went with them, and it leaves the
  second lookup bounded by the system resolver. Neither server consults an environment
  proxy, which would dial the target where this check cannot hold, and Node opens a fresh
  connection for each request, so a socket pooled for the origin cannot carry it to an
  address that call did not choose. The 5 second deadline covers the connection, the
  status line, the headers and the body: resolution has no timeout of its own and is the
  system resolver's to bound, so the deadline starts once the name is resolved. An
  endpoint that drips header or body bytes, or a connect that never answers, cannot hold
  the server open (CWE-400); a read with no socket to set a timeout on is waited for only
  as long as the deadline allows, and a body read that times out on an error status is a
  tool result rather than an exception out of the handler.
  A body nesting objects or arrays past 100 levels is not parsed by either server: it
  comes back as the same `raw` text, where Python's `json.loads` raised `RecursionError`,
  which the handler surfaced as a JSON-RPC error while Node parsed it into a nested value
  (CWE-248). The loopback fixtures name their one origin in `CNDT_DOH_TEST_ORIGIN`, so
  the test switch opens that origin only instead of turning the address check off for
  every target. `Tools/check-conformance.py` pins the refusal message, a second private
  target refused while the fixture origin is named, the 302 of a redirect that is not
  followed and returns the empty body the fixture's payload would have filled, a
  20,000-deep body answered as raw text with the session still answering the
  ping after it, a second session run without the switch, a stalled header phase answered
  with the shared timeout message inside the deadline, and a rebinding name whose
  connection-time lookup points at the fixture: refused as a JSON-RPC error, with the
  fixture recording no request, and the session still answering; a dual-stack name whose
  first answer cannot be dialed answered from the next one, and a literal-IP target dialed
  as itself while the stub offers a different answer for that same literal (none of the
  resolver's).
  `Tools/test_doh_peer_check.py` (which replaces `test_doh_pinned_address.py`) pins the
  peer check without a second process: a name with a public pre-flight answer and a
  loopback connection answer refused with nothing written to the fixture, a mixed answer
  dialed rather than refused up front, a name with nothing but blocked answers refused
  before connecting, the transport's own fallback reaching the fixture after the first
  answer is refused, an IP literal dialed as itself with no resolver call, a name with no
  answer returned as the shared result, a TLS handshake failure reported rather than
  retried, and a header phase and an error-status body cut at the same deadline.

## [1.0.1] - 2026-11-25

Patch release: the two servers now answer identically for the two remaining
differences that were bugs rather than design, and the version strings finally match
a released version. See [release/v1.0.1/release-notes.md](release/v1.0.1/release-notes.md).

### Added
- `Tools/check-links.py` plus a CI step that fails the build on broken relative
  links and unsupported schemes (such as `ca://`) in the documentation
- `Tools/check-conformance.py`, which sends the same requests to both servers and
  fails on any difference, plus a `--live-trace` mode the Windows CI job uses to run
  a real `trace_route` through the `tracert` path; its DoH cases are served by a
  loopback fixture at 64 KiB and 64 KiB + 1 byte, so the shared cap is asserted
  without contacting a DoH provider, and a CSV case covers CR, CRLF and quoting
- `Tools/check-version.py`, which fails when any hand-maintained version string, the
  changelog's newest release section and `release/v<version>/release-notes.md`
  disagree, so a bump cannot land in only some of them
- `Tools/check-archive.py`, the only place the archive's file list is written down:
it checks the contents, verifies `SHA256SUMS` and extracts, on either platform
- `--installers-root` / `-InstallersRoot` on the installer checks, so the packaged
copy of an extracted archive can be installed and handshaked; their session now also
asserts the protocol version, the five tool names and `ping`
- A CI packaging job, plus a Windows job that downloads the same archive the Linux
job built, so the Windows installers are exercised on every push against identical
bytes
- Windows CI job that parses `installers/*.ps1` and runs `Tools/check-installers.ps1`

### Changed
- Version strings now report `1.0.1` in both servers (`initialize`), both
  `package.json` files, `installers/cli.js`, `installers/install-mcp-server.py` and
  the client configs written by the shell and PowerShell installers, so an installed
  config and a running server agree with the release they came from
- `ci.yml` replaced the checkout-only workflow with syntax, smoke test, JSON,
  documentation-link and installer checks on Linux
- The release archive now ships `LICENSE` and `README.md` alongside `installers/`,
  `server/` and `docs/`
- `Tools/build-package.sh` builds the archive for both `release.yml` and CI, so the
  two cannot drift apart
- Documentation rewritten to match the shipped code: `README.md`,
  `docs/Architecture.md`, `docs/Modules.md`, `docs/Export.md`, `docs/Privacy.md`,
  `docs/AppMaker.md` (now a status page), `docs/TROUBLESHOOTING.md`,
  `docs/ROADMAP.md`, `ROADMAP.md`, `PERFORMANCE-GUIDE.md`, `SECURITY.md` and
  `CONTRIBUTING.md`

### Fixed
- `doh_test` applies the same 64 KiB response cap in both servers: a larger body now
  returns a normal result with `status: "error"`, the HTTP `statusCode` and
  `DoH response exceeded 64 KiB limit` instead of Python's `-32602` and Node reading
  the whole body; Node stops reading at the cap, so neither server buffers a larger
  response
- `export_results` CSV quotes a cell containing a carriage return in Node as well as
  Python, so both servers quote it the same way instead of Node writing a bare CR
  that split the row for any reader that treats CR as a line ending
- `trace_route` works on Windows: both servers run `tracert -d -h 15 -w 300` there
  instead of looking only for `traceroute`/`tracepath`, which Windows does not ship,
  so the tool no longer always returns `unavailable`; destinations starting with `-`
  are rejected in both servers
- Generated MCP configs now use the installed script's absolute path; clients no
  longer receive a relative `index.py` that resolves against their own working
  directory
- Unused `axios` dependency removed, so the unified installers write a
  `{"type": "module"}` manifest instead of running `npm install`
- `installers/package.json` no longer points `main`, `start` and `dev` at an
  `index.js` that does not exist; it points at `cli.js` and declares no
  dependencies (unused `express`, `dotenv` and `eslint` removed)
- CodeQL no longer analyses Swift, which the repository does not contain, so the
  analysis job runs on Linux only
- The bug report template asks for OS, runtime and MCP client instead of Windows and
  PowerShell only
- Deleted the shadowed lowercase `issue_template/bug_report.md` duplicate, which
  asked for a Swift version and a v1.1.0 release that never existed
- The release workflow uploaded from `dist/vvX.Y.Z` while the build wrote
  `dist/vX.Y.Z`; the upload paths now match the archive that is built
- `docs/PERFORMANCE-OPTIMIZATION.md` was a Swift/NSCache/Instruments guide; it now
  documents the servers' real timeouts, payload bounds and measurement method
- Broken relative links in `docs/README.md` and `release/v1.0.0/release-notes.md`,
  and leftover `ca://` links in `docs/Architecture.md` and `docs/ROADMAP.md`

### Removed
- `docs/Troubleshooting.md`, a mislabeled Swift performance guide whose name
  collided with `docs/TROUBLESHOOTING.md` on case-insensitive filesystems
- `server/mcp-server.json` and `server/mcp-client.json`, the static config templates
  that carried the relative path
- `installers/ish-gh-installer.sh`, an unrelated Alpine script that built the GitHub
  CLI from source and had no connection to this project
- `.devcontainer/`, a corrupted directory holding a stray feature file and no
  `devcontainer.json`
- `reference/`, five optimisation write-ups for the SwiftUI app that never existed
  (four Swift files and a `.cflog` logging design the servers do not use)
- `.setup-github-agent.ps1`, a scaffold that regenerated the Copilot instructions,
  issue templates, `CONTRIBUTING.md` and `ci.yml` with Windows-first content
- `Tools/icon-resizer.sh` (iOS/macOS icon sizes; the repository has no icons) and
  `Tools/cleanup-logs.sh` (a generic `*.log` vacuum; nothing here writes `*.log`)

---

## [1.0.0] - 2026-06-19

First version committed to this repository (v1.0.0 was never tagged).

### Added
- Node.js MCP stdio server (`server/index.js`), ES module, no runtime dependencies
- Python MCP stdio server (`server/index.py`), standard library only
- Five diagnostic tools on both servers: `dns_check`, `doh_test`, `trace_route`,
  `health_score`, `export_results`
- Installers for macOS/Linux (`install-mcp-server.sh`, `install-mcp-unified.sh`),
  Windows (`install-mcp-server.ps1`, `install-mcp-unified.ps1`), Python
  (`install-mcp-server.py`) and the `installers/cli.js` Node CLI
- Client configuration (`mcp-server.json`, `mcp-client.json`) written by the
  installers into user-scoped directories
- Protocol smoke test (`server/smoke_test.py`) and JSON validation utility
- Documentation set: architecture, tools, export, privacy, troubleshooting, security
  and release notes
