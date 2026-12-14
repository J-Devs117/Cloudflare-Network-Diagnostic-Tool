# Code-Scanning Alert Register

The repository's **Security → Code scanning** tab is the live list of alerts. This file
records what that list cannot show on its own: the commit or pull request that fixes each
alert, whether that fix has reached `main`, and how old the analysis behind the list is.

Readings here are dated. The alert data below was read on **2026-12-07**, with `main` at
`cd8c2a3` ("Say the recorded start ends a schedule's absence, not only its wait (#229)").
The fix states were re-read on **2026-12-08**, with `main` at `d15e635`: #215 and #220 are
both merged, so every fix below is on `main`. The alert list was read again on
**2026-12-08**, with `main` at `7a33d3b`, and four of the ten were dismissed there; `#5` and
`#12` followed the same day, once this register was on `main` at `8f29f4e`, and `#6`, `#9`,
`#10` and `#13` closed the set later that day with `main` at `ef936ab`. Every row is
dismissed; no `AI Scan` analysis has re-judged any of them.

## The reading

| Property | Value |
| --- | --- |
| Open alerts | none |
| Dismissed | 10 (`#4`–`#13`), 2026-12-08 |
| Tool | `AI Scan`, category `security-generic` |
| Analysed commit | `47b5f93` — "Harden release workflow and update actions", 2026-11-20 |
| Ref | `refs/heads/main` |
| `AI Scan` analyses of this repository, ever | **1** — `2223577728`, 10 results at `47b5f93` |
| Commits on `main` since that analysis | 420 (`47b5f93..cd8c2a3`) |
| CodeQL, for comparison | 493 `codeql.yml` runs; 0 open alerts, 3 fixed (`#1`–`#3`) |
| Created / last updated | 2026-11-22T08:29:02Z (both, on every alert) |
| Linked pull requests | none, on any of the ten |
| `fixed_at` | null, on every alert |

The tool behind these ten has analysed this repository exactly once. That analysis is
`2223577728`, created 2026-11-22T08:29:02Z against the 2026-11-20 tree, and it reported
the ten alerts below; no second analysis has followed it in the 420 commits `main` has
taken since. Every alert therefore still carries a `47b5f93` instance, including all ten,
whose fixes have since landed — the list is a reading of a tree from before those fixes,
kept current by nothing.

## Register

`Where scanned` is the location in the alert's own instance, at `47b5f93`; the fix column
gives the commit that changes it.

| Alert | Rule | Severity | Where scanned | Last scan | Fix | State |
| --- | --- | --- | --- | --- | --- | --- |
| `#4` | CWE-918 SSRF | high | `server/index.js:79` | 2026-11-22 | PR #220 — `d15e635` (blocked ranges, redirects refused) | **Dismissed** 2026-12-08, fix on `main` |
| `#5` | CWE-1236 CSV formula | medium | `server/index.js:125` | 2026-11-22 | PR #215 — `57594c0` (formula guard on keys and string cells) | **Dismissed** 2026-12-08, fix on `main` |
| `#6` | CWE-400 resource use | medium | `server/index.js:83` | 2026-11-22 | `a07c88c` (64 KiB cap while reading, both servers) | **Dismissed** 2026-12-08, fix on `main` |
| `#7` | CWE-400 resource use | medium | `server/index.py:77` | 2026-11-22 | PR #220 — `d15e635` (`read_with_deadline`) | **Dismissed** 2026-12-08, fix on `main` |
| `#8` | CWE-248 uncaught exception | medium | `server/index.py:83` | 2026-11-22 | PR #220 — `d15e635` (parse depth capped at 100) | **Dismissed** 2026-12-08, fix on `main` |
| `#9` | CWE-88 argument injection | low | `server/index.js:98` | 2026-11-22 | `75a17c1` (destination starting with `-` refused) | **Dismissed** 2026-12-08, fix on `main` |
| `#10` | CWE-88 argument injection | low | `server/index.py:96` | 2026-11-22 | `75a17c1` (destination starting with `-` refused) | **Dismissed** 2026-12-08, fix on `main` |
| `#11` | CWE-918 SSRF | medium | `server/index.py:77` | 2026-11-22 | PR #220 — `d15e635` (blocked ranges, redirects refused) | **Dismissed** 2026-12-08, fix on `main` |
| `#12` | CWE-1236 CSV formula | medium | `server/index.py:127` | 2026-11-22 | PR #215 — `57594c0` (formula guard on keys and string cells) | **Dismissed** 2026-12-08, fix on `main` |
| `#13` | CWE-248 uncaught exception | medium | `server/index.py:77` | 2026-11-22 | `261a4f3` (`HTTPException` caught around the DoH request) | **Dismissed** 2026-12-08, fix on `main` |

