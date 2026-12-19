#!/usr/bin/env python3
"""Fail when a workflow could silently skip a pull request, run unbounded, run
unpinned code, drop half of a command without saying so, discard a command's failure,
cancel a run that is waiting for a runner, or hold a step no job reads.

All 33 checks are about failures GitHub reports as nothing at all.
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
from the tree. `Tools/check-audit-runs.py` ages the workflow's newest successful run
against eight days, whatever event created it: the weekly scan is the only run that re-reads
unchanged code against CodeQL's current queries, a dispatch of it is a repair, and a red one
opens no issue. That watch
reads the cron, the bound and the start point from the file, so a removed `schedule` no
longer goes unsaid — but it says so on the next `ci.yml` run, and every other cron it
judges is found in the tree, so the schedule is held here, where the edit lands: a
`codeql.yml` with no `schedule`, or one due less often than weekly, fails the pull request.
Slower than weekly would be due less often than the eight-day bound, so every slot the
scheduler skipped would report the scan as stopped while it was keeping to its own
schedule.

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
body, which is what every audit here does and what its entry's `refresh` names, and an
audit whose entry sets `body_compare` must read the findings its body quotes, the open
body's newest failure marker and its run id, and rewrite the body when the findings differ
or the marker is old or missing unless a newer marker is there, with that rewrite inside
the branch the comparison opens rather than beside it — and a step
guarded by `if: success()` must close it
again, or the issue outlives the fault it describes. Both steps find the issue by one
title, kept in a job-level `AUDIT_ISSUE` each step must read: a copy in a step is a second
place to edit, and one character apart leaves the closer looking for an issue nobody filed.
The lookup takes the author as well — the Actions bot, `github-actions[bot]` or
`app/github-actions` — because a participant can file an issue with the audit's title, and
a title alone would hand that issue the report, or close it as the audit's own; a substring
test accepts a login that merely holds the name, which is a login a participant can
register.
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
that files nothing.  Each claim the issue opens with also names how the run was started —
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
# A `concurrency` mapping reads `group`, `cancel-in-progress` and GitHub's optional
# `queue` pending-slot mode. A key outside these is dropped, as at every other level.
CONCURRENCY_KEYS = ("cancel-in-progress", "group", "queue")

RELEASE_WORKFLOW = "release.yml"
VERIFY_WORKFLOW = "verify-release.yml"
DISPATCH_COMMAND = "gh workflow run " + VERIFY_WORKFLOW
PUBLISH_COMMAND = "gh release create"
DEFAULT_BRANCH = "github.event.repository.default_branch"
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
# The audit that reads back what that dispatch started. `gh workflow run` only asks for a
# run: it cannot report whether one was created, and a refused dispatch, a verifier that
# concluded red, or a release published by hand with no dispatch at all leaves a live
# release whose bytes nobody checked. Nothing else in the repository reads a tag's runs, so
# without this audit the only trace is a red row in the Actions tab on a tag nobody opens
# again.
VERIFY_AUDIT_WORKFLOW = "verify-release-audit.yml"
VERIFY_AUDIT_SCRIPT = "Tools/check-verify-release.py"
# The verification jobs' names as the jobs API reports them. The release audit reads these
# two jobs' conclusions instead of the workflow's conclusion, so a renamed job would make
# verified bytes look unverified. The workflow rule and the audit's self-test pin both.
VERIFY_RELEASE_JOBS = {
    "verify": "Verify published assets",
    "verify-windows": "Verify published assets (Windows)",
}
# The run name that binds a verification run to the exact release tag. The API returns it
# as `display_title`, which the release audit compares with the tag before counting the run.
VERIFY_RELEASE_RUN_NAME = (
    "Verify release ${{ github.event.release.tag_name || inputs.tag }}"
)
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
# The weekly scan, whose cron `Tools/check-audit-runs.py` ages against eight days. That
# watch reads the cron, the bound and the start point from the file, so a removal fails its
# judged run a `ci.yml` run later; this file is where it fails on the pull request.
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
# The scheduled audits whose failure reporter replaces the issue body in place. Their
# audit job serializes with cancel-in-progress: false, so two runs cannot both read the
# same body and let the older edit replace newer findings. GitHub has no conditional issue
# edit and keeps only one pending job per group unless `queue: max` is set, so every audit
# keeps one shared group for the whole job, covering real and drill titles, and retains
# pending runs with `queue: max` instead of letting a newer run replace them.
ISSUE_BODY_JOB_GROUPS = {
    AUDIT_WORKFLOW: "pin-audit-issue",
    RULESET_AUDIT_WORKFLOW: "ruleset-audit-issue",
    MAIN_HEALTH_WORKFLOW: "main-health-audit-issue",
    VERIFY_AUDIT_WORKFLOW: "verify-release-audit-issue",
}
ISSUE_BODY_QUEUE_AUDITS = (
    AUDIT_WORKFLOW,
    RULESET_AUDIT_WORKFLOW,
    MAIN_HEALTH_WORKFLOW,
    VERIFY_AUDIT_WORKFLOW,
)


def issue_body_group(audit):
    """The job concurrency group for an audit that replaces its issue body in place."""
    return ISSUE_BODY_JOB_GROUPS.get(audit["workflow"])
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
# Every step that closes an issue therefore reads the newest run the issue's body and
# comments name, and closes only when that run is not newer than its own — main-health's
# four closing steps as well as each audit's pass closer. `unread` is what goes wrong
# without the read, `unpaged` when the comments read is not paged, `unauthored` when it
# reads other accounts or more than one comment line, `uncompared` without an id to compare
# against, and `unguarded` without the comparison itself.
NEWEST_RUN = {
    "unread": (
        "does not read the newest run the issue's body and comments name, so it cannot "
        "tell a fault it repaired from one a newer run reported"
    ),
    "uncompared": (
        "compares the newest report with no id of its own, so the guard reads an empty "
        "value and every numeric test against it fails"
    ),
    "unattempted": (
        "compares the newest report without this run's attempt, so a rerun of the same "
        "run id cannot be ordered against it"
    ),
    "unkeyed": (
        "does not define is_newer to compare observation time, run id and attempt, so "
        "a rerun of an older run id cannot be ordered against a later observation"
    ),
    "unguarded": (
        "closes the issue without comparing that run with this one, so a run that "
        "finished after a newer revision reported takes that report away"
    ),
    "uncalled": (
        "closes the issue without calling the read of the newest run after the lookup "
        "that set `$number`, so `$reported` holds a value this run never read and the "
        "guard closes the issue it was meant to keep open"
    ),
    "unbounded": (
        "reads the newest run id without leaving out a value Bash cannot compare, so a "
        "comment naming a number past its integer range makes the guard's test fail and "
        "the guard closes the issue a newer run wrote on"
    ),
    "unreopened": (
        "closes an issue without reading the newest run again after the close and "
        "reopening it, so a report written between that read and the close stays closed "
        "with the issue"
    ),
    "unretried": (
        "does not retry the read after closing and reopen the issue when the read still "
        "fails, so a newer report can stay on a closed issue"
    ),
    "failedread": (
        "reads the issue after closing through a helper that does not return failure "
        "when the read fails, so the retry never runs and a newer report can stay on a "
        "closed issue"
    ),
    "unreported": (
        "does not record a failed post-close reread and exit nonzero after every "
        "independent cleanup, so the reopen is reported as success or skips the cleanup "
        "after it"
    ),
    "unmarked": (
        "reads every run URL on the issue without keeping only the failure-report "
        "marker, so a newer passing run's close comment counts as a newer report and "
        "reopens the issue"
    ),
    "unresolved": (
        "reads failure reports without also reading successful resolutions, so a "
        "newer passing run cannot supersede an older reported failure"
    ),
    "participants": (
        "reads comments from every participant, including accounts other than the app's "
        "logins, so a participant comment can keep or reopen an issue as if an audit wrote it"
    ),
    "unauthored": (
        "reads comments from accounts other than `github-actions[bot]`, or reads them more "
        "than once, so a participant can steer the close with a comment of their own"
    ),
    "unpaged": (
        "reads the issue's comments with a call that does not page them, so a report "
        "past the first hundred comments is missed and the close takes that report away"
    ),
}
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
        # The step replaces an open body when the findings it quotes differ from the open
        # body's own or its failure marker is missing or old, unless the open body carries
        # a newer marker. A repeated set still records its run and migrates a legacy body.
        "body_compare": True,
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
        "body_compare": True,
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
        "body_compare": True,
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
# `gh issue list --json author` gives the Actions bot as `app/github-actions` while REST
# uses `github-actions[bot]`; the lookup accepts both, and a participant can file an issue
# with the audit's own title, so a title alone would hand that issue the report — or close
# it as the audit's. The author is part of the pinned line, so a step that reads the title
# alone does not carry the lookup the rule judged.
ISSUE_AUTHOR = (
    '(.author.login == \\"github-actions[bot]\\" '
    'or .author.login == \\"app/github-actions\\")'
)
ISSUE_LOOKUP_ASSIGN = "number=$(gh issue list"
ISSUE_LIST_ARGS = "--state open --limit 1000 --json number,title,author"


def issue_title_literal(title, json_title):
    """Shell expansion for the title in a jq expression."""
    return "$" + json_title if json_title else '\\"$' + title + '\\"'


def issue_lookup(title, *, json_title=None):
    """The pinned lookup for a step whose search reads the `title` variable."""

    literal = issue_title_literal(title, json_title)
    return (
        f"{ISSUE_LOOKUP_ASSIGN} {ISSUE_LIST_ARGS} "
        '--jq ".[] | select(.title == ' + literal + ' and ' + ISSUE_AUTHOR
        + ') | .number" | sort -n | head -1)'
    )


ISSUE_LOOKUP = issue_lookup(AUDIT_TITLE)
# Key-drift's passing closure records its resolution on the matching closed issue when the
# open lookup finds none, so a delayed failure cannot reopen using an older resolution.
ISSUE_CLOSED_LOOKUP = issue_lookup(AUDIT_TITLE).replace(
    "--state open", "--state closed", 1
)
# The release verifier's title includes input from the dispatch or release event.
RELEASE_TITLE_JSON = """title_json=$(jq -cn --arg title "$AUDIT_ISSUE" '$title')"""
# The release issue steps enumerate every issue in each state through the REST API with
# `gh api --paginate`, not `gh issue list --limit 1000`: a repository with more than 1,000
# open or closed issues can push a matching tag issue outside that window, and the
# reconciliation then misses a newer failure on a closed predecessor and closes its open
# successor. The REST endpoint returns pull requests too, so the jq filter drops them; the
# author filter names the same two app logins as the other audits.
ISSUE_API_AUTHOR = (
    '(.user.login == \\"github-actions[bot]\\" '
    'or .user.login == \\"app/github-actions\\")'
)


def release_issue_command(state, variable):
    """One paginated REST read of every app-authored issue in `state`."""
    return (
        f'{variable}=$(gh api --paginate '
        f'"repos/$GH_REPO/issues?state={state}&per_page=100" '
        '--jq ".[] | select(.title == $title_json and .pull_request == null and '
        + ISSUE_API_AUTHOR + ') | .number"'
    )


RELEASE_ISSUE_LOOKUP = release_issue_command("open", "number") + " | sed -n '1p')"
RELEASE_CLOSED_ISSUE_LOOKUP = release_issue_command("closed", "number") + " | sed -n '1p')"
RELEASE_OPEN_NUMBERS = release_issue_command("open", "open_numbers") + ")"
RELEASE_CLOSED_NUMBERS = release_issue_command("closed", "closed_numbers") + ")"
RELEASE_RUN_ATTEMPT = "${{ github.run_attempt }}"
RELEASE_OBSERVED_AT = "observed_at=$(date -u +%s)"
RELEASE_FALLBACK_LINES = (
    'if [ -z "$observed_at" ]; then',
    "observed_at=$(date -u +%s)",
    "fi",
    'if [ -z "$started_at" ]; then',
    "started_at=$observed_at",
    "fi",
)
RELEASE_FAILURE_MARKER_ARGS = (
    '"$run_url" "${{ github.run_attempt }}" "$started_at" "$observed_at"'
)
RELEASE_RESOLUTION_MARKER_ARGS = (
    '"$RELEASE_TAG" "$run_url" "$run_url" "${{ github.run_attempt }}" '
    '"$started_at" "$observed_at"'
)
RELEASE_VERIFY_STARTED_OUTPUT = "${{ steps.download.outputs.started }}"
RELEASE_VERIFY_OBSERVED_OUTPUT = "${{ steps.download.outputs.at }}"
RELEASE_VERIFY_STARTED_AT = "${{ needs.verify.outputs.started_at }}"
RELEASE_WINDOWS_STARTED_AT = "${{ needs.verify-windows.outputs.started_at }}"
RELEASE_VERIFY_OBSERVED_AT = "${{ needs.verify.outputs.observed_at }}"
RELEASE_WINDOWS_OBSERVED_AT = "${{ needs.verify-windows.outputs.observed_at }}"
RELEASE_DOWNLOAD_OBSERVED_LINES = (
    "status=0",
    'echo "started=$(date -u +%s)" >> "$GITHUB_OUTPUT"',
    'gh release download "$RELEASE_TAG" \\',
    "--pattern mcp-installer-pack.tar.gz \\",
    "--pattern SHA256SUMS \\",
    '--dir "dist/v${VERSION}" || status=$?',
    'echo "at=$(date -u +%s)" >> "$GITHUB_OUTPUT"',
    'if [ "$status" -ne 0 ]; then',
    'exit "$status"',
    "fi",
)
RELEASE_DOWNLOAD_STEP_LINES = (
    'mkdir -p "dist/v${VERSION}"',
    *RELEASE_DOWNLOAD_OBSERVED_LINES,
    'ls -l "dist/v${VERSION}"',
)
RELEASE_FAILURE_OBSERVED_LINES = (
    "started_at=''",
    "observed_at=''",
    "unobserved=''",
    'if [ "${{ needs.verify.result }}" != \'success\' ]; then',
    'if [ -n "${VERIFY_STARTED_AT:-}" ]; then',
    'if [ -z "$started_at" ] || [ "$VERIFY_STARTED_AT" -lt "$started_at" ]; then',
    "started_at=$VERIFY_STARTED_AT",
    "fi",
    "fi",
    'if [ -n "${VERIFY_OBSERVED_AT:-}" ]; then',
    "observed_at=$VERIFY_OBSERVED_AT",
    "else",
    "unobserved='true'",
    "fi",
    "fi",
    'if [ "${{ needs.verify-windows.result }}" != \'success\' ]; then',
    'if [ -n "${WINDOWS_STARTED_AT:-}" ]; then',
    'if [ -z "$started_at" ] || [ "$WINDOWS_STARTED_AT" -lt "$started_at" ]; then',
    "started_at=$WINDOWS_STARTED_AT",
    "fi",
    "fi",
    'if [ -n "${WINDOWS_OBSERVED_AT:-}" ]; then',
    'if [ -z "$observed_at" ] || [ "$WINDOWS_OBSERVED_AT" -gt "$observed_at" ]; then',
    "observed_at=$WINDOWS_OBSERVED_AT",
    "fi",
    "else",
    "unobserved='true'",
    "fi",
    "fi",
    'if [ -n "$unobserved" ]; then',
    "observed_at=''",
    "fi",
)
RELEASE_RESOLUTION_OBSERVED_LINES = (
    "started_at=''",
    "observed_at=''",
    'for stamp in "${VERIFY_STARTED_AT:-}" "${WINDOWS_STARTED_AT:-}"; do',
    '[ -n "$stamp" ] || continue',
    'if [ -z "$started_at" ] || [ "$stamp" -lt "$started_at" ]; then',
    "started_at=$stamp",
    "fi",
    "done",
    'for stamp in "${VERIFY_OBSERVED_AT:-}" "${WINDOWS_OBSERVED_AT:-}"; do',
    '[ -n "$stamp" ] || continue',
    'if [ -z "$observed_at" ] || [ "$stamp" -gt "$observed_at" ]; then',
    "observed_at=$stamp",
    "fi",
    "done",
)
RELEASE_REPORT_MARKER_FORMAT = "<!-- failure-report: %s attempt=%s from=%s at=%s -->"
RELEASE_FAILURE_MARKER_LINE = (
    f"printf '{RELEASE_REPORT_MARKER_FORMAT}\\n' " + RELEASE_FAILURE_MARKER_ARGS
)
RELEASE_DRILL_MARKER_FORMAT = (
    "<!-- failure-report-drill: %s attempt=%s from=%s at=%s -->"
)
RELEASE_DRILL_MARKER_LINE = (
    f"printf '{RELEASE_DRILL_MARKER_FORMAT}\\n' " + RELEASE_FAILURE_MARKER_ARGS
)
RELEASE_RESOLUTION_MARKER_FORMAT = "<!-- resolution: %s attempt=%s from=%s at=%s -->"
RELEASE_RESOLUTION_PRINTF_FORMAT = (
    "Verifying %s passed again as of run %s, so both jobs applied the release "
    "contract to the bytes GitHub serves.\\n\\n" + RELEASE_RESOLUTION_MARKER_FORMAT
)
RELEASE_RESOLUTION_MARKER_LINE = (
    'gh issue comment "$number" --body "$(printf '
    + "'"
    + RELEASE_RESOLUTION_PRINTF_FORMAT
    + "' "
    + RELEASE_RESOLUTION_MARKER_ARGS
    + ')"'
)
RELEASE_KEY_LINES = (
    "release_key() {",
    "grep -o 'actions/runs/[0-9]*\\( attempt=[0-9]*\\)\\?\\( from=[0-9]*\\)\\?\\( at=[0-9]*\\)\\?' | awk '{",
    'run=$1; sub("actions/runs/", "", run)',
    "att=1; frm=0; at=0",
    "for (i = 2; i <= NF; i++) {",
    'if ($i ~ /^attempt=/) { att=substr($i, 9) }',
    'else if ($i ~ /^from=/) { frm=substr($i, 6) }',
    'else if ($i ~ /^at=/) { at=substr($i, 4) }',
    "}",
    'if (att == "") att=1',
    'if (at == "") at=0',
    'if (frm == "" || frm == "0") { if (at != "0") frm=at }',
    'if (frm == "") frm=0',
    'if (length(at) <= 18 && (at == "0" || at ~ /^[1-9][0-9]*$/) && length(frm) <= 18 && (frm == "0" || frm ~ /^[1-9][0-9]*$/) && length(run) <= 18 && run ~ /^[1-9][0-9]*$/ && length(att) <= 9 && att ~ /^[1-9][0-9]*$/) printf "%018s %018s %09s %018s %s %s %s %s\\n", at, run, att, frm, run, att, frm, at',
    "}' | sort | tail -1 || true",
    "}",
)
RELEASE_RESOLUTION_KEY_LINES = (
    "resolution_key() {",
    "grep -o 'actions/runs/[0-9]*\\( attempt=[0-9]*\\)\\?\\( from=[0-9]*\\)\\?\\( at=[0-9]*\\)\\?' | awk '{",
    'run=$1; sub("actions/runs/", "", run)',
    "att=1; frm=0; at=0",
    "for (i = 2; i <= NF; i++) {",
    'if ($i ~ /^attempt=/) { att=substr($i, 9) }',
    'else if ($i ~ /^from=/) { frm=substr($i, 6) }',
    'else if ($i ~ /^at=/) { at=substr($i, 4) }',
    "}",
    'if (att == "") att=1',
    'if (at == "") at=0',
    'if (frm == "" || frm == "0") { if (at != "0") frm=at }',
    'if (frm == "") frm=0',
    'if (length(at) <= 18 && (at == "0" || at ~ /^[1-9][0-9]*$/) && length(frm) <= 18 && (frm == "0" || frm ~ /^[1-9][0-9]*$/) && length(run) <= 18 && run ~ /^[1-9][0-9]*$/ && length(att) <= 9 && att ~ /^[1-9][0-9]*$/) printf "%018s %018s %09s %018s %s %s %s %s\\n", frm, run, att, at, run, att, frm, at',
    "}' | sort | tail -1 || true",
    "}",
)
RELEASE_IS_NEWER_LINES = (
    "is_newer() {",
    '[ -n "$2" ] && { [ -z "$5" ] || [ "$1" -gt "$4" ] || { [ "$1" -eq "$4" ] && { [ "$2" -gt "$5" ] || { [ "$2" -eq "$5" ] && [ "$3" -gt "$6" ]; }; }; }; }',
    "}",
)
RELEASE_RESOLVES_LATER_LINES = (
    "resolves_later() {",
    'if [ "$2" = 0 ] && [ "$5" = 0 ]; then',
    '[ "$3" -gt "$6" ] || { [ "$3" -eq "$6" ] && [ "$4" -gt "$7" ]; }',
    "else",
    '[ "$1" -gt "$5" ]',
    "fi",
    "}",
)
RELEASE_BEST_LINES = (
    "best_reported_at=0",
    "best_reported=''",
    "best_reported_attempt=1",
    "best_resolved_at=0",
    "best_resolved_from=0",
    "best_resolved=''",
    "best_resolved_attempt=1",
)
RELEASE_REPORTED_UPDATE_LINES = (
    "best_reported_at=$reported_at",
    "best_reported=$reported",
    "best_reported_attempt=$reported_attempt",
    "reported_issue=$number",
    "reported_state=$state",
)
RELEASE_RESOLVED_UPDATE_LINES = (
    "best_resolved_from=$resolved_from",
    "best_resolved_at=$resolved_at",
    "best_resolved=$resolved",
    "best_resolved_attempt=$resolved_attempt",
)
RELEASE_REPORT_FIELDS_LINES = (
    "reported=$(printf '%s\\n' \"$reported_key\" | awk '{print $5}')",
    "reported_attempt=$(printf '%s\\n' \"$reported_key\" | awk '{print $6}')",
    "reported_at=$(printf '%s\\n' \"$reported_key\" | awk '{print $8}')",
    'if [ -z "$reported" ]; then reported_attempt=1; reported_at=0; fi',
)
RELEASE_RESOLUTION_FIELDS_LINES = (
    "resolved=$(printf '%s\\n' \"$resolved_key\" | awk '{print $5}')",
    "resolved_attempt=$(printf '%s\\n' \"$resolved_key\" | awk '{print $6}')",
    "resolved_from=$(printf '%s\\n' \"$resolved_key\" | awk '{print $7}')",
    "resolved_at=$(printf '%s\\n' \"$resolved_key\" | awk '{print $8}')",
    'if [ -z "$resolved" ]; then resolved_attempt=1; resolved_from=0; resolved_at=0; fi',
)
RELEASE_REPORT_READ = (
    "reports=$(printf '%s\\n%s\\n' \"$body\" \"$comments\" | awk "
    "'(NR == 1 && /^(The .*audit|Verifying )/ && !/ was drilled on run/) || "
    "/^<!-- failure-report: [^>]*-->$/ || "
    "/^(Verifying .* failed on run|The key audit failed on run|"
    "The .* key audit failed on run)/ { print }')"
)
RELEASE_RESOLUTION_READ = (
    "resolutions=$(printf '%s\\n%s\\n' \"$body\" \"$comments\" | "
    "grep -o '^<!-- resolution: [^>]*-->$' || true)"
)
RELEASE_REPORT_KEY = 'reported_key=$(printf \'%s\\n\' "$reports" | release_key)'
RELEASE_RESOLUTION_KEY = 'resolved_key=$(printf \'%s\\n\' "$resolutions" | resolution_key)'
RELEASE_RESOLVED_NEWER_GUARD = (
    'if [ -n "$best_resolved" ] && { [ -z "$best_reported" ] || '
    'resolves_later "$best_resolved_from" "$best_resolved_at" "$best_resolved" '
    '"$best_resolved_attempt" "$best_reported_at" "$best_reported" '
    '"$best_reported_attempt"; }; then'
)
RELEASE_REPORTED_NEWER_GUARD = (
    'elif [ -n "$best_reported" ] && { [ -z "$best_resolved" ] || '
    '! resolves_later "$best_resolved_from" "$best_resolved_at" "$best_resolved" '
    '"$best_resolved_attempt" "$best_reported_at" "$best_reported" '
    '"$best_reported_attempt"; }; then'
)
RECONCILE_GROUP = "verify-release-reconcile-${{ needs.report.outputs.tag_key }}"
TAG_KEY_OUTPUT = "${{ steps.tag_key.outputs.tag_key }}"
TAG_KEY_LINES = (
    "tag_key=$(printf '%s' \"$RELEASE_TAG\" | sha256sum | cut -d' ' -f1)",
    'echo "tag_key=$tag_key" >> "$GITHUB_OUTPUT"',
)
# A pass closes the issue only when no newer run has written on it. An older run can finish
# after a newer revision has already reported a failure, and closing there would take that
# report away: every body and comment the audits write names the run that wrote it, and a
# run id only grows, so the newest id the issue names says whether anything was written
# since this run started. The read and the guard it feeds are pinned whole, because a
# closer that dropped either would close a report it never read.
# The awk program that keeps only the ids the guard can compare. Bash's `-gt` compares
# 64-bit integers and errors on a value past them, and a test that errors is false, so the
# guard takes its close branch: one comment naming a 20-digit number would take away the
# report of a newer failure. A run id is a 10- or 11-digit number, so the read keeps plain
# decimal values of no more than 18 digits — under the largest 64-bit integer — and drops
# a leading zero, which a shell can read as an invalid octal number.
ISSUE_REPORTED_RANGE = "length(run) <= 18 && run !~ /^0/"
ISSUE_FIELD_RANGE = "length(part) <= 18 && part !~ /^0/"
# Every failure and resolution marker names its run URL, attempt and observation time.
# This awk turns each matching line into `at run attempt`, defaulting an older marker that
# holds only a URL to at=0 and attempt=1, and validates each numeric field the way the read
# validates run ids: 18 digits at most, no leading zero, so Bash can compare it. The caller
# sorts the triples numerically and keeps the last, so the newest marker wins by observation
# time, then run id, then attempt.
ISSUE_TUPLE_AWK = (
    "awk '{"
    "if (match($0, /actions\\/runs\\/[0-9]+/)) {"
    "run=substr($0, RSTART+13, RLENGTH-13);"
    "if (" + ISSUE_REPORTED_RANGE + ") {"
    "attempt=1; at=0;"
    "if (match($0, / attempt=[0-9]+/)) { part=substr($0, RSTART+9, RLENGTH-9); "
    "if (" + ISSUE_FIELD_RANGE + ") attempt=part }"
    "if (match($0, / at=[0-9]+/)) { part=substr($0, RSTART+4, RLENGTH-4); "
    "if (part == \"0\" || (" + ISSUE_FIELD_RANGE + ")) at=part }"
    "print at, run, attempt"
    "}"
    "}"
    "}'"
)
# A close comment from a passing run names that run's URL too, as a failure report does.
# Only a failure report may keep or reopen the issue, so every failure report carries this
# marker around the run URL it names, and the read keeps only the URL inside it. The marker
# is a line of its own, anchored so indented diagnostic text cannot look like one.
ISSUE_REPORT_MARKER = "^<!-- failure-report: [^>]*-->$"
# A passing run records its resolution in its close comment, separately from failure
# markers: a newer resolution supersedes an older failure, and an ordinary passing comment
# carries no marker and changes nothing.
ISSUE_RESOLUTION_MARKER = "^<!-- resolution: [^>]*-->$"
# Reports written before markers existed are read from the first line of an issue body and
# from the opening lines of the key-drift and verify-release failure comments.
ISSUE_LEGACY_BODY = "^(The .*audit|Verifying )"
ISSUE_APP_COMMENT_FILTER = 'select(.user.login == "github-actions[bot]") | .body'

# Reconcile rereads every open issue immediately before closing it: reporters append
# comments outside the per-tag queue, so a failure recorded after the initial scan must
# keep its issue open rather than land on a thread this run closes.
RELEASE_CLOSE_RECHECK_LINES = (
    "blocked=''",
    "while IFS= read -r open_number; do",
    'body=$(gh issue view "$open_number" --json body --jq \'.body\') || exit 1',
    'comments=$(gh api --paginate "repos/${{ github.repository }}/issues/$open_number/comments" '
    "--jq '.[] | " + ISSUE_APP_COMMENT_FILTER + "') || exit 1",
    RELEASE_REPORT_READ,
    'late_key=$(printf \'%s\\n\' "$reports" | release_key)',
    "late_reported=$(printf '%s\\n' \"$late_key\" | awk '{print $5}')",
    "late_attempt=$(printf '%s\\n' \"$late_key\" | awk '{print $6}')",
    "late_at=$(printf '%s\\n' \"$late_key\" | awk '{print $8}')",
    'if [ -z "$late_reported" ]; then late_attempt=1; late_at=0; fi',
    'if [ -n "$late_reported" ] && ! resolves_later "$best_resolved_from" '
    '"$best_resolved_at" "$best_resolved" "$best_resolved_attempt" '
    '"$late_at" "$late_reported" "$late_attempt"; then',
    "blocked=$open_number",
    "break",
    "fi",
    'done <<< "$open_numbers"',
    'if [ -n "$blocked" ]; then',
)
# The close loop must close each issue in `open_numbers`, not only the primary one:
# replacing the loop with `gh issue close "$number"` leaves another open report open.
RELEASE_CLOSE_EACH_LINES = (
    "while IFS= read -r open_number; do",
    'gh issue close "$open_number"',
    'done <<< "$open_numbers"',
)
ISSUE_LEGACY_REPORT = (
    "^(Verifying .* (failed|was drilled) on run|"
    "The key audit (failed|was drilled) on run|"
    "The .* key audit (failed|was drilled) on run)"
)
# The start of the read, whatever body it reads. The forms below pin the whole line; this
# marker is what tells a read that lacks the range from a step with no read at all, so the
# rule names the right one.
ISSUE_LAST_RUN_READ = "reported_key=$(printf '%s"
ISSUE_LAST_RESOLUTION_READ = "resolved_key=$(printf '%s"
ISSUE_LAST_RUN_SPLIT = "; resolved_key="
ISSUE_KEY_PARSE = (
    "reported_at=${reported_key%% *}; reported=${reported_key#* }; "
    "reported_attempt=${reported##* }; reported=${reported% *}; "
    "resolved_at=${resolved_key%% *}; resolved=${resolved_key#* }; "
    "resolved_attempt=${resolved##* }; resolved=${resolved% *}"
)


def issue_report_key(body, comments):
    source = f"printf '%s\\n%s\\n' \"${body}\" \"${comments}\""
    selection = (
        f"awk '(NR == 1 && /{ISSUE_LEGACY_BODY}/) || /{ISSUE_REPORT_MARKER}/ || "
        f"/{ISSUE_LEGACY_REPORT}/'"
    )
    return (
        f"reported_key=$({source} | {selection} | {ISSUE_TUPLE_AWK} | "
        "sort -n -k1,1 -k2,2 -k3,3 | tail -1 || true)"
    )


def issue_resolution_key(body, comments):
    source = f"printf '%s\\n%s\\n' \"${body}\" \"${comments}\""
    return (
        f"resolved_key=$({source} | awk '/{ISSUE_RESOLUTION_MARKER}/' | "
        f"{ISSUE_TUPLE_AWK} | sort -n -k1,1 -k2,2 -k3,3 | tail -1 || true)"
    )


def issue_last_run(body, comments):
    reports = issue_report_key(body, comments)
    resolutions = issue_resolution_key(body, comments)
    return reports + "; " + resolutions + "; " + ISSUE_KEY_PARSE


ISSUE_LAST_RUN = issue_last_run("body", "comments")
# The steps that compose a body to file read the existing issue into separate variables.
ISSUE_LAST_RUN_KEPT = issue_last_run("issue_body", "issue_comments")
ISSUE_LAST_RUN_FORMS = (ISSUE_LAST_RUN, ISSUE_LAST_RUN_KEPT)


def issue_comments(name):
    """The pinned paged comment read, selecting only the exact app login."""
    return (
        f"{name}=$(gh api --paginate "
        '"repos/${{ github.repository }}/issues/$1/comments" '
        "--jq '.[] | " + ISSUE_APP_COMMENT_FILTER + "') || return 1"
    )


ISSUE_COMMENTS = issue_comments("comments")
ISSUE_COMMENTS_KEPT = issue_comments("issue_comments")
# The same paged reads without the author filter, so a closer that pages but lets another
# account steer the close fails the author rule rather than the paging one.
ISSUE_COMMENTS_UNFILTERED = (
    "comments=$(gh api --paginate "
    '"repos/${{ github.repository }}/issues/$1/comments" --jq \'.[].body\')'
)
ISSUE_COMMENTS_UNFILTERED_KEPT = (
    "issue_comments=$(gh api --paginate "
    '"repos/${{ github.repository }}/issues/$1/comments" --jq \'.[].body\')'
)
ISSUE_BODY_READ = 'body=$(gh issue view "$1" --json body --jq \'.body\')'
ISSUE_READ_RUNS = 'read_runs "$number"'
NEWEST_RUN_READS = (
    (
        ISSUE_LAST_RUN,
        ISSUE_BODY_READ,
        (ISSUE_COMMENTS, ISSUE_COMMENTS_UNFILTERED),
        ISSUE_COMMENTS,
    ),
    (
        ISSUE_LAST_RUN_KEPT,
        "issue_" + ISSUE_BODY_READ,
        (ISSUE_COMMENTS_KEPT, ISSUE_COMMENTS_UNFILTERED_KEPT),
        ISSUE_COMMENTS_KEPT,
    ),
)
# The id that guard compares against, kept in a shell variable: compared as the expression
# itself, the value is what shellcheck reads as an invalid number, and an unquoted expansion
# there is the one place the step could compare the wrong thing.
ISSUE_RUN_ID = "run_id=${{ github.run_id }}"
ISSUE_RUN_ATTEMPT = "run_attempt=${{ github.run_attempt }}"
# The time this run observed what it judged, set before the audit step and carried with
# every failure marker, so a fresh observation from a rerun of an older run id can update
# the issue while a delayed older observation still cannot replace a newer one.
ISSUE_OBSERVED_AT = "observed_at=${OBSERVED_AT:-$(date +%s)}"
# Compare two markers by observation time when both carry one, and by run id and attempt
# otherwise. Older markers without a time or attempt stay ordered by run id and count as
# attempt 1. The shared helper keeps reruns of an older run id from being judged by that
# id alone after a later observation, while a same-second tie still orders by id and
# attempt.
ISSUE_NEWER_FUNCTION = (
    "is_newer() {",
    'local a_at="${1:-0}" a_run="${2:-0}" a_attempt="${3:-1}" b_at="${4:-0}" b_run="${5:-0}" b_attempt="${6:-1}"',
    'if [ "$a_at" -gt 0 ] && [ "$b_at" -gt 0 ]; then',
    '[ "$a_at" -gt "$b_at" ] || { [ "$a_at" -eq "$b_at" ] && { [ "$a_run" -gt "$b_run" ] || { [ "$a_run" -eq "$b_run" ] && [ "$a_attempt" -gt "$b_attempt" ]; }; }; }',
    "else",
    '[ "$a_run" -gt "$b_run" ] || { [ "$a_run" -eq "$b_run" ] && [ "$a_attempt" -gt "$b_attempt" ]; }',
    "fi",
    "}",
)
ISSUE_NEWER_REPORT_TEST = (
    'is_newer "${reported_at:-0}" "$reported" "${reported_attempt:-1}" '
    '"${observed_at:-0}" "$run_id" "${run_attempt:-1}" && '
    '{ [ -z "$resolved" ] || is_newer "${reported_at:-0}" "$reported" "${reported_attempt:-1}" '
    '"${resolved_at:-0}" "$resolved" "${resolved_attempt:-1}"; }'
)
ISSUE_RESOLVED_NEWER = (
    'if [ -n "$resolved" ] && is_newer "${resolved_at:-0}" "$resolved" "${resolved_attempt:-1}" '
    '"${observed_at:-0}" "$run_id" "${run_attempt:-1}" && '
    '{ [ -z "$reported" ] || ! is_newer "${reported_at:-0}" "$reported" "${reported_attempt:-1}" '
    '"${resolved_at:-0}" "$resolved" "${resolved_attempt:-1}"; }; then'
)
ISSUE_RUN_MARKER = (
    'run_marker="<!-- failure-report: $run_url attempt=${{ github.run_attempt }} '
    'at=$observed_at -->"'
)
# The call that runs the read above on the number the lookup set. A closer that keeps the
# read but never calls it compares whatever `$reported` held, which is nothing on the run
# the guard exists for: the read and the call are two edits, and only the call makes the
# guard read the issue.
ISSUE_READ_RUNS = 'read_runs "$number"'
ISSUE_READ_AFTER_CLOSE = 'read_after_close "$number"'
ISSUE_CLOSE_FAILED_INIT = "close_failed=''"
ISSUE_READ_AFTER_CLOSE_CALL = ISSUE_READ_AFTER_CLOSE + " || close_failed=1"
ISSUE_CLOSE_FAILED_TEST = 'if [ -n "$close_failed" ]; then'
ISSUE_READ_AFTER_CLOSE_LINES = (
    "read_after_close() {",
    "for _ in 1 2 3; do",
    'if read_runs "$1"; then return 0; fi',
    "done",
    'if ! gh issue reopen "$1"; then',
    'printf \'run %s could not reopen issue #%s after closing it, so it could not be read or reopened\\n\' "$run_url" "$1"',
    "return 1",
    "fi",
    'if ! gh issue comment "$1" --body "Run $run_url could not read this issue after closing it, so it is open again until the next pass can read it."; then',
    'printf \'run %s reopened issue #%s after closing it, but could not post the recovery comment\\n\' "$run_url" "$1"',
    "return 1",
    "fi",
    "return 1",
    "}",
)
ISSUE_RECONCILE_CALL = 'reconcile_issue "$number"'
ISSUE_RECONCILE_LINES = (
    "reconcile_issue() {",
    *ISSUE_NEWER_FUNCTION,
    "read_reconcile_runs() {",
    'body=$(gh issue view "$1" --json body --jq \'.body\') || return 1',
    'comments=$(gh api --paginate "repos/${{ github.repository }}/issues/$1/comments" --jq \'.[] | select(.user.login == "github-actions[bot]") | .body\') || return 1',
    issue_report_key("body", "comments"),
    issue_resolution_key("body", "comments"),
    ISSUE_KEY_PARSE,
    "}",
    'state=$(gh issue view "$1" --json state --jq \'.state\') || exit 1',
    'if [ "$state" = "CLOSED" ]; then',
    'read_reconcile_runs "$1" || exit 1',
    ISSUE_RESOLVED_NEWER,
    'printf \'run %s already resolved issue #%s after this failure started, so it stays closed\\n\' "$resolved" "$1"',
    "else",
    'gh issue reopen "$1"',
    "# A pass can record its resolution between the read above and this reopen.",
    'read_reconcile_runs "$1" || exit 1',
    ISSUE_RESOLVED_NEWER,
    'gh issue close "$1"',
    "# A failure can be reported between the read above and this close, so read",
    "# again after closing and reopen the issue when a newer failure is there.",
    "read_after_close_ok=''",
    "for _ in 1 2 3; do",
    'if read_reconcile_runs "$1"; then read_after_close_ok=\'true\'; break; fi',
    "done",
    'if [ -z "$read_after_close_ok" ]; then',
    'gh issue reopen "$1" || return 1',
    'gh issue comment "$1" --body "Run $run_url could not read this issue after closing it, so it is open again until the next pass can read it." || return 1',
    "return 1",
    'elif [ -n "$reported" ] && ' + ISSUE_NEWER_REPORT_TEST + '; then',
    'gh issue reopen "$1" || return 1',
    'gh issue comment "$1" --body "Run $reported reported on this issue while this pass was closing it, so it is open again." || return 1',
    "else",
    'printf \'run %s already resolved issue #%s after this failure started, so it stays closed\\n\' "$resolved" "$1"',
    "fi",
    "else",
    'printf \'run %s reported on issue #%s as a pass closed it, so it is open again\\n\' "$run_id" "$1"',
    "fi",
    "fi",
    "fi",
    "}",
)
ISSUE_NEWER_REPORT = 'if [ -n "$reported" ] && ' + ISSUE_NEWER_REPORT_TEST + '; then'
ISSUE_NEWER_REPORT_ELIF = "elif" + ISSUE_NEWER_REPORT[2:]
# A close cannot be conditional on what a read saw, so `verify-release.yml` reads the issue
# again after closing it and reopens it on a newer run id, which puts back a report that
# landed between the read and the close. The reporter has the other half of that race — a
# pass can close the issue between its lookup and its comment — so it reads the state after
# the comment and reopens an issue it finds closed. Each pair is pinned in the order it
# runs: a read with no reopen changes nothing, and a reopen with no read tests what an
# earlier call left behind.
ISSUE_CLOSE = 'gh issue close "$number"'
ISSUE_REOPEN = 'gh issue reopen "$number"'
ISSUE_COMMENT = 'gh issue comment "$number" --body-file'
ISSUE_REPORTED_STATE = 'state=$(gh issue view "$number" --json state --jq \'.state\')'
ISSUE_REPORTED_CLOSED = 'if [ "$state" = "CLOSED" ]; then'
ISSUE_REPORTER_COMMENTS = (
    "resolution_comments=$(gh api --paginate "
    "\"repos/${{ github.repository }}/issues/$number/comments\" --jq "
    "'.[] | select(.user.login == \"github-actions[bot]\") | .body')"
)
ISSUE_REPORTER_RESOLVED = (
    "resolved_key=$(printf '%s\\n' \"$resolution_comments\" | "
    f"awk '/{ISSUE_RESOLUTION_MARKER}/' | {ISSUE_TUPLE_AWK} | "
    "sort -n -k1,1 -k2,2 -k3,3 | tail -1 || true); "
    "resolved_at=${resolved_key%% *}; resolved=${resolved_key#* }; "
    "resolved_attempt=${resolved##* }; resolved=${resolved% *}"
)
ISSUE_REPORTER_NEWER_RESOLUTION = (
    'if [ -n "$resolved" ] && is_newer "${resolved_at:-0}" "$resolved" '
    '"${resolved_attempt:-1}" "${observed_at:-0}" "$run_id" "${run_attempt:-1}"; then'
)

# Every audit whose steps close an issue reads the issue again after a close and reopens it
# on a newer run id. A read and a close are two calls, and a report can land between them:
# the close then closes over that report and nothing puts it back.
REOPENING_AUDITS = (
    AUDIT_WORKFLOW,
    RULESET_AUDIT_WORKFLOW,
    MAIN_HEALTH_WORKFLOW,
    VERIFY_AUDIT_WORKFLOW,
    KEY_AUDIT_WORKFLOW,
)


def lines_span(script, lines):
    """The start and end offsets of the first contiguous match after stripping indentation."""
    raw = script.splitlines(keepends=True)
    wanted = [line.strip() for line in lines]
    if not wanted:
        return 0, 0
    stripped = [line.strip() for line in raw]
    offset = 0
    for index, line in enumerate(raw):
        if stripped[index : index + len(wanted)] == wanted:
            end = offset + sum(len(part) for part in raw[index : index + len(wanted)])
            return offset, end
        offset += len(line)
    return None


def has_lines(script, lines):
    """Whether `script` contains `lines`, compared after stripping indentation."""
    return lines_span(script, lines) is not None


def executable_lines(script):
    """The non-blank, non-comment lines of a shell script, stripped of indentation.

    A blank or comment line inside a backslash continuation ends the command in Bash,
    so it is kept in the result and makes an exact-shape comparison fail instead of being
    dropped as an ordinary comment.
    """
    lines = []
    continued = False
    for line in script.splitlines():
        stripped = line.strip()
        comment_or_blank = not stripped or line.lstrip().startswith("#")
        if comment_or_blank:
            if continued:
                lines.append(stripped)
            continue
        lines.append(stripped)
        trailing = len(line.rstrip()) - len(line.rstrip().rstrip("\\"))
        continued = trailing % 2 == 1
    return lines


def has_active_command(script, prefix):
    """Whether a non-comment line in `script` starts with `prefix`."""
    return any(
        line.strip().startswith(prefix)
        for line in script.splitlines()
        if not line.lstrip().startswith("#")
    )


def changes_issue_state(script):
    """Whether `script` runs an active close or reopen command."""
    return has_active_command(script, 'gh issue close "') or has_active_command(
        script, 'gh issue reopen "'
    )


def close_reopen_problems(script):
    """Yield a message for every close with no read and reopen right after it.

    The read that decides the close and the close itself are two calls, and the API cannot
    make the second conditional on the first: a report can land between them, and the
    close then closes over it. The three lines after the close read the issue again and
    reopen it when a newer id is there, which puts that report back. A failed reread is
    recorded and left to fail the step only after every independent cleanup has run.
    """

    calls = list(re.finditer(re.escape(ISSUE_READ_AFTER_CLOSE_CALL), script))
    for match in re.finditer(re.escape(ISSUE_CLOSE), script):
        after = script[script.find("\n", match.end()) :].splitlines()
        if [line.strip() for line in after[1:4]] != [
            ISSUE_READ_AFTER_CLOSE_CALL,
            ISSUE_NEWER_REPORT,
            ISSUE_REOPEN,
        ]:
            yield NEWEST_RUN["unreopened"]
    if not has_lines(script, ISSUE_READ_AFTER_CLOSE_LINES):
        yield NEWEST_RUN["unretried"]
    if calls:
        init_at = script.find(ISSUE_CLOSE_FAILED_INIT)
        lines = executable_lines(script)
        tests = [
            index
            for index, line in enumerate(lines)
            if line == ISSUE_CLOSE_FAILED_TEST
        ]
        final_block = [ISSUE_CLOSE_FAILED_TEST, "exit 1", "fi"]
        if init_at < 0 or init_at > calls[0].start():
            yield NEWEST_RUN["unreported"]
        elif tests != [len(lines) - len(final_block)] or lines[-3:] != final_block:
            yield NEWEST_RUN["unreported"]
    read_body = any(
        re.search(r"(?:issue_)?body=\$\(gh issue view \"\$1\".*\|\| return 1", line)
        for line in script.splitlines()
    )
    read_comments = any(
        re.search(
            r"(?:issue_)?comments=\$\(gh api --paginate .*\|\| return 1", line
        )
        for line in script.splitlines()
    )
    if not read_body or not read_comments:
        yield NEWEST_RUN["failedread"]


ISSUE_FRESHNESS_MARKERS = re.compile(
    "|".join(
        map(
            re.escape,
            (
                ISSUE_LOOKUP_ASSIGN,
                ISSUE_READ_RUNS,
                ISSUE_READ_AFTER_CLOSE,
                ISSUE_NEWER_REPORT,
            ),
        )
    )
)


def newest_run_problems_report(script, newest, who):
    """What a closer lacks from the newest-report guard, in pin order."""
    lines = [line.strip() for line in script.splitlines()]
    function = []
    after_definition = []
    if "read_runs() {" in lines:
        start = lines.index("read_runs() {") + 1
        if "}" in lines[start:]:
            end = lines.index("}", start)
            function = lines[start:end]
            after_definition = lines[end + 1:]

    # Each comparison needs a fresh call, even in a step that also closes a drill issue.
    called = False
    skipped_read = False
    for line in after_definition:
        if line == ISSUE_READ_RUNS:
            called = True
        elif line == ISSUE_NEWER_REPORT:
            skipped_read |= not called
            called = False

    reads = [
        (body, paged, authored, function[:function.index(read)])
        for read, body, paged, authored in NEWEST_RUN_READS
        if read in function
    ]
    problems = []
    if not reads or skipped_read or any(
        body not in inputs for body, _, _, inputs in reads
    ):
        problems.append(f"{who} {newest['unread']}")
    if reads:
        paged_missing = any(
            not any(form in inputs for form in paged)
            for _, paged, _, inputs in reads
        )
        authored_missing = any(
            authored not in inputs for _, _, authored, inputs in reads
        )
    else:
        # With no read line, `unread` names the fault; still accept either variable's
        # comments read so the comments pins do not repeat it.
        paged_missing = not any(
            form in function
            for _, _, paged, _ in NEWEST_RUN_READS
            for form in paged
        )
        authored_missing = not any(
            authored in function for _, _, _, authored in NEWEST_RUN_READS
        )
    if paged_missing:
        problems.append(f"{who} {newest['unpaged']}")
    if authored_missing:
        problems.append(f"{who} {newest['unauthored']}")
    elif reads:
        read_form = next(
            (form for form in ISSUE_LAST_RUN_FORMS if carries(script, form)), None
        )
        expected = (
            ISSUE_COMMENTS if read_form == ISSUE_LAST_RUN else ISSUE_COMMENTS_KEPT
        )
        fetches = [
            line.strip() for line in script.splitlines() if "/comments" in line
        ]
        if fetches != [expected]:
            problems.append(
                f"{who} {newest['unauthored']} — its comment read must be exactly "
                "one `/comments` line, the pinned filtered line, and its script "
                f"has {len(fetches)} such line(s)"
            )
    for forms, key in NEWEST_RUN_PINS:
        if not any(form in lines for form in forms):
            problems.append(f"{who} {newest[key]}")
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
# opening line carries that run's URL, which changes every run: a step that always edits
# rewrites the same set every night and the edit history records nothing a reader can use.
# The findings are the lines the body quotes, so the step reads them from the body it
# composed and from the open issue's own body, and replaces the body only when the two
# differ. The read of the open body is the one `gh issue view` this step makes.
ISSUE_FINDINGS_LINE = "findings=$(sed -n 's/^    //p' "
ISSUE_OPEN_BODY = (
    "open=$(gh issue view \"$number\" --json body --jq '.body' | "
    "sed -n 's/^    //p')"
)
ISSUE_BODY_DIFFERS = 'if [ "$open" != "$findings" ]; then'




def newest_run_problems(script, messages):
    """Yield missing freshness checks in diagnostic order."""
    for line in script.splitlines():
        if ISSUE_LAST_RUN_READ in line and ISSUE_REPORTED_RANGE not in line.split(
            ISSUE_LAST_RUN_SPLIT, 1
        )[0]:
            yield messages["unbounded"]
            break
    if ISSUE_LAST_RUN_READ in script and ISSUE_REPORT_MARKER not in script:
        yield messages["unmarked"]
    if ISSUE_LAST_RUN_READ in script and ISSUE_LAST_RESOLUTION_READ not in script:
        yield messages["unresolved"]
    if (
        "issues/$1/comments" in script
        and ".body" in script
        and ISSUE_APP_COMMENT_FILTER not in script
    ):
        yield messages["participants"]
    if any(
        "issues/$1/comments" in line and ".body" in line and "--paginate" not in line
        for line in script.splitlines()
    ):
        yield messages["unpaged"]
    read_form = next(
        (form for form in ISSUE_LAST_RUN_FORMS if form in script), None
    )
    if read_form is None:
        yield messages["unread"]
    else:
        allowed = {ISSUE_COMMENTS, ISSUE_COMMENTS_KEPT}
        fetches = [
            line.strip() for line in script.splitlines() if "/comments" in line
        ]
        if (
            not fetches
            or len(fetches) != len(set(fetches))
            or any(line not in allowed for line in fetches)
        ):
            yield (
                f"{messages['unauthored']} — its comment read must be only pinned "
                "filtered `/comments` lines, each once, and its script "
                f"has {len(fetches)} such line(s)"
            )
    if ISSUE_RUN_ID not in script:
        yield messages["uncompared"]
    if ISSUE_RUN_ATTEMPT not in script:
        yield messages["unattempted"]
    if ISSUE_NEWER_REPORT not in script:
        yield messages["unguarded"]
        return
    if not has_lines(script, ISSUE_NEWER_FUNCTION):
        yield messages["unkeyed"]
        return

    # Each lookup invalidates the previous read, including when a step handles a drill
    # issue after the real one. A comparison must use the read for the current issue.
    # Comment lines are not commands: a commented reader still matches the text but never
    # runs, so the comparison would use an id left behind by an earlier call.
    scan_script = script
    reconcile_span = lines_span(script, ISSUE_RECONCILE_LINES)
    if reconcile_span is not None:
        scan_script = script[: reconcile_span[0]] + script[reconcile_span[1] :]
    commands = "\n".join(
        line for line in scan_script.splitlines() if not line.lstrip().startswith("#")
    )
    read_current = False
    for match in ISSUE_FRESHNESS_MARKERS.finditer(commands):
        marker = match.group()
        if marker == ISSUE_LOOKUP_ASSIGN:
            read_current = False
        elif marker in (ISSUE_READ_RUNS, ISSUE_READ_AFTER_CLOSE):
            read_current = True
        elif not read_current:
            yield messages["uncalled"]
            return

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
# An open body that is replaced names the findings and the run that replaced it, and the
# opening line carries that run's URL. The findings are the lines the body quotes, so the
# step reads them from the body it composed and from the open issue's own body, and reads
# that body's newest failure marker and run id as well. It replaces the body when the
# findings differ or the marker is missing or old, unless a newer marker is already there:
# every failing run records itself and a legacy unmarked body gains a marker. The read of
# the open body is the one `gh issue view` this step makes.
ISSUE_FINDINGS_LINE = "findings=$(sed -n 's/^    //p' "
ISSUE_BODY_READ = "issue_body=$(gh issue view \"$number\" --json body --jq '.body')"
ISSUE_OPEN_BODY = (
    "open=$(printf '%s\\n' \"$issue_body\" | sed -n 's/^    //p')"
)
ISSUE_BODY_SELECTOR = "awk 'NR == 1 || /^<!-- failure-report: [^>]*-->$/ { print }'"
ISSUE_BODY_KEY = (
    'body_key=$(printf \'%s\\n\' "$issue_body" | '
    + ISSUE_BODY_SELECTOR
    + ' | '
    + ISSUE_TUPLE_AWK
    + ' | sort -n -k1,1 -k2,2 -k3,3 | tail -1 || true)'
)
ISSUE_BODY_RUN = "body_run=${body_key#* }; body_run=${body_run% *}"
ISSUE_BODY_AT = "body_at=${body_key%% *}"
ISSUE_BODY_ATTEMPT = "body_attempt=${body_key##* }"
ISSUE_BODY_OLDER_GUARD = (
    'if [ -n "$body_run" ] && is_newer "${body_at:-0}" "$body_run" "${body_attempt:-1}" '
    '"${observed_at:-0}" "$run_id" "${run_attempt:-1}"; then'
)
ISSUE_BODY_DIFFERS = 'if [ "$open" != "$findings" ]; then'
ISSUE_BODY_MARKER_ABSENT = (
    'elif ! printf \'%s\\n\' "$issue_body" | '
    'grep -qxF "$run_marker"; then'
)
ISSUE_BODY_MARKER_COMMENT = (
    'gh issue comment "$number" --body "$run_marker"'
)
ISSUE_LIST_DIFFERS = 'if [ "$open" != "$list" ]; then'
ISSUE_LIST_MARKER_ABSENT = (
    'elif ! printf \'%s\\n\' "$issue_body" | '
    'grep -qxF "$run_marker"; then'
)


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


def branch_else_body(script, marker):
    """The lines after the `else` of the branch whose header names `marker`.

    A branch that writes on one path and stops on the other is only safe when the
    stale-body check encloses both paths. This helper reads the branch that runs when
    the guard is false, so a rule can keep the comparison and write inside it.
    """
    at = script.find(marker)
    if at < 0:
        return None
    start = script.rfind("\n", 0, at) + 1
    end = script.find("\n", start)
    line = script[start : end if end >= 0 else len(script)]
    indent = line[: len(line) - len(line.lstrip())]
    ends = re.compile(
        r"^" + re.escape(indent) + r"(?:elif\b|else\b|fi\b)", re.MULTILINE
    ).search(script, at)
    if ends is None or not re.match(
        re.escape(indent) + r"else\b", ends.group()
    ):
        return None
    close = re.compile(
        r"^" + re.escape(indent) + r"fi\b", re.MULTILINE
    ).search(script, ends.end())
    if close is None:
        return None
    return script[ends.end() : close.start()]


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

    `Tools/check-audit-runs.py` ages the newest `schedule` run of this workflow against
    eight days, whatever it concluded: every push and pull request scans too, but the cron
    is the only run that re-reads unchanged code against CodeQL's current queries and
    advisory data, and a red scan opens no issue. That watch reads the cron, the bound and
    the start point from the file, so a removed `schedule` fails its judged run as well —
    one `ci.yml` run after the edit, though, and no earlier. So the schedule is held here,
    on the pull request: a `codeql.yml` with no `schedule`, or whose cron is due less often
    than weekly, fails the edit itself. Weekly or more often, because the bound is eight
    days: a slower cron would be due less often than that, and each slot the scheduler
    skipped would report a working cron as a stopped one.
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
            f"{label}: schedule cron {crons[0]!r} does not fire every week, so it is due "
            "less often than the eight-day bound the watch uses, and every slot the "
            "scheduler skips would report a working cron as a stopped one"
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

    def concurrency_keys(where, block):
        nonlocal checked
        if not isinstance(block, dict):
            return
        for key in block:
            checked += 1
            if key_name(key) not in CONCURRENCY_KEYS:
                fail(
                    f"{label}: {where} writes the concurrency key {key_name(key)!r}, "
                    f"which GitHub does not read ({', '.join(CONCURRENCY_KEYS)}); the "
                    "setting is dropped and the concurrency block reaches GitHub without it"
                )
        queue = block.get("queue")
        if "queue" in block and queue not in ("single", "max"):
            fail(
                f"{label}: {where} sets concurrency.queue to {queue!r}; GitHub accepts "
                "only `single` (one pending job) or `max` (up to 100 pending jobs), and "
                "an explicit null is neither"
            )
        if queue == "max" and block.get("cancel-in-progress") is True:
            fail(
                f"{label}: {where} combines concurrency `queue: max` with "
                "`cancel-in-progress: true`; GitHub refuses the workflow because the two "
                "settings describe conflicting behavior"
            )

    for key in data:
        checked += 1
        if key_name(key) not in WORKFLOW_KEYS:
            fail(
                f"{label}: the top-level key {key_name(key)!r} is not one GitHub reads "
                "in a workflow; the file parses and the run starts without it, so a step "
                "written there never runs — move it under jobs.<id>.steps"
            )
    concurrency_keys("the top-level concurrency mapping", data.get("concurrency"))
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
        concurrency_keys(f"job {job_id!r} concurrency", job.get("concurrency"))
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
    if not isinstance(data, dict):
        return fail(f"{label} is missing")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return fail(f"{label} has no jobs mapping")

    dispatches = []
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        for index, step in enumerate(job.get("steps") or ()):
            script = step.get("run") if isinstance(step, dict) else None
            if isinstance(script, str) and "gh workflow run" in script:
                dispatches.append((name, job, index, script))
    if not dispatches:
        return fail(
            f"{label} never dispatches {VERIFY_WORKFLOW}: a release published with "
            "GITHUB_TOKEN starts no workflow, so its bytes go unverified"
        )
    if len(dispatches) > 1:
        return fail(
            f"{label}: {len(dispatches)} steps run `gh workflow run`; one dispatch for "
            f"{VERIFY_WORKFLOW} is what publishing leaves to verify"
        )

    job_name, job, index, script = dispatches[0]
    if DISPATCH_COMMAND not in script:
        return fail(
            f"{label}: the dispatch step runs `gh workflow run` without naming "
            f"{VERIFY_WORKFLOW}"
        )
    if "RELEASE_TAG" not in script or "tag=" not in script:
        return fail(
            f"{label}: the dispatch of {VERIFY_WORKFLOW} passes no tag; the verifier "
            "reads `-f tag=` and has nothing to download without it"
        )
    if DEFAULT_BRANCH not in script:
        return fail(
            f"{label}: the dispatch does not name the default branch; on the tag it "
            "would run the verifier the tag was cut with, so a fix to it never reaches "
            "a release already published"
        )
    publishes = [
        earlier
        for earlier, step in enumerate(job.get("steps") or ())
        if isinstance(step, dict)
        and isinstance(step.get("run"), str)
        and PUBLISH_COMMAND in step["run"]
    ]
    if not any(earlier < index for earlier in publishes):
        return fail(
            f"{label}: the dispatch step runs before the step that publishes the "
            "release, so it asks for a verification of a release that does not exist yet"
        )
    permissions = job.get("permissions")
    granted = permissions.get("actions") if isinstance(permissions, dict) else None
    if granted != "write":
        return fail(
            f"{label}: job '{job_name}' does not grant `actions: write`, which "
            "`gh workflow run` needs; the API refuses the dispatch and the release is "
            "left unverified"
        )
    print(f"ok {label}: publishes the release, then dispatches {VERIFY_WORKFLOW}")


def verify_report_needs_problem(context):
    """Why the report job does not wait on every verification, or None."""
    label = context["label"]
    name = context["name"]
    job = context["job"]
    jobs = context["jobs"]
    step = context["step"]
    if "always()" not in str(job.get("if") or ""):
        return (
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
        return (
            f"{label}: job '{name}' does not wait on {', '.join(missing)}: a report that "
            "starts before a verification finishes files a body about a job still "
            "running, so `needs` must name every job it reports on"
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
        return (
            f"{label}: the step that files the issue is guarded by "
            f"{filing_guard.strip()!r} and never reads {names}: `failure()` reports the "
            "report job's own status, which `if: always()` leaves green, so the step is "
            "skipped on the run it exists for while the closer runs instead"
        )
    context["waited"] = waited


def verify_report_job_problem(context):
    """Why the report job lacks write access, its title or its tag, or None."""
    label = context["label"]
    name = context["name"]
    job = context["job"]
    permissions = job.get("permissions")
    if not isinstance(permissions, dict) or permissions.get("issues") != "write":
        return (
            f"{label}: job '{name}' does not grant `issues: write`, so `gh issue create` "
            "is refused with a 403 that lands in a log nobody reads and the failure is "
            "reported nowhere"
        )
    env = job.get("env")
    if not isinstance(env, dict) or AUDIT_TITLE not in env:
        return (
            f"{label}: job '{name}' keeps no `{AUDIT_TITLE}` title, so the two steps "
            "search for different issues and the closer finds nothing to close"
        )
    tag = str(env.get("RELEASE_TAG") or "")
    if "event.release.tag_name" not in tag or "inputs.tag" not in tag:
        return (
            f"{label}: job '{name}' does not carry the tag in `RELEASE_TAG` from both "
            "`github.event.release.tag_name` and `inputs.tag`, so one of the two ways a "
            "verification starts reports no tag"
        )


def verify_report_filing_step_problem(context):
    """Why the filing step lacks its title read, token, repo or pipefail, or None."""
    label = context["label"]
    step = context["step"]
    script = context["script"]
    if not AUDIT_TITLE_USE.search(script):
        return (
            f"{label}: the step that files the issue names its own copy of the title "
            f"instead of reading `${AUDIT_TITLE}`, so a title edited in one place leaves "
            "the closer looking for an issue nobody filed"
        )
    if (step.get("env") or {}).get("GH_TOKEN") != AUDIT_TOKEN:
        return (
            f"{label}: the step that files the issue does not set `GH_TOKEN: "
            f"{AUDIT_TOKEN}`, so `gh` refuses the write and the failure it exists to "
            "report reaches nobody"
        )
    if (step.get("env") or {}).get("GH_REPO") != REPO_CONTEXT:
        return (
            f"{label}: the step that files the issue does not name `GH_REPO: "
            f"{REPO_CONTEXT}`, so a failed checkout — which leaves `gh` no `origin` to "
            "infer — would write a body and file nothing"
        )
    if not PIPEFAIL_SET.search(script):
        return (
            f"{label}: the step that files the issue does not run under `set -o "
            "pipefail`, so a failed `gh issue list` piped into `head` reads as \"no issue "
            "open\" and the step files a second one"
        )


def verify_report_filing_body_problem(context):
    """Why the report body lacks an asset, digest, lookup or cap, or None."""
    label = context["label"]
    script = context["script"]
    for asset in REPORT_ASSETS:
        if asset not in script:
            return (
                f"{label}: the report does not name {asset}, so the issue cannot say what "
                "the release serves — and a missing asset is itself the finding"
            )
    if REPORT_HASH not in script:
        return (
            f"{label}: the report does not hash the served archive with `{REPORT_HASH}`, "
            "so it cannot say where the digest diverged and the reader has to open the "
            "run log"
        )
    if ISSUE_LOOKUP not in script:
        return (
            f"{label}: the step that files the issue does not read the issue through the "
            f"one lookup pinned as `ISSUE_LOOKUP` (--limit 1000), so a full issue list "
            "hides the report and a second issue is filed"
        )
    if not all(line in script for line in ISSUE_CAP_LINES):
        return (
            f"{label}: the step that files the issue quotes its body without capping it "
            f"through `{ISSUE_CAP}`, so a long `gh` error can push the body past 65,536 "
            "characters and GitHub refuses it with a 422 that files nothing"
        )


def verify_report_closer_guard_problem(context):
    """Why the closer does not check both verification results, or None."""
    label = context["label"]
    closers = context["closers"]
    waited = context["waited"]
    if not closers:
        return (
            f"{label} never closes the report issue: a passing verification leaves an "
            "issue open over a release that is fine again, where it reads as current"
        )
    closed_step = closers[0][2]
    close_guard = str(closed_step.get("if") or "")
    unclosed = [
        other
        for other in waited
        if f"needs.{other}.result == 'success'" not in close_guard
    ]
    if unclosed:
        names = ", ".join(f"'needs.{other}.result'" for other in unclosed)
        return (
            f"{label}: the step that closes the issue is guarded by "
            f"{close_guard.strip()!r} and never reads {names}: `success()` reports the "
            "report job's own status, which `if: always()` leaves green, so the closer runs "
            "on a failed verification and closes the report of the fault it describes"
        )
    context["closed_step"] = closed_step


def verify_report_closer_step_problem(context):
    """Why the closer lacks its title read, token, pipefail or lookup, or None."""
    label = context["label"]
    closed_step = context["closed_step"]
    closed = closed_step["run"]
    if not AUDIT_TITLE_USE.search(closed):
        return (
            f"{label}: the step that closes the issue names its own copy of the title "
            f"instead of reading `${AUDIT_TITLE}`"
        )
    if (closed_step.get("env") or {}).get("GH_TOKEN") != AUDIT_TOKEN:
        return (
            f"{label}: the step that closes the issue does not set `GH_TOKEN: "
            f"{AUDIT_TOKEN}`, so `gh issue close` is refused and the issue outlives the "
            "fault"
        )
    if not PIPEFAIL_SET.search(closed):
        return (
            f"{label}: the step that closes the issue does not run under `set -o "
            "pipefail`, so a failed lookup reads as \"no issue open\" and the issue stays "
            "open while the step exits 0"
        )
    if ISSUE_LOOKUP not in closed:
        return (
            f"{label}: the step that closes the issue does not read the issue through the "
            "one lookup pinned as `ISSUE_LOOKUP` (--limit 1000), so a full issue list "
            "leaves the report open"
        )


def verify_report_newest_run_problem(context):
    """Why a closer lacks the newest-report guard, or None."""
    label = context["label"]
    closers = context["closers"]
    # A pass proves only its own checkout: an older verification of the same tag can finish
    # after a newer one has reported a failure on the same issue, and a close there takes
    # that report away. Every body and comment this workflow writes names the run that
    # wrote it, and a run id only grows, so the newest id the issue names says whether
    # anything was written since this run started. The closer carries the read, the id it
    # compares against and the guard the audits' closers carry — `ISSUE_LAST_RUN`,
    # `ISSUE_COMMENTS`, `ISSUE_RUN_ID` and `ISSUE_NEWER_REPORT` — and each is pinned whole,
    # because a closer that dropped one would close a report it never read. The comments
    # read is its own pin, because `gh issue view` answers with the first hundred of them,
    # and it keeps only `github-actions[bot]`'s comments, because a participant can comment
    # on the issue and must not steer its closure.
    for _, _, closing_step in closers:
        closing_script = closing_step["run"]
        who = (
            f"the step {closing_step['name']!r}"
            if closing_step.get("name")
            else "a step that closes an issue"
        )
        missing = newest_run_problems_report(closing_script, NEWEST_RUN, who)
        if missing:
            return f"{label}: {missing[0]}"


def verify_report_drill_input_problem(context):
    """Why the dispatch lacks a tag input or a valid drill input, or None."""
    label = context["label"]
    data = context["data"]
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
        return (
            f"{label}: workflow_dispatch declares no {TAG_INPUT!r} input, so a dispatch "
            "carries no tag to verify and the report it files names no release"
        )
    if tag_input.get("required") is not True:
        return (
            f"{label}: the {TAG_INPUT!r} input is not `required: true`, so a dispatch can "
            "start with no tag, verify nothing and file a report naming no release"
        )
    asked = declared.get(REPORT_DRILL_INPUT) if isinstance(declared, dict) else None
    if not isinstance(asked, dict):
        return (
            f"{label}: workflow_dispatch declares no {REPORT_DRILL_INPUT!r} input, so "
            "nothing can ask for the drill and the report steps can only be exercised by "
            "a real broken release"
        )
    if str(asked.get("type") or "") != "boolean":
        return (
            f"{label}: the {REPORT_DRILL_INPUT!r} input is {asked.get('type')!r}, not "
            "'boolean', so the string 'false' from a plain dispatch reads as true and "
            "drills the reporter instead of verifying the release"
        )
    if asked.get("default") is not False:
        return (
            f"{label}: the {REPORT_DRILL_INPUT!r} input defaults to "
            f"{asked.get('default')!r} instead of false, so a dispatch that asks for "
            "nothing files a drilled issue instead of verifying the release"
        )


def verify_report_drills_problem(context):
    """Why the workflow has no valid drill step, or None."""
    label = context["label"]
    jobs = context["jobs"]
    waited = context["waited"]
    guard = re.compile(r"\binputs\." + re.escape(REPORT_DRILL_INPUT) + r"\b")
    drills = [
        (job_name, step)
        for job_name, job in jobs.items()
        if isinstance(job, dict)
        for step in job.get("steps") or ()
        if isinstance(step, dict) and REPORT_DRILL_MARKER in str(step.get("run") or "")
    ]
    if not drills:
        return (
            f"{label}: no step writes the canned {REPORT_DRILL_MARKER!r} failure, so the "
            "report steps can only be exercised by a real broken release"
        )
    for job_name, drill in drills:
        run = str(drill.get("run") or "")
        who = drill.get("name")
        where = "the drill step" + (f" {who!r}" if who else "")
        if job_name not in waited:
            return (
                f"{label}: {where} fails job '{job_name}', which the report does not "
                "wait on, so the reporter never runs for it and the drill proves nothing"
            )
        if not guard.search(str(drill.get("if") or "")):
            return (
                f"{label}: {where} is not gated on inputs.{REPORT_DRILL_INPUT}, so every "
                "release event would fail on the canned output and file an issue over a "
                "release nobody verified"
            )
        if not re.search(r"^\s*exit\s+[1-9][0-9]*\s*$", run, re.MULTILINE):
            return (
                f"{label}: {where} never exits non-zero, so the verification passes and "
                "the reporter takes its `success()` branch, closing an issue instead of "
                "filing one"
            )
    context["guard"] = guard


def verify_report_drill_wording_problem(context):
    """Why the drill wording is missing or misplaced, or None."""
    label = context["label"]
    script = context["script"]
    guard = context["guard"]
    asked_at = guard.search(script)
    if asked_at is None:
        return (
            f"{label}: the reporter never reads inputs.{REPORT_DRILL_INPUT}, so a "
            f"drilled run files an issue opening with {REPORT_CLAIM!r}, which claims a "
            "verification that found a broken release when none ran"
        )
    drilled = branch_body(script, "inputs." + REPORT_DRILL_INPUT) or ""
    if REPORT_DRILL_HONEST not in script:
        return (
            f"{label}: the report no longer prints {REPORT_DRILL_HONEST!r}, the sentence "
            "a drilled issue opens with, so nothing tells its reader the run was asked for"
        )
    if REPORT_DRILL_HONEST not in drilled:
        return (
            f"{label}: the report does not print {REPORT_DRILL_HONEST!r} inside the "
            f"branch inputs.{REPORT_DRILL_INPUT} selects, so a drilled issue reads as a "
            "verification that failed"
        )
    if REPORT_CLAIM in script and script.index(REPORT_CLAIM) < asked_at.start():
        return (
            f"{label}: the report prints {REPORT_CLAIM!r}, the wording a real failure "
            f"uses, before it reads inputs.{REPORT_DRILL_INPUT}, so a drilled run's issue "
            "still opens by claiming a verification failed"
        )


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
    digest diverged;     a paginated lookup piped through `sed` without pipefail, which
    files a second issue; an uncapped body GitHub refuses with a 422; and no closer, which
    leaves the issue open over a release that verifies again.

    The two verification jobs must keep the names `VERIFY_RELEASE_JOBS` pins: the release
    audit reads those names from the jobs API when a workflow run did not conclude
    `success`, and a rename would make verified bytes read as unchecked.

    The title carries the tag, so one release's failure files a report of its own and a
    pass on another release cannot close it. The reconcile job runs only after the report
    job succeeds, with `if: ${{ !cancelled() && needs.report.result == 'success' }}`: a
    failed verification job does not skip reconciliation after the report it reached
    succeeds, while a rejected failure report write still stops reconciliation before an
    older resolution can close the open issue. The closer also reads the newest
    run the report's body and comments name and closes only when that run is not newer
    than its own, since an older verification of the same tag can finish after a newer one
    has reported a failure, and the report that failure left behind must stay open.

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
    run_name = data.get("run-name")
    if run_name != VERIFY_RELEASE_RUN_NAME:
        return fail(
            f"{label}: top-level run-name is {run_name!r}; it must be "
            f"{VERIFY_RELEASE_RUN_NAME!r} so the release audit can bind a run to the "
            "exact tag through the API's display_title"
        )
    for job_id, expected_name in VERIFY_RELEASE_JOBS.items():
        entry = jobs.get(job_id)
        if not isinstance(entry, dict):
            return fail(
                f"{label}: has no {job_id!r} job; the release audit reads both "
                "verification job names from the jobs API to confirm the bytes were checked"
            )
        if entry.get("name") != expected_name:
            return fail(
                f"{label}: job {job_id!r} is named {entry.get('name')!r}; the release "
                f"audit reads {expected_name!r} from the jobs API, so a rename makes both "
                "verification jobs look unrun and reports verified bytes as unchecked"
            )
        outputs = entry.get("outputs")
        if (
            not isinstance(outputs, dict)
            or outputs.get("observed_at") != RELEASE_VERIFY_OBSERVED_OUTPUT
            or outputs.get("started_at") != RELEASE_VERIFY_STARTED_OUTPUT
        ):
            return fail(
                f"{label}: job {job_id!r} does not publish `observed_at` from "
                f"`{RELEASE_VERIFY_OBSERVED_OUTPUT}` and `started_at` from "
                f"`{RELEASE_VERIFY_STARTED_OUTPUT}`; the markers must carry the download "
                "interval recorded by the download step, not the time the report job "
                "later runs"
            )
        job_steps = entry.get("steps") if isinstance(entry.get("steps"), list) else []
        downloads = [
            (index, item)
            for index, item in enumerate(job_steps)
            if isinstance(item, dict)
            and item.get("name") == "Download the published assets"
        ]
        if len(downloads) != 1:
            return fail(
                f"{label}: job {job_id!r} has no single `Download the published assets` "
                "step, so the download interval cannot be tied to one download attempt"
            )
        _, download_step = downloads[0]
        if (
            download_step.get("id") != "download"
            or download_step.get("shell") != "bash"
            or executable_lines(str(download_step.get("run") or ""))
            != list(RELEASE_DOWNLOAD_STEP_LINES)
        ):
            return fail(
                f"{label}: job {job_id!r}'s download step does not preserve the "
                "download's failing exit status while recording its download interval "
                "(`started` before the download and `at` after it) in the `download` "
                "output, so a failed download either exits 0 or has no observation time "
                "and its report is dated at report time instead of when the missing asset "
                "was seen; its complete executable shape must be the directory setup, "
                "interval recording, download, failing-status re-exit and listing, with "
                "no extra command that can exit before the interval is recorded"
            )
        if "if" in download_step:
            return fail(
                f"{label}: job {job_id!r}'s download step has a step-level condition "
                f"{download_step.get('if')!r}; it must run on every verification so the "
                "download interval is recorded for every verification"
            )
        if (
            "continue-on-error" in download_step
            and download_step.get("continue-on-error") is not False
        ):
            return fail(
                f"{label}: job {job_id!r}'s download step sets continue-on-error to "
                f"{download_step.get('continue-on-error')!r}; it must be omitted or "
                "literal false so a failed download fails the step and preserves its "
                "exit status"
            )

    filers, state_steps, record_steps = [], [], []
    for name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or ():
            if not isinstance(step, dict):
                continue
            script = step.get("run")
            if not isinstance(script, str):
                continue
            if "gh issue create" in script:
                filers.append((name, job, step))
            if changes_issue_state(script):
                state_steps.append((name, job, step))
            if RELEASE_RESOLUTION_MARKER_FORMAT in script:
                record_steps.append((name, job, step))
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
    downstream = set()
    for other, entry in jobs.items():
        if other == name or not isinstance(entry, dict):
            continue
        entry_needs = entry.get("needs")
        if isinstance(entry_needs, str):
            entry_needs = [entry_needs]
        if isinstance(entry_needs, (list, tuple)) and name in entry_needs:
            downstream.add(other)
    verification_jobs = set(VERIFY_RELEASE_JOBS)
    missing = [
        other
        for other in jobs
        if other != name
        and other not in waited
        and (other in verification_jobs or other not in downstream)
    ]
    if missing:
        return fail(
            f"{label}: job '{name}' does not wait on {', '.join(missing)}: a report that "
            "starts before a verification finishes files a body about a job still "
            "running, so `needs` must name every job it reports on"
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
    title = str(env.get(AUDIT_TITLE) or "")
    if "event.release.tag_name" not in title or "inputs.tag" not in title:
        return fail(
            f"{label}: job '{name}' keeps one `{AUDIT_TITLE}` for every release, so a "
            "failure on one tag closes the report another tag's verification filed; the "
            "title must carry the tag from both `github.event.release.tag_name` and "
            "`inputs.tag`"
        )
    if not AUDIT_TITLE_USE.search(script):
        return fail(
            f"{label}: the step that files the issue names its own copy of the title "
            f"instead of reading `${AUDIT_TITLE}`, so a title edited in one place leaves "
            "the closer looking for an issue nobody filed"
        )
    outputs = job.get("outputs")
    if not isinstance(outputs, dict) or outputs.get("tag_key") != TAG_KEY_OUTPUT:
        return fail(
            f"{label}: job '{name}' does not publish a case-safe `tag_key` output for "
            "reconciliation; without it the case-insensitive concurrency group can mix "
            "tags that differ only in case while the issue lookup keeps them apart"
        )
    key_steps = [
        item
        for item in job.get("steps") or ()
        if isinstance(item, dict) and item.get("id") == "tag_key"
    ]
    if len(key_steps) != 1 or not has_lines(
        str(key_steps[0].get("run") or ""), TAG_KEY_LINES
    ):
        return fail(
            f"{label}: job '{name}' does not compute `tag_key` from the exact "
            "`RELEASE_TAG`; the reconcile concurrency group must keep tags that differ "
            "only in case separate"
        )
    if "always()" not in str(key_steps[0].get("if") or ""):
        return fail(
            f"{label}: the `tag_key` step in job '{name}' is not guarded by "
            "`if: always()`, so a failed report step leaves the reconcile group empty "
            "and mixes unrelated tags"
        )
    # State transitions live only in the reconcile job, which is serialized per tag.
    # A report step that reopened or closed an issue itself could race a newer pass that
    # resolved the issue between the report's read and its transition.
    if changes_issue_state(script):
        return fail(
            f"{label}: the step that files the issue changes issue state itself, so a "
            "newer passing run can resolve the issue between this step's read and its "
            "transition; reports must only record the failure and leave state changes "
            "to the per-tag serialized reconcile job"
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
    if (
        filing_env.get("VERIFY_STARTED_AT") != RELEASE_VERIFY_STARTED_AT
        or filing_env.get("WINDOWS_STARTED_AT") != RELEASE_WINDOWS_STARTED_AT
        or filing_env.get("VERIFY_OBSERVED_AT") != RELEASE_VERIFY_OBSERVED_AT
        or filing_env.get("WINDOWS_OBSERVED_AT") != RELEASE_WINDOWS_OBSERVED_AT
    ):
        return fail(
            f"{label}: the step that files the issue does not read both verification "
            "jobs' `started_at` and `observed_at` outputs, so its marker records the "
            "report time instead of the download interval"
        )
    if not PIPEFAIL_SET.search(script):
        return fail(
            f"{label}: the step that files the issue does not run under `set -o "
            "pipefail`, so a failed `gh issue list` piped into `head` reads as \"no issue "
            "open\" and the step files a second one"
        )
    if (
        RELEASE_RUN_ATTEMPT not in script
        or RELEASE_OBSERVED_AT not in script
        or RELEASE_REPORT_MARKER_FORMAT not in script
    ):
        return fail(
            f"{label}: the step that files the issue does not record "
            "github.run_attempt and the observation time with the failure marker, so a "
            "rerun of an older run id cannot be ordered against a pass recorded before it"
        )
    if script.find(RELEASE_OBSERVED_AT) > script.find(RELEASE_REPORT_MARKER_FORMAT):
        return fail(
            f"{label}: the failure report records its observation time after writing the "
            "failure marker, so the marker carries no time to order it by"
        )
    report_marker_at = script.find(RELEASE_REPORT_MARKER_FORMAT)
    failure_selection = lines_span(script, RELEASE_FAILURE_OBSERVED_LINES)
    if failure_selection is None or failure_selection[0] > report_marker_at:
        return fail(
            f"{label}: the failure report does not order its marker by the failed "
            "verification jobs' download interval, so a delayed pass over older assets "
            "can look newer than a failure that read changed assets later"
        )
    report_marker_line = next(
        (
            line
            for line in script.splitlines()
            if RELEASE_REPORT_MARKER_FORMAT in line
        ),
        "",
    )
    if report_marker_line.strip() != RELEASE_FAILURE_MARKER_LINE:
        return fail(
            f"{label}: the failure report does not pass github.run_attempt, "
            "`$started_at` and `$observed_at` to its marker in the positions its format "
            "requires, or its complete printf format has an extra conversion or text; "
            "the complete marker format and its arguments must match together, so the "
            "download interval it orders by cannot be empty or wrong"
        )
    if RELEASE_DRILL_MARKER_FORMAT not in script:
        return fail(
            f"{label}: the failure report writes no distinct drill marker, so a drill's "
            "canned failure is counted as a genuine failure and can reopen or keep open "
            "a resolved tag alert"
        )
    drill_marker_line = next(
        (
            line
            for line in script.splitlines()
            if RELEASE_DRILL_MARKER_FORMAT in line
        ),
        "",
    )
    if drill_marker_line.strip() != RELEASE_DRILL_MARKER_LINE:
        return fail(
            f"{label}: the drill report does not pass github.run_attempt, "
            "`$started_at` and `$observed_at` to its marker in the positions its format "
            "requires, or its complete printf format has an extra conversion or text; "
            "the drill marker must be distinct from the failure marker so reconciliation "
            "ignores it"
        )
    drill_guard = 'if [ "$drilled" = \'true\' ]; then'
    drill_at = script.find(RELEASE_DRILL_MARKER_LINE)
    guard_at = script.rfind(drill_guard, 0, drill_at)
    guard_line = script.rfind("\n", 0, guard_at) + 1 if guard_at >= 0 else -1
    drill_branch = (
        branch_body(script[guard_line:], drill_guard) if guard_at >= 0 else None
    )
    drill_else = (
        branch_else_body(script[guard_line:], drill_guard)
        if guard_at >= 0
        else None
    )
    failure_writers = [
        line
        for line in script.splitlines()
        if re.search(r"['\"]<!-- failure-report:", line)
    ]
    drill_writers = [
        line
        for line in script.splitlines()
        if re.search(r"['\"]<!-- failure-report-drill:", line)
    ]
    if len(failure_writers) != 1 or len(drill_writers) != 1:
        return fail(
            f"{label}: the failure report writes the failure marker "
            f"{len(failure_writers)} time(s) and the drill marker {len(drill_writers)} "
            "time(s) in the submitted body; each marker must have exactly one writer so "
            "a drill cannot also submit a genuine failure marker or a second command can "
            "add one outside its branch"
        )
    if (
        drill_branch is None
        or drill_else is None
        or failure_writers[0] not in drill_else.splitlines()
        or failure_writers[0] in drill_branch
        or drill_writers[0] not in drill_branch.splitlines()
        or drill_writers[0] in drill_else
    ):
        return fail(
            f"{label}: the failure report does not write the drill marker only in the "
            "drilled branch and the failure marker only in the real-failure branch, so "
            "a drill can be counted as a genuine failure or a real failure can be ignored"
        )
    body_file = ""
    for command in ("gh issue comment", "gh issue create"):
        uses = [
            match.group(1)
            for line in script.splitlines()
            if line.strip().startswith(command)
            for match in [BODY_FILE_USE.search(line)]
            if match is not None
        ]
        if len(uses) != 1:
            return fail(
                f"{label}: the failure report does not submit one body file to both "
                "`gh issue comment` and `gh issue create`, so one path can post a body "
                "without the attempt marker"
            )
        if body_file and uses[0] != body_file:
            return fail(
                f"{label}: the failure report submits different body files to `gh "
                f"issue comment` and `gh issue create` ({body_file!r} and {uses[0]!r}), "
                "so one path can post a body without the attempt marker"
            )
        body_file = uses[0]
    lines = script.splitlines()
    marker_at = [
        index
        for index, line in enumerate(lines)
        if RELEASE_REPORT_MARKER_FORMAT in line
        or RELEASE_DRILL_MARKER_FORMAT in line
    ]
    post_at = [
        index
        for index, line in enumerate(lines)
        if line.strip().startswith(("gh issue comment", "gh issue create"))
    ]
    group_at = next(
        (
            index
            for index in range(min(marker_at, default=-1), -1, -1)
            if lines[index].strip() == "{"
        ),
        -1,
    )
    body_at = next(
        (
            index
            for index in range(max(marker_at, default=-1) + 1, len(lines))
            if re.fullmatch(
                r"\}\s*>\s*[\"']?" + re.escape(body_file) + r"[\"']?",
                lines[index].strip(),
            )
        ),
        -1,
    )
    if (
        len(marker_at) != 2
        or not post_at
        or group_at < 0
        or body_at < 0
        or not group_at < marker_at[0] < body_at < min(post_at)
        or not group_at < marker_at[1] < body_at
    ):
        return fail(
            f"{label}: the failure report does not submit the attempt marker in "
            f"`{body_file}`: it prints the failure and drill markers without writing "
            f"them into a group redirected to `{body_file}` before `gh` reads it, so "
            "the submitted body can carry no attempt marker"
        )
    failure_fallback = lines_span(script, RELEASE_FALLBACK_LINES)
    if script.count(RELEASE_OBSERVED_AT) != 1 or failure_fallback is None:
        return fail(
            f"{label}: the failure report assigns the report-time fallback without an "
            "empty-value guard, so it can overwrite the verification read time the marker "
            "should carry"
        )
    if (
        failure_fallback[0] < failure_selection[1]
        or failure_fallback[1] > report_marker_at
    ):
        return fail(
            f"{label}: the failure report places its report-time fallback before the "
            "complete verification read-time selection or after the failure marker, so "
            "selecting the read time clears the fallback and the marker can carry an "
            "empty time; the fallback must follow the complete selection block and "
            "precede the marker"
        )
    for asset in REPORT_ASSETS:
        if asset not in script:
            return fail(
                f"{label}: the report does not name {asset}, so the issue cannot say what "
                "the release serves — and a missing asset is itself the finding"
            )
    if REPORT_HASH not in script:
        return fail(
            f"{label}: the report does not hash the served archive with `{REPORT_HASH}`, "
            "so it cannot say where the digest diverged and the reader has to open the "
            "run log"
        )
    if RELEASE_TITLE_JSON + "\n" + RELEASE_ISSUE_LOOKUP not in script:
        return fail(
            f"{label}: the step that files the issue does not read the issue through the "
            f"one paginated REST lookup pinned as `RELEASE_ISSUE_LOOKUP`, so an issue past "
            "the first 1,000 issues or outside the newest page hides the report and a second "
            "issue is filed"
        )
    if not all(line in script for line in ISSUE_CAP_LINES):
        return fail(
            f"{label}: the step that files the issue quotes its body without capping it "
            f"through `{ISSUE_CAP}`, so a long `gh` error can push the body past 65,536 "
            "characters and GitHub refuses it with a 422 that files nothing"
        )

    if not record_steps:
        return fail(
            f"{label} records no passing verification: a passing verification leaves an "
            "issue open over a release that is fine again, where it reads as current"
        )
    if len(record_steps) > 1:
        return fail(
            f"{label}: {len(record_steps)} steps write a resolution marker; one record is "
            "what a passing verification leaves"
        )
    record_name, record_job, record_step = record_steps[0]
    recorded = record_step["run"]
    if record_job is not job:
        return fail(
            f"{label}: the passing verification is recorded in job '{record_name}' instead "
            f"of the report job '{name}', so it can run before the failure report is filed"
        )
    record_guard = str(record_step.get("if") or "")
    unrecorded = [
        other
        for other in waited
        if f"needs.{other}.result == 'success'" not in record_guard
    ]
    if unrecorded:
        names = ", ".join(f"'needs.{other}.result'" for other in unrecorded)
        return fail(
            f"{label}: the step that records the passing verification is guarded by "
            f"{record_guard.strip()!r} and never reads {names}: `success()` reports the "
            "report job's own status, which `if: always()` leaves green, so the recorder "
            "runs on a failed verification and resolves the report of the fault it describes"
        )
    if not AUDIT_TITLE_USE.search(recorded):
        return fail(
            f"{label}: the step that records the passing verification names its own copy of "
            f"the title instead of reading `${AUDIT_TITLE}`"
        )
    if (record_step.get("env") or {}).get("GH_TOKEN") != AUDIT_TOKEN:
        return fail(
            f"{label}: the step that records the passing verification does not set "
            f"`GH_TOKEN: {AUDIT_TOKEN}`, so `gh issue comment` is refused and the resolution "
            "is lost"
        )
    if (record_step.get("env") or {}).get("GH_REPO") != REPO_CONTEXT:
        return fail(
            f"{label}: the step that records the passing verification does not name "
            f"`GH_REPO: {REPO_CONTEXT}`"
        )
    record_env = record_step.get("env") or {}
    if (
        record_env.get("VERIFY_STARTED_AT") != RELEASE_VERIFY_STARTED_AT
        or record_env.get("WINDOWS_STARTED_AT") != RELEASE_WINDOWS_STARTED_AT
        or record_env.get("VERIFY_OBSERVED_AT") != RELEASE_VERIFY_OBSERVED_AT
        or record_env.get("WINDOWS_OBSERVED_AT") != RELEASE_WINDOWS_OBSERVED_AT
    ):
        return fail(
            f"{label}: the step that records the passing verification does not read both "
            "verification jobs' `started_at` and `observed_at` outputs, so its marker "
            "records the report time instead of the download interval"
        )
    if not PIPEFAIL_SET.search(recorded):
        return fail(
            f"{label}: the step that records the passing verification does not run under "
            "`set -o pipefail`, so a failed lookup reads as \"no issue open\" and the "
            "resolution is recorded nowhere"
        )
    if RELEASE_TITLE_JSON + "\n" + RELEASE_ISSUE_LOOKUP not in recorded:
        return fail(
            f"{label}: the step that records the passing verification does not read the "
            "open issue through the one paginated REST lookup pinned as "
            "`RELEASE_ISSUE_LOOKUP`, so an issue outside the first page or 1,000-issue "
            "window leaves the report unresolved"
        )
    if (
        RELEASE_CLOSED_ISSUE_LOOKUP not in recorded
        or "gh issue comment \"$number\"" not in recorded
    ):
        return fail(
            f"{label}: the step that records the passing verification does not also record "
            "the resolution on a closed tag issue when no issue is open through the "
            "author-filtered lookup, so a delayed failure has no resolution to compare "
            "against or could record it on another author's issue"
        )
    if (
        RELEASE_RESOLUTION_MARKER_FORMAT not in recorded
        or RELEASE_RUN_ATTEMPT not in recorded
        or RELEASE_OBSERVED_AT not in recorded
    ):
        return fail(
            f"{label}: the step that records the passing verification writes no "
            "resolution marker with github.run_attempt and observation time, so a delayed "
            "failure cannot tell that a newer pass resolved the issue"
        )
    if recorded.find(RELEASE_OBSERVED_AT) > recorded.find(RELEASE_RESOLUTION_MARKER_FORMAT):
        return fail(
            f"{label}: the resolution records its observation time after writing the "
            "resolution marker, so the marker carries no time to order it by"
        )
    resolution_marker_at = recorded.find(RELEASE_RESOLUTION_MARKER_FORMAT)
    resolution_selection = lines_span(recorded, RELEASE_RESOLUTION_OBSERVED_LINES)
    if (
        resolution_selection is None
        or resolution_selection[0] > resolution_marker_at
    ):
        return fail(
            f"{label}: the resolution comment does not order its marker by the "
            "verification jobs' download interval, so a delayed pass over older assets "
            "can look newer than a failure that read changed assets later"
        )
    resolution_marker_line = next(
        (
            line
            for line in recorded.splitlines()
            if RELEASE_RESOLUTION_MARKER_FORMAT in line
        ),
        "",
    )
    if resolution_marker_line.strip() != RELEASE_RESOLUTION_MARKER_LINE:
        return fail(
            f"{label}: the resolution comment does not pass github.run_attempt, "
            "`$started_at` and `$observed_at` to its marker in the positions its format "
            "requires, or its complete printf format has an extra conversion or text; "
            "the complete marker format and its arguments must match together, so the "
            "download interval it orders by cannot be empty or wrong"
        )
    resolution_fallback = lines_span(recorded, RELEASE_FALLBACK_LINES)
    if recorded.count(RELEASE_OBSERVED_AT) != 1 or resolution_fallback is None:
        return fail(
            f"{label}: the resolution comment assigns the report-time fallback without "
            "an empty-value guard, so it can overwrite the verification read time the "
            "marker should carry"
        )
    if (
        resolution_fallback[0] < resolution_selection[1]
        or resolution_fallback[1] > resolution_marker_at
    ):
        return fail(
            f"{label}: the resolution comment places its report-time fallback before "
            "the complete verification read-time selection or after the resolution "
            "marker, so selecting the read time clears the fallback and the marker can "
            "carry an empty time; the fallback must follow the complete selection block "
            "and precede the marker"
        )
    if changes_issue_state(recorded):
        return fail(
            f"{label}: the step that records the passing verification changes issue state "
            "itself; state changes belong to the per-tag serialized reconcile job"
        )

    if not state_steps:
        return fail(
            f"{label} never reconciles the report issue's state: a passing verification "
            "leaves an issue open over a release that is fine again, where it reads as current"
        )
    if len(state_steps) > 1:
        return fail(
            f"{label}: {len(state_steps)} steps change issue state; one per-tag serialized "
            "reconcile step must be the only writer of open and closed"
        )
    reconcile_name, reconcile_job, reconcile_step = state_steps[0]
    if reconcile_job is job:
        return fail(
            f"{label}: the state-changing step lives in report job '{name}', whose runs "
            "are not serialized per tag; state changes must run in a per-tag serialized "
            "reconcile job"
        )
    reconcile_needs = reconcile_job.get("needs")
    if isinstance(reconcile_needs, str):
        reconcile_needs = [reconcile_needs]
    if not isinstance(reconcile_needs, (list, tuple)) or name not in reconcile_needs:
        return fail(
            f"{label}: reconcile job '{reconcile_name}' does not wait on report job "
            f"'{name}', so it can run before the failure or resolution is recorded"
        )
    reconcile_guard = str(reconcile_job.get("if") or "").strip()
    if reconcile_guard not in (
        "!cancelled() && needs.report.result == 'success'",
        "${{ !cancelled() && needs.report.result == 'success' }}",
    ):
        return fail(
            f"{label}: reconcile job '{reconcile_name}' must run only after report job "
            f"'{name}' succeeds, with `if: "
            "${{ !cancelled() && needs.report.result == 'success' }}`, not "
            f"{reconcile_guard!r}; `success()` also checks a failed verification job "
            "and skips reconciliation after the report that failure filed, while "
            "`always()` lets it apply an older resolution and close an issue after the "
            "current failure report failed to save"
        )
    concurrency = reconcile_job.get("concurrency")
    if not isinstance(concurrency, dict):
        return fail(
            f"{label}: reconcile job '{reconcile_name}' has no concurrency group; two "
            "reconciles for the same tag can read the same state and then race their "
            "close and reopen calls"
        )
    group = str(concurrency.get("group") or "")
    if group != RECONCILE_GROUP:
        return fail(
            f"{label}: reconcile job '{reconcile_name}' has concurrency.group {group!r}; "
            f"it must be exactly {RECONCILE_GROUP!r}, the case-safe tag key shared by "
            "release and dispatch runs and not per run or per event"
        )
    if concurrency.get("cancel-in-progress") is not False:
        return fail(
            f"{label}: reconcile job '{reconcile_name}' does not set "
            "`cancel-in-progress: false`, so a new reconciliation cancels one already "
            "changing the issue"
        )
    if concurrency.get("queue") != "max":
        return fail(
            f"{label}: reconcile job '{reconcile_name}' does not set `queue: max`, so "
            "GitHub keeps only one pending reconcile for a tag and a later same-tag run "
            "replaces it, cancelling that workflow's verification conclusion; the job "
            "must retain pending reconciles"
        )
    reconcile_permissions = reconcile_job.get("permissions")
    if not isinstance(reconcile_permissions, dict) or reconcile_permissions.get("issues") != "write":
        return fail(
            f"{label}: reconcile job '{reconcile_name}' does not grant `issues: write`, "
            "so its close and reopen are refused and the issue outlives the fault"
        )
    reconcile_env = reconcile_job.get("env")
    if not isinstance(reconcile_env, dict) or AUDIT_TITLE not in reconcile_env:
        return fail(
            f"{label}: reconcile job '{reconcile_name}' keeps no `{AUDIT_TITLE}` title, "
            "so it cannot find the issue the report job wrote"
        )
    if reconcile_env.get(AUDIT_TITLE) != env.get(AUDIT_TITLE):
        return fail(
            f"{label}: reconcile job '{reconcile_name}' uses a different "
            f"`{AUDIT_TITLE}` title than report job '{name}', so it can leave the reported "
            "issue open"
        )
    reconcile_tag = str(reconcile_env.get("RELEASE_TAG") or "")
    if "event.release.tag_name" not in reconcile_tag or "inputs.tag" not in reconcile_tag:
        return fail(
            f"{label}: reconcile job '{reconcile_name}' does not carry the tag from both "
            "`github.event.release.tag_name` and `inputs.tag` in `RELEASE_TAG`"
        )
    reconcile_script = reconcile_step["run"]
    if (reconcile_step.get("env") or {}).get("GH_TOKEN") != AUDIT_TOKEN:
        return fail(
            f"{label}: the reconcile step does not set `GH_TOKEN: {AUDIT_TOKEN}`, so "
            "`gh issue close` and `gh issue reopen` are refused"
        )
    if (reconcile_step.get("env") or {}).get("GH_REPO") != REPO_CONTEXT:
        return fail(
            f"{label}: the reconcile step does not name `GH_REPO: {REPO_CONTEXT}`"
        )
    if not PIPEFAIL_SET.search(reconcile_script):
        return fail(
            f"{label}: the reconcile step does not run under `set -o pipefail`, so a "
            "failed lookup reads as no issue and the state is never reconciled"
        )
    if not AUDIT_TITLE_USE.search(reconcile_script) or RELEASE_TITLE_JSON not in reconcile_script:
        return fail(
            f"{label}: the reconcile step does not encode `${AUDIT_TITLE}` through "
            "`RELEASE_TITLE_JSON`, so it searches for a different title than the reporter"
        )
    if (
        RELEASE_OPEN_NUMBERS not in reconcile_script
        or RELEASE_CLOSED_NUMBERS not in reconcile_script
    ):
        return fail(
            f"{label}: the reconcile step does not read every open and closed tag issue "
            "through the paginated author-filtered REST lookups, so a matching issue "
            "outside a bounded list can be missed or a same-title issue from another "
            "author can be changed"
        )
    if (
        'body=$(gh issue view "$number" --json body --jq \'.body\') || exit 1'
        not in reconcile_script
        or 'comments=$(gh api --paginate' not in reconcile_script
        or not any(
            line.strip().startswith("comments=$(gh api --paginate")
            and line.strip().endswith("|| exit 1")
            and ISSUE_APP_COMMENT_FILTER in line.strip()
            for line in reconcile_script.splitlines()
        )
    ):
        return fail(
            f"{label}: the reconcile step does not make a failed body or comments read "
            "stop the step, or does not read only the exact app logins, so a failed read "
            "or a participant comment can look like history and close or reopen on a guess"
        )
    if (
        not has_lines(reconcile_script, RELEASE_KEY_LINES)
        or not has_lines(reconcile_script, RELEASE_RESOLUTION_KEY_LINES)
        or not has_lines(reconcile_script, RELEASE_IS_NEWER_LINES)
        or not has_lines(reconcile_script, RELEASE_RESOLVES_LATER_LINES)
        or not has_lines(reconcile_script, RELEASE_BEST_LINES)
        or not has_lines(reconcile_script, RELEASE_REPORT_FIELDS_LINES)
        or not has_lines(reconcile_script, RELEASE_RESOLUTION_FIELDS_LINES)
        or RELEASE_REPORT_READ not in reconcile_script
        or RELEASE_RESOLUTION_READ not in reconcile_script
        or RELEASE_REPORT_KEY not in reconcile_script
        or RELEASE_RESOLUTION_KEY not in reconcile_script
    ):
        return fail(
            f"{label}: the reconcile step does not compute the newest failure by "
            "observation time and the newest resolution by download start from the issue "
            "body and app comments, then run id and run attempt, or does not require a "
            "pass's earliest download start to follow the failure's latest download "
            "finish before it supersedes the failure"
        )
    reported_update_guard = (
        'if is_newer "$reported_at" "$reported" "$reported_attempt" '
        '"$best_reported_at" "$best_reported" "$best_reported_attempt"; then'
    )
    reported_update = branch_body(reconcile_script, reported_update_guard)
    if reported_update is None or not has_lines(
        reported_update, RELEASE_REPORTED_UPDATE_LINES
    ):
        return fail(
            f"{label}: the failure loop does not update the winning failure's "
            "observation time, run id, attempt, issue and state together inside its "
            "is_newer branch"
        )
    resolved_update_guard = (
        'if is_newer "$resolved_from" "$resolved" "$resolved_attempt" '
        '"$best_resolved_from" "$best_resolved" "$best_resolved_attempt"; then'
    )
    resolved_update = branch_body(reconcile_script, resolved_update_guard)
    if resolved_update is None or not has_lines(
        resolved_update, RELEASE_RESOLVED_UPDATE_LINES
    ):
        return fail(
            f"{label}: the resolution loop does not update the winning resolution's "
            "download start, observation time, run id and attempt together inside its "
            "is_newer branch"
        )
    resolved_guard = RELEASE_RESOLVED_NEWER_GUARD
    resolution_branch = branch_body(reconcile_script, resolved_guard)
    if resolution_branch is None:
        return fail(
            f"{label}: the reconcile step does not close open issues only when a "
            "resolution is newer than every failure's download interval: its earliest "
            "download start must follow every failure's latest download finish"
        )
    close_branch = branch_body(resolution_branch, 'if [ -n "$open_numbers" ]; then')
    close_lines = "\n".join(
        line.strip() for line in (close_branch or "").splitlines()
    )
    closes_each = "\n".join(RELEASE_CLOSE_EACH_LINES) in close_lines
    if close_branch is None or not closes_each:
        return fail(
            f"{label}: the reconcile step does not close each open issue in the newer "
            "resolution branch with an active command line for each number in "
            "`$open_numbers`; it must loop over `open_numbers` and run `gh issue close "
            "\"$open_number\"`, so replacing the loop with `gh issue close \"$number\"` "
            "leaves another open report open"
        )
    blocked_else = branch_else_body(close_branch, 'if [ -n "$blocked" ]; then')
    if (
        not has_lines(close_branch, RELEASE_CLOSE_RECHECK_LINES)
        or blocked_else is None
        or not has_active_command(blocked_else, 'gh issue close "')
    ):
        return fail(
            f"{label}: the reconcile step does not reread each open issue immediately "
            "before closing it and keep it open when a failure appeared that the "
            "resolution does not establish as older, so a reporter append outside the "
            "queue can land on a closed issue"
        )
    failed_guard = RELEASE_REPORTED_NEWER_GUARD
    failure_branch = branch_body(
        reconcile_script, failed_guard[len("elif "):]
    )
    if (
        failed_guard not in reconcile_script
        or failure_branch is None
        or 'if [ "$reported_state" = CLOSED ]; then' not in failure_branch
    ):
        return fail(
            f"{label}: the reconcile step does not reopen a closed issue only when a "
            "failure is newer than every resolution, so a resolution whose download "
            "interval does not establish later assets leaves the failure open"
        )
    reopen_branch = branch_body(failure_branch, 'if [ "$reported_state" = CLOSED ]; then')
    if reopen_branch is None or not has_active_command(reopen_branch, 'gh issue reopen "'):
        return fail(
            f"{label}: the reconcile step does not reopen the closed issue in the newer "
            "failure branch with an active command line"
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


def check_newest_declarations(audits=None):
    """Every scheduled audit's entry must declare the freshness read and its guard.

    The rule that holds every closer to the read runs only for an entry that declares
    `newest`, so the declaration decides whether anything is held: an audit added without
    it would carry no read and no guard, and `Validate` would pass over it. `audits` is for
    the test that drops it from one entry; the run itself judges `SCHEDULED_AUDITS`.
    """

    for audit in SCHEDULED_AUDITS if audits is None else audits:
        if not audit.get("newest"):
            fail(
                f".github/workflows/{audit['workflow']}: its `SCHEDULED_AUDITS` entry "
                "declares no `newest`, so the freshness checks are skipped and an audit "
                "added without the read and the guard would pass `Validate`; declare them "
                "with `newest` in the entry"
            )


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
    if "github.run_id" not in group:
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
    for argument in ("--log", "--run-url", "--attempt", "--observed-at"):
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
    """
    if data is None:
        return
    steps = [
        step
        for job in (data.get("jobs") or {}).values()
        if isinstance(job, dict)
        for step in (job.get("steps") or [])
        if isinstance(step, dict)
    ]
    # The step keeps the plan the script prints, so the call sits inside a command
    # substitution: `plan=$(sh Tools/...` is the same command as one that starts the line,
    # and an `echo` that names it is not, since only an assignment may come first.
    runner = re.compile(
        r"(?m)^\s*(?:[A-Za-z_][A-Za-z0-9_]*=\$\()?\s*(?:sh|bash|dash)\s+"
        + re.escape(DISPATCHER_ISSUE_SCRIPT)
        + r"(?=\s|$)"
    )
    call = next(
        (step for step in steps if runner.search(str(step.get("run") or ""))), None
    )
    if call is None:
        fail(
            f"{label}: no step runs {DISPATCHER_ISSUE_SCRIPT} through sh as a command of "
            "its own, so a timer that stopped would file no issue, and the script's "
            "branches are only ever exercised by a dispatch"
        )
        return
    reporter = str(call.get("run") or "")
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
        ("--attempt", "the run attempt, so reruns of one run id cannot be ordered"),
        ("--observed-at", "the observation time, so an older report cannot replace a newer one"),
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


