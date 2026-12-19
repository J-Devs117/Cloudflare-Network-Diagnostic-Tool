# Contributing

Thank you for your interest in contributing.

## Getting started

1. Fork the repository and create a focused branch.
2. Make your changes and add tests where appropriate.
3. Run the checks below.
4. Open a pull request with a clear summary and testing details.

## Checks

CI runs these on Linux for every push and pull request:

```bash
node --check server/index.js                      # JavaScript syntax
node --check installers/cli.js
python3 -m compileall -q server installers Tools  # Python syntax
python3 server/smoke_test.py                      # JSON-RPC smoke test, no network
python3 Tools/validate-json.py .                  # JSON syntax
python3 Tools/run-tests.py                        # every check and self-test, by discovery
```

`Tools/run-tests.py` discovers every `Tools/test_*.py` and `Tools/check-*.py` from the
directory listing and runs each in its own process, so a check added tomorrow runs
without an edit to this file: the suite is not listed by hand here, in `README.md` or in
`ci.yml`. A file that needs the network or a built archive is
named in its `NOT_HERE` table with what it needs instead, and
`Tools/check-workflows.py` fails when that table goes stale or when a workflow step or a
document like this one runs a file the runner already runs with no argument of its own.

A push is the one step the suite never sees. `Tools/pre-push.py` reads the branch checked
out here before it leaves: whether the work on it is already in `origin/main`, how many
commits it has that `main` does not and how far behind it is, and whether `origin/<branch>`
still exists. That last question is the one that matters, because a branch GitHub deleted
on merge is recreated by an ordinary push with nothing but a `* [new branch]` line to show
it, and the change it duplicates is then on `main` with its pull request closed.

Whether the work is already in `main` is read three ways, because this repository
squash-merges. The branch's tip may be an ancestor of `main`. Or `git cherry` may mark
every commit on it `-`, which says `main` already carries that patch. Or — a pull request
of several commits merged as one squash commit — no commit's own patch is in `main`, and
`git patch-id` over the branch's whole change, from where it and `main` diverged, equals
the patch id of a commit on `main` since then that touched those files: the squash commit.
A branch carrying one change that never landed still reads as work to push, because no
read finds its change in `main`.

The read compares patches, and it reads history rather than the tree. A patch id ignores
whitespace, so a change that differs from a landed one only in spacing can read as landed.
A squash commit reverted afterwards is still the commit that carried the work, so the
branch still reads as landed while `main` no longer holds it. And a squash commit that also
changed a file the branch did not touch carries another patch id, so that merge still reads
as work to push.

It reads refs and writes none, and it takes the remote column from
the last fetch unless `--live` asks `origin` itself, so it runs with no network. Exit 1
means the push would duplicate work already on `main` or recreate a remote branch the merge
retired; 2 means nothing could be judged; a branch that is merely behind `main` is reported
on an `ok` line and does not fail the push. It is not
in the suite, since a workflow has no branch of its own to judge, which is why
`Tools/check-workflows.py` names it in `NOT_CHECKS`.

The release archive and the install from it are the exception, because each command
takes an argument the runner has no path for:

```bash
Tools/build-package.sh v0.0.0-ci                  # build the release archive
python3 Tools/check-archive.py dist/v0.0.0-ci/mcp-installer-pack.tar.gz --extract-to dist/pack
python3 Tools/check-installers.py --installers-root dist/pack
```

`Tools/check-installers.py` with no argument is the runner's job; with `--installers-root`
it installs from the extracted copy instead of from the tree.

CI runs that list twice: on the release environment (Node 20, Python 3.12) and on the
floor `README.md` promises (Node 18, Python 3.8). A tool that quietly needs a newer
runtime, a stdlib function that only exists from 3.9 or a runtime-specific output now
fails `Validate` instead of the user. Both legs pin PyYAML `6.0.3`, the newest release
that installs on 3.8 — `6.0.4` requires 3.10 — and install it from the two wheels
committed under `Tools/wheels`, one for `cp38` on `ubuntu-22.04` and one for `cp312` on
`ubuntu-latest`, with `--no-index`. `Validate` is required, so a command that consulted an
index would turn a registry outage into a blocked merge; `Tools/check-runtimes.py` fails
when the flag is dropped. `copilot-setup-steps.yml` mirrors that pin,
and so does every other file in the tree that states the pin — this file, `README.md`,
`.github/copilot-instructions.md` and the "needs PyYAML" message in each of the three
tools. `Tools/check-runtimes.py` finds them by scanning for PyYAML installs instead of
listing them, and reads each file once to decide a pin, an unpinned `pip install` and a
bare requirements-style line together, so those three cannot drift apart. It fails when
any file states another version, or names the parser with no pin at all, which resolves
to whatever is newest — so a bump cannot land in some files only and a doc written later
cannot escape the check. A file doing both gets both
messages, so fixing one does not just reveal the other. `CHANGELOG.md` is the one
exemption: it records what each release shipped with, so a command quoted in an old entry
must keep that version rather than follow the bump.

`check-dependabot.py` is the one check that needs a package, and `Tools/run-tests.py`
installs it when the interpreter it starts under has none: it builds `.venv` beside the
checkout from the wheels committed under `Tools/wheels` with `--no-index` — the pin
`pyyaml==6.0.3` and the flag `ci.yml` installs with — and runs the suite inside it, so the
list above is one command on a host with no package index. Those two wheels are the tags
of CI's legs — `cp38` and `cp312`, both manylinux x86_64 — so they are not every host a
contributor uses: one neither covers is told which tags `Tools/wheels` has and what to
install instead, rather than getting an environment that cannot work. Where PyYAML is
already installed the suite runs as it was started, and every other tool here is
stdlib-only. It checks the keys Dependabot needs and reports unrecognized ones as warnings
rather than failures (GitHub keeps adding keys), and it exists because GitHub reads
`dependabot.yml` only from the default branch and says nothing when the file is malformed,
so a typo would silently stop the action updates.

`Tools/run-tests.py` runs every `Tools/test_*.py` and `Tools/check-*.py` by discovery, so
`ci.yml` names the runner and not the suite; a file that cannot run there is named in its
`NOT_HERE` table with what it needs instead, and `Tools/check-workflows.py` fails on a stale
name, an entry without a reason, a step that names a file the runner already runs with no
argument of its own, or a document that tells a reader how to run the suite — `README.md`,
this file or `.github/copilot-instructions.md` — listing it by hand instead of pointing at
the runner, where a check added tomorrow would be the one missing. Each file it runs is one
folded `::group::` in the log, and a child that exits non-zero also emits an `::error`
annotation naming it and its exit status, so the failing file is visible where the step's red
X is rather than only inside the group.

`Tools/check-changelog-width.py` holds every line of `CHANGELOG.md` to 93 columns, with
`Tools/test_check_changelog_width.py` pinning the boundary, the fenced-block exemption it
makes and the shipped file itself. The limit is the changelog's own — its entries were
wrapped by hand to it — so the check only turns a rule kept by hand into one a run fails.

`Tools/check-doc-width.py` holds the rest of the prose to the same limit: the notes at the
root, `.github/` with its issue and pull-request templates, every file under `docs/`, each
release's notes under `release/` and the wheel note under `Tools/wheels/`, with
`Tools/test_check_doc_width.py` pinning the exemptions, the scope and every covered file.
What
cannot be wrapped is counted out — fenced code, a table row, a heading — and so is a run
longer than the limit, a link whose URL alone is past it, since no wrap brings that run
under the limit and the fix would be to move the link, not to break it. The exemption is
the run's and not the line's: the prose beside it is still measured and wrapped, so only
the line left holding the link is over. A table row is counted out of the failure and
printed as a note instead — how many rows are past the limit — since a row is its table's
format and a break inside one ends it. Both checks read
their rules from `Tools/prose_width.py`, so the number and the exemptions are written once.
Both take `--fix`, which writes the wrap instead of asking for it: each reported line is
split between two of its atoms, so every word, code span and link comes out as it went in,
and a line already inside the limit is never touched — a wrap only adds breaks, never a
join.

`Tools/check-python-width.py` counts the same limit in the tools' own prose: a line inside
a docstring, or a line that holds only a comment, in every `Tools/*.py` and `server/*.py`.
`Tools/test_check_python_width.py` pins that reading and the scope. A code line is not
counted however long it is, and neither is a trailing comment after code, since the count
is of sentences rather than of the shape of a line — so it moves by wrapping a sentence
and not by shortening a name. It is a census and not a gate: it prints every line past
the limit, how many each file holds and the total, and exits 0. The wrap is done: the last
two lines it reported, in `Tools/pin-runbook.py` and `Tools/test_check_workflows.py`, are
wrapped, so nothing in the tree is left past the limit. It stays a census rather than a
gate, so a new sentence that runs past the limit is reported, not failed.

One check has modes CI cannot run. `Tools/check-runbook-copies.py --live <file>
--revision <n>` holds the pinned revision and the recorded text to a read of the Freebuff
doc itself, which is the one comparison the tree cannot make: the record and the pin agree
with each other whatever the doc says, so a doc edited after it was recorded leaves every
check green. A read is the doc's text as the app serves it — the record's own provenance,
seals and all — plus the revision the app shows; with no app session there is nothing to
read, so `ci.yml` runs the check without the flags and a maintainer or an agent with the
doc open runs it with them. Its docstring says what a pass, a moved doc and an older read
each mean.

A text that agrees is not the whole doc. Every block the app shows carries an id and a
hash, and the doc's trailing seal lines record both; a block the app re-seals or renumbers
keeps every word, so a live read of the text still passes while the seals name blocks the
doc no longer has. `Tools/check-runbook-copies.py --outline <file>` takes the block list
the app serves beside the text — one `index kind hash: text` line per block, with the id a
block was given where it has one — and holds every seal to it: the id must still be a
block, carrying the hash the seal recorded. It reads no text, so it is run beside `--live`,
not instead of it.

That list is committed as well as read on demand: `docs/Workers-Builds.outline.txt` is the
outline the app served at the pinned revision, and `docs/Workers-Builds.state` pins its
digest in an `outline` line of its own, so the `Validate` job holds the seals to those
blocks on every run without a session to read the doc with. An outline that moved alone is
refused on the state's line, like a record that did. `--outline` is still the live read, for
a doc that has moved past the pin.

That read is asked for rather than remembered. `docs/Workers-Builds.state` also records the
date the pin was last held to one, and past 30 days the check posts a `::warning` on that
line and prints the reason, not a failure: an old pin is not evidence the record is wrong,
only that every green run since has said nothing about the doc, so the warning is what asks
for the live read. A live read that passes says to record today's date there; a date that
is not `YYYY-MM-DD`, or is after today, is refused, since it would never come due.

Recording that read is no longer a hand copy. `Tools/pin-runbook.py` takes the three
things a reader with the doc open has — the text as the app serves it, the block outline it
serves beside that text, and the revision it shows — and writes both copies, the outline and
the state from them:

```bash
python3 Tools/pin-runbook.py --live <doc-as-served.md> --outline <block-outline.txt> \
    --revision <n>
```

The record is written byte for byte, so it holds the app's own characters; the app's
`totalChars` is not their count, since it counts UTF-16 code units and a character past
`U+FFFF` takes two of them. The runbook is its body, with the app's blank line above the
seals and the seals themselves dropped. The digest is the record's own, the state pins the
outline's own beside it, and
`recorded` is the day of the read — today, unless `--recorded <day>` says otherwise. The
guard then runs on what was written, with the read and its revision, so a re-pin is one
command and its own check, and the outline it reads is the one the run `Validate` makes
reads. A read with no seal lines, a seal the outline does not carry, a revision older than
the pin, a `recorded` that is not a day or is after today, and a text with carriage returns
or no final newline are refused before anything is written, and so is a read that names one
of the tree's four files; a pin the guard refuses after the write is put back, so a refused
command leaves the
tree as it was. `--artifact <id>` names the doc where the state pins none.

A skip's reason is prose, so the rule holds it to the tree as well: every workflow the
reason names must exist and must run that file in a `run:` block, a reason that names no
workflow fails because a file some other step happens to mention backs no claim, and a
file no workflow can run would be named in the check's `NOT_IN_CI` with why, so an
exception stays one visible line instead of a reason nothing verifies. That table is
empty: the image check needs the network, and the `lint` job pulls that image anyway, so
it runs there.

The runner discovers by two filename families, so a script under any other name would be
run by nothing and reported by nothing. A further rule closes that: every `Tools/*.py`
must be in a family, named in `NOT_HERE` with the workflow that runs it, or named in
`NOT_CHECKS` with what it is instead — `stamp-version.py` writes a version bump and
belongs to the release procedure, `version_sites.py` is a module the version tools
import, and `validate-json.py` is a skip because `ci.yml` runs it with a path.

