#!/usr/bin/env python3
"""Fail when a workflow could silently skip a pull request, run unbounded, run
unpinned code, drop half of a command without saying so, discard a command's failure,
cancel a run that is waiting for a runner, or hold a step no job reads.

All 32 checks are about failures GitHub reports as nothing at all.
Keys: a workflow file is a set of mappings — the top level, each job, each step, the
filter under each `on` event and a job's `strategy` — and GitHub reads a fixed set of keys
in each. A key outside that set is not a syntax error: the file parses, the workflow
starts, and the setting or the step it holds is simply not there. A top-level `steps:` list
is the shape that hides, because it parses and looks like the steps every job has. A key
written twice is the same loss by another route, since the loader keeps the last and drops
the first without a word.
Triggers: a `branches:` filter on `pull_request` only matches a pull request whose base
branch is listed. `main` is the only long-lived branch, so the filter looks harmless,
but a pull request from a fork targets the fork's own branch, and the filter skips
exactly the review it should catch: the file still parses, GitHub just never creates the
run. The five pull-request workflows must therefore carry no branch filter. Their push
trigger is not checked: it stays filtered so a branch is scanned once, when it lands. The
two audits whose runs a required check reads are the exception, for the reason the
scheduled-audit section gives.

`ci.yml` is held to the checks `main` requires from it: the two `Validate (…)` legs, the
two `Core checks (…) / Core checks (…)` composites, and the three jobs that name their
check directly — `Validate release package`, `Validate Windows installers` and `Lint
workflows and shell`. A required check that no job creates stays pending, and a pending
required check has no merge button that goes around it. The two `Core checks` names are
the fragile half: GitHub appends the called job's name to the caller's, so each is built
from `ci.yml` and `core-checks.yml` both, and a rename in either reports a check nothing
requires. The names are therefore written down once, in `REQUIRED_CONTEXTS`, and
recomputed from the jobs, the matrix legs and the shared job's name; a leg renamed,
dropped or added, a required job renamed or removed, a job-level `if:` that reports
`skipped` — which passes — instead of checking anything, and a `paths`, `paths-ignore` or
`types` filter on the trigger, which creates no run at all for a pull request that does
not match, each fail.

Main tip schedule: `ci.yml` is the one workflow that runs `Tools/check-audit-runs.py`, and
that check leaves a tip of `main` younger than its grace window to a later run, because
GitHub writes the audits' runs for a merge just after the push. The later runs it names are
a pull request, a dispatch and a push, and a repository nobody touches produces none of
them, so a merge whose message carried the skip token leaves a tip no run ever judges and
nothing looks again. `ci.yml` must therefore keep a `schedule` whose cron fires every day:
the scheduled `Validate` starts on `main` against a tip hours old, with the audits' runs
long written, so the grace no longer applies. Daily rather than less often, because the
same step fails a watched audit whose last success is more than a day and a half old, and a
slower cron could not judge a quiet tip before the staleness it reports on. A scheduled
run's failure is not a red row nobody reads either: `main-health-audit.yml` judges the
required checks on the tip on every merge to `main` and files an issue for one that
concluded red, on the merge's push, which arrives whether or not a cron fires.

Weekly scan: `codeql.yml` is the one schedule a check watches by name rather than reading
from the tree. `Tools/check-audit-runs.py` ages the workflow's newest `schedule` run
against two slots of its cron plus a day — fifteen days for the shipped Friday cron —
whatever it concluded: the weekly scan is the only run that re-reads unchanged code against
CodeQL's current queries, and a red one opens no issue. That watch reads the cron, the
bound and the start point from the file, so a removed `schedule` no longer goes unsaid — but
it says so on the next `ci.yml` run, and every other cron it judges is found in the tree, so
the schedule is held here, where the edit lands: a `codeql.yml` with no `schedule`, or one
due less often than weekly, fails the pull request. The watch forgives one missed slot, so
its bound alone would let a fortnightly cron pass; this rule holds the scan to weekly
anyway, because that is the interval this tree wants between scans of unchanged code.

Timeouts: a job without `timeout-minutes` inherits GitHub's six-hour default, so a hung
download, trace or upload holds a runner until then. Every job that can set one must
set one. A job that calls a reusable workflow is skipped: its timeout belongs to the
callee.

Needs guards: `failure()` and `success()` describe the job the step runs in, not the
jobs it waited on. A job with `needs` and no `always()` starts only after those jobs
pass, so the two functions agree with them there. One whose `if:` holds `always()` starts
whatever they concluded and is green when it does, so a step guarded on `failure()` is
skipped on the run it exists for and one guarded on `success()` runs when it should not.
The conclusions are in `needs.<job>.result`, so no step in a job with `needs` and
`always()` may guard on either function. `verify-release.yml`'s reporter is where a drill
against a published tag showed it, which is why the rule reads every workflow rather than
that one file.

Pins: an action referenced by tag, branch or nothing can change under a commit that
already passed. Every `uses:` must name a commit SHA, a docker image digest, or a local
workflow under ./ that cannot be pinned at all.

Allow-list: the repository's Actions policy permits an action only from a repository the
owner holds, one GitHub publishes, or one verified in the Marketplace, and GitHub refuses
the whole workflow at startup when a `uses:` names anything else. The run then arrives as
a startup failure with no job to read: the file is valid, nothing inside it runs, and no
check that lives in a workflow can report it — which is how `lint` vanished when its
container step was refused. So every `uses:` must name an action from `actions`, `github`
or the owner's own account, and a `docker://` image is refused outright, since the policy
has no category for one. Verification cannot be read from a reference, so a third-party
action is refused here whether or not the Marketplace carries its badge: reaching for one
is a decision to record in `ALLOWED_OWNERS`, with the listing checked by hand. A local
`uses:` is a path the policy does not judge, but GitHub still refuses the run when it
names nothing it can execute, so a step's must be a directory under `.github/` holding
`action.yml` and a job's must be an existing reusable workflow under
`.github/workflows/` — resolved first, since a path that climbs out with `..` is written
like an allowed one.

Checkout credentials: unless `persist-credentials: false` is set, `actions/checkout`
leaves the token it cloned with where Git's configuration for the clone can read it —
since v6 in a file under `$RUNNER_TEMP` that `.git/config` includes — and every later
step in the job can use it. No job here pushes, tags or opens a pull request with that
token, so it is standing access that nothing asks for. Every checkout must therefore
clear it, and the value must be written out, because the default is the token. A workflow
that does need to push passes the token to that one step itself, and every checkout keeps
`persist-credentials: false`; the checker has no exception.

Continuations: a pwsh line break is a backtick and a POSIX one is a backslash, and
either must be the last character on the line. Whitespace after it ends the line
instead, so the continuation is lost and the rest of the command runs as its own
statement: `--flag` then reads as a unary operator or an unknown command. The shell
reports it only at run time, so no local check reached it. Which character is checked
follows the shell the block runs in: the step's `shell:`, then the job's and the
workflow's `defaults.run.shell`, then the runner (pwsh on Windows, bash elsewhere).
Only code counts: a character inside a quoted string, a comment, a here-document or a
here-string is literal text, so the line is masked before the match is trusted.

Pipelines: a pipeline reports the status of its last command, so `gh issue list | head
-1` says nothing about `gh` — a refused lookup leaves `head` exiting 0 on empty input,
and the step carries on as though the answer were "no issue". Any bash `run:` block that
pipes a command whose failure the step exists to report into a second command — whatever
it is, `head` at one end and `jq` at the other — must therefore turn pipefail on, either
with `set -o pipefail` in the block or through
`shell: bash`, which GitHub runs as `bash --noprofile --norc -eo pipefail {0}`. The
unnamed default shell is `bash -e {0}` and `bash {0}` is the full-control form, so
neither counts. A `|` inside a jq expression, a comment or a here-document is literal
text, not a pipeline, so the same masking the continuation rule uses applies here.

Skips: a file named in `Tools/run-tests.py`'s `NOT_HERE` table is a check the one step
does not run, and the reason beside it is prose: "`core-checks.yml` runs it on both
runtimes" reads the same after that job loses the step. So the reason is held to the
workflow it names — every `.yml` it mentions must exist and must run that file in a
`run:` block, and a reason that names no workflow fails, because a file some other
workflow happens to mention backs no claim at all — unless it is in `NOT_IN_CI` with why
nothing in CI can run it at all, which keeps an exception a visible line instead of a
reason nobody can check. That table holds one entry: `check-workers-builds.py` needs the
commit to judge and one from before the disconnect, which only the person running Part C
of the runbook has, so nothing in CI is excused from running anything a workflow could
run.

Unrun tools: the runner discovers the suite by two filename families, so a script in
`Tools/` under any other name is run by nothing and reported by nothing — the same gap,
one naming convention over. Every `Tools/*.py` must therefore be in a family, named in
`NOT_HERE` with the workflow that runs it instead, or named in `NOT_CHECKS` with what it
is instead: a module the checks import, or a tool that writes to the tree and belongs in
the release procedure rather than in CI. The runner itself needs no entry, since it is
what discovers the rest.

One list: the runner discovers the suite from the directory listing, so nothing may keep
a second one. A workflow step that names a suite file with nothing after it re-runs what
the runner already runs, and `README.md`, `CONTRIBUTING.md` or
`.github/copilot-instructions.md` doing
the same is that second list where a reader — a person, or Copilot coding agent — will follow
it: a check that lands tomorrow is run by CI and absent from the list, with nothing to
show it. Those documents must name the runner, and may name a suite file only when the
runner leaves it elsewhere — its `NOT_HERE` table — or the command passes an argument of
its own, which the runner has no path for. A file one workflow does run by hand is named
in `RECHECKS` with why, and each entry there is held to a step in that workflow that runs
the file: an entry whose step has gone fails, so the exception cannot outlive its reason.

Concurrency: a group holds one working run and one pending run, and the pending one is
replaced by whatever arrives next, even with `cancel-in-progress: false`. A group keyed on
the ref — or on the tag, which `release.yml` and `verify-release.yml` used — is therefore
shared by every run for it, and a run can be cancelled while it waits for a runner: on
2026-12-02 every queued `ci.yml` run on `main` was replaced by the next push or dispatch
and never started. All three must key their group on `github.run_id`, which is unique per
run, so no other run can join it.

Copilot setup steps: Copilot coding agent reads exactly one job, named
`copilot-setup-steps`, from `.github/workflows/copilot-setup-steps.yml`, and ignores the
rest of the file. Deleting or renaming that file, renaming the job, leaving it without
steps, hollowing them out to an `echo`, or keeping nothing but a checkout all give a
repository GitHub accepts as sound with no setup at all, so the only symptom is the agent
starting every task in a bare runner: no Node, no Python, no PyYAML, and each check in
`Tools/` failing for a reason that looks like a bug in the change it was asked to make.

macOS checks: `.github/workflows/macos.yml` is the only run on macOS, and it is scheduled
instead of gating a push or a release, so nothing else would notice it hollowing out. A
dropped `schedule` means GitHub never creates the run at all, a dropped
`workflow_dispatch` leaves no way to ask for one when the schedule is off, and a call
moved onto another runner — or replaced by an inline copy of the steps — stops covering
macOS while every run stays green. Both triggers must stay, and a job must call
`core-checks.yml` on a macOS runner. The run must also keep a job that runs
`Tools/check-libressl-vector.py --expect-libressl` on a macOS runner: macOS's `openssl`
is the LibreSSL whose key derivation the encrypted archive depends on, and a job deleted,
moved to another runner, stripped of the flag or left to read `openssl` from PATH — where
the image puts Homebrew's OpenSSL first — would leave the daily run green with that claim
unchecked. It must keep a job that runs `Tools/check-conformance.py --live-trace` on a
macOS runner too: the shared comparison puts a stub traceroute ahead of the real one on
PATH, so only this job executes the binary macOS ships, and a job deleted, moved to
another runner or stripped of the flag would leave every run green while that platform's
traceroute went unexercised. The gate must also stay clear of it: `ci.yml` and
`release.yml` may not call `macos.yml`, run a job on a macOS runner — including a label
only its matrix or another expression supplies — or wait on the macOS workflow through
`on: workflow_run`, any of which would put the capacity back in front of every push and
tag.

Scheduled audits: `.github/workflows/pin-audit.yml` asks whether a release tag still
resolves to the commit its comment names, and `.github/workflows/ruleset-audit.yml`
whether the stored ruleset still requires the checks `main` pins and still carries the
`pull_request` rule that keeps a direct push off the default branch, and
`.github/workflows/main-health-audit.yml` whether the tip of `main` currently passes those
checks, and `.github/workflows/verify-release-audit.yml` whether every published release
has a green `verify-release.yml` run created after it was published — the half
`release.yml`'s dispatch cannot report, since `gh workflow run` only asks for a run.
None is gated by any other run, and each asks GitHub rather than reading the tree,
so any of them can stop working
quietly in six ways: a dropped `schedule` or `workflow_dispatch` takes away the cron or the
hand start, which the push to `main` hides by still producing green runs, a dropped
timeout lets a hung request hold a runner for six hours, a dropped `GITHUB_TOKEN`
puts the requests back on the unauthenticated quota, where each one fails with `HTTP 403`
— an error that reads like a stale pin or a missing ruleset — a dropped issue step turns a
failure into one red row in a list nobody watches, and a dropped close step leaves that
issue open over a fault already fixed,
where it reads as current. Both triggers must stay, the cron must fire every day, and the
audits the run watchdog reads must also keep a push that reaches `main`: that merge is the
run which keeps `Tools/check-audit-runs.py` green instead of a hand dispatch, and a
`branches:` filter that leaves `main` out or excludes it after matching it, a
`branches-ignore:` naming it, a
filter on tags alone, a `paths:` or `paths-ignore:` filter that runs nothing for some
merges, or a `push:` that is neither a mapping nor null refreshes nothing. A job must
keep its
timeout, the step must hand the audit script (`Tools/check-pins.py`,
`Tools/check-ruleset.py`, `Tools/check-main-health.py` and
`Tools/check-verify-release.py`, one each) to an interpreter
rather than name it in
an `echo`, that step's `GITHUB_TOKEN` must be `${{ secrets.GITHUB_TOKEN }}` — another
value authorises different requests, or none — and a step guarded by `if: failure()` must
both open and refresh the issue, so the first failure is filed and later ones are
reported on the same issue rather than a new one each — by a comment, or by replacing the
body, which is what every audit here does and what its entry's `refresh` names. A body
reporter must replace the body on every newer failure, even when the findings match: the
opening line names the run that wrote it, and the closer reads that run id, so skipping
the edit leaves an older run id in the body and lets a delayed passing run close the issue
over a newer failure — and a step
guarded by `if: success()` must close it
again, or the issue outlives the fault it describes. Both steps find the issue by one
title, kept in a job-level `AUDIT_ISSUE` each step must read: a copy in a step is a second
place to edit, and one character apart leaves the closer looking for an issue nobody filed.
The lookup takes the author as well — the logins the GitHub Actions app renders as,
`app/github-actions`, `github-actions[bot]` and `github-actions` — because a participant
can file an issue with the audit's title, and a title alone would hand that issue the
report, or close it as the audit's own.
Both steps must also set `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}` in their own env, since
`gh` with no token refuses the write and the failure it exists to report reaches nobody,
and the reporter must name `GH_REPO: ${{ github.repository }}` as well, since a failed
checkout leaves `gh` no `origin` to infer and that is the step the failed run reaches,
and both must run under `set -o pipefail`, because each reads the issue number through
`gh issue list | head -1` and a pipeline reports only its last command's status: a `gh`
that failed would otherwise look like "no issue open" and the step would pass with the
issue left exactly as it was. And each reads that number through the one lookup pinned
whole in `ISSUE_LOOKUP`, whose `--limit 1000` is what keeps the audit issue on the page as
a list fills and whose `sort -n` picks the oldest open match, while a reporter that writes
its own body caps what it quotes through
`ISSUE_CAP` before `gh` reads it, since a body past 65,536 characters is refused with a 422
that files nothing. Each claim the issue opens with also names how the run was started —
`scheduled`, `push-triggered` or `dispatch-triggered`, from `github.event_name` in one
`trigger` value — rather than calling every run scheduled, which is what a push to `main`
and a hand dispatch used to be filed as; a body composed in a Tools script is handed the
same word rather than choosing one. And an audit whose entry declares a `closer` only says
it judged every check when it did: the grace window lets a passing run leave a required
context pending or missing, so main-health's closer reads the state the audit recorded and
makes the weaker claim otherwise. The issue steps are also the half of each workflow a
passing run never reaches, and the only other way to reach them is the fault they report,
so each carries a drill: a step that writes a canned `FAIL` line to the log the reporter
reads and fails, which a dispatch asks for with `simulate_failure`. It is held here
because each way it can go wrong is silent: a drill that a schedule can reach files and
closes an issue every night over nothing, one whose input is not a boolean defaulting to
false drills a dispatch that asked for nothing, one that writes another file or no `FAIL`
line exercises the branch that names nothing, a drill the audit step is gated on lets a
dispatch skip the read altogether, and a reporter that never asks the input — or asks it
after the wording it prints for a real failure — files a drilled run's issue as though a
check had failed, which is a false accusation in the place people read. That wording is
what the ordering is judged against, so it must still be printed: a reworded sentence
fails the rule rather than quietly leaving nothing to compare. The ruleset and main-health
audits also carry a drift drill, `simulate_drift`: it writes a failure shaped like a
finding, so the branch that prints the real-failure wording is exercised on a real
dispatch, and its guard has to sit after that wording — not ahead of it, and after the
entry's `anchor` where the wording also opens the branches before the one it reaches —
with the honest sentence still printed, or the drill would pass while the branch it exists
to reach went untested. Two more drills
reach the branches a `FAIL: ` line cannot: one leaves the log the reporter reads
unwritten, so the branch for a run that printed nothing runs, and one leaves it written
with no `FAIL: ` line, so the branch for an audit that stopped before naming a check runs.
Neither fault can be staged — the first is a failure ahead of the audit, the second an
interpreter that died — so each drill is the only way its branch runs on real GitHub, and
each is held to the shape that reaches that branch and to printing the sentence saying the
failure was asked for *inside* it: a sentence left in the claim branch still prints for a
real failure, which is the accusation the drill exists to keep out of the issue.

A drill files under an issue of its own in main-health, the one audit whose drills reach
both issue steps. With one title for the whole workflow, a `simulate_failure` or
`simulate_drift` dispatch on a red `main` replaced the body of the issue a real finding was
filed in, and the `simulate_partial` pass that followed closed it: a fault nobody had fixed,
ended by a run that judged nothing. An entry that declares `drill_issue` holds the second
job-level title to a value of its own, each step to choosing it inside its drill input's
branch and before the lookup, and the closer to choosing it again for a pass that is not a
drill, so a failure drill's issue does not outlive it. That branch is pinned whole, each
drill input tested for `'true'` and joined by `||`, so a guard flipped to `'false'` or
joined to an always-true test fails instead of filing every real failure under the drill's
title.

The ruleset and main-health audits compose their bodies in
`Tools/ruleset-audit-issue.sh` and `Tools/main-health-issue.sh` rather than in the step, so
those branches are not reachable only by dispatch: the rule holds the step to running the
script and passing each drill input, and the script to a branch per drill with its
sentence inside it and the claim still printed, while
`Tools/test_ruleset_audit_issue.py` and `Tools/test_main_health_issue.py` feed each script a
log per shape on every `Tools/run-tests.py` run. The cap they apply to what the body quotes
is `Tools/cap-issue-body.sh`, the same script the pin and main-health reporters run, so the
five cannot cut differently.

The dispatcher watch's issue step is held the same way, in `Tools/dispatcher-issue.sh` and
`Tools/test_dispatcher_issue.py`. Its timer is a Worker outside this repository, so nothing
in the tree records a stop, and every branch of the step is one a real stop or a real
read failure is otherwise the only way to reach. The rule holds the step to running the
script as a command of its own and to handing it `--log`, `--run-url`, the
`simulate_dispatcher` input and the three files it writes, and the self-test to naming the
script and launching it, so a step that stopped calling it fails the pull request rather
than waiting for a timer to stop.

Pin review: `.github/workflows/pin-review.yml` runs the same audit on pull requests that
change a workflow, because the daily run answers at 06:43 and a pin merged before it would
be on `main` with nobody having asked what its SHA resolves to. Its job is named
`Audit the pins a pull request changes`, and that name is a required status check on
`main`, so the workflow must trigger on `pull_request` with no `paths` filter: a filtered
workflow creates no run at all for a pull request that changes something else, and a
required check that is never created stays pending, blocking every merge. The filter
belongs in the job — one step reads the changed files with `git diff`, the audit step is
gated on its output, and the job carries no `if:` of its own — and that gate step must
still name `.github/workflows/**`, since it is now the only thing limiting the audit to a
workflow change. It must never trigger on `pull_request_target`, which would run against a
fork's tree with the base repository's writable token; run the script through an
interpreter rather than name it in an `echo`; set `GITHUB_TOKEN` to
`${{ secrets.GITHUB_TOKEN }}` in the step's own env or the job's, since the unauthenticated
quota fails every lookup with `HTTP 403`; and hold only `contents: read`, because the
lookups need nothing else.

Alert register on a pull request: `.github/workflows/security-scan.yml` compares
`docs/Security-Alerts.md` with the code-scanning API for a pull request that changes the
register, the checker or that workflow, report-only, because the register records what
GitHub stores rather than what the branch changes. Its path list sits in a guard step and
not on the trigger: a `paths:` filter scopes the whole workflow, so listing the register
there would also stop the dependency audit running on a pull request that changes a
lockfile. Three things make that arrangement silent when dropped — a path left out of the
path list its `git diff --no-renames` feeds, so the pull request that edits that one file
is compared on the merge alone, and `--report-only` missing from the interpreter line
that runs the base branch's checker, so a branch is failed over a tab another merge can
move. The line is held rather than the word, because the step also asks whether the base
copy knows the flag, and a guard that only greps for it would pass with the comparison
running for real.

Base branch reads: a step that runs, tests, passes on or exports `github.base_ref` needs a
pull request, because only a pull request has a base branch. A push, the cron and a
dispatch leave it empty, so such a step reads nothing, or fails on an empty path, with no
run saying which happened. The read is an expression — the `${{ }}` bodies a field holds, and
the whole of an `if:` — so a message repeating the name reads nothing, and
`github['base_ref']` is the same read as the dotted form. Its `if:` is held to the alert
register's guard limit, so a disjunction, a negation, an ordering, a second event beside the
pull request, or a comparison taken of the bracketed guard fails there too. That is why
`security-scan.yml` compares the register in two steps: the base copy's comparison runs on a
pull request alone, and the merge's own check needs no base.

Stale-audit repair: `.github/workflows/dispatch-stale-audits.yml` starts an audit that
`Tools/check-audit-runs.py` reports as stale, and it is held apart from the audits
because it is the one workflow here that writes to the Actions API. The watchdog runs
inside the required `Validate` job, which holds `actions: read`, and that is deliberate:
`Validate` runs for every pull request, a fork's included, so the token of a required
check may ask what the audits did and not start them. So this workflow is a hand dispatch
and nothing else — a `schedule` would let the watchdog act on the audits it watches, and a
`push` would dispatch on an ordinary merge — holding `actions: write` and no other write
scope, running `Tools/check-audit-runs.py --dispatch-stale` through an interpreter with
the job's own token. A missing `actions: write` makes every dispatch refuse with a 403
that reads like a disabled workflow, and a command without the flag reports the staleness
again and repairs none of it. The scope is held read-only in `ci.yml` and the flag to this
one file, so the write cannot drift into the required check or a branch's run. It takes
one input, `max_age_hours`, passed as `--max-age-hours`: at its default it judges what the
watchdog judged, and a lower value — `0` most simply — makes audits the watchdog called
fresh stale, which is the only way a hand dispatch reaches the dedupe lookup and the
dispatch POST on GitHub rather than printing a fresh line. The input has to be read from
`inputs.max_age_hours` rather than written into the command, since a literal there leaves
a field in the Actions tab that changes nothing, and its default is read from the script's
own `MAX_AGE_HOURS` rather than copied into this rule: two literals part in silence, and
the copy would then certify a workflow the script no longer agrees with. It also carries
the one concurrency group in this repository not keyed on `github.run_id`. Every press
shares it and takes turns, because the dedupe lookup is a read and the dispatch is a
write: two presses that overlap both see no run queued and both post, while a second press
that waits finds the first one's runs still queued or working and skips those, though one
that concluded while it waited is started again. `cancel-in-progress`
stays false, since a press stopped midway would leave some of the five audits started and
the rest stale.

Shared checks: `core-checks.yml` is the one copy of the six commands, called by the Linux
legs of `ci.yml` and by the scheduled `macos.yml` run, with the runner and the runtime pair
passed in as inputs. That is what replaced a hand-kept parity check: with one copy there
is nothing to compare. It must stay callable and keep every command, since emptied or
trimmed it leaves both callers green with those checks gone.

Release dispatch: `release.yml` publishes with the run's `GITHUB_TOKEN`, and GitHub starts
no workflow from an event that token creates — `release: published` among them — so the
release this repository cuts never reached `verify-release.yml` on its own, and tag day
finished with the served bytes unchecked until one was dispatched by hand. The publishing
job therefore asks for the verification itself, in a step after the one that publishes,
with `actions: write` on the token `gh workflow run` needs and on the default branch, so
the verifier is the current one rather than the copy the tag was cut with. Every way of
losing that is silent: no step at all, a step naming another workflow, one that passes no
tag, one placed ahead of the publish, one on the tag's own copy, or a job that grants no
`actions: write`, which the API refuses with a 403 the release never reads.

Both workflow spellings GitHub accepts are read (`.yml` and `.yaml`), and every generic
rule — timeouts, pins, line continuations — runs over all of them, so a file renamed to
the other spelling cannot drop out with nothing to show it. The named rules still require
their exact filenames, because `release.yml` calls `ci.yml` and both `ci.yml` and
`macos.yml` call `core-checks.yml` by path.

Text mode: every `subprocess` call in `Tools/` that asks for text, every `open()` that is
not given a binary mode, and every `Path.read_text` or `Path.write_text` must name
`encoding="utf-8"`. Without it the child's output or the file's bytes are decoded with
the locale's preferred encoding, so the first non-ASCII character — an issue body's
ellipsis, an installer's emoji, a parity fixture's `münchen`, a JSON file holding any of
them — raises `UnicodeDecodeError` in place of the assertion the file exists to make. A
UTF-8 developer machine and CI both hide that, so a test carrying it stays green where
anyone looks and red under `LC_ALL=C`; naming the encoding is what the suite needs to
pass wherever it runs.

Strict locale: `ci.yml` runs `Tools/run-tests.py` and the three server tests a second time
with `LC_ALL=C`, `PYTHONCOERCECLOCALE=0` and `PYTHONUTF8=0`, because a UTF-8 host hides a
missing encoding behind a default that happens to be UTF-8. A dropped step, a dropped
variable, or a server test left out of it fails here, so the second run cannot be quietly
removed while every run stays green on a UTF-8 machine.
"""

import ast
import fnmatch
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_DIR = ROOT / ".github" / "workflows"
PR_WORKFLOWS = (
    "ci.yml",
    "codeql.yml",
    "dependency-review.yml",
    "security-scan.yml",
    "pin-review.yml",
)
# Workflows that can be triggered twice for one commit or tag, so a shared group loses runs.
CONCURRENCY_WORKFLOWS = ("ci.yml", "release.yml", "verify-release.yml")
COPILOT_WORKFLOW = "copilot-setup-steps.yml"
COPILOT_JOB = "copilot-setup-steps"
MACOS_WORKFLOW = "macos.yml"
# The reusable workflow both callers run the six checks from.
CHECKS_WORKFLOW = "core-checks.yml"
# The macOS-only check of the system LibreSSL, which cannot ride in the shared copy.
LIBRESSL_SCRIPT = "Tools/check-libressl-vector.py"
LIBRESSL_FLAG = "--expect-libressl"
# Apple's own binary, which PATH does not resolve to on the runner image.
LIBRESSL_BINARY = "/usr/bin/openssl"
# The live trace, which the shared checks cannot make: they stub the tracer on PATH.
TRACE_SCRIPT = "Tools/check-conformance.py"
TRACE_FLAG = "--live-trace"
# Workflows every push and every tag goes through, which must not reach for macOS capacity.
GATED_WORKFLOWS = ("ci.yml", "release.yml")

# The keys GitHub reads at each level of a workflow file. A key outside these sets is a
# key nothing reads: the file parses, the workflow starts, and the setting or the step the
# key holds is not there. A top-level `steps:` list is the shape this rule was written for
# — a pasted marketplace snippet appended after `jobs:` parses, runs green and does
# nothing — and a key written twice loses the first without a word.
WORKFLOW_KEYS = (
    "concurrency",
    "defaults",
    "env",
    "jobs",
    "name",
    "on",
    "permissions",
    "run-name",
)
JOB_KEYS = (
    "concurrency",
    "container",
    "continue-on-error",
    "defaults",
    "env",
    "environment",
    "if",
    "name",
    "needs",
    "outputs",
    "permissions",
    "runs-on",
    "secrets",
    "services",
    "steps",
    "strategy",
    "timeout-minutes",
    "uses",
    "with",
)
STEP_KEYS = (
    "continue-on-error",
    "env",
    "id",
    "if",
    "name",
    "run",
    "shell",
    "timeout-minutes",
    "uses",
    "with",
    "working-directory",
)

# The events `on:` may name, as the runner's own workflow schema spells them. A misspelled
# name is the loss a filter typo is, one level up: the file parses, the workflow compiles
# and no run of that event is ever created.
EVENTS = (
    "branch_protection_rule", "check_run", "check_suite", "create", "delete",
    "deployment", "deployment_status", "discussion", "discussion_comment", "fork",
    "gollum", "image_version", "interactive_component", "issue_comment", "issues",
    "label", "member", "merge_group",
    "milestone", "page_build", "project", "project_card", "project_column", "public",
    "pull_request", "pull_request_comment", "pull_request_review",
    "pull_request_review_comment", "pull_request_target", "push", "registry_package",
    "release", "repository_dispatch", "schedule", "status", "watch", "workflow_call",
    "workflow_dispatch", "workflow_run",
)
# The filters each event reads. A key outside them is dropped, so `pull_request: {branch:
# main}` reads as no filter at all and the workflow runs on every branch.
EVENT_KEYS = {
    "push": (
        "branches",
        "branches-ignore",
        "paths",
        "paths-ignore",
        "reuse-previous-outcome",
        "tags",
        "tags-ignore",
    ),
    "pull_request": (
        "branches",
        "branches-ignore",
        "paths",
        "paths-ignore",
        "reuse-previous-outcome",
        "types",
    ),
    "pull_request_target": (
        "branches",
        "branches-ignore",
        "paths",
        "paths-ignore",
        "reuse-previous-outcome",
        "types",
    ),
    "merge_group": ("reuse-previous-outcome", "types"),
    "workflow_run": (
        "branches",
        "branches-ignore",
        "reuse-previous-outcome",
        "types",
        "workflows",
    ),
    "image_version": ("names", "reuse-previous-outcome", "types", "versions"),
    "workflow_dispatch": ("inputs", "reuse-previous-outcome"),
    "workflow_call": ("inputs", "outputs", "reuse-previous-outcome", "secrets"),
    "schedule": (),
}
# Every event not named above reads `types` and nothing else, and `reuse-previous-outcome`
# beside it: the schema's own union of event filters holds that key for every event config,
# so it is accepted beside any event rather than failed as one GitHub drops.
EVENT_DEFAULT_KEYS = ("reuse-previous-outcome", "types")
# The three entry kinds a `workflow_dispatch` or `workflow_call` block holds, and the keys
# GitHub reads in each entry. A dispatch input reads `options` and a called-workflow input
# does not; one set covers both, since the wider set never fails a key GitHub reads.
ENTRY_KEYS = {
    "inputs": ("default", "description", "options", "required", "type"),
    "outputs": ("description", "value"),
    "secrets": ("description", "required"),
}
# A `strategy` mapping reads these three. A `matrix` axis is the caller's own name, so the
# matrix is not walked; a misspelled `matrix` gives a run with no axis at all.
STRATEGY_KEYS = ("fail-fast", "matrix", "max-parallel")

RELEASE_WORKFLOW = "release.yml"
VERIFY_WORKFLOW = "verify-release.yml"
DISPATCH_COMMAND = "gh workflow run " + VERIFY_WORKFLOW
PUBLISH_COMMAND = "gh release create"
ISSUE_REOPEN_COMMAND = "gh issue reopen"
ISSUE_CREATE_COMMAND = "gh issue create"
ISSUE_LIST_COMMAND = "gh issue list"
ISSUE_CLOSE_COMMAND = "gh issue close"
ISSUE_COMMENT_COMMAND = "gh issue comment"
EXIT_FAILURE_COMMAND = "exit 1"
RUN_ID_EXPRESSION = "github.run_id"
DEFAULT_BRANCH_ENV = "DEFAULT_BRANCH"
DEFAULT_BRANCH = "${{ github.event.repository.default_branch }}"
DEFAULT_BRANCH_REF = f'--ref "${DEFAULT_BRANCH_ENV}"'
# The report `verify-release.yml` files when a verification fails. The two assets are the
# ones the verifier downloads, so an issue naming anything else describes a release nobody
# verified; `sha256sum` is what lets it name where the served bytes diverge rather than
# pointing at a log; and the repository is the one `gh` is told, since a failed checkout
# leaves it no `origin` to infer — the failure that most needs filing.
REPORT_ASSETS = ("mcp-installer-pack.tar.gz", "SHA256SUMS")
REPORT_HASH = "sha256sum"
REPO_CONTEXT = "${{ github.repository }}"
# The report steps' dispatch-only drill, for the half of `verify-release.yml` a passing run
# never reaches. A real failed verification is the wrong way to try them: staging one on a
# published tag means replacing its assets with bytes that do not match their checksum,
# which is the fault the verifier exists to catch. `marker` identifies the step that fails a
# verification on request, `honest` is the sentence the issue opens with when a dispatch
# asked for it, and `claim` is the wording a real failure prints, which a drilled issue must
# never open with: the false accusation is the part people read and act on.
# The one input a dispatch must carry: it is the release the run verifies and the tag the
# report names. A dispatch sends only the inputs it was given, so an optional `tag` lets a
# run start with none, verify nothing and file an issue naming no release.
TAG_INPUT = "tag"
REPORT_DRILL_INPUT = "simulate_failure"
REPORT_DRILL_MARKER = "canned verify-release drill"
REPORT_DRILL_HONEST = "was drilled on run"
REPORT_CLAIM = "failed on run"
# A report and a pass are ordered by when their verification finished, not by the run id:
# re-running an older run verifies the release again later, and that later verification
# must be able to close a newer failure's report. The verification jobs export that time
# and each report embeds it in a hidden marker naming the result, the tag and the run.
VERIFY_ORDER_ENV = {
    "VERIFY_ORDER": "${{ needs.verify.outputs.verified_at }}",
    "VERIFY_WINDOWS_ORDER": "${{ needs.verify-windows.outputs.verified_at }}",
    "VERIFY_RESULT": "${{ needs.verify.result }}",
    "VERIFY_WINDOWS_RESULT": "${{ needs.verify-windows.result }}",
}
VERIFY_OUTPUT = "${{ steps.verified_at.outputs.at }}"
VERIFY_ASSETS_OUTPUT = "${{ steps.verified_assets.outputs.id }}"
VERIFY_REPORT_GROUP = "verify-release-report-${{ github.event.release.tag_name || inputs.tag }}"
VERIFY_ASSET_ENV = {
    "VERIFY_ASSETS": "${{ needs.verify.outputs.verified_assets }}",
    "VERIFY_WINDOWS_ASSETS": "${{ needs.verify-windows.outputs.verified_assets }}",
}
VERIFY_RECONCILE = "reconcile_alert"
VERIFY_CHECKS = {
    "verify": ("Tools/check-release-assets.sh",),
    "verify-windows": ("Tools/check-archive.py", "./Tools/check-installers.ps1"),
}
VERIFY_STATE_SOURCE = 'source <(printf "%s\\n" "$VERIFY_STATE")'
VERIFY_ASSET_ID = "served_asset_id"
VERIFY_TAG_CHECK = 'if [[ ! "$RELEASE_TAG" =~ ^v[0-9]+\\.[0-9]+\\.[0-9]+$ ]]; then'
VERIFY_READ_FAILURE = "issue_has_current_failure"
VERIFY_ASSET_RECHECK = "served_assets_unchanged"
VERIFY_RECHECK_REPORT = "recheck_served_assets_for_report"
VERIFY_FAILURE_ORDER = "failure_order_is_current"
VERIFY_RECLASSIFY = "refresh_current_failures"
VERIFY_RECLASSIFY_COMMAND = r"^[ \t]*refresh_current_failures[ \t]*$"
VERIFY_REFRESH_PASSES_COMMAND = r"^[ \t]*refresh_covering_passes[ \t]*$"
VERIFY_OPEN_ALERT = "lookup_open_alert"
VERIFY_TRANSFER_PASSES = "transfer_alert_passes"
VERIFY_TRANSFER_FAILURES = "transfer_alert_failures"
VERIFY_JOURNAL_MERGE = "merge_journal_passes"
VERIFY_SUCCESSOR_COVERS = "successor_covers_pending_failures"
VERIFY_UNCOVERED_SUCCESSOR = (
    "if ! " + VERIFY_SUCCESSOR_COVERS + ' "$pending_number" "$successor"; then'
)
VERIFY_NO_SUCCESSOR = 'if [ -n "$successor" ] && [ "$successor" != "$number" ]; then'
VERIFY_RESTORE_PENDING = "restore_pending_alert"
VERIFY_RECHECK_INCONCLUSIVE = 'elif [ "$recheck_status" = 2 ]; then'
VERIFY_PENDING_NUMBER = "pending_reconcile_number"
VERIFY_RECORD_PENDING = "record_pending_reconcile"
VERIFY_CLEAR_PENDING = "clear_pending_reconcile"
VERIFY_PENDING_MARKER = "pending-reconcile"
VERIFY_ASSETS_CHANGED = 'elif [ "$assets_changed" = true ]; then'
VERIFY_SERVED_ID_REQUIRED = 'if [ -z "$served_id" ]; then'
VERIFY_SUPERSEDED_GUARD = 'if ! failure_is_current; then'
VERIFY_REPLACE_GUARD = 'if failure_is_current; then'
VERIFY_NEWER_FAILURE = 'if failure_is_current; then'
VERIFY_BODY_READ = "issue_body=$(gh issue view \"$number\" --json body --jq '.body')"
VERIFY_COMMENTS_READ = (
    "issue_comments=$(gh api --paginate "
    "\"repos/$GH_REPO/issues/$number/comments\" --jq "
    "'.[] | select(.user.login == \"github-actions[bot]\" or "
    ".user.login == \"app/github-actions\") | .body')"
)
VERIFY_ISSUE_STATE = "state=$(gh issue view \"$number\" --json state --jq '.state')"
VERIFY_CLOSED = "if [ \"$state\" = 'CLOSED' ]; then"
# The audit that reads back what that dispatch started. `gh workflow run` only asks for a
# run: it cannot report whether one was created, and a refused dispatch, a verifier that
# concluded red, or a release published by hand with no dispatch at all leaves a live
# release whose bytes nobody checked. Nothing else in the repository reads a tag's runs, so
# without this audit the only trace is a red row in the Actions tab on a tag nobody opens
# again.
VERIFY_AUDIT_WORKFLOW = "verify-release-audit.yml"
VERIFY_AUDIT_SCRIPT = "Tools/check-verify-release.py"
# The workflow whose jobs report the checks `main` requires besides the pin review, and
# those checks: a matrix job's `name:` with the leg filled in, and — for the job that calls
# the shared workflow — the called job's name in front. A leg renamed or dropped, or a job
# renamed in either file, reports a string nothing requires, and a required check that is
# never created stays pending on every pull request.
CI_WORKFLOW = "ci.yml"
REQUIRED_CONTEXTS = (
    "Validate (Node 20, Python 3.12)",
    "Validate (Node 18, Python 3.8)",
    "Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)",
    "Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)",
    "Validate release package",
    "Validate Windows installers",
    "Lint workflows and shell",
)
# The jobs those checks come from, by id, and the trigger parameters that would stop
# GitHub creating them for a pull request. `windows` needs `package`, so a failed
# `package` reports it `skipped`, which GitHub counts as a success; that is not a way
# around the check, because `package` is required too and the skip only arrives beside a
# red required check. A job-level `if:` would skip without that, which is why it fails.
REQUIRED_JOBS = ("validate", "core-checks", "package", "windows", "lint")
REQUIRED_FILTERS = ("paths", "paths-ignore", "types")
# The weekly scan, whose cron `Tools/check-audit-runs.py` ages against two of its slots plus
# a day. That watch reads the cron, the bound and the start point from the file, so a removal
# fails its judged run a `ci.yml` run later; this file is where it fails on the pull request.
CODEQL_WORKFLOW = "codeql.yml"
# `${{ matrix.name }}`, `${{ inputs.runner }}` and the like inside a job's `name:`.
NAME_REFERENCE = re.compile(r"\$\{\{\s*([^}]+?)\s*\}\}")
# A step guard's status function: it reports the job the step runs in, not the jobs that
# job waits on, so it cannot see their conclusions.
STATUS_FUNCTION = re.compile(r"\b(?:failure|success)\s*\(\s*\)")
AUDIT_WORKFLOW = "pin-audit.yml"
AUDIT_SCRIPT = "Tools/check-pins.py"
# The other scheduled audit, held to the same triggers, token and issue as the pin one.
RULESET_AUDIT_WORKFLOW = "ruleset-audit.yml"
RULESET_AUDIT_SCRIPT = "Tools/check-ruleset.py"
# The audit that reads `actions/runner`'s workflow schema and holds the key sets below to
# it: a key GitHub adds reaches a valid workflow without anything here changing, so the
# copies need one check that asks the schema rather than the tree.
KEY_AUDIT_WORKFLOW = "key-drift-audit.yml"
KEY_AUDIT_SCRIPT = "Tools/check-workflow-keys.py"
# The third scheduled audit: the checks required on `main`, judged against its tip, which
# no other run watches once a pull request has merged.
MAIN_HEALTH_WORKFLOW = "main-health-audit.yml"
MAIN_HEALTH_SCRIPT = "Tools/check-main-health.py"
# The dispatcher watch's issue step, held through the Tools script that composes it. The
# timer is a Cloudflare Worker outside this repository, so a timer that stopped leaves
# nothing in the tree to read: this step is the only thing that says so, and its body is
# composed in a script for the reason the audits' bodies are.
DISPATCHER_ISSUE_SCRIPT = "Tools/dispatcher-issue.sh"
DISPATCHER_ISSUE_TEST = "Tools/test_dispatcher_issue.py"
DISPATCHER_ISSUE_INPUT = "simulate_dispatcher"
# The three files the script writes, each with the flag the step hands it: the body, the
# comment a clear closes with, and the comment that closes an issue a drill left behind.
# `gh issue close` takes no body file, so the step reads them back with `cat`, and a flag
# dropped here names a file nothing wrote.
DISPATCHER_ISSUE_OUTPUTS = ("--body", "--comment", "--cleanup")
# The Cloudflare Worker that holds the timer, and the marker that attributes its dispatch
# runs. GitHub records no account on a workflow_dispatch run, so a maintainer press and the
# Worker's dispatch look alike in the event; the Worker sends an input, the workflow's
# run-name puts it in `display_title`, and the checker counts only runs whose title carries
# it. Every piece is pinned so a hand dispatch cannot count as the timer again.
DISPATCHER_WORKER = "infra/main-health-dispatch/src/index.js"
DISPATCHER_WORKER_BODY = (
    'body: JSON.stringify({ ref: REF, inputs: { dispatched_by: "main-health-dispatch" } }),'
)
DISPATCHER_CHECKER = "Tools/check-dispatcher.py"
DISPATCHER_CHECKER_TEST = "Tools/test_check_dispatcher.py"
DISPATCHER_ATTRIBUTION_INPUT = "dispatched_by"
DISPATCHER_ATTRIBUTION_VALUE = "main-health-dispatch"
DISPATCHER_RUN_TITLE = "Main health [main-health-dispatch]"
DISPATCHER_RUN_NAME = (
    "Main health${{ inputs.dispatched_by == 'main-health-dispatch' && "
    "' [main-health-dispatch]' || '' }}"
)
DISPATCHER_CHECKER_TITLE = f'WORKER_TITLE = "{DISPATCHER_RUN_TITLE}"'
DISPATCHER_CHECKER_FILTER = 'run.get("display_title") == WORKER_TITLE'
DISPATCHER_JOB_STATUS_ENV = "JOB_STATUS"
DISPATCHER_JOB_STATUS_VALUE = "${{ job.status }}"
DISPATCHER_JOB_STATUS = r'--job-status\s+(?:"\$JOB_STATUS"|\$JOB_STATUS)(?=$|[\s|;&<>()])'
# The pull-request review of a changed pin, and the only directory one can change in.
REVIEW_WORKFLOW = "pin-review.yml"
REVIEW_PATHS = ".github/workflows/**"
# The check required on `main`. The job name is the check's name, so the workflow and the
# required context are held to the same string: a renamed job reports a check nothing
# requires, and the required one waits forever.
REVIEW_CHECK = "Audit the pins a pull request changes"
# Trigger-level filters that would stop GitHub creating the required check's run at all.
REVIEW_FILTERS = ("paths", "paths-ignore")
# `steps.<id>.outputs.<name>` in the audit step's `if:`, which is the gate the paths
# filter became once it moved out of the trigger.
REVIEW_GATE = re.compile(r"steps\.([\w-]+)\.outputs\.")
# The alert register's pull-request comparison: `security-scan.yml` diffs a pull request
# against its base branch in a guard step, because a `paths:` filter on the trigger scopes
# the whole workflow and would stop the dependency audit running on a pull request that
# changes a lockfile. The three paths are what the comparison is for, and `--report-only`
# keeps a merge's verdict off the branch; a drop of either reads as "nothing to compare"
# on every pull request, with no run saying so.
ALERT_WORKFLOW = "security-scan.yml"
ALERT_REGISTER = "docs/Security-Alerts.md"
ALERT_SCRIPT = "Tools/check-security-alerts.py"
ALERT_GUARD_PATHS = (
    ALERT_REGISTER,
    ALERT_SCRIPT,
    ".github/workflows/" + ALERT_WORKFLOW,
)
ALERT_GUARD_DIFF = "git diff --no-renames"
# The guard's path list: `for path in docs/... Tools/... .github/...; do`. The loop is
# held rather than the step's text, because the step also prints those paths in the
# summary sentence it writes when it skips, which names a path it no longer checks.
ALERT_PATH_LOOP = re.compile(r"\bfor\s+path\s+in\s+([^;\n]+)")
ALERT_MODE = "--report-only"
# The interpreter line that runs the base branch's checker report-only. It is the line and
# not the word, because the step also asks whether the base copy knows the flag: a guard
# that greps for it would pass with the comparison running for real.
ALERT_MODE_CALL = re.compile(
    r"\bpython3?(?:\.\d+)?\b[^\n;&|]*"
    + re.escape(ALERT_SCRIPT)
    + r"\b[^\n;&|]*"
    + re.escape(ALERT_MODE)
)
# The guard's own `if:` must stay limited to a pull request. A push, the cron and a
# dispatch carry no base branch, so `github.base_ref` is empty and the three-dot diff
# names an empty base: the job would fail on the merge that changed the register instead
# of comparing it, and nobody would read that as the guard having moved.
# A disjunction adds a way in: `github.event_name == 'pull_request' || true` still names
# the pull request and no longer limits the step to one.
ALERT_WIDENING = "||"
# The event compared with a value, on either side of the operator, and a group may hold
# either operand, so `github.event_name == ('push')` is still a comparison with a push.
EVENT_GUARD_COMPARISON = (
    r"(?:github\.event_name\s*(?:==|!=|>=|<=|>|<)"
    r"|(?:==|!=|>=|<=|>|<)\s*github\.event_name\b)"
)
# So does a negation around the comparison: `!(github.event_name == 'pull_request')` names
# the pull request inside the brackets and runs on every event outside them, and another
# operand in the brackets does not help: `!(true && github.event_name == 'pull_request')`
# runs on a push. An inequality holds a `!` of its own, so the lookahead passes one by.
ALERT_GUARD_NEGATION = re.compile(
    r"!(?!=)\s*\(\s*(?:[^()]|\([^()]*\))*"
    + EVENT_GUARD_COMPARISON
    + r"|!(?!=)\s*\(*\s*(?:github\.event_name\b|'pull_request')"
)
# And a bracket is a value of its own: `(github.event_name == 'pull_request') == false`
# names the pull request inside it and runs on every event the brackets leave out, and the
# same comparison the other way round does too. The brackets have to hold the comparison for
# this to be the fault, so a grouped value compared with the event, `('pull_request') ==
# github.event_name`, is left to the rule that decides what the comparison names.
ALERT_GUARD_RESULT_COMPARISON = re.compile(
    r"\(\s*(?:[^()]|\([^()]*\))*"
    + EVENT_GUARD_COMPARISON
    + r"(?:[^()]|\([^()]*\))*\)\s*(?:==|!=|>=|<=|>|<)"
    r"|(?:==|!=|>=|<=|>|<)\s*\(\s*(?:[^()]|\([^()]*\))*"
    + EVENT_GUARD_COMPARISON
    + r"(?:[^()]|\([^()]*\))*\)"
)
# And a conjunction can add one just as quietly: `github.event_name == 'pull_request' &&
# github.event_name == 'push'` names the pull request and runs on a push as well. Every
# comparison the `if:` makes against the event is read, on either side of the operator, so
# the event named beside `github.event_name` has to be the pull request each time. The
# operator is read too: a `!=` admits every event it does not exclude, and `>`, `<`, `>=`
# and `<=` order two strings without asking which event this is. The value is a quoted
# string or a bare word, and a group around the value is read through.
EVENT_VALUE = r"\(*\s*(?:'[^']*'|[A-Za-z0-9_.\-]+)\s*\)*"
ALERT_EVENT_COMPARISON = re.compile(
    r"\bgithub\.event_name\s*(?P<op_after>==|!=|>=|<=|>|<)\s*(?P<after>"
    + EVENT_VALUE
    + r")"
    r"|(?P<before>"
    + EVENT_VALUE
    + r")\s*(?P<op_before>==|!=|>=|<=|>|<)\s*github\.event_name\b"
)
# An expression holds no double-quoted string, so only the single-quoted event is read.
ALERT_EVENT_ALLOWED = ("'pull_request'",)
# A step that runs, tests, passes on or exports `github.base_ref` needs a base branch, and
# only a pull request has one: a push, the cron and a dispatch leave it empty, so the step
# reads nothing or fails on an empty path, and no run says which. The limit asked of its
# `if:` is the alert register's guard limit, asked here once for both rules.
BASE_REF = "github.base_ref"
BASE_REF_READ = re.compile(r"github\.base_ref\b|github\s*\[\s*['\"]base_ref['\"]\s*\]")
BASE_REF_FIELDS = ("run", "if", "with", "env")
# The read is an expression: a message that says the name is empty on a push reads nothing,
# and neither does a comment naming it. An `if:` is an expression from end to end, and every
# other field holds one only inside `${{ }}`. The index form names the same value. An
# expression ends at its own `}}`, not at one a quoted string holds. Finding that end is a
# walk rather than a pattern: a pattern that skipped a quoted run backtracked on a long run
# of quotes, which CodeQL reads as a way to stall the check.
def expression_bodies(text):
    """The `${{ }}` bodies a field holds, each ended at the `}}` outside its quotes."""
    bodies = []
    index = text.find("${{")
    while index >= 0:
        start = index + 3
        cursor = start
        quoted = False
        end = -1
        while cursor < len(text):
            char = text[cursor]
            if quoted:
                if char == "'":
                    if text[cursor + 1 : cursor + 2] == "'":
                        cursor += 1
                    else:
                        quoted = False
            elif char == "'":
                quoted = True
            elif text.startswith("}}", cursor):
                end = cursor
                break
            cursor += 1
        if end < 0:
            break
        bodies.append(text[start:end])
        index = text.find("${{", end + 2)
    return bodies


def reads_base_ref(step):
    """Whether a step reads the base branch in an expression it runs, tests or passes on."""
    for field in BASE_REF_FIELDS:
        value = step.get(field)
        texts = value.values() if isinstance(value, dict) else (value,)
        for text in texts:
            text = str(text or "")
            bodies = (text,) if field == "if" else expression_bodies(text)
            if any(BASE_REF_READ.search(body) for body in bodies):
                return True
    return False


def pull_request_limit(limit):
    """The clause saying why an `if:` admits an event that is not a pull request, or None.

    The question has five parts: the `if:` names the pull request, every comparison against
    `github.event_name` is an equality against it, no disjunction wraps the comparison, no
    negation does, and no operator is taken of the bracketed comparison, since `(...) ==
    false` is the negation written another way. The answer is the finished clause both rules
    print after a subject of their own, so the two cannot word one fault two ways.
    """
    if ALERT_WIDENING in limit:
        return "holds a `||`, so the other side can admit the step"
    if ALERT_GUARD_NEGATION.search(limit):
        return "negates the comparison, so every event the brackets leave out runs it"
    if ALERT_GUARD_RESULT_COMPARISON.search(limit):
        return (
            "compares the bracketed comparison, so `== false` runs the step on every "
            "event the brackets leave out"
        )
    saw = False
    for match in ALERT_EVENT_COMPARISON.finditer(limit):
        named = (match.group("after") or match.group("before") or "").strip()
        named = named.strip("() ").strip()
        operator = match.group("op_after") or match.group("op_before")
        if operator != "==":
            return (
                f"compares github.event_name with {operator}, which admits every event "
                "the value leaves out"
            )
        if named not in ALERT_EVENT_ALLOWED:
            return (
                f"names {named} beside github.event_name, so an event that is not a "
                "pull request runs it"
            )
        saw = True
    if saw:
        return None
    return "never names a pull request"


def audit_invocation(script):
    """A command that hands `script` to an interpreter, not a line that names it.

    `python3.12 -u Tools/check-pins.py` passes, `echo Tools/check-pins.py` does not.
    """
    return re.compile(
        r"\bpython3?(?:\.\d+)?\b[^\n;&|]*\b" + re.escape(script) + r"\b"
    )


# A command that hands the pin script to an interpreter, for the pull-request review.
AUDIT_INVOCATION = audit_invocation(AUDIT_SCRIPT)
# The title a drill files under, in the audit whose drills reach the issue steps. It is
# declared here because the entry below names it and the rule that keeps a drill out of a
# real finding's issue reads it back; a second literal in the rule would be a second place
# to fix.
DRILL_TITLE = "AUDIT_DRILL_ISSUE"
# main-health's staged pass closes the drill's issue, and it carries an input of its own, so
# a body that promises a run "without the input" closes it names a run that may never come.
DRILL_PASS_CLAIM = "A run that passes closes this issue."
# A pass proves only its own checkout: an older run can finish after a newer one has
# already reported a failure, and a closer that closes there takes the newer report away.
# Every step that closes an issue therefore reads the newest run the issue names and closes
# only when that run is not newer than its own — main-health's four closing steps read the
# writer from the body's opening sentence without comments, while each audit's pass closer
# reads the body and the comments `github-actions[bot]` wrote, paged. `unread` is what goes
# wrong without the read, `unauthored` without limiting comments to the bot, `uncompared`
# without an id to compare against, and `unguarded` without the comparison itself.
NEWEST_RUN = {
    "unread": (
        "does not read the newest run the issue names, so it cannot tell a fault it "
        "repaired from one a newer run reported"
    ),
    "unauthored": (
        "reads comments from accounts other than `github-actions[bot]`, so a "
        "participant can steer the close with a comment of their own"
    ),
    "uncompared": (
        "compares the newest report with no id of its own, so the guard reads an empty "
        "value and every comparison against it fails"
    ),
    "unguarded": (
        "closes the issue without comparing that run with this one, so a run that "
        "finished after a newer revision reported takes that report away"
    ),
    "unpaged": (
        "reads the issue's comments with a call that does not page them, so a report "
        "past the first hundred comments is missed and the close takes that report away"
    ),
}
# The same ordering for the step that writes the issue: a run that finishes late must not
# replace a newer run's report, because the closer reads the run the body names as the
# newest report and could then close the issue over the newer failure.
NEWEST_REPORT = {
    "unread": (
        "does not read the run the issue body names, so it cannot tell whether a newer "
        "run already reported and replaces that report"
    ),
    "uncompared": (
        "compares the run the body names with no id of its own, so the guard reads an "
        "empty value and every numeric test against it fails"
    ),
    "unguarded": (
        "replaces the issue body without comparing the run it names with this one, so a "
        "delayed older run overwrites a newer run's report"
    ),
}
# An audit whose failure reports replace the issue body names the writer in the opening
# sentence, and the detail below it can name other run URLs. Only the opening line
# determines who wrote the body. Comments are not read: failure reports replace the body,
# so a participant's comment cannot veto an update or a close.
BODY_WRITER = (
    'reported=$(printf \'%s\\n\' "$body" | head -1 | '
    "grep -oE 'on run https?://[^ ]*actions/runs/[0-9]+' | "
    "grep -o 'actions/runs/[0-9]*' | awk -F/ '{print $NF}' || true)"
)
BODY_WRITER_KEPT = (
    'reported=$(printf \'%s\\n\' "$issue_body" | head -1 | '
    "grep -oE 'on run https?://[^ ]*actions/runs/[0-9]+' | "
    "grep -o 'actions/runs/[0-9]*' | awk -F/ '{print $NF}' || true)"
)
BODY_WRITER_FORMS = (BODY_WRITER, BODY_WRITER_KEPT)
# The scheduled audits: each asks GitHub what it stores, nothing gates on any of them, so
# each must keep its triggers, its timeout, its token, its command and — since a red
# scheduled row is read by nobody — one issue that its failures open, refresh and close.
# The rule is the same for both; only the phrases that name what is audited differ, so
# a failure in either workflow reports its own subject rather than the other's.
SCHEDULED_AUDITS = (
    {
        "workflow": AUDIT_WORKFLOW,
        "script": AUDIT_SCRIPT,
        "request": "lookup",
        "missing": (
            "nothing would audit a pin against the release its comment names, and every "
            "run would stay green"
        ),
        "unscheduled": (
            "a moved tag goes unnoticed until the next merge to `main` or a hand "
            "dispatch"
        ),
        "not_daily": "so a tag that moved could go unnoticed until the next run",
        "undispatched": (
            "a moved tag goes unnoticed until the next scheduled run or a merge to "
            "`main`"
        ),
        "nopush": (
            "so merges would not refresh it and the watchdog in `Validate` would go red "
            "on a slot GitHub dropped"
        ),
        "no_token": (
            "so the lookups use the unauthenticated quota and every pin reports HTTP "
            "403, which reads like a stale pin"
        ),
        "unchecked": "the job audits nothing and every pin would go unchecked",
        "resolves": "every pin resolves",
        "summary": "audits every pin daily, on a merge to `main` and on demand",
        # How a later failure is reported on the issue the first one filed: `edit` replaces
        # the body, so it always reads as the current state, and `comment` keeps what the
        # earlier runs found. The two reasons are what the rule prints when that form goes
        # missing, and when the other one is there beside it.
        "refresh": "edit",
        "unrefreshed": (
            "so the issue body would keep the first failure's wording while the pins "
            "moved under it"
        ),
        "restacked": (
            "so the body that names the pins which do not resolve now is buried under "
            "one comment per failing run"
        ),
        # The step replaces the open body on every failing run, even when the findings it
        # quotes are the same: the body names the run that wrote it, and the closer reads
        # the newest run the issue names, so a body left alone would keep an older run's
        # URL as the newest report and a passing run could close the issue over a newer
        # failure. One issue, and no comment per run.
        # The dispatch-only drill, for the issue steps a passing run never reaches. `input`
        # is what a dispatch sets, `marker` identifies the step that writes the canned
        # failure, `log` is the file the reporter reads, and `claim` is the wording the
        # reporter prints for a real failure — which a drill must never be filed under.
        #
        # The drill is held out of the finding's issue for the same reason main-health's is:
        # the reporter above is the step a fault reaches, so a drill that shared its title
        # would comment canned output into the thread a real finding lives in.
        "drill_issue": {
            "title": DRILL_TITLE,
            "never": (
                "a drill would replace the body a real finding is reported in with its "
                "canned output"
            ),
        },
        # The pass closes only an issue no newer run has written on, so an older run that
        # finishes late cannot take a newer report away.
        "newest": NEWEST_RUN,
        # The reporter also keeps the newest run's report: a delayed older failure must not
        # replace a newer run's body, which would let the closer read the older run as the
        # newest report and close over the newer failure.
        "newest_reporter": NEWEST_REPORT,
        "writer_forms": BODY_WRITER_FORMS,
        "drill": {
            "input": "simulate_failure",
            "marker": "canned pin-audit drill",
            "log": "pin-audit.log",
            "claim": "pin audit failed",
        },
    },
    {
        "workflow": RULESET_AUDIT_WORKFLOW,
        "script": RULESET_AUDIT_SCRIPT,
        "request": "read",
        "missing": (
            "nothing would audit the ruleset that makes the required checks block, and "
            "every run would stay green"
        ),
        "unscheduled": (
            "a drifted ruleset goes unnoticed until the next merge to `main` or a "
            "hand dispatch"
        ),
        "not_daily": "so a ruleset that drifted could go unnoticed until the next run",
        "undispatched": (
            "a drifted ruleset goes unnoticed until the next scheduled run or a merge "
            "to `main`"
        ),
        "nopush": (
            "so merges would not refresh it and the watchdog in `Validate` would go red "
            "on a slot GitHub dropped"
        ),
        "no_token": (
            "so the reads share the unauthenticated quota and a refused read looks like "
            "a missing ruleset"
        ),
        "unchecked": "the job audits nothing and the stored ruleset would go unchecked",
        "resolves": "the stored ruleset matches",
        "summary": "audits the stored ruleset daily, on a merge to `main` and on demand",
        # As for the pin audit: the body is replaced, so the issue names the stored ruleset
        # as this run read it rather than the drift that filed it.
        "refresh": "edit",
        "unrefreshed": (
            "so the issue body would keep the drift that filed it while the stored "
            "ruleset moved under it"
        ),
        "restacked": (
            "so the body that names the drift this run read is buried under one comment "
            "per failing run"
        ),
        # The dispatch-only drill for the issue steps, which a passing run never reaches: a
        # real drift is the wrong way to try them, since un-requiring a check reopens merges
        # to `main`. `input` is what a dispatch sets, `marker` is what identifies the step
        # that writes the canned failure, and `log` is the file the reporter reads, which
        # the drill must write so the issue carries its line instead of "no output".
        #
        # All five drills share the reporter a fault reaches, so all five are held out of
        # the finding's issue: one that was not would comment canned output into the thread
        # a real drift lives in, which is the record someone repairs from.
        "drill_issue": {
            "title": DRILL_TITLE,
            "never": (
                "a drill would replace the body a real finding is reported in with its "
                "canned output"
            ),
        },
        # The pass closes only an issue no newer run has written on, so an older run that
        # finishes late cannot take a newer report away.
        "newest": NEWEST_RUN,
        # The reporter and every other step that rewrites the open body keep the newest
        # report: an older run that finishes late must not replace a newer one.
        "newest_reporter": NEWEST_REPORT,
        "writer_forms": BODY_WRITER_FORMS,
        "drill": {
            "input": "simulate_failure",
            "marker": "canned ruleset-audit drill",
            "log": "ruleset-audit.log",
            "claim": "ruleset audit failed",
            "never": "the issue steps are never exercised",
            # The issue body is composed in a Tools script rather than in the step, so the
            # branches a dispatch is the only way to reach on real GitHub are still run on
            # every `Tools/run-tests.py`: `script` is the body, `test` the self-test that
            # feeds it a fake log per shape. `branch` is the shell test that selects the
            # branch the failure drill reaches, and `honest` the sentence that branch
            # prints; the drills below carry the same pair, and the drift drill's branch is
            # inside the wording the claim above prints, so its sentence cannot sit beside
            # that wording instead of in it.
            "branch": '[ "$simulate_failure" = true ]',
            "honest": "was drilled on run",
            "body": {
                "script": "Tools/ruleset-audit-issue.sh",
                "test": "Tools/test_ruleset_audit_issue.py",
                # The sentence the step writes itself when a failed checkout left no
                # script to run; the rule holds it in place in the step.
                "fallback": "the checkout, or the workflow itself",
            },
            # A second drill writes a failure shaped like a drift finding, so the branch
            # that reports a real drift runs on a real dispatch too: the first drill never
            # reaches it, since its issue must not read as a fault at all. `marker`
            # identifies its step, `log` is the same log, and `honest` is the sentence its
            # issue still opens with. The reporter must print that sentence after the
            # claim above rather than instead of it, because a branch of its own would
            # skip the wording this drill exists to exercise.
            "drift": {
                "input": "simulate_drift",
                "marker": "canned ruleset-audit drift",
                "never": "the branch that reports a real drift is never exercised",
                "log": "ruleset-audit.log",
                "honest": "was drilled with drift-shaped output",
                # The branch this drill reaches is the one that prints the claim above.
                # That wording alone cannot locate it: the two branches before it open with
                # the same sentence and go on to say what stopped, so `branch` is the count
                # phrase only the real-failure wording prints.
                "branch": "ruleset check(s) failed",
            },
            # The last two drills reach the reporter's remaining branches, and each is held
            # to the shape that reaches its own: the first must leave no log, the second a
            # log with no `FAIL: ` line. `branch` is the shell test that selects the branch
            # the drill is for, so `honest` is required inside that branch rather than
            # anywhere in the reporter. `never` names what goes unexercised without it, and
            # `what` names the drill in a failure message.
            "shapes": {
                "silence": {
                    "input": "simulate_silence",
                    "marker": "canned ruleset-audit silence",
                    "what": "silence drill",
                    "never": "the branch for a run that left no log at all is never exercised",
                    "honest": "was drilled with no audit log at all",
                    "branch": '[ -z "$output" ]',
                    "log": "ruleset-audit.log",
                    "writes_log": False,
                },
                "traceback": {
                    "input": "simulate_traceback",
                    "marker": "canned ruleset-audit traceback",
                    "what": "traceback drill",
                    "never": (
                        "the branch for a run whose output named no check is never "
                        "exercised"
                    ),
                    "honest": "was drilled with traceback output",
                    "branch": '"$count" = \'0\'',
                    "log": "ruleset-audit.log",
                    "writes_log": True,
                },
            },
        },
    },
    {
        "workflow": MAIN_HEALTH_WORKFLOW,
        "script": MAIN_HEALTH_SCRIPT,
        "request": "read",
        "missing": (
            "nothing would judge the checks required on `main` against its tip, and a red "
            "`main` would sit there until a reader of the Actions tab noticed"
        ),
        "unscheduled": (
            "a red tip goes unnoticed until the next merge to `main` or a hand "
            "dispatch"
        ),
        "not_daily": "so a red tip could go unnoticed until the next run",
        "undispatched": (
            "a red tip goes unnoticed until the next scheduled run or a merge to "
            "`main`"
        ),
        "nopush": (
            "so merges would not judge the new tip and the watchdog in `Validate` would "
            "go red on a slot GitHub dropped"
        ),
        "no_token": (
            "so the reads share the unauthenticated quota and a refused read looks like "
            "`main` having no checks at all"
        ),
        "unchecked": "the job judges nothing and the tip of `main` would go unchecked",
        "resolves": "the tip of `main` is green",
        "summary": (
            "judges every check required on `main` against its tip, on a merge to `main` "
            "and on demand; its header dates the cron, and check-audit-runs.py prints its "
            "scheduled runs"
        ),
        # The busiest audit, run by every merge, so a comment per failing run would pile
        # dozens a day over a body that already said the same thing: it replaces the
        # body instead, and the issue always reads as the current state of `main`.
        "refresh": "edit",
        "unrefreshed": (
            "so the issue body would keep the first failure's wording while the tip changed "
            "under it"
        ),
        "restacked": (
            "so a red `main` stacks one comment per run — dozens a day at the rate merges run "
            "it — over a body that already says the same thing"
        ),
        # The dispatch-only drill, for the issue steps a passing run never reaches: a red
        # `main` is not something to stage. `input` is what a dispatch sets, `marker`
        # identifies the step that writes the canned failure, `log` is the file the
        # reporter reads, and `claim` is the wording the reporter prints for a real
        # failure, which a drill must never be filed under.
        "drill": {
            "input": "simulate_failure",
            "marker": "canned main-health drill",
            "log": "main-health.log",
            "claim": "main health audit failed",
            # The issue body is composed in a Tools script rather than in the step, so the
            # branches a dispatch is the only way to reach on real GitHub are still run on
            # every `Tools/run-tests.py`: `script` is the body, `test` the self-test that
            # feeds it a fake log per shape. `branch` is the shell test that selects the
            # branch the failure drill reaches, and `honest` the sentence that branch
            # prints; the drift drill carries the same pair.
            "branch": '[ "$simulate_failure" = true ]',
            "honest": "was drilled on run",
            "body": {
                "script": "Tools/main-health-issue.sh",
                "test": "Tools/test_main_health_issue.py",
                # The sentence the step writes itself when a failed checkout left no
                # script to run; the rule holds it in place in the step.
                "fallback": "the checkout, or the workflow itself",
            },
            # A second drill writes a failure shaped like a finding, so the branch that
            # reports a check red on the tip — and the closing text it carries — runs on a
            # real dispatch too: the first drill's issue must not read as a fault, so it
            # never reaches that branch. `honest` is the sentence its issue still opens
            # with, printed inside the claim rather than instead of it, because a branch of
            # its own would skip the wording this drill exists to exercise.
            "drift": {
                "input": "simulate_drift",
                "marker": "canned main-health drift",
                "never": "the branch that reports a finding on the tip is never exercised",
                "log": "main-health.log",
                "honest": "was drilled with a check-shaped failure",
                # The two branches before the real one open with the same sentence a finding
                # does, so `claim` alone would find the first of those and read a guard
                # sitting before the branch this drill reaches as one after it. The count
                # phrase is only in the branch that reports a finding, and it is both the
                # anchor the ordering is judged against and the text `branch` selects.
                "anchor": "problem(s) with the tip of main",
                "branch": "problem(s) with the tip of main",
            },
            # The closer's weaker sentence needs a state a settled `main` cannot produce on
            # demand: a passing run while a required context is still queued or has no run
            # at all. So the third drill stages it after the audit, and every way that can
            # go wrong is silent: a staged state a schedule can reach closes an issue on a
            # judgment nobody made, one that fails the job never lets the closer run, one
            # that writes another file or a complete state leaves the stronger sentence as
            # the one that runs, one placed before the audit has its log overwritten by the
            # tip's real judgment, and a closer without the honest sentence files a staged
            # pass as one it judged.
            "partial": {
                "input": "simulate_partial",
                "marker": "canned main-health partial",
                "log": "main-health.log",
                "honest": "was drilled with simulate_partial",
                "never": "the closer's weaker sentence is never exercised",
            },
            # The deadline step has two outcomes a settled `main` does not produce: an
            # escalation that files one issue, and a walk cut short, whose silence must
            # leave that issue open. Two staged drills reach them: `file` writes one
            # `escalate: ` line so the step files, and `cut` writes one `walk: incomplete`
            # line and no escalation, so the step must keep the issue open. Each is silent
            # in its own way: dropped, that arm runs only on a real deadline; gated on
            # nothing, every run files or holds a deadline issue no check earned; failing
            # the job, the step that reads the log never runs; writing no log or no line,
            # the step reads the audit's own verdict; staged before the audit, the tip's
            # judgment overwrites it. `title` is the drill's own issue, because a staged
            # escalation under the real title would read as a check past its deadline that
            # no push repairs, and the `cut` run would leave that finding open.
            "deadline": {
                "title": "DEADLINE_DRILL_ISSUE",
                "never": (
                    "the deadline step's filing and its cut-walk guard are only ever "
                    "reached by a real deadline"
                ),
                "file": {
                    "input": "simulate_escalation",
                    "marker": "canned main-health escalation",
                    "log": "main-health.log",
                    "line": "escalate: ",
                    "never": "the step that files a deadline issue is never exercised",
                },
                "cut": {
                    "input": "simulate_cut_walk",
                    "marker": "canned main-health cut walk",
                    "log": "main-health.log",
                    "line": "walk: incomplete",
                    "never": (
                        "the guard that keeps the deadline issue open is never exercised"
                    ),
                },
            },
        },
        # A drill exercises the issue steps rather than a fault, so it files and closes an
        # issue of its own. With one title for both, a drill run while `main` was red
        # replaced the body of the issue a real finding was filed in, and the staged pass
        # that followed closed it: the two titles are what keeps the drill out of the report.
        "drill_issue": {
            "title": DRILL_TITLE,
            "closer": "simulate_partial",
            "never": (
                "a drill would rewrite the body of the issue a real finding was filed in, "
                "and a staged pass would close it"
            ),
        },
        # The pass closes only an issue no newer run has written on, so an older run that
        # finishes late cannot take a newer report away. Every step of this audit that
        # closes an issue reads it the same way.
        "newest": NEWEST_RUN,
        # Main-health reads the writer from the body's opening sentence only: its quoted
        # details can contain other run URLs, and comments must not veto an update.
        "writer_forms": BODY_WRITER_FORMS,
        # Every main-health closer reads the same opening sentence, not comments, so a
        # quoted check-run URL or a participant comment cannot veto a close.
        "closer_writer_forms": BODY_WRITER_FORMS,
        # The auxiliary issue steps look up their own titles, not $AUDIT_ISSUE.
        "close_titles": {
            "File one issue for a non-required check past its deadline": "DEADLINE_ISSUE",
            "File one issue for a head with no Actions run": "PR_RUNS_ISSUE",
            "File or close the dispatcher issue": "DISPATCH_ISSUE",
        },
        # Every step that rewrites an open body keeps the newest report too: the health
        # reporter, the deadline escalation, the pull-request issue and the dispatcher.
        "newest_reporter": NEWEST_REPORT,
        # What the closer may say. A passing run has not necessarily judged every check:
        # the grace window lets it exit 0 with a required context still queued or not
        # reported at all, so "every required check passed" is only true when the audit's
        # own last line says it judged them all. `state` is the branch that selects the
        # stronger sentence, `log` the file that state is read from, and `never` names what
        # goes wrong when the stronger sentence escapes that branch.
        # The deadline a check nobody requires is given: past it the audit prints one
        # `escalate: ` line instead of the notice, and this step turns those lines into one
        # issue. `marker` is the prefix the audit prints, `log` the file the step reads,
        # `title` the job variable naming the issue, and `never` what is lost when the step
        # is dropped: the deadline becomes a log line nobody reads.
        "escalation": {
            "marker": "escalate: ",
            "walk": "walk: ",
            "log": "main-health.log",
            "title": "DEADLINE_ISSUE",
            # The title a staged deadline drill files under, and the inputs its branch
            # reads. A drill's escalation must not be filed under the real title, or it
            # reads as a check past its deadline nobody can repair.
            "drill_title": "DEADLINE_DRILL_ISSUE",
            "drill_inputs": ("simulate_escalation", "simulate_cut_walk"),
            "never": (
                "a check red past its deadline would be reported nowhere but a log line "
                "nobody reads"
            ),
        },
        "closer": {
            "log": "main-health.log",
            "state": '"$state" = \'complete\'',
            "complete": "so every required check on the tip of main passed",
            "partial": (
                "no required check on the tip of main had concluded in a failure state"
            ),
            "never": (
                "a run that passed with a required check still pending or missing inside "
                "the grace window would claim every required check passed"
            ),
        },
    },
    {
        "workflow": VERIFY_AUDIT_WORKFLOW,
        "script": VERIFY_AUDIT_SCRIPT,
        "request": "read",
        "missing": (
            "nothing would read back what `release.yml`'s dispatch started, and a release "
            "whose verifier run was refused, red, or never asked would stay live with the "
            "bytes nobody checked"
        ),
        "unscheduled": (
            "a release that ships unverified goes unnoticed until the next merge to "
            "`main` or a hand dispatch"
        ),
        "not_daily": (
            "so a release could ship unverified and go unnoticed until the next run"
        ),
        "undispatched": (
            "a release that ships unverified goes unnoticed until the next scheduled "
            "run or a merge to `main`"
        ),
        "nopush": (
            "so merges would not refresh it and the watchdog in `Validate` would go red "
            "on a slot GitHub dropped"
        ),
        "no_token": (
            "so the reads share the unauthenticated quota and a refused read looks like a "
            "release with no verification behind it"
        ),
        "unchecked": (
            "the job reads nothing and every published release would go unread"
        ),
        "resolves": "every published release has a green verification",
        "summary": (
            "reads every published release back for a green verification, daily, on a merge "
            "to `main` and on demand"
        ),
        # A few runs a day, not one per merge, and the body is replaced all the same: a
        # release published after the issue was filed is named in the body rather than in
        # a comment below it.
        "refresh": "edit",
        "unrefreshed": (
            "so the issue body would keep the release that filed it while others were "
            "published unverified"
        ),
        "restacked": (
            "so the body that names every release without a green verification is buried "
            "under one comment per failing run"
        ),
        # The dispatch-only drill, for the issue steps a passing run never reaches: a real
        # unverified release is the wrong way to try them, since publishing one to exercise
        # the reporter would ship exactly the bytes this audit exists to find unchecked.
        #
        # The drill is held out of the finding's issue for the same reason main-health's is:
        # the reporter above is the step a fault reaches, so a drill that shared its title
        # would comment canned output into the thread a real finding lives in.
        "drill_issue": {
            "title": DRILL_TITLE,
            "never": (
                "a drill would replace the body a real finding is reported in with its "
                "canned output"
            ),
        },
        # The pass closes only an issue no newer run has written on, so an older run that
        # finishes late cannot take a newer report away.
        "newest": NEWEST_RUN,
        # The reporter and every other step that rewrites the open body keep the newest
        # report: an older run that finishes late must not replace a newer one.
        "newest_reporter": NEWEST_REPORT,
        "writer_forms": BODY_WRITER_FORMS,
        "drill": {
            "input": "simulate_failure",
            "marker": "canned verify-release-audit drill",
            "log": "verify-release-audit.log",
            "claim": "verify release audit failed",
        },
    },
    {
        "workflow": KEY_AUDIT_WORKFLOW,
        "script": KEY_AUDIT_SCRIPT,
        "request": "read",
        "missing": (
            "nothing would read the workflow schema, and every key set here could fall "
            "behind GitHub while every run stayed green"
        ),
        "unscheduled": (
            "a key GitHub added goes unnoticed until the next merge to `main` or a "
            "hand dispatch"
        ),
        "not_daily": "so a key added by GitHub could go unnoticed until the next run",
        "undispatched": (
            "a key GitHub added goes unnoticed until the next scheduled run or a merge "
            "to `main`"
        ),
        "nopush": (
            "so merges would not refresh it and the watchdog in `Validate` would go red "
            "on a slot GitHub dropped"
        ),
        "no_token": (
            "so the one request shares the unauthenticated quota and a refused read "
            "looks like a schema that moved"
        ),
        "unchecked": "the job audits nothing and every key set would go unchecked",
        "resolves": "every key the schema lists is one the rule reads",
        "summary": "audits the four key sets daily, on a merge to `main` and on demand",
        # As for the pin audit: a comment per failure keeps the earlier findings.
        "refresh": "comment",
        "unrefreshed": (
            "every later failure would stack another issue instead of being reported "
            "where the first one is"
        ),
        "restacked": (
            "so the issue body is replaced and the record of the failures before this run "
            "is lost"
        ),
        # The dispatch-only drill for the issue steps, which a passing run never reaches: a
        # key the rule lacks is the fault itself, so it is not a thing to stage. The
        # markers are the pin audit's, under this audit's own names.
        "drill_issue": {
            "title": DRILL_TITLE,
            "never": (
                "a drill would comment its canned body onto the issue a real finding is "
                "reported in"
            ),
        },
        # The pass closes only an issue no newer run has written on, so an older run that
        # finishes late cannot take a newer report away.
        "newest": NEWEST_RUN,
        "drill": {
            "input": "simulate_failure",
            "marker": "canned key-audit drill",
            "log": "key-audit.log",
            "claim": "key audit failed",
        },
    },
)
# The workflow that repairs a stale audit, and the one place the flag that dispatches may
# appear. `ci.yml` is required on every pull request and runs for any branch anyone pushes,
# so it asks the watchdog's question and does not act on the answer: the write lives on a
# hand dispatch instead.
DISPATCH_WORKFLOW = "dispatch-stale-audits.yml"
DISPATCH_SCRIPT = "Tools/check-audit-runs.py"
DISPATCH_FLAG = "--dispatch-stale"
# The hand dispatch's one input, and the flag it has to reach the script through. A press
# that cannot lower the bound only ever judges what the watchdog already called fresh, so
# the dedupe lookup and the dispatch POST — the two requests this workflow exists for — are
# never exercised on GitHub; the default is the watchdog's own bound, which is why the
# input has to be read from the dispatch rather than written into the command.
DISPATCH_INPUT = "max_age_hours"
DISPATCH_INPUT_USE = re.compile(r"\$\{\{\s*inputs\." + DISPATCH_INPUT + r"\s*\}\}")
DISPATCH_BOUND_FLAG = "--max-age-hours"
DISPATCH_BOUND_VAR = "MAX_AGE_HOURS"
# The script's own default, read from its declaration rather than kept as a second copy
# here: a dispatch defaulting to anything else would judge a press that passes no value by
# a different bound than the line that sent the reader here, and two literals drift in
# silence. Matched whole and parsed as a number, so `36` and `36.0` are the same bound.
DISPATCH_BOUND_DECL = re.compile(
    r"^MAX_AGE_HOURS\s*=\s*([0-9]+(?:\.[0-9]+)?)\s*$", re.MULTILINE
)
# The group every press shares. It is the one group in the repository not keyed on
# `github.run_id`, on purpose: two presses have to take turns for the dedupe lookup to see
# the runs the first one started.
DISPATCH_GROUP = "dispatch-stale-audits"
# The job's own token, which is what lifts the unauthenticated API quota.
AUDIT_TOKEN = "${{ secrets.GITHUB_TOKEN }}"
# Both issue steps find the issue by this title, so it lives in one job-level variable and
# the rule holds each step to reading `$AUDIT_ISSUE` rather than keeping its own copy.
AUDIT_TITLE = "AUDIT_ISSUE"
AUDIT_TITLE_USE = re.compile(r"\$\{?" + AUDIT_TITLE + r"\b")
# The file a reporter hands `gh` with `--body-file`. The step has to write it first: a
# name nothing writes, or one written only after the post, makes the post fail, so the
# failure files no issue at all.
BODY_FILE_USE = re.compile(r"--body-file[=\s]+[\"']?([^\s\"']+)")
# A `set` command, which is the only thing that can change either setting by hand.
SET_COMMAND = re.compile(r"^\s*set\s")
# `set -o pipefail` (or `set -euo pipefail`) on a line of code, which is what makes a
# failing pipeline member the step's own failure. Matched against a line with everything
# but its code blanked out, so one quoted, commented or written into a here-document is
# text and not a setting.
PIPEFAIL_SET = re.compile(r"^\s*set\s+[^\n]*\bpipefail\b", re.MULTILINE)
# The `errexit` a `set` or a shell string asks for: `-e`, `-eu`, `-euo pipefail`,
# `-o errexit` and `--errexit` all stop the script at a failed command.
ERREXIT = re.compile(r"(?:^|\s)(?:-[A-Za-z]*e[A-Za-z]*|-o\s+errexit|--errexit)\b")
# The one lookup both issue steps make, pinned whole rather than parsed. `gh issue list`
# answers with the 30 newest issues unless it is told otherwise, newest first, so the audit
# issue — open since the first failure — is the first to fall off that page as a list fills:
# a lookup that reads it misses the issue, and the step then files a second one, or closes
# nothing, while exiting 0. It also returns newest first, so matching issue numbers are
# sorted ascending before `head -1`: an older open copy is the one updated or closed, not
# a newer duplicate. The limit is the command's own and far past any list this repository
# is likely to hold. The line is pinned instead of searched for, because a rule
# that stripped comments and split commands read prose as code; here every line of a step
# that names the command must be this line, so a comment cannot stand in for it and a second
# lookup is never covered by the first one's arguments. The lookup also takes the author:
# the GitHub Actions app renders in `gh issue list` as `app/github-actions`,
# `github-actions[bot]` or `github-actions`, and a participant can file an issue with the
# audit's own title, so a title alone would hand that issue the report — or close it as the
# audit's. The author is part of the pinned line, so a step that reads the title alone does
# not carry the lookup the rule judged.
ISSUE_LOOKUP = (
    "number=$(gh issue list --state open --limit 1000 --json number,title,author "
    '--jq ".[] | select(.title == \\"$AUDIT_ISSUE\\" and '
    '(.author.login == \\"app/github-actions\\" or '
    '.author.login == \\"github-actions[bot]\\" or '
    '.author.login == \\"github-actions\\")) | .number" | head -1)'
)
# Release tags come from event data, so encode the title before passing it to jq.
VERIFY_ISSUE_TITLE = """issue_title=$(jq -cn --arg title "$AUDIT_ISSUE" '$title')"""
VERIFY_ISSUE_LOOKUP = ISSUE_LOOKUP.replace(r'\"$AUDIT_ISSUE\"', '$issue_title')


def issue_lookup_for(title):
    """The pinned lookup with `$title` in place of `$AUDIT_ISSUE`."""
    return ISSUE_LOOKUP.replace(r'\"$AUDIT_ISSUE\"', r'\"$' + title + r'\"')
# The author logins the audit's bot renders as in `gh issue list`. A participant can file
# an issue with the audit's own title, so a lookup that reads the title alone can write to
# that issue or close it as the audit's. Every lookup that names an audit issue carries
# this test.
ISSUE_AUTHOR = (
    '.author.login == \\"app/github-actions\\" or '
    '.author.login == \\"github-actions[bot]\\" or '
    '.author.login == \\"github-actions\\"'
)
# The key audit reports each later failure as a bot-authored comment, so its closer must
# read the newest run the body and those comments name. The query keeps only bot comments,
# so a participant cannot veto a close by quoting a higher run id. The read and the guard
# it feeds are pinned whole, because a closer that dropped either would close a report it
# never read.
ISSUE_LAST_RUN = (
    "reported=$(printf '%s\\n%s\\n' \"$body\" \"$comments\" | grep -o "
    "'actions/runs/[0-9]*' | awk -F/ '{n=$NF; sub(/^0+/, \"\", n); "
    "if (n != \"\" && length(n) <= 18) print n}' | sort -n | tail -1 || true)"
)
ISSUE_LAST_RUN_FORMS = (ISSUE_LAST_RUN,)
BOT_COMMENT_FILTER = (
    'select(.user.login == "github-actions[bot]" or '
    '.user.login == "app/github-actions")'
)
# The id that guard compares against, kept in a shell variable: compared as the expression
# itself, the value is what shellcheck reads as an invalid number, and an unquoted expansion
# there is the one place the step could compare the wrong thing.
ISSUE_RUN_ID = "run_id=${{ github.run_id }}"
# The guard compares digit strings by length first, then lexicographically when the lengths
# match: this is exact numeric order for any size, so an out-of-range value cannot make
# `[ -gt ]` fail inside the condition and fall through to the close branch.
ISSUE_NEWER_REPORT = (
    'if [ -n "$reported" ] && { [ "${#reported}" -gt "${#run_id}" ] || '
    '{ [ "${#reported}" -eq "${#run_id}" ] && [[ "$reported" > "$run_id" ]]; }; }; then'
)
# The pins every closer carries for the newest-run guard, with the NEWEST_RUN key naming
# what goes wrong without each one. Shared by the verifier's closer and each audit's, so
# the two rules cannot drift apart.
NEWEST_RUN_PINS = (
    ((ISSUE_RUN_ID,), "uncompared"),
    ((ISSUE_NEWER_REPORT,), "unguarded"),
)


def carries(script, form):
    """True when `form` is in `script` as a whole variable name, not the tail of a longer
    one: `comments=$(...)` is not found inside `issue_comments=$(...)`."""
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(form), script) is not None


def newest_run_problems(script, newest, who, writer_forms=ISSUE_LAST_RUN_FORMS):
    """What a closer lacks from the newest-report guard, in pin order."""
    problems = []
    if any(form in BODY_WRITER_FORMS for form in writer_forms):
        # An opener that reads the writer from the opening sentence needs no comments
        # read: quoted check-run links and participant comments cannot steer the guard.
        if not any(carries(script, form) for form in writer_forms):
            problems.append(f"{who} {newest['unread']}")
    else:
        reads = [
            (paged, authored)
            for read, paged, authored in NEWEST_RUN_READS
            if carries(script, read)
        ]
        if reads:
            paged_missing = any(
                not any(carries(script, form) for form in paged) for paged, _ in reads
            )
            authored_missing = any(
                not carries(script, authored) for _, authored in reads
            )
        else:
            # With no read line, `unread` names the fault; still accept either variable's
            # comments read so the comments pins do not repeat it.
            problems.append(f"{who} {newest['unread']}")
            paged_missing = not any(
                carries(script, form)
                for _, paged, _ in NEWEST_RUN_READS
                for form in paged
            )
            authored_missing = not any(
                carries(script, authored) for _, _, authored in NEWEST_RUN_READS
            )
        if paged_missing:
            problems.append(f"{who} {newest['unpaged']}")
        if authored_missing:
            problems.append(f"{who} {newest['unauthored']}")
    for forms, key in NEWEST_RUN_PINS:
        if not any(form in lines for form in forms):
            problems.append(f"{who} {newest[key]}")
    return problems


def close_path_problems(
    script, lookups=(ISSUE_LOOKUP,), writer_forms=ISSUE_LAST_RUN_FORMS
):
    """What each `gh issue close` path lacks before it closes an issue."""
    lookup_positions = sorted(
        match.start()
        for form in lookups
        for match in re.finditer(re.escape(form), script)
    )
    if not lookup_positions:
        if any(
            ISSUE_CLOSE_COMMAND in line and not line.lstrip().startswith("#")
            for line in script.splitlines()
        ):
            return [
                "closes an issue without the pinned lookup, so its close path cannot be "
                "checked"
            ]
        return []
    problems = []
    offset = 0
    for line in script.splitlines(keepends=True):
        if ISSUE_CLOSE_COMMAND in line and not line.lstrip().startswith("#"):
            at = offset + line.find(ISSUE_CLOSE_COMMAND)
            earlier = [p for p in lookup_positions if p < at]
            if not earlier:
                if ISSUE_LIST_COMMAND in script[:at]:
                    problems.append(
                        "closes an issue without the pinned lookup before it, so its close "
                        "path cannot be checked"
                    )
                else:
                    problems.append(
                        "closes an issue before looking it up, so it can close an issue it never read"
                    )
            else:
                guard_positions = [
                    earlier[-1] + match.start()
                    for match in re.finditer(
                        re.escape(ISSUE_NEWER_REPORT), script[earlier[-1] : at]
                    )
                ]
                if not guard_positions:
                    problems.append(
                        "closes an issue without comparing the newest report with this run before "
                        "closing, so a delayed older run can close over a newer report"
                    )
                else:
                    guard_at = None
                    for candidate in guard_positions:
                        span = branch_tail_at(script, candidate)
                        if span is not None and span[0] <= at < span[1]:
                            guard_at = candidate
                            break
                    if guard_at is None:
                        problems.append(
                            "closes an issue outside the branch that keeps a newer report, "
                            "so a delayed older run can close over a newer report"
                        )
                    else:
                        path_start = enclosing_branch_start(script, guard_at)
                        path_between = script[max(path_start, earlier[-1]) : guard_at]
                        read_runs = executable_read_runs(path_between) > 0
                        body = executable_body_read(path_between)
                        reported = executable_assignment(path_between, "reported")
                        if any(form in BODY_WRITER_FORMS for form in writer_forms):
                            inline = body and reported
                        else:
                            comments = executable_comments_read(path_between)
                            inline = body and comments and reported
                        if not (read_runs or inline):
                            problems.append(
                                "closes an issue without reading its report after the lookup, so a newer "
                                "report can be missed"
                            )
        offset += len(line)
    return problems


# The cap a reporter that writes its own body applies to what it quotes, pinned as the three
# lines it is. `Tools/cap-issue-body.sh` keeps the first lines of the output, each cut to a
# width, and says what it left out, because a body past 65,536 characters is refused with a
# 422 and `gh issue create` then files nothing at all. The guard is part of the pin: a
# failed checkout leaves no script, and the step that reports that failure must still file a
# body. The ruleset and main-health audits' bodies are composed in
# `Tools/ruleset-audit-issue.sh`
# and `Tools/main-health-issue.sh`, which apply the same cap, and their self-tests hold them
# there.
ISSUE_CAP = "Tools/cap-issue-body.sh"
ISSUE_CAP_LINES = (
    f"if [ -f {ISSUE_CAP} ]; then",
    f"""detail=$(printf '%s\\n' "$detail" | sh {ISSUE_CAP})""",
    "fi",
)
# An open body that is replaced names the findings of the run that replaced it, and the
# opening line carries that run's URL. Every newer failure must replace the body, even
# when the findings match, because the body names the run that wrote it and the closer
# reads that run id: a comparison that skips the edit leaves an older run id in the body
# and lets a delayed passing run close the issue over a newer failure.
ISSUE_BODY_READ = "body=$(gh issue view \"$number\" --json body --jq '.body')"
ISSUE_OPEN_BODY = "open=$(printf '%s\\n' \"$body\" | sed -n 's/^    //p')"
ISSUE_BODY_DIFFERS = 'if [ "$open" != "$findings" ]; then'
# Any comparison of the open body's bullets with this run's list that wraps the body
# edit skips the refresh when the two match: `$open` against `$findings`, `$list` or
# another shell variable. An equivalent comparison written another way can pass, but
# every newer failure must still replace the body so the stored run id advances.
ISSUE_REFRESH_COMPARISON = re.compile(
    r'if \[ "\$open" != "\$[A-Za-z_][A-Za-z0-9_]*" \]; then'
)


def skips_body_update(script, edit_form):
    """Whether a comparison of the open body's bullets wraps `edit_form`."""
    for match in ISSUE_REFRESH_COMPARISON.finditer(script):
        line_start = script.rfind("\n", 0, match.start()) + 1
        body = branch_body(script[line_start:], match.group(0))
        if body is not None and edit_form in body:
            return True
    return False


def branch_bodies(script, marker):
    """Every branch body whose header names `marker`, in the order they are written.

    `branch_body` answers for the first such branch, which is all a rule needs when a step
    names an input once. A step that names it twice — the closer chooses the drill's title
    in one branch and prefixes the drilled comment in another — has to be held in both, or
    a sentence dropped from the second would pass on the strength of the first.
    """
    bodies = []
    at = script.find(marker)
    while at >= 0:
        body = branch_body(script[at:], marker)
        if body is not None:
            bodies.append(body)
        at = script.find(marker, at + 1)
    return bodies


def branch_body(script, marker):
    """The lines of the reporter branch that holds `marker`, or None.

    A branch of the reporter's `if`/`elif`/`else` chain ends at the next `elif`, `else` or
    `fi` written at the chain's own indentation — not at the marker's, which is inside the
    branch and so one level deeper. The chain's indentation is the marker line's when the
    marker is the branch header itself, and otherwise the indentation of the nearest header
    above it: a guard inside the branch writes its own `fi` at the branch's indentation, so
    ending at the marker's indentation would cut the branch off at that guard and let a
    sentence left after it pass. That is what lets a rule require a sentence *inside* one
    branch rather than anywhere in the reporter: a sentence in another branch prints for a
    run that reached it for another reason.
    """
    at = script.find(marker)
    if at < 0:
        return None
    start = script.rfind("\n", 0, at) + 1
    line = script[start : script.find("\n", start) if script.find("\n", start) >= 0 else len(script)]
    indent = line[: len(line) - len(line.lstrip())]
    if not re.match(r"\s*(?:if|elif|else)\b", line):
        above = script[:start].splitlines()
        for earlier in reversed(above):
            if not earlier.strip() or earlier.lstrip().startswith("#"):
                continue
            earlier_indent = earlier[: len(earlier) - len(earlier.lstrip())]
            if re.match(r"\s*(?:if|elif|else)\b", earlier) and len(earlier_indent) < len(indent):
                indent = earlier_indent
                break
    ends = re.compile(
        r"^" + re.escape(indent) + r"(?:elif\b|else\b|fi\b)", re.MULTILINE
    ).search(script, at)
    return script[start : ends.start() if ends else len(script)]


def command_count(script, command):
    """Lines that run `command`, excluding comments that only mention it."""
    return sum(
        1
        for line in script.splitlines()
        if command in line and not line.lstrip().startswith("#")
    )


def shell_function_body(script, name):
    """The body of a shell function `name() { ... }`, or None when it is absent."""
    match = re.search(
        r"(?m)^[ \t]*" + re.escape(name) + r"\(\)[ \t]*\{[ \t]*\n(.*?)\n[ \t]*\}[ \t]*$",
        script,
        re.DOTALL,
    )
    return match.group(1) if match else None


def failing_command_pattern(command):
    """The line shape that runs `command` and returns on its failure."""
    return re.compile(
        r"^[ \t]*(?:[A-Za-z_][A-Za-z0-9_]*=\$\([ \t]*)?"
        + re.escape(command)
        + r"(?=[ \t]).*\|\|[ \t]*return[ \t]+1[ \t]*$"
    )


def failing_command_at(script, command):
    """Offset of a non-comment line that runs `command` and returns on its failure."""
    pattern = failing_command_pattern(command)
    offset = 0
    for line in script.splitlines(keepends=True):
        if not line.lstrip().startswith("#") and pattern.match(line):
            return offset
        offset += len(line)
    return -1


def has_failing_command(body, command):
    """Whether a non-comment line runs `command` and returns on its failure."""
    return failing_command_at(body, command) >= 0


def runs_command(line, command):
    """Whether a shell line runs `command` at the start of a command."""
    return re.match(r"^[ \t]*" + re.escape(command) + r"(?=[ \t]|$)", line) is not None


def executable_command_count(script, command):
    """Lines that run `command`, excluding comments and quoted diagnostics."""
    return sum(1 for line in script.splitlines() if runs_command(line, command))


SHELL_IF_LINE = re.compile(r"if\b")
SHELL_FI_LINE = re.compile(r"fi\b")
SHELL_INLINE_FI = re.compile(r"(?<!\\);[ \t]*fi[ \t]*;?[ \t]*$")
SHELL_ELSE_LINE = re.compile(r"else\b")
SHELL_ELIF_LINE = re.compile(r"elif\b")


SHELL_COMMENT = re.compile(
    r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|(^|[ \t;|&()<>])#[^\n]*""",
    re.MULTILINE,
)


def strip_shell_comments(script):
    """Remove comments at shell word boundaries, preserving quotes and escapes."""
    return SHELL_COMMENT.sub(
        lambda match: match.group(1) if match.group(1) is not None else match.group(),
        script,
    )


def branch_scope(script, marker):
    """The script from `marker`'s line, with its lines and indentation, or None."""
    at = script.find(marker)
    if at < 0:
        return None
    start = script.rfind("\n", 0, at) + 1
    rest = script[start:]
    lines = rest.splitlines(keepends=True)
    if not lines:
        return None
    first = lines[0]
    indent = first[: len(first) - len(first.lstrip())]
    return rest, lines, indent


def branch_depth_changes(line):
    """The shell `if`/`fi` depth changes on `line`, in written order."""
    masked = next(masked_lines([without_shell_comment(line)], "bash"))
    changes = []
    command_start = True
    for word in SHELL_TOKEN.findall(masked):
        if word in SHELL_SEPARATORS:
            command_start = True
        elif command_start and word in SHELL_KEYWORDS:
            if word in ("if", "fi"):
                changes.append(1 if word == "if" else -1)
            command_start = word != "fi"
        else:
            command_start = False
    return changes


def branch_keyword(line, indent):
    """The elif/else keyword at `indent` in `line`, or None."""
    if not line.startswith(indent):
        return None
    stripped = line.lstrip()
    if SHELL_ELSE_LINE.match(stripped):
        return "else"
    if SHELL_ELIF_LINE.match(stripped):
        return "elif"
    return None


def branch_tail(script, marker):
    """The elif/else branches of the if whose header is `marker`, up to its fi, or None.

    `branch_body` returns only the first branch; this returns everything after it, so a
    rule can require a command to sit only in the branches reached when the guard is false.
    """
    scope = branch_scope(script, marker)
    if scope is None:
        return None
    rest, lines, indent = scope
    depth = 0
    tail_at = None
    offset = 0
    for line in lines:
        if (
            depth == 1
            and tail_at is None
            and branch_keyword(line, indent) in ("else", "elif")
        ):
            tail_at = offset
        for change in branch_depth_changes(line):
            depth += change
            if depth == 0:
                return rest[tail_at:offset] if tail_at is not None else None
        offset += len(line)
    return None


def enclosing_branch_start(script, marker_at):
    """Offset just after the innermost open branch opener whose body holds `marker_at`."""
    line_start = script.rfind("\n", 0, marker_at) + 1
    lines = script[:line_start].splitlines(keepends=True)
    if not lines:
        return 0
    stack = []
    offset = 0
    for line, masked, changes in zip(
        lines, masked_lines(lines, "bash"), branch_depth_changes(lines)
    ):
        stripped = masked.lstrip(" \t")
        indent = len(masked) - len(stripped)
        text = stripped.rstrip()
        if re.match(r"^(?:if|elif)\b.*\bthen$", text) or re.match(r"^else$", text):
            if text.startswith("elif") or text.startswith("else"):
                if stack and stack[-1][0] == indent:
                    stack[-1] = (indent, offset + len(line))
            else:
                stack.append((indent, offset + len(line)))
        for change in changes:
            if change == -1 and stack:
                stack.pop()
        offset += len(line)
    return stack[-1][1] if stack else 0


def branch_tail_at(script, marker_at):
    """Offsets `(start, end)` of the elif/else tail of the `if` at `marker_at`, or None."""
    start = script.rfind("\n", 0, marker_at) + 1
    rest = script[start:]
    lines = rest.splitlines(keepends=True)
    if not lines:
        return None
    first = lines[0]
    indent = first[: len(first) - len(first.lstrip())]
    depth = 0
    tail_at = None
    offset = 0
    for line, masked, changes in zip(lines, masked_lines(lines, "bash"), branch_depth_changes(lines)):
        if (
            depth == 1
            and tail_at is None
            and branch_keyword(masked, indent) in ("else", "elif")
        ):
            tail_at = offset
        for change in changes:
            depth += change
            if depth == 0:
                if tail_at is None:
                    return None
                return start + tail_at, start + offset
        offset += len(line)
    return None


def branch_final_else(script, marker):
    """The final `else` branch of the `if` whose header is `marker`, or None."""
    scope = branch_scope(script, marker)
    if scope is None:
        return None
    rest, lines, indent = scope
    depth = 0
    else_at = None
    offset = 0
    for line in lines:
        if depth == 1 and branch_keyword(line, indent) == "else":
            else_at = offset + len(line)
        for change in branch_depth_changes(line):
            depth += change
            if depth == 0:
                return rest[else_at:offset] if else_at is not None else None
        offset += len(line)
    return None


def successor_controls_reopen(branch):
    """Whether every reopen sits after the no-open-successor guard and its final else reopens."""
    if VERIFY_NO_SUCCESSOR not in branch:
        return False
    before = branch[: branch.find(VERIFY_NO_SUCCESSOR)]
    if VERIFY_OPEN_ALERT not in before:
        return False
    tail = branch_tail(branch, VERIFY_NO_SUCCESSOR)
    if tail is None:
        return False
    reopens = executable_command_count(branch, ISSUE_REOPEN_COMMAND)
    guarded = executable_command_count(tail, ISSUE_REOPEN_COMMAND)
    if reopens == 0 or guarded != reopens:
        return False
    final_else = branch_final_else(branch, VERIFY_NO_SUCCESSOR)
    return final_else is not None and executable_command_count(final_else, ISSUE_REOPEN_COMMAND) > 0


def branch_else_bodies(script, marker):
    """Every `else` branch of an `if` whose header names `marker`, in written order.

    A reporter that carries the same newer-report guard twice needs every one of its else
    branches checked, not only the first the search happens to find.
    """
    bodies = []
    at = script.find(marker)
    while at >= 0:
        start = script.rfind("\n", 0, at) + 1
        body = branch_else_body(script[start:], marker)
        if body is not None:
            bodies.append(body)
        at = script.find(marker, at + len(marker))
    return bodies


def branch_else_body(script, marker):
    """The lines of the `else` branch of the `if` that holds `marker`, or None.

    The search stops at the `if`'s own matching `fi`: an `if` with no `else` must return
    None rather than taking the `else` of a later, unrelated `if` at the same indentation,
    which would accept an edit as guarded when none is.
    """
    scope = branch_scope(script, marker)
    if scope is None:
        return None
    rest, lines, indent = scope
    depth = 0
    start_at = None
    end_at = None
    offset = 0
    for line in lines:
        if depth == 1:
            keyword = branch_keyword(line, indent)
            if keyword == "else" and start_at is None:
                start_at = offset + len(line)
            elif keyword == "elif":
                end_at = offset
                break
        for change in branch_depth_changes(line):
            depth += change
            if depth == 0:
                end_at = offset
                break
        if end_at is not None:
            break
        offset += len(line)
    if start_at is None:
        return None
    return rest[start_at:end_at] if end_at is not None else rest[start_at:]


def drill_condition(name):
    """The comparison that makes a drill input true, as the text it has to be.

    A rule that only asked whether the input's name appears in a branch's header accepted a
    comparison flipped to `'false'`, one joined to `[ 1 = 1 ]`, and one reading another
    audit's input: every one of them still names the input and still opens a branch with the
    drill's title in it, so the title would be chosen on every real failure instead of only
    on a drill's.
    """
    return f'[ "${{{{ inputs.{name} }}}}" = ' + "'true'" + " ]"


def drill_guard(names):
    """The header a drill title may be chosen under: every drill input tested for true."""
    return " || ".join(drill_condition(name) for name in names)


def branch_header(script, marker):
    """The `if`/`elif` line that opens the branch holding `marker`, or None.

    `branch_bodies` starts at the marker, which is the guard itself when the marker is an
    input's first mention, so the body it returns does not carry that guard's `if`. This
    walks back to the line, which is where a flipped or widened comparison is written.
    """
    at = script.find(marker)
    if at < 0:
        return None
    for line in reversed(script[:at].splitlines()):
        stripped = line.lstrip()
        if stripped.startswith("if ") or stripped.startswith("elif "):
            return stripped
    return None


def body_source(path, sources=None):
    """The text of the script that composes an issue body, or None when it is not there.

    `sources` lets the self-tests hand in a mutated copy of the script, so each branch can
    be moved and dropped in a case of its own; a real run reads the file beside this one.
    """
    if sources is not None and path in sources:
        return sources[path]
    try:
        return (ROOT / path).read_text(encoding="utf-8")
    except OSError:
        return None


def passes_flag(script, flag, input_name):
    """Whether a line of `script` hands dispatch input `input_name` to the body's `flag`.

    Both halves are required on one line: the flag alone passes an empty value on every
    run, and the input alone leaves the body reading whatever its own default is. A line
    that is only a comment is not a call, so it is skipped rather than matched.
    """
    guard = re.compile(
        re.escape(flag)
        + r"\s+\"?\$\{\{\s*inputs\."
        + re.escape(input_name)
        + r"\s*\}\}\"?"
    )
    for line in script.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if guard.search(line):
            return True
    return False


# Each check the shared workflow performs, named for a failure message, with every command
# whose disappearance retires it.
MACOS_CHECKS = (
    (
        "the syntax checks",
        (
            "node --check server/index.js",
            "node --check installers/cli.js",
            "python -m compileall",
        ),
    ),
    ("the Python smoke test", ("python server/smoke_test.py",)),
    ("the conformance comparison", ("python Tools/check-conformance.py",)),
    ("the randomized parity diff", ("python Tools/test_parity.py",)),
    ("the injection test", ("python Tools/test_injection.py",)),
    ("the session-survival test", ("python Tools/test_session_survival.py",)),
)
BRANCH_FILTERS = ("branches", "branches-ignore")
# The owners the repository's Actions allow-list permits: an action from a repository the
# owner holds, and one GitHub publishes. A Marketplace-verified action is the third
# source and cannot be read from a reference at all, which is why one is refused rather
# than guessed at — a `uses:` from a refused owner fails the whole workflow at startup.
ALLOWED_OWNERS = ("actions", "github", "hyrated117")
ACTION_PIN = re.compile(r"^[\w.-]+/[\w.-]+(?:/[\w./-]+)?@[0-9a-f]{40}$")
IMAGE_PIN = re.compile(r"^docker://[\w.-]+(?:/[\w.-]+)*@sha256:[0-9a-f]{64}$")
# Which character continues a line, per shell, and what to call it in a message.
CONTINUATIONS = {"pwsh": ("`", "backtick"), "bash": ("\\", "backslash")}
# The commands whose failure a step exists to report and that this repository drives:
# piping one into a consumer that succeeds on whatever it reads throws away the only
# status that mattered. A command a workflow starts piping is added here rather than
# guessed at in advance.
STATUS_COMMANDS = ("gh", "git", "curl", "npm", "node", "python", "python3", "pip")
# A script reports a failure of its own, run by path (`./Tools/check-links.py`) or handed
# to a shell (`bash Tools/check-links.py`), so both shapes are watched as well.
STATUS_SHELLS = ("bash", "sh", "dash", "zsh")
# What can stand in front of a command without being it: a shell keyword that opens a
# command list. `if gh … | grep -q 7` still reads a refused lookup as "no match".
KEYWORDS = ("if", "elif", "while", "until")
# A pipeline ends where its neighbours begin: `;`, `&&` and `||` separate commands whose
# statuses stand or fall on their own, so each is split off before the pipes are read.
SEQUENCES = re.compile(r";|&&|\|\|")
# What can stand in front of the command in a pipeline segment: `VAR=value`, and the
# `$(`, `(`, `{` or `!` a wrapper leaves behind, as in `number=$(gh issue list | head -1)`.
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
MISSING = object()

problems = []


def fail(message):
    problems.append(message)


def event_map(spec):
    """Normalize an `on:` value to {event: configuration}, or None if unusable."""
    if spec is None:
        return {}
    if isinstance(spec, str):
        return {spec: None}
    if isinstance(spec, list):
        return {str(event): None for event in spec}
    if isinstance(spec, dict):
        return spec
    return None


def uses_entries(data):
    """Yield (where, value) for every `uses:` in a workflow, jobs and steps alike."""
    for job_name, job in (data.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        if "uses" in job:
            yield f"job {job_name!r}", str(job["uses"])
        for number, step in enumerate(job.get("steps") or [], 1):
            if isinstance(step, dict) and "uses" in step:
                yield f"job {job_name!r} step {number}", str(step["uses"])


def matrix_values(leg):
    """What one matrix leg supplies to a job name, as `matrix.<key>` values."""
    return {f"matrix.{key}": value for key, value in leg.items()}


def filled_name(job, values):
    """A job's `name:` with its `${{ ... }}` references filled in, or None without one."""
    name = job.get("name")
    if not isinstance(name, str):
        return None
    return NAME_REFERENCE.sub(
        lambda match: str(values.get(match.group(1).strip(), match.group(0))), name
    )


def called_inputs(job, leg):
    """The inputs a reusable-workflow call passes, as `inputs.<name>` values."""
    settings = job.get("with") if isinstance(job.get("with"), dict) else {}
    return {
        f"inputs.{name}": filled_name({"name": value}, matrix_values(leg))
        for name, value in settings.items()
    }


def reported_contexts(job, shared, job_id=None):
    """Every check one job reports, as GitHub names it, or [] when it reports none.

    A matrix job reports one check per leg, named after its `name:` with the leg filled in.
    A job that calls a reusable workflow reports the called job's check with its own name
    in front — `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` — so half
    of each required string comes from the other file. A job without a matrix reports one
    check: its `name:`, or its job id when it sets none, which is how GitHub names it.
    """
    strategy = job.get("strategy")
    matrix = strategy.get("matrix") if isinstance(strategy, dict) else None
    legs = matrix.get("include") if isinstance(matrix, dict) else None
    if not legs:
        name = filled_name(job, {})
        if name is not None:
            return [name]
        return [job_id] if job_id else []
    contexts = []
    for leg in legs or []:
        if not isinstance(leg, dict):
            continue
        caller = filled_name(job, matrix_values(leg))
        if caller is None:
            continue
        if not str(job.get("uses") or "").startswith("./"):
            contexts.append(caller)
            continue
        jobs = shared.get("jobs") if isinstance(shared, dict) else None
        values = {**matrix_values(leg), **called_inputs(job, leg)}
        for called in (jobs or {}).values():
            if not isinstance(called, dict):
                continue
            if str(called.get("uses") or "").startswith("./"):
                continue
            name = filled_name(called, values)
            if name:
                contexts.append(f"{caller} / {name}")
    return contexts


def required_contexts(label, data, shared):
    """Every check `main` requires must be one this workflow reports on every pull request.

    A required check that no job creates stays pending, and a pending required check has no
    merge button that goes around it, so the ways to lose one are held here. A `paths`,
    `paths-ignore` or `types` filter on the trigger means GitHub creates no run at all for a
    pull request that does not match. A matrix leg renamed, dropped or added, a required job
    renamed or removed, a renamed job in the shared workflow whose name its check carries,
    and a job-level `if:` that reports `skipped` — which passes — each leave a required
    check that checks nothing. The names are written down once, in REQUIRED_CONTEXTS, and
    every one is recomputed from `ci.yml`'s jobs and legs and `core-checks.yml`'s job
    instead of trusted to still be there.
    """
    before = len(problems)
    spec = data.get("on", data.get(True, MISSING))
    mapping = event_map(spec) if spec is not MISSING else None
    config = mapping.get("pull_request") if isinstance(mapping, dict) else None
    filters = [key for key in REQUIRED_FILTERS if key in (config or {})]
    if filters:
        fail(
            f"{label} filters pull_request by {', '.join(filters)}, so GitHub creates no "
            f"run at all for a pull request that does not match — and {REQUIRED_CONTEXTS[0]!r} "
            f"and the {len(REQUIRED_CONTEXTS) - 1} checks beside it are required on main, "
            "so they would stay pending and block the merge"
        )

    jobs = data.get("jobs") if isinstance(data.get("jobs"), dict) else {}
    reported = set()
    for name in REQUIRED_JOBS:
        job = jobs.get(name)
        if not isinstance(job, dict):
            fail(f"{label} has no job {name!r}, which reports a check required on main")
            continue
        if "if" in job:
            fail(
                f"{label}: job {name!r} has a job-level if:, so the check required on "
                "main would report `skipped` — which passes — instead of checking the "
                "pull request"
            )
        reported.update(reported_contexts(job, shared, name))

    for context in REQUIRED_CONTEXTS:
        if context not in reported:
            fail(
                f"{label} reports no check named {context!r}, which is required on main; "
                "a required check that nothing creates stays pending on every pull request"
            )
    for context in sorted(reported - set(REQUIRED_CONTEXTS)):
        fail(
            f"{label} reports the check {context!r}, which is not required on main, so it "
            "would run green and block nothing"
        )
    if len(problems) == before:
        print(
            f"ok {label}: {len(REQUIRED_CONTEXTS)} check(s) required on main are reported "
            "for every pull request"
        )


def check_tip_schedule(label, data):
    """`ci.yml` must carry a daily schedule, so a tip nothing else touches is judged.

    `Tools/check-audit-runs.py` runs in the required `Validate` job and judges the tip of
    `main`, but it leaves a tip younger than its grace window to a later run: GitHub writes
    the audits' runs for a merge just after the push, and judging in that gap would be the
    check racing them. The later runs it names are a pull request, a dispatch and a push,
    and a repository nobody touches produces none of the three, so a merge whose message
    carried the skip token leaves a tip unjudged with no run left to notice it. The
    schedule is that later run: once a day `Validate` starts on `main` against a tip hours
    old, with the audits' runs long written, and the grace does not apply. Every day rather
    than less often, because the same step fails a watched audit whose last success is more
    than a day and a half old, so a slower cron could not judge a quiet tip before the
    staleness it reports. A scheduled run's failure also reaches a reader, which a red row
    in the Actions tab does not: `main-health-audit.yml` judges the required checks on the
    tip on the run a merge starts and files an issue for one that concluded red; its header
    dates what its `schedule` has produced.
    """
    if data is None:
        return fail(
            f"{label} is missing, so a merge that lands on a quiet `main` is never judged "
            "at the tip"
        )

    before = len(problems)
    # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
    spec = data.get("on", data.get(True, MISSING))
    mapping = event_map(spec) if spec is not MISSING else None
    if not isinstance(mapping, dict):
        return fail(
            f"{label} has no on: mapping, so it cannot carry the daily run that judges a "
            "quiet tip of main"
        )
    crons = [
        str(entry["cron"])
        for entry in mapping.get("schedule") or []
        if isinstance(entry, dict) and entry.get("cron")
    ]
    if "schedule" not in mapping or not crons:
        fail(
            f"{label} has no schedule cron, so a merge that lands in a quiet repository "
            "is never judged at the tip of main: the tip check leaves a merge younger "
            "than its grace to a later run, and the later runs it names — a pull request, "
            "a dispatch, a push — are the ones such a repository does not produce"
        )
    elif not any(is_daily(cron) for cron in crons):
        fail(
            f"{label}: schedule cron {crons[0]!r} does not run every day, so a tip of "
            "main that nothing else touches can go that long unjudged, and the same step "
            "fails an audit whose last success is more than a day and a half old"
        )
    if len(problems) == before:
        print(
            f"ok {label}: a daily schedule judges the tip of main on a repository that "
            "sees no other activity"
        )


def check_codeql_schedule(label, data):
    """`codeql.yml` must keep a schedule whose cron fires at least weekly.

    `Tools/check-audit-runs.py` ages the newest successful scan against two slots of its
    cron plus a day — fifteen days for the shipped Friday cron. Every push and pull request
    scans too, and the scheduled run re-reads unchanged code against CodeQL's current
    queries and advisory data. A red scan opens no issue. The watch reads the cron, the
    bound and the start point from the
    file, so a removed `schedule` fails its judged run as well — one `ci.yml` run after the
    edit, though, and no earlier. So the schedule is held here, on the pull request: a
    `codeql.yml` with no `schedule`, or whose cron is due less often than weekly, fails the
    edit itself. The watch forgives one missed slot, which would also let a fortnightly cron
    pass; this holds the scan to weekly regardless, because that is the interval this tree
    wants between scans of unchanged code.
    """
    if data is None:
        return fail(
            f"{label} is missing, so the weekly scan of unchanged code against CodeQL's "
            "current queries is gone, and the watch that ages it has nothing to read"
        )

    before = len(problems)
    # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
    spec = data.get("on", data.get(True, MISSING))
    mapping = event_map(spec) if spec is not MISSING else None
    if not isinstance(mapping, dict):
        return fail(
            f"{label} has no on: mapping, so it cannot carry the weekly run the watch ages"
        )
    crons = [
        str(entry["cron"])
        for entry in mapping.get("schedule") or []
        if isinstance(entry, dict) and entry.get("cron")
    ]
    if "schedule" not in mapping or not crons:
        fail(
            f"{label} has no schedule cron, so nothing re-reads unchanged code against "
            "CodeQL's current queries, and the watch in `Tools/check-audit-runs.py` reads "
            "its bound and its start point from that cron, so it names the file only on a "
            "later run: this is where the removal fails first"
        )
    elif not any(is_weekly(cron) for cron in crons):
        fail(
            f"{label}: schedule cron {crons[0]!r} does not fire every week, so unchanged "
            "code goes unscanned for longer than a week even when the cron fires, and the "
            "watch that ages it forgives one missed slot of whatever cron the file carries"
        )
    if len(problems) == before:
        print(
            f"ok {label}: a weekly schedule re-reads unchanged code against CodeQL's "
            "current queries"
        )


def check_triggers(label, data, shared=None):
    # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
    spec = data.get("on", data.get(True, MISSING))
    if spec is MISSING:
        return fail(f"{label} has no on: trigger block")
    mapping = event_map(spec)
    if mapping is None:
        return fail(f"{label}: on: must be a mapping, a list or an event name")
    if "pull_request" not in mapping:
        return fail(
            f"{label} does not trigger on pull_request at all, so no run is created "
            "for a pull request"
        )

    config = mapping["pull_request"]
    if config is not None and not isinstance(config, dict):
        return fail(f"{label}: pull_request must be empty or a mapping, got {config!r}")
    filters = [key for key in BRANCH_FILTERS if key in (config or {})]
    if filters:
        return fail(
            f"{label} filters pull_request by {', '.join(filters)} "
            f"({config[filters[0]]!r}); `pull_request` filters only match a listed "
            "base branch, so that filter skips a pull request based elsewhere while "
            "the file still parses"
        )
    detail = f" ({', '.join(sorted(config))} set)" if config else ""
    print(f"ok {label}: pull_request runs for every branch{detail}")
    if label.endswith(CI_WORKFLOW):
        required_contexts(label, data, shared)


def key_name(key):
    """A mapping key as GitHub spells it: PyYAML reads a bare `on` as the boolean True."""
    return "on" if key is True else str(key)


def trigger_keys(label, spec):
    """Fail on a key GitHub does not read inside `on:`, and return the keys checked.

    `on:` holds one mapping per event, each event reads a fixed set of filters, and the
    three entry kinds under `workflow_dispatch` and `workflow_call` read their own. A key
    outside those sets is dropped without a word, so `pull_request: {branch: main}` reads
    as no filter at all and the workflow runs on every branch.
    """
    checked = 0
    for event, config in (event_map(spec) or {}).items():
        name = str(event)
        checked += 1
        if name not in EVENTS:
            fail(
                f"{label}: `on` names the event {name!r}, which GitHub does not read; "
                "the file parses and no run of that event is ever created"
            )
            continue
        if name == "schedule":
            entries = config if isinstance(config, list) else []
            for number, entry in enumerate(entries, 1):
                for key in entry if isinstance(entry, dict) else ():
                    checked += 1
                    if key_name(key) != "cron":
                        fail(
                            f"{label}: `on.schedule` entry {number} writes the key "
                            f"{key_name(key)!r}; GitHub reads `cron` and nothing else "
                            "in a schedule entry"
                        )
            continue
        if not isinstance(config, dict):
            continue
        levels = [(f"`on.{name}`", config, EVENT_KEYS.get(name, EVENT_DEFAULT_KEYS))]
        for kind, allowed in ENTRY_KEYS.items():
            entries = config.get(kind)
            for entry, settings in (entries or {}).items() if isinstance(entries, dict) else ():
                if isinstance(settings, dict):
                    levels.append((f"`on.{name}.{kind}.{entry}`", settings, allowed))
        for where, settings, allowed in levels:
            for key in settings:
                checked += 1
                if key_name(key) not in allowed:
                    fail(
                        f"{label}: {where} writes the key {key_name(key)!r}, which "
                        f"GitHub does not read ({', '.join(allowed)}); the setting is "
                        "dropped and the run is the same as if it were never written"
                    )
    return checked


def check_keys(label, data):
    """Fail on a key GitHub does not read at the level it is written.

    A workflow file is three kinds of mapping — the top level, each job and each step —
    and GitHub reads a fixed set of keys in each. A key outside its set is not a syntax
    error: the file parses, the workflow starts, and the setting or the step under it is
    simply missing. That is why a pasted snippet appended after the last job is invisible
    to every other rule here: the pins, the allow-list and the continuations look only at
    the steps GitHub holds, and a top-level `steps:` list is not one of them.
    """
    before = len(problems)
    checked = 0
    for key in data:
        checked += 1
        if key_name(key) not in WORKFLOW_KEYS:
            fail(
                f"{label}: the top-level key {key_name(key)!r} is not one GitHub reads "
                "in a workflow; the file parses and the run starts without it, so a step "
                "written there never runs — move it under jobs.<id>.steps"
            )
    jobs = data.get("jobs")
    entries = (jobs or {}).items() if isinstance(jobs, dict) else ()
    for job_id, job in entries:
        if not isinstance(job, dict):
            continue
        for key in job:
            checked += 1
            if key_name(key) not in JOB_KEYS:
                fail(
                    f"{label}: job {job_id!r} writes the key {key_name(key)!r}, which "
                    "GitHub does not read in a job; the file parses and the setting "
                    "under it never applies"
                )
        strategy = job.get("strategy")
        for key in strategy if isinstance(strategy, dict) else ():
            checked += 1
            if key_name(key) not in STRATEGY_KEYS:
                fail(
                    f"{label}: job {job_id!r} names the strategy key {key_name(key)!r}, "
                    "which GitHub does not read; a misspelled `matrix` gives a run "
                    "with no axis at all"
                )
        for number, step in enumerate(job.get("steps") or [], 1):
            if not isinstance(step, dict):
                continue
            for key in step:
                checked += 1
                if key_name(key) not in STEP_KEYS:
                    fail(
                        f"{label}: job {job_id!r} step {number} writes the key "
                        f"{key_name(key)!r}, which GitHub does not read in a step; the "
                        "step runs without it, or does nothing when the key stands in "
                        "for `run:` or `uses:`"
                    )
    spec = data.get("on", data.get(True))
    if spec is not None:
        checked += trigger_keys(label, spec)
    if len(problems) == before:
        print(f"ok {label}: {checked} key(s) are ones GitHub reads where they are written")


def duplicate_keys(text, yaml):
    """Every key a mapping writes twice, as (where, key, line), in file order.

    `yaml.safe_load` keeps the last of two equal keys and drops the first without a word,
    so a file with a second `jobs:` parses cleanly, runs the jobs it lists and holds no
    trace of the ones above it. The node tree is where the first one still exists.
    """
    found = []
    root = yaml.compose(text)
    if root is None:
        return found

    def walk(node, where):
        if isinstance(node, yaml.MappingNode):
            seen = set()
            for key_node, value_node in node.value:
                key = str(key_node.value)
                line = key_node.start_mark.line + 1
                if key in seen:
                    found.append((where or "the top level", key, line))
                seen.add(key)
                walk(value_node, f"{where}.{key}" if where else key)
        elif isinstance(node, yaml.SequenceNode):
            for index, item in enumerate(node.value, 1):
                walk(item, f"{where}[{index}]")

    walk(root, "")
    return found


def check_duplicate_keys(label, text, yaml):
    """Fail on a mapping that writes one key twice, naming its line and its path.

    The loader keeps the last key in silence, so the file, the workflow and every rule
    that reads the loaded data agree with an edit nobody made: the first half of the
    mapping is gone, and nothing in the run says so.
    """
    before = len(problems)
    for where, key, line in duplicate_keys(text, yaml):
        fail(
            f"{label}:{line}: {where} writes the key {key!r} twice, and the loader keeps "
            "the last one without a word, so whatever the first held never runs"
        )
    if len(problems) == before:
        print(f"ok {label}: no mapping writes the same key twice")


def check_timeouts(label, data):
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping, so its jobs cannot be checked")

    checked = 0
    for name, job in jobs.items():
        if not isinstance(job, dict):
            fail(f"{label}: job {name!r} must be a mapping")
            continue
        if "uses" in job:
            # Reusable workflow call: the callee's jobs carry their own timeouts.
            continue
        checked += 1
        value = job.get("timeout-minutes")
        if value is None:
            fail(
                f"{label}: job {name!r} has no timeout-minutes, so it inherits GitHub's "
                "six-hour default; a hung download, trace or upload would hold a runner "
                "until then"
            )
        elif isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            fail(
                f"{label}: job {name!r} has timeout-minutes {value!r}; "
                "expected a positive whole number of minutes"
            )
    print(f"ok {label}: {checked} job(s) set timeout-minutes")


def check_needs_guards(label, data):
    """A step in a job with `needs` and `if: always()` must read the needs' results.

    `failure()` and `success()` describe the job the step runs in. Without `always()` that
    job starts only after the jobs it waits on pass, so the two functions agree with them;
    with `always()` it starts whatever they concluded and is green, so a step guarded on
    `failure()` is skipped on the run it exists for and one guarded on `success()` runs
    when it should not. The conclusions are in `needs.<job>.result`, so no step in such a
    job may guard on either function — `verify-release.yml`'s reporter is where a drill
    against a published tag showed it.
    """
    if not isinstance(data, dict):
        return fail(f"{label} is missing")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping")

    before = len(problems)
    checked = 0
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        needs = job.get("needs")
        if isinstance(needs, str):
            waited = [needs]
        elif isinstance(needs, (list, tuple)):
            waited = [other for other in needs if isinstance(other, str)]
        else:
            continue
        if not waited or "always()" not in str(job.get("if") or ""):
            continue
        checked += 1
        for number, step in enumerate(job.get("steps") or [], 1):
            if not isinstance(step, dict):
                continue
            guard = step.get("if")
            if not isinstance(guard, str) or not STATUS_FUNCTION.search(guard):
                continue
            where = f"job {name!r} step {number}"
            if step.get("name"):
                where += f" ({step['name']!r})"
            fail(
                f"{label}: {where} is guarded by {guard.strip()!r} but job {name!r} "
                f"waits on {', '.join(waited)} under `always()`: `failure()` and "
                "`success()` report the job's own status, which `always()` leaves "
                "green, so the guard is skipped on the run it exists for or runs when "
                "it should not; read the conclusions in `needs.<job>.result` instead"
            )
    if len(problems) == before:
        print(
            f"ok {label}: {checked} job(s) waiting under `always()` guard their steps "
            "with `needs.<job>.result`"
        )


def shell_keyword(step, job, data):
    """The shell a step names, in GitHub's order, or None when the runner picks one."""
    for candidate in (
        step.get("shell"),
        ((job.get("defaults") or {}).get("run") or {}).get("shell"),
        ((data.get("defaults") or {}).get("run") or {}).get("shell"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def shell_of(step, job, data):
    """The shell a `run:` block executes in, resolved the way GitHub resolves it."""
    keyword = shell_keyword(step, job, data)
    if keyword is None:
        runner = str(job.get("runs-on") or "").lower()
        return "pwsh" if "windows" in runner else "bash"
    lowered = keyword.lower()
    if "pwsh" in lowered or "powershell" in lowered:
        return "pwsh"
    if "bash" in lowered or lowered.startswith("sh"):
        return "bash"
    return None  # cmd, python or another shell: neither continuation rule applies


def run_blocks(data):
    """Yield (where, run text, shell) for every `run:` block in a workflow."""
    for job_name, job in (data.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for number, step in enumerate(job.get("steps") or [], 1):
            if isinstance(step, dict) and isinstance(step.get("run"), str):
                name = step.get("name")
                where = f"job {job_name!r} step {number}"
                yield (
                    f"{where} ({name!r})" if name else where
                ), step["run"], shell_of(step, job, data)


def masked_lines(lines, shell):
    """Yield each line with its literal text blanked to spaces, same length.

    Quoted text, comments, here-documents and here-strings are not code: a continuation
    character inside them is literal and continues nothing, so the caller looks at the
    masked line to decide whether a match is real.
    """
    quoted = None
    heredoc = None
    strip_tabs = False
    block_comment = False
    for line in lines:
        if heredoc is not None or block_comment:
            yield " " * len(line)
            if heredoc is not None:
                probe = line.lstrip("\t") if strip_tabs else line
                if probe.strip() == heredoc:
                    heredoc = None
            if block_comment and "#>" in line:
                block_comment = False
            continue

        out = list(line)
        index = 0
        while index < len(line):
            char = line[index]
            if quoted is not None:
                out[index] = " "
                if char == "\\" and quoted != "'":
                    if index + 1 < len(line):
                        out[index + 1] = " "
                        index += 2
                        continue
                elif char == quoted:
                    quoted = None
                index += 1
                continue
            if char in "'\"":
                quoted = char
                out[index] = " "
            elif char == "#" and (index == 0 or line[index - 1] in " \t"):
                out[index:] = " " * (len(line) - index)
                break
            elif shell == "pwsh" and line.startswith("<#", index):
                close = line.find("#>", index)
                end = len(line) if close < 0 else close + 2
                out[index:end] = " " * (end - index)
                block_comment = close < 0
                index = end
                continue
            index += 1
        masked = "".join(out)
        yield masked

        # A here-document or here-string starts on the line that opens it and runs to
        # its terminator, so only look for an opener in code.
        if quoted is None and heredoc is None:
            if shell == "bash":
                opener = re.search(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1", line)
                if opener and masked.startswith("<<", opener.start()):
                    strip_tabs = opener.group(0).startswith("<<-")
                    heredoc = opener.group(2)
            else:
                opener = re.search(r"@(['\"])\s*$", line)
                if opener and masked[opener.start()] == "@":
                    heredoc = opener.group(1) + "@"


def check_continuations(label, data):
    """Fail on a code line whose continuation character is followed by whitespace."""
    checked = 0
    for where, run, shell in run_blocks(data):
        if shell is None:
            continue
        checked += 1
        character, spoken = CONTINUATIONS[shell]
        pattern = re.compile(re.escape(character) + r"[ \t]+$")
        lines = run.splitlines()
        for number, (line, masked) in enumerate(zip(lines, masked_lines(lines, shell)), 1):
            match = pattern.search(line)
            if not match or masked[match.start()] == " ":
                continue
            fail(
                f"{label}: {where} line {number} of its {shell} run: block puts "
                f"whitespace after a continuation {spoken} ({line.lstrip()!r}); "
                f"{shell} ends the line at the whitespace, so the continuation is "
                "lost and the rest of the command becomes a separate statement"
            )
    return checked


def pipefail_line(step, job, data, script):
    """The line of the block that turns pipefail on, `0` when its shell already does.

    GitHub gives bash two spellings: a shell string that names `pipefail`, and the plain
    `bash` keyword, which it runs as `bash --noprofile --norc -eo pipefail {0}`. The
    unnamed default on Linux is `bash -e {0}`, and a template such as `bash {0}` takes
    full control of the arguments, so neither carries pipefail; `set -o pipefail` inside
    the block turns on by hand what GitHub left out. A template decides `-e` as well: the
    unnamed default keeps GitHub's, so pipefail alone is enough there, while a `bash {0}`
    that dropped it needs the block to ask for `errexit` too, since pipefail on its own
    still leaves the next command's success as the step's. The `set` counts only where it
    runs, so one inside a here-document is text and one below the pipeline is too late.
    """
    keyword = shell_keyword(step, job, data)
    if keyword is not None:
        value = keyword.lower()
        if "pipefail" in value or value == "bash":
            return 0
    needs_errexit = runs_without_errexit(keyword)
    errexit = False
    lines = script.splitlines()
    for number, (_, masked) in enumerate(zip(lines, masked_lines(lines, "bash")), 1):
        if not SET_COMMAND.match(masked):
            continue
        if ERREXIT.search(masked):
            errexit = True
        if PIPEFAIL_SET.match(masked) and (errexit or not needs_errexit):
            return number
    return None


def runs_without_errexit(keyword):
    """True when the step's shell string takes over the arguments and drops `-e`.

    Only a template does. The unnamed default is `bash -e {0}` and a shell string that
    names its own flags settles both settings before the block runs at all.
    """
    if keyword is None or "{0}" not in keyword:
        return False
    return not ERREXIT.search(keyword)


def segment_words(segment):
    """The words a pipeline segment runs, without its `VAR=` and `$(`, `(` or `!`
    prefixes."""
    text = segment
    while True:
        text = text.lstrip()
        match = ASSIGNMENT.match(text)
        if not match:
            break
        text = text[match.end() :]
    words = text.lstrip("(${!").split()
    return words[1:] if words and words[0] in KEYWORDS else words


def command_name(segment):
    """The command a pipeline segment runs, as bash would resolve it."""
    words = segment_words(segment)
    return words[0].strip(";\"'()").rsplit("/", 1)[-1] if words else ""


def status_command(segment):
    """The command in a segment whose failure the step exists to report, or None.

    That is a command from `STATUS_COMMANDS`, a script run by path, and a script handed to
    a shell: all three fail the way a step needs to hear about, and a consumer that exits
    0 over their silence loses it. `printf` and `cat` report nothing to fail over, which
    is why each segment's own words are read instead of failing every pipeline.
    """
    words = segment_words(segment)
    if not words:
        return None
    name = words[0].strip(";\"'()")
    if name in STATUS_SHELLS and len(words) > 1:
        script = words[1].strip(";\"'()")
        return script if "/" in script else None
    if "/" in name or name.rsplit("/", 1)[-1] in STATUS_COMMANDS:
        return name
    return None


def pipelines(script):
    """Yield (line number, [segment, …]) for every pipeline in a bash `run:` block.

    Continuations are joined first, so a pipeline broken over two lines is one pipeline,
    and the block is masked as the continuation rule masks it: a `|` inside a quoted jq
    expression, a comment or a here-document is literal text and pipes nothing. `|&`,
    which also pipes stderr, is folded into `|`.
    """
    lines = script.splitlines()
    masked = list(masked_lines(lines, "bash"))
    index = 0
    while index < len(masked):
        first = index + 1
        text = masked[index]
        while text.rstrip().endswith("\\") and index + 1 < len(masked):
            text = text.rstrip()[:-1] + " " + masked[index + 1]
            index += 1
        index += 1
        for piece in SEQUENCES.split(text.replace("|&", "|")):
            segments = piece.split("|")
            if len(segments) > 1:
                yield first, segments


def check_piped_status(label, data):
    """A pipeline must not hand a status-carrying command to a second command.

    `gh issue list … | head -1` reports `head`'s status. When `gh` is refused or fails,
    `head` exits 0 on the empty input, the variable it fills is empty and the step carries
    on as if the answer were "no issue" — which is exactly how a closer stayed green over
    an issue it never closed. Any command whose failure the step exists to report has the
    same problem, a script run by path or handed to a shell included, so a bash block that
    pipes one into any second command must turn pipefail on: `set -o pipefail` above the
    pipeline, or `shell: bash`, which GitHub runs as
    `bash --noprofile --norc -eo pipefail {0}`. Only code counts, and only code above the
    pipeline: a `set` quoted, commented or written into a here-document never runs, and one
    below the pipeline reports a status nobody reads. A template such as `bash {0}` also
    drops GitHub's `-e`, so a block under one must ask for `errexit` too — with pipefail
    alone the next command's success is still what the step returns. That includes a
    condition, `if gh … | grep -q 7`, where a refused lookup reads as "no match".
    """
    before = len(problems)
    checked = 0
    for job_name, job in (data.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for number, step in enumerate(job.get("steps") or [], 1):
            if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                continue
            if shell_of(step, job, data) != "bash":
                continue  # pwsh, cmd and python have no pipeline status to lose
            checked += 1
            script = step["run"]
            set_line = pipefail_line(step, job, data, script)
            if set_line == 0:
                continue
            name = step.get("name")
            where = f"job {job_name!r} step {number}" + (f" ({name!r})" if name else "")
            for line, segments in pipelines(script):
                if set_line is not None and set_line < line:
                    continue  # the block turns pipefail on before this pipeline runs
                # A pipeline reports its last command whatever that command is, so any
                # consumer at all keeps a failing producer from failing the step.
                producer = next(
                    (
                        found
                        for found in map(status_command, segments[:-1])
                        if found is not None
                    ),
                    None,
                )
                if producer is None:
                    continue
                consumer = command_name(segments[-1]) or "a second command"
                late = (
                    f"; its `set -o pipefail` on line {set_line} runs after this "
                    "pipeline, too late to report it"
                    if set_line is not None
                    else ""
                )
                fail(
                    f"{label}: {where} line {line} of its bash run: block pipes "
                    f"{producer} into {consumer} with no pipefail, so the pipeline "
                    f"reports {consumer}'s status: `{producer}` failing reads as an "
                    f"empty or filtered result and the step stays green{late}; add "
                    "`set -o pipefail` above the pipeline, or give the step `shell: "
                    "bash`, which GitHub runs with -eo pipefail"
                )
    if len(problems) == before:
        print(
            f"ok {label}: {checked} bash run: block(s) keep the status of a piped "
            "command"
        )


def check_pins(label, data):
    pinned = 0
    for where, value in uses_entries(data):
        if value.startswith("./"):
            continue  # local workflow: a repository path, not something to pin
        pinned += 1
        if value.startswith("docker://"):
            ok, expected = IMAGE_PIN.match(value), "an image digest"
        else:
            ok, expected = ACTION_PIN.match(value), "a commit SHA"
        if not ok:
            fail(
                f"{label}: {where} uses {value!r}, which is not pinned to {expected}; "
                "a moved tag or branch would change what runs on a commit that already "
                "passed"
            )
    print(f"ok {label}: {pinned} action/image reference(s) pinned")


def checkout_steps(data):
    """Yield (where, step) for every `actions/checkout` step in a workflow."""
    for job_name, job in (data.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        for number, step in enumerate(job.get("steps") or [], 1):
            if not isinstance(step, dict):
                continue
            uses = step.get("uses")
            if isinstance(uses, str) and uses.split("@", 1)[0].strip().lower() == (
                "actions/checkout"
            ):
                yield f"job {job_name!r} step {number}", step


def check_checkout_credentials(label, data):
    """Fail on a checkout that leaves the job's token in the clone.

    `actions/checkout` leaves the token it cloned with where Git's configuration for the
    clone can read it — in a file under `$RUNNER_TEMP` that `.git/config` includes since
    v6 — for every later step. Every job here reads its tree and stops:
    none pushes, tags or opens a pull request with that token, so it is access nothing
    asked for, held where a later step or a script it runs can use it. The key has to be
    written out rather than left to the default, because the default is the token.
    """
    before = len(problems)
    checked = 0
    for where, step in checkout_steps(data):
        checked += 1
        settings = step.get("with")
        if not isinstance(settings, dict):
            settings = {}
        value = settings.get("persist-credentials", MISSING)
        if value is False:
            continue
        if value is MISSING:
            fail(
                f"{label}: {where} runs actions/checkout without "
                "`persist-credentials: false`, so the token it cloned with stays where "
                "Git can read it for every later step; a job that only reads its tree "
                "holds the credential for nothing"
            )
        else:
            fail(
                f"{label}: {where} sets `persist-credentials: {value!r}`; expected "
                "`false`, the only value that clears the token after the clone"
            )
    if len(problems) == before:
        print(f"ok {label}: {checked} checkout(s) clear the job token")


def local_uses_problem(value, step, root):
    """Why GitHub would refuse a local `uses:` path, or None when it accepts it.

    A step's local reference is a directory holding `action.yml` (or `action.yaml`); a
    job's is a reusable workflow under `.github/workflows/`. Both must stay inside the
    repository's `.github/`, which is why the path is resolved before it is judged: `./
    .github/../Tools/run-tests.py` is written like an allowed path and reaches the rest
    of the tree.
    """
    github = (root / ".github").resolve()
    target = (root / value[2:]).resolve()
    if github != target and github not in target.parents:
        return "is not under ./.github/"
    if step:
        if not target.is_dir() or not any(
            (target / name).is_file() for name in ("action.yml", "action.yaml")
        ):
            return (
                "names no action directory; a step's local uses: is a directory "
                "holding action.yml or action.yaml"
            )
        return None
    if target.parent != (github / "workflows").resolve() or target.suffix not in (
        ".yml",
        ".yaml",
    ):
        return "is not a reusable workflow under ./.github/workflows/"
    if not target.is_file():
        return "is not a file in this repository"
    return None


def check_allowed_actions(label, data, root=ROOT):
    """Fail on a `uses:` the repository's Actions allow-list would refuse at startup.

    A refusal is the one failure no check inside a workflow can report: GitHub drops the
    whole run before a job exists, so the Actions tab shows a startup failure with
    nothing under it, exactly as it did when `lint` used a container image. Three shapes
    are held here. A `docker://` image is refused outright, because the policy allows
    actions and a container reference is not one. A remote action must come from an
    owner the policy permits, which is GitHub itself, the repository's owner, or a
    Marketplace-verified creator — and verification is not readable from a reference, so
    every third-party owner is refused rather than assumed. A local `uses:` is a path the
    policy does not judge, but GitHub refuses the run just the same when it names nothing
    it can run: a step's must be a directory under `.github/` holding `action.yml`, and a
    job's must be a reusable workflow under `.github/workflows/` that exists.
    """
    before = len(problems)
    checked = 0
    for where, value in uses_entries(data):
        if value.startswith("./"):
            problem = local_uses_problem(value, " step " in where, root)
            if problem:
                fail(
                    f"{label}: {where} uses the local path {value!r}, which "
                    f"{problem}; GitHub refuses the whole workflow at startup, so no "
                    "job runs and nothing reports it"
                )
            continue
        checked += 1
        if value.startswith("docker://"):
            fail(
                f"{label}: {where} uses the container image {value!r}, which the "
                "Actions allow-list refuses: it permits only actions from "
                f"{', '.join(ALLOWED_OWNERS)}, and GitHub then refuses the whole "
                "workflow at startup — no job runs, so nothing reports it. Install the "
                "tool from its release tarball instead"
            )
            continue
        owner = value.split("/", 1)[0]
        if "/" not in value:
            fail(
                f"{label}: {where} uses {value!r}, which names no action; GitHub "
                "refuses the workflow at startup"
            )
        elif owner.lower() not in ALLOWED_OWNERS:
            fail(
                f"{label}: {where} uses {value!r} from {owner!r}, which the Actions "
                "allow-list refuses unless the action is verified in the Marketplace; "
                "GitHub then refuses the whole workflow at startup and no job runs. "
                "Replace it with a `run:` step, or record the owner in "
                "ALLOWED_OWNERS after checking its Marketplace listing by hand"
            )
    if len(problems) == before:
        print(
            f"ok {label}: {checked} action reference(s) come from an owner the Actions "
            "allow-list permits"
        )


def find_release_dispatch(label, data):
    """The one step that dispatches verification, or the reason there is none."""
    if not isinstance(data, dict):
        return f"{label} is missing", None
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return f"{label} has no jobs mapping", None

    dispatches = [
        (name, job, index, step, script)
        for name, job in jobs.items()
        if isinstance(job, dict)
        for index, step in enumerate(job.get("steps") or ())
        if isinstance(step, dict)
        for script in (step.get("run"),)
        if isinstance(script, str) and "gh workflow run" in script
    ]
    if not dispatches:
        return (
            f"{label} never dispatches {VERIFY_WORKFLOW}: a release published with "
            "GITHUB_TOKEN starts no workflow, so its bytes go unverified",
            None,
        )
    if len(dispatches) > 1:
        return (
            f"{label}: {len(dispatches)} steps run `gh workflow run`; one dispatch for "
            f"{VERIFY_WORKFLOW} is what publishing leaves to verify",
            None,
        )
    return None, dispatches[0]


def check_release_dispatch(label, data):
    """`release.yml` must ask for a verification once it has published.

    GitHub starts no workflow from an event the run's own `GITHUB_TOKEN` creates, so the
    `release: published` trigger in `verify-release.yml` does not fire for the release
    this repository publishes: v1.0.1's tag day went live with no verification run behind
    it until one was dispatched by hand. The dispatch is part of publishing, and each way
    of losing it is silent — no step at all, a step naming another workflow, one without
    the tag, one ahead of the publish (no release to read yet), one on the tag's own copy
    of the verifier (a check fixed later never applies), or a job without `actions:
    write`, which the API refuses with a 403 the release does not read.
    """
    problem, dispatch = find_release_dispatch(label, data)
    if problem:
        return fail(problem)
    job_name, job, index, step, script = dispatch
    step_env = step.get("env") if isinstance(step.get("env"), dict) else {}
    publishes = [
        earlier
        for earlier, step in enumerate(job.get("steps") or ())
        if isinstance(step, dict)
        and isinstance(step.get("run"), str)
        and PUBLISH_COMMAND in step["run"]
    ]
    permissions = job.get("permissions")
    granted = permissions.get("actions") if isinstance(permissions, dict) else None
    problem = None
    if DISPATCH_COMMAND not in script:
        problem = (
            f"{label}: the dispatch step runs `gh workflow run` without naming "
            f"{VERIFY_WORKFLOW}"
        )
    elif "RELEASE_TAG" not in script or "tag=" not in script:
        problem = (
            f"{label}: the dispatch of {VERIFY_WORKFLOW} passes no tag; the verifier "
            "reads `-f tag=` and has nothing to download without it"
        )
    elif (
        step_env.get(DEFAULT_BRANCH_ENV) != DEFAULT_BRANCH
        or DEFAULT_BRANCH_REF not in script
    ):
        problem = (
            f"{label}: the dispatch does not name the default branch; on the tag it "
            "would run the verifier the tag was cut with, so a fix to it never reaches "
            "a release already published"
        )
    elif not any(earlier < index for earlier in publishes):
        problem = (
            f"{label}: the dispatch step runs before the step that publishes the "
            "release, so it asks for a verification of a release that does not exist yet"
        )
    elif granted != "write":
        problem = (
            f"{label}: job '{job_name}' does not grant `actions: write`, which "
            "`gh workflow run` needs; the API refuses the dispatch and the release is "
            "left unverified"
        )
    if problem:
        return fail(problem)
    print(f"ok {label}: publishes the release, then dispatches {VERIFY_WORKFLOW}")


def writes_github_output(run, key):
    """Whether a step writes `key=...` to GITHUB_OUTPUT in bash or pwsh form."""
    escaped = re.escape(key)
    return bool(
        re.search(r'(?m)^\s*echo\s+"' + escaped + r'=[^"]*"\s*>>\s*"\$GITHUB_OUTPUT"\s*$', run)
        or re.search(r'(?m)^\s*"' + escaped + r'=[^"]*"\s*>>\s*\$env:GITHUB_OUTPUT\s*$', run)
    )


def has_verify_issue_lookup(script):
    """Both verification steps must encode the same tag-specific title before lookup."""
    lines = [line.strip() for line in script.splitlines()]
    lookups = [line for line in lines if ISSUE_LIST_COMMAND in line and not line.startswith("#")]
    lookup = VERIFY_ISSUE_LOOKUP
    expected = [lookup]
    return lookups == expected and (
        VERIFY_ISSUE_TITLE in lines
        and lines.index(VERIFY_ISSUE_TITLE) < lines.index(lookup)
    )


DOWNLOAD_COMMAND = r"^[ \t]*(?:download=\$\(?)?gh release download\b"
SERVED_ASSET_CALL = r"^[ \t]*served_asset_id[ \t]*$"
RECORD_PASSES_CALL = r"^[ \t]*(?:if ! )?record_passes\b"


def command_at(script, pattern):
    """Line start of a shell command, ignoring the same text inside comments."""
    found = re.search(pattern, script, re.MULTILINE)
    return found.start() if found else -1


def command_block(script, pattern):
    """The command at `pattern` and its backslash continuations."""
    at = command_at(script, pattern)
    if at < 0:
        return ""
    lines = script[at:].splitlines()
    block = [lines[0]]
    for line in lines[1:]:
        if not block[-1].rstrip().endswith("\\"):
            break
        block.append(line)
    return "\n".join(block)


def creation_path_ok(path, creates):
    """Whether one creation path keeps its recheck and replace guard in order."""
    replace_guard = branch_body(path, VERIFY_REPLACE_GUARD) or ""
    reclassify_at = command_at(path, VERIFY_RECLASSIFY_COMMAND)
    refresh_at = command_at(path, VERIFY_REFRESH_PASSES_COMMAND)
    if creates != 2 or command_count(replace_guard, ISSUE_CREATE_COMMAND) != 1:
        return False
    if not (
        0 <= path.find("read_passes")
        < path.find(VERIFY_RECHECK_REPORT)
        < path.find("linux_failure=$linux_failure_raw")
        < path.find("windows_failure=$windows_failure_raw")
        < command_at(path, VERIFY_REFRESH_PASSES_COMMAND)
        < reclassify_at
        < path.find(VERIFY_REPLACE_GUARD)
    ):
        return False
    return "rebuild_failure_marker" in replace_guard


def check_verify_report(label, data):
    """`verify-release.yml` must report a failed verification in an issue.

    A verification that concludes red is a row in the Actions tab on a tag nobody opens
    again. Nothing on `main` reads it — `main-health-audit.yml` judges the tip of `main`, a
    tag's runs are not on that tip, and `release.yml`'s dispatch stopped at `gh workflow
    run`, which asks for a run and learns nothing — and `verify-release-audit.yml` only
    reports afterwards that the release has no green run. This is the failure itself,
    filed while the assets are still in front of the reader, naming the tag, both assets
    and the digest the served archive actually hashes to against the one `SHA256SUMS`
    records: where the bytes diverged. Every way of losing that is silent — no reporter at
    all; one a job with `needs` never reaches, since it runs only when the verifications
    pass;     one that starts before they finish; one whose guards read `failure()` and
    `success()`,
    which report the report job's own status and so stay green under `if: always()` — the
    filing step is skipped on the run it exists for and the closer runs instead, which the
    first drill against a published tag showed, so each step is held to reading the
    conclusions in `needs.<job>.result`; a job without `issues: write`, whose 403 lands in
    a log nobody reads; a step without `GH_TOKEN` or `GH_REPO`, the second being
    what files the failure of a checkout, the very case that has no `origin`; a body
    naming the tag but neither asset; one that hashes nothing, so it cannot say where the
    digest diverged;     a lookup through `gh issue list | head -1` without pipefail, which
    files a second issue; an uncapped body GitHub refuses with a 422; and no closer, which
    leaves the issue open over a release that verifies again. A closer is also held to the
    newest-report guard every audit's closer carries: an older verification of the same tag
    can finish after a newer one has reported a failure on the issue, and a close there
    takes that report away.

    The report names the tag, so `tag` is the one input a dispatch has to carry: an optional
    input lets a dispatch start with none, verify nothing and file an issue naming no
    release, so it must still be `required: true`.

    Those two steps are also the half a passing verification never reaches, and the only
    other way to reach them is the fault they report — a release whose served bytes are
    wrong — which is not something to stage on a published tag: the staged bytes are the
    fault nobody checked. A dispatch can therefore ask for a canned failure instead,
    `simulate_failure`, a boolean defaulting to false that fails a verification on request.
    Every way that can go wrong is silent: no drill leaves the two steps exercised by
    nothing; one the report job carries is never reached, since the reporter that would run
    it is the failure it exists to report; one gated on something a release event can
    satisfy files and closes an issue over nothing; one that succeeds leaves the reporter
    on its `success()` branch, closing an issue instead of filing one; and a reporter that
    never asks the input — or asks it after the wording it prints for a real failure —
    files a drilled run as a failed verification, a false accusation where people read it.
    """
    if not isinstance(data, dict):
        return fail(f"{label} is missing")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping")

    filers, closers = [], []
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or ():
            if not isinstance(step, dict):
                continue
            script = step.get("run")
            if not isinstance(script, str):
                continue
            if ISSUE_CREATE_COMMAND in script:
                filers.append((name, job, step))
            if ISSUE_CLOSE_COMMAND in script or (
                VERIFY_RECONCILE in script and ISSUE_CREATE_COMMAND not in script
            ):
                closers.append((name, job, step))
    if not filers:
        return fail(
            f"{label} files no issue when a verification fails: a red run on a tag is a "
            "row in the Actions tab nobody opens again, and nothing else reports it while "
            "the bad release is live"
        )
    if len(filers) > 1:
        return fail(
            f"{label}: {len(filers)} steps run `gh issue create`; one report is what a "
            "failed verification leaves"
        )

    name, job, step = filers[0]
    script = step["run"]
    if "always()" not in str(job.get("if") or ""):
        return fail(
            f"{label}: job '{name}' runs only when the verifications pass, so the failure "
            "report is never reached; guard the job with `if: always()` and gate the two "
            "steps on the results of the jobs it waits on"
        )
    needs = job.get("needs")
    if isinstance(needs, str):
        waited = [needs]
    elif isinstance(needs, (list, tuple)):
        waited = list(needs)
    else:
        waited = []
    missing = [other for other in jobs if other != name and other not in waited]
    if missing:
        return fail(
            f"{label}: job '{name}' does not wait on {', '.join(missing)}: a report that "
            "starts before a verification finishes files a body about a job still "
            "running, so `needs` must name every job it reports on"
        )
    for verifier in waited:
        vjob = jobs.get(verifier)
        outputs = vjob.get("outputs") if isinstance(vjob, dict) else None
        if not isinstance(outputs, dict) or outputs.get("verified_at") != VERIFY_OUTPUT:
            return fail(
                f"{label}: job '{verifier}' does not export when the verification "
                f"finished as `verified_at`; without that output the report cannot order "
                "a failure and a pass by when the release was actually verified"
            )
        if outputs.get("verified_assets") != VERIFY_ASSETS_OUTPUT:
            return fail(
                f"{label}: job '{verifier}' does not export the identity of the "
                "assets it checked as `verified_assets`; without it a slow pass on old "
                "assets can clear a failure on their replacement"
            )
        steps = [step for step in vjob.get("steps") or () if isinstance(step, dict)]
        stamp_positions = [
            i for i, step in enumerate(steps)
            if step.get("id") == "verified_at"
            and actions_expression(step.get("if")) == "always()"
            and writes_github_output(str(step.get("run") or ""), "at")
        ]
        asset_steps = [
            step for step in steps
            if step.get("id") == "verified_assets"
            and writes_github_output(str(step.get("run") or ""), "id")
        ]
        skipped_asset_steps = [
            step for step in asset_steps
            if actions_expression(step.get("if")) not in ("", "success()")
        ]
        asset_positions = [
            i for i, step in enumerate(steps)
            if step in asset_steps
            and actions_expression(step.get("if")) in ("", "success()")
        ]
        checks = VERIFY_CHECKS.get(verifier, ())
        if len(stamp_positions) == 1:
            stamp = stamp_positions[0]
            verified_runs = [
                str(step.get("run") or "")
                for step in steps[:stamp]
                if actions_expression(step.get("if")) in ("", "success()")
            ]
            stamped = all(
                any(runs_script_path(run, check) for run in verified_runs)
                and not any(
                    runs_script_path(str(step.get("run") or ""), check)
                    for step in steps[stamp:]
                )
                for check in checks
            )
        else:
            stamped = False
        assets_recorded = (
            len(asset_positions) == 1
            and len(stamp_positions) == 1
            and asset_positions[0] < stamp_positions[0]
            and any(
                "gh release download" in str(step.get("run") or "")
                for step in steps[:asset_positions[0]]
            )
        )
        if not stamped or any(
            REPORT_DRILL_MARKER in str(step.get("run") or "")
            for step in steps[stamp_positions[0]:]
        ):
            return fail(
                f"{label}: job '{verifier}' must write its `verified_at` output "
                "under `if: always()` after its verification steps"
            )
        if skipped_asset_steps:
            return fail(
                f"{label}: job '{verifier}' guards its `verified_assets` step with "
                f"{str(skipped_asset_steps[0].get('if')).strip()!r}, so a passing "
                "verification can skip recording the asset identity; keep it on the "
                "success path with no skip guard"
            )
        if not assets_recorded:
            return fail(
                f"{label}: job '{verifier}' must record the identity of the downloaded "
                "assets as `verified_assets` before it finishes, so a pass on old assets "
                "cannot clear a failure on their replacement"
            )
    serial = job.get("concurrency")
    group = serial.get("group") if isinstance(serial, dict) else None
    if not isinstance(serial, dict):
        return fail(
            f"{label}: job '{name}' has no shared per-tag concurrency group, so its "
            "failure reporter and passing closer can race and file two open alerts for "
            "one tag"
        )
    if group != VERIFY_REPORT_GROUP:
        return fail(
            f"{label}: job '{name}' concurrency group {group!r} is not keyed on the "
            "release tag, so two report jobs for the same tag can run at once and race "
            "to create and reopen the same report"
        )
    if serial.get("cancel-in-progress"):
        return fail(
            f"{label}: job '{name}' cancels a running report, so a failing verification's "
            "report can be stopped before it is written"
        )
    if serial.get("queue") != "max":
        return fail(
            f"{label}: job '{name}' has no `queue: max`, so a later report replaces a "
            "pending one for the same tag and its failure is never reported"
        )
    # The two steps read the conclusions themselves rather than `failure()` and
    # `success()`. Those report the report job's own status, and a job that
    # `if: always()` started has no failed needs inside it: the `failure()` guard was
    # skipped on a run whose Linux job had failed, and the `success()` guard then closed an
    # open report instead of filing one. The drill against a published tag is what showed
    # it, so the rule reads the guards the way GitHub does.
    filing_guard = str(step.get("if") or "")
    unread = [
        other
        for other in waited
        if f"needs.{other}.result == 'failure'" not in filing_guard
    ]
    if unread:
        names = ", ".join(f"'needs.{other}.result'" for other in unread)
        return fail(
            f"{label}: the step that files the issue is guarded by "
            f"{filing_guard.strip()!r} and never reads {names}: `failure()` reports the "
            "report job's own status, which `if: always()` leaves green, so the step is "
            "skipped on the run it exists for while the closer runs instead"
        )
    permissions = job.get("permissions")
    if not isinstance(permissions, dict) or permissions.get("issues") != "write":
        return fail(
            f"{label}: job '{name}' does not grant `issues: write`, so `gh issue create` "
            "is refused with a 403 that lands in a log nobody reads and the failure is "
            "reported nowhere"
        )
    env = job.get("env")
    if not isinstance(env, dict) or AUDIT_TITLE not in env:
        return fail(
            f"{label}: job '{name}' keeps no `{AUDIT_TITLE}` title, so the two steps "
            "search for different issues and the closer finds nothing to close"
        )
    tag = str(env.get("RELEASE_TAG") or "")
    if "event.release.tag_name" not in tag or "inputs.tag" not in tag:
        return fail(
            f"{label}: job '{name}' does not carry the tag in `RELEASE_TAG` from both "
            "`github.event.release.tag_name` and `inputs.tag`, so one of the two ways a "
            "verification starts reports no tag"
        )
    if env[AUDIT_TITLE] != f"Verify release: {tag} failed verification":
        return fail(f"{label}: the shared issue title must include the release tag")
    if not AUDIT_TITLE_USE.search(script):
        return fail(
            f"{label}: the step that files the issue names its own copy of the title "
            f"instead of reading `${AUDIT_TITLE}`, so a title edited in one place leaves "
            "the closer looking for an issue nobody filed"
        )
    if (step.get("env") or {}).get("GH_TOKEN") != AUDIT_TOKEN:
        return fail(
            f"{label}: the step that files the issue does not set `GH_TOKEN: "
            f"{AUDIT_TOKEN}`, so `gh` refuses the write and the failure it exists to "
            "report reaches nobody"
        )
    if (step.get("env") or {}).get("GH_REPO") != REPO_CONTEXT:
        return fail(
            f"{label}: the step that files the issue does not name `GH_REPO: "
            f"{REPO_CONTEXT}`, so a failed checkout — which leaves `gh` no `origin` to "
            "infer — would write a body and file nothing"
        )
    filing_env = step.get("env") or {}
    for key, value in VERIFY_ORDER_ENV.items():
        if filing_env.get(key) != value:
            return fail(
                f"{label}: the step that files the issue does not set `{key}: {value}`, "
                "so a failure report cannot carry the time its verification finished"
            )
    for key, value in VERIFY_ASSET_ENV.items():
        if filing_env.get(key) != value:
            return fail(
                f"{label}: the step that files the issue does not set `{key}: {value}`, "
                "so a pass cannot carry the identity of the assets it checked"
            )
    if not PIPEFAIL_SET.search(script):
        return fail(
            f"{label}: the step that files the issue does not run under `set -o "
            "pipefail`, so a failed `gh issue list` piped into `head` reads as \"no issue "
            "open\" and the step files a second one"
        )
    for asset in REPORT_ASSETS:
        if asset not in script:
            return fail(
                f"{label}: the report does not name {asset}, so the issue cannot say what "
                "the release serves — and a missing asset is itself the finding"
            )
    if VERIFY_ASSET_ID not in script:
        return fail(
            f"{label}: the report does not read the served archive hash through "
            f"`{VERIFY_ASSET_ID}`, so it cannot say where the digest diverged and the "
            "reader has to open the run log"
        )
    if not has_verify_issue_lookup(script):
        return fail(
            f"{label}: the step that files the issue does not read the issue through the "
            f"one lookup pinned as `VERIFY_ISSUE_LOOKUP` "
            "(--limit 1000), so an open issue for the tag is missed and the "
            "failure could be hidden"
        )
    if not all(line in script for line in ISSUE_CAP_LINES):
        return fail(
            f"{label}: the step that files the issue quotes its body without capping it "
            f"through `{ISSUE_CAP}`, so a long `gh` error can push the body past 65,536 "
            "characters and GitHub refuses it with a 422 that files nothing"
        )
    if ISSUE_COMMENT_COMMAND not in script:
        return fail(
            f"{label}: the step that files the issue does not comment on an open issue, so "
            "a later failure for the same tag is filed nowhere"
        )
    comment_at = script.find(ISSUE_COMMENT_COMMAND)
    state_at = script.find(VERIFY_ISSUE_STATE, comment_at)
    if state_at < 0 or state_at < comment_at:
        return fail(
            f"{label}: the step that files the issue does not reread the issue state "
            "after commenting, so a passing run that closed the issue hides the failure"
        )
    closed_at = script.find(VERIFY_CLOSED)
    if closed_at < 0 or closed_at < state_at:
        return fail(
            f"{label}: the step that files the issue does not check that the issue is "
            "closed after commenting"
        )
    closed_branch = branch_body(script, VERIFY_CLOSED) or ""
    if ISSUE_CREATE_COMMAND not in closed_branch:
        return fail(
            f"{label}: the step that files the issue does not create a new open issue "
            "when the commented issue is closed, so the failure is lost on a closed thread"
        )
    if ISSUE_REOPEN_COMMAND in script:
        return fail(
            f"{label}: the step that files the issue reopens a closed issue instead of "
            "creating a new open one, so a passing close cannot clear the alert"
        )
    for line, problem in (
        (VERIFY_STATE_SOURCE, "does not load the persistent pass record functions"),
        (VERIFY_SUPERSEDED_GUARD, "does not suppress a report superseded by a pass"),
        (VERIFY_REPLACE_GUARD, "does not check the pass again before creating an issue"),
        ('result_marker failure linux "$linux_failure" "$linux_failure_assets" "$run_id"', "does not record the Linux failure order and asset identity"),
        ('result_marker failure windows "$windows_failure" "$windows_failure_assets" "$run_id"', "does not record the Windows failure order and asset identity"),
        (VERIFY_RECHECK_REPORT, "does not report an inconclusive asset recheck"),
        ('result_marker pass linux "$VERIFY_ORDER" "$VERIFY_ASSETS"', "does not include the Linux pass marker in a failure report"),
        ('result_marker pass windows "$VERIFY_WINDOWS_ORDER" "$VERIFY_WINDOWS_ASSETS"', "does not include the Windows pass marker in a failure report"),
        ("printf '\\n%s\\n' \"$marker\"", "does not write the failure markers into the body"),
        ("if ! record_passes; then", "does not continue reporting when pass history cannot be read or saved"),
        ("unjudged_failure=true", "does not treat a failed job without a completion stamp as current"),
        ("refresh_covering_passes", "does not require a pass to match the assets served now"),
        (VERIFY_RECONCILE, "does not reconcile an alert after a mixed run records the last pass"),
    ):
        if line not in script:
            return fail(f"{label}: the step that files the issue {problem}")
    if not (
        0 <= command_at(script, DOWNLOAD_COMMAND)
        < command_at(script, SERVED_ASSET_CALL)
        < command_at(script, RECORD_PASSES_CALL)
    ):
        return fail(
            f"{label}: the step that files the issue must download and read the assets "
            "served now before it records or compares passes"
        )
    guard_at = script.find(VERIFY_SUPERSEDED_GUARD)
    suppressed = branch_body(script, VERIFY_SUPERSEDED_GUARD) or ""
    recheck_at = script.find(VERIFY_RECHECK_REPORT)
    if (
        not 0 <= script.find("record_passes") < guard_at
        or "exit 0" not in suppressed
        or VERIFY_RECONCILE not in suppressed
    ):
        return fail(
            f"{label}: the failure step must record passes, reconcile superseded "
            "alerts, and skip superseded reports"
        )
    if 'gh issue comment "$number" --body "$pass_marker"' not in suppressed:
        return fail(
            f"{label}: the failure step does not save a mixed run's pass to the "
            "open alert when the verification history cannot store it"
        )
    initial = script[:guard_at] if guard_at >= 0 else script
    reclassify_at = command_at(initial, VERIFY_RECLASSIFY_COMMAND)
    if reclassify_at < 0:
        return fail(
            f"{label}: the step that files the issue does not recompute failure "
            "currency from the refreshed covering passes"
        )
    if not 0 <= recheck_at < guard_at:
        return fail(
            f"{label}: the failure step must re-check served assets before deciding "
            "whether a failure is current"
        )
    if not (
        0 <= command_at(initial, VERIFY_REFRESH_PASSES_COMMAND) < reclassify_at
    ):
        return fail(
            f"{label}: the failure step does not compare each failed platform's asset "
            "identity with the refreshed covering passes before deciding whether the "
            "failure is current"
        )
    if script.count(VERIFY_RECHECK_REPORT) < 3:
        return fail(
            f"{label}: the failure step does not report an inconclusive asset recheck in "
            "the suppression path and both creation paths"
        )
    creates = command_count(script, ISSUE_CREATE_COMMAND)
    creation_paths = (
        closed_branch,
        branch_else_body(script, 'if [ -n "$number" ]; then') or "",
    )
    for path in creation_paths:
        if not creation_path_ok(path, creates):
            return fail(
                f"{label}: the step that files the issue runs `gh issue create` outside "
                "the branch that checks for a newer passing result after recomputing "
                "failure currency from refreshed passes and rebuilding the report in "
                "one of the two creation paths"
            )

    if not closers:
        return fail(
            f"{label} never closes the report issue: a passing verification leaves an "
            "issue open over a release that is fine again, where it reads as current"
        )
    closed_step = closers[0][2]
    closed = closed_step["run"]
    for what, text in (
        ("the step that files the issue", script),
        ("the step that closes the issue", closed),
    ):
        block = command_block(text, DOWNLOAD_COMMAND)
        missing_patterns = [
            asset for asset in REPORT_ASSETS if f"--pattern {asset}" not in block
        ]
        if missing_patterns:
            return fail(
                f"{label}: {what} does not download {', '.join(missing_patterns)} "
                "with `--pattern`, so a missing asset reads as the served pair and can "
                "clear or suppress a failure"
            )
    close_guard = str(closed_step.get("if") or "")
    unclosed = [
        other
        for other in waited
        if f"needs.{other}.result == 'success'" not in close_guard
    ]
    if unclosed:
        names = ", ".join(f"'needs.{other}.result'" for other in unclosed)
        return fail(
            f"{label}: the step that closes the issue is guarded by "
            f"{close_guard.strip()!r} and never reads {names}: `success()` reports the "
            "report job's own status, which `if: always()` leaves green, so the closer runs "
            "on a failed verification and closes the report of the fault it describes"
        )
    state_script = str(env.get("VERIFY_STATE") or "")
    if not AUDIT_TITLE_USE.search(state_script):
        return fail(
            f"{label}: the shared alert reconciliation names its own copy of the title "
            f"instead of reading `${AUDIT_TITLE}`"
        )
    if (closed_step.get("env") or {}).get("GH_TOKEN") != AUDIT_TOKEN:
        return fail(
            f"{label}: the step that closes the issue does not set `GH_TOKEN: "
            f"{AUDIT_TOKEN}`, so `gh issue close` is refused and the issue outlives the "
            "fault"
        )
    closed_env = closed_step.get("env") or {}
    for key, value in VERIFY_ORDER_ENV.items():
        if closed_env.get(key) != value:
            return fail(
                f"{label}: the step that closes the issue does not set `{key}: {value}`, "
                "so a pass cannot be ordered against the failures it clears"
            )
    for key, value in VERIFY_ASSET_ENV.items():
        if closed_env.get(key) != value:
            return fail(
                f"{label}: the step that closes the issue does not set `{key}: {value}`, "
                "so a pass cannot carry the identity of the assets it checked"
            )
    if not PIPEFAIL_SET.search(closed):
        return fail(
            f"{label}: the step that closes the issue does not run under `set -o "
            "pipefail`, so a failed lookup reads as \"no issue open\" and the issue stays "
            "open while the step exits 0"
        )
    if not has_verify_issue_lookup(state_script):
        return fail(
            f"{label}: the shared release reporter state does not read the alert through "
            "the one lookup pinned as `VERIFY_ISSUE_LOOKUP` (--limit 1000), so a full "
            "issue list could leave the report open"
        )
    for line, problem in (
        (VERIFY_BODY_READ, "does not read the issue body"),
        (VERIFY_COMMENTS_READ, "does not read only bot-authored comments"),
        ("latest_order failure linux", "does not read the Linux failure order"),
        ("latest_order failure windows", "does not read the Windows failure order"),
        ("latest_matching_pass linux", "does not read a Linux pass that matches the served assets"),
        ("latest_matching_pass windows", "does not read a Windows pass that matches the served assets"),
        (VERIFY_ASSET_RECHECK + "() {", "has no post-close served-asset recheck helper"),
        (VERIFY_RECHECK_REPORT + "() {", "has no reporter for an inconclusive asset recheck"),
        (VERIFY_FAILURE_ORDER + "() {", "has no per-failure currency check"),
        (VERIFY_RECLASSIFY + "() {", "has no refreshed failure-currency helper"),
        (VERIFY_TRANSFER_PASSES + "() {", "has no fallback-pass transfer helper"),
        (VERIFY_OPEN_ALERT + "() {", "has no open-alert lookup helper"),
        (VERIFY_TRANSFER_FAILURES + "() {", "has no failure-marker transfer helper"),
        (VERIFY_JOURNAL_MERGE + "() {", "has no verification history merge helper"),
        (VERIFY_SUCCESSOR_COVERS + "() {", "has no successor failure-marker check"),
        (VERIFY_RESTORE_PENDING + "() {", "has no pending-alert restore helper"),
        ("latest_matching_pass_run", "does not read the run id of a matching pass"),
        (VERIFY_PENDING_NUMBER + "() {", "has no pending-reconciliation lookup"),
        (VERIFY_RECORD_PENDING + "() {", "does not record an alert as pending reconciliation"),
        (VERIFY_CLEAR_PENDING + "() {", "does not clear a pending reconciliation"),
        (VERIFY_PENDING_MARKER, "does not write a pending-reconciliation marker"),
        ('result_marker pass linux "$VERIFY_ORDER" "$VERIFY_ASSETS" "$run_id"', "does not record the run id with a Linux pass"),
        (r'select(.title == $journal_title and .user.login == \"github-actions[bot]\")', "does not authenticate the pass record"),
        ('-f state=closed --silent', "does not persist passing results in the pass record"),
        (VERIFY_RECONCILE + "() {", "has no shared alert reconciliation"),
        ("assets=$4", "does not write the checked asset identity into a marker"),
        (ISSUE_CLOSE_COMMAND, "does not close a cleared alert"),
        (ISSUE_REOPEN_COMMAND, "never reopens it when a newer failure arrives"),
        (VERIFY_ISSUE_STATE, "does not reread the alert issue state"),
        (VERIFY_CLOSED, "does not check that the alert issue is closed"),
        (VERIFY_ASSET_ID + "() {", "has no shared served-asset hash helper"),
        (REPORT_HASH, "does not hash the served archive"),
    ):
        if line not in state_script:
            return fail(f"{label}: the shared release reporter state {problem}")
    if "return 2" not in state_script or "return 1" not in state_script:
        return fail(
            f"{label}: the shared served-asset recheck does not distinguish an "
            "inconclusive read from a verified mismatch"
        )
    if not all(
        token in state_script
        for token in ("max_keys", "body_limit", "length(header)", "pending_out",
                      "pending[pcount]", "served_pair", "is_served_pair")
    ):
        return fail(
            f"{label}: the verification history merge does not bound the issue body "
            "by pass count and body length while keeping the latest pending record "
            "and the served pair's passes"
        )
    for what, text in (
        ("the step that files the issue", script),
        ("the step that closes the issue", closed),
    ):
        check_at = text.find(VERIFY_TAG_CHECK)
        use_at = command_at(text, DOWNLOAD_COMMAND)
        if check_at < 0 or (use_at >= 0 and check_at > use_at):
            return fail(
                f"{label}: {what} does not reject a tag that is not vMAJOR.MINOR.PATCH "
                "before `gh` reads it, so a dispatch tag starting with `-` can be parsed "
                "as an option"
            )
    if VERIFY_RECONCILE not in closed or not (
        0 <= closed.find(VERIFY_STATE_SOURCE) < closed.find("record_passes")
        < closed.find(VERIFY_RECONCILE)
    ):
        return fail(
            f"{label}: the closer must reconcile open alerts and must record a pass "
            "even when no alert is open"
        )
    if not (
        0 <= command_at(closed, DOWNLOAD_COMMAND)
        < command_at(closed, SERVED_ASSET_CALL)
        < command_at(closed, RECORD_PASSES_CALL)
    ):
        return fail(
            f"{label}: the closer must download and read the assets served now before it "
            "records a pass"
        )
    served_at = command_at(closed, SERVED_ASSET_CALL)
    record_at = command_at(closed, RECORD_PASSES_CALL)
    guard_at = closed.find(VERIFY_SERVED_ID_REQUIRED)
    guard_body = branch_body(closed, VERIFY_SERVED_ID_REQUIRED) or ""
    guard_end = guard_at + len(guard_body) if guard_at >= 0 else -1
    if not (
        served_at < guard_at < guard_end <= record_at and EXIT_FAILURE_COMMAND in guard_body
    ):
        return fail(
            f"{label}: the closer does not stop with a non-zero status inside the "
            "missing-identity branch before it records a pass, so it can leave or close "
            "an alert without knowing what is served"
        )
    if VERIFY_RESTORE_PENDING not in guard_body:
        return fail(
            f"{label}: the closer does not restore a pending alert before exiting over "
            "a failed download"
        )
    restore_body = shell_function_body(state_script, VERIFY_RESTORE_PENDING)
    if restore_body is None:
        return fail(f"{label}: the shared pending-alert restore helper has no body")
    if not has_failing_command(restore_body, 'state=$(gh issue view "$pending_number"'):
        return fail(
            f"{label}: the pending-alert restore helper does not return when the "
            "alert's state cannot be read, so it can clear the pending record with the "
            "alert still closed"
        )
    if not has_failing_command(restore_body, 'gh issue reopen "$pending_number"'):
        return fail(
            f"{label}: the pending-alert restore helper does not return when the "
            "alert cannot be reopened, so it can clear the pending record with the "
            "alert still closed"
        )
    if not has_failing_command(restore_body, VERIFY_CLEAR_PENDING):
        return fail(
            f"{label}: the pending-alert restore helper clears the pending record "
            "without returning when that update fails"
        )
    successor_covers_body = shell_function_body(state_script, VERIFY_SUCCESSOR_COVERS)
    if successor_covers_body is None:
        return fail(f"{label}: the shared successor failure-marker check has no body")
    if "read_alert_results" not in successor_covers_body or "grep -Fxv" not in successor_covers_body:
        return fail(
            f"{label}: the shared successor failure-marker check does not compare the "
            "pending issue's failure markers with the successor's body and comments"
        )
    if not (
        0
        <= restore_body.find(VERIFY_SUCCESSOR_COVERS)
        < restore_body.find(VERIFY_CLEAR_PENDING)
    ):
        return fail(
            f"{label}: the pending-alert restore helper clears the pending record without "
            "checking whether an open successor carries the pending issue's failure markers"
        )
    uncovered_branch = branch_body(restore_body, VERIFY_UNCOVERED_SUCCESSOR)
    if uncovered_branch is None or not any(
        runs_command(line, "return") or runs_command(line, "exit")
        for line in uncovered_branch.splitlines()
    ):
        return fail(
            f"{label}: the pending-alert restore helper clears the pending record when "
            "an open successor lacks the pending issue's failure markers"
        )
    transfer_body = shell_function_body(state_script, VERIFY_TRANSFER_FAILURES)
    if transfer_body is None:
        return fail(f"{label}: the shared failure-marker transfer helper has no body")
    if "linux_failure" in transfer_body or "windows_failure" in transfer_body:
        return fail(
            f"{label}: the failure-marker transfer helper copies only the highest order "
            "per platform instead of every current failure marker"
        )
    if (
        "served_id" not in transfer_body
        or "covering_linux_pass" not in transfer_body
        or "covering_windows_pass" not in transfer_body
    ):
        return fail(
            f"{label}: the failure-marker transfer helper does not apply the same "
            "currency test as the failure order lookup"
        )
    if (
        'result_marker pass linux "$VERIFY_ORDER" "$VERIFY_ASSETS"' not in closed
        or 'result_marker pass windows "$VERIFY_WINDOWS_ORDER" "$VERIFY_WINDOWS_ASSETS"' not in closed
    ):
        return fail(
            f"{label}: the step that closes the issue must include the checked asset "
            "identity in its pass markers"
        )
    helper_at = state_script.find(VERIFY_RECONCILE + "() {")
    helper = state_script[helper_at:]
    close_at = helper.find(ISSUE_CLOSE_COMMAND)
    before, after = helper[:close_at], helper[close_at:]
    if close_at < 0 or "$marker" not in after.splitlines()[0]:
        return fail(f"{label}: the shared alert reconciliation does not include the pass marker")
    if VERIFY_READ_FAILURE not in before or VERIFY_NEWER_FAILURE not in before:
        return fail(f"{label}: the shared alert reconciliation does not compare a newer failure before closing")
    if not (
        0 <= before.find(VERIFY_PENDING_NUMBER) < before.find(VERIFY_OPEN_ALERT)
        and VERIFY_RECORD_PENDING in before
    ):
        return fail(
            f"{label}: the shared alert reconciliation does not resume a recorded pending "
            "alert or record the alert as pending before closing it"
        )
    if VERIFY_TRANSFER_PASSES not in before:
        return fail(
            f"{label}: the shared alert reconciliation does not transfer fallback pass "
            "markers into the journal before closing an alert"
        )
    pending_branch = branch_body(before, VERIFY_NEWER_FAILURE) or ""
    pending_transfer = branch_body(pending_branch, VERIFY_NO_SUCCESSOR) or ""
    transfer_at = failing_command_at(
        pending_transfer, VERIFY_TRANSFER_FAILURES + ' "$successor"'
    )
    if transfer_at < 0:
        return fail(
            f"{label}: the shared alert reconciliation does not transfer a pending "
            "alert's current failure markers to an open successor before clearing the "
            "pending record"
        )
    clear_at = command_at(
        pending_branch, r"^[ \t]*" + re.escape(VERIFY_CLEAR_PENDING) + r"\b"
    )
    if clear_at < 0 or pending_branch.find(pending_transfer) + transfer_at >= clear_at:
        return fail(
            f"{label}: the shared alert reconciliation clears a pending record before "
            "transferring its current failure markers to an open successor"
        )
    if VERIFY_CLEAR_PENDING not in after:
        return fail(
            f"{label}: the shared alert reconciliation does not clear the pending record "
            "after the recheck and any required reopen"
        )
    if not (
        0 <= after.find(ISSUE_REOPEN_COMMAND) < after.find("return 2") < after.find(VERIFY_CLEAR_PENDING)
    ):
        return fail(
            f"{label}: the shared alert reconciliation does not restore the alert and "
            "return a non-zero status when the post-close asset recheck is inconclusive"
        )
    pre_else = branch_else_body(helper, VERIFY_NEWER_FAILURE) or ""
    if ISSUE_CLOSE_COMMAND not in pre_else:
        return fail(f"{label}: the shared alert reconciliation does not close only when no failure is current")
    if not 0 <= after.find("read_passes") < after.find(VERIFY_ASSET_RECHECK) < after.find(VERIFY_READ_FAILURE) < after.find(VERIFY_NEWER_FAILURE):
        return fail(f"{label}: the shared alert reconciliation does not reread the issue and pass record after the close, or does not re-check the served assets before deciding to reopen")
    outer = branch_body(after, VERIFY_NEWER_FAILURE) or ""
    if VERIFY_ISSUE_STATE not in outer or VERIFY_CLOSED not in outer:
        return fail(
            f"{label}: the shared alert reconciliation does not reread the state and "
            "check that it is closed inside the newer-failure branch"
        )
    inner = branch_body(outer, VERIFY_CLOSED) or ""
    if ISSUE_REOPEN_COMMAND not in inner:
        return fail(
            f"{label}: the shared alert reconciliation does not reopen inside both the "
            "newer-failure branch and the CLOSED branch"
        )
    if VERIFY_OPEN_ALERT not in inner:
        return fail(
            f"{label}: the shared alert reconciliation does not check for an open "
            "successor before reopening a closed alert"
        )
    if not successor_controls_reopen(inner):
        return fail(
            f"{label}: the shared alert reconciliation does not condition reopening "
            "on there being no distinct open successor"
        )
    changed = branch_body(after, VERIFY_ASSETS_CHANGED) or ""
    if VERIFY_ISSUE_STATE not in changed or VERIFY_CLOSED not in changed or ISSUE_REOPEN_COMMAND not in changed:
        return fail(
            f"{label}: the shared alert reconciliation does not reopen inside the CLOSED "
            "branch when the served assets change after the close"
        )
    if VERIFY_OPEN_ALERT not in changed:
        return fail(
            f"{label}: the shared alert reconciliation does not check for an open "
            "successor before restoring a closed alert after a changed asset read"
        )
    if not successor_controls_reopen(changed):
        return fail(
            f"{label}: the shared alert reconciliation does not condition restoring a "
            "closed alert on there being no distinct open successor"
        )
    if VERIFY_RECHECK_INCONCLUSIVE not in changed:
        return fail(
            f"{label}: the shared alert reconciliation does not keep the "
            "inconclusive-recheck branch when the served assets change after the close"
        )
    inconclusive = branch_body(changed, VERIFY_RECHECK_INCONCLUSIVE) or ""
    if executable_command_count(inconclusive, ISSUE_REOPEN_COMMAND) == 0:
        return fail(
            f"{label}: the shared alert reconciliation does not reopen the alert when "
            "the post-close asset recheck is inconclusive"
        )

    # The drill is what makes the two steps above reachable on GitHub at all, since the
    # other way is a real broken release on a published tag. It is held to the shape that
    # reaches them: an input a schedule or a release event cannot set, a step in a job the
    # report waits on that actually fails it, and a reporter that says on its first line
    # that the run was a drill rather than a verification that found something.
    spec = data.get("on", data.get(True, MISSING))
    events = event_map(spec) if spec is not MISSING else None
    dispatch = events.get("workflow_dispatch") if isinstance(events, dict) else None
    declared = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    tag_input = declared.get(TAG_INPUT) if isinstance(declared, dict) else None
    if not isinstance(tag_input, dict):
        return fail(
            f"{label}: workflow_dispatch declares no {TAG_INPUT!r} input, so a dispatch "
            "carries no tag to verify and the report it files names no release"
        )
    if tag_input.get("required") is not True:
        return fail(
            f"{label}: the {TAG_INPUT!r} input is not `required: true`, so a dispatch can "
            "start with no tag, verify nothing and file a report naming no release"
        )
    asked = declared.get(REPORT_DRILL_INPUT) if isinstance(declared, dict) else None
    if not isinstance(asked, dict):
        return fail(
            f"{label}: workflow_dispatch declares no {REPORT_DRILL_INPUT!r} input, so "
            "nothing can ask for the drill and the report steps can only be exercised by "
            "a real broken release"
        )
    if str(asked.get("type") or "") != "boolean":
        return fail(
            f"{label}: the {REPORT_DRILL_INPUT!r} input is {asked.get('type')!r}, not "
            "'boolean', so the string 'false' from a plain dispatch reads as true and "
            "drills the reporter instead of verifying the release"
        )
    if asked.get("default") is not False:
        return fail(
            f"{label}: the {REPORT_DRILL_INPUT!r} input defaults to "
            f"{asked.get('default')!r} instead of false, so a dispatch that asks for "
            "nothing files a drilled issue instead of verifying the release"
        )
    guard = re.compile(r"\binputs\." + re.escape(REPORT_DRILL_INPUT) + r"\b")
    drills = [
        (job_name, step)
        for job_name, job in jobs.items()
        if isinstance(job, dict)
        for step in job.get("steps") or ()
        if isinstance(step, dict) and REPORT_DRILL_MARKER in str(step.get("run") or "")
    ]
    if not drills:
        return fail(
            f"{label}: no step writes the canned {REPORT_DRILL_MARKER!r} failure, so the "
            "report steps can only be exercised by a real broken release"
        )
    for job_name, drill in drills:
        run = str(drill.get("run") or "")
        who = drill.get("name")
        where = "the drill step" + (f" {who!r}" if who else "")
        if job_name not in waited:
            return fail(
                f"{label}: {where} fails job '{job_name}', which the report does not "
                "wait on, so the reporter never runs for it and the drill proves nothing"
            )
        if not guard.search(str(drill.get("if") or "")):
            return fail(
                f"{label}: {where} is not gated on inputs.{REPORT_DRILL_INPUT}, so every "
                "release event would fail on the canned output and file an issue over a "
                "release nobody verified"
            )
        if not re.search(r"^\s*exit\s+[1-9][0-9]*\s*$", run, re.MULTILINE):
            return fail(
                f"{label}: {where} never exits non-zero, so the verification passes and "
                "the reporter takes its `success()` branch, closing an issue instead of "
                "filing one"
            )
    asked_at = guard.search(script)
    if asked_at is None:
        return fail(
            f"{label}: the reporter never reads inputs.{REPORT_DRILL_INPUT}, so a "
            f"drilled run files an issue opening with {REPORT_CLAIM!r}, which claims a "
            "verification that found a broken release when none ran"
        )
    drilled = branch_body(script, "inputs." + REPORT_DRILL_INPUT) or ""
    if REPORT_DRILL_HONEST not in script:
        return fail(
            f"{label}: the report no longer prints {REPORT_DRILL_HONEST!r}, the sentence "
            "a drilled issue opens with, so nothing tells its reader the run was asked for"
        )
    if REPORT_DRILL_HONEST not in drilled:
        return fail(
            f"{label}: the report does not print {REPORT_DRILL_HONEST!r} inside the "
            f"branch inputs.{REPORT_DRILL_INPUT} selects, so a drilled issue reads as a "
            "verification that failed"
        )
    if REPORT_CLAIM in script and script.index(REPORT_CLAIM) < asked_at.start():
        return fail(
            f"{label}: the report prints {REPORT_CLAIM!r}, the wording a real failure "
            f"uses, before it reads inputs.{REPORT_DRILL_INPUT}, so a drilled run's issue "
            "still opens by claiming a verification failed"
        )
    print(
        f"ok {label}: reports a failed verification in one issue naming the tag, both "
        "assets and the digest the served archive diverges at, and drills both report "
        "steps on demand"
    )


GROUP_EXPRESSION = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)
GROUP_LITERAL = re.compile(r"^\s*'((?:[^']|'')*)'\s*$")


def resolve_literal_group(value):
    """Replace `${{ 'literal' }}` segments in a concurrency group with the literal text.

    GitHub evaluates both spellings to the same group name, so comparing the raw strings
    would miss a job that joins the workflow's group through a quoted expression.
    """
    def replace(match):
        literal = GROUP_LITERAL.match(match.group(1))
        if not literal:
            return match.group(0)
        return literal.group(1).replace("''", "'")

    return GROUP_EXPRESSION.sub(replace, value)


def group_keys_on_run_id(value):
    """Whether a concurrency group inserts the actual github.run_id value.

    A quoted literal such as `${{ 'github.run_id' }}` resolves to the text
    `github.run_id` on every run, so it is a shared group. A compound expression that
    merely mentions github.run_id is not proven unique either.
    """
    expressions = GROUP_EXPRESSION.findall(value)
    if not expressions:
        return False
    has_run_id = False
    for expression in expressions:
        if GROUP_LITERAL.match(expression):
            continue
        if expression.strip() != RUN_ID_EXPRESSION:
            return False
        has_run_id = True
    return has_run_id


def check_concurrency(label, data):
    """Every workflow in `CONCURRENCY_WORKFLOWS` must give each run a group of its own.

    A shared group is how a queued run is lost: GitHub keeps one working and one pending
    run per group, and the next arrival replaces the pending one even with
    `cancel-in-progress: false`. Keying on the run id makes the group unique, so nothing
    can join it and no run can be replaced while it waits.
    """
    block = data.get("concurrency")
    if block is None:
        return fail(
            f"{label} has no concurrency group; every run must get a group of its own "
            "keyed on github.run_id"
        )
    if isinstance(block, str):
        group = block
    elif isinstance(block, dict):
        group = block.get("group")
    else:
        group = None
    if not isinstance(group, str) or not group.strip():
        return fail(f"{label}: concurrency.group must be an expression, got {block!r}")
    if RUN_ID_EXPRESSION not in group:
        return fail(
            f"{label}: concurrency.group {group!r} does not key on github.run_id; a group "
            "shared by a ref or tag keeps one pending run and the next push or dispatch "
            "replaces it, so the waiting run is cancelled instead of starting"
        )
    print(f"ok {label}: concurrency group is unique per run")


# A `run:` line built only from these prints, succeeds or exits 0, and installs nothing.
NOOP_COMMANDS = {"echo", "true", ":", "exit"}
SHELL_OPERATORS = (">", "<", "|", "&")
# Fetching the repository sets up the workspace, not the toolchain the checks need.
CHECKOUT_ACTIONS = {"actions/checkout"}


def is_noop_run(script):
    """True when a `run:` block only prints or does nothing at all.

    Blank lines and comments never count as work in either direction. A redirect, pipe or
    background operator does something with the output, so a line carrying one is work
    even when it starts with `echo`.
    """
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if any(operator in stripped for operator in SHELL_OPERATORS):
            return False
        words = stripped.split()
        if words[0] not in NOOP_COMMANDS:
            return False
        if words[0] == "exit" and words[1:] not in ([], ["0"]):
            return False
    return True


def step_prepares_environment(step):
    """True when a step installs or configures something the task will use.

    A checkout only fetches the repository, and a step that just prints does nothing at
    all; either can be the whole job and the agent still starts on a bare runner.
    """
    if not isinstance(step, dict):
        return False
    action = step.get("uses")
    if isinstance(action, str) and action.strip():
        return action.split("@", 1)[0].strip() not in CHECKOUT_ACTIONS
    script = step.get("run")
    return isinstance(script, str) and not is_noop_run(script)


def check_copilot_setup_steps(label, data):
    """The workflow, the job Copilot runs and the work its steps do must all survive.

    Copilot coding agent reads one job, by name, from one file. A deleted or renamed file,
    a renamed job, or a job left with nothing but an `echo` or a checkout satisfies every
    other rule here and leaves a repository GitHub runs happily; the only sign is the
    agent starting each task without what the file exists to install.
    """
    if data is None:
        return fail(
            f"{label} is missing; Copilot coding agent reads the `copilot-setup-steps` "
            "job from this exact path, so deleting or renaming the file disables the "
            "setup with nothing red to show it"
        )

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping, so its setup job cannot be checked")

    job = jobs.get(COPILOT_JOB)
    if job is None:
        present = ", ".join(repr(name) for name in jobs)
        return fail(
            f"{label} has no job named {COPILOT_JOB!r} (jobs: {present}); Copilot "
            "coding agent runs that exact name and ignores every other, so the setup "
            "silently stops happening"
        )
    if not isinstance(job, dict):
        return fail(f"{label}: job {COPILOT_JOB!r} must be a mapping, got {job!r}")

    steps = job.get("steps")
    if steps is not None and not isinstance(steps, list):
        return fail(f"{label}: job {COPILOT_JOB!r} steps must be a list, got {steps!r}")
    if not steps:
        return fail(
            f"{label}: job {COPILOT_JOB!r} has no steps; Copilot would run it and hand "
            "each task a runner without the runtimes the file exists to install"
        )

    preparing = sum(1 for step in steps if step_prepares_environment(step))
    if not preparing:
        return fail(
            f"{label}: job {COPILOT_JOB!r} has {len(steps)} step(s) and none of them "
            "prepares the environment: a checkout only fetches the repository, and "
            "`echo`, `true` or `exit 0` do nothing, so Copilot would hand each task a "
            "runner with nothing installed"
        )
    print(
        f"ok {label}: job {COPILOT_JOB!r} keeps its name and {preparing} preparing step(s)"
    )


def jobs_running(jobs, *needles):
    """Every job with one `run:` step naming all the needles, as (job, runner, script)."""
    found = []
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        steps = job.get("steps") if isinstance(job.get("steps"), list) else []
        for step in steps:
            if not isinstance(step, dict):
                continue
            script = str(step.get("run") or "")
            if all(needle in script for needle in needles):
                found.append((name, str(job.get("runs-on") or ""), script))
                break
    return found


def check_macos_checks(label, data):
    """The scheduled macOS run must keep its triggers, its shared call and the vector job.

    No run of its own would notice these going: it gates no push or release, so a dropped
    `schedule` means GitHub never creates the run — and, with no `schedule:` left in the
    file, leaves the list of scheduled workflows `Tools/check-audit-runs.py` ages, so the
    silence is not reported there either — a dropped `workflow_dispatch` leaves no way to
    ask for one, and a call moved onto another runner — or replaced by an inline copy of
    the steps — stops covering macOS while every run stays green. The same is true
    of the LibreSSL vector job: deleted, moved off macOS or run without the flag that
    requires LibreSSL, it leaves every run green and the claim about the system binary
    unchecked.
    """
    if data is None:
        return fail(
            f"{label} is missing; no workflow would run the checks on macOS, and every "
            "push would stay green"
        )

    before = len(problems)
    # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
    spec = data.get("on", data.get(True, MISSING))
    if spec is MISSING:
        fail(f"{label} has no on: trigger block, so it never runs")
    else:
        mapping = event_map(spec)
        if mapping is None:
            fail(f"{label}: on: must be a mapping, a list or an event name")
        else:
            crons = [
                entry["cron"]
                for entry in mapping.get("schedule") or []
                if isinstance(entry, dict) and entry.get("cron")
            ]
            if "schedule" not in mapping or not crons:
                fail(
                    f"{label} has no schedule cron, so the daily macOS run is gone and "
                    "only a manual dispatch would run its checks"
                )
            if "workflow_dispatch" not in mapping:
                fail(
                    f"{label} no longer triggers on workflow_dispatch, so a run cannot "
                    "be requested from the Actions tab when the schedule is off"
                )

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping, so its call cannot be checked")

    calls = [
        job
        for job in jobs.values()
        if isinstance(job, dict) and str(job.get("uses") or "").endswith(CHECKS_WORKFLOW)
    ]
    if not calls:
        fail(
            f"{label}: no job calls .github/workflows/{CHECKS_WORKFLOW}, so the macOS run "
            "either checks nothing or carries its own copy of the steps, which is the "
            "drift the shared workflow exists to prevent"
        )
    else:
        runners = []
        for job in calls:
            inputs = job.get("with") if isinstance(job.get("with"), dict) else {}
            runners.append(str(inputs.get("runner") or ""))
        if not any("macos" in runner.lower() for runner in runners):
            fail(
                f"{label}: the {CHECKS_WORKFLOW} call passes runner {runners[0]!r}, so the "
                "checks would run on another platform and the macOS support they exist to "
                "cover would go untested"
            )

    vectors = jobs_running(jobs, LIBRESSL_SCRIPT)
    if not vectors:
        fail(
            f"{label}: no job runs {LIBRESSL_SCRIPT}, so nothing checks that the system "
            "LibreSSL accepts the key-derivation flags the encrypted archive uses and "
            "derives the OpenSSL 3 key"
        )
    for name, runner, script in vectors:
        if LIBRESSL_FLAG not in script:
            fail(
                f"{label}: job {name!r} runs {LIBRESSL_SCRIPT} without {LIBRESSL_FLAG}, so "
                "a runner whose openssl is no longer LibreSSL would pass while the claim "
                "went unchecked"
            )
        if LIBRESSL_BINARY not in script:
            fail(
                f"{label}: job {name!r} runs {LIBRESSL_SCRIPT} without {LIBRESSL_BINARY}, so "
                "the check reads `openssl` from PATH; the runner image puts Homebrew's "
                "OpenSSL there first, and the system LibreSSL goes untested"
            )
        if "macos" not in runner.lower():
            fail(
                f"{label}: job {name!r} runs {LIBRESSL_SCRIPT} on {runner!r}; macOS's "
                "LibreSSL is the binary the claim is about, so anywhere else the check "
                "proves another openssl"
            )

    traces = jobs_running(jobs, TRACE_SCRIPT)
    if not traces:
        fail(
            f"{label}: no job runs {TRACE_SCRIPT}, so nothing executes the traceroute "
            "macOS ships; the shared checks put a stub ahead of it on PATH, and a trace "
            "that stopped working on macOS would stay green"
        )
    for name, runner, script in traces:
        if TRACE_FLAG not in script:
            fail(
                f"{label}: job {name!r} runs {TRACE_SCRIPT} without {TRACE_FLAG}, so it "
                "compares the servers on a stubbed trace and never runs the binary"
            )
        if "macos" not in runner.lower():
            fail(
                f"{label}: job {name!r} runs {TRACE_SCRIPT} on {runner!r}; the "
                "traceroute macOS ships is the one the claim is about, so anywhere else "
                "proves another platform's"
            )
    if len(problems) == before:
        print(
            f"ok {label}: calls {CHECKS_WORKFLOW} on macOS, runs the LibreSSL vector and a "
            "live trace, with a daily schedule and a dispatch trigger"
        )


def runner_values(job):
    """Every value a job's runner could come from: `runs-on` and its whole matrix.

    A matrix moves a job onto another runner without touching `runs-on`: the job reads
    `${{ matrix.os }}`, a matrix key lists the labels, and an `include` entry can replace
    `runs-on` outright. Every string in the matrix is collected, so a macOS label in any
    of them is seen whether or not the expression names that key.
    """
    values = []
    runs_on = job.get("runs-on")
    if isinstance(runs_on, str):
        values.append(runs_on)
    elif isinstance(runs_on, list):
        values.extend(str(value) for value in runs_on)
    matrix = (job.get("strategy") or {}).get("matrix") or {}
    if not isinstance(matrix, dict):
        return values
    for key, value in matrix.items():
        if key == "include" and isinstance(value, list):
            for entry in value:
                if not isinstance(entry, dict):
                    continue
                values.extend(
                    str(item) for item in entry.values() if isinstance(item, str)
                )
        elif isinstance(value, list):
            values.extend(str(item) for item in value if isinstance(item, str))
        elif isinstance(value, str):
            values.append(value)
    return values


def macos_workflow_names(name=None):
    """Every spelling a `workflow_run` trigger could use for the macOS workflow."""
    names = {MACOS_WORKFLOW, f".github/workflows/{MACOS_WORKFLOW}"}
    if isinstance(name, str) and name.strip():
        names.add(name.strip())
    return {value.lower() for value in names}


def check_macos_outside_gate(label, data, macos_name=None):
    """A workflow that gates every push must neither call, host nor wait on the macOS run.

    The macOS checks are scheduled precisely so no macOS runner sits in front of a push
    or a tag. Calling `macos.yml` from a gated workflow, adding a job that can land on a
    macOS runner — through `runs-on`, a matrix value or an expression nothing here can
    resolve — or hanging the workflow off the macOS run with `on: workflow_run`, puts
    that capacity back in the gate with every other rule still quiet.
    """
    before = len(problems)
    for where, value in uses_entries(data):
        if MACOS_WORKFLOW not in value:
            continue
        fail(
            f"{label}: {where} uses {value!r}; the macOS run is deliberately outside "
            "this gate, so calling it puts a macOS runner back in front of every push "
            "and tag"
        )

    spec = data.get("on", data.get(True, MISSING))
    mapping = event_map(spec) if spec is not MISSING else None
    upstream = (mapping or {}).get("workflow_run")
    workflows = (upstream or {}).get("workflows") if isinstance(upstream, dict) else None
    if isinstance(workflows, str):
        workflows = [workflows]
    names = macos_workflow_names(macos_name)
    for workflow in workflows or []:
        if str(workflow).strip().lower() in names:
            fail(
                f"{label}: on.workflow_run waits on {workflow!r}; the macOS run is "
                "deliberately outside this gate, so the workflow would wait on a macOS "
                "runner again"
            )

    for name, job in (data.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        values = runner_values(job)
        runners = [value for value in values if "macos" in value.lower()]
        if runners:
            fail(
                f"{label}: job {name!r} runs on {runners[0]!r}; a macOS job in this "
                "workflow holds every push and tag on macOS capacity, which is the "
                "policy macos.yml exists to keep out of the gate"
            )
            continue
        runs_on = str(job.get("runs-on") or "")
        if "${{" in runs_on and "matrix." not in runs_on:
            fail(
                f"{label}: job {name!r} sets runs-on {runs_on!r}, which resolves "
                "outside its matrix, so it cannot be shown to stay off macOS; a macOS "
                "runner here holds every push and tag"
            )
    if len(problems) == before:
        print(f"ok {label}: no job calls {MACOS_WORKFLOW} or runs on macOS")


def check_shared_checks(label, data):
    """The shared workflow must stay callable and keep each of its six checks.

    `ci.yml` and `macos.yml` both call it, so it is the only copy of these commands:
    emptied or trimmed, both callers still run green with those checks gone, on Linux and
    macOS alike.
    """
    before = len(problems)
    # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
    spec = data.get("on", data.get(True, MISSING))
    mapping = event_map(spec) if spec is not MISSING else None
    if not isinstance(mapping, dict) or "workflow_call" not in mapping:
        fail(
            f"{label} has no on: workflow_call trigger, so neither ci.yml nor macos.yml "
            "can reach its checks"
        )

    scripts = [script for _, script, _ in run_blocks(data)]
    complete = 0
    for name, needles in MACOS_CHECKS:
        missing = [
            needle for needle in needles if not any(needle in script for script in scripts)
        ]
        if not missing:
            complete += 1
            continue
        fail(
            f"{label}: nothing runs {' or '.join(repr(needle) for needle in missing)}; "
            f"that removes {name} from the only copy of the checks, which `ci.yml` and "
            "`macos.yml` both call, so no run would turn red"
        )
    if len(problems) == before:
        print(f"ok {label}: {complete} check(s), callable by ci.yml and macos.yml")


def is_daily(cron):
    """True when a cron expression fires on some time of every single day."""
    fields = cron.split()
    return len(fields) == 5 and all(field == "*" for field in fields[2:])


def is_weekly(cron):
    """True when a cron expression fires at least once in every week.

    Any day of the week comes round within seven days, `*` included, so only a day of the
    month or a month can make a slot rarer than that: `37 21 1 * *` is due once in thirty
    days and `37 21 * 12 *` once a year.
    """
    fields = cron.split()
    return len(fields) == 5 and fields[2] == "*" and fields[3] == "*"


def branch_pattern(pattern):
    """One GitHub branch-filter pattern, as a regular expression.

    GitHub's glob is not `fnmatch`'s: `*` matches any run without a `/`, `**` any run at
    all, `?` and `+` are quantifiers on the character before them — zero or one, and one
    or more — and brackets hold a class, `[!x]` negated. A pattern outside that spelling
    is matched literally.
    """
    out = ""
    index = 0
    while index < len(pattern):
        char = pattern[index]
        if char == "*" and pattern[index + 1 : index + 2] == "*":
            out += ".*"
            index += 2
            continue
        if char == "*":
            out += "[^/]*"
        elif char in "?+":
            # A quantifier on the character before it, and a literal when it leads.
            out += char if out else re.escape(char)
        elif char == "[":
            end = pattern.find("]", index + 1)
            if end == -1:
                out += r"\["
            else:
                body = pattern[index + 1 : end]
                out += "[" + ("^" + body[1:] if body.startswith("!") else body) + "]"
                index = end + 1
                continue
        else:
            out += re.escape(char)
        index += 1
    return out


def branch_filter_matches(patterns, name):
    """Whether GitHub's branch filter would run for `name`, with its patterns in order.

    A list is read left to right and the last pattern that matches decides, so a leading
    `!` excludes what an earlier pattern included: `["*", "!main"]` runs everything but
    `main`, and `["*", "!main", "main"]` runs for it again.
    """
    decision = False
    for pattern in patterns:
        pattern = str(pattern)
        negated = pattern.startswith("!")
        body = pattern[1:] if negated else pattern
        if re.fullmatch(branch_pattern(body), name):
            decision = not negated
    return decision


def push_trigger_problem(value):
    """Why a `push:` trigger would not refresh an audit on a merge, or None.

    A bare `push:`, and a mapping with no filter, run for every branch push and so reach
    `main` — unless the mapping filters only tags, in which case GitHub runs no branch
    push at all, or filters by `paths`/`paths-ignore`, in which case some merges run
    nothing: `paths` needs every changed file to match it, and `paths-ignore` runs only
    when a changed file falls outside it. A `branches:` list keeps the last pattern that
    matches, so
    `["*", "!main"]` does not reach `main` while `["*", "!main", "main"]` does, and a
    `branches-ignore:` list keeps it out when one of its patterns matches. Anything that is
    neither a mapping nor null is not a trigger GitHub can read, so it refreshes nothing.
    """
    if value is None:
        return None
    if not isinstance(value, dict):
        return f"its push trigger is {value!r} rather than a mapping, which GitHub cannot read"
    for key in ("paths", "paths-ignore"):
        if key in value:
            return f"its push trigger filters by {key}"
    ignored = value.get("branches-ignore")
    if isinstance(ignored, str):
        ignored = [ignored]
    if ignored and branch_filter_matches(ignored, "main"):
        return "its push trigger does not reach `main`"
    branches = value.get("branches")
    if branches is None:
        if value.get("tags") or value.get("tags-ignore"):
            return "its push trigger does not reach `main`"
        return None
    if isinstance(branches, str):
        branches = [branches]
    if not branch_filter_matches(branches, "main"):
        return "its push trigger does not reach `main`"
    return None


def audit_body_script(label, body, entry, drill, drift, sources):
    """An audit that composes its issue body in a Tools script, held through that script.

    The step no longer holds a branch, so the four branches are pinned here instead. The
    step has to start the script as its own command — `echo sh Tools/...` is a mention, not
    a run, and `Tools/...sh.bak` is another file — and hand it, on its own continued lines,
    the arguments it refuses to work without and every drill input beside its own flag. It
    has to keep a body for the run where the script composed nothing at all: a failed
    checkout, an unreadable script, or one that exited nonzero — the failure this step is
    for. The script must still print the wording a real failure uses, and each drill's
    sentence must sit inside the guard that drill sets, in the branch that drill reaches —
    a sentence moved into another branch prints for a real failure, one left outside its
    guard prints on every run of the branch, and a second copy anywhere else prints both.
    """
    script = body["script"]
    reporter = entry["script"]
    runner = re.compile(r"(?m)^\s*(?:sh|bash|dash)\s+" + re.escape(script) + r"(?=\s|$)")
    call = runner.search(reporter)
    if not call:
        fail(
            f"{label}: the step that reports a failure does not run {script} through sh "
            "as a command of its own, so the issue body is never composed and the branches "
            "it composes are only exercised by a dispatch"
        )
    # The composer's own lines: the invocation and the continuations it is broken across,
    # so an argument named in a comment or in the fallback body is not read as one of the
    # composer's.
    block = ""
    if call:
        lines = reporter[call.start() :].splitlines()
        kept = [lines[0]]
        for line in lines[1:]:
            if not kept[-1].rstrip().endswith("\\"):
                break
            kept.append(line)
        block = "\n".join(kept)
    if body["fallback"] not in reporter:
        fail(
            f"{label}: the step that reports a failure has no body of its own for a run "
            f"where {script} composed nothing, so that failure would file no issue at all"
        )
    # The file the composer writes and the fallback overwrites, held once the composer is
    # actually there to write one; with no invocation the check above has already said why.
    target = re.search(r">\s*(\S+)", block) if block else None
    if call and target is None:
        fail(
            f"{label}: the step does not write {script}'s output to a body file, so the "
            "issue commands have nothing to file"
        )
    elif call:
        path = target.group(1)
        if not re.search(r"\|\|\s*rm\s+-f\s+" + re.escape(path), block):
            fail(
                f"{label}: the composer's command does not drop {path} when it fails, so a "
                "half-written body would be filed as if the audit had read the ruleset"
            )
        elif not re.search(r"!\s*-s\s+" + re.escape(path), reporter):
            fail(
                f"{label}: the step does not test that {path} exists before writing its own "
                "body, so a script that exits nonzero would leave no issue at all"
            )
        elif body["fallback"] in reporter and not re.search(
            re.escape(body["fallback"]) + r"[^>]*>\s*" + re.escape(path), reporter
        ):
            fail(
                f"{label}: the step prints {body['fallback']!r} but not into {path}, so the "
                "body it falls back to is never the one the issue commands read"
            )
    for argument in ("--log", "--run-url"):
        if block and not passes_argument(block, argument):
            fail(
                f"{label}: the step that reports a failure never passes {argument} a "
                f"value to {script}, which refuses to compose a body without it, so the "
                "issue step would fail without filing anything"
            )
    offered = [(drill, "the failure drill")]
    if drift:
        offered.append((drift, "the drift drill"))
    for shape in (drill.get("shapes") or {}).values():
        offered.append((shape, f"the {shape['what']}"))
    # The partial drill has no branch in the body: its sentence is the closer's, and the
    # composer only names it in the drill list a dispatch's issue prints. It is still one of
    # the inputs the step hands over, so dropping it would leave a partial ticked beside a
    # failure missing from the issue.
    if drill.get("partial"):
        offered.append((drill["partial"], "the partial drill"))
    for spec, what in offered:
        if block and not passes_flag(block, "--" + spec["input"], spec["input"]):
            fail(
                f"{label}: the step that reports a failure does not pass "
                f"inputs.{spec['input']} to {script} as --{spec['input']}, so {what}'s "
                "issue would not name it among the inputs the dispatch set"
            )
    text = body_source(script, sources) if call else ""
    if call and not text:
        fail(
            f"{label}: {script} is missing or empty, so the step that reports a failure "
            "has no body to file"
        )
        return
    if not call:
        return
    # The branches are only exercised on every run if a self-test feeds the script a log
    # per shape: without one they are back to dispatch-only, which is what moving the body
    # out of the workflow was for. Naming the script is not enough — a comment that names
    # it would pass that, and so would a test that imports `subprocess` without a call.
    test = body_source(body.get("test") or "", sources)
    if not test:
        fail(
            f"{label}: {body.get('test')} is missing or empty, so the four branches of "
            f"{script} are only exercised by a dispatch"
        )
    elif script.rsplit("/", 1)[-1] not in test:
        fail(
            f"{label}: {body['test']} never names {script.rsplit('/', 1)[-1]}, so it does "
            "not run the script whose branches it is there for"
        )
    elif not re.search(r"subprocess\.(?:run|call|check_call|check_output|Popen)\(", test):
        fail(
            f"{label}: {body['test']} names {script} but never launches it with subprocess, "
            "so a script that stopped composing a branch would leave those branches green"
        )
    if drill["claim"] not in text:
        fail(
            f"{label}: {script} no longer prints {drill['claim']!r}, the wording a real "
            "failure uses, so the branch the drift drill reaches does not exist; keep the "
            "sentence and update the claim in SCHEDULED_AUDITS together with it"
        )
    reached = [(drill, drill["branch"], drill["honest"])]
    if drift:
        reached.append((drift, drift["branch"], drift["honest"]))
    for shape in (drill.get("shapes") or {}).values():
        reached.append((shape, shape["branch"], shape["honest"]))
    for spec, branch, honest in reached:
        inside = branch_body(text, branch)
        if inside is None:
            fail(
                f"{label}: {script} no longer selects a branch by {branch!r}, so "
                f"{spec.get('never', 'the drill reaches nothing')}"
            )
            continue
        if "$" + spec["input"] not in inside:
            fail(
                f"{label}: the branch {script} selects by {branch!r} never reads "
                f"${spec['input']}, so it prints the sentence saying the failure was "
                "asked for on every run that reaches it"
            )
            continue
        if spec is drill:
            guarded = inside
        else:
            guarded = branch_body(inside, 'if [ "$' + spec["input"] + '" = true ]')
        if guarded is None:
            fail(
                f"{label}: the branch {script} selects by {branch!r} no longer guards "
                f"anything with if [ \"${spec['input']}\" = true ], so {spec['input']} "
                "alone decides nothing"
            )
        elif honest in inside and text.count(honest) != guarded.count(honest):
            fail(
                f"{label}: {script} prints {honest!r} outside the guard for "
                f"${spec['input']} in the branch {branch!r} selects, so a real failure "
                "would read as a drilled one"
            )
        elif honest not in guarded:
            fail(
                f"{label}: {script} does not print {honest!r} inside the guard for "
                f"${spec['input']} in the branch {branch!r} selects, so a drilled run's "
                "issue reads as a real fault; keep the sentence and update honest in "
                "SCHEDULED_AUDITS together with it"
            )


def require_issue_author(label, script, what):
    """Every `gh issue list` line in `script` must name the audit's author.

    A participant can file an issue with the audit's own title, so a lookup that reads the
    title alone can write to that issue or close it as the audit's. The author is part of
    the lookup, not a comment beside it.
    """
    lookups = [line.strip() for line in script.splitlines() if ISSUE_LIST_COMMAND in line]
    if not lookups or any(
        "--json number,title,author" not in line or ISSUE_AUTHOR not in line
        for line in lookups
    ):
        fail(
            f"{label}: {what} must name the author in every lookup — the real title "
            "and the drill's — and its script has "
            f"{len(lookups)} line(s) naming `gh issue list` instead: a title alone can "
            "write to an issue a participant filed under the audit's title"
        )


def actions_expression(value):
    expression = str(value or "").strip()
    if expression.startswith("${{") and expression.endswith("}}"):
        expression = expression[3:-2]
    return " ".join(expression.split())


def require_runs_after_failure(label, step, what, restriction):
    """A step that carries a stopped timer must run when the audit step failed.

    A red tip is the state a stopped timer is found in: the audit's own cron is the run
    that still arrives, and it can fail on a required check while the timer is the thing
    that stopped. `success()` then skips the only reporter that stop has, so the fault
    stays in the Worker's logs; `!cancelled()` runs after that failure and still stops a
    cancelled job. Pin the whole expression so additional clauses cannot suppress the
    step after failure or remove an event or drill restriction.
    """
    condition = str(step.get("if") or "").strip()
    if actions_expression(condition) != f"!cancelled() && {restriction}":
        fail(
            f"{label}: {what} is gated on {condition.strip()!r}, so a run whose audit "
            "step failed files nothing and a stopped timer stays in the Worker's logs "
            f"behind a red tip; keep `!cancelled() && {restriction}`"
        )


def check_dispatcher_issue(label, data, sources=None):
    """The dispatcher watch's issue step, held through the script that composes it.

    The timer that starts `main-health-audit.yml` on time is a Cloudflare Worker outside
    this repository, so a timer that stopped leaves nothing in the tree to read: this step
    is the only thing that says so, and every way it can go silent is quiet. A step that no
    longer runs the script files nothing and closes nothing; one that stops passing
    `--log` hands the script a file it will not read, so the run reads as a timer nothing
    could judge; one that stops passing `--run-url` composes a body naming no run; and one
    that stops passing `--drill` refuses the value instead of guessing, since reading it as
    off would file a drilled run's issue as a real fault. The three output flags are held
    for the same reason: the plan names an action whose file nothing wrote, so `gh issue
    edit` reads a name that is not there.

    The script's branches are reached on real GitHub only by a stop or a failed read,
    neither of which can be staged, so its self-test runs them against fake logs on every
    `Tools/run-tests.py`. The file must be there, name the script, and launch it with
    `subprocess`: a test that only mentions it leaves the branches green whatever the
    script does.

    The three steps that carry the finding — the read, the drill's staging step and the
    issue step — must also survive a failed audit, since a red tip is where a stopped
    timer is found: a guard on `success()` skips the read, leaves the drill with no log to
    stage, and files nothing.

    A hand dispatch creates the same `workflow_dispatch` event as the Worker's cron, and
    GitHub records no account on it, so attribution is pinned on all three sides: the
    Worker sends `inputs.dispatched_by = main-health-dispatch`, the workflow declares that
    input and puts the marker in its `run-name`, and `Tools/check-dispatcher.py` counts
    only runs whose `display_title` carries the marker. A maintainer press leaves the
    marker empty, so no number of presses can clear a stop.

    A failed audit may file the stopped timer, but it may not close the issue: the script
    is handed `job.status` and turns a clear into `keep` unless the audit passed. The close
    itself is held behind a fresh read of the issue body's newest run id, so an older audit
    that finishes late cannot close a newer stall finding.
    """
    if data is None:
        return
    job_steps = [
        [step for step in job.get("steps") or [] if isinstance(step, dict)]
        for job in (data.get("jobs") or {}).values()
        if isinstance(job, dict)
    ]
    # The step keeps the plan the script prints, so the call sits inside a command
    # substitution: `plan=$(sh Tools/...` is the same command as one that starts the line,
    # and an `echo` that names it is not, since only an assignment may come first.
    runner = re.compile(
        r"(?m)^\s*(?:[A-Za-z_][A-Za-z0-9_]*=\$\()?\s*(?:sh|bash|dash)\s+"
        + re.escape(DISPATCHER_ISSUE_SCRIPT)
        + r"(?=\s|$)"
    )
    preceding, call = next(
        (
            (steps[:i], step)
            for steps in job_steps
            for i, step in enumerate(steps)
            if runner.search(str(step.get("run") or ""))
        ),
        ([], None),
    )
    if call is None:
        fail(
            f"{label}: no step runs {DISPATCHER_ISSUE_SCRIPT} through sh as a command of "
            "its own, so a timer that stopped would file no issue, and the script's "
            "branches are only ever exercised by a dispatch"
        )
        return
    reporter = str(call.get("run") or "")
    require_issue_author(label, reporter, "the step that reports a stopped dispatcher")
    reader_runner = re.compile(
        r"(?m)^\s*python3?\s+Tools/check-dispatcher\.py(?=\s|$)"
    )
    reader = next(
        (
            step
            for step in preceding
            if reader_runner.search(str(step.get("run") or ""))
        ),
        None,
    )
    non_dispatch = "github.event_name != 'workflow_dispatch'"
    drill_input = f"inputs.{DISPATCHER_ISSUE_INPUT}"
    if reader is None:
        fail(
            f"{label}: no step runs Tools/check-dispatcher.py before the issue step in its job, so the issue step below "
            "reads a log nothing wrote and reports no timer at all"
        )
    else:
        require_runs_after_failure(label, reader, "the read of the timer", non_dispatch)
        reader_run = str(reader.get("run") or "")
        guard_marker = "[ -f Tools/check-dispatcher.py ]"
        guard_at = reader_run.find(guard_marker)
        invocation = reader_runner.search(reader_run)
        guarded = False
        if guard_at >= 0 and invocation is not None and guard_at < invocation.start():
            body = branch_body(reader_run[guard_at:], guard_marker)
            guarded = body is not None and reader_runner.search(body) is not None
        if not guarded:
            fail(
                f"{label}: the read of the timer does not check that "
                "Tools/check-dispatcher.py exists before invoking Python, so a failed "
                "checkout adds another failed step"
            )
    drill = next(
        (
            step
            for step in preceding
            if DISPATCHER_ISSUE_INPUT in str(step.get("if") or "")
            and DISPATCHER_ISSUE_SCRIPT not in str(step.get("run") or "")
        ),
        None,
    )
    if drill is None:
        fail(
            f"{label}: no step stages a stopped dispatcher for "
            f"inputs.{DISPATCHER_ISSUE_INPUT}, before the issue step in its job, so the drill files nothing and its "
            "filing branch is only reached by a real stop"
        )
    else:
        require_runs_after_failure(
            label, drill, "the drill that stages a stopped timer", drill_input
        )
    require_runs_after_failure(
        label, call, "the issue step", f"({non_dispatch} || {drill_input})"
    )
    # The invocation and the continuations it is broken across, so an argument named in a
    # comment is not read as one of the step's.
    block = ""
    found = runner.search(reporter)
    if found:
        lines = reporter[found.start() :].splitlines()
        kept = [lines[0]]
        for line in lines[1:]:
            if not kept[-1].rstrip().endswith("\\"):
                break
            kept.append(line)
        block = "\n".join(kept)
    for argument, what in (
        ("--log", "the log the run wrote, so nothing is judged at all"),
        ("--run-url", "the run, so the body names no run"),
    ):
        if not passes_argument(block, argument):
            fail(
                f"{label}: the step that reports a stopped dispatcher never passes "
                f"{argument} to {DISPATCHER_ISSUE_SCRIPT}, which refuses to compose a "
                f"body without it: it drops {what}"
            )
    if not passes_flag(block, "--drill", DISPATCHER_ISSUE_INPUT):
        fail(
            f"{label}: the step that reports a stopped dispatcher does not pass "
            f"inputs.{DISPATCHER_ISSUE_INPUT} to {DISPATCHER_ISSUE_SCRIPT} as --drill, "
            "so a drilled run is filed as a real stop or refused by the script"
        )
    for argument in DISPATCHER_ISSUE_OUTPUTS:
        if not passes_argument(block, argument):
            fail(
                f"{label}: the step that reports a stopped dispatcher never passes "
                f"{argument} a path to {DISPATCHER_ISSUE_SCRIPT}, so the file the plan "
                "names is written by nothing and `gh` reads a name that is not there"
            )
    log_path = argument_value(block, "--log")
    def reader_command(command):
        words = command_words(command)
        if not words:
            return False
        base = words[0].rsplit("/", 1)[-1].lower()
        return (
            (base.startswith("python") or base in ("sh", "bash", "dash"))
            and "Tools/check-dispatcher.py" in words
        )

    def drill_command(command):
        words = command_words(command)
        return bool(words) and words[0] in ("printf", "echo", "cat")

    if log_path and reader is not None and not pipeline_writes_path(
        str(reader.get("run") or ""), log_path, reader_command
    ):
        fail(
            f"{label}: the read of the timer does not write its output to {log_path!r}, "
            "the log the issue step passes as --log, so the issue step reads a log "
            "nothing wrote and reports no timer"
        )
    if log_path and drill is not None and not pipeline_writes_path(
        str(drill.get("run") or ""), log_path, drill_command
    ):
        fail(
            f"{label}: the drill that stages a stopped timer does not write "
            f"{log_path!r}, the log the issue step passes as --log, so the drill "
            "files nothing and its filing branch is never reached"
        )
    text = body_source(DISPATCHER_ISSUE_SCRIPT, sources)
    if not text:
        fail(
            f"{label}: {DISPATCHER_ISSUE_SCRIPT} is missing or empty, so the step that "
            "reports a stopped dispatcher has no text to file"
        )
        return
    test = body_source(DISPATCHER_ISSUE_TEST, sources)
    if not test:
        fail(
            f"{label}: {DISPATCHER_ISSUE_TEST} is missing or empty, so the branches of "
            f"{DISPATCHER_ISSUE_SCRIPT} are only exercised by a real stop"
        )
    elif DISPATCHER_ISSUE_SCRIPT.rsplit("/", 1)[-1] not in test:
        fail(
            f"{label}: {DISPATCHER_ISSUE_TEST} never names "
            f"{DISPATCHER_ISSUE_SCRIPT.rsplit('/', 1)[-1]}, so it does not run the "
            "script whose branches it is there for"
        )
    elif not re.search(r"subprocess\.(?:run|call|check_call|check_output|Popen)\(", test):
        fail(
            f"{label}: {DISPATCHER_ISSUE_TEST} names {DISPATCHER_ISSUE_SCRIPT} but never "
            "launches it with subprocess, so a script that stopped composing a branch "
            "would leave those branches green"
        )

    # The Worker, the workflow's dispatch input and run-name, and the checker's title
    # filter all have to agree, or a maintainer-triggered run can close a real stop again.
    run_name = str(data.get("run-name") or "").strip()
    if run_name != DISPATCHER_RUN_NAME:
        fail(
            f"{label}: the top-level run-name is {run_name!r} instead of "
            f"{DISPATCHER_RUN_NAME!r}, so a run cannot say whether the Worker or a hand "
            "press started it and the checker cannot attribute its dispatches"
        )
    spec_now = data.get("on", data.get(True, MISSING))
    events = spec_now if isinstance(spec_now, dict) else None
    dispatch = events.get("workflow_dispatch") if isinstance(events, dict) else None
    declared_inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    declared = (
        declared_inputs.get(DISPATCHER_ATTRIBUTION_INPUT)
        if isinstance(declared_inputs, dict)
        else None
    )
    if not isinstance(declared, dict):
        fail(
            f"{label}: workflow_dispatch declares no {DISPATCHER_ATTRIBUTION_INPUT!r} "
            "input, so the Worker cannot mark its dispatch runs and a hand press cannot "
            "be told apart from the timer"
        )
    else:
        if str(declared.get("type") or "") != "string":
            fail(
                f"{label}: the {DISPATCHER_ATTRIBUTION_INPUT!r} input is "
                f"{declared.get('type')!r}, not 'string', so the Worker's marker cannot be "
                "sent through the dispatch input"
            )
        if declared.get("default") != "":
            fail(
                f"{label}: the {DISPATCHER_ATTRIBUTION_INPUT!r} input defaults to "
                f"{declared.get('default')!r} instead of an empty string, so a hand "
                "dispatch could carry the Worker's marker without the Worker sending it"
            )
    worker = body_source(DISPATCHER_WORKER, sources)
    if not worker:
        fail(
            f"{label}: {DISPATCHER_WORKER} is missing or empty, so nothing marks the "
            "runs the Worker starts and the checker cannot tell them from a press"
        )
    elif DISPATCHER_WORKER_BODY not in worker:
        fail(
            f"{label}: {DISPATCHER_WORKER} does not send "
            f"inputs.{DISPATCHER_ATTRIBUTION_INPUT} = "
            f"{DISPATCHER_ATTRIBUTION_VALUE!r} with its dispatch, so the workflow's "
            "run-name never carries the Worker's marker and the timer can never clear a stop"
        )
    checker_source = body_source(DISPATCHER_CHECKER, sources)
    if not checker_source:
        fail(
            f"{label}: {DISPATCHER_CHECKER} is missing or empty, so nothing reads the "
            "dispatcher's last run and no stop is reported"
        )
    elif DISPATCHER_CHECKER_TITLE not in checker_source:
        fail(
            f"{label}: {DISPATCHER_CHECKER} does not pin the Worker run-name "
            f"{DISPATCHER_RUN_TITLE!r}, so it cannot tell the Worker's runs from a hand "
            "dispatch"
        )
    elif DISPATCHER_CHECKER_FILTER not in checker_source:
        fail(
            f"{label}: {DISPATCHER_CHECKER} does not select runs by the Worker title on "
            "`display_title`, so a hand dispatch can still count as a timer and clear a stop"
        )
    checker_test = body_source(DISPATCHER_CHECKER_TEST, sources)
    if not checker_test:
        fail(
            f"{label}: {DISPATCHER_CHECKER_TEST} is missing or empty, so the checker's "
            "attribution branches are only exercised by a live run"
        )

    # The issue step must hand the script the audit job's own status: a failed audit may
    # report a stop, but it may not close the issue, or an older failed run can end a newer
    # finding. The close itself must sit inside the else branch of the newest-run guard, and
    # each close reads the issue body immediately before it.
    step_env = call.get("env") if isinstance(call.get("env"), dict) else {}
    if (
        step_env.get(DISPATCHER_JOB_STATUS_ENV) != DISPATCHER_JOB_STATUS_VALUE
        or not re.search(DISPATCHER_JOB_STATUS, without_shell_comments(block))
    ):
        fail(
            f"{label}: the step that reports a stopped dispatcher never passes "
            "--job-status from job.status to "
            f"{DISPATCHER_ISSUE_SCRIPT}, so a failed audit can still close the issue"
        )
    closes = command_count(reporter, ISSUE_CLOSE_COMMAND)
    guarded = sum(
        command_count(body, ISSUE_CLOSE_COMMAND)
        for body in branch_else_bodies(reporter, ISSUE_NEWER_REPORT)
    )
    if closes and guarded != closes:
        fail(
            f"{label}: the step that reports a stopped dispatcher runs `gh issue close` "
            "outside the branch that keeps a newer report, so an older audit can close a "
            "newer stall finding"
        )
    elif closes:
        for problem in close_path_problems(
            reporter,
            lookups=(issue_lookup_for("DISPATCH_ISSUE"),),
            writer_forms=ISSUE_LAST_RUN_FORMS,
        ):
            if "without reading" in problem or "without the pinned lookup" in problem:
                fail(
                    f"{label}: the step that reports a stopped dispatcher closes an issue "
                    "without reading its body first, so it cannot see a newer stall finding"
                )
                break


def passes_argument(script, argument):
    """Whether a line of `script` passes `argument` a value of its own."""
    for line in script.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if re.search(re.escape(argument) + r"\s+\S", line):
            return True
    return False


def argument_value(script, argument):
    """The first non-comment value passed to `argument` in `script`."""
    for line in script.splitlines():
        if line.lstrip().startswith("#"):
            continue
        match = re.search(re.escape(argument) + r"\s+(\S+)", line)
        if match:
            return match.group(1).strip("\"'")
    return ""


def shell_line_without_comment(line, quoted=None):
    """Return `line` before a comment and the quote state at the end."""
    index = 0
    while index < len(line):
        char = line[index]
        if quoted is not None:
            if char == "\\" and quoted != "'":
                index += 2
                continue
            if char == quoted:
                quoted = None
        elif char == "\\":
            index += 1
        elif char in "'\"":
            quoted = char
        elif char == "#" and (index == 0 or line[index - 1] in " \t;|&()<>"):
            ending = line[len(line.rstrip("\r\n")) :]
            return line[:index] + ending, quoted
        index += 1
    return line, quoted


def without_shell_comment(line):
    """`line` with a shell `#` comment that starts outside quotes removed."""
    return shell_line_without_comment(line)[0]


def without_shell_comments(script):
    """`script` with shell `#` comments outside quotes removed across lines."""
    quoted = None
    lines = []
    for line in script.splitlines(keepends=True):
        code, quoted = shell_line_without_comment(line, quoted)
        lines.append(code)
    return "".join(lines)


def shell_tokens(script):
    """Tokenize shell-like text into `(kind, value)` words and operators.

    Comments and quoted diagnostic text are not code, while a quoted filename still
    joins into one word, so `tee "dispatcher-watch.log"` names the log while
    `printf 'tee dispatcher-watch.log'` does not. Backslash newlines are removed.
    """
    tokens = []
    word = []
    started = False

    def flush():
        nonlocal word, started
        if started:
            tokens.append(("word", "".join(word)))
            word = []
            started = False

    index = 0
    length = len(script)
    while index < length:
        char = script[index]
        if char == "\\" and index + 1 < length and script[index + 1] in "\r\n":
            if script[index + 1] == "\r" and index + 2 < length and script[index + 2] == "\n":
                index += 3
            else:
                index += 2
            continue
        if char in "\r\n":
            flush()
            if char == "\r" and index + 1 < length and script[index + 1] == "\n":
                index += 1
            tokens.append(("op", "\n"))
            index += 1
            continue
        if char in " \t":
            flush()
            index += 1
            continue
        if char == "#" and not started:
            while index < length and script[index] not in "\r\n":
                index += 1
            continue
        if char in "'\"":
            quote = char
            started = True
            index += 1
            while index < length:
                inner = script[index]
                if inner == quote:
                    index += 1
                    break
                if quote == '"' and inner == "\\" and index + 1 < length:
                    following = script[index + 1]
                    if following in "$`\"\\":
                        word.append(following)
                        index += 2
                        continue
                    if following in "\r\n":
                        index += 3 if following == "\r" and index + 2 < length and script[index + 2] == "\n" else 2
                        continue
                word.append(inner)
                index += 1
            continue
        if char == "\\":
            started = True
            if index + 1 < length:
                word.append(script[index + 1])
                index += 2
            else:
                index += 1
            continue
        if char in ";|&()<>`":
            flush()
            two = script[index : index + 2]
            if two in ("&&", "||", ">>", "<<", ">&", "<&", ">|", "&>"):
                tokens.append(("op", two))
                index += 2
            else:
                tokens.append(("op", char))
                index += 1
            continue
        started = True
        word.append(char)
        index += 1
    flush()
    return tokens


def command_word_starts(tokens):
    """Walk tokens and yield `(index, word)` whenever a word starts a command."""
    command_start = True
    for index, (kind, value) in enumerate(tokens):
        if kind == "op":
            if value in (";", "&&", "||", "|", "&", "(", ")", "{", "}", "\n", "`"):
                command_start = True
            continue
        if not command_start:
            continue
        if value in (
            "if", "elif", "while", "until", "then", "else", "do", "!", "command",
            "exec", "env", "sudo", "nohup",
        ):
            continue
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", value):
            continue
        yield index, value
        command_start = False


def executable_read_runs(script):
    """Count executable `read_runs "$number"` calls, ignoring comments and diagnostics."""
    tokens = shell_tokens(script)
    count = 0
    for index, word in command_word_starts(tokens):
        if word != "read_runs":
            continue
        following = index + 1
        if following < len(tokens) and tokens[following] == ("word", "$number"):
            count += 1
    return count


def executable_assignment(script, name):
    """Whether `name=$(...)` runs, not only appears in a comment or diagnostic."""
    tokens = shell_tokens(script)
    command_start = True
    for kind, value in tokens:
        if kind == "op":
            if value in (";", "&&", "||", "|", "&", "(", ")", "{", "}", "\n", "`"):
                command_start = True
            continue
        if not command_start:
            continue
        if value in (
            "if", "elif", "while", "until", "then", "else", "do", "!", "command",
            "exec", "env", "sudo", "nohup",
        ):
            continue
        if value == name + "=$":
            return True
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", value):
            continue
        command_start = False
    return False


def substitution_words(tokens, index):
    """Words inside the `$(...)` starting at `tokens[index]`, or None."""
    if index + 1 >= len(tokens) or tokens[index + 1] != ("op", "("):
        return None
    words = []
    depth = 0
    for kind, value in tokens[index + 1 :]:
        if kind == "op" and value == "(":
            depth += 1
            continue
        if kind == "op" and value == ")":
            depth -= 1
            if depth == 0:
                return words
            continue
        if kind == "word":
            words.append(value)
    return None


def executable_body_read(script):
    """Whether `body` or `issue_body` is filled from the issue body in code."""
    tokens = shell_tokens(script)
    for index, (kind, value) in enumerate(tokens):
        if kind != "word" or value not in ("body=$", "issue_body=$"):
            continue
        words = substitution_words(tokens, index)
        if words is None:
            continue
        if (
            words[:3] == ["gh", "issue", "view"]
            and "$number" in words
            and "--json" in words
            and "body" in words
        ):
            return True
    return False


def executable_comments_read(script):
    """Whether `comments` or `issue_comments` is filled from paged bot comments."""
    tokens = shell_tokens(script)
    for index, (kind, value) in enumerate(tokens):
        if kind != "word" or value not in ("comments=$", "issue_comments=$"):
            continue
        words = substitution_words(tokens, index)
        if words is None:
            continue
        if (
            words[:2] == ["gh", "api"]
            and "--paginate" in words
            and any("/issues/$number/comments" in word for word in words)
        ):
            return True
    return False


def runs_script_path(script, path):
    """Whether `script` executes `path` as a command or interpreter argument."""
    tokens = shell_tokens(script)
    interpreters = {"sh", "bash", "dash", "pwsh", "powershell"}
    for index, word in command_word_starts(tokens):
        if word == path:
            return True
        base = word.rsplit("/", 1)[-1].lower()
        if not base.startswith("python") and base not in interpreters:
            continue
        following = index + 1
        while following < len(tokens) and tokens[following][0] == "word":
            argument = tokens[following][1]
            if argument == path:
                return True
            if not argument.startswith("-"):
                break
            if base.startswith("python"):
                if argument in ("-c", "-m", "-V", "--version", "-h", "--help", "-"):
                    return False
                if argument in ("-W", "-X", "--check-hash-based-pycs"):
                    following += 2
                    continue
                if argument.startswith(("-W", "-X")):
                    following += 1
                    continue
                if re.match(r"^-[A-Za-z]+$", argument) and any(
                    flag in argument[1:] for flag in "cmVh"
                ):
                    return False
                following += 1
                continue
            if base in ("sh", "bash", "dash"):
                if argument in ("-c", "-s", "--version", "--help", "-"):
                    return False
                if argument in ("-o", "+o"):
                    following += 2
                    continue
                following += 1
                continue
            lowered = argument.lower()
            if lowered in ("-c", "-command", "-version", "-help", "-?"):
                return False
            if lowered == "-file":
                following += 1
                if following < len(tokens) and tokens[following][0] == "word":
                    return tokens[following][1] == path
                return False
            following += 1
        return False
    return False


def command_words(command):
    """Words of one simple command, without leading shell keywords or assignments."""
    words = []
    for kind, value in command:
        if kind != "word":
            continue
        if not words and (
            value in (
                "if", "elif", "while", "until", "then", "else", "do", "!", "command",
                "exec", "env", "sudo", "nohup",
            )
            or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", value)
        ):
            continue
        words.append(value)
    return words


def command_writes_path(command, path):
    """Whether one simple command's tokens write to `path`."""
    words = command_words(command)
    if not words:
        return False
    for index, (kind, value) in enumerate(command):
        if kind == "op" and value in (">", ">>", ">|", "&>"):
            if (
                index + 1 < len(command)
                and command[index + 1][0] == "word"
                and command[index + 1][1] == path
            ):
                return True
    if words[0] == "tee":
        following = 1
        while following < len(words) and words[following].startswith("-"):
            following += 1
        if following < len(words) and words[following] == path:
            return True
    return False


def pipeline_writes_path(script, path, matches_command):
    """Whether a pipeline with a matching command writes to `path`."""
    tokens = shell_tokens(script)
    pipelines = []
    pipeline = []
    command = []

    def end_command():
        nonlocal command
        if command:
            pipeline.append(command)
            command = []

    def end_pipeline():
        nonlocal pipeline
        end_command()
        if pipeline:
            pipelines.append(pipeline)
            pipeline = []

    for kind, value in tokens:
        if kind == "op":
            if value == "|":
                end_command()
                continue
            if value in (";", "&&", "||", "&", "\n", "(", ")", "{", "}", "`"):
                end_pipeline()
                continue
        command.append((kind, value))
    end_pipeline()
    for pipeline in pipelines:
        if any(matches_command(cmd) for cmd in pipeline) and any(
            command_writes_path(cmd, path) for cmd in pipeline
        ):
            return True
    return False


def writes_path(script, path):
    """Whether a shell script writes to `path` through tee or a redirect.

    The whole shell argument is compared with `path`, so a suffixed name such as
    `dispatcher-watch.log.tmp` is not accepted as a write to `dispatcher-watch.log`.
    Comments and quoted diagnostics are ignored, while a quoted target is accepted.
    """
    tokens = shell_tokens(script)
    command_start = True
    index = 0
    while index < len(tokens):
        kind, value = tokens[index]
        if kind == "op":
            if value in (";", "&&", "||", "|", "&", "(", ")", "{", "}", "\n", "`"):
                command_start = True
            elif value in (">", ">>"):
                if (
                    index + 1 < len(tokens)
                    and tokens[index + 1][0] == "word"
                    and tokens[index + 1][1] == path
                ):
                    return True
            index += 1
            continue
        if command_start and value in (
            "if", "elif", "while", "until", "then", "else", "do", "!", "command",
            "exec", "env", "sudo", "nohup",
        ):
            index += 1
            continue
        if command_start and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", value):
            index += 1
            continue
        if command_start:
            if value == "tee":
                following = index + 1
                while (
                    following < len(tokens)
                    and tokens[following][0] == "word"
                    and tokens[following][1].startswith("-")
                ):
                    following += 1
                if (
                    following < len(tokens)
                    and tokens[following][0] == "word"
                    and tokens[following][1] == path
                ):
                    return True
            command_start = False
        index += 1
    return False


def normalized_group(value):
    """The effective concurrency group name for comparisons."""
    return resolve_literal_group(value).strip().casefold()


def job_group_conflict(label, role, job_group, top_group):
    """A message when a job group matches or overlaps the workflow group."""
    if not isinstance(job_group, str) or not isinstance(top_group, str):
        return None
    effective_job = normalized_group(job_group)
    effective_top = normalized_group(top_group)
    if "${{" not in effective_job and "${{" in effective_top:
        if group_keys_on_run_id(top_group):
            return None
        return (
            f"{label}: {role} declares job concurrency group "
            f"{job_group!r}, and the workflow group {top_group!r} "
            "contains an expression the validator cannot resolve, "
            "so it cannot show the job does not share that group"
        )
    if effective_job == effective_top:
        return (
            f"{label}: {role} declares job concurrency group {job_group!r} "
            f"matching the workflow's {top_group!r}, so the job shares the "
            "workflow's group and can block or cancel its own run"
        )
    return None


def deadline_step_problems(label, staged, staged_guard, staged_steps):
    """Messages for deadline drill steps that skip gating, fail or miss the log."""
    problems = []
    for step in staged_steps:
        run = str(step.get("run") or "")
        name = step.get("name")
        where = "the deadline drill step" + (f" {name!r}" if name else "")
        if not staged_guard.search(str(step.get("if") or "")):
            problems.append(
                f"{label}: {where} is not gated on inputs.{staged['input']}, so "
                "a scheduled or pushed run would stage it and file or keep a "
                "deadline issue no check earned"
            )
        if EXIT_FAILURE_COMMAND in run:
            problems.append(
                f"{label}: {where} fails the job, so the step that reads the "
                "deadline issue never runs and the arm this drill is for goes "
                "untested"
            )
        if staged["log"] not in run:
            problems.append(
                f"{label}: {where} does not write {staged['log']}, the log the "
                "deadline step reads, so it would read the audit's own verdict"
            )
        if staged["line"] not in run:
            problems.append(
                f"{label}: {where} writes no `{staged['line']}` line, so the "
                "deadline step reads the audit's own verdict instead of the "
                "staged one"
            )
    return problems


def check_scheduled_audit(label, data, audit, sources=None):
    """A scheduled audit must keep both triggers, a timeout, its token, its command and
    its issue.

    Nothing gates on a scheduled audit, so each of those can go while every run stays
    green. Without the schedule the audit loses the cadence the file promises, and without
    the dispatch it cannot be asked for by hand; the push a merge to `main` starts keeps a
    run arriving either way, so neither loss shows in the runs — the cron is required as
    that cadence rather than as evidence that a run arrives, a `schedule` being best
    effort — and the fault each
    exists to catch — a release tag re-pointed under a commit that already passed, a
    stored ruleset edited so a check no longer blocks, or a required check that concluded
    red on the tip of `main` — changes nothing in the tree, so no other check can see
    it. Without `GITHUB_TOKEN` the requests fall back to the
    unauthenticated quota, where a refusal reads like a stale pin or a missing ruleset
    rather than a missing token. Without a step that runs on failure and writes to an
    issue, a failed run is a red row in a tab nobody opens, so the one check that can
    notice the drift is also the one that never gets read; without a step that closes the
    issue on a pass, the report of a fixed fault stays open and is read as current; and
    since both steps find the issue by its title and by the account that filed it, that
    title lives once in the job-level `AUDIT_ISSUE`, which each step must read, so neither
    can carry its own copy a character away from the other's; the GitHub Actions app
    renders in `gh issue list` as `app/github-actions`, `github-actions[bot]` or
    `github-actions`, because a participant can file an
    issue with the audit's title and a lookup that read the title alone would write to it;
    and each must set `GH_TOKEN` to `${{ secrets.GITHUB_TOKEN }}`,
    because an unauthenticated `gh` refuses the write and the issue is never filed or never
    closed; and each must run under `set -o pipefail`, since both read the issue number out
of `gh issue list | head -1`, whose status is `head`'s alone: a failed `gh` would read
as "no issue" and the step would pass with the issue untouched; and each must read it
through the one lookup pinned whole in `ISSUE_LOOKUP`, whose `--limit 1000` is past `gh`'s
default of 30, since the listing is the 30 newest issues and an audit issue open since the
first failure is the first to fall off that page, which reads the same way: a second issue
filed, or nothing closed. The line is pinned rather than parsed, so a comment cannot stand
in for it and a second lookup beside it is not covered by the first one's arguments; and a
reporter that writes its own body must cap what it quotes through `ISSUE_CAP`, since a body
past 65,536 characters is refused with a 422 that files nothing.

    `audit` is the entry in `SCHEDULED_AUDITS` for this workflow, which names the script
    and the words its failures use; the rule's shape is identical for all four.

    An audit whose entry declares `nopush` must also keep the push trigger a merge to
    `main` fires: that merge is the run which keeps the required
    `Tools/check-audit-runs.py` step green instead of a hand dispatch. The trigger has to
    reach `main`, read through GitHub's own    filter syntax: a `branches:` list keeps
    the last pattern that matches, so
    `["*", "!main"]` refreshes nothing while `["*", "!main", "main"]` does; a
    `branches-ignore:` naming `main` does not; and a mapping that filters only tags runs no
    branch push at all. A bare `push:` and one with no branch filter reach every branch and
    pass. A `paths:` or `paths-ignore:` filter runs nothing for some merges and so
    refreshes nothing either, and a `push:` that is neither a mapping nor null is a
    trigger GitHub cannot read. The watchdog reads every `*-audit.yml`, so every entry in
    `SCHEDULED_AUDITS` declares it, `main-health-audit.yml` included.

    Each audit also carries a drill, for the issue steps a passing run never reaches: a
    step that writes a canned `FAIL: ` line to the log the reporter reads and fails, which
    a dispatch asks for with the input its entry names. Every way it can go wrong is
    silent — a drill a schedule can reach files and closes an issue nightly, one that
    writes another file or no `FAIL: ` line exercises the branch that names nothing, one
    the audit step is gated on lets a dispatch skip the read, and a reporter that never
    asks the input, or asks it after the wording it prints for a real failure, files a
    drilled run's issue as though a check had failed. That wording is the anchor the
    ordering is judged against, so the reporter must still print it: a missing claim fails
    the rule, since otherwise a reworded sentence would leave nothing to compare and the
    check would pass by finding nothing rather than by finding the drill first.

    The ruleset and main-health audits carry a second drill, `simulate_drift`, whose step
    writes a failure shaped like a finding so the branch that prints the real-failure wording
    runs on a real dispatch too. Its issue must still open with the sentence saying the
    failure was asked for, and that sentence must be added to the claim rather than replace
    it: a guard of its own ahead of the claim would leave the drill green while the wording
    it exists to exercise stopped running, so the rule holds the drift guard to sitting after
    the claim — or after the entry's `anchor`, a phrase only the branch it reaches holds,
    where the wording a real failure prints also opens the branches before it — and the
    honest sentence to still being printed.

    Two more drills reach the branches no `FAIL: ` line reaches: one leaves the reporter no
    log at all, the other leaves a log whose output names no check. Each is held to the
    shape that reaches its own branch — the first must not write the log, the second must
    write it without a `FAIL: ` line, or it would land in the claim branch — and to the
    sentence saying the failure was asked for *inside* that branch, since one in the claim
    branch still reads as a fault on a real run.

    The deadline step's two outcomes are staged the same way, because a settled `main`
    produces neither: one drill writes an `escalate: ` line so the step files its issue,
    and one writes a `walk: incomplete` line with no escalation, so the step must leave
    that issue open rather than read the silence as a clear. Each is held to writing the
    log the step reads, to succeeding beside the audit rather than failing, and to sitting
    after the audit; the audit step must stay ungated on either input, or asking for the
    drill would skip the read.

    An audit whose body is composed in a Tools script (`drill["body"]`) is held through
    that script instead of the step: the step has to run it and pass every drill input
    unchanged, the script has to have a branch per drill with that drill's sentence inside
    it and the claim wording still printed, and its self-test has to name it, so the four
    branches run against fake logs on every run instead of only by a dispatch. `sources`
    lets the self-tests hand in a mutated copy of the script, so each branch can be moved
    and dropped in a case of its own.

    An audit whose entry declares `drill_issue` also carries a second job-level title for
    its drills, because these are the same steps a real finding reaches: with one title, a
    drill run on a red `main` replaced the open finding's body with canned output and the
    staged pass that followed closed it. The reporter and the closer each choose that title
    inside the branch their drill input selects — an unguarded choice would file every real
    failure as a drill — and before the lookup that names the issue. The header is pinned
    whole, each drill input tested for `'true'` and joined by `||`, because a rule that only
    asked whether the input's name appears there accepted a comparison flipped to `'false'`,
    one joined to an always-true test, and one reading another audit's input, each of which
    still names the input and opens a branch with the drill's title in it. A closer reached
    by a staged pass is held to its own input tested for `'true'` for the same reason. The
    closer chooses the title a second time for a pass that is not a drill, so a failure
    drill's issue does not outlive its drill; that is the one place a step may have two
    lookups, and both are the same pinned line.

    An audit whose entry declares `escalation` carries the step that files the deadline the
    notice has: past seven days a non-required check red on every recent commit is printed
    as one `escalate: ` line, and the step turns those lines into one issue. It is held to
    what makes that once rather than per run — a lookup with `--limit 1000` under the title
    the step names, a create only when no issue is open, a close when a run prints none —
    and to running on a pass alone, since a failed audit files its own issue and must not
    close this one over a red tip.

    A deadline drill stages the log that step reads, so it files under a title of its own:
    with the real title a staged escalation would read as a check past its deadline nobody
    can repair, and the cut walk beside it would leave that false finding open. The title
    is chosen inside a branch on both drill inputs and before the lookup, and a run that
    is not a drill closes the drill's issue again, so it does not outlive the drill.

    Every reporter also has to name the repository for `gh` in its own env, whatever
    composes its body: a failed checkout leaves no `origin` for `gh` to infer, and the step
    that reports that failure is the one such a run reaches, so without it that step writes
    a body and files nothing.

    Which form refreshes the issue is named by the audit's entry: `refresh` is `edit` for
    the three audits here, whose comment per failing run would bury the set the issue is
    trying to show, and `comment` stays an accepted form for an audit that has to keep
    each run's own words. Each audit must carry its own form and none of the other, so
    neither drifts into the other's way of writing without a case saying so. A body
    reporter must replace the body on every newer failure, even when the findings match:
    the opening line names the run that wrote it, and the closer reads that run id, so a
    comparison that skips the edit leaves an older run id in the body and lets a delayed
    passing run close the issue over a newer failure.

    Either way the body has to be written before it is posted, and the rule holds that
    on its own: every `--body-file` the reporter hands `gh` must name a file the same
    step redirects to *earlier in the script*, since a name nothing writes — or one
    written only below the post that reads it — leaves `gh` reading a file that is not
    there, and the run it is filed for is the one that already left no log, the fault
    this whole rule exists to make readable. Kept apart from the sentences, because a
    branch keeps every word it prints while the write it depends on moves to another
    name, or to a line under the post.
    """
    if data is None:
        return fail(f"{label} is missing; {audit['missing']}")

    before = len(problems)
    # PyYAML resolves the bare key `on` as the boolean True under YAML 1.1.
    spec = data.get("on", data.get(True, MISSING))
    if spec is MISSING:
        fail(f"{label} has no on: trigger block, so the audit never runs")
    else:
        mapping = event_map(spec)
        if mapping is None:
            fail(f"{label}: on: must be a mapping, a list or an event name")
        else:
            crons = [
                str(entry["cron"])
                for entry in mapping.get("schedule") or []
                if isinstance(entry, dict) and entry.get("cron")
            ]
            if "schedule" not in mapping or not crons:
                # `has no schedule cron` already says it no longer runs daily, so the
                # sentence spends its words on what the loss costs instead of saying it
                # twice; the tail names the starts that still run the audit.
                fail(f"{label} has no schedule cron, so {audit['unscheduled']}")
            elif not any(is_daily(cron) for cron in crons):
                fail(
                    f"{label}: schedule cron {crons[0]!r} does not run every day, "
                    f"{audit['not_daily']}"
                )
            if "workflow_dispatch" not in mapping:
                # As for the cron: the trigger the run lost is already named, so the
                # tail says what goes unnoticed now and which starts still reach it.
                fail(
                    f"{label} no longer triggers on workflow_dispatch, so "
                    f"{audit['undispatched']}"
                )
            # The merge that keeps the run watchdog green where a cron's slot is dropped:
            # a filter that leaves `main` out, or ignores it, refreshes nothing.
            if audit.get("nopush"):
                if "push" not in mapping:
                    fail(
                        f"{label} no longer triggers on a push to `main`, "
                        f"{audit['nopush']}"
                    )
                else:
                    problem = push_trigger_problem(mapping["push"])
                    if problem:
                        fail(f"{label}: {problem}, {audit['nopush']}")

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping, so the audit cannot be checked")

    invocation = audit_invocation(audit["script"])
    auditing = 0
    audit_jobs = set()
    reports = []
    titles = []
    for name, job in jobs.items():
        if not isinstance(job, dict):
            fail(f"{label}: job {name!r} must be a mapping")
            continue
        job_env = job.get("env") if isinstance(job.get("env"), dict) else {}
        if AUDIT_TITLE in job_env:
            titles.append(job_env[AUDIT_TITLE])
        timeout = job.get("timeout-minutes")
        if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
            fail(
                f"{label}: job {name!r} has no positive timeout-minutes, so a "
                f"{audit['request']} that hangs holds the runner for GitHub's six-hour "
                "default"
            )
        for step in job.get("steps") or []:
            if not isinstance(step, dict):
                continue
            script = str(step.get("run") or "")
            condition = str(step.get("if") or "")
            step_env = step.get("env") if isinstance(step.get("env"), dict) else {}
            if "gh issue" in script:
                reports.append(
                    {
                        "script": script,
                        "condition": condition,
                        "env": step_env,
                        "name": str(step.get("name") or ""),
                        "job": name,
                    }
                )
            if not invocation.search(script):
                continue
            auditing += 1
            audit_jobs.add(name)
            env = step.get("env") if isinstance(step.get("env"), dict) else {}
            if "GITHUB_TOKEN" not in env:
                fail(
                    f"{label}: the step running {audit['script']} sets no GITHUB_TOKEN, "
                    f"{audit['no_token']}"
                )
            elif str(env["GITHUB_TOKEN"]).strip() != AUDIT_TOKEN:
                fail(
                    f"{label}: the step running {audit['script']} sets GITHUB_TOKEN to "
                    f"{env['GITHUB_TOKEN']!r} instead of {AUDIT_TOKEN}, so the "
                    f"{audit['request']}s run on whatever that value authorises, or on no "
                    "token at all"
                )
    if not auditing:
        fail(
            f"{label}: no step invokes {audit['script']} through python, so "
            f"{audit['unchecked']}"
        )

    # A scheduled failure is a red row in a list nobody watches, so the job must also say
    # so where it will be read: an issue opened on the first failure and refreshed after.
    writers = [
        entry
        for entry in reports
        if "issue create" in entry["script"] or "issue comment" in entry["script"]
    ]
    if not writers:
        fail(
            f"{label}: no step opens or refreshes an issue, so a failed audit is only a red "
            "row in the Actions tab and nobody is told"
        )
        return
    guarded = [entry for entry in writers if "failure" in entry["condition"]]
    if not guarded:
        fail(
            f"{label}: the step that reports a failed audit has no if: failure(), so it "
            f"would file or refresh the issue on a run where {audit['resolves']}"
        )
        return
    script = guarded[0]["script"]
    # Which form refreshes the issue is the audit's own: a comment keeps what the earlier
    # runs found, and a replaced body always reads as the current state — which is what a
    # run every merge needs, or the same finding buries itself under dozens of
    # identical comments a day. Each audit is held to one form and barred from the other, so
    # neither can drift into the other's way of writing without a test saying so.
    refresh = audit.get("refresh", "comment")
    if refresh not in ("comment", "edit"):
        fail(
            f"{label}: its SCHEDULED_AUDITS entry names refresh {refresh!r}, which is "
            "neither comment nor edit, so the rule cannot say which form refreshes the issue"
        )
        return
    other = "edit" if refresh == "comment" else "comment"
    if "issue create" not in script:
        fail(
            f"{label}: the failure report cannot open an issue, since `gh issue create` "
            "is gone; the first failure would be written nowhere"
        )
    # One failure, not two: a reporter that swapped its form is already named by the form
    # that is gone, and saying the other one is also there describes the same edit twice.
    if f"issue {refresh}" not in script:
        fail(
            f"{label}: the failure report cannot refresh the issue, since `gh issue "
            f"{refresh}` is gone; {audit['unrefreshed']}"
        )
    elif f"issue {other}" in script:
        fail(
            f"{label}: the failure report also runs `gh issue {other}`, "
            f"{audit['restacked']}"
        )
    if (
        "issue create" not in script
        or f"issue {refresh}" not in script
        or f"issue {other}" in script
    ):
        return

    # An issue that outlives its fault is worse than no issue: it reads as a current
    # failure every time someone looks at the list, so a passing run must close it.
    closers = [entry for entry in reports if "issue close" in entry["script"]]
    if not closers:
        fail(
            f"{label}: no step closes the issue when the audit passes, so an issue filed "
            "for a fixed fault stays open and reads as a current failure"
        )
        return
    on_pass = [entry for entry in closers if "success" in entry["condition"]]
    if not on_pass:
        fail(
            f"{label}: the step that closes the issue has no if: success(), so it can close "
            "the issue the same failed run just filed"
        )
        return

    # The issue steps are the half of the audit a passing run never reaches, and the only
    # other way to run them is the fault they report, so the ruleset audit carries a drill
    # that writes a canned `FAIL` line and fails. It is held here because every way it can
    # go wrong is silent: a drill a schedule can reach files and closes an issue every
    # night over nothing, one that writes another file or no `FAIL` line exercises the
    # branch that names nothing, and one the audit step is gated on skips the read.
    drill = audit.get("drill")
    if drill:
        input_name = drill["input"]
        guard = re.compile(r"\binputs\." + re.escape(input_name) + r"\b")
        steps = [
            step
            for job in jobs.values()
            if isinstance(job, dict)
            for step in job.get("steps") or []
            if isinstance(step, dict)
        ]
        drills = [step for step in steps if drill["marker"] in str(step.get("run") or "")]
        if not drills:
            fail(
                f"{label}: no step writes the canned {drill['marker']!r} failure, so the "
                "issue steps can only be exercised by the drift they report"
            )
        for step in drills:
            run = str(step.get("run") or "")
            name = step.get("name")
            where = "the drill step" + (f" {name!r}" if name else "")
            if not guard.search(str(step.get("if") or "")):
                fail(
                    f"{label}: {where} is not gated on inputs.{input_name}, so every "
                    "scheduled run would fail on the canned output and file and close an "
                    "issue over nothing"
                )
            if "FAIL: " not in run:
                fail(
                    f"{label}: {where} writes no `FAIL: ` line, so the reporter would take "
                    "its branch for an audit that stopped before naming a check, and the "
                    "drill would not exercise the one that reports what failed"
                )
            if drill["log"] not in run:
                fail(
                    f"{label}: {where} does not write {drill['log']}, the log the reporter "
                    "reads, so the issue would say the audit printed nothing"
                )
        # The drift drill is a second dispatch-only step: it writes a failure shaped like a
        # finding, so the branch that reports a real drift runs on a real dispatch. The
        # first drill never reaches that branch, because its issue must not read as a fault,
        # so without this one the wording for a drift is only ever pinned by unit tests.
        # It is held to the same promises, and to one of its own: its branch must sit after
        # the claim, not beside it, or the drill would skip the wording it exists to reach.
        drift = drill.get("drift")
        # One missing drill is one failure: the report above already says the issue steps
        # have no canned path, and naming a second absent step adds nothing to it.
        if drift and drills:
            drift_input = drift["input"]
            drift_guard = re.compile(r"\binputs\." + re.escape(drift_input) + r"\b")
            drift_steps = [
                step for step in steps if drift["marker"] in str(step.get("run") or "")
            ]
            if not drift_steps:
                fail(
                    f"{label}: no step writes the canned {drift['marker']!r} failure, so "
                    "the branch that reports a real drift is never exercised"
                )
            for step in drift_steps:
                run = str(step.get("run") or "")
                name = step.get("name")
                where = "the drift drill step" + (f" {name!r}" if name else "")
                if not drift_guard.search(str(step.get("if") or "")):
                    fail(
                        f"{label}: {where} is not gated on inputs.{drift_input}, so every "
                        "scheduled run would fail on the canned output and file and close a "
                        "drift-shaped issue over nothing"
                    )
                if "FAIL: " not in run:
                    fail(
                        f"{label}: {where} writes no `FAIL: ` line, so the reporter would "
                        "take its branch for an audit that stopped before naming a check "
                        "and the drift wording would go untested"
                    )
                if drift["log"] not in run:
                    fail(
                        f"{label}: {where} does not write {drift['log']}, the log the "
                        "reporter reads, so the issue would say the audit printed nothing"
                    )
            for step in steps:
                if invocation.search(str(step.get("run") or "")) and drift_guard.search(
                    str(step.get("if") or "")
                ):
                    fail(
                        f"{label}: the step running {audit['script']} is gated on "
                        f"inputs.{drift_input}, so asking for the drift drill would skip "
                        "the audit instead of failing beside it"
                    )
        # The closer drill is the only way the weaker sentence runs on real GitHub: it does
        # not print `FAIL: `, and its step must succeed, because the closer only runs on a
        # pass. It is held to writing the closer's log with a `state: partial` line and to
        # sitting after the audit — before it, the tip's own judgment overwrites the staged
        # state — and the audit step to staying ungated on its input.
        partial = drill.get("partial")
        if partial and drills:
            partial_input = partial["input"]
            partial_guard = re.compile(r"\binputs\." + re.escape(partial_input) + r"\b")
            partial_steps = [
                step for step in steps if partial["marker"] in str(step.get("run") or "")
            ]
            if not partial_steps:
                fail(
                    f"{label}: no step stages the canned {partial['marker']!r} state, so "
                    f"{partial['never']}"
                )
            for step in partial_steps:
                run = str(step.get("run") or "")
                name = step.get("name")
                where = "the closer drill step" + (f" {name!r}" if name else "")
                if not partial_guard.search(str(step.get("if") or "")):
                    fail(
                        f"{label}: {where} is not gated on inputs.{partial_input}, so a "
                        "scheduled or pushed run would stage a partial state and close the "
                        "issue on a judgment nobody made"
                    )
                if EXIT_FAILURE_COMMAND in run:
                    fail(
                        f"{label}: {where} fails the job, so the closer — which runs only "
                        "on a pass — never reaches the sentence this drill is for"
                    )
                if partial["log"] not in run:
                    fail(
                        f"{label}: {where} does not write {partial['log']}, the log the "
                        "closer reads, so its state would be the audit's own"
                    )
                if "state: partial" not in run:
                    fail(
                        f"{label}: {where} writes no `state: partial` line, so the closer "
                        "would read a complete judgment and print the stronger sentence"
                    )
            audit_step = next(
                (
                    index
                    for index, step in enumerate(steps)
                    if invocation.search(str(step.get("run") or ""))
                ),
                None,
            )
            staged = [steps.index(step) for step in partial_steps]
            if audit_step is not None and staged and min(staged) < audit_step:
                fail(
                    f"{label}: the closer drill stages its state before the step running "
                    f"{audit['script']}, which overwrites the log with the tip's real "
                    "judgment, so the closer never reads the staged state"
                )
            for step in steps:
                if invocation.search(str(step.get("run") or "")) and partial_guard.search(
                    str(step.get("if") or "")
                ):
                    fail(
                        f"{label}: the step running {audit['script']} is gated on "
                        f"inputs.{partial_input}, so asking for the closer drill would skip "
                        "the read instead of failing beside it"
                    )
        # The deadline step's two outcomes are staged the same way: one drill writes an
        # `escalate: ` line so the step files its issue, and one writes a `walk: incomplete`
        # line and no escalation, so the step must leave that issue open. Both run after the
        # audit and succeed, so the last step runs as it does on a real success, and the
        # audit step must stay ungated on either input.
        deadline = drill.get("deadline")
        if deadline and drills:
            for staged in (deadline["file"], deadline["cut"]):
                staged_input = staged["input"]
                staged_guard = re.compile(r"\binputs\." + re.escape(staged_input) + r"\b")
                staged_steps = [
                    step for step in steps if staged["marker"] in str(step.get("run") or "")
                ]
                if not staged_steps:
                    fail(
                        f"{label}: no step stages the canned {staged['marker']!r} state, "
                        f"so {staged['never']}"
                    )
                    continue
                for problem in deadline_step_problems(
                    label, staged, staged_guard, staged_steps
                ):
                    fail(problem)
                audit_step = next(
                    (
                        index
                        for index, step in enumerate(steps)
                        if invocation.search(str(step.get("run") or ""))
                    ),
                    None,
                )
                staged_at = [steps.index(step) for step in staged_steps]
                if audit_step is not None and staged_at and min(staged_at) < audit_step:
                    fail(
                        f"{label}: the deadline drill stages its state before the step "
                        f"running {audit['script']}, which overwrites the log with the "
                        "tip's real judgment, so the deadline step never reads it"
                    )
                for step in steps:
                    if invocation.search(
                        str(step.get("run") or "")
                    ) and staged_guard.search(str(step.get("if") or "")):
                        fail(
                            f"{label}: the step running {audit['script']} is gated on "
                            f"inputs.{staged_input}, so asking for the deadline drill would "
                            "skip the read instead of staging beside it"
                        )
        # The last two drills reach the branches a fault-shaped failure cannot: one where the
        # run left no log, one where it left output naming no check. Neither is reachable
        # from a dispatch — the first is a failure ahead of the audit, the second an
        # interpreter that died — so a canned step is the only way those branches run on
        # real GitHub. Each is held to the shape that reaches its own branch: a silence
        # drill that wrote the log would land in the claim branch, and a traceback carrying
        # a `FAIL: ` line would too, leaving the branch it is for untested.
        if drills:
            for shape in (drill.get("shapes") or {}).values():
                shape_input = shape["input"]
                shape_guard = re.compile(r"\binputs\." + re.escape(shape_input) + r"\b")
                shape_steps = [
                    step
                    for step in steps
                    if shape["marker"] in str(step.get("run") or "")
                ]
                if not shape_steps:
                    fail(
                        f"{label}: no step writes the canned {shape['marker']!r} failure, "
                        f"so {shape['never']}"
                    )
                for step in shape_steps:
                    run = str(step.get("run") or "")
                    name = step.get("name")
                    where = f"the {shape['what']} step" + (f" {name!r}" if name else "")
                    if not shape_guard.search(str(step.get("if") or "")):
                        fail(
                            f"{label}: {where} is not gated on inputs.{shape_input}, so "
                            "every scheduled run would fail on the canned output and file "
                            "and close an issue over nothing"
                        )
                    if shape["writes_log"]:
                        if "FAIL: " in run:
                            fail(
                                f"{label}: {where} writes a `FAIL: ` line, so the reporter "
                                "would take the branch that reports what failed and the "
                                "branch for an audit that named no check would go untested"
                            )
                        if shape["log"] not in run:
                            fail(
                                f"{label}: {where} does not write {shape['log']}, the log "
                                "the reporter reads, so the issue would say the audit "
                                "printed nothing"
                            )
                    elif shape["log"] in run:
                        fail(
                            f"{label}: {where} writes {shape['log']}, the log the reporter "
                            "reads, so the run would reach the branch that reports what "
                            "failed instead of the one with no output at all"
                        )
                for step in steps:
                    if invocation.search(str(step.get("run") or "")) and shape_guard.search(
                        str(step.get("if") or "")
                    ):
                        fail(
                            f"{label}: the step running {audit['script']} is gated on "
                            f"inputs.{shape_input}, so asking for the {shape['what']} "
                            "would skip the audit instead of failing beside it"
                        )
        # The drill may fail a run; it may not stand in for the audit. A step that hands
        # the script to an interpreter and is also gated on the input would make a dispatch
        # skip the ruleset read while the run still reported a check-shaped failure.
        for step in steps:
            if invocation.search(str(step.get("run") or "")) and guard.search(
                str(step.get("if") or "")
            ):
                fail(
                    f"{label}: the step running {audit['script']} is gated on "
                    f"inputs.{input_name}, so asking for the drill would skip the audit "
                    "instead of failing beside it"
                )
        # A drill a plain dispatch takes is the same fault: `inputs.<name>` is empty on a
        # scheduled run, but a dispatch is a dispatch, so the input's declaration is what
        # decides whether asking for nothing means the audit.
        spec_now = data.get("on", data.get(True, MISSING))
        events = event_map(spec_now) if spec_now is not MISSING else None
        dispatch = events.get("workflow_dispatch") if isinstance(events, dict) else None
        # A missing or unreadable trigger is already a failure of its own, so only a
        # dispatch block that is there is asked what it declares. Each drill needs the same
        # promise for its own input: a non-boolean is the string 'false' read as true by a
        # plain dispatch, and a default of true drills a dispatch that asked for nothing.
        asked_for = [(input_name, "the drill", "the issue steps are never exercised")]
        if drift and drills:
            asked_for.append(
                (
                    drift["input"],
                    "the drift drill",
                    "the branch that reports a real drift is never exercised",
                )
            )
        if partial and drills:
            asked_for.append((partial["input"], "the closer drill", partial["never"]))
        if deadline and drills:
            asked_for.append((deadline["file"]["input"], "the deadline filing drill", deadline["file"]["never"]))
            asked_for.append((deadline["cut"]["input"], "the cut-walk drill", deadline["cut"]["never"]))
        if drills:
            for shape in (drill.get("shapes") or {}).values():
                asked_for.append((shape["input"], f"the {shape['what']}", shape["never"]))
        if isinstance(dispatch, dict):
            declared_inputs = dispatch.get("inputs")
            for name, what, never in asked_for:
                declared = (
                    declared_inputs.get(name)
                    if isinstance(declared_inputs, dict)
                    else None
                )
                if not isinstance(declared, dict):
                    fail(
                        f"{label}: workflow_dispatch declares no {name!r} input, so "
                        f"nothing can ask for {what} and {never}"
                    )
                    continue
                if str(declared.get("type") or "") != "boolean":
                    fail(
                        f"{label}: the {name!r} input is {declared.get('type')!r}, "
                        "not 'boolean', so the string 'false' from a plain dispatch reads "
                        "as true and drills the reporter instead of auditing the ruleset"
                    )
                if declared.get("default") is not False:
                    fail(
                        f"{label}: the {name!r} input defaults to "
                        f"{declared.get('default')!r} instead of false, so a dispatch that "
                        "asks for nothing files the issue instead of auditing the ruleset"
                    )
    # An audit whose body was moved into a Tools script is held through that script: the
    # step must run it and hand it every drill input, and each drill's sentence must sit
    # inside the guard that drill sets, in the branch that drill reaches. The step itself
    # no longer holds a branch, so the checks below are skipped for it.
    body = drill.get("body") if drill else None
    if drills and body:
        audit_body_script(label, body, guarded[0], drill, drift, sources)
    if not body:
        # A drilled run is not a fault, so its issue must not open by claiming one. An
        # audit that still keeps its reporter in the workflow is held there: the reporter
        # has to ask the input, and it has to ask before it prints the wording a real
        # failure uses, or the false accusation lands where people read it first. That
        # wording is the anchor this ordering is judged against, so it has to still be
        # there: a reworded sentence would leave nothing to compare, and the check would
        # pass by finding nothing rather than by finding the drill first.
        reporter = guarded[0]["script"]
        asked = guard.search(reporter)
        claim = drill["claim"]
        if not asked:
            fail(
                f"{label}: the reporter never reads inputs.{input_name}, so a drilled run "
                f"files an issue opening with {claim!r}, which claims a check that was "
                "never run had failed"
            )
        elif claim not in reporter:
            fail(
                f"{label}: the reporter no longer prints {claim!r}, the wording a real "
                "failure uses, so nothing shows the drill branch comes before it; keep the "
                "sentence and update the claim in SCHEDULED_AUDITS together with it"
            )
        elif reporter.index(claim) < asked.start():
            fail(
                f"{label}: the reporter reads inputs.{input_name} only after the claim it "
                f"prints for a real failure ({claim!r}), so a drilled run's issue still "
                "opens by claiming a failed check"
            )
        # The drift drill's issue must open the same way, with the sentence saying the
        # failure was asked for and then the claim, so the claim's branch is the one that
        # ran. A guard of its own ahead of the claim would pass every test and still leave
        # the real-failure wording unexercised, which is the one thing this drill is for.
        if drift and drills and claim in reporter:
            # Where the wording a real failure prints sits. `claim` can also open the
            # branches before it — main-health starts two of them with the same sentence —
            # so an entry may name a longer `anchor` that only the branch this drill reaches
            # holds, and the ordering is judged against that instead.
            anchor = drift.get("anchor", claim)
            drift_asked = drift_guard.search(reporter)
            if not drift_asked:
                fail(
                    f"{label}: the reporter never reads inputs.{drift_input}, so a drift "
                    f"drill's issue files under {claim!r} and reads as a drift nobody found"
                )
            elif anchor not in reporter:
                fail(
                    f"{label}: the reporter no longer prints {anchor!r}, the wording the "
                    "drift drill has to still reach; keep it and update anchor in "
                    "SCHEDULED_AUDITS together with it"
                )
            elif reporter.index(anchor) > drift_asked.start():
                fail(
                    f"{label}: the reporter reads inputs.{drift_input} before the claim "
                    f"it prints for a real failure ({claim!r}), so the drift drill takes a "
                    "branch of its own and never reaches the wording it exists to exercise"
                )
            elif drift["honest"] not in reporter:
                fail(
                    f"{label}: the reporter no longer prints {drift['honest']!r}, the "
                    "sentence that says a drift-shaped failure was asked for; keep it and "
                    "update honest in SCHEDULED_AUDITS together with it"
                )
        # Each shape drill's sentence has to sit inside the branch that drill reaches, not
        # merely somewhere in the reporter: a sentence moved into the claim branch prints for
        # a run that reached it for another reason, and a branch that stopped printing it
        # files the drilled run's issue as a real fault. A branch that no longer exists is
        # the drill reaching nothing at all.
        if drills:
            for shape in (drill.get("shapes") or {}).values():
                body = branch_body(reporter, shape["branch"])
                if body is None:
                    fail(
                        f"{label}: the reporter no longer selects a branch by "
                        f"{shape['branch']!r}, so {shape['never']}"
                    )
                elif not re.search(
                    r"\binputs\." + re.escape(shape["input"]) + r"\b", body
                ):
                    fail(
                        f"{label}: the branch that {shape['branch']!r} selects never reads "
                        f"inputs.{shape['input']}, so it prints the sentence saying the "
                        "failure was asked for on every run that reaches it"
                    )
                elif shape["honest"] not in body:
                    fail(
                        f"{label}: the reporter does not print {shape['honest']!r} inside "
                        f"the branch {shape['branch']!r} selects, so a drilled run's issue "
                        "reads as a real fault; keep the sentence and update honest in "
                        "SCHEDULED_AUDITS together with it"
                    )

    # The issue is only as real as the body `gh` reads, and `gh` reads the file when the
    # command runs: a `--body-file` naming a file nothing writes — or one written only
    # below the post that reads it — makes the post fail, so the run that most needs an
    # issue, the one that left no log at all, files none, and the failure is silent in the
    # one place it was meant to be read. Held apart from the sentences above, because a
    # branch can keep every word it prints and still hand `gh` a name nothing writes, or
    # writes on a line that has not run yet.
    seen = set()
    for match in BODY_FILE_USE.finditer(script):
        name = match.group(1)
        if name in seen:
            continue
        seen.add(name)
        write = re.compile(r">>?\s*[\"']?" + re.escape(name) + r"(?![\w.-])")
        if write.search(script[: match.start()]):
            continue
        if write.search(script):
            fail(
                f"{label}: the reporter writes {name} only after `gh` reads it with "
                "--body-file, so the post runs against a file that is not there yet and "
                "fails, and the failure this step exists to report files no issue at all"
            )
        else:
            fail(
                f"{label}: the reporter posts {name} with --body-file but never writes "
                "it, so `gh` fails and the failure this step exists to report files no "
                "issue at all"
            )

    # What a reporter that writes its own body quotes is the one input whose size nobody
    # controls, and a body past 65,536 characters is refused with a 422 that files no issue
    # at all — the silence these steps exist to break. The cap is pinned as the lines it is,
    # guard and all, so a step cannot drop it and cannot read a script a failed checkout
    # left behind. An audit whose body a Tools script composes is held to the same cap
    # through that script by its own self-test.
    if not body:
        lines = [line.strip() for line in guarded[0]["script"].splitlines()]
        size = len(ISSUE_CAP_LINES)
        if not any(
            tuple(lines[index : index + size]) == ISSUE_CAP_LINES
            for index in range(len(lines))
        ):
            fail(
                f"{label}: the step that reports a failure does not cap what it quotes "
                f"through {ISSUE_CAP}, so one log line past 65,536 characters makes "
                "`gh issue create` refuse the body and the failure files no issue at all"
            )

    # Both steps find the issue by title and nothing else names it, so the title lives in
    # one job-level variable and each step must read it rather than keep a copy that a
    # later edit could drift by a character.
    if not titles:
        fail(
            f"{label}: the job defines no {AUDIT_TITLE}, so the two issue steps share no "
            "title and either one's copy could drift from the other's"
        )
        return
    if any(not str(value).strip() for value in titles):
        fail(
            f"{label}: job env sets {AUDIT_TITLE} to an empty value, so both steps would "
            "search for an untitled issue"
        )
        return
    pair = (
        ("reports a failure", guarded[0]),
        ("closes the issue on a pass", on_pass[0]),
    )
    for when, entry in pair:
        if not AUDIT_TITLE_USE.search(entry["script"]):
            fail(
                f"{label}: the step that {when} never reads ${AUDIT_TITLE}, so a title of "
                "its own could drift from the step it has to agree with"
            )

    # A drill exercises the issue steps rather than a fault, so an entry that declares
    # `drill_issue` keeps a second job-level title for it, in every audit that has one. With
    # one title for both, a drill dispatch while a fault was really open wrote its canned
    # reading into the issue that finding is reported in: main-health replaced the body and
    # the `simulate_partial` pass that followed closed it, and the three comment-form audits
    # added a comment to the thread someone repairs from. Each step has to choose the drill
    # title inside the branch its drill input selects — a choice made on every run would
    # file every real failure under the drill's title — and before the lookup, which is what
    # names the issue. A closer that a drill reaches chooses the drill title there too; every
    # closer closes a drill's issue left behind on a later pass, so it does not outlive the
    # drill. That is the one step allowed a second lookup, and the two are the same pinned
    # line.
    drill_issue = audit.get("drill_issue")
    if drill_issue:
        name = drill_issue["title"]
        chosen = f'{AUDIT_TITLE}="${name}"'
        defined = [
            job["env"][name]
            for job in jobs.values()
            if isinstance(job, dict)
            and isinstance(job.get("env"), dict)
            and name in job["env"]
        ]
        real = {str(value).strip() for value in titles}
        if not defined:
            fail(
                f"{label}: the job defines no {name}, so a drill files under the title a "
                f"real finding uses and {drill_issue['never']}"
            )
        elif any(not str(value).strip() for value in defined):
            fail(
                f"{label}: job env sets {name} to an empty value, so a drill would search "
                "for an untitled issue and file a new one on every run"
            )
        elif any(str(value).strip() in real for value in defined):
            fail(
                f"{label}: job env sets {name} to the same title as {AUDIT_TITLE}, so a "
                f"drill and a real finding share one issue and {drill_issue['never']}"
            )
        else:
            reporter_script = pair[0][1]["script"]
            closer_script = pair[1][1]["script"]
            # Every input a dispatch can drill with, so a guard covering three of the ruleset
            # audit's four leaves the fourth writing into a real finding's issue.
            inputs = []
            if drill and drill.get("input"):
                inputs.append(drill["input"])
            if drill and drill.get("drift"):
                inputs.append(drill["drift"]["input"])
            if drill:
                for shape in (drill.get("shapes") or {}).values():
                    inputs.append(shape["input"])
            # A reporter that finds nothing, or reads no drill input at all, is already
            # reported by the wording rule beside this one; it is not asked again here.
            if ISSUE_LOOKUP not in reporter_script or not any(
                branch_bodies(reporter_script, "inputs." + input_name)
                for input_name in inputs
            ):
                inputs = []
            placed = True
            for input_name in inputs:
                branches = branch_bodies(reporter_script, "inputs." + input_name)
                if not any(chosen in body for body in branches):
                    fail(
                        f"{label}: the reporter chooses {name} outside the branch "
                        f"inputs.{input_name} selects, so that drill would file under the "
                        f"drill's title and {drill_issue['never']}"
                    )
                    placed = False
                    break
            # The branch's header is pinned whole, as the lookup is. A rule that only asked
            # whether the input's name appears there accepts a comparison flipped to
            # 'false', one joined to an always-true test and one reading another audit's
            # input; each still names the input and still opens a branch with the drill's
            # title in it, so every real failure would be filed under that title.
            if placed and inputs:
                guard = f"if {drill_guard(inputs)}; then"
                if f"{guard}\n  {chosen}\nfi" not in reporter_script:
                    fail(
                        f"{label}: the reporter's drill guard is not the drill inputs "
                        f"tested for 'true' — `{guard}` — so a guard flipped to 'false', "
                        "one joined to an always-true test, or one reading another audit's "
                        "input would file every real failure under the drill's title"
                    )
            if (
                ISSUE_LOOKUP in reporter_script
                and reporter_script.find(chosen) > reporter_script.find(ISSUE_LOOKUP)
            ):
                fail(
                    f"{label}: the reporter chooses {name} only after the lookup, so it "
                    "looks up the real issue first and a drill still replaces that body"
                )
            # A staged pass is the one drill that reaches the closer, so an audit that has
            # one chooses the drill title before its lookup; the others choose it after the
            # real close, to take away an issue a failure drill left behind.
            needed = 1
            closer_has_lookup = ISSUE_LOOKUP in closer_script
            found = True
            if drill_issue.get("closer") and closer_has_lookup:
                needed = 2
                closer_branches = branch_bodies(
                    closer_script, "inputs." + drill_issue["closer"]
                )
                if not any(chosen in body for body in closer_branches):
                    fail(
                        f"{label}: the closer chooses {name} outside the branch "
                        f"inputs.{drill_issue['closer']} selects, so a staged pass would "
                        "close the issue a real finding is filed in"
                    )
                    found = False
                elif branch_header(closer_script, chosen) != (
                    f"if {drill_condition(drill_issue['closer'])}; then"
                ):
                    # The staged-pass branch is pinned the same way: flipped to 'false' it
                    # closes the real issue on a drill, and always true it closes the
                    # drill's and leaves the real one open after a pass.
                    fail(
                        f"{label}: the closer's staged-pass guard is not "
                        f"inputs.{drill_issue['closer']} tested for 'true' — "
                        f"`if {drill_condition(drill_issue['closer'])}; then` — so a guard "
                        "flipped to 'false', or one joined to an always-true test, would "
                        "close the issue a real finding is filed in, or leave it open "
                        "after a pass"
                    )
                    found = False
                elif closer_script.find(chosen) > closer_script.find(ISSUE_LOOKUP):
                    fail(
                        f"{label}: the closer chooses {name} only after the lookup, so it "
                        "finds the real issue first and a staged pass still closes it"
                    )
                    found = False
            if found and closer_has_lookup:
                if closer_script.count(chosen) < needed:
                    fail(
                        f"{label}: the closer never chooses {name} to take away a "
                        "drill's issue, so a failure drill's issue stays open after the "
                        "fault it staged is gone"
                    )
                elif closer_script.rindex(chosen) < closer_script.find(ISSUE_CLOSE_COMMAND):
                    fail(
                        f"{label}: the closer chooses {name} before the first close, so a "
                        "passing run would close the drill's issue instead of the real one"
                    )
                elif closer_script.rindex(ISSUE_CLOSE_COMMAND) < closer_script.rindex(chosen):
                    fail(
                        f"{label}: the closer chooses {name} without closing it, so a "
                        "failure drill's issue stays open after the fault it staged is gone"
                    )

            # The drill body must not promise that only a run without the input closes it:
            # the staged pass carries an input of its own and closes it too, so a body that
            # says otherwise sends a reader looking for a run that may never come. The two
            # sentences are pinned, as the claims above are, because one that only nearly
            # says "a passing run" leaves the same wait.
            if drill_issue.get("closer") and drill and drill.get("input"):
                # Read the branch that composes the drill's body, not the whole script: a
                # comment or another branch carrying the words must not stand in for the
                # sentence the drill's issue actually says.
                body = drill.get("body")
                if body:
                    # The drill's body is composed in a Tools script, so its branch is the
                    # one that script selects, not a branch the step keeps.
                    text = body_source(body["script"], sources) or ""
                    drilled = branch_body(text, drill["branch"]) or ""
                else:
                    drilled = " ".join(
                        branch_bodies(reporter_script, "inputs." + drill["input"])
                    )
                # A guard that names no branch is the drill-title rule's finding; there is
                # no body here to read.
                if drilled:
                    if (
                        "without the input" in drilled
                        or "without it closes" in drilled
                    ):
                        fail(
                            f"{label}: the drill body says a run without the input closes "
                            "the drill's issue, but the staged pass "
                            f"(`{drill_issue['closer']}`) carries an input and closes it "
                            "too, so the sentence promises a run that may never come"
                        )
                    elif (
                        "the next run that passes closes it" not in drilled
                        or DRILL_PASS_CLAIM not in drilled
                    ):
                        fail(
                            f"{label}: the drill body does not say that a passing run "
                            f"closes the drill's issue — `{DRILL_PASS_CLAIM}` — so a reader "
                            "is left without what closes it"
                        )

    # A check nobody requires is noticed on every run, and a notice repeated forever is a
    # line readers learn to skip. The audit dates a streak and, past its deadline, prints
    # one `escalate: ` line instead, so an entry that declares `escalation` must carry the
    # step that turns those lines into one issue. Every way that step can be lost is
    # silent: dropped, the escalation is a log line nobody reads; filed per run, it is the
    # ninety-six issues a day the deadline exists to stop; run on a failed audit, it can
    # close the issue while the tip is red; and without the close, an issue over a check
    # that went green outlives the fault it names.
    escalation = audit.get("escalation")
    if escalation:
        title = escalation["title"]
        steps_now = [
            step
            for job in jobs.values()
            if isinstance(job, dict)
            for step in job.get("steps") or []
            if isinstance(step, dict)
        ]
        escalators = [
            step
            for step in steps_now
            if "issue create" in str(step.get("run") or "")
            and "issue close" in str(step.get("run") or "")
            and escalation["log"] in str(step.get("run") or "")
        ]
        if not escalators:
            fail(
                f"{label}: no step files the escalation a non-required check past its "
                f"deadline earns, so {escalation['never']}"
            )
        else:
            step = escalators[0]
            escalating = str(step.get("run") or "")
            escalating_env = (
                step.get("env") if isinstance(step.get("env"), dict) else {}
            )
            guard = str(step.get("if") or "")
            if "success" not in guard:
                fail(
                    f"{label}: the step that files the escalation is guarded by "
                    f"{guard.strip()!r} instead of `if: success()`, so it also runs on a "
                    "tip the audit found red and can close the escalation issue over it"
                )
            if str(escalating_env.get("GH_TOKEN", "")).strip() != AUDIT_TOKEN:
                fail(
                    f"{label}: the step that files the escalation does not set "
                    f"`GH_TOKEN: {AUDIT_TOKEN}`, so `gh` refuses the write and the "
                    "deadline is reported nowhere"
                )
            if str(escalating_env.get("GH_REPO", "")).strip() != REPO_CONTEXT:
                fail(
                    f"{label}: the step that files the escalation does not set `GH_REPO: "
                    f"{REPO_CONTEXT}`, so `gh` has no repository to file it in"
                )
            if not PIPEFAIL_SET.search(escalating):
                fail(
                    f"{label}: the step that files the escalation does not run under "
                    "`set -o pipefail`, so a failed `gh issue list` piped into `head` "
                    "reads as \"no issue open\" and a second issue is filed"
                )
            if f"grep '^{escalation['marker']}'" not in escalating:
                fail(
                    f"{label}: the step that files the escalation does not read the "
                    f"`{escalation['marker']}` lines the audit prints, so it either files "
                    "nothing or files on a run that escalated nothing"
                )
            if not str(escalating_env.get(title, "")).strip():
                fail(
                    f"{label}: the step that files the escalation sets no {title}, so "
                    "its lookup and its create name different issues and every run files "
                    "a new one"
                )
            elif "$" + title not in escalating:
                fail(
                    f"{label}: the step that files the escalation never reads ${title}, "
                    "so the issue it looks up is not the one it files"
                )
            elif "--limit 1000" not in escalating:
                fail(
                    f"{label}: the escalation lookup does not pass `--limit 1000`, so a "
                    "full issue list reads as \"no issue open\" and the escalation is "
                    "filed again on every run"
                )
            require_issue_author(label, escalating, "the escalation step")
            if 'if [ -z "$number" ]; then' not in escalating:
                fail(
                    f"{label}: the escalation step files without first checking that no "
                    "issue is open, so a run every fifteen minutes files ninety-six "
                    "issues a day — the repetition the deadline exists to end"
                )
            if 'elif [ -n "$number" ]; then' not in escalating:
                fail(
                    f"{label}: the escalation step never closes its issue when a run "
                    "prints no escalation, so an issue over a check that went green "
                    "outlives the fault it names"
                )
            # The set of checks past the deadline can grow while the issue is open, and a
            # body written for the first one then names one of two. The step rewrites that
            # body when the bullets it carries differ, rather than reading an open issue as
            # a body that already says this.
            if 'gh issue edit "$number" --body "$body"' not in escalating:
                fail(
                    f"{label}: the escalation step leaves an open issue's body as it was, "
                    "so a second check that reaches the deadline while the issue is open "
                    "is named nowhere a reader looks"
                )
            # A passing run is not necessarily a run that read the tip: `simulate_partial`
            # replaces the audit's log with a canned one before this step runs, and the
            # silence it reads there would close the deadline issue over a tip nothing
            # judged. The step returns before its lookup on that input.
            if "${{ inputs.simulate_partial }}" not in escalating:
                fail(
                    f"{label}: the escalation step reads a log `simulate_partial` staged "
                    "as if it had judged the tip, so a drill would close the issue a real "
                    "deadline filed"
                )
            # A walk that stopped on its budget dated nothing past the deadline it stopped
            # short of, and the audit says so in one line. Closing on that run's silence
            # ends a deadline over a streak nobody dated, and the next run slow enough to
            # stop again reads the closed issue as current.
            walk = escalation["walk"]
            if f"s/^{walk}" not in escalating:
                fail(
                    f"{label}: the escalation step does not read the `{walk}` line the "
                    "audit prints when its walk stops on the budget, so a run too slow "
                    "to date a streak would close the deadline issue it could not judge"
                )
            elif '"$walk" = \'incomplete\'' not in escalating:
                fail(
                    f"{label}: the escalation step closes its issue on a run whose walk "
                    "stopped on the budget, so a deadline no push fixed is ended by a "
                    "run that could not date the streak"
                )
            # A deadline drill stages the log this step reads, so it files and keeps an
            # issue of its own: under the real title its staged escalation would read as a
            # check past its deadline nobody can repair, and the cut walk beside it would
            # leave that false finding open. The title is chosen inside a branch on both
            # drill inputs and before the lookup, and a run that is not a drill closes the
            # drill's issue again, or it outlives the drill that filed it.
            drill_title = escalation.get("drill_title")
            if drill_title:
                chosen = f'{title}="${drill_title}"'
                inputs_now = escalation.get("drill_inputs") or ()
                lookup_at = escalating.find(ISSUE_LIST_COMMAND)
                before = escalating[:lookup_at] if lookup_at >= 0 else escalating
                if not str(escalating_env.get(drill_title, "")).strip():
                    fail(
                        f"{label}: the step that files the escalation sets no "
                        f"{drill_title}, so a drill's escalation is filed under the real "
                        "title and reads as a check past its deadline nobody can repair"
                    )
                elif chosen not in before:
                    fail(
                        f"{label}: the step that files the escalation does not choose "
                        f"{drill_title} before it looks the issue up, so a deadline drill "
                        "files or keeps the issue a real deadline is reported in"
                    )
                elif not all(f"inputs.{name}" in before for name in inputs_now):
                    fail(
                        f"{label}: the step that files the escalation chooses "
                        f"{drill_title} without a branch on the drill inputs, so every "
                        "scheduled or pushed run files a drill's issue"
                    )
                elif escalating.count(chosen) < 2:
                    fail(
                        f"{label}: the step that files the escalation chooses "
                        f"{drill_title} once, so a deadline drill's issue is left open "
                        "after the drill that filed it"
                    )
                elif escalating.rindex(chosen) > escalating.rindex(ISSUE_CLOSE_COMMAND):
                    fail(
                        f"{label}: the step that files the escalation chooses "
                        f"{drill_title} last without closing it, so a drill's deadline "
                        "issue outlives the drill that filed it"
                    )
                elif 'if [ -z "$drilled" ]' not in escalating[
                    escalating.index(chosen) : escalating.rindex(chosen)
                ]:
                    fail(
                        f"{label}: the step that files the escalation closes its drill's "
                        "issue without a branch that keeps a drill run out, so one "
                        "dispatch ends the issue the other has to leave open"
                    )

        # The pull-request issue is filed the way the deadline one is, and a second head can
        # stall while it is open: the step rewrites the body when the bullets it carries
        # differ from the run's stalled heads, so one issue names the current set rather
        # than one comment per run. Only the audit that watches pull requests carries that
        # step, so the rule is applied where one is found.
        for pr_step in (
            step
            for job in jobs.values()
            if isinstance(job, dict)
            for step in job.get("steps") or []
            if isinstance(step, dict)
            and "pr-runs.log" in str(step.get("run") or "")
            and "issue create" in str(step.get("run") or "")
        ):
            pr_script = str(pr_step.get("run") or "")
            if 'gh issue edit "$number" --body "$body"' not in pr_script:
                fail(
                    f"{label}: the step that files the pull-request issue leaves an open "
                    "issue's body as it was, so a second head that stalls while the issue "
                    "is open is named nowhere a reader looks"
                )
            require_issue_author(
                label, pr_script, "the step that files the pull-request issue"
            )

    # `gh` with no token refuses the write, so a step that omits it announces nothing and
    # the failure it exists to report never reaches the issue list.
    for when, entry in pair:
        if "GH_TOKEN" not in entry["env"]:
            fail(
                f"{label}: the step that {when} sets no GH_TOKEN, so `gh` runs "
                "unauthenticated and the write is refused"
            )
        elif str(entry["env"]["GH_TOKEN"]).strip() != AUDIT_TOKEN:
            fail(
                f"{label}: the step that {when} sets GH_TOKEN to "
                f"{entry['env']['GH_TOKEN']!r} instead of {AUDIT_TOKEN}, so the write runs "
                "under whatever that value authorises, or none"
            )

    # A failed checkout leaves no `origin`, so `gh` has nothing to infer the repository from
    # and the step that reports that failure — the one such a run reaches — would write its
    # body and file nothing. `github.repository` is the one context that resolves whether or
    # not the checkout step ever ran, so the reporter names it in its own env.
    reporter_env = pair[0][1].get("env", {})
    if str(reporter_env.get("GH_REPO", "")).strip() != "${{ github.repository }}":
        fail(
            f"{label}: the step that reports a failure does not set GH_REPO from "
            "github.repository, so a checkout that failed leaves gh with no repository to "
            "file the issue in"
        )

    # Both steps find the issue through `gh issue list | sort -n | head -1`, and a
    # pipeline's status is its last command's: without pipefail, `gh` failing leaves the
    # step green with the issue untouched, which is exactly the silence these steps exist
    # to break.
    for when, entry in pair:
        if not PIPEFAIL_SET.search(entry["script"]):
            fail(
                f"{label}: the step that {when} does not set `set -o pipefail`, so the "
                "`gh issue list` it reads through `head` can fail while the step exits "
                "0 and leaves the issue as it was"
            )

    # Both steps find the issue through one lookup, pinned whole in `ISSUE_LOOKUP`: the
    # command's `--limit 1000` is what stops the 30-newest page from hiding the audit issue,
    # the author it reads is what keeps a participant's issue with the same title out, and a
    # comment or a second lookup beside it cannot stand in for the line itself. A lookup
    # without that limit reads "no issue open" once the list fills, and the step then files
    # a second issue, or closes nothing, while exiting 0; one without the author writes to
    # whichever issue took the title.
    for when, entry in pair:
        lookups = [
            line.strip()
            for line in entry["script"].splitlines()
            if ISSUE_LIST_COMMAND in line
        ]
        allowed = [ISSUE_LOOKUP]
        if (
            audit.get("drill_issue")
            and when == "closes the issue on a pass"
            and name in entry["script"]
        ):
            # The second is the drill title's: the closer looks the real issue up, then the
            # drill's, so a failure drill's issue does not outlive its drill. A closer that
            # lost that choice is reported by the drill rule alone, not for its line count.
            allowed = [ISSUE_LOOKUP, ISSUE_LOOKUP]
        if lookups != allowed:
            fail(
                f"{label}: the step that {when} must find the issue through exactly one "
                "`gh issue list` line — the --limit 1000 lookup pinned as `ISSUE_LOOKUP` "
                "(or, for a closer with a drill issue, that same line once per title) — "
                f"and its script has {len(lookups)} line(s) naming it instead: `gh` "
                "answers with the 30 newest issues by default, so a lookup that reads that "
                "page misses the audit issue — open since the first failure — and the step "
                "files a second issue, or closes nothing, while exiting 0; and the pinned "
                "line names the author, so a lookup that reads the title alone can write to "
                "an issue a participant filed under the audit's title"
            )

    # A pass proves only its own checkout. An older run can finish after a newer one has
    # reported a failure, and a closer that closes there takes the newer report away. An
    # audit whose entry declares `newest` reads the newest run the issue names, and closes
    # only when its own run is the newest: main-health's closers read the body's opening
    # sentence without comments, while the other audits' closers read the body and paged
    # bot-authored comments. Every step that closes an issue is held to it, not only the
    # pass closer: main-health closes four issues, and a close in any of them can lose a
    # report a newer run wrote.
    newest = audit.get("newest")
    writer_forms = audit.get("writer_forms", ISSUE_LAST_RUN_FORMS)
    closer_writer_forms = audit.get("closer_writer_forms", ISSUE_LAST_RUN_FORMS)
    close_titles = audit.get("close_titles", {})
    if newest:
        for entry in closers:
            script = entry["script"]
            who = (
                f"the step {entry['name']!r}"
                if entry.get("name")
                else "a step that closes an issue"
            )
            missing = newest_run_problems(script, newest, who, closer_writer_forms)
            for problem in missing:
                fail(f"{label}: {problem}")
            if not missing and lookup_ok.get(id(entry), True):
                lookup_title = close_titles.get(entry.get("name"), AUDIT_TITLE)
                for problem in close_path_problems(
                    script, (issue_lookup_for(lookup_title),), closer_writer_forms
                ):
                    fail(f"{label}: {who} {problem}")
    # The reporter keeps the newest report too: a delayed older failure must not replace a
    # newer run's body, or the closer reads the older run as the newest report and could
    # close the issue over the newer failure. Two reporters that overlap must also take
    # turns, or both read the open body before either edits it; the run-id guard still
    # decides which report is kept, so the order they run in does not matter.
    newest_reporter = audit.get("newest_reporter")
    if newest_reporter:
        edit_form = f"gh issue {refresh}"
        edit_steps = [entry for entry in reports if edit_form in entry["script"]]
        for entry in edit_steps:
            reported_script = entry["script"]
            who = (
                f"the step {entry['name']!r}"
                if entry.get("name")
                else "the step that reports a failure"
            )
            for forms, lost in (
                (writer_forms, newest_reporter["unread"]),
                ((ISSUE_RUN_ID,), newest_reporter["uncompared"]),
                ((ISSUE_NEWER_REPORT,), newest_reporter["unguarded"]),
            ):
                if not any(form in reported_script for form in forms):
                    fail(f"{label}: {who} {lost}")
            guard_body = branch_else_body(reported_script, ISSUE_NEWER_REPORT)
            edits = reported_script.count(edit_form)
            guarded_edits = guard_body.count(edit_form) if guard_body is not None else 0
            if guard_body is None or edits == 0 or guarded_edits != edits:
                fail(
                    f"{label}: {who} runs `{edit_form}` outside the branch that keeps a "
                    "newer report, so a delayed older run overwrites the newer run's report"
                )
            if skips_body_update(reported_script, edit_form):
                fail(
                    f"{label}: {who} skips the body update when the findings match, "
                    "so the body keeps an older run id and a delayed passing run can close the "
                    "issue over a newer failure"
                )
    # Every audit's issue steps must take turns: a pass closer can read the issue and
    # close it while a newer failure is reporting, and a reporter can read the open body
    # before another edits it. The group is shared and retains pending runs.
    if newest:
        relevant = [
            entry
            for entry in reports
            if any(
                command in entry["script"]
                for command in (
                    ISSUE_CREATE_COMMAND,
                    ISSUE_COMMENT_COMMAND,
                    "gh issue edit",
                    ISSUE_CLOSE_COMMAND,
                    ISSUE_REOPEN_COMMAND,
                )
            )
        ]
        scoped = [(guarded[0]["job"], "the job that reports a failure")]
        for entry in relevant:
            if entry["job"] not in {job_name for job_name, _ in scoped}:
                scoped.append((entry["job"], "the job that writes or closes an issue"))
        shared_group = None
        top_level = data.get("concurrency")
        top_group = top_level.get("group") if isinstance(top_level, dict) else top_level
        if (
            isinstance(top_group, str)
            and top_group.strip()
            and not group_keys_on_run_id(top_group)
        ):
            if isinstance(top_level, str):
                fail(
                    f"{label}: workflow concurrency group {top_level!r} can be "
                    "shared across runs but has no `queue: max`, so a later run "
                    "replaces a pending audit and its failure is never reported"
                )
            else:
                if top_level.get("cancel-in-progress"):
                    fail(
                        f"{label}: workflow concurrency group {top_group!r} cancels "
                        "a running audit, so a failing run can be stopped before it "
                        "reports"
                    )
                if top_level.get("queue") != "max":
                    fail(
                        f"{label}: workflow concurrency group {top_group!r} can be "
                        "shared across runs but has no `queue: max`, so a later run "
                        "replaces a pending audit and its failure is never reported"
                    )
        for job_name, role in scoped:
            scoped_job = jobs.get(job_name)
            if not isinstance(scoped_job, dict):
                serial = None
            elif "concurrency" in scoped_job:
                serial = scoped_job.get("concurrency")
                job_group = serial.get("group") if isinstance(serial, dict) else serial
                conflict = job_group_conflict(label, role, job_group, top_group)
                if conflict:
                    fail(conflict)
                    break
            else:
                serial = top_level
            group = serial.get("group") if isinstance(serial, dict) else None
            if (
                not isinstance(group, str)
                or not group.strip()
                or "${{" in group
            ):
                fail(
                    f"{label}: {role} has no shared concurrency group, so two issue "
                    "steps can run at once and race to create, reopen or close the same "
                    "report"
                )
                break
            if serial.get("cancel-in-progress"):
                fail(
                    f"{label}: {role} cancels a running audit, so a failing run can be "
                    "stopped before it reports"
                )
                break
            if serial.get("queue") != "max":
                fail(
                    f"{label}: {role} has no `queue: max`, so a later run replaces a "
                    "pending audit and its failure is never reported"
                )
                break
            if shared_group is None:
                shared_group = group
            elif normalized_group(group) != normalized_group(shared_group):
                fail(
                    f"{label}: {role} uses concurrency group {group!r}, not the failure "
                    f"reporter's {shared_group!r}, so the issue steps can overlap"
                )
                break
            needs = scoped_job.get("needs") if isinstance(scoped_job, dict) else None
            if isinstance(needs, str):
                needed = {needs}
            elif isinstance(needs, list):
                needed = {str(item) for item in needs}
            else:
                needed = set()
            if job_name not in audit_jobs and not audit_jobs.issubset(needed):
                fail(
                    f"{label}: {role} does not depend on the audit job, so an "
                    "independent closer can run after a failed audit and close the "
                    "issue from the same run"
                )
                break
    if len(problems) == before:
        print(
            f"ok {label}: {audit['summary']}, with its own token, reporting its "
            "failures as an issue and closing that issue on a pass"
        )


# How a reporter names the trigger of the run that filed its issue, pinned whole rather
# than searched for. Every claim used to open "The scheduled …", which a push to `main`
# and a hand dispatch printed too: the issue then described a run whose slot may never
# have fired. The word is derived once from `github.event_name`, so a claim that
# interpolates it cannot call all three triggers by one name.
TRIGGER_CASE = re.compile(
    r"(?m)^\s*trigger=\$\(case \"\$\{\{ github\.event_name \}\}\" in\s*"
    r"schedule\)\s*printf 'scheduled' ;;\s*"
    r"push\)\s*printf 'push-triggered' ;;\s*"
    r"workflow_dispatch\)\s*printf 'dispatch-triggered' ;;\s*"
    r"\*\)\s*printf '%s-triggered' \"\$\{\{ github\.event_name \}\}\" ;;\s*"
    r"esac\)"
)
# The line that hands the word to a body script, which cannot read the workflow's own
# mapping: without it the script has to choose a trigger of its own, and the one it used to
# choose was "scheduled".
TRIGGER_ARGUMENT = re.compile(r"--trigger\s+\"?\$trigger\b")


def check_audit_wording(label, data, audit, sources=None):
    """The issue must name the trigger the run had, and its closer only what it judged.

    A scheduled failure is a red row nobody watches, which is why each audit files an
    issue; but a push to `main` and a hand dispatch file that same issue, and every claim
    opened "The scheduled … audit failed". A reader deciding whether to act was told a
    scheduled run had found something when no scheduled run had happened, and the record
    could not tell the cadence anyone worries about from the merge that just landed. The
    trigger is derived once from `github.event_name` into a `trigger` word, each claim
    prints it, and an audit that composes its body in a Tools script is handed it rather
    than picking one of its own.

    The closer is the other half: a passing run has not necessarily judged every check,
    because the grace window lets a run exit 0 with a required context still queued or not
    reported at all. An audit whose entry declares `closer` therefore branches on the state
    the audit recorded: the stronger sentence — every required check passed — sits inside
    the branch for a complete judgment, and the weaker one — nothing concluded red, some
    were still pending or missing — is what a run that judged less prints. A closer that
    cannot read the log makes the weaker claim, since it has no evidence for the stronger.
    A closer whose audit declares a drill issue closes that one on a drilled pass, so the
    staged run ends a drill rather than a fault, and the honest sentence has to be printed
    in every branch the drill input selects: one dropped from the comment would pass on the
    strength of the notice above it.
    """
    drill = audit.get("drill") or {}
    claim = drill.get("claim")
    if not isinstance(data, dict) or not claim:
        return
    steps = [
        step
        for job in (data.get("jobs") or {}).values()
        if isinstance(job, dict)
        for step in job.get("steps") or []
        if isinstance(step, dict)
    ]
    reporters = [
        step
        for step in steps
        if "gh issue" in str(step.get("run") or "")
        and "failure" in str(step.get("if") or "")
    ]
    if not reporters:
        # The scheduled-audit rule already says why a failed run files nothing.
        return
    reporter = str(reporters[0].get("run") or "")
    body = drill.get("body") or {}
    text = body_source(body["script"], sources) if body else None
    composed = reporter + ("\n" + text if text else "")
    scheduled = f"The scheduled {claim}"
    triggered = f"The %s {claim} on run %s"
    if scheduled in composed:
        fail(
            f"{label}: the issue still opens {scheduled!r} for every run, so a merge and a "
            "hand dispatch are filed as a scheduled failure — a run that may never have "
            "happened; name the trigger the run actually had instead"
        )
    if triggered not in composed:
        fail(
            f"{label}: the reporter no longer prints {triggered!r}, the claim that names "
            "the trigger it had in `$trigger`; keep it and update claim in "
            "SCHEDULED_AUDITS together with it"
        )
    elif not TRIGGER_CASE.search(reporter):
        fail(
            f"{label}: the reporter does not derive a `trigger` word from "
            "github.event_name, so its claim names one trigger whatever started the run"
        )
    if body:
        if text and triggered not in text:
            fail(
                f"{label}: {body['script']} no longer prints {triggered!r}, so every body "
                "it composes would name a trigger the workflow chose for it"
            )
        if text and not TRIGGER_ARGUMENT.search(reporter):
            fail(
                f"{label}: the step does not pass the run's trigger to "
                f"{body['script']} as --trigger, so the body would have to choose one"
            )
    closer = audit.get("closer")
    if not closer:
        return
    closers = [
        step
        for step in steps
        if "issue close" in str(step.get("run") or "")
        and "success" in str(step.get("if") or "")
    ]
    if not closers:
        # The scheduled-audit rule already requires a step that closes on a pass.
        return
    closing = str(closers[0].get("run") or "")
    if closer["log"] not in closing:
        fail(
            f"{label}: the close step never reads {closer['log']}, the log the audit's "
            "verdict goes to, so it cannot tell a run that judged every check from one "
            "that passed inside the grace window"
        )
    judged = branch_body(closing, closer["state"])
    if judged is None:
        fail(
            f"{label}: the close step no longer branches on {closer['state']!r}, the "
            "state the audit records, so every pass makes the same claim whatever it "
            "judged"
        )
    elif closer["complete"] not in judged:
        fail(
            f"{label}: the close step does not print {closer['complete']!r} only when "
            f"the audit judged every check, so {closer['never']}"
        )
    elif closer["partial"] in judged:
        fail(
            f"{label}: the close step prints {closer['partial']!r} where every check "
            "was judged, so a complete pass and a partial one read the same"
        )
    if closer["partial"] not in closing:
        fail(
            f"{label}: the close step no longer prints {closer['partial']!r}, so a run "
            "that passed with a required check still pending or missing would have only "
            "the stronger sentence to print"
        )
    # The weaker sentence is reached by a staged drill, because a settled `main` cannot be
    # made to pass with a context still pending. A comment filed by one must say nothing was
    # judged before it quotes the sentence, or a run that read no tip reads as one that did.
    partial = (audit.get("drill") or {}).get("partial")
    if partial:
        drilled = branch_bodies(closing, "inputs." + partial["input"])
        if not drilled:
            fail(
                f"{label}: the close step never reads inputs.{partial['input']}, so the "
                "staged drill would file the weaker sentence as a judgment that was made"
            )
        elif any(partial["honest"] not in body for body in drilled):
            fail(
                f"{label}: the close step does not print {partial['honest']!r} inside the "
                f"branch inputs.{partial['input']} selects, so a drilled pass reads as a "
                "real one"
            )


def dispatch_bound(path=None):
    """The bound `Tools/check-audit-runs.py` applies when it is passed no value.

    Read from the script rather than held as a literal here, so the rule cannot certify a
    workflow default that agrees with a copy which has since parted from the script the
    dispatch runs. `None` means the script no longer declares a numeric default at all,
    which the rule reports instead of comparing against a bound nothing applies.
    """
    path = ROOT / DISPATCH_SCRIPT if path is None else Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = DISPATCH_BOUND_DECL.search(text)
    return float(match.group(1)) if match else None


def check_dispatch_stale(label, data, loaded):
    """The one place a stale audit may be started, and the checks it must keep.

    `Tools/check-audit-runs.py` reports a stale audit from inside the required `Validate`
    job, which holds `actions: read`: enough to ask, not enough to start a run, on purpose
    — that job runs for every pull request, a fork's included, so a token that writes to
    the Actions API is not something a required check may carry. This workflow is the
    repair, and it is hand-only for the same reason a scope is: a `schedule` would make
    the watchdog act on the audits it watches, and a `push` would dispatch on an ordinary
    merge. A missing `actions: write` makes every dispatch refuse with a 403 that reads
    like a disabled workflow, and a command without `--dispatch-stale` reports the
    staleness again and repairs none of it. The write scope is held read-only in `ci.yml`
    and the flag to this one file, so neither can drift into the required check.

    The dispatch's `max_age_hours` input is the same argument from the other side: a step
    that passes a literal, or no `--max-age-hours` at all, leaves a dispatch that can only
    repeat what the watchdog said on a fresh tree, so the dedupe lookup and the POST this
    workflow exists to prove never run. Its default is compared with the bound
    `Tools/check-audit-runs.py` declares, read from the file rather than copied here, so
    the rule cannot agree with a literal the script has left behind.

    The `0` that proves those requests also pays for them: all five audits are started,
    and each success is a fresh success to the watchdog, so a real fault in the following
    36 hours waits for the drill's successes to age past the bound.
    `Tools/check-audit-runs.py` therefore refuses a press below its own bound while an
    audit is already past it — a finding is never spent to prove a dispatch, and those
    runs cannot be told apart from a repair's afterwards. Nothing in this rule enforces
    either half; the note stays where the input is read, so someone who lowers the bound
    knows both what the press buys and what it spends.

    The concurrency group is the other half of the same problem: the lookup is a read and
    the dispatch is a write, so two presses that overlap both see no run queued on that ref
    and both post. One group every press shares makes the second wait, and by then the runs
    the first started answer its lookup. It is the one group here that is not keyed on
    `github.run_id`, so the rule checks for that key's absence and for
    `cancel-in-progress` staying false; a cancelled press would leave some of the four
    audits started and the rest stale.
    """
    if not isinstance(data, dict):
        # A file that does not parse is already a failure of its own.
        return
    before = len(problems)
    spec = data.get("on", data.get(True, MISSING))
    events = event_map(spec) if spec is not MISSING else None
    if not isinstance(events, dict):
        fail(
            f"{label} has no readable `on:` block, so nothing says whether it runs only "
            "when someone asks for it"
        )
        return
    if "workflow_dispatch" not in events:
        fail(
            f"{label} has no workflow_dispatch, so the stale audit it repairs cannot be "
            "started by hand at all"
        )
        return
    extra = sorted(str(name) for name in events if name != "workflow_dispatch")
    if extra:
        fail(
            f"{label} also triggers on {', '.join(extra)}, so it dispatches the audits "
            "without anyone asking: a schedule makes the watchdog act on the audits it "
            "watches, and a push dispatches on an ordinary merge"
        )
    dispatch = events.get("workflow_dispatch")
    inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    bound = inputs.get(DISPATCH_INPUT) if isinstance(inputs, dict) else None
    if not isinstance(bound, dict):
        fail(
            f"{label} declares no {DISPATCH_INPUT} input, so a hand dispatch always "
            "judges the same bound the watchdog already reported on: while every audit "
            "is fresh, the dedupe lookup and the dispatch itself are never reached"
        )
    else:
        hours = dispatch_bound()
        declared = str(bound.get("default", "")).strip()
        if hours is None:
            fail(
                f"{DISPATCH_SCRIPT} declares no numeric MAX_AGE_HOURS, so nothing says "
                f"which bound a press that passes no {DISPATCH_INPUT} value is judged "
                "against"
            )
        else:
            try:
                agrees = float(declared) == hours
            except ValueError:
                agrees = False
            if not agrees:
                fail(
                    f"{label} defaults {DISPATCH_INPUT} to "
                    f"{declared or 'nothing'}, so a press that passes no value judges "
                    f"against another bound than the {hours:g}h {DISPATCH_SCRIPT} "
                    "itself applies"
                )
    # The dedupe lookup is a read and the dispatch is a write, so two presses that overlap
    # both see no run queued and both post: the second press has to wait for the first for
    # its lookup to see what the first started. That is the opposite of every other group
    # here, which keys on `github.run_id` so nothing can join it, so the rule says the
    # group is shared and that it never cancels the press in flight.
    block = data.get("concurrency")
    if block is None:
        fail(
            f"{label} has no concurrency group, so two presses run at once: both read "
            "the dedupe lookup before either dispatches and both start the same runs"
        )
    elif isinstance(block, str):
        group, cancel = block, False
        if not group.strip():
            fail(f"{label}: concurrency names no group, got {block!r}")
        elif RUN_ID_EXPRESSION in group:
            fail(
                f"{label}: concurrency group {group!r} keys on github.run_id, which "
                "gives each press a group of its own, so two presses still read the "
                "lookup before either dispatches and both start the same runs"
            )
    elif isinstance(block, dict):
        group = block.get("group")
        cancel = block.get("cancel-in-progress")
        if not isinstance(group, str) or not group.strip():
            fail(
                f"{label}: concurrency.group must name the group every press shares, "
                f"got {group!r}"
            )
        elif RUN_ID_EXPRESSION in group:
            fail(
                f"{label}: concurrency.group {group!r} keys on github.run_id, which "
                "gives each press a group of its own, so two presses still read the "
                "lookup before either dispatches and both start the same runs"
            )
        if cancel:
            fail(
                f"{label}: concurrency.cancel-in-progress cancels the press that is "
                "running, so a click arrives while some of the five audits are already "
                "dispatched and the rest are not"
            )
    else:
        fail(
            f"{label}: concurrency must be a group name or a mapping, got {block!r}"
        )
    scopes = data.get("permissions")
    if not isinstance(scopes, dict):
        fail(
            f"{label} declares no permissions, so the job's token carries whatever the "
            "repository default grants instead of the one scope the dispatch needs"
        )
    else:
        actions = str(scopes.get("actions") or "").strip()
        if actions != "write":
            fail(
                f"{label} grants actions: {actions or 'none'}, so every dispatch is "
                "refused with a 403 that reads like a disabled workflow"
            )
        for name, value in sorted(scopes.items()):
            if name != "actions" and str(value).strip() == "write":
                fail(
                    f"{label} grants {name}: write beside the dispatch, so a workflow "
                    "that starts runs also edits what it is starting them for"
                )
    runners = []
    jobs = data.get("jobs")
    for job_name, job in (jobs if isinstance(jobs, dict) else {}).items():
        if not isinstance(job, dict):
            continue
        job_env = job.get("env") if isinstance(job.get("env"), dict) else {}
        for step in job.get("steps") or []:
            if not isinstance(step, dict):
                continue
            run = str(step.get("run") or "")
            if audit_invocation(DISPATCH_SCRIPT).search(run):
                step_env = step.get("env") if isinstance(step.get("env"), dict) else {}
                runners.append((job_name, run, {**job_env, **step_env}))
    if not runners:
        fail(
            f"{label}: no step hands {DISPATCH_SCRIPT} to an interpreter, so a hand "
            "dispatch repairs nothing"
        )
    for job_name, run, env in runners:
        where = f"the step in job {job_name!r}"
        if DISPATCH_FLAG not in run:
            fail(
                f"{label}: {where} runs {DISPATCH_SCRIPT} without {DISPATCH_FLAG}, so it "
                "reports the stale audits again and starts none of them"
            )
        if str(env.get("GITHUB_TOKEN") or "").strip() != AUDIT_TOKEN:
            fail(
                f"{label}: {where} sets no GITHUB_TOKEN of its own, so the dispatch runs "
                "on the unauthenticated quota and is refused"
            )
        if DISPATCH_BOUND_FLAG not in run:
            fail(
                f"{label}: {where} runs {DISPATCH_SCRIPT} without {DISPATCH_BOUND_FLAG}, "
                f"so the {DISPATCH_INPUT} input is read by nothing and a hand dispatch "
                "cannot lower the bound to reach the dedupe lookup and the dispatch"
            )
        elif "$" + DISPATCH_BOUND_VAR not in run:
            fail(
                f"{label}: {where} passes {DISPATCH_BOUND_FLAG} without "
                f"${DISPATCH_BOUND_VAR}, so the bound is a literal in the command and "
                f"the {DISPATCH_INPUT} input changes nothing"
            )
        if not DISPATCH_INPUT_USE.search(str(env.get(DISPATCH_BOUND_VAR) or "")):
            fail(
                f"{label}: {where} sets {DISPATCH_BOUND_VAR} to "
                f"{str(env.get(DISPATCH_BOUND_VAR) or 'nothing')!r} rather than "
                f"${{{{ inputs.{DISPATCH_INPUT} }}}}, so the workflow's own default "
                "stands in for the one the person dispatching chose"
            )
    # The required job keeps the read scope, and the flag stays in this file: a write here
    # is a hand's decision, and either one moving is what would put it in front of every
    # pull request instead.
    ci = loaded.get(CI_WORKFLOW) if isinstance(loaded, dict) else None
    if isinstance(ci, dict):
        ci_scopes = ci.get("permissions")
        granted = (
            str((ci_scopes or {}).get("actions") or "").strip()
            if isinstance(ci_scopes, dict)
            else ""
        )
        if granted != "read":
            fail(
                f".github/workflows/{CI_WORKFLOW} grants the workflow-level token "
                f"actions: {granted or 'none'}, so the required `Validate` check would "
                "hold a token that starts workflow runs and be able to dispatch beside "
                "every pull request; the repair belongs here, on a hand dispatch"
            )
    for name, other in (loaded or {}).items():
        if name == DISPATCH_WORKFLOW or not isinstance(other, dict):
            continue
        other_jobs = other.get("jobs")
        for job_name, job in (other_jobs if isinstance(other_jobs, dict) else {}).items():
            if not isinstance(job, dict):
                continue
            for step in job.get("steps") or []:
                if isinstance(step, dict) and DISPATCH_FLAG in str(step.get("run") or ""):
                    fail(
                        f".github/workflows/{name}: the step in job {job_name!r} runs "
                        f"{DISPATCH_FLAG}, which belongs to {DISPATCH_WORKFLOW} alone: a "
                        "workflow that runs for a pull request or a branch must not start "
                        "other runs with its token"
                    )
    if len(problems) == before:
        print(
            f"ok {label}: a hand dispatch starts each audit the watchdog reports stale, "
            "with `actions: write` and no other write scope"
        )


def workflow_paths(directory=WORKFLOW_DIR):
    """Every workflow file GitHub accepts there, in name order: `.yml` and `.yaml`.

    Both spellings, because a workflow renamed to `.yaml` would otherwise be missing from
    the generic rules — timeouts, pins, continuations — with nothing to show it.
    """
    directory = Path(directory)
    if not directory.is_dir():
        return []
    return sorted([*directory.glob("*.yml"), *directory.glob("*.yaml")])


def check_pin_review(label, data):
    """The pin review must always report, and judge only a pull request's workflow change.

    Its check is required on `main`, so its quiet failure is the opposite of the others':
    a `paths` filter on the trigger means GitHub creates no run at all for a pull request
    that changes something else, and a required check that is never created stays pending
    and blocks a merge over a pin nobody touched. The filter therefore lives in the job —
    one step reads the changed files with `git diff` and the audit is gated on its output
    — and the job keeps the exact name that is required, because a renamed job reports a
    check nothing requires. A job-level `if:` can skip the check outright, and a gate step
    that no longer names `.github/workflows/**` leaves no filter at all. The script, its
    token and the read-only scope are held for the reasons they always were.
    """
    if data is None:
        return fail(
            f"{label} is missing; a pin changed in a pull request would be judged only "
            "by the next daily audit"
        )

    before = len(problems)
    spec = data.get("on", data.get(True, MISSING))
    mapping = event_map(spec) if spec is not MISSING else None
    if not isinstance(mapping, dict) or "pull_request" not in mapping:
        fail(
            f"{label} does not trigger on pull_request, so a changed pin is not judged "
            "before it merges"
        )
    else:
        if "pull_request_target" in mapping:
            fail(
                f"{label} also triggers on pull_request_target, which runs against a "
                "fork's code with the base repository's writable token"
            )
        config = mapping["pull_request"]
        filters = [
            key
            for key in REVIEW_FILTERS
            if key in (config if isinstance(config, dict) else {})
        ]
        if filters:
            fail(
                f"{label} filters pull_request by {', '.join(filters)} at the trigger, "
                "so GitHub creates no run at all for a pull request that changes "
                f"anything else — and {REVIEW_CHECK!r} is a required check on main, so "
                "it would stay pending and block every merge; filter inside the job "
                "instead"
            )

    permissions = data.get("permissions")
    if not isinstance(permissions, dict) or permissions.get("contents") != "read":
        fail(
            f"{label} does not set permissions: contents: read, so a pull-request run "
            "holds more than the read-only lookups need"
        )
    else:
        writes = sorted(
            name
            for name, value in permissions.items()
            if str(value) in ("write", "write-all")
        )
        if writes:
            fail(
                f"{label}: permissions grant write access ({', '.join(writes)}), so a "
                "pull-request run holds more than the lookups need"
            )

    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping, so the review cannot run")
    for name, job in jobs.items():
        if not isinstance(job, dict):
            fail(f"{label}: job {name!r} must be a mapping")

    # The name is the check the repository requires, so it is not free to change.
    reviews = [
        name
        for name, job in jobs.items()
        if isinstance(job, dict) and str(job.get("name") or "").strip() == REVIEW_CHECK
    ]
    if not reviews:
        return fail(
            f"{label} has no job named {REVIEW_CHECK!r}, which is the check required on "
            "main; a required check no job reports is never satisfied, so every pull "
            "request would wait on it"
        )

    auditing = 0
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        job_env = job.get("env") if isinstance(job.get("env"), dict) else {}
        steps = [step for step in job.get("steps") or [] if isinstance(step, dict)]
        review = name in reviews
        if review and "if" in job:
            fail(
                f"{label}: job {name!r} has a job-level if:, so the check required on "
                "main can be skipped instead of reporting on the pins; gate the audit "
                "step, not the job"
            )
        for step in steps:
            if not isinstance(step.get("run"), str):
                continue
            if not AUDIT_INVOCATION.search(step["run"]):
                continue
            auditing += 1
            step_env = step.get("env") if isinstance(step.get("env"), dict) else {}
            value = step_env.get("GITHUB_TOKEN", job_env.get("GITHUB_TOKEN"))
            if str(value).strip() != AUDIT_TOKEN:
                fail(
                    f"{label}: the step running {AUDIT_SCRIPT} sets GITHUB_TOKEN to "
                    f"{value!r} instead of {AUDIT_TOKEN}, so its lookups run on the "
                    "unauthenticated quota or not at all"
                )
            if not review:
                fail(
                    f"{label}: job {name!r} runs {AUDIT_SCRIPT} but is not named "
                    f"{REVIEW_CHECK!r}, so the required check reports a job that audits "
                    "nothing and the audit itself is never required"
                )
                continue
            gate = REVIEW_GATE.search(str(step.get("if") or ""))
            if gate is None:
                fail(
                    f"{label}: the step running {AUDIT_SCRIPT} has no if: on a step "
                    "output, so it audits every pull request; the trigger carries no "
                    "paths filter any more, since the required check must be created "
                    "for every pull request, so the filter has to be this gate"
                )
                continue
            gate_id = gate.group(1)
            source = next(
                (
                    step
                    for step in steps
                    if str(step.get("id") or "").strip() == gate_id
                ),
                None,
            )
            if source is None:
                fail(
                    f"{label}: the audit step is gated on step {gate_id!r}, which the "
                    "job does not define, so its output is empty and the audit never "
                    "runs"
                )
            elif REVIEW_PATHS not in str(source.get("run") or ""):
                fail(
                    f"{label}: the step gating the audit on {gate_id!r} never names "
                    f"{REVIEW_PATHS!r}, so nothing limits the audit to a pull request "
                    "that changes a workflow: the filter that moved out of the trigger "
                    "is gone"
                )
    if not auditing:
        fail(
            f"{label} has no step running {AUDIT_SCRIPT}, so nothing judges the pins a "
            "pull request changes"
        )
    if len(problems) == before:
        print(
            f"ok {label}: always reports, and audits only a pull request that changes a "
            "workflow"
        )


def check_alert_register(label, data):
    """The register's pull-request comparison must name its three files and report only.

    `security-scan.yml` decides in a step whether a pull request touches the register, the
    checker or the workflow, because a `paths:` filter on the trigger would also stop the
    dependency audit on a pull request that changes a lockfile. Both halves of that
    decision are invisible when dropped: a path left out of the diff leaves the pull
    request that edits that file compared on the merge alone, and a comparison run
    without `--report-only` fails a branch over a tab another merge can move. The checker
    compared is the base branch's, so the line held is the one that runs it with the flag,
    not any mention of the flag. The guard also runs on a pull request alone: a push, the
    cron and a dispatch have no base branch, so the diff would name an empty base and fail
    the merge that changed the register instead of comparing it. Every comparison in that
    `if:` names the pull request and is a bare equality, so neither a conjunction beside
    it, a negation around it nor an ordering can carry another event in.
    """
    if data is None:
        return fail(
            f"{label} is missing; a pull request would no longer compare the register "
            "with the code-scanning API before merge"
        )

    before = len(problems)
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping, so the comparison cannot run")

    steps = [
        step
        for job in jobs.values()
        if isinstance(job, dict)
        for step in job.get("steps") or []
        if isinstance(step, dict)
    ]

    guard = next(
        (step for step in steps if ALERT_GUARD_DIFF in str(step.get("run") or "")),
        None,
    )
    if guard is None:
        fail(
            f"{label} has no step running `{ALERT_GUARD_DIFF}`, so nothing limits the "
            "comparison to a pull request that changes the register, the checker or "
            "this workflow"
        )
    else:
        script = str(guard.get("run") or "")
        limit = str(guard.get("if") or "")
        clause = pull_request_limit(limit)
        if clause is not None:
            fail(
                f"{label}: the step that decides whether to compare the register "
                f"runs outside a pull request: its `if:` {clause}; a push carries no "
                "base branch and the diff would name an empty one"
            )
        loop = ALERT_PATH_LOOP.search(script)
        listed = loop.group(1).split() if loop else []
        if not listed:
            fail(
                f"{label}: the step that decides whether to compare the register has "
                "no `for path in` loop over the files it diffs, so nothing reads the "
                "paths the diff returned"
            )
        else:
            for path in ALERT_GUARD_PATHS:
                if path not in listed:
                    fail(
                        f"{label}: the loop the guard's diff feeds never names {path!r}, "
                        "so a pull request that changes only that file is compared on "
                        "the merge alone"
                    )

    invocation = audit_invocation(ALERT_SCRIPT)
    comparing = [
        step for step in steps if invocation.search(str(step.get("run") or ""))
    ]
    if not comparing:
        fail(
            f"{label} has no step running {ALERT_SCRIPT}, so nothing compares the "
            "register with the code-scanning API"
        )
    elif not any(
        ALERT_MODE_CALL.search(str(step.get("run") or "")) for step in comparing
    ):
        fail(
            f"{label}: no step runs {ALERT_SCRIPT} with {ALERT_MODE}, so a pull request "
            "is failed over a register another merge can move instead of warned"
        )

    if len(problems) == before:
        print(
            f"ok {label}: compares the register on a pull request that changes one of "
            "its three files, report-only"
        )


def check_base_ref(loaded):
    """A step that reads `github.base_ref` must run on a pull request alone.

    Only a pull request has a base branch, so a push, the cron and a dispatch leave
    `github.base_ref` empty: a step that builds a path from it reads nothing, or fails on an
    empty one, and no run says which of the two happened. The read is the value a step
    runs, tests, passes on or exports, and its `if:` is held to the alert register's guard
    limit, so a disjunction, a negation, an ordering and a second event beside the pull
    request all fail here as they do there.
    """
    before = len(problems)
    reads = 0
    for workflow, data in sorted(loaded.items()):
        if not isinstance(data, dict):
            continue
        label = f".github/workflows/{workflow}"
        for job_name, job in (data.get("jobs") or {}).items():
            if not isinstance(job, dict):
                continue
            for number, step in enumerate(job.get("steps") or [], 1):
                if not isinstance(step, dict) or not reads_base_ref(step):
                    continue
                reads += 1
                where = f"job {job_name!r} step {number}"
                if step.get("name"):
                    where = f"{where} ({step['name']!r})"
                clause = pull_request_limit(str(step.get("if") or ""))
                if clause is None:
                    continue
                fail(
                    f"{label}: {where} reads {BASE_REF}, which a push, the cron and a "
                    f"dispatch leave empty, and its `if:` {clause}"
                )
    if len(problems) == before:
        print(
            f"ok {reads} step(s) reading {BASE_REF}: every one runs on a pull request "
            "alone"
        )


def check_every_closer_is_guarded(loaded):
    """Every step that closes an issue must be in a workflow a rule reads closers from.

    Only `SCHEDULED_AUDITS` and `verify-release.yml` have a rule that checks their
    closers' newest-report guard. A closer in any other workflow would close over a newer
    report with every check still green.
    """
    before = len(problems)
    covered = {audit["workflow"] for audit in SCHEDULED_AUDITS}
    covered.add(VERIFY_WORKFLOW)
    for workflow, data in sorted(loaded.items()):
        if workflow in covered or not isinstance(data, dict):
            continue
        for where, script, _ in run_blocks(data):
            if "gh issue close" not in script:
                continue
            fail(
                f".github/workflows/{workflow}: {where} runs `gh issue close`, but "
                f"{workflow} is neither a scheduled audit nor {VERIFY_WORKFLOW}: no "
                "rule checks its newest-report guard. Move the close into a covered "
                "workflow, or add the workflow to SCHEDULED_AUDITS with the guard"
            )
    if len(problems) == before:
        print(
            f"ok {len(loaded)} workflows: every `gh issue close` sits in a "
            "scheduled audit or the verifier's report workflow"
        )


RUNNER = "run-tests.py"
# The documents that tell a reader how to run the checks. Each must point at the runner
# rather than list the suite: that list is the one a check added tomorrow is missing from,
# whether the reader is a person or Copilot coding agent.
SUITE_GUIDES = ("README.md", "CONTRIBUTING.md", ".github/copilot-instructions.md")
SUITE_FAMILIES = ("test_*.py", "check-*.py")
# A workflow naming one of those files with no argument of its own: the runner already runs
# it, so the step is a second list of what the suite is.
BARE_SUITE_ENTRY = re.compile(
    r"Tools/(test_[A-Za-z0-9_]+\.py|check-[A-Za-z0-9-]+\.py)(?=\s*(?:$|[|;&)#]))"
)
# A step that runs one check the suite runs, for a reason the suite cannot meet, is not a
# second list of it. `release.yml` re-checks the version on the tag after the CI gate,
# because the stamped sites are the artifact's own claim, and `ci.yml`'s Windows job runs
# the pre-push self-test there because the fault that read had is the platform's: the suite
# runs on Linux, where a bytes argument to git works either way. Each entry is one visible
# line with why, so the exception is read rather than inferred from a passing run. The
# entry is held to a step in that workflow that runs the file: a step dropped from the
# workflow, a comment naming the file, and a workflow that is gone each fail here, so the
# exception cannot outlive the step it stands for.
RECHECKS = {
    "release.yml": {"check-version.py": "re-checks the version on the tag it publishes"},
    "ci.yml": {
        "test_pre_push.py": (
            "re-runs the read on Windows, where the fault was, since the suite runs on Linux"
        )
    },
}
# A file no workflow can run: the skip is a decision rather than a claim about a step
# somewhere else, so it is written here once, with what that decision costs. The network
# alone is not enough to land here: the audits that ask GitHub have workflows of their own.
# This one takes two arguments a workflow has no source for — the commit a reader is
# judging and the floor Part C of `docs/Workers-Builds.md` records — so the suite leaves
# it to that reader. `check_skipped_are_run` fails when an entry outlives it.
NOT_IN_CI = {
    "check-workers-builds.py": (
        "reads one commit's check list from the GitHub API and takes the commit to judge "
        "and one from before the disconnect from the person running Part C of "
        "docs/Workers-Builds.md; a workflow has neither ref"
    ),
}
# A file named in a `run:` block, after masking, so a comment beside a step does not count.
SUITE_FILE_MENTION = re.compile(r"Tools/([A-Za-z0-9_.-]+\.py)")
# A workflow a skip's reason names: `core-checks.yml`, `pin-audit.yml`, and a path form.
WORKFLOW_MENTION = re.compile(r"([A-Za-z0-9_.-]+\.ya?ml)\b")
# Python in `Tools/` that is not a check. Each is named once with what it is instead,
# because a script outside both families is run by nothing and nothing else says so.
NOT_CHECKS = {
    "pre-push.py": (
        "reads the branch checked out here and says what pushing it would do; a "
        "workflow has no branch of its own to judge, and the read writes nothing"
    ),
    "stamp-version.py": (
        "writes a version bump into the tree; the release procedure runs it by hand, "
        "and a workflow that ran it would rewrite files instead of checking them"
    ),
    "pin-runbook.py": (
        "writes the runbook's two copies and its pin from a read of the Freebuff doc; "
        "no workflow can open that doc, and the read the guard checks is a person's"
    ),
    "version_sites.py": (
        "a module `check-version.py` and `stamp-version.py` import, not a script"
    ),
    "prose_width.py": (
        "the width rule `check-changelog-width.py` and `check-doc-width.py` import, "
        "not a script"
    ),
}
# The subprocess entry points that take a text mode. A call naming one of these with
# `text=True` or `universal_newlines=True` and no `encoding` decodes with the locale's
# preferred encoding, which is ASCII under `LC_ALL=C`.
SUBPROCESS_CALLS = ("run", "call", "check_call", "check_output", "Popen")
# The `Path` methods that always read or write text, so the same default decides how.
TEXT_FILE_METHODS = ("read_text", "write_text")
# The environment that makes Python's default text encoding ASCII: the C locale, with
# PEP 538's coercion and the UTF-8 mode both off, since either would put it back on UTF-8.
STRICT_LOCALE_ENV = {
    "LC_ALL": "C",
    "PYTHONCOERCECLOCALE": "0",
    "PYTHONUTF8": "0",
}
# The suite files the runner leaves to `core-checks.yml`: they drive a server process, and
# a server that encodes its argv or decodes its child with the locale's preferred encoding
# fails there rather than here.
STRICT_SERVER_TESTS = (
    "test_parity.py",
    "test_injection.py",
    "test_session_survival.py",
)


# What a `NOT_HERE` that is not a plain dict literal looks like, for the failure message:
# naming the shape is the difference between "the table is wrong" and "the table is gone".
TABLE_SHAPES = {
    ast.Call: "a call",
    ast.DictComp: "a comprehension",
    ast.Name: "another name",
    ast.Attribute: "another object's attribute",
    ast.BinOp: "an expression",
    ast.Dict: "a dict whose values are not literals",
}


def runner_skips(tools):
    """The runner's `NOT_HERE` table as name -> reason, read without running it.

    Returns `(written, table, shape)`: whether the assignment is in the file at all, the dict
    it holds, and — when this reader cannot take it literally — what the value is instead.
    """
    source = (tools / RUNNER).read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "NOT_HERE"
            for target in node.targets
        ):
            try:
                return True, ast.literal_eval(node.value), None
            except ValueError:
                return True, None, TABLE_SHAPES.get(type(node.value), "an expression")
    return False, None, None


def recheck_invocation(name):
    """A command that runs `Tools/<name>`, not a line that names the file.

    `python Tools/test_pre_push.py` and `./Tools/check-version.py` run it;
    `echo Tools/test_pre_push.py` does not. Quoted text and comments are blanked before
    this is read, so a line that only mentions the file does not count.
    """
    path = re.escape(f"Tools/{name}")
    return re.compile(
        r"(?:\bpython3?(?:\.\d+)?\b[^;&|\n]*\b"
        + path
        + r"\b|^\s*(?:\./)?"
        + path
        + r"\b)",
        re.MULTILINE,
    )


def check_suite_runner(loaded, root=None):
    """Every tool check and self-test is run, and no workflow keeps a second list.

    `Tools/run-tests.py` discovers the suite from the directory listing, so a check or a
    self-test added to `Tools/` runs the moment it lands; a file that needs the network, a
    container image or a built archive is named in its `NOT_HERE` table with the reason.
    The rule holds that table to the tree — no stale names, no silent entries — requires a
    step to call the runner, and fails when a workflow names a file the runner already runs
    with no argument of its own: that step is a second list of the suite, and a second list
    is the one that drifts. A `RECHECKS` entry is what makes such a step legal, so each one
    is held to a step in its workflow that runs the file it names: an entry that outlives
    the step describes nothing, and it would let the file back into a workflow the suite
    already runs it in. `README.md`, `CONTRIBUTING.md` and the Copilot instructions are
    held to the same shape: each must point at the runner, because a list of checks kept
    for a
    reader is exactly where a check added tomorrow goes missing, and a suite file a command
    names with nothing after it is that second list again, unless the runner leaves the file
    elsewhere or the command passes an argument of its own.
    """
    before = len(problems)
    tools = (root or ROOT) / "Tools"
    if not (tools / RUNNER).is_file():
        fail(f"Tools/{RUNNER} is missing, so nothing runs the tool checks and self-tests")
        return
    written, table, shape = runner_skips(tools)
    if not written:
        fail(
            f"Tools/{RUNNER} assigns no NOT_HERE table, so this check cannot tell which "
            "files it leaves elsewhere or why"
        )
        return
    if shape is not None:
        fail(
            f"Tools/{RUNNER} assigns NOT_HERE {shape}, not a dict literal of file name to "
            "reason, so the files it leaves elsewhere can be neither read nor held to "
            "their reason; write the table out as literals"
        )
        return
    if not isinstance(table, dict):
        fail(
            f"Tools/{RUNNER} assigns NOT_HERE a {type(table).__name__} where a dict of "
            "file name to reason belongs, so its skips cannot be read"
        )
        return
    found = {path.name for family in SUITE_FAMILIES for path in tools.glob(family)}
    for name, reason in sorted(table.items()):
        if not isinstance(reason, str) or not reason.strip():
            fail(f"Tools/{RUNNER} leaves {name} elsewhere without saying why")
        elif not (tools / name).is_file():
            fail(
                f"Tools/{RUNNER} leaves {name} elsewhere, but there is no such file "
                "beside it"
            )
    # Every command line in every workflow, after masking, so an entry is held to a step
    # rather than to a comment beside one.
    command_lines = {
        workflow: [
            line
            for _where, script, _shell in run_blocks(data)
            for line in masked_lines(script.splitlines(), "bash")
        ]
        for workflow, data in loaded.items()
        if isinstance(data, dict)
    }
    for workflow, entries in sorted(RECHECKS.items()):
        lines = command_lines.get(workflow)
        for name, reason in sorted(entries.items()):
            if not isinstance(reason, str) or not reason.strip():
                fail(f"{workflow} re-runs {name} without saying what it re-checks")
            elif name not in found:
                fail(f"{workflow} re-runs {name}, which is not a file the runner has")
            elif lines is None:
                fail(
                    f"RECHECKS says {workflow} re-runs {name}, but .github/workflows "
                    f"holds no {workflow}: the entry outlived the workflow it was "
                    "written for"
                )
            elif not any(recheck_invocation(name).search(line) for line in lines):
                fail(
                    f"RECHECKS says {workflow} re-runs {name}, but no step in it runs "
                    f"Tools/{name}: the entry outlived the step it was written for, and "
                    "it would let the file back into a workflow the suite already runs "
                    "it in"
                )
    calls = 0
    for workflow, data in sorted(loaded.items()):
        for where, script, _ in run_blocks(data):
            for line in masked_lines(script.splitlines(), "bash"):
                if f"Tools/{RUNNER}" in line:
                    calls += 1
                for match in BARE_SUITE_ENTRY.finditer(line):
                    name = match.group(1)
                    if (
                        name in table
                        or name not in found
                        or name in RECHECKS.get(workflow, {})
                    ):
                        continue
                    fail(
                        f".github/workflows/{workflow}: {where} runs Tools/{name} by hand, "
                        f"which Tools/{RUNNER} already runs: a second list of the suite is "
                        "the list that drifts, so drop the step and add an argument here "
                        "only if it needs one"
                    )
    if not calls:
        fail(
            f"no step runs Tools/{RUNNER}, so the tool checks and self-tests are only run "
            "where a workflow names them"
        )
    for guide_name in SUITE_GUIDES:
        guide = (root or ROOT) / guide_name
        try:
            written_guide = guide.read_text(encoding="utf-8")
        except OSError:
            written_guide = None
        if written_guide is None:
            fail(
                f"{guide_name} is missing, so the checks it tells a reader to run are "
                f"whatever they can infer from the tree instead of Tools/{RUNNER}"
            )
            continue
        if f"Tools/{RUNNER}" not in written_guide:
            fail(
                f"{guide_name} never names Tools/{RUNNER}, so the checks it tells a "
                "reader to run are a list of their own, and a check that lands tomorrow "
                "is missing from it; point it at the runner instead of listing the suite"
            )
        for number, line in enumerate(written_guide.splitlines(), 1):
            for match in BARE_SUITE_ENTRY.finditer(line):
                name = match.group(1)
                if name in table or name not in found:
                    continue
                fail(
                    f"{guide_name}: line {number} runs Tools/{name} by hand, which "
                    f"Tools/{RUNNER} already runs: a hand-kept list of the suite is the "
                    "list that drifts, so point at the runner and keep only an "
                    "invocation that passes an argument of its own"
                )
    if len(problems) == before:
        skipped = sum(1 for name in found if name in table)
        print(
            f"ok Tools/{RUNNER}: {len(found) - skipped} of {len(found)} tool file(s) run "
            "by discovery, the rest named with what they need, and the documents that "
            "describe the suite point at the runner"
        )


def strict_locale_env(step):
    """Whether a step carries the C locale with Python's two UTF-8 fallbacks off."""
    env = step.get("env")
    if not isinstance(env, dict):
        return False
    return all(
        str(env.get(key, "")).strip() == value
        for key, value in STRICT_LOCALE_ENV.items()
    )


def check_strict_locale(label, data):
    """`ci.yml` repeats the suite and the three server tests under an ASCII default.

    A UTF-8 host hides a deliberately missing `encoding` because the locale's preferred
    encoding happens to be UTF-8. The C locale, with `PYTHONCOERCECLOCALE=0` and
    `PYTHONUTF8=0` so neither puts Python back on UTF-8, makes the default ASCII. Dropping
    the step, dropping one of the three variables, or leaving one of the three server tests
    out of it removes the coverage while every run on a UTF-8 machine stays green, so each
    is a failure here rather than a silent simplification.
    """
    before = len(problems)
    runner = False
    covered = set()
    for job in (data.get("jobs") or {}).values():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or []:
            if not isinstance(step, dict) or not isinstance(step.get("run"), str):
                continue
            if not strict_locale_env(step):
                continue
            shell = shell_of(step, job, data)
            for line in masked_lines(step["run"].splitlines(), shell):
                if f"Tools/{RUNNER}" in line:
                    runner = True
                for name in STRICT_SERVER_TESTS:
                    if f"Tools/{name}" in line:
                        covered.add(name)
    if not runner:
        fail(
            f"{label}: no step runs Tools/{RUNNER} with LC_ALL=C, "
            "PYTHONCOERCECLOCALE=0 and PYTHONUTF8=0, so a read or capture that relies on "
            "the locale being UTF-8 is never exercised where it is not"
        )
    for name in STRICT_SERVER_TESTS:
        if name not in covered:
            fail(
                f"{label}: no step runs Tools/{name} with LC_ALL=C, "
                "PYTHONCOERCECLOCALE=0 and PYTHONUTF8=0, so the server's own "
                "locale dependence is only found by a manual strict-locale run"
            )
    if len(problems) == before:
        print(
            f"ok {label}: the suite and the three server tests run a second time under "
            "LC_ALL=C with Python's UTF-8 fallbacks off"
        )


def check_skipped_are_run(loaded, root=None):
    """Every file the suite leaves elsewhere is run by a workflow, or says it runs nowhere.

    `NOT_HERE` is how a check leaves the one step the suite has, and the reason beside it
    is prose this check cannot judge: "core-checks.yml runs it on both runtimes" reads the
    same whether that job kept the step or lost it a month ago. So the reason is held to
    the workflows it names: every `.yml` in it must exist, and must run that file in a
    `run:` block — a file some other workflow happens to mention backs no claim, and a
    reason that names nothing cannot be checked at all. A file no workflow can run is
    named in `NOT_IN_CI` with why, which keeps the exception one visible line; a name that
    has since become a real step, or is not a skip at all, fails the other way, so the
    exception cannot outlive its reason either — which is what keeps the table empty,
    since a file that once needed an exception becomes a step like any other.
    """
    before = len(problems)
    written, table, shape = runner_skips((root or ROOT) / "Tools")
    if not written or shape is not None or not isinstance(table, dict):
        # A missing, unreadable or wrongly typed table is check_suite_runner's failure;
        # reporting it here too would name one problem twice.
        return
    runs = {}
    for workflow, data in sorted(loaded.items()):
        mentioned = set()
        for _where, script, _shell in run_blocks(data):
            for line in masked_lines(script.splitlines(), "bash"):
                mentioned.update(SUITE_FILE_MENTION.findall(line))
        runs[workflow] = mentioned
    named = set().union(*runs.values()) if runs else set()
    for name in sorted(table):
        if name in NOT_IN_CI:
            # Its own loop judges the reason, and fails it once if it says nothing.
            continue
        text = table[name] if isinstance(table[name], str) else ""
        workflows = sorted(set(WORKFLOW_MENTION.findall(text)))
        if not workflows:
            fail(
                f"Tools/{RUNNER} leaves {name} elsewhere, but its reason names no "
                "workflow: name the one that runs it, so the claim can be checked "
                "against that file rather than against the tree"
            )
            continue
        for workflow in workflows:
            if workflow not in runs:
                fail(
                    f"Tools/{RUNNER} leaves {name} elsewhere and says Tools/{name} is run "
                    f"by {workflow!r}, which is not a workflow in .github/workflows"
                )
            elif name not in runs[workflow]:
                others = sorted(
                    other
                    for other, mentioned in runs.items()
                    if name in mentioned and other != workflow
                )
                where = (
                    f"; {', '.join(others)} mentions it, which is not the claim"
                    if others
                    else ""
                )
                fail(
                    f"Tools/{RUNNER} leaves {name} elsewhere and says Tools/{name} is run "
                    f"by {workflow}, but that workflow's run: blocks never mention it"
                    f"{where}"
                )
    for name, reason in sorted(NOT_IN_CI.items()):
        if not isinstance(reason, str) or not reason.strip():
            fail(f"NOT_IN_CI names {name} as run nowhere without saying why")
        elif name in named:
            fail(
                f"NOT_IN_CI names {name} as a file no workflow runs, but one does: drop "
                "the exception and let the skip name its workflow"
            )
        elif name not in table:
            fail(
                f"NOT_IN_CI names {name}, which is not a file Tools/{RUNNER} leaves "
                "elsewhere, so the exception outlived the skip it was written for"
            )
    if len(problems) == before:
        print(
            f"ok {len(table)} skipped file(s): every one is run by the workflow its "
            "reason names, or named as run nowhere"
        )


def check_every_tool_is_run(root=None):
    """Every Python file in `Tools/` is a check, a skip, or named as not being one.

    `Tools/run-tests.py` discovers the suite by two filename families, so a script that
    lands under any other name is run by nothing and reported by nothing — the gap the
    runner closed, one naming convention over. Each such file must therefore be named in
    the runner's `NOT_HERE` table, where the workflow its reason names is held to running
    it, or in `NOT_CHECKS` with what it is instead. A file that is neither fails, and so
    does an entry for a file that is in a family, where it would hide a check from the
    suite, or for one that is not there at all.
    """
    before = len(problems)
    tools = (root or ROOT) / "Tools"
    written, table, shape = runner_skips(tools)
    if not written or shape is not None or not isinstance(table, dict):
        # check_suite_runner reports a table that cannot be read as one.
        return
    files = {path.name for path in tools.glob("*.py")}
    for name in sorted(files):
        if name == RUNNER or name in table or name in NOT_CHECKS:
            continue
        if any(fnmatch.fnmatch(name, family) for family in SUITE_FAMILIES):
            continue
        fail(
            f"Tools/{name} is in neither {' nor '.join(SUITE_FAMILIES)}, so "
            f"Tools/{RUNNER} never runs it and nothing else does: name it in NOT_HERE "
            "with the workflow that runs it, or in NOT_CHECKS with what it is instead"
        )
    for name, reason in sorted(NOT_CHECKS.items()):
        if not isinstance(reason, str) or not reason.strip():
            fail(f"NOT_CHECKS names Tools/{name} without saying what it is instead")
        elif name == RUNNER:
            fail(
                f"NOT_CHECKS names Tools/{RUNNER}, which is the runner itself: it needs "
                "no entry, since it is what discovers the rest"
            )
        elif name in table:
            fail(
                f"NOT_CHECKS names Tools/{name}, which Tools/{RUNNER} already leaves "
                "elsewhere: a file is a skip or it is not a check, not both"
            )
        elif name not in files:
            fail(f"NOT_CHECKS names Tools/{name}, which is not a file beside the runner")
        elif any(fnmatch.fnmatch(name, family) for family in SUITE_FAMILIES):
            fail(
                f"NOT_CHECKS names Tools/{name}, which Tools/{RUNNER} discovers as a "
                "check: an entry here would leave it out of the suite"
            )
    if len(problems) == before:
        outside = sum(
            1
            for name in files
            if name in NOT_CHECKS
            and not any(fnmatch.fnmatch(name, family) for family in SUITE_FAMILIES)
        )
        print(
            f"ok Tools/: every Python file is a check, a skip, or one of {outside} named "
            "as not a check"
        )


def reads_text(mode):
    """Whether an `open` mode leaves the stream decoding text; `None` is its default."""
    if mode is None:
        return True
    if isinstance(mode, ast.Constant) and isinstance(mode.value, str):
        return "b" not in mode.value
    # A mode this check cannot read might be binary, which needs no encoding; assuming
    # text would report a call that is already correct, so it is left alone.
    return False


def check_text_encoding(root=None):
    """Every text-mode call in `Tools/` names the encoding it reads or writes with.

    A subprocess asked for text, an `open()` without a binary mode, and a `Path`'s
    `read_text` or `write_text` all decode or encode with the locale's preferred encoding
    unless they name one — ASCII under `LC_ALL=C` — so an issue body's ellipsis, the
    installer's emoji, a parity fixture's `münchen` or a JSON file holding any of them
    raises `UnicodeDecodeError` instead of reaching the assertion the file exists to make.
    That failure is invisible on a UTF-8 machine, so a test can carry it indefinitely; only
    a run under a non-UTF-8 locale shows it. A call that passes `encoding` through
    `**kwargs` cannot be read here and is left alone, as is an `open` given a mode this
    check cannot read, since it might be binary.
    """
    before = len(problems)
    tools = (root or ROOT) / "Tools"
    checked = 0
    for path in sorted(tools.glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError) as error:
            fail(f"Tools/{path.name} cannot be parsed for its text-mode calls: {error}")
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            function = node.func
            keywords = {
                keyword.arg: keyword.value for keyword in node.keywords if keyword.arg
            }
            if (
                isinstance(function, ast.Attribute)
                and function.attr in SUBPROCESS_CALLS
                and isinstance(function.value, ast.Name)
                and function.value.id == "subprocess"
            ):
                text = keywords.get("text", keywords.get("universal_newlines"))
                if text is None or (isinstance(text, ast.Constant) and not text.value):
                    continue
                call = f"subprocess.{function.attr}"
                what = "output"
            elif (
                isinstance(function, ast.Attribute)
                and function.attr in TEXT_FILE_METHODS
            ):
                call = function.attr
                what = "text"
            elif isinstance(function, ast.Name) and function.id == "open":
                mode = node.args[1] if len(node.args) > 1 else keywords.get("mode")
                if not reads_text(mode):
                    continue
                call = "open"
                what = "text"
            else:
                continue
            checked += 1
            if "encoding" in keywords:
                continue
            fail(
                f"Tools/{path.name}:{node.lineno}: {call} reads or writes {what} without "
                "naming an encoding, so non-ASCII text raises UnicodeDecodeError under "
                'a non-UTF-8 locale; pass encoding="utf-8"'
            )
    if len(problems) == before:
        print(f"ok {checked} text-mode call(s) in Tools/: each names its encoding")


def main():
    try:
        import yaml
    except ModuleNotFoundError:
        return (
            "check-workflows.py needs PyYAML: python3 -m pip install pyyaml==6.0.3 "
            "(CI installs it before running this check)"
        )

    paths = workflow_paths()
    if not paths:
        return fail(".github/workflows has no .yml or .yaml files") or "no workflows found"

    loaded = {}
    run_block_count = 0
    for path in paths:
        label = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as error:
            mark = getattr(error, "problem_mark", None)
            where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
            fail(f"{label} is not valid YAML{where}: {error}")
            continue
        if not isinstance(data, dict):
            fail(f"{label} must be a mapping at the top level")
            continue
        loaded[path.name] = data
        check_keys(label, data)
        check_duplicate_keys(label, text, yaml)
        check_timeouts(label, data)
        check_needs_guards(label, data)
        check_pins(label, data)
        check_checkout_credentials(label, data)
        check_allowed_actions(label, data)
        check_piped_status(label, data)
        run_block_count += check_continuations(label, data)

    present = {path.name for path in paths}
    if CI_WORKFLOW not in present:
        check_tip_schedule(f".github/workflows/{CI_WORKFLOW}", None)
    elif CI_WORKFLOW in loaded:
        check_tip_schedule(f".github/workflows/{CI_WORKFLOW}", loaded[CI_WORKFLOW])

    if CODEQL_WORKFLOW not in present:
        check_codeql_schedule(f".github/workflows/{CODEQL_WORKFLOW}", None)
    elif CODEQL_WORKFLOW in loaded:
        check_codeql_schedule(
            f".github/workflows/{CODEQL_WORKFLOW}", loaded[CODEQL_WORKFLOW]
        )

    for name in PR_WORKFLOWS:
        if name not in present:
            fail(f".github/workflows/{name} is missing")
        elif name in loaded:
            check_triggers(
                f".github/workflows/{name}",
                loaded[name],
                loaded.get(CHECKS_WORKFLOW),
            )

    # A file that is present but does not parse already failed above, so only an absent
    # one is reported here; `present` answers that without a second look at the disk.
    if COPILOT_WORKFLOW not in present:
        check_copilot_setup_steps(f".github/workflows/{COPILOT_WORKFLOW}", None)
    elif COPILOT_WORKFLOW in loaded:
        check_copilot_setup_steps(
            f".github/workflows/{COPILOT_WORKFLOW}", loaded[COPILOT_WORKFLOW]
        )

    for name in CONCURRENCY_WORKFLOWS:
        if name not in present:
            fail(f".github/workflows/{name} is missing")
        elif name in loaded:
            check_concurrency(f".github/workflows/{name}", loaded[name])

    if MACOS_WORKFLOW not in present:
        check_macos_checks(f".github/workflows/{MACOS_WORKFLOW}", None)
    elif MACOS_WORKFLOW in loaded:
        check_macos_checks(f".github/workflows/{MACOS_WORKFLOW}", loaded[MACOS_WORKFLOW])

    macos = loaded.get(MACOS_WORKFLOW)
    for name in GATED_WORKFLOWS:
        if name in loaded:
            check_macos_outside_gate(
                f".github/workflows/{name}",
                loaded[name],
                macos.get("name") if isinstance(macos, dict) else None,
            )

    if RELEASE_WORKFLOW not in present:
        check_release_dispatch(f".github/workflows/{RELEASE_WORKFLOW}", None)
    elif RELEASE_WORKFLOW in loaded:
        check_release_dispatch(
            f".github/workflows/{RELEASE_WORKFLOW}", loaded[RELEASE_WORKFLOW]
        )

    if VERIFY_WORKFLOW not in present:
        check_verify_report(f".github/workflows/{VERIFY_WORKFLOW}", None)
    elif VERIFY_WORKFLOW in loaded:
        check_verify_report(
            f".github/workflows/{VERIFY_WORKFLOW}", loaded[VERIFY_WORKFLOW]
        )

    if CHECKS_WORKFLOW not in present:
        fail(f".github/workflows/{CHECKS_WORKFLOW} is missing")
    elif CHECKS_WORKFLOW in loaded:
        check_shared_checks(
            f".github/workflows/{CHECKS_WORKFLOW}", loaded[CHECKS_WORKFLOW]
        )

    for audit in SCHEDULED_AUDITS:
        label = f".github/workflows/{audit['workflow']}"
        if audit["workflow"] not in present:
            check_scheduled_audit(label, None, audit)
        elif audit["workflow"] in loaded:
            check_scheduled_audit(label, loaded[audit["workflow"]], audit)
            check_audit_wording(label, loaded[audit["workflow"]], audit)

    if MAIN_HEALTH_WORKFLOW in loaded:
        check_dispatcher_issue(
            f".github/workflows/{MAIN_HEALTH_WORKFLOW}", loaded[MAIN_HEALTH_WORKFLOW]
        )

    if REVIEW_WORKFLOW not in present:
        check_pin_review(f".github/workflows/{REVIEW_WORKFLOW}", None)
    elif REVIEW_WORKFLOW in loaded:
        check_pin_review(f".github/workflows/{REVIEW_WORKFLOW}", loaded[REVIEW_WORKFLOW])

    if ALERT_WORKFLOW not in present:
        check_alert_register(f".github/workflows/{ALERT_WORKFLOW}", None)
    elif ALERT_WORKFLOW in loaded:
        check_alert_register(
            f".github/workflows/{ALERT_WORKFLOW}", loaded[ALERT_WORKFLOW]
        )

    if DISPATCH_WORKFLOW not in present:
        fail(f".github/workflows/{DISPATCH_WORKFLOW} is missing")
    else:
        check_dispatch_stale(
            f".github/workflows/{DISPATCH_WORKFLOW}",
            loaded.get(DISPATCH_WORKFLOW),
            loaded,
        )

    check_every_closer_is_guarded(loaded)
    check_base_ref(loaded)
    check_suite_runner(loaded)
    if CI_WORKFLOW in loaded:
        check_strict_locale(f".github/workflows/{CI_WORKFLOW}", loaded[CI_WORKFLOW])
    check_skipped_are_run(loaded)
    check_every_tool_is_run()
    check_text_encoding()

    if problems:
        for message in problems:
            print(f"FAIL: {message}", file=sys.stderr)
        return (
            f"{len(problems)} problem(s) in the workflows' triggers, timeouts, step "
            "guards in a job that waits under `always()`, pins, an "
            "action the allow-list refuses, continuations, piped statuses, concurrency, "
            "Copilot setup steps, a key GitHub does not read at its level, one a mapping "
            "writes twice, scheduled "
            "macOS checks, macOS calls in a gate, the release's dispatch of the "
            "verifier, the report a failed verification files, the alert register's "
            "pull-request comparison, a step that reads the base branch where there is "
            "none, the shared checks "
            "workflow, the scheduled audits, a closer outside them and the verifier, the "
            "dispatcher issue step, the daily run "
            "that judges a quiet tip of main, the weekly CodeQL cron the watch ages, "
            "the suite "
            "runner, a skip no named workflow backs or a tool nothing runs"
        )

    print(f"ok {len(PR_WORKFLOWS)} pull-request workflows: trigger not filtered by branch")
    print(f"ok {len(loaded)} workflows: every job sets a timeout and every use is pinned")
    print(
        f"ok {len(loaded)} workflows: every action comes from an owner the Actions "
        "allow-list permits"
    )
    print(
        f"ok {run_block_count} run: block(s): no whitespace after a line-continuation "
        "character"
    )
    print(
        f"ok {len(loaded)} workflows: every key at the top level, in a job, in a step, "
        "under an `on` event and under `strategy` is one GitHub reads, and no mapping "
        "writes one twice"
    )
    return 0


if __name__ == "__main__":
    result = main()
    if isinstance(result, str):
        print(result, file=sys.stderr)
        sys.exit(1)
    sys.exit(result)