def passes_argument(script, argument):
    """Whether a line of `script` passes `argument` a value of its own."""
    for line in script.splitlines():
        if line.lstrip().startswith("#"):
            continue
        if re.search(re.escape(argument) + r"\s+\S", line):
            return True
    return False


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
    can carry its own copy a character away from the other's; the account is one of the
    logins `github-actions[bot]` and `app/github-actions` the Actions bot writes as; a
    participant can file an issue with the audit's title, and a lookup that read the title
    alone would write to it;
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
    a reporter that writes its own body must cap what it quotes through `ISSUE_CAP`, since a body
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
    neither drifts into the other's way of writing without a case saying so. An audit that
    declares `body_compare` is held further: its step reads the findings the body quotes,
    the open body's own, its newest failure marker and run id. It replaces the body when
    the findings differ or the marker is missing or old unless a newer marker is there, so
    every failing run records itself and a legacy body gains a marker. The replacement has
    to sit inside the branch that comparison opens, since a step can keep the comparison,
    leave its branch empty and write beside it.

    An audit whose failure reporter replaces the issue body in place must also set a
    job-level concurrency group named by `ISSUE_BODY_JOB_GROUPS`, with
    `cancel-in-progress: false`, so two overlapping runs cannot both read the same body
    and let the older edit replace the newer findings. Ruleset and verify-release split
    their group by real and drill title using every drill input, so a drill cannot replace
    a pending real audit. Pin and main-health keep one group for the whole job and set
    `queue: max`, so GitHub retains pending runs instead of replacing the single pending
    slot.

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

    serial_group = issue_body_group(audit)
    if serial_group is not None:
        for name, job in jobs.items():
            if not isinstance(job, dict):
                continue
            edits_issue = any(
                isinstance(step, dict)
                and "gh issue" in str(step.get("run") or "")
                for step in job.get("steps") or ()
            )
            if not edits_issue:
                continue
            concurrency = job.get("concurrency")
            if (
                not isinstance(concurrency, dict)
                or concurrency.get("group") != serial_group
            ):
                fail(
                    f"{label}: job {name!r} does not set job-level concurrency.group "
                    f"{serial_group!r}, so overlapping runs can both edit the same "
                    "issue body, an older edit can replace newer findings, and a drill "
                    "can replace a waiting real audit"
                )
            elif concurrency.get("cancel-in-progress") is not False:
                fail(
                    f"{label}: job {name!r} does not set `cancel-in-progress: false`, "
                    "so a newer run cancels an edit already in progress and can lose "
                    "the report it was writing"
                )
            elif (
                audit["workflow"] in ISSUE_BODY_QUEUE_AUDITS
                and concurrency.get("queue") != "max"
            ):
                fail(
                    f"{label}: job {name!r} does not set `queue: max`, so GitHub keeps "
                    "only one pending run and cancels it when a newer run queues; the "
                    "replaced run never writes its report and its body marker is lost"
                )

    invocation = audit_invocation(audit["script"])
    auditing = 0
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
                    }
                )
            if not invocation.search(script):
                continue
            auditing += 1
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
        if (
            "issue create" in entry["script"]
            or "issue comment" in entry["script"]
        )
        and ISSUE_CLOSE not in entry["script"]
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
    # The pinned reconcile helper comments only when it reopens an issue after a close,
    # so it is not the per-run refresh comment the form rule bars or requires.
    scan_script = script
    reconcile_span = lines_span(script, ISSUE_RECONCILE_LINES)
    if reconcile_span is not None:
        scan_script = script[: reconcile_span[0]] + script[reconcile_span[1] :]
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
    if "issue create" not in scan_script:
        fail(
            f"{label}: the failure report cannot open an issue, since `gh issue create` "
            "is gone; the first failure would be written nowhere"
        )
    # One failure, not two: a reporter that swapped its form is already named by the form
    # that is gone, and saying the other one is also there describes the same edit twice.
    stray = []
    if other == "comment":
        stray = [
            line.strip()
            for line in scan_script.splitlines()
            if f"gh issue {other}" in line
            and not (
                audit.get("body_compare")
                and line.strip() == ISSUE_BODY_MARKER_COMMENT
            )
            and not line.strip().startswith('gh issue comment "$1" ')
        ]
    elif f"issue {other}" in scan_script:
        stray = [other]
    if f"issue {refresh}" not in scan_script:
        fail(
            f"{label}: the failure report cannot refresh the issue, since `gh issue "
            f"{refresh}` is gone; {audit['unrefreshed']}"
        )
    elif stray:
        fail(
            f"{label}: the failure report also runs `gh issue {other}`, "
            f"{audit['restacked']}"
        )
    if "issue create" not in scan_script or f"issue {refresh}" not in scan_script or stray:
        return

    # A replaced body names the findings and the failure marker this run read. The audit's
    # entry asks for that comparison with `body_compare`: the step reads the quoted lines
    # of both bodies, the open body's newest marker and run id, and replaces the body only
    # when the findings differ and no newer marker is there. A matching set records its run
    # in a marker comment without rewriting the body, so an older run cannot replace newer
    # findings while refreshing its marker.
    if audit.get("body_compare"):
        fragments = (
            (
                ISSUE_FINDINGS_LINE,
                "never reads the findings its body quotes",
                "so it cannot tell a body that already names them from one that does not",
            ),
            (
                ISSUE_OPEN_BODY,
                "never reads the open issue's own quoted lines",
                "so it has nothing to compare the findings it just composed against",
            ),
            (
                ISSUE_BODY_READ,
                "never reads the open issue's own body",
                "so it cannot read that body's newest report or update its marker",
            ),
            (
                ISSUE_OBSERVED_AT,
                "never records when it observed what it judged",
                "so a rerun of an older run id cannot update a newer body",
            ),
            (
                ISSUE_RUN_ATTEMPT,
                "never records the run attempt it compares",
                "so a rerun of the same run id cannot be ordered against the open body",
            ),
            (
                ISSUE_RUN_MARKER,
                "never builds its failure marker with the observation time",
                "so freshness falls back to the original run id alone",
            ),
            (
                ISSUE_BODY_KEY,
                "never reads the newest report on the open issue as a triple",
                "so the open body's time, run id and attempt cannot be compared together",
            ),
            (
                ISSUE_BODY_RUN,
                "never reads the newest report on the open issue",
                "so an older run can replace a newer report or leave the old marker in place",
            ),
            (
                ISSUE_BODY_AT,
                "never reads when the open body's report was observed",
                "so a delayed observation can replace a newer report",
            ),
            (
                ISSUE_BODY_ATTEMPT,
                "never reads the open body's run attempt",
                "so a rerun of the same run id cannot be ordered against the open body",
            ),
            (
                ISSUE_BODY_OLDER_GUARD,
                "never checks whether a newer run already wrote the open body",
                "so a run that finished late can overwrite a newer report",
            ),
            (
                ISSUE_BODY_DIFFERS,
                "never compares the two before it rewrites the body",
                "so a run whose findings match the open body leaves the old failure marker "
                "and opening run in place",
            ),
            (
                ISSUE_BODY_MARKER_ABSENT,
                "never checks whether the open body already names this run",
                "so a repeated finding cannot record its run without rewriting the body",
            ),
            (
                ISSUE_BODY_MARKER_COMMENT,
                "never records this run when the findings match",
                "so an older pass can close over a repeated failure",
            ),
        )
        for line, missing, cost in fragments:
            if line not in script:
                fail(f"{label}: the failure report {missing}, {cost}")
        if all(line in script for line, _, _ in fragments):
            if not has_lines(script, ISSUE_NEWER_FUNCTION):
                fail(
                    f"{label}: the failure report does not define is_newer to compare "
                    "observation time, run id and attempt, so a rerun of an older run id "
                    "cannot be ordered against the open body"
                )
            run_id_at = script.find(ISSUE_RUN_ID)
            guard_at = script.find(ISSUE_BODY_OLDER_GUARD)
            if run_id_at < 0 or run_id_at > guard_at:
                fail(
                    f"{label}: the failure report does not set `run_id` before it compares "
                    "with the open body, so the check tests an empty id and admits every run"
                )
            observed_at_at = script.find(ISSUE_OBSERVED_AT)
            marker_at = script.find(ISSUE_RUN_MARKER)
            if (
                observed_at_at < 0
                or marker_at < 0
                or observed_at_at > marker_at
                or marker_at > guard_at
            ):
                fail(
                    f"{label}: the failure report does not set its observation time and "
                    "run marker before it compares with the open body, so the freshness "
                    "check cannot compare observation times"
                )
            older_body = branch_else_body(script, ISSUE_BODY_OLDER_GUARD)
            if older_body is None:
                fail(
                    f"{label}: the failure report has no `else` branch on its freshness "
                    "guard, so the findings comparison is not held inside the branch "
                    "that admits an older body and a newer body can be replaced"
                )
            elif ISSUE_BODY_DIFFERS not in older_body:
                fail(
                    f"{label}: the failure report puts the findings comparison outside "
                    "the branch that admits an older body, so a newer body can be replaced"
                )
            elif ISSUE_BODY_MARKER_ABSENT not in older_body:
                fail(
                    f"{label}: the failure report records a matching run outside the "
                    "branch that admits an older body, so an older run can replace a "
                    "newer body"
                )
            comparison = branch_body(script, ISSUE_BODY_DIFFERS)
            if comparison is not None and f"issue {refresh}" not in comparison:
                fail(
                    f"{label}: the failure report runs `gh issue {refresh}` outside the "
                    "comparison, so a run whose findings match the open body rewrites it "
                    "anyway"
                )
            marker_branch = branch_body(script, ISSUE_BODY_MARKER_ABSENT)
            if marker_branch is not None and ISSUE_BODY_MARKER_COMMENT not in marker_branch:
                fail(
                    f"{label}: the failure report does not record this run as a failure "
                    "marker inside the branch for a separate marker, so an older pass can "
                    "close over a repeated failure"
                )

    # An issue that outlives its fault is worse than no issue: it reads as a current
    # failure every time someone looks at the list, so a passing run must close it.
    closers = [
        entry
        for entry in reports
        if "issue close" in entry["script"]
        and "failure" not in entry["condition"]
    ]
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
                if "exit 1" in run:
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
                for step in staged_steps:
                    run = str(step.get("run") or "")
                    name = step.get("name")
                    where = "the deadline drill step" + (f" {name!r}" if name else "")
                    if not staged_guard.search(str(step.get("if") or "")):
                        fail(
                            f"{label}: {where} is not gated on inputs.{staged_input}, so "
                            "a scheduled or pushed run would stage it and file or keep a "
                            "deadline issue no check earned"
                        )
                    if "exit 1" in run:
                        fail(
                            f"{label}: {where} fails the job, so the step that reads the "
                            "deadline issue never runs and the arm this drill is for goes "
                            "untested"
                        )
                    if staged["log"] not in run:
                        fail(
                            f"{label}: {where} does not write {staged['log']}, the log the "
                            "deadline step reads, so it would read the audit's own verdict"
                        )
                    if staged["line"] not in run:
                        fail(
                            f"{label}: {where} writes no `{staged['line']}` line, so the "
                            "deadline step reads the audit's own verdict instead of the "
                            "staged one"
                        )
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
        # Main-health's staged drills all replace the log a later handler reads, so a
        # staging step must run under the same cancellation and audit-success policy as its
        # handler: an earlier closer failure that skips the staging would otherwise let the
        # handler read the real audit log under the drill input. Each handler must also
        # require its own staging step to have succeeded, and the real pull-request path
        # must require a successful watch and an explicit complete state before closing.
        if audit["workflow"] == MAIN_HEALTH_WORKFLOW:
            by_id = {
                str(step.get("id")): step for step in steps if step.get("id")
            }
            for stage_id, stage_input in (
                ("stage_partial", "simulate_partial"),
                ("stage_escalation", "simulate_escalation"),
                ("stage_cut_walk", "simulate_cut_walk"),
                ("stage_pr_stall", "simulate_pr_stall"),
                ("stage_pr_clear", "simulate_pr_clear"),
                ("stage_dispatcher", "simulate_dispatcher"),
            ):
                stage = by_id.get(stage_id)
                if stage is None:
                    continue
                condition = str(stage.get("if") or "")
                if not re.search(
                    r"\binputs\." + re.escape(stage_input) + r"\b", condition
                ):
                    continue
                if (
                    "!cancelled()" not in condition
                    or "steps.audit.outcome == 'success'" not in condition
                ):
                    fail(
                        f"{label}: the staging step {stage.get('name')!r} does not run "
                        "under the same `!cancelled()` and `steps.audit.outcome == "
                        "'success'` policy as its handler, so an earlier issue-step failure "
                        "skips it while the handler still reads the real log"
                    )
            pr_watch = by_id.get("pr_watch")
            if pr_watch is not None:
                condition = str(pr_watch.get("if") or "")
                if (
                    "!cancelled()" not in condition
                    or "steps.audit.outcome == 'success'" not in condition
                ):
                    fail(
                        f"{label}: the pull-request watch step does not run under "
                        "`!cancelled()` and `steps.audit.outcome == 'success'`, so the "
                        "handler can read a log from a run that did not judge the tip"
                    )
            for handler_name, stage_ids in (
                (
                    "Close the audit issue when the audit passes",
                    ("stage_partial",),
                ),
                (
                    "File one issue for a non-required check past its deadline",
                    ("stage_escalation", "stage_cut_walk"),
                ),
                (
                    "File one issue for a head with no Actions run",
                    ("stage_pr_stall", "stage_pr_clear"),
                ),
                ("File or close the dispatcher issue", ("stage_dispatcher",)),
            ):
                handler = next(
                    (step for step in steps if step.get("name") == handler_name),
                    None,
                )
                if handler is None:
                    continue
                condition = str(handler.get("if") or "")
                if (
                    "!cancelled()" not in condition
                    or "steps.audit.outcome == 'success'" not in condition
                ):
                    if "always()" in condition or "success()" in condition:
                        continue
                    fail(
                        f"{label}: the issue step {handler_name!r} does not run under "
                        "`!cancelled()` and `steps.audit.outcome == 'success'`, so it can "
                        "consume a log the audit did not produce"
                    )
                    continue
                for stage_id in stage_ids:
                    if f"steps.{stage_id}.outcome == 'success'" not in condition:
                        fail(
                            f"{label}: the issue step {handler_name!r} does not require "
                            f"steps.{stage_id}.outcome == 'success', so it can proceed "
                            "without its staged log or read another run's log"
                        )
                if handler_name == "File one issue for a head with no Actions run":
                    if "steps.pr_watch.outcome == 'success'" not in condition:
                        fail(
                            f"{label}: the pull-request issue step does not require "
                            "steps.pr_watch.outcome == 'success', so a failed watch can "
                            "clear a real pull-request issue"
                        )
                    if 'if [ "$state" != \'complete\' ]; then' not in str(
                        handler.get("run") or ""
                    ):
                        fail(
                            f"{label}: the pull-request issue step closes without an "
                            "explicit `state: complete` check, so an incomplete or empty "
                            "read can be taken as a clear"
                        )
            for step in steps:
                for line in str(step.get("run") or "").splitlines():
                    if (
                        line.lstrip().startswith("body=$(printf")
                        and '"$run_marker"' in line
                        and (
                            "\\n\\n%s'" not in line
                            or "<!-- failure-report:" in line
                        )
                    ):
                        fail(
                            f"{label}: the step {step.get('name')!r} wraps "
                            "`$run_marker` in another failure-report marker, so the body "
                            "has a nested marker and its run id and time cannot be read; "
                            "pass `$run_marker` as a standalone `%s` line instead"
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
        if audit["workflow"] == RULESET_AUDIT_WORKFLOW:
            reporter_body = str(guarded[0].get("script") or "")
            if not re.search(
                r"--attempt\s+\"\$\{\{\s*github\.run_attempt\s*\}\}\"",
                reporter_body,
            ) or not re.search(r"--observed-at\s+\"\$observed_at\"", reporter_body):
                fail(
                    f"{label}: the reporter does not pass the run attempt and "
                    "observation time to Tools/ruleset-audit-issue.sh, so its marker "
                    "falls back to the original run id and loses observation-time freshness"
                )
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
        # A lookup may name the variable too, so a search of the whole script does not
        # say the step files under it: the call that files has to take the title from
        # the variable.
        filed = f'--title "${AUDIT_TITLE}"' in entry["script"]
        if not AUDIT_TITLE_USE.search(entry["script"]) or (
            when == "reports a failure" and not filed
        ):
            fail(
                f"{label}: the step that {when} does not take the title from "
                f"${AUDIT_TITLE}, so a title of its own could drift from the step it has "
                "to agree with"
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
                elif closer_script.rindex(chosen) < closer_script.find("gh issue close"):
                    fail(
                        f"{label}: the closer chooses {name} before the first close, so a "
                        "passing run would close the drill's issue instead of the real one"
                    )
                elif closer_script.rindex("gh issue close") < closer_script.rindex(chosen):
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
            and ISSUE_CLOSE in str(step.get("run") or "")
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
            else:
                # Every lookup the step makes, not the diagnostic that reads the same page
                # after one: that line carries the limit too, so a search of the whole
                # script would still pass a lookup that fell back to the 30-newest page.
                # The lookups must be there at all: a step whose two assignments are gone
                # leaves `$number` empty on every run, and the branch below then files a
                # new issue each time, which is the fault the limit check names by another
                # route.
                lookups = [
                    line
                    for line in escalating.splitlines()
                    if line.lstrip().startswith(ISSUE_LOOKUP_ASSIGN)
                ]
                if not lookups:
                    fail(
                        f"{label}: the step that files the escalation makes no "
                        "`gh issue list` lookup, so `$number` is empty on every run and "
                        "the branch that files adds a new issue each time — the "
                        "repetition the deadline exists to end"
                    )
                elif any("--limit 1000" not in line for line in lookups):
                    fail(
                        f"{label}: the escalation lookup does not pass `--limit 1000`, so "
                        "a full issue list reads as \"no issue open\" and the escalation "
                        "is filed again on every run"
                    )
            # The test and the line after it: a branch that only checks and prints would
            # still match a bare substring, so the check must guard the call that files.
            if 'if [ -z "$number" ]; then\n' not in escalating:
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
            # body when the bullets it carries differ, but a repeated set records its run
            # in a marker comment instead of rewriting the body. That keeps an older run
            # from replacing newer findings while its marker is refreshed.
            if 'gh issue edit "$number" --body "$body"' not in escalating:
                fail(
                    f"{label}: the escalation step leaves an open issue's body as it was, "
                    "so a second check that reaches the deadline while the issue is open "
                    "is named nowhere a reader looks"
                )
            elif (
                ISSUE_BODY_READ not in escalating
                or ISSUE_OBSERVED_AT not in escalating
                or ISSUE_RUN_ATTEMPT not in escalating
                or ISSUE_RUN_MARKER not in escalating
                or ISSUE_BODY_KEY not in escalating
                or ISSUE_BODY_RUN not in escalating
                or ISSUE_BODY_AT not in escalating
                or ISSUE_BODY_ATTEMPT not in escalating
                or ISSUE_BODY_OLDER_GUARD not in escalating
                or ISSUE_LIST_DIFFERS not in escalating
                or ISSUE_LIST_MARKER_ABSENT not in escalating
                or ISSUE_BODY_MARKER_COMMENT not in escalating
                or not has_lines(escalating, ISSUE_NEWER_FUNCTION)
            ):
                fail(
                    f"{label}: the escalation step does not record a repeated run or "
                    "check for a newer body, so an older clear can close over a newer "
                    "confirmation"
                )
            else:
                run_id_at = escalating.find(ISSUE_RUN_ID)
                guard_at = escalating.find(ISSUE_BODY_OLDER_GUARD)
                if run_id_at < 0 or run_id_at > guard_at:
                    fail(
                        f"{label}: the escalation step does not set `run_id` before it "
                        "checks for a newer body, so the check tests an empty id and "
                        "admits every run"
                    )
                observed_at_at = escalating.find(ISSUE_OBSERVED_AT)
                marker_at = escalating.find(ISSUE_RUN_MARKER)
                if (
                    observed_at_at < 0
                    or marker_at < 0
                    or observed_at_at > marker_at
                    or marker_at > guard_at
                ):
                    fail(
                        f"{label}: the escalation step does not set its observation "
                        "time and run marker before it checks for a newer body, so the "
                        "check cannot compare observation times"
                    )
                older_body = branch_else_body(escalating, ISSUE_BODY_OLDER_GUARD)
                comparison = branch_body(escalating, ISSUE_LIST_DIFFERS)
                marker_branch = branch_body(escalating, ISSUE_LIST_MARKER_ABSENT)
                if older_body is None or ISSUE_LIST_DIFFERS not in older_body:
                    fail(
                        f"{label}: the escalation step puts its body rewrite outside "
                        "the branch that admits an older body, so a newer body can be "
                        "replaced"
                    )
                elif comparison is None or 'gh issue edit' not in comparison:
                    fail(
                        f"{label}: the escalation step rewrites the body outside the "
                        "bullets comparison, so a repeated set rewrites it anyway"
                    )
                elif (
                    ISSUE_LIST_MARKER_ABSENT not in older_body
                    or marker_branch is None
                    or ISSUE_BODY_MARKER_COMMENT not in marker_branch
                ):
                    fail(
                        f"{label}: the escalation step does not record a matching run in "
                        "a marker comment, so an older clear can close over it"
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
                lookup_at = escalating.find("gh issue list")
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
                elif escalating.rindex(chosen) > escalating.rindex("gh issue close"):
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
            pr_run = str(pr_step.get("run") or "")
            if 'gh issue edit "$number" --body "$body"' not in pr_run:
                fail(
                    f"{label}: the step that files the pull-request issue leaves an open "
                    "issue's body as it was, so a second head that stalls while the issue "
                    "is open is named nowhere a reader looks"
                )
            elif (
                ISSUE_BODY_READ not in pr_run
                or ISSUE_OBSERVED_AT not in pr_run
                or ISSUE_RUN_ATTEMPT not in pr_run
                or ISSUE_RUN_MARKER not in pr_run
                or ISSUE_BODY_KEY not in pr_run
                or ISSUE_BODY_RUN not in pr_run
                or ISSUE_BODY_AT not in pr_run
                or ISSUE_BODY_ATTEMPT not in pr_run
                or ISSUE_BODY_OLDER_GUARD not in pr_run
                or ISSUE_LIST_DIFFERS not in pr_run
                or ISSUE_LIST_MARKER_ABSENT not in pr_run
                or ISSUE_BODY_MARKER_COMMENT not in pr_run
                or not has_lines(pr_run, ISSUE_NEWER_FUNCTION)
            ):
                fail(
                    f"{label}: the step that files the pull-request issue does not record "
                    "a repeated run or check for a newer body, so an older clear can close "
                    "over a newer confirmation"
                )
            else:
                run_id_at = pr_run.find(ISSUE_RUN_ID)
                guard_at = pr_run.find(ISSUE_BODY_OLDER_GUARD)
                if run_id_at < 0 or run_id_at > guard_at:
                    fail(
                        f"{label}: the pull-request issue step does not set `run_id` "
                        "before it checks for a newer body, so the check tests an empty "
                        "id and admits every run"
                    )
                observed_at_at = pr_run.find(ISSUE_OBSERVED_AT)
                marker_at = pr_run.find(ISSUE_RUN_MARKER)
                if (
                    observed_at_at < 0
                    or marker_at < 0
                    or observed_at_at > marker_at
                    or marker_at > guard_at
                ):
                    fail(
                        f"{label}: the pull-request issue step does not set its "
                        "observation time and run marker before it checks for a newer "
                        "body, so the check cannot compare observation times"
                    )
                older_body = branch_else_body(pr_run, ISSUE_BODY_OLDER_GUARD)
                comparison = branch_body(pr_run, ISSUE_LIST_DIFFERS)
                marker_branch = branch_body(pr_run, ISSUE_LIST_MARKER_ABSENT)
                if older_body is None or ISSUE_LIST_DIFFERS not in older_body:
                    fail(
                        f"{label}: the pull-request issue step puts its body rewrite "
                        "outside the branch that admits an older body, so a newer body can "
                        "be replaced"
                    )
                elif comparison is None or 'gh issue edit' not in comparison:
                    fail(
                        f"{label}: the pull-request issue step rewrites the body outside "
                        "the bullets comparison, so a repeated set rewrites it anyway"
                    )
                elif (
                    ISSUE_LIST_MARKER_ABSENT not in older_body
                    or marker_branch is None
                    or ISSUE_BODY_MARKER_COMMENT not in marker_branch
                ):
                    fail(
                        f"{label}: the pull-request issue step does not record a matching "
                        "run in a marker comment, so an older clear can close over it"
                    )
                drill_branch = branch_body(
                    pr_run, 'elif [ "$drilled" = \'true\' ]; then'
                )
                if (
                    drill_branch is None
                    or drill_branch.find(ISSUE_READ_RUNS) < 0
                    or drill_branch.find(ISSUE_READ_RUNS) > drill_branch.find(ISSUE_CLOSE)
                    or drill_branch.find(ISSUE_NEWER_REPORT) < 0
                ):
                    fail(
                        f"{label}: the pull-request drill clear closes the issue without "
                        "the pre-close newer-report check, so a drill report that lands "
                        "before the close stays closed"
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
            if "gh issue list" in line
        ]
        allowed = [ISSUE_LOOKUP]
        if (
            audit.get("drill_issue")
            and when == "closes the issue on a pass"
            and name in entry["script"]
        ):
            # The second is the drill title's: the closer looks the real issue up, then the
            # drill's, so a failure drill's issue does not outlive its drill. Key-drift
            # also looks up the matching closed issue after each open miss, so its
            # resolver can still record a newer pass on an issue a pass already closed.
            if audit["workflow"] == KEY_AUDIT_WORKFLOW:
                allowed = [
                    ISSUE_LOOKUP,
                    ISSUE_CLOSED_LOOKUP,
                    ISSUE_LOOKUP,
                    ISSUE_CLOSED_LOOKUP,
                ]
            else:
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

    # Every other step that files an issue under a title variable must find the issue
    # through the lookup pinned for that title. This rule once read only the two steps of
    # the audit's own pair, so main-health's deadline, pull-request and dispatcher steps —
    # which file three more issues — could lose the lookup and file a second issue every
    # run. The title the step passes `--title` is the variable its lookup searched, so that
    # is the line it must carry; a step whose title is not a variable cannot be judged and
    # is named instead.
    covered = {entry["script"] for _, entry in pair}
    for job in jobs.values():
        if not isinstance(job, dict):
            continue
        for step in job.get("steps") or ():
            if not isinstance(step, dict):
                continue
            body = step.get("run")
            if not isinstance(body, str) or body in covered:
                continue
            if "gh issue create" not in body:
                continue
            who = str(step.get("name") or "")
            created = re.search(r'--title\s+"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?"', body)
            if created is None:
                fail(
                    f"{label}: the step {who!r} files an issue and does not take its "
                    "title from a shell variable with `--title \"$NAME\"`"
                )
                continue
            title = created.group(1)
            lookup = issue_lookup(title)
            normalized = " ".join(lookup.split())
            if not any(
                normalized in " ".join(other.split())
                for other in body.splitlines()
            ):
                fail(
                    f"{label}: the step {who!r} files an issue under ${title} and "
                    "has no recognised `ISSUE_LOOKUP` for that title"
                )

    # A pass proves only its own checkout. An older run can finish after a newer one has
    # reported a failure, and a closer that closes there takes the newer report away. An
    # audit whose entry declares `newest` reads the run every body and comment names, and
    # closes only when its own run is the newest. Every step that closes an issue is held
    # to it, not only the pass closer: main-health closes four issues, and a close in any
    # of them can lose a report a newer run wrote.
    # The declaration is mandatory, not opt-in: `check_newest_declarations` fails an entry
    # that declares no `newest`, so the checks below are skipped for no shipped audit.
    newest = audit.get("newest")
    if newest:
        for entry in closers:
            script = entry["script"]
            who = (
                f"the step {entry['name']!r}"
                if entry.get("name")
                else "a step that closes an issue"
            )
            reopens = audit["workflow"] in REOPENING_AUDITS
            checks = close_reopen_problems(script) if reopens else ()
            for problem in [*newest_run_problems(script, newest), *checks]:
                fail(f"{label}: {who} {problem}")
    for entry in reports:
        for problem in reporter_reconcile_problems(entry["script"]):
            who = f"the step {entry['name']!r}" if entry.get("name") else "a step"
            fail(f"{label}: {who} {problem}")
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


def reporter_reconcile_problems(script):
    """Yield problems with a failure reporter's post-write reconciliation."""
    if "gh issue create" not in script:
        return
    if not has_lines(script, ISSUE_RECONCILE_LINES):
        yield (
            "does not define reconcile_issue to reopen a closed issue unless a newer "
            "resolution supersedes every failure report, or to reread after closing it "
            "and reopen when a newer failure appeared"
        )
    lines = script.splitlines()
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not (
            stripped.startswith("gh issue edit ")
            or (
                stripped.startswith("gh issue comment ")
                and (
                    "--body-file" in stripped
                    or "<!-- failure-report:" in stripped
                    or '"$run_marker"' in stripped
                )
            )
        ):
            continue
        following = next(
            (candidate.strip() for candidate in lines[index + 1 :] if candidate.strip()),
            "",
        )
        if following != ISSUE_RECONCILE_CALL:
            yield (
                "writes a failure report without calling reconcile_issue after it, so a "
                "report posted as a pass closes the issue stays on a closed issue"
            )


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
        elif "github.run_id" in group:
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
        elif "github.run_id" in group:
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

    check_newest_declarations()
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