`Tools/check-workflows.py` uses the same pinned PyYAML and asserts 32 things that fail
silently on GitHub. A `branches:` filter on `pull_request` only matches a pull request whose
base is listed, so with `main` as the one long-lived branch it still skips a pull request
opened from a fork against its own branch; in `ci.yml`, `codeql.yml`, `dependency-review.yml`
or `security-scan.yml` that filter drops the review while the file still parses and GitHub
simply never creates the run. The `push` trigger is left alone because it scans a branch
once, when it lands. A job in any workflow with no `timeout-minutes` (or a value that is not
a positive whole number) fails the check, because it would inherit the six-hour default; a
job that calls a reusable workflow is skipped, since its timeout belongs to the callee. A
`uses:` that is not `owner/repo@<40-hex SHA>` or `docker://...@sha256:<64-hex digest>` fails
too, so a tag-pinned action cannot slip in; a local `./...` workflow is exempt because there
is nothing to pin. A `uses:` the repository's Actions allow-list would refuse fails beside
that: a `docker://` image, an action from an owner other than `actions`, `github` or the
repository's own owner, or a local path GitHub cannot execute — a step's must be a directory
under `.github/` holding `action.yml` or `action.yaml`, a job's an existing reusable workflow
under `.github/workflows/`, and the path is resolved first so `..` cannot climb out. GitHub
refuses the whole workflow at startup for any of those, so the run arrives with no job under
it — the one failure nothing inside a workflow can report, and how the `lint` job disappeared
when its container step was refused. Verification in the Marketplace cannot be read from a
reference, so a third-party action is refused rather than assumed; `ALLOWED_OWNERS` in the
check is where an exception goes, with its listing checked by hand. A `run:` block line that
ends in a continuation character followed by whitespace fails too — a backtick in pwsh, a
backslash in bash — because the shell ends the line there and runs the rest of the command as
its own statement, which only a runner would report, and only at run time; which character to
look for comes from the shell the block runs in. Only code counts, so quoted text, comments,
here-documents and here-strings are masked before a match is trusted. A bash `run:` block
that pipes one of the commands a step's failure depends on — `gh`, `git`, `curl`, `npm`,
`node`, `python`, `python3` or `pip`, or a script run by path — into any second command fails
too — `head` or `jq`, `wc`, or the `grep -q` an `if` branches on — because a pipeline reports
only its last command: the producer failing leaves the step green with an empty or filtered
result, which is how a closer passed over an issue it never closed. The block passes when it
turns pipefail on with a `set -o pipefail` (or `set -euo pipefail`) that runs before the
pipeline — one quoted into a here-document, or left below the pipeline, is not a setting that
pipeline can use — or by giving the step `shell: bash`, which GitHub runs as
`bash --noprofile --norc -eo pipefail {0}`. A shell string that only forwards its own
arguments does not count — `bash {0}`, or the unnamed default, which Linux runs as
`bash -e {0}` — because GitHub then decides the arguments and pipefail is not among them; the
default at least keeps `-e`, so pipefail alone is enough there, while a block under
`bash {0}` must ask for `errexit` too (`set -eo pipefail`), since with pipefail alone the
command after a failed pipeline still decides the step. `ci.yml`'s `concurrency.group` must
name `github.run_id`: a group shared by a ref keeps one pending run, and the next push or
dispatch replaces it, so a run waiting for a runner is cancelled unseen. In
`.github/workflows/copilot-setup-steps.yml` must keep its path, its `copilot-setup-steps` job
and at least one step that prepares the environment — an action other than a checkout, or a
`run:` that is not only `echo`, `true` or `exit 0`: Copilot coding agent reads that one job
name from that one file, so a deleted file, a renamed job, an empty step list, a lone `echo`
or nothing but `actions/checkout` is a repository GitHub accepts while the agent starts every
task in a bare runner. `.github/workflows/macos.yml` must keep both its `schedule` and
`workflow_dispatch` triggers and call `.github/workflows/core-checks.yml` with a macOS
runner: it is the only macOS run and it sits outside every push gate, so a dropped call or a
call moved onto another platform would leave every run green. It must also keep a `libressl`
job that runs `Tools/check-libressl-vector.py --openssl /usr/bin/openssl --expect-libressl`
on a macOS runner: deleted, moved off macOS, run without the flag, or left to read `openssl`
from a PATH where the image puts Homebrew's OpenSSL first, the daily run stays green while
the claim about the system binary goes unchecked. `ci.yml` and `release.yml` must not call
`macos.yml` or add a job on a macOS runner — directly, through a matrix value or through an
expression nothing there can resolve — nor wait on it with `on: workflow_run`, any of which
would put that capacity back in front of every push and tag.
`.github/workflows/core-checks.yml` must stay callable and keep all six commands — the syntax
checks, the smoke test, conformance, the differential test, the injection test and the
session-survival test — because both callers read that one copy.
`.github/workflows/pin-audit.yml` must keep a `schedule` whose cron fires every day (declared
for the cadence the file promises), its `workflow_dispatch` trigger, a positive
`timeout-minutes`, and a step that hands `Tools/check-pins.py` to a python interpreter with
`GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` — the path in an `echo` audits nothing, and a
literal or other expression authorises different lookups or none — and, guarded by
`if: failure()`, a step that runs both `gh issue create` and `gh issue comment`, so the first
failure is filed and later ones are comments rather than one issue per run; a step that
writes the issue without the failure guard would file it on a passing run, and
`gh issue close` alone is a closer, not a report — and a step guarded by `if: success()` that
runs `gh issue close`, so the issue filed for a fixed fault is closed instead of staying open
and reading as current, while a closer with no such guard would close the issue the failing
run just filed. Both steps read the title from one job-level `AUDIT_ISSUE` rather than
keeping a copy, because the title is all either one uses to find the issue: a second copy is
a second place to edit, and one character apart leaves the closer searching for an issue
nobody filed, so the rule requires the variable and requires both steps to read it. The
lookup also takes the author: one of the three logins the `github-actions` app renders as —
`github-actions[bot]`, `app/github-actions` and `github-actions` — which is the account both
steps write as, named one by one because that login renders more than one way and a
substring test would accept a participant's login that only holds the name. Anyone with
permission to file an issue can file one under the audit's title, and a lookup that read the
title alone would comment the report on that issue, or close it as if the audit had filed
it. Each of
those two steps must also set `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` itself — `gh` with no
token refuses the write, so an issue step without it reports nothing at all — which is why
the rule checks the token in both rather than only in the audit step. The scheduled
audits' two steps also read the issue number through `gh issue list | head -1`, and a
pipeline reports the status of its
last command, so both must run under `set -o pipefail`: without it a refused or failed
`gh issue list` looks like "no issue open" and the step exits 0 with the issue untouched,
leaving the closer green over an issue it never closed. Both also pass `gh issue list` a
`--limit`: it answers with the 30 newest issues unless it is told otherwise, and the audit
issue, open since the first failure, is the first to fall off that page, which reads the same
way — a second issue filed, or nothing closed. The rule pins that lookup whole, in
`ISSUE_LOOKUP` in `Tools/check-workflows.py`: every line of either step that names
`gh issue list` must be that exact `--limit 1000` command, so a comment cannot stand in for
it, a command wrapped over two lines is not it, and a second lookup beside it fails rather
than borrowing its arguments, and a line that drops the author is not it either.
`verify-release.yml`'s issue steps instead enumerate every issue in each state through
paginated REST API reads pinned as `RELEASE_ISSUE_LOOKUP`, `RELEASE_CLOSED_ISSUE_LOOKUP`,
`RELEASE_OPEN_NUMBERS` and `RELEASE_CLOSED_NUMBERS`; the jq filter drops pull requests,
keeps only the exact tag title and three app logins, and the paginated read has no
1,000-issue window. Its miss line is pinned as `RELEASE_ISSUE_MISS_LOGINS` and uses the
same paginated open-issue read, also dropping pull requests so a same-title pull request
is not named as an issue the author test dropped. A step that
files also prints, when its lookup keeps none, the login of the one open issue holding the
title it searched for, and says that the author test dropped it: that test is a guess about
how one login renders, and on 2026-12-14 the log named no form at all, so the next miss
names the form `gh` printed instead of costing another guess at it. It also prints a
sentence of its own when the listing fails, so a refused read is not read as an empty page.
The line is pinned whole as `ISSUE_MISS_LOGINS`, right after the lookup, so it reads the
number that lookup set, and the rule requires it there: a copy moved above the lookup tests
an empty `$number` and reports a title that was never searched for. Every step that files
an issue must carry it, not only the two steps of an audit's pair: main-health's deadline,
pull-request and dispatcher steps get the same line with the title variable they search,
and each is held to the line for the title it passes `--title`, so a step added later
cannot file under a new title without one. `verify-release.yml`'s report step is held to
it too, by `check_verify_report`. Every step that closes an issue also leaves it open when
a newer run has written on it: it reads the newest run id the issue's body and comments
name, since a run id only grows, and closes only when that run is not newer than itself, so
a pass that finishes after a newer revision reported a failure cannot take that report away.
Every scheduled audit's failure report ends with a line
`<!-- failure-report: <run url> attempt=<n> at=<epoch> -->`: pin, ruleset, key-drift,
verify-release and main-health write that marker, including main-health's fallback body,
its deadline and pull-request bodies, and the bodies `Tools/main-health-issue.sh` and
`Tools/dispatcher-issue.sh` compose. The read still accepts legacy markers without an
attempt or time. Every close comment ends with a line
`<!-- resolution: <run url> attempt=<n> at=<epoch> -->`; the read accepts the older
URL-only form too. The observation time is captured at the start of the audit step as
`OBSERVED_AT` and carried in the marker. The read keeps failure markers and resolution
markers apart and compares the `(at, run_id, attempt)` triple: when both markers carry a
time, the later time wins, with run id and attempt breaking a tie; when either lacks a
time, run id and attempt decide instead. A missing attempt counts as 1 and a missing time
as 0. A closer reopens only when the newest failure is newer than its own run and newer
than the newest resolution. A newer pass therefore supersedes an older failure, a later
attempt of the same run supersedes its earlier attempt, a rerun of an older run id with a
later observation can update the issue, and an ordinary passing comment changes nothing.
Reports from older workflow revisions carry no marker: the read also accepts a first line
that starts an audit report or `Verifying`, and the opening lines of key-drift and
verify-release failure comments. It
ignores indented diagnostics. `ISSUE_REPORT_MARKER`, `ISSUE_RESOLUTION_MARKER` and
`ISSUE_LEGACY_*` pin these reads. The `comments` lookup pages through every comment and
keeps only the three app logins, so a participant comment can neither keep nor reopen an
issue and a report past the first hundred comments is still read. `ISSUE_LAST_RUN`,
`ISSUE_RUN_ID`, `ISSUE_RUN_ATTEMPT`, `ISSUE_READ_RUNS`, `ISSUE_NEWER_FUNCTION` and
`ISSUE_NEWER_REPORT` pin the read, the id and attempt it compares against, the call that
runs the read, the shared comparison helper and the guard, and each comparison needs the
call after the lookup it reads: a closer that defines the reader and never calls it, or
calls it only for the first issue it looks up, compares a value it never read. The read
drops a value Bash cannot compare (`ISSUE_REPORTED_RANGE`), because a test that errors is
false and the guard would close on it. All five `SCHEDULED_AUDITS` entries declare them with
`newest`, so an audit added without them fails `Validate`. The rule holds every step whose
script can close an issue, `main-health-audit.yml`'s four included: its pass closer reads
`$body` and `$comments`, and the three steps that compose a body of their own read it
through `issue_body` and `issue_comments`, so the read never overwrites the body they file.
Pin, ruleset and verify-release audit reporters, and main-health's deadline and pull-request
steps, also compare observation times and attempts before run ids: the open body's newest
failure marker is read as `(body_at, body_run, body_attempt)` and checked against
`(observed_at, run_id, run_attempt)` through the same helper, and an untimed legacy body
falls back to its run id with attempt 1. A rerun of an older run id with a fresh
observation can therefore update the issue while an older observation cannot replace a
newer report. `ISSUE_OBSERVED_AT`, `ISSUE_RUN_MARKER`, `ISSUE_BODY_KEY`, `ISSUE_BODY_RUN`,
`ISSUE_BODY_AT` and `ISSUE_BODY_ATTEMPT` pin that metadata.
Each close in the five audits named in `REOPENING_AUDITS` is followed by the same read again
and a reopen when a newer failure supersedes the resolution: the read and the close are two
calls, and a report that lands between them would otherwise close with the issue and stay
unread. A pass that finds an open issue records its resolution independently of the
close: it posts `gh issue comment "$number" --body "$close_comment"` before
`gh issue close "$number"`, so the resolution is recorded even if another run closes the
issue first, and it keeps the pre-close guard and post-close reread. Key-drift also looks up
the matching closed issue when its open lookup finds none and records this pass's
resolution there, so a delayed failure cannot reopen it using an older resolution; the
other scheduled audits' open-only lookups record none when the issue is already closed.
The post-close read runs through `read_after_close`, which tries `read_runs` up to three
times and, if every try fails, checks that `gh issue reopen` succeeded before posting the
recovery comment; a failed reopen is logged and returns nonzero without a comment, and a
failed comment is logged and returns nonzero too. `read_runs` returns failure when the
body or comments request fails, so a failed read is not read as an empty history. Each
closer records that failure in `close_failed`, continues with every independent cleanup,
and exits nonzero after the last one through its final active block.
`ISSUE_CLOSE_FAILED_INIT`, `ISSUE_READ_AFTER_CLOSE_CALL`, `ISSUE_CLOSE_FAILED_TEST`,
`ISSUE_READ_AFTER_CLOSE` and `ISSUE_READ_AFTER_CLOSE_LINES` pin that init, call, final
test, retry helper and failure returns.
`Tools/check-workflows.py` also holds each scheduled audit's failure reporter to
reconciling after its body edit or marker comment: `reconcile_issue "$number"` reads the
issue state, and when a pass closed it, reads failure and resolution history in a
statement whose failure stops the step and reopens only when no newer resolution
supersedes every failure report. The initial reopen of a closed issue posts no
explanation while the issue stays open. In the two post-close recovery branches it calls
`gh issue reopen "$1"` first and posts the explanation in a separate
`gh issue comment "$1" --body ...`; a rejected comment after a successful reopen returns
nonzero while the issue stays open. After reopening it reads
that history again and closes the issue back when a newer pass recorded its resolution in
between; after that close it reads again and reopens when a newer failure appeared. The
branch where all three post-close rereads fail reopens, attempts the explanation comment,
and returns nonzero.
`verify-release.yml` records reports and resolutions without changing state, and its
per-tag serialized `reconcile` job owns the close and reopen. `ISSUE_RECONCILE_CALL` and
`ISSUE_RECONCILE_LINES` pin the scheduled audits' call and the helper.
Scheduled reporters and closers compare observation time, run id and attempt through
`is_newer`; GitHub keeps `github.run_id` unchanged on reruns, so the attempt and the
observation time order a rerun and a fresh read of an older run id correctly.
`verify-release.yml` uses its own release key with the same ordering. Only comments from
the three app logins count, pinned as `ISSUE_APP_COMMENT_FILTER`; `ISSUE_COMMENTS` and
`ISSUE_COMMENTS_KEPT` pin the paged, filtered comment read. The rule requires exactly one
`/comments` line in a closer, the pinned filtered line, so a second unfiltered read or a
commented-out filter cannot hide an unfiltered read beside it. Run ids and times past 18
digits are ignored, so an oversized number cannot become the newest report.
The reporter also names `GH_REPO: ${{ github.repository }}` in
its own env: a failed checkout leaves `gh` no `origin` to infer the repository from, and that
reporter is the step such a run reaches, so without it the body is written and nothing is
filed. That report step must survive a failure ahead of the audit too: a checkout or
setup-python failure leaves no `pin-audit.log`, and reading a missing file under
`set -o errexit` would kill the step before it filed anything. Nothing gates on that
workflow, so every one of them can go while the runs stay green, and without the token the
lookups fall back to the unauthenticated quota, where each pin fails with `HTTP 403` and
reads like a stale pin. `.github/workflows/pin-review.yml` must keep a `pull_request` trigger
with no `paths` filter — never `pull_request_target`, which would run a fork's tree with the
base repository's writable token — a job named exactly
`Audit the pins a pull request changes`, the check required on `main`, and no job-level `if:`
that could skip it. It also triggers on `push` to `main`, because a pin can land without a
pull request (an administrator or exempt push) and the daily run would not judge it until the
next morning; a push is not a status check on anything, so that trigger can carry the
`branches: [main]` filter the `pull_request` one cannot, and the gate step diffs the push's
own range. The filter lives in the job instead: one step reads the changed files with
`git diff`, the audit step is gated on that step's output, and the job reports either way. A
trigger-level `paths` filter is the one shape that must not come back, because GitHub then
creates no run at all for a pull request that changes something else and the required check
stays pending, blocking the merge. The job must also hand `Tools/check-pins.py` to an
interpreter with `GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}`, and the workflow keeps only
`contents: read`, so a pin changed in a pull request is judged at review instead of at the
next daily run. The remaining rules are pinned the same way by
`Tools/test_check_workflows.py`, both halves of every one — a filtered `pull_request`, a job
without a timeout, a tag-pinned `uses:` and a ref-keyed concurrency group each fail while an
unfiltered trigger, a positive timeout, a SHA- or digest-pinned `uses:` and a run-keyed group
pass, a renamed or emptied Copilot setup workflow — a missing file, a renamed job, an emptied
step list, a lone `echo`, a bare checkout — fails while the file, job and preparing step in
place pass, an emptied shared checks workflow, a dropped schedule or dispatch, a call on
another runner and a `macos.yml` left without the call fail while the call and its six checks
in place pass, a `uses:`, a macOS runner given only by a matrix or an unresolvable expression
and a `workflow_run` on the macOS workflow each fail in `ci.yml` or `release.yml` while a
Linux job stays quiet, and a here-document body and a trailing comment stay quiet while a
real continuation break in either shell still fails — and the `Validate` job runs it as
`Self-test the workflow checks`; it is stdlib-only, so it runs before PyYAML is installed.