## Already fixed on `main`

Four alerts describe code that no longer exists on `main`. Each fix is present in the
current tree, at the line cited:

- **`#6`** — `a07c88c` (2026-11-25) moved both readers to a 64 KiB cap:
  `MAX_DOH_BYTES` at `server/index.js:17`, with the size check at line 383, and at
  `server/index.py:25`, with `bounded_read(response.read, MAX_DOH_BYTES + 1, deadline)` at
  line 350 and the cap check at line 729.
- **`#9`** — `75a17c1` (2026-11-25) refuses a destination whose trimmed form starts with
  `-`: `server/index.js:403`.
- **`#10`** — the same commit: `server/index.py:736`.
- **`#13`** — `261a4f3` (2026-12-02) added `http.client.HTTPException` to the handler's
  `except`: `server/index.py:714`.

`a07c88c` and `75a17c1` reached `main` in `d813620` ("Merge the documentation and
server-parity stack into main", 2026-12-02). `261a4f3` is on `main` too, its commit
dated 2026-12-02. None of the three has a pull request recorded against it, so the
register names the commit rather than a number.

**Why they stayed open:** a code-scanning alert closes when an analysis of `main` by the
same tool no longer finds it (or when it is dismissed). Nothing about a merge moves the
alert. The tool's only analysis is the 2026-11-20 tree, so these four kept a `47b5f93`
instance until they were dismissed on 2026-12-08, the same day as the six below. Their
comments name the commit each fix came from: `a07c88c` for `#6`, `75a17c1` for `#9` and
`#10`, and `261a4f3` for `#13`.

## Fixed by #215 and #220, merged on 2026-12-07 and 2026-12-08

Six alerts describe behaviour that was on `main` when this register was first written and
is not any more. Both pull requests are merged, and the fix each row names is the squash
commit GitHub put on `main`:

- **`#5`, `#12`** — PR
  [#215](https://github.com/hyrated117/Cloudflare-Network-Diagnostic-Tool/pull/215),
  merged as `57594c0` (2026-12-07): string cells and field names beginning with `=`, `+`,
  `-`, `@`, tab or carriage return are apostrophe-prefixed; numbers are untouched.
- **`#4`, `#11`** — PR
  [#220](https://github.com/hyrated117/Cloudflare-Network-Diagnostic-Tool/pull/220),
  merged as `d15e635` (2026-12-08): `doh_test` refuses a host that is, or resolves to, a
  loopback, private, link-local, CGNAT or NAT64 range, and no longer follows redirects.
- **`#7`** — the same commit: Python reads the body against one 5-second deadline instead
  of `urlopen`'s per-socket timeout.
- **`#8`** — the same commit: both servers measure bracket depth first and answer a body
  nested past 100 levels as `raw` text, where Python's `RecursionError` became an error
  response and Node parsed the body into a nested value.

The branch commits those pull requests were reviewed at (`0024ab1`, `f08817b`, `9d26bce`,
`51ee76b`) are not on `main`: both were squash-merged, so the squash commit is the fix the
rows name.

All six were dismissed on 2026-12-08 with reason `won't fix` and a comment naming the pull
request, the commit that carries the fix and the check pinning it on `main`. `#4`, `#7`,
`#8` and `#11` name PR #220 — the conformance run's blocked-target and redirect cases for
the two SSRF rows, `Tools/test_doh_deadline.py` for the deadline row, and the conformance
deep-body-then-ping case for the `RecursionError` row. `#5` and `#12` name PR #215 and
`check_csv_formula`, which asserts each guarded cell against a written-down answer rather
than only comparing the two servers. Those checks ran green at `7a33d3b` and again at
`8f29f4e`, where `Tools/run-tests.py` passed 31 of 31.

## Why no other scan can close these

Code scanning closes an alert per tool: it closes when a newer analysis by the tool that
raised it no longer reports the finding, and the rule set is part of that identity, so a
different tool's clean upload says nothing about an `ai-scan/*` alert.

- **CodeQL cannot close any of the ten.** `codeql.yml` is healthy — 493 runs, newest
  analyses 2026-12-07T04:09–04:10Z at `d26ef82`, `results_count: 0` for `actions` (17
  rules), `javascript-typescript` (87) and `python` (43) — and it holds no open alert of
  its own. Its three ever (`#1`–`#3`, `actions/missing-workflow-permissions`) closed as
  `fixed` on 2026-11-17 and 2026-12-02, which is the mechanism working when a tool does
  re-analyse; it does not reach `ai-scan/cwe-918`, `-1236`, `-400`, `-248` or `-88`.
- **A new `AI Scan` analysis is the only thing that re-judges a row.** All ten fixes are on
  `main` now and all ten rows are dismissed, so an analysis of the current tree has nothing
  left to close. Merging #215 and #220 changed nothing on the Security tab, because that
  upload is what closes an alert; dismissal is the other exit, and every row took it on
  2026-12-08.
- **The uploader may be dormant or may have been a single upload.** The API shows one
  analysis and no successor either way; which it is lives in the repository's Security
  settings, not in the alert data.
- **Deleting the analysis is not the exit.** It is marked deletable, and deleting it would
  remove all ten alerts at once — ten findings whose fixes are on `main` but which no
  analysis has re-judged, and the only record that they were raised.

## The alert's depth figure

`#8` says 2000 nested arrays trigger `RecursionError`. On CPython 3.12 they do not — the
parse succeeds, and the exception starts near 20000 (V8 parses 100000). The conformance
case uses **20000**, the depth where the two servers actually disagreed: Python raised out
of `json.loads` and the handler turned it into an error response, while Node parsed the
same body into a nested value. The 100-level cap makes both answer the same `raw` text
well below either figure.

## Keeping this current

1. After a merge that changes any of the code above, re-read **Security → Code scanning**.
   If the instances still name `47b5f93`, no new analysis has run and this register has
   not moved. `/repos/{owner}/{repo}/code-scanning/analyses?tool_name=AI Scan` settles it
   in one call: a second entry there is the event that flips rows.
2. Record the new reading date and the analysis commit at the top, then update `State`
   for each alert whose fix has landed, and any dismissal with its date, reason and
   comment. An alert GitHub now marks fixed can be deleted
   from the register's open list; a vanished instance with no fix means the finding moved
   and should be re-read, not dropped.
3. Treat the alert list and this file as a pair: the list carries the finding and its
   analysis commit, this file carries the fix and whether `main` has it. Neither is
   sufficient alone, which is why alert state is worth a dated reading rather than a
   merge-time assumption.

This register's counts are checked; its dates are not. `Tools/check-security-alerts.py` reads
the `Open alerts` and `Dismissed` rows and every alert row, asks the code-scanning API what
it holds for that tool in each state, and fails naming the alert or the row when the two
disagree — an open alert with no row here, a row for an alert the API does not hold, a
dismissal that has not landed, or a reading table it can no longer parse. A dismissal that
arrives after a reading therefore fails the next run instead of sitting here unnoticed.
`.github/workflows/security-scan.yml` runs that check on every push to `main`, weekly by
cron and on demand, with `security-events: read`. A pull request that changes this file,
the check or that workflow diffs itself against its base branch and runs it too,
report-only: each finding is a warning on the pull request and the run stays green, since
this file records what GitHub stores rather than what the commit under test changes, and
the run on the merge judges the reading for real. The checker that runs there is the base
branch's copy, not the branch's own: this job hands `security-events: read` to whatever it
executes, so running the pull request's version would let an edit to the check read every
alert record the repository holds instead of the ones this file lists. The path list is in
the job, not on the trigger, where it would also stop the workflow's dependency audit
running on a pull request that changes a lockfile, and the diff is taken with rename
detection off, so moving this file away from its path counts as a change to it rather than
as a comparison skipped. A pull request that changes none of the three writes a line to the
step summary saying the comparison was skipped, so a comparison nobody ran cannot be read
as one that found nothing. What the check cannot judge is a date or a fix — a row that
names the wrong day, or a pull request that never landed, is still read by nobody.
The repository's scheduled CodeQL workflow covers the `actions`, `javascript-typescript`
and `python` query packs on its own cadence, and those alerts are not the ones listed
here: CodeQL reports none open, and all ten come from the `AI Scan` tool, whose one
analysis of 2026-11-22 is the only one this repository has.