`Tools/check-counts.py` measures every hand-typed count in the prose from the code that
defines it. A new prose count of the workflow rules needs its own entry in `CLAIMS`: today
that count is claimed in the changelog, in the `Tools/check-workflows.py` docstring and in
the sentence above that states it. Every occurrence a pattern matches is checked, so a
second sentence that repeats a number cannot hide behind a correct first one.

`Tools/check-pins.py` is the one audit that needs the network, so it is not a
`Validate` step: it asks the GitHub API whether every `owner/repo[/subpath]@SHA  # vX.Y.Z`
resolves to that commit — subpaths such as `github/codeql-action/init` are not part of
the repository name, and an annotated release tag has to be dereferenced before it can
be compared — and, for a `docker://image[:tag]@sha256:…` reference, asks Docker Hub
whether the registry serves that digest, which Dependabot cannot update for you.
`Tools/test_check_pins.py` pins those rules offline with fake registries and runs in
`Validate` as `Self-test the pin check`.
Both lookups are retried a bounded five times, with a doubling pause from five seconds,
when the failure is one another attempt can survive: a connection that does not open, a
timeout (including Python 3.8 `socket.timeout` during a read), or a status in
`RETRY_STATUSES` — 500, 502, 503 or 504, 408, 425, 429, or the bare 400 Docker Hub
answers instead of 429 while it sheds anonymous load, which is how Docker Hub once failed
a check on a sound tree. A 404, a body that does not parse and a digest that differs
are never retried, since a second attempt fails the same way and would only hide the
reason; a failed run files an issue, so a retry that was skipped there costs an issue
about nothing. The self-test pins both halves and proves the GitHub and Docker Hub calls go
through them. `Tools/test_retry_drift.py` holds the three copies of that retry to each
other — this audit, `Tools/check-ruleset.py` and `Tools/check-workflow-keys.py` — because
each file runs on its own and a shared module would tie one tool's landing to another's:
the bounds, every statement of `with_retries` and the body of `retrieve` must match, with
the pins copy's headers beside the body reduced to a common shape, so a fix that lands in
one copy alone fails instead of returning as the same flake in the copies that were not
edited. A 403 is not retried
either, because it is the whole answer — but it has
two meanings. GitHub answers an exhausted request quota with 403 as well (the
unauthenticated 60-an-hour limit, and a secondary limit), flagged by
`x-ratelimit-remaining: 0`, `retry-after`, or a body that says "rate limit". The audit
reads those first: a rate-limited lookup is reported as a rate limit that judged nothing,
with the reset time or the requested wait, rather than as `HTTP 403` beside a pin that is
fine.

`.github/workflows/pin-audit.yml` runs the audit itself, daily and on demand, with the
job's own `GITHUB_TOKEN` in the environment the script reads: a dozen lookups across
repositories outrun the unauthenticated quota, which fails every pin with `HTTP 403` — an
error that reads like a stale pin. A failed run also files an issue, or comments on the
open one it already filed, with the `FAIL` lines in the body: a scheduled failure is a red
row in a list nobody watches, and the issue is where it gets seen. Reading each action's
`action.yml` at its pin is what tells you a release still declares `node24`; the audit is
what tells you the tag still points at the commit the comment names.

`.github/workflows/key-drift-audit.yml` runs `Tools/check-workflow-keys.py` daily and on
demand, with the job's own `GITHUB_TOKEN`. The four key sets in `Tools/check-workflows.py`
are copied from GitHub's workflow schema by hand, so a key GitHub adds later is a valid
workflow the rule fails and a merge blocked by a rule that is out of date rather than by
anything wrong in the change. The script reads `actions/runner`'s own
`workflow-v1.0.json` at a pinned commit and compares the two, failing only one way: a key
the schema reads that the record or the rule does not accept. A key the rule accepts and
the schema does not list is printed as a note, since the rule is then lenient rather than
blocking. The reading lives in `docs/Workflow-Keys.state`, which `--record` writes, so the
offline self-test holds the rule to it in `Validate` as well. A schema that lacks any
definition this reads is refused before it is compared or recorded, so `--record` cannot
write a partial reading over that file. The schema read is retried a bounded five times,
with a doubling pause from five seconds, when the failure is one another attempt can
survive — a connection that does not open, a timeout (including Python 3.8
`socket.timeout` during a read), or a status in `RETRY_STATUSES` (500, 502, 503 or 504,
408, 425, 429 and the bare 400 GitHub answers while it sheds load) — because a failed
run files an issue, so a flaky response would open one about a schema that is sound. A
401, 403 or 404 is not retried: the refusal is the whole answer. Neither is a body that
does not parse, since a second read returns the same bytes.

`.github/workflows/ruleset-audit.yml` runs `Tools/check-ruleset.py` daily and on demand. The
ruleset is what makes a check block: it lives in GitHub, not in the tree, so a context
removed from it — or replaced by a name no workflow reports — leaves every check here green
and the merge button back. The script reads the checks `main` pins from
`Tools/check-workflows.py` — `REQUIRED_CONTEXTS`, the checks `ci.yml` reports, plus the pin
review `REVIEW_CHECK`, which only `pin-review.yml` reports — and compares them with the
ruleset the API returns, failing on a context the ruleset drops (it no longer blocks), a
context it carries that nothing pins (it can wait forever and block every merge), a required
context it does not pin to app `15368` (a run any app posts under that name would satisfy
it), a missing `required_status_checks` rule, a missing `pull_request` rule — which reopens
direct pushes, where a commit never becomes a pull request and the review and checks never
run — a ruleset whose `enforcement` is not `active`, one whose `target` is not `branch` (it
then enforces on tags while `main` is blocked by nothing, because `~ALL` still covers the
default branch), a `bypass_actors` entry (that actor merges past the checks), and a
`ref_name` condition that no longer covers the default branch or excludes it. The read is
retried a bounded five times, with a doubling pause from five seconds, when the failure is
one another attempt can survive — a connection that does not open, a timeout (including
Python 3.8 `socket.timeout` during a read), or a status in `RETRY_STATUSES` (500, 502, 503
or 504, 408, 425, 429 and the bare 400 GitHub answers while it sheds load) — because a
failed run files an issue, so a flaky response would open one about a ruleset that is
sound. A 401, 403, 404 and a body that does not parse are not retried: the refusal is the
whole answer, and the message would only be delayed. A 403 is read before it is blamed on
permissions, since GitHub answers an exhausted quota with 403 too:
`x-ratelimit-remaining: 0`, `retry-after`, or a body that says "rate limit" makes it a rate
limit that judged nothing, with the reset time, rather than a missing `RULESET_TOKEN`.
`Tools/test_check_ruleset.py` pins those both ways without the network. The read needs no
secret while this repository is public: the endpoint answers an unauthenticated request, and
`GITHUB_TOKEN` is passed only to lift the unauthenticated quota. A private repository would
need `Administration: read`, which a workflow cannot request — `administration` is not a
`permissions:` key — so it would have to come from a fine-grained token stored as
`RULESET_TOKEN`; the refused-read message says exactly that. A failed run files an issue the
way the pin audit does — one issue, opened by the first failure, commented on by each later
one and closed when the audit passes, with the `FAIL` lines in the body — so a drift is read
instead of sitting as a red scheduled row; that is why the workflow asks for `issues: write`,
and `Tools/check-workflows.py` holds its issue steps in place beside the pin audit's. Those
steps are also the half a passing run never reaches, and the fault they report is not
something to stage — un-requiring a check reopens merges to `main`, and a pin is only
reported when a tag moved or a lookup was refused — so all five audits declare
`simulate_failure` on `workflow_dispatch`, a boolean that defaults to false: a dispatch that
sets it writes one canned `FAIL: ` line to the log the reporter reads and fails the job, and
the reporter asks that input before it claims anything, so the drilled issue says on its
first line that nothing was checked instead of accusing a check, and a passing run closes it.
In `verify-release.yml`, a drill writes a distinct `<!-- failure-report-drill: ... -->`
marker, and its body and legacy drill lines are excluded from failure history, so a drill
cannot reopen or keep open a genuine tag alert.
Neither the stored ruleset, a pin, the tip of `main` nor a published release is read or
changed by the drill, and a scheduled run carries no inputs, so it cannot take that path;
`Tools/check-workflows.py` holds each drill to that input, to that log, to a `FAIL: ` line,
to never gating the audit step, to the reporter asking first and to the wording it orders
that against still being printed. The ruleset and main-health audits carry a second drill for
the branch the first one never reaches: a dispatch that sets `simulate_drift`, a boolean that
also defaults to false, writes a canned `FAIL: ` line shaped like a finding and fails, so the
wording the reporter prints for a real drift — or for a check that is red on the tip of
`main` — is exercised on real GitHub too. That wording still goes in the issue, but the
honest sentence comes first: the reporter adds it along with the claim without taking a
branch of its own, since a branch of its own would leave the real wording untested. The rule
holds the drift step to that input, its log and a `FAIL: ` line, the input to a boolean
defaulting to false, the audit step ungated on it, and the reporter to reading the input
after the claim — or after the entry's `anchor`, a phrase only the branch it reaches holds,
which main-health needs because its earlier branches open with the same sentence a finding
does — and to still printing that sentence. The ruleset audit carries two more, and they are
the last: `simulate_silence` and `simulate_traceback`, both booleans defaulting to false.
They reach the reporter's two remaining branches — a run that left no log at all, and one
whose output named no check — which no `FAIL: ` line can reach, since the first is a failure
ahead of the audit and the second an interpreter that died, and neither is something a
dispatch can stage otherwise. The silence step writes nothing the reporter reads; the
traceback step writes a traceback holding no `FAIL: ` line. Each branch prefixes the sentence
saying the failure was asked for to the wording it prints, and the rule holds that sentence
*inside* the branch it belongs to rather than anywhere in the reporter: one moved into the
claim branch would still file a drilled run's issue as a real fault, and a branch that
stopped printing it would file one with no note at all. The rule also holds the reporter to
writing the file its `gh issue create` and `gh issue comment` post with `--body-file`,
checked on its own rather than through those sentences: a branch can keep every word it
prints while the write it depends on moves to another name, and the issue that most needs
filing — the one for a run that left no log — would then be posted from a file that does not
exist, so nothing is filed at all. The write also has to come above the post that reads it,
not merely somewhere in the step: `gh` reads the file when the command runs, so a redirection
below `gh issue create` hands it a name that is not there yet, and that run files no issue
either.

The ruleset audit composes that issue body in `Tools/ruleset-audit-issue.sh` instead of in
the step, because a dispatch was the only way those four branches ran: the script takes the
log, the run URL and the four drill inputs, and `Tools/test_ruleset_audit_issue.py` writes a
log per shape and reads the body it would file, so `Tools/run-tests.py` exercises all four on
every run. The step hands the inputs through unchanged — `true` only on the run that asked
for that drill, empty on a schedule — so no branch is decided in the workflow, and
`Tools/check-workflows.py` holds the step to running the script and passing each input, then
holds the script to a branch per drill with that drill's sentence inside the guard that drill
sets, the claim wording still printed, and the self-test still launching the script. The step
also writes the body itself whenever the script composed none — a failed checkout, an
unreadable script, or one that exited nonzero — the failure it is there for, and without a
body of its own it would die before `gh` and file nothing. The script also caps what it
quotes: an issue body past 65,536 characters is refused with a 422 that leaves nothing filed,
so it keeps the first twenty lines of output, each cut to 500 characters, and says what it
left out rather than letting a short list read as the whole finding. The cap is
`Tools/cap-issue-body.sh`, which the pin and main-health reporters run too, and the rule
holds each of those to the guarded call — the script is read only when the tree has it, since
a failed checkout leaves neither it nor a log — so every audit cuts the same way and a later
edit cannot drop one.

Each claim the issue opens with names how the run that filed it was started — `scheduled`,
`push-triggered` or `dispatch-triggered`, from `github.event_name` — instead of calling
every run scheduled, which is what a merge and a hand dispatch used to be filed as: the
issue said a scheduled run had found something when the run that found it was the merge.
The word is derived once per reporter into `trigger` and every branch prints it; the
ruleset audit hands it to `Tools/ruleset-audit-issue.sh` as `--trigger`, and the script
refuses to compose without it rather than choosing a word of its own. And a passing
main-health run closes the issue with only what it judged: `Tools/check-main-health.py`
ends a green run with `state: complete` when every required context was judged and
`state: partial` when one was still queued or missing inside the grace window, so the
closer prints "every required check … passed" only in the first case and says nothing
concluded red, naming the grace window, in the second. A log the closer cannot read takes
the weaker sentence, since it has no evidence for the stronger. `Tools/check-workflows.py`
holds the trigger mapping, the claims and the closer's two sentences in place, and
`Tools/test_check_workflows.py` mutates the shipped workflows to prove a reverted claim, a
dropped mapping, a step that stops passing `--trigger` or a closer that stops reading the
state all fail it. The weaker sentence itself is reached by a third drill,
`simulate_partial`: a passing run with a required context still queued or missing inside
the grace window is a state a settled `main` cannot be made to produce, so its step runs
after the audit — before it, the real judgment overwrites the staged state — replaces
`main-health.log` with a canned `state: partial` and succeeds, because the closer only runs
on a pass. The closer prefixes the sentence saying nothing was judged before it quotes the
weaker one, and the rule holds the step to its log and that state, to failing no job and to
sitting after the audit, and the closer to that sentence inside the branch the input
selects. Its two dispatches — one filing the issue, one closing it — are run back-to-back,
because the push run a merge to `main` starts judges the tip for real and can close the
drilled issue within seconds.

A drill files under an issue of its own, not the one a finding is filed in: with one title
for both, a `simulate_failure` or `simulate_drift` dispatch on a red `main` replaced the
open finding's body with canned text and the `simulate_partial` pass closed it, ending a
fault nobody had fixed. So the job holds two titles, `AUDIT_ISSUE` and `AUDIT_DRILL_ISSUE`,
and each issue step chooses the second inside its drill input's branch, before the lookup
that names the issue — an unguarded choice would file every real failure as a drill. That
branch's header is pinned whole, each drill input tested for `'true'` and joined by `||`,
so a comparison flipped to `'false'`, one joined to an always-true test, or one reading
another audit's input fails the check instead of filing every real failure under the
drill's title. A passing run closes the drill's issue — the closer's staged-pass branch
closes only it, and a run that is not a drill closes one a failure drill left behind — so
one left behind does not outlive it. The drill body says a passing run closes it, not a run
without the input: the staged pass carries an input of its own and closes it too, and
`Tools/check-workflows.py` pins both sentences. The workflow header records what the cron
has produced, and `Tools/check-audit-runs.py` prints the current count.

The deadline step has two outcomes a settled `main` does not produce, so it carries a
drill of its own with an input for each: `simulate_escalation` stages one `escalate: ` line
so the step files its issue, and `simulate_cut_walk` stages one `walk: incomplete` line and
no escalation, whose silence must leave that issue open. Both run after the audit and
succeed, since the step runs only on a pass, and both file under `DEADLINE_DRILL_ISSUE`:
under the real title a drill's escalation would read as a check past its deadline that no
push can repair, and the cut walk beside it would leave that false finding open. The
closer exits with a notice on either input, so a staged log closes no issue, and the next
successful run that is not a drill closes the drill's issue. The two dispatches are run
back-to-back, and `Tools/check-workflows.py` holds both inputs, both staged lines, the
title choice and the cleanup in place.

The pin, ruleset and verify-release audits hold the same second title, for the same reason
in their own form: they comment a body onto the open issue rather than replacing it, and a
drill reaches that reporter. With one title, a `simulate_failure` dispatch — or, on the
ruleset audit, any of its four drills — while a finding was open added its canned reading to
the thread that finding is repaired from, and a drill that ran with nothing open filed the
finding's issue under drill text a later real failure then commented on. Each chooses
`AUDIT_DRILL_ISSUE` inside every drill input's branch, and each closer closes a drill's
issue a later pass finds, after it closes the real one. `Tools/check-workflows.py` asks for
both of every audit that declares the title, so a guard that covers three of the ruleset
audit's four drills fails the check. The branch header is pinned whole as well — every
drill input tested for `'true'` and joined by `||` — because a guard flipped to `'false'`,
joined to an always-true test or reading another audit's input still names its input and
still opens the branch. `Tools/test_check_workflows.py` flips, widens and renames that
comparison in each of the five audits, and main-health's staged-pass guard in its closer,
so each way fails.

`.github/workflows/verify-release-audit.yml` is the one that reads a release back.
`release.yml` dispatches the verifier and learns nothing from it, since
`gh workflow run` only asks GitHub for a run: a refused dispatch, a verifier that concluded
red, or a release published by hand leaves a live release whose bytes nobody checked, and
nothing else here reads a tag's runs, so the trace was a red row in the Actions tab on a
tag nobody opens again. `Tools/check-verify-release.py` lists the newest published
releases, skips drafts and judges prereleases — their assets are served to users too — and
fails a release with no `verify-release.yml` run created at or after its publish whose
top-level `display_title` is `Verify release <tag>` for that exact tag and whose two
verification jobs both concluded `success`, naming for each how many runs came after the
publish and what they concluded, so a red verifier reads differently from a missing one.
The `run-name` puts the tag in `display_title`, so a green run for another tag never
counts. For a run whose workflow did not conclude `success`, it reads the run's jobs
through the Actions API and accepts it only when both `verify` and `verify-windows` jobs
concluded `success`, because a later report or reconcile failure — such as a failed
issue-history read — can make the workflow unsuccessful after the bytes were checked. A
jobs read that fails for a newer candidate keeps a known successful workflow run, and
fails the audit closed only when no run proves verification; a read error on one release
keeps the other releases' verdicts. `Tools/check-workflows.py` pins the tag-bound top-level
`run-name` and the two job names. It
never compares the run's ref with the tag: the verifier is dispatched on the default
branch so a fixed one
applies to a release already published. A release published before this audit existed is
named as a failure too, because an exemption list is a hole nobody re-reads, and
`--max-releases` bounds the read to the ten newest, so a repository with a long tail does
not turn one run into dozens of requests.

No audit can report that it stopped happening: GitHub disables a `schedule` in a public
repository after sixty days without activity and drops scheduled runs whenever it skips their
slot, which here is most of them, and the Actions tab keeps the last green row either way. So
`Tools/check-audit-runs.py` asks the Actions API for each audit's newest *successful* run on
`main` — the one branch its push and `schedule` triggers fire on, so a success on another ref
proves that copy runs and not that the audit still runs — from inside `ci.yml`'s `validate`
job — a check required on `main`, so the next pull request reports it — and fails when that
run is older than a day and a half (`--max-age-hours`, exclusive: a run exactly that old
still passes), when the audit has never succeeded, or when no `*-audit.yml` is found to watch
at all. It also ages `codeql.yml`'s weekly `schedule` against the longest slot its own cron
allows plus a day — eight days for the shipped Friday cron, two if the file were edited to a
daily one — whatever its run concluded: that cron is not the workflow's only run — every push
and pull request scans — but it is the only one that re-reads unchanged code against CodeQL's
current queries, and a red weekly scan opens no issue. That watch reads a workflow's cron,
its bound and its start point from the file, so a removed `schedule` fails its judged run too
— one `ci.yml` run later, though, and not on the edit. So `Tools/check-workflows.py` is what
holds the schedule in place, on the pull request itself: it fails a `codeql.yml` whose
`schedule` was dropped or whose cron is due less often than weekly, because a dropped one
leaves no cron to age and a slower one would be due less often than its bound. Which
schedules it watches is read from the tree as well: every workflow carrying a `schedule:` is
judged, so `macos.yml`'s daily macOS checks and `security-scan.yml`'s weekly scan are watched
without being named in the tool, and a cron that lands on a new workflow is aged by its own
cron on the next run. Each of those schedules is also aged from a recorded start, and so is
the nightly: `NIGHTLY_SINCE` holds the moment `ci.yml`'s `schedule:` reached `main` beside
the daily cron that landed with it and the commit that set that cron, and each
`SCHEDULE_SINCE` entry holds the same three for its own file. The first slot of that cron is
read forward from the moment, and a schedule that has never produced a run fails `Validate`
once that slot and the bound have passed, instead of sitting in `waiting` for good. The
moment, the cron and the commit are one entry because the wait means something only while the
first two describe the same trigger: a cron edited without its moment re-recorded fails
`Validate` rather than being aged from a start that landed with a different one, and
`Tools/test_check_audit_runs.py` reads the commit's own committer date and the history that
set the cron, each record spelling that commit out in full rather than as a prefix another
object in the checkout can share, so a moment typed out by hand is a failure rather than a
quiet shift of the wait. An entry may instead leave the moment and the commit out —
`(None, cron, None)` — and then the wait is dated by the commit that carried the cron: the
newest commit whose parsed `schedule:` gained it, and that commit's own committer date, read
from the checkout's history. That is how a cron is moved. The commit that carried it is read
along the checked first-parent line: an ordinary merge that integrates a branch's move leaves
the credit with the branch commit, a merge that puts an older cron back — where no branch
commit set it — is itself where the cron came back, and a side-branch change undone before
integration never reached the line and is not an arrival at all. A pinned date alone could
not carry a move, because the commit that sets the new cron is the one a squash merge
creates: it does not exist while the change is written, and naming it afterwards is a second
change no pull request carries. Both spellings make the moment a claim rather than a note — a
pinned one is held to its commit's own committer date and to the history that set its cron, a
derived one has no date to type at all. A checkout whose history cannot answer has no date
for a derived entry rather than a guessed one: the other schedules fail with no start point,
and the nightly stays `waiting` with its line naming what could not be read, exactly as it
already did when `NIGHTLY_SINCE` carried no readable date. That is why `Validate` and
`dispatch-stale-audits.yml` both fetch the full history. A scheduled workflow with no record
there fails at once and names the constant to add it to, because an absence nothing can age
is a schedule nobody watches. A cron no bound can be read from — a day of the month or a
month in it — fails `Validate` rather than being aged against a number nobody derived. It is
a step of that job rather than a job of its own, because a new job would report a check
nothing requires on `main`. Its `actions: read` is declared in `ci.yml`'s top-level
`permissions` block, not on the job: `ci.yml` is callable, and for a callable workflow that
block is what it requests from its caller, so a scope added on a job alone makes GitHub
refuse the call, before any job exists, with
`requesting 'actions: read', but is only allowed 'actions: none'` — which is why
`release.yml`'s calling job grants it as well. The age is read from when the run concluded,
with the trigger time as the fallback, and the event is named in the line: a
`workflow_dispatch` proves the audit's code, token and issue path still work while a
`schedule` proves the cron still fires. A refused, unreachable or unreadable answer prints
`unknown` and passes, since a merge must not be blocked by an outage in the API that reports
on the audits when nothing in the change is wrong. `Tools/test_check_audit_runs.py` pins both
sides of the bound, the never-succeeded and unknown paths, and the watched list, which it
holds equal to the `SCHEDULED_AUDITS` entries above, so a new scheduled audit cannot land
unwatched. The stale line names the audit, its age and the event behind it, and then
`.github/workflows/dispatch-stale-audits.yml` — not "the workflow": the check that prints it
holds `actions: read` and cannot start a run, so the one thing the reader needs from a red
required check is the file that can, and `Tools/test_check_audit_runs.py` pins the name.

The cron was then put on trial directly, rather than inferred from the audits: a probe
workflow merged to `main` on 2026-12-04 at 03:51:30Z carried one trigger — `schedule` with
`*/5 * * * *` — one job with no action, no checkout and no token, and a step that prints the
clock and `$GITHUB_EVENT_NAME`. Seven slots came due (03:55 through 04:25Z) and the Actions
API returned no run for any of them, `total_count: 0` at 04:28:17Z, while the workflow read
`state: active`; it stayed on `main` until its own run had answered the question, and was
removed the same day, once that answer was recorded. Two things follow. The four audits'
crons are not misconfigured: a valid `cron` on the default branch, in a repository that is
neither a fork nor sixty days idle, is all a schedule needs, and there is nothing in those
files to repair. And putting the file on `main` — GitHub's own remedy for a schedule it has
stopped reading — did not revive the trigger within the afternoon it was measured over. What
the rest of the probe's day showed is that the dispatcher here is sparse rather than slow:
the runs arrive, but most slots produce none, so a cron that started is not a cron that keeps
to its schedule. The probe's first `schedule` run was created at 13:51:30Z, ten hours after
its file landed, and `main-health-audit.yml`'s quarter-hourly cron, which had produced
nothing since its file landed at 00:14:41Z, produced its first run at 13:28:05Z that same
afternoon — and then mostly nothing: read a day later, at 2026-12-05T00:20Z, that cron had
produced two `schedule` runs in all, at 13:28:05Z and 21:36:27Z on 2026-12-04, eight hours
and eight minutes apart, with thirty-one of the thirty-two quarter-hour slots between them
empty and every slot from 21:51Z to 00:06Z empty as well, while the workflow read
`state: active`. Every cron added to this repository has also been slow to start — the
probe's seven slots produced nothing while it sat on `main` — and its first run came ten to
thirty hours after the file landed (the probe 10 hours, main-health 13, the ruleset audit 23,
the pin audit 28, the macOS cron 28), which is what GitHub documents: a `schedule` is best
effort, the delay has no upper bound, and a dropped occurrence leaves no run behind to say it
happened. Each figure is the gap between the commit that added the workflow and the first
`schedule` run the Actions API returned for it; the ruleset audit's first slot at 06:27Z was
still empty when the trial was written up, and its run came at 15:05:49Z on 2026-12-04,
22h49m after its file landed, so its delay is read from the file rather than from the slot.
The newest audit is the one the rule has not reached yet: `verify-release-audit.yml` landed
at 15:27:19Z on 2026-12-04 and its first slot, 07:26Z the next morning, had not come round
when this was last read, on 2026-12-05, so it has no first-run figure to state and nothing
here says what it will do. `key-drift-audit.yml` is newer still, landing with this change,
so it has no first-run figure either: its first slot is the 05:19Z after its merge. So the
requirement stays as it is, each audit keeping a `schedule`
whose cron fires every day: a cron is free to declare and is the only route back to a daily
run if the dispatcher recovers, while deleting it would make the gap permanent and invisible
— the rule exists to stop that deletion, not to certify that GitHub creates the runs. What
carries the audits meanwhile is the push trigger below, and what notices if even that stops
is `Tools/check-audit-runs.py`. That watchdog's wait for a cron that has never fired now has
an end, which is what makes zero runs a judgment rather than a blank: the script records the
moment the schedule reached `main` (2026-12-04T10:02:30Z for `ci.yml`, after that day's 05:23
slot had already passed), reads the hour from the cron in the workflow, and fails once the
first slot and the bound have both gone by with no run at all — 2026-12-06T17:23Z for that
schedule. Its zero runs when this was last read, on 2026-12-05, were the cron not having come
round rather than a run GitHub dropped: the first slot after the schedule reached `main` is
2026-12-05T05:23Z. Until that hour has passed there is nothing to judge; past it, the bound
above is the judgment, and 2026-12-06T17:23Z is when it goes red if the cron has still
produced nothing.

That watchdog can only report, so the repair is a second mode of the same script and a
workflow of its own: `.github/workflows/dispatch-stale-audits.yml` runs
`Tools/check-audit-runs.py --dispatch-stale` and nothing but a hand dispatch triggers it.
Starting a run is `actions: write`, and `ci.yml`'s `validate` job runs for every pull
request — a fork's included — and for any branch anyone pushes, so it keeps the read scope
and the write stays on this dispatch; `Tools/check-workflows.py` holds it there, failing
when that workflow gains a trigger of its own, when it loses `actions: write` or adds
another write scope beside it, when its step stops passing `--dispatch-stale` or reading
the job's own `GITHUB_TOKEN`, when its `max_age_hours` input stops matching the default
`Tools/check-audit-runs.py` declares —
read from the script's `MAX_AGE_HOURS`, not copied into the rule — or stops reaching the
script as `--max-age-hours`, when its concurrency
group disappears, keys on `github.run_id` or cancels the press in flight, and when
`ci.yml`'s top-level `actions` scope is anything but `read` or another workflow runs the
flag at all. That step passes no `--ref`, so the branch the press judges
and the branch it starts a run on are both `main`. The script dispatches each audit the
watchdog would have failed — a stale one and one that has never succeeded — on `main`
(`--ref`) and prints what it started, naming the address of each run it created, but it
first asks whether the audit already has a run
queued or working on the ref it would start it on, and leaves that one alone, naming every
such run's address and the ref they are on, or saying one carries none, so the log says
which runs held it: no audit carries a `concurrency:` group, so a second run would conclude
as well and both would comment on the one issue that records how long a fault lasted. That
line carries the finding that made the audit stale as well — the age of its last success
with the moment it is measured from, and the bound it passed — and the summary leads with
the ref it judged, counting what the press left stale apart from the audits a run is
holding, so one a run already holds does not read as nothing stale, and every line the
press prints goes to the run's step summary as well — a hand dispatch's log is read by
whoever pressed it, while the summary on the run's own page is what a reader finds
afterwards, a press that refused to start anything included. The lookup carries that ref
because a run queued on another branch is not this ref's, and reading it as taken would
leave `main` stale with nothing dispatched and nothing on its way there. A dispatch GitHub
refuses fails the mode, since that leaves the audit stale; a lookup it cannot answer is
printed as `unknown` and passes with nothing dispatched, because an API outage is not a
stale audit and a guess could double a run.
`Tools/test_check_audit_runs.py` pins each of those, and the workflow's own shape is a case
in `Tools/test_check_workflows.py` against the file GitHub reads. The dispatch takes a
`max_age_hours` input, defaulting to the script's 36 hours, so a press that is not stale
today can still be judged: passing `0` makes every audit stale, and the run then reaches
the dedupe lookup and the dispatch POST that a fresh tree never gets to, which is how both
were first seen working on GitHub. The `0` is not free: it starts all five, and each
success is a fresh success to the watchdog, so a fault that appears inside the next 36
hours — the bound a default press and the required check share — is reported only once
the drill's own successes pass it. So the script refuses a press whose bound is below its
own while any audit is already past the default bound: that finding is on the record
already, and starting the audit would replace it with a fresh success for the next day and
a half. The refusal is in the press rather than in the watchdog because those runs cannot
be told apart afterwards — a drill's audit run and a repair's are the same
`workflow_dispatch` of the same workflow on the same ref by the same bot, and the inputs a
dispatch carries are not on the run it creates, so leaving the drill's rows out of the
last-success lookup would need a `run-name` in each of the five audits naming an input the
dispatcher passes, changing every run's name on GitHub to hide one press's rows. A drill
therefore runs on a tree the watchdog calls fresh, which is the only tree it is for. Two
presses take turns instead of overlapping: one
concurrency group is shared by every press, so a second one waits for the first and its
lookup then skips the runs the first started that are still queued or working; one that
concluded while it waited is dispatched again, as main-health was after finishing in nine
seconds during the drill, and `cancel-in-progress` is false so no press is stopped with
part of the five audits dispatched.

The press starts the other schedules too. `codeql.yml`'s weekly scan and every workflow the
tree schedules that is not an audit — `macos.yml` and `security-scan.yml` today — are judged
by the newest run their own `schedule` created against the bound that cron allows, the same
bound the watchdog ages them with, and one past it is started on the press's ref when the
file carries a `workflow_dispatch`. That trigger is read from the workflow's `on:` block, so
a workflow without one fails the press and says so instead of being attempted, and
`codeql.yml` gained one for this. What the press cannot do is make a cron fire: the run it
starts is a `workflow_dispatch`, the age that failed is read from `schedule` runs, so the
press prints the finding and the run's address and counts that workflow as started, not
fresh, and the line names the press while saying the cron's question is still open. `ci.yml`
is not in the set: the press does not judge the tip of `main`, and the nightly's line is that
watch's own failure.

All five audits also run on a push to `main`. A schedule GitHub does not create at its minute
is what turned that watchdog into a red required check for a fault only a hand dispatch could
clear. What their crons have produced is not written down here, because the number goes stale
the first time one fires — as it did on 2026-12-04: the header of `main-health-audit.yml`
records its own, and `Tools/check-audit-runs.py` prints on every `Validate` run how many of
each audit's runs were created by `schedule`, so the count is read from the API instead. The
merge is the run that keeps them fresh — the merge that added the trigger ran both audits on
its own push, and `main-health-audit.yml` has carried one since it landed — and
`Tools/check-workflows.py` holds it to staying and to reaching `main`, beside the cron it
already required. `Tools/check-audit-runs.py` holds the runtime to it as well: it reads the
tip of `main` and fails the required `Validate` job when one of the five has no run there,
which is what a merge whose message carries `[skip ci]` leaves behind, since GitHub creates
no run at all for that commit. A dispatch of the five audits at that tip closes it; the push
that landed the tip is not judged, since it is still creating the five runs the check looks
for, and neither is a tag build — `release.yml` calls `ci.yml`, a called workflow receives
its caller's event, so that arrives as a push on a tag ref and only the ref says the commit
being released is not `main`'s tip. The one audit the check does not fail is the one the tree
adds: `main` has no run of it to age and none at the tip, so the pull request adding an audit
would fail a required check it cannot pass. One contents lookup asks whether GitHub holds
the workflow file at the commit being judged, asked only for an audit with no success on
`main`, and a 404 makes it `waiting`: the merge that lands it creates its first run, and the
check judges it from then on. A workflow that has run on `main` before is judged even with
no file there, because GitHub dispatches it there whatever the default branch carries, and
a success history that cannot be read leaves a confirmed missing run `unknown` rather than
red. A failure is confirmed from a second read of `main`, so a
tip that advances mid-check cannot fail it, and a tip whose own merge is younger than five
minutes (`--grace-minutes`) is not judged at all: GitHub writes the audit runs just after the
push, so a `Validate` that reads the new tip in that gap would be racing the runs it looks
for, and the commit does not move — whatever run comes next against that commit, a pull
request, a dispatch or a push, judges it with them present. `Validate` itself carries a daily
schedule for exactly that, held there by `Tools/check-workflows.py`: a repository that sees
no activity still gets one run a day on `main`, against a tip hours old with the audit runs
long written, and its failure reaches a reader through the main-health audit, which files an
issue for a required check that concluded red on the tip; the bound is measured again if the
tip moves while a failure is being confirmed. The run repeats the whole `Validate` suite
rather than the one step, and the measured price is on record: on the CI run for `1c3e6be`
that is seven jobs, 133 job-seconds (about 2.2 job-minutes) and 42 seconds wall, of which the
watchdog step is 1 second on each of the two `Validate` legs — it judges the same tip twice
in one scheduled run — the Windows live trace 3 seconds and the release archive build under a
second. Actions minutes are free for a public repository, so that is runner time rather than
money, and it buys a single copy of the command in the tree and a nightly failure that
`main-health-audit.yml` turns into an issue. The alternatives were weighed and not taken: a
job-level `if:` that skips the rest on a schedule is refused by `Tools/check-workflows.py` on
a required job, because a required check that reports `skipped` passes, and a separate
workflow running only the watchdog would be a second copy of the command, with a failure that
only a red row in the Actions tab records unless it grows the audits' issue machinery. The
push filter is read the way GitHub reads it, with the last matching pattern deciding and `!`
excluding, so `["*", "!main"]` lets a merge through unrefreshed while
`["*", "!main", "main"]` does not; a `branches-ignore:` naming `main` and a push filtered to
tags alone refresh nothing either, since the second runs no branch push at all. A `paths:` or
`paths-ignore:` filter is refused too, since either can run nothing for a merge — `paths`
runs only when every changed file matches it, and `paths-ignore` skips a merge whose changes
are all ignored — and so is a `push:` that is neither a mapping nor null, which GitHub cannot
read as a trigger at all.

`.github/workflows/main-health-audit.yml` runs `Tools/check-main-health.py` on every push
to `main` and on demand, and its header records what its declared cron had produced when
that record was last read; `Tools/check-audit-runs.py` prints the current count on every
run.
The required checks block a pull request,
but nothing watched the branch they land on: `main` carried both `Validate` legs red at
`68811c5` and `Lint` red at `b01f932` on 2026-12-03 and no run said so. The audit reads
the tip of `main` and judges its check runs against the same list the ruleset audit
compares the ruleset with — `REQUIRED_CONTEXTS` plus `REVIEW_CHECK`, imported from
`Tools/check-ruleset.py` rather than copied, and with it the retry and the rate-limit test
— failing on `failure`, `cancelled`, `timed_out`, `action_required`, `startup_failure`,
`stale` and any completed conclusion it does not know as a pass (`success`, `neutral` and
`skipped` are passes, since GitHub counts `skipped` as a success for a required check).
Each context is judged only from a run the GitHub Actions app reported: a check run is
named by the app that posted it, and another app can post one under a required name, so a
newer run from elsewhere cannot turn a red green or a green red. A context whose only run
came from another app is missing, and the finding names that app, so a wrong slug reads as
the app it refused rather than as a check nobody reports. The read asks for every check
run rather than the latest of each name, because GitHub's `latest` keeps one run per name
and a stranger's newer run would push the app's own run out of the answer. A context with
no check run from GitHub Actions, or one still queued, is printed and counted, and fails
the run once the tip is older than thirty minutes: a push spends its first minutes there,
but a required context that nothing reports waits forever, which is the other half of a
broken merge gate — a job renamed out of the name the ruleset still requires leaves every
merge waiting for a status nothing sends, with no check ever concluding red to say so. The
age is measured from the commit date, since a context with no run that counts has no
timestamp of its own, and `--grace-minutes` moves the bound. It also reads the newest five
commits of `main` and names a non-required check that concluded red on every one of them
that ran it, with the app that reported it and how many of the window's commits it
covered: that is what the two `Workers Builds` runs from the Cloudflare app do on every
commit, and neither can block a merge (neither is a required context) nor be repaired by
any push. A check has to have concluded red on at least two of those commits to be called
a streak, and one that passed on any of them is not; a run still queued or in progress is
not counted either way, so one still queued on the newest commit keeps the streak the
commits behind it carry. That notice has a deadline of seven
days (`--deadline-days`), because a sentence printed on every run is one a reader learns to
skip: the audit dates the oldest commit that concluded the check red, walking back past the
window while each commit ran it red; a commit that concluded it green or did not report it
ends the walk, a commit whose run is still queued dates nothing and ends nothing, and the
date reached is a lower bound the report calls "at least". The walk follows the listing
onto its next page when the commits it was handed run out, and pays one check-run read per
commit walked, shared by every check that is red there, and one listing read per
`COMMIT_PAGE` commits; the listings carry each commit's
date, so dating a streak reads nothing new. A repository that lands a page of commits
inside the deadline would otherwise never date a streak past it: this one lands a hundred
commits in a day and a half, and a walk bounded by the first page dated a four-day streak
as a few hours old, so neither `Workers Builds` check could ever have escalated. It stops
at the first commit that concluded the check green or did not report it, or at
`WALK_LIMIT` commits, so a check
red since the repository began still costs a read per commit walked rather than per commit
that has ever landed, and it walks to that boundary rather than stopping once the date is
old enough to escalate: a commit's date is when it was written, not when it landed, and
this branch carries a commit dated 2026-11-28 that merged in December. Every page of that
listing asks for the tip the audit already judged rather than the branch name, so a push
between two pages cannot shift the boundary and hand the walk a commit it has already read,
and the walk stops at a wall-clock budget measured from the audit's start — seven of the
job's ten minutes — keeping the dates it reached rather than leaving the runner to cancel
the job before it prints the tip it judged. That budget keeps the worst case of one read
back, retries included, because the walk reads its clock before a read rather than during
one: the read it starts last can still time out and retry, and the room left for it is
what keeps that read inside the ten minutes too. A commit's check runs can take several
pages, and each page asks that clock before it is requested, so a slow page stops the walk
where it is rather than spending the job on the pages behind it. A walk that stops on that
budget has not dated a streak past the deadline it stopped short of, so it prints one
`walk: incomplete` line, and the workflow's last step leaves the deadline issue open on it
rather than reading a run that escalated nothing as a clear. Past the deadline it prints
one `escalate: ` line instead of the notice. The workflow's last step files one
issue for those lines, found by its title and closed by a run that prints none, so a run
either cron files one issue rather than one per run; a listing that carries no
date leaves the notice as it was, warns and prints the same `walk: incomplete` line, since
a streak with no date never reaches the deadline and a deadline is not worth failing a tip
over; so does a read that fails in the walk, which keeps the dates the walk reached rather
than failing the run and prints the same `walk: incomplete` line, so the deadline issue
stays open on it too. `Tools/check-workflows.py` holds that step to filing once rather
than per run, to closing the issue on a run that prints none, to leaving it open when the
walk stopped short, and to running only on a pass, so the escalation cannot quietly
go back to being a log line. Those notices are
printed and counted but do not fail the run, since a red audit would then never go green
over a condition no merge could fix, and they are appended to the step summary, the one
surface a green run shows on its own page. A run that fails writes that summary too: every
finding — a red required check, a context that did not report within the grace, a read
that never answered, a tip stamped in the future — is listed there with the run's counts,
since the page the issue links to
is where a reader arrives first. A run with nothing to notice writes nothing, and a
summary that cannot be written warns without failing the audit. The tip moves, and
both of those reds cleared within the hour, one by the next merge and one by a re-run, so
the run that matters is the one a merge starts rather than any interval: a tip that a merge
makes red is judged within seconds of that merge, while a tip that goes red without one — a
re-run that fails, a run cancelled after its merge — waits for the next push to `main`, with
no interval to bound it. The cron stays declared because a scheduled run judges the same
tip for the same API calls and would close that gap, not because a reader can count on
it today. The push trigger judges the tip
as soon as it lands, while its checks are still queued, and is also what gives a brand-new
audit a successful run on the merge that adds it: `Tools/check-audit-runs.py` fails a
watched audit that has never succeeded, and a schedule alone could not have one ready by
that merge, since its first run comes at its first honoured slot, not at the merge. It
keeps the same token, timeout, issue and `simulate_failure` drill as the pin and ruleset
audits, and the same push-to-`main` trigger, but every audit here replaces the body of its
issue instead of commenting on it: a comment per run would stack over a body that already
names the same failing checks, so the body always reads as the current state, leaving only
a passing run's close as a comment. The three that run daily used to keep their comments as
the record of how long a fault lasted, and that record is now the edit history of one body
plus the drill issues, because a second finding filed as a comment sat below a body that
named only the first. The pin, ruleset and verify-release reporters each read the quoted
lines in the open body and that body's newest failure marker. They rewrite the body only
when the findings differ and no newer marker is there. When the findings match, the run
records itself with a one-line
`<!-- failure-report: <run url> attempt=<n> at=<epoch> -->` comment instead of
rewriting the body, so an older run cannot replace newer findings while refreshing its
marker, and a legacy unmarked body gains a marker on its next failure. Main-health's
deadline and pull-request steps do the same for their bullet lists, and its main audit
issue edits on every failing run. `Tools/check-workflows.py` names the form in each audit's
`SCHEDULED_AUDITS` entry, holds each reporter to it and fails the other one. For an audit
whose entry sets `body_compare`, it holds the reporter to reading the open body and its
marker, to setting `run_id` before the freshness guard, and to putting both the body
rewrite and the marker comment inside the branch that admits an older body, so none
drifts into the other's way of writing without a test saying so.
`Tools/test_check_main_health.py` pins the audit itself offline.

`.github/workflows/pin-review.yml` runs the same audit on a pull request that changes a
workflow, with its own read-only token, so a pin is judged before the review finishes
rather than at the next scheduled run. Its job is named `Audit the pins a pull request
changes`, and that name is a required status check on `main`, so the workflow runs on
every pull request and the changed-file filter sits in the job: a trigger-level `paths`
filter makes GitHub create no run at all for a pull request that changes anything else,
which would leave the required check pending and the pull request unmergeable. It must
not use `pull_request_target`, which would run a fork's tree with the base repository's
writable token.

`ci.yml`'s checks are required on `main` as well: `Validate (Node 20, Python 3.12)`,
`Validate (Node 18, Python 3.8)`, `Core checks (Node 20, Python 3.12) / Core checks
(ubuntu-latest)`, `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)`,
`Validate release package`, `Validate Windows installers` and `Lint workflows and shell`.
Every job in that workflow reports on every pull request — its `pull_request` trigger
carries no `paths`, `branches` or `types` filter, no required job has an `if:`, and the
matrix legs are the only thing that names the matrix ones — so requiring them leaves no
check pending that nothing creates. `windows` needs `package`, so a failing `package`
reports it `skipped`, which GitHub counts as success; that is not a way around the check,
because `package` is required too and `skipped` only arrives beside a red required check.
The two `Core checks` names are the fragile ones: GitHub appends the called job's name to
the caller's, so each is half `ci.yml` and half `core-checks.yml`, and a rename in either
file reports a check nothing requires. They are therefore written down once, in
`REQUIRED_CONTEXTS`, and the rule recomputes all seven from the jobs, the matrix legs and
the shared job's name: a leg renamed, dropped or added, a required job renamed or removed,
a job-level `if:` that would report `skipped` instead of checking anything, and a filter on
the trigger each fail, while the shipped shape passes.
Requiring a name by hand is how a repository ends up with a check no run ever creates,
pending on every pull request with no merge button that goes around it.
A required name can also go unanswered on one commit: a push whose event GitHub never
delivers starts no run at all, and the contexts it should have reported stay pending on
that commit for good. A dispatch does not repair it. `workflow_dispatch` starts a run on
the same commit, but its check runs are not the pull request's checks, so a required check
on that pull request is still waiting. Only a new commit repairs it, because the commit is
a fresh push and the same unfiltered workflows answer it.

`lint` closes the other half of that gap without a container: it downloads `actionlint`
from its release and checks the tarball against the sha256 written beside its version in
`ci.yml`, so the bytes that lint the workflows are pinned twice over — by the version in
the URL and by the digest of the asset it fetches. Nothing else has to reproduce the
step, since the step itself verifies what it runs.

`Tools/test_windows_trace_route.py` covers the one branch that otherwise runs only on
Windows: it forces `trace_route` down the `tracert` path in both servers and puts a fake
`tracert` on `PATH`, so the exact flags (`-d -h 15 -w 300`), a successful trace, a failed
one and a missing binary are all asserted offline in `Validate`. The same test pins the
two things only the Windows job used to catch: the `NODE_OPTIONS` quoting each harness
hands node, checked against a Windows-shaped path, and the `PATH` lookup `trace_route`
does before spawning, so a binary outside `PATH` or one it cannot execute is
`unavailable` rather than a trace or an error.

`Tools/test_parity.py` pushes the Python/Node comparison past the fixed conformance cases: a
seeded random corpus (plus a fixed edge list) of odd argument types, missing and extra keys,
nulls, malformed lines, credentials and non-HTTP schemes in a DoH URL, a NUL byte in a
destination and non-ASCII export payloads goes to both servers, and every response must
match. Timestamps are compared by shape (`YYYY-MM-DDTHH:MM:SS.mmmZ`) rather than ignored: the
two servers cannot share an instant, but they must share the format. The `doh_test` echo is
compared with the URL that was sent — one case addresses the fixture without a path, where a
normalising echo cannot match — and every `dns_check` address list is compared with a sorted,
de-duplicated copy of itself. The paths that normally need a network are compared too: name
resolution is stubbed in both runtimes from one table (A, AAAA, both, neither, and Unicode
names) and DoH is served by a loopback fixture (200, 404, 503, a redirect, empty, non-JSON,
over the 64 KiB cap), with each outcome asserted rather than merely diffed. The Unicode cases
cover what the standard library lets the servers share — case and NFC normalisation land on
one punycode name, and a malformed label is refused by both — and the two characters the
standards cannot agree on: `faß.test` and `ς.test` encode differently under Python's IDNA2003
and Node's UTS#46, so `IDN_DIVERGENT` pins each server's exact answer, keeps them out of the
strict diff, and fails if they ever stop differing. Two structurally invalid ASCII names
(`a..b`, an over-long label) are compared too: the resolver is asked and rejects them, and
both servers must report the same `domain is not a valid hostname` result instead of
CPython's `UnicodeError` or c-ares's `EBADNAME`. It is deterministic and offline —
`trace_route` runs a shim traceroute that succeeds for one destination and exits 1 for
another, and `health_score` is never generated — and `Validate` runs it as
`Diff the servers on randomized requests`.

`Tools/test_injection.py` covers the input side: a fake `traceroute` first on `PATH`
records its argv and resolver stubs record names, then flag-shaped and shell-shaped
destinations and domains are sent. Each value must be refused or arrive as one literal
argument, no payload may add an argument, and a marker file every payload aims a `touch`
at must never appear. `Validate` runs it as `Test hostile destinations and domains`.

`Tools/test_session_survival.py` covers what one bad request may cost: nothing. It drives
both servers through the DoH URLs `http.client` rejects or cannot encode, a NUL byte and a
control character in a domain, a lone surrogate destination, wrong-typed arguments and a
deeply nested line, then requires `ping`, `tools/list` and a real `export_results` call to be
answered, the process to exit 0 at EOF and stderr to stay empty. A `traceroute` shim first on
`PATH` reaches `trace_route`'s spawn path without a live trace, the calls that reach a
handler must answer a tool result rather than a protocol error — that is how the Node
`dns_check` NUL-byte leak and the Python `trace_route` argv leak were found — and the status
each server reports for every failed call is compared between the two. It also injects a
handler that raises `RuntimeError`/`Error` in each runtime and requires `-32602` for that
call and a result for the next one, which is the dispatcher catch-all the Python server was
missing when `doh_test` raised `InvalidURL` past both its handler and `process_message`.
`Validate` runs it as `Test session survival after a failed tool call`.

`Tools/test_check_version.py` and `Tools/test_stamp_version.py` pin the version
tooling the same way, and the `Validate` job runs them as `Self-test the version
checks`. Both work on a temporary copy of the tree, so they never touch the checkout:
the checker must fail on a drifted site, on two sites that disagree, on a `VERSION`
that is missing or not MAJOR.MINOR.PATCH, on a newest changelog section that names
another version, and on release notes that are missing or do not name the version;
the stamper must write nothing for a bad `VERSION` or a site with the wrong number of
literals, then rewrite all twelve files for a real bump and read back consistent.

The last three build the release tarball with `Tools/build-package.sh` — the same
script `release.yml` uses — check its contents, then install from the extracted copy
and handshake with the packaged server, so packaging breakage fails on a push rather
than at tag time.

A second job on Windows parses `installers/*.ps1` and runs
`Tools/check-installers.ps1`. It also runs a real `trace_route` through `tracert`
(`Tools/check-conformance.py --live-trace 127.0.0.1`), so the Windows tracer path is
exercised instead of only handshaked. The same job runs
`node installers/cli.js install` and then `node installers/cli.js status`, and then
`python installers/install-mcp-server.py install` and its `status`, which is the only
place either `%APPDATA%` folder is read from a real `APPDATA` rather than a faked
platform, and checks after each pass that the files landed there. It reads
`$LASTEXITCODE` after each of those four commands, because a later success replaces
it, and then downloads
the archive the Linux packaging job uploaded — the same bytes, not a second build —
checks its SHA-256,
extracts it and runs the packaged PowerShell installers against it:

```powershell
python Tools/check-archive.py dist/v0.0.0-ci/mcp-installer-pack.tar.gz --extract-to dist/pack --expect-checksum
./Tools/check-installers.ps1 -InstallersRoot dist/pack
```

`.github/workflows/macos.yml` runs on `macos-15` the checks that need no Linux tooling — the
syntax checks, the Python smoke test, conformance, the differential test, the injection test
and the session-survival test — so the macOS support the README and installers promise is
exercised instead of assumed. Those six are not written there: they live in
`.github/workflows/core-checks.yml`, which `ci.yml` calls from a `core-checks` job once per
matrix leg and `macos.yml` calls once on macOS, with the runner and runtime pair passed in,
so neither caller keeps a copy that can drift. A `trace` job in the same workflow runs a real
`trace_route` through the `traceroute` macOS ships
(`Tools/check-conformance.py --live-trace 127.0.0.1`), so the BSD binary itself is exercised
rather than only the stub every other runner puts ahead of it.

It is a scheduled workflow rather than a job in `ci.yml` because macOS runners are the
ones GitHub runs short of: the job has sat queued with no runner assigned while every
other leg finished, and a job inside `ci.yml` keeps that whole run from concluding. That
is not only a delay, because `release.yml` gates publishing on that run, so a macOS
runner GitHub never places can hold a tag's release open. `continue-on-error` does not
fix it: it softens a conclusion, and a job that never starts never reaches one. Keeping
macOS out of the gate is the policy that cannot hold a release open; the cost is that a
macOS-only regression waits for the next daily run instead of failing a pull request,
while Linux and Windows still block every change. The schedule runs the default branch
and GitHub disables it after 60 days without repository activity; running the workflow
once from the Actions tab (`workflow_dispatch`) turns it back on.

Every job in that workflow is pinned to `macos-15` for now. `macos-latest` is not broken
— earlier the same day it was placed, on `macos-26-arm64` and macOS 26.7.2 — but the
three dispatches between 15:07 and 15:47 UTC were created with no runner assigned,
queued out the full fifteen minutes and were cancelled, while a `macos-15` run was given
runners for all three jobs after five to ten minutes in the queue. The pin holds the
major version rather than freezing the image: updates within 15.x still reach the jobs,
and macOS 15.8.2 arm64 is what the dispatched run measured. It comes off when
`macos-latest` is placed again; `.github/workflows/macos.yml` names the labels to change.

`release.yml` calls this workflow as its `checks` job and gates the publishing job on
it, so a tag whose commit fails any of the above cannot release anything. macOS is not
part of that gate by design.

A concurrency group must never become a way to cancel a run. GitHub keeps one working
and one pending run per group and replaces the pending one when another arrives, even
with `cancel-in-progress` false, so a shared group cancels whatever is waiting. All three
workflows that can be triggered twice for one commit or tag — `ci.yml`, `release.yml`
and `verify-release.yml` — key their group on `github.run_id`, which makes it unique per
run: nothing can join it, so no run is replaced — a redundant push or dispatch, a tag's
`workflow_call` run, a repeated publish for one tag, a second verification of it and a
superseded pull request run each run in full rather than taking another's place.
`Tools/check-workflows.py` fails any of the three if its group stops naming
`github.run_id`. `.github/workflows/dispatch-stale-audits.yml` is the deliberate
exception: its group is shared by every press, because two presses have to take turns for
the second one's dedupe lookup to see the runs the first started while they are still
queued or working — one that concluded in the meantime is started again, so the group
narrows the overlap rather than removing it. A press that arrives
while another waits replaces the waiting one, and that costs only a press that would have
dispatched nothing the running one is not already dispatching.

`release.yml`'s publish step decides what to do with a tag from the releases list rather than
from one by-tag call: `/releases/tags/{tag}` is documented to return published releases only,
and the draft `gh release view` can additionally reach comes from a second lookup inside the
CLI, so a draft left by a run that stopped between the create and its upload could read as
absent and the create that followed was refused because the tag already had a release. The
list holds drafts for a token that can write, a lookup that fails now fails the step instead
of reading as "nothing there", and a published release is left published rather than being
asked to publish again. A draft is published only after its assets are read back: the flip to
`--draft=false` is one-way and the release page is what users and `verify-release.yml` read,
so the step lists the draft's own assets from the same list and fails, leaving the draft a
draft, unless both `mcp-installer-pack.tar.gz` and `SHA256SUMS` are named there. The upload's
exit status is not the proof: a draft left by a run that stopped between its create and its
uploads holds only the files that arrived, and publishing that would put the pack up with no
checksum beside it. The readback is scoped to the draft, so a published release is never
asked for its assets. `Tools/test_release_publish.py` runs the step's own `run:` block,
extracted from the workflow rather than copied, against a fake `gh` on `PATH`: no release
creates one, a published release is edited and re-uploaded, a draft is edited, uploaded, read
back for both assets and published last, and each break fails — a lookup error reaching the
create, a failed upload or a missing asset reaching the publish, a failed asset lookup
publishing anyway, and the step asking `gh release view` again.

`verify-release.yml` covers what the publishing job cannot: it runs on
`release: published` (or when dispatched for an existing tag), downloads
`mcp-installer-pack.tar.gz` and `SHA256SUMS` from the release, and runs
`Tools/check-release-assets.sh` on them — checksum, required files, a version matching
the tag, extraction and the installer handshake. A second job on a Windows runner
downloads the same two assets, checks the archive with `check-archive.py` and hands the
extracted pack to `Tools/check-installers.ps1`, so the PowerShell installers a Windows
user runs are handshaked against published bytes too. The publishing job proves the
local archive before upload; this proves the bytes GitHub serves, so a truncated,
replaced or wrongly versioned upload fails a check instead of a user. It checks out the
default branch, so a fixed verifier can be dispatched against an already published
release.

That dispatch is not only for a fix. `release.yml` publishes with the run's
`GITHUB_TOKEN`, and an event created with that token starts no workflow, so the
`release: published` trigger does not fire for the release this repository's own
tag day creates: v1.0.1 published with no verification run behind it, and the one
dispatched with `tag: v1.0.1` was what checked the bytes GitHub served. The
publishing job now asks for it itself, in a step after the publish, which names the
default branch so the verifier is the current one rather than the copy the tag was
cut with, and the job holds `actions: write` because `gh workflow run` is refused
without it. `Tools/check-workflows.py` fails a `release.yml` that drops the step,
the tag, the default-branch ref, the order after the publish or the permission, and
`Tools/test_check_workflows.py` pins each half.

A verification that concludes red is reported too, because a tag's runs are on no check
the repository reads: `main-health-audit.yml` judges the tip of `main`, and `release.yml`'s
dispatch stopped at `gh workflow run`. `verify-release.yml`'s `report` job waits on both
verification jobs with `if: always()`, and files one issue from the step guarded on their
conclusions: the tag, both assets with their sizes, the digest the served archive hashes to
against the one `SHA256SUMS` records — so a truncated, replaced or wrongly versioned upload
reads where the bytes diverged without opening the log — and which of the two jobs was red.
That guard reads `needs.verify.result == 'failure'` rather than `failure()`, which reports
the report job's own status and is green under `always()`: the first drill against a
published tag found the filing step skipped on the run it exists for, with the closer
running instead. The body quotes the download's error through `Tools/cap-issue-body.sh`,
since a `gh` error is the one input nobody here bounds. A later verification of the same
tag records a resolution from the step guarded on both jobs having concluded `success`,
so the report is not left open over a release that is fine again. Neither report step
changes issue state: the failure reporter records its report as a comment or a new issue,
and the passing step records a tag-scoped resolution comment on the open issue, or on the
newest closed issue with the same title when none is open. A separate `reconcile` job is
the only writer of open and closed. It needs the report job and uses
`if: ${{ !cancelled() && needs.report.result == 'success' }}` so a failed verification job
does not skip reconciliation after the report succeeds, while a rejected failure write
stops reconciliation before an older resolution can close the issue.

**The reconciliation queue.** It has a concurrency group keyed on a SHA-256 hash of the
exact tag published by
the report job with `cancel-in-progress: false` and `queue: max`, so tags that differ only
in case do not share a reconciliation queue and one reconciliation per tag changes state
at a time. `queue: max` retains up to 100 pending reconciles in that group instead of
replacing the single pending slot, so a later same-tag verification cannot cancel a
pending reconcile and hide its green workflow conclusion from the release audit. For a
tag that has an issue, every report and resolution is recorded before the reconcile job
queues.

**Download intervals and ordering.** Both verification jobs record their download interval
inside the download step: `started_at` immediately before `gh release download` and
`observed_at` immediately after it, whether the download succeeds or fails, and on failure
the step exits with the
download's status. A timestamp taken in a later step could be delayed after the download
and make older bytes look newer, while a start recorded only before the download could
make a delayed failure look older than a pass. Failure markers carry the failed jobs'
interval: the earliest start among them and their latest finish; resolution markers
carry the passing jobs' interval: the earliest start among both jobs and the latest
finish. The newest reconcile reads every open and closed app-authored issue with the tag
title; within each issue it ranks resolutions by earliest download start and failures by
latest finish, then run id and attempt on ties, and picks the failure with the latest
finish and the pass with the latest earliest start. It closes every open issue only when
that pass's earliest start is after every failure's latest finish, and otherwise reopens
the closed issue holding the newest failure or keeps it open, so neither a pass delayed
after downloading older assets nor a failure delayed during its download can reorder the
two. Legacy markers without a time order by run id and then run attempt with time zero;
an untimed legacy failure assigned time zero is superseded by a timed resolution even when
the failure's download finished later, and a later reconcile leaves that failure closed. A
marker with only `at=` uses that time as its start and is compared before run ids, so
run id and attempt decide only when both markers have no time. When any failed job recorded
no timestamp, the failure falls back to the report time, even if the other job recorded
one; a pass falls back only when neither job recorded one.

**History reads and races.** Because reporters append comments outside that per-tag
queue, reconcile rereads every open issue before its close loop and keeps an
issue open when a failure appeared that the resolution does not establish as older. A
failure appended after that reread and before the close can still land on a closed thread;
a later successful reconcile reopens the issue holding the latest failure only if no
recorded pass supersedes it. A pass that finds no issue records no resolution,
so a delayed older failure can create an issue that stays open until a newer pass records
one.

**Marker and author filters.** The read counts failure reports marked
`<!-- failure-report: <run url> attempt=<n> from=<epoch> at=<epoch> -->` and
resolutions marked `<!-- resolution: <run url> attempt=<n> from=<epoch> at=<epoch> -->`
separately, keeps only the exact
app logins on the lookups and the comment read, and fails closed when any body, state or
comments request fails. The open and closed issue lookups enumerate every issue in each state
through `gh api --paginate`, drop pull requests, and keep only the exact title and app
logins, so the read is not bounded by `gh issue list --limit 1000`.

**Concurrency and shared audit rules.** The top-level concurrency group stays per run so
verification and report runs are never replaced while they wait. The same read-and-reopen
rule holds every audit named in `REOPENING_AUDITS` —
`pin-audit.yml`, `ruleset-audit.yml`, `main-health-audit.yml`,
`verify-release-audit.yml` and `key-drift-audit.yml` — because the race is the same one:
each close there is followed by the read again and the reopen. The pin, ruleset,
verify-release-audit, main-health and key-drift audits serialize their audit job with a
shared group, `cancel-in-progress: false` and `queue: max`: the body guard reads the issue
body before it edits it and GitHub has no conditional edit, so overlapping runs cannot
both read the same body and let the older edit replace the newer findings; the same
serialization keeps key-drift's lookup and comment-or-create from racing two failures
into duplicate issues. One group covers real and drill titles in all five audits, so a
drill cannot replace a pending real audit, and `queue: max` retains up to 100 pending runs
instead of letting a later run replace the single pending slot. `verify-release.yml` uses
the per-tag serialized `reconcile` job described above instead, so a stale read cannot
outlive a completed resolution. When a
passing verification finds no open issue, its record step writes the resolution comment
on the newest closed issue with the same title, so a delayed failure whose download
finished before that pass started sees the pass and stays closed. A failure whose
download finished later can leave the issue open or reopen it during reconciliation.

**Checker coverage.** `Tools/check-workflows.py` fails a `verify-release.yml` that drops
the reporter, the
`always()` job or its two guards, either verification job name from direct `needs`,
`issues: write`, the title, the tag, a token or repository, pipefail, either asset, the
digest comparison, the paginated lookup, the cap, the verification jobs' `started_at`
and `observed_at` outputs, the download step's complete executable shape (directory
setup, interval recording, download, failing-status re-exit and listing) with no
condition or `continue-on-error` that suppresses failure, the guarded report-time
fallback after the complete interval selection block, the complete marker formats with
their arguments, the interval supersede rule in reconcile with resolutions ranked by
download start and failures by finish, the pass recorder, the closed-issue resolution,
the per-tag reconcile job, its success-only guard, its concurrency group,
`cancel-in-progress: false` and `queue: max`, its winning-record updates including the
failure's issue and state, its reread before closing an open issue, or its fail-closed
history reads and conditional close and reopen branches, and `Tools/test_check_workflows.py`
pins each part.

That reading is held generally, not only in this reporter: any step in a job with `needs`
and an `if:` holding `always()` must read `needs.<job>.result`, because `failure()` and
`success()` describe the job the step runs in and `always()` leaves that job green, so the
guard is skipped on the run it exists for or runs when it should not. A job that waits
without `always()` starts only after its needs pass, and one `always()` starts with no
`needs` has no conclusion to miss, so both keep the two functions.

Those two steps are also the half a passing verification never reaches, and the only other
way to reach them is a release whose served bytes are wrong — the fault the verifier exists
to catch — so a dispatch can ask for a canned failure instead: `simulate_failure`, a
boolean that defaults to false and that a `release: published` event cannot set at all.
The drill fails the Linux job with one `FAIL: ` line before anything is downloaded, and the
reporter asks that input before it prints the wording a real failure uses, so a drilled
issue says on its first line that no release was verified rather than accusing one. A
later passing run can close a drill issue that is still open; a drill's issue can also be
created and closed in the same run when a closed issue already carries a qualifying
resolution, so maintainers should check the run log and closed issues as well as open
ones. That close applies to the tagged title only. A report filed before the title
carried the tag uses `Verify release: a published release failed verification` with no
tag, and the closer no longer searches for it. To resolve one
of those older reports after a release passes:

1. Run `verify-release.yml` for the tag and confirm both `verify` and `verify-windows`
   concluded `success` on the same run URL.
2. Read the old untagged issue body and every comment first, and find every tag named
   there. Keep the issue open while any tag named there lacks a passing run. Close it by
   hand only when each tag named there has a passing run, with a comment that names that
   passing run URL and ends with the line `<!-- resolution: <run url> -->`.
3. Do not add the untagged title back to the closer: one title shared by every release
   let a pass on one tag close another tag's report.

`Tools/check-workflows.py` holds the input, the step and that ordering in place, and
`Tools/test_check_workflows.py` pins each way either can be lost.

`Tools/dry-run-verify-release.sh` replays the steps after the download against a
locally built archive: it stages the committed tree the way a tag checkout would,
builds `v<VERSION>` from it into a scratch directory, runs the same
`Tools/check-release-assets.sh` the workflow runs, then removes the tree. Pass a
version to build a different one, and `--keep` to leave the built archive for
inspection. Because both call that one script, the harness cannot drift from the
workflow; what it cannot exercise is `gh release download`, the `release: published`
trigger and the Windows job's PowerShell handshake. Staging from `HEAD` also means
untracked files cannot leak into the archive, so commit an edit before dry-running it.

A `lint` job runs `actionlint` 1.7.12 over the workflows — with `shellcheck` on `PATH`,
so the shell inside every `run:` block is checked, including the release steps — and
`shellcheck` 0.11.0 at its default severity over `installers/*.sh` and `Tools/*.sh`.
The job installs both from their pinned, checksum-verified release tarballs rather than
from the runner image or a container, so the findings only change when someone bumps a
`*_VERSION` and its `*_SHA256` together. The nine scripts are
clean today, so a finding there is something you just introduced; suppress it with a
`# shellcheck disable=SCXXXX` comment and a reason only when the warning is genuinely
wrong.

Every job carries a `timeout-minutes`, so a hung download or trace fails it instead of
holding a runner until GitHub's six-hour default: 15 for `validate`, `package` and
`lint`, 20 for the shared checks job and `release.yml`'s release job, and 30 for the
Windows job, which runs the live trace.

The actions in every workflow are pinned to commit SHAs, with the release they came
from in a comment. `.github/dependabot.yml` raises a weekly `github-actions` pull
request that moves the SHA and its comment together: take those, rather than editing
a pin by hand or pointing it back at a tag, so an already cut tag keeps running the
code it was tested with.

Those two linters are the exception: they are release tarballs rather than actions, and
Dependabot's `github-actions` updater only rewrites `owner/repo@ref` action references, so
nothing will open a pull request when a new release lands. Bump one by hand:

1. Read the sha256 of the asset the step downloads —
   `actionlint_<version>_linux_amd64.tar.gz` or `shellcheck-v<version>.linux.x86_64.tar.xz` —
   from the release's checksums file, or with `sha256sum` on a copy you downloaded.
2. Replace the version and the sha256 in `ci.yml` together, so the two still say the same
   thing.
3. Run the `lint` job: a sha256 that does not match the asset fails that step by name,
   rather than linting with a binary no pin names.

## Version bumps

`VERSION` at the repository root holds the version. The installers are copied to a
user's machine as loose files and the servers are launched directly, so the twelve
literals in twelve files cannot read it at runtime; `Tools/stamp-version.py` writes it
into all of them. To bump:

1. Edit `VERSION` (for example `1.0.2`).
2. Run `python3 Tools/stamp-version.py` and commit the result; `--dry-run` lists what
   would change instead of writing.
3. Name the version in `CHANGELOG.md` — a dated `## [1.0.2] - YYYY-MM-DD` section below
   `## [Unreleased]` — and add `release/v1.0.2/release-notes.md`, which becomes the
   release body.
4. Tag `v1.0.2` and push the tag. `release.yml` refuses a tag that disagrees with
   `VERSION`, and both must be exactly `MAJOR.MINOR.PATCH` with no suffix: a
   `v1.0.2-rc1` tag is rejected, so tag the final version directly. A tag created
   through the API — an annotated tag object and its `refs/tags/` reference — fires
   the same `push` run as one pushed from a clone: v1.0.1 was cut that way and
   `release.yml` started on its own, with the step that compares the tag to the
   triggering commit running rather than being skipped as it is on a dispatch. It
   runs on a pinned Python 3.12 rather than the runner image's `python3`, builds
   `dist/v<version>` from `VERSION` and runs `check-version.py` before packaging.

`python3 Tools/check-version.py` checks all of it locally: it fails when a site
drifts from `VERSION`, when the changelog's newest dated section names another
version, or when that version's release notes are missing or mis-titled.

## Conventions

- Keep the Node (`server/index.js`) and Python (`server/index.py`) servers
  behaviourally consistent; both are dependency-free and use the standard library.
- Protocol responses go to stdout as single-line JSON; nothing diagnostic may go
  to stdout. The servers make no logging calls — stderr carries only fatal startup
  errors.
- Every network or process operation needs a timeout, and every tool must return a
  `status` value instead of throwing.
- Update the documentation with the code. The docs describe only what exists;
  planned work belongs in [ROADMAP.md](./ROADMAP.md) or
  [docs/ROADMAP.md](./docs/ROADMAP.md).
- Do not add dependencies for the servers, and do not commit credentials or
  collected diagnostic data.
