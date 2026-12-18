#!/usr/bin/env python3
"""Fail when a scheduled audit has not succeeded for more than a day and a half.

`pin-audit.yml`, `ruleset-audit.yml` and `main-health-audit.yml` ask GitHub what it stores
or reports instead of reading the tree — a release tag re-pointed under a commit that
already passed, a stored ruleset edited so a check no longer blocks, a required check that
concluded red on the tip of `main`. Nothing gates on any of them: their runs
are rows in the Actions tab, and a failure reaches a reader through the issue they open,
not through a merge button. That makes their own schedule the one thing that can fail and
report nothing at all. GitHub disables a `schedule` trigger in a public repository after
sixty days without activity, and a scheduled run is dropped whenever the dispatcher skips
its slot, which here is most of them rather than an occasional busy minute; either way the
tab keeps showing the last green run, and a green row from three weeks ago looks exactly
like an audit that ran this morning.

So this asks the Actions API for each audit's last *successful* run and fails when it is
older than `--max-age-hours` (36 by default). The number is a threshold for a reader to act
on, not a line between late and stopped: measured on 2026-12-05, a quarter-hourly cron here
had produced two runs in a day and left thirty-one of the thirty-two slots between them
empty, so a live schedule can be silent for a day and a half and a disabled one cannot be
told from it by age alone. A run is aged from when it concluded rather than when it was
queued, so a run that waited for a runner does not read as stale while it is still the
newest success, and the line names the event that produced it — a `workflow_dispatch`
proves the audit's own code, token and issue path still work, while a `schedule` proves the
cron still fires,
and the difference is worth seeing. The run counted is the newest success *on `main`*,
the branch both triggers fire on: a success on another ref — a pull request's branch, or a
dispatch someone pointed elsewhere — proves that copy runs, not that the audit still runs
where it is watched, and counting it would let a stale `main` read as fresh. A workflow
that has never succeeded on `main` fails as well: no green run is not a fresh one. The
repair applies the same rule to the ref it starts a run on — `main` unless `--ref` says
otherwise — so what it judges and what it dispatches name one branch. So does finding no
`*-audit.yml` at all, because an audit renamed out of that spelling would
otherwise stop being watched and pass by watching nothing.

The nightly `ci.yml` run is the same blind spot one step further out, and this watches it
too. `ci.yml`'s `schedule` is the only run that judges a tip of `main` nothing else
touches — a merge younger than the grace is left to it — so a cron GitHub stops creating
leaves that tip unjudged with every check here still green: the audits' own last successes
stay fresh, and the tip lookup reads the audits' runs at the tip, not this workflow's
schedule. So the newest run `ci.yml`'s `schedule` event created is aged against the same
bound, for the same reason. Any conclusion counts, because the question is whether the
cron fired rather than whether the tree is sound: a red nightly answers it, and that red
is already reported as a required check on the tip. The lookup filters by `event=schedule`
rather than reading the workflow's newest run, because `ci.yml` runs all day on pushes and
pull requests and that would read as a fresh cron forever. A `schedule` that has never
produced a run cannot say whether the cron has not come round yet or GitHub is dropping
it, so it starts as `waiting` rather than red, and the line reports the one thing timing
cannot: whether any scheduled workflow in the repository is firing at all, since GitHub's
scheduler is the repository's. Another workflow's cron firing means the
silence is this workflow's; nothing firing anywhere leaves the question one level out.
That reading only covers the length of the wait, because a `waiting` with no end is a
check that certifies nothing. `NIGHTLY_SINCE` records the moment `ci.yml`'s `schedule`
reached `main`, the daily cron that landed with it and the commit that set that cron, the
cron is read from the workflow itself, and the first slot after that moment is the first
time GitHub could have created the run; the same bound is measured from there, so a
schedule that has had a slot and then the bound past it and has still produced nothing
fails. Recording the cron beside the moment is what makes that moment a date for a
trigger: a daily cron moved without its moment re-recorded fails the run, as a moved
`SCHEDULE_SINCE` entry does, instead of aging the wait from a start that landed with a
different hour. Recording the commit is what makes the moment itself checkable:
`Tools/test_check_audit_runs.py` reads that commit's own committer date and the history
that set the cron, so a date typed a minute out is a failure rather than a wait that ends
a minute early. That is two opportunities missed rather than the first one
accusing a cron on the day it arrives, and it is generous because the scheduler here is
sparse rather than slow: every cron added to this repository had its first slot skipped and
its first run arrive between ten and forty hours after the file landed, and one that has
started keeps skipping most of its slots, which is what GitHub documents — a `schedule` is
best effort, has no upper bound on its delay, and a dropped occurrence leaves no row at
all. Either way the first run the cron creates is judged like any other.

The weekly `codeql.yml` scan is watched for a different reason, one step further out. Its
`schedule` is not the only run that judges `main`: every push and pull request scans the
change, and a hand dispatch scans it too, so a cron GitHub stops creating runs for leaves
nothing unjudged. What it leaves is the tree unscanned against CodeQL's current queries and
advisory data, which no other run here does, and that failure is silent — a red scan opens
no issue, and the Security tab keeps the last upload either way. So the workflow's newest
*success* on the judged ref is aged against the longest slot its own cron allows plus a day,
whatever event created it: a dispatch reads the same code against the same queries and
advisory data as the run a cron starts, so a dispatch is a repair here, while a scan that
failed is not a success and does not clear the line. What that gives up is the proof that
the cron itself fires, since a successful push run is fresh too; the press below still reads
the newest run the `schedule` created, whatever it concluded, and starts the workflow when
that is past the bound, so the cron's own question is reported there. The bound is read from the cron in `codeql.yml` rather than written beside it: the
shipped `37 21 * * 5` is a week, so the bound is eight days, and an edit that made that cron
daily would move the bound to two days with it. That is the difference between a watch that
follows the schedule and one that certifies a cadence nobody checked. `--max-age-hours`
does not move it, since that flag is the audits' daily threshold.

Which workflows are watched is read from the tree, from the `schedule:` trigger itself
rather than from a list here: every workflow that carries one is judged, and `macos.yml`
and `security-scan.yml` are watched today only because of that. Each is judged by the
question its own file raises — the audits by their last success on `main`, `ci.yml` by the
nightly run that judges the tip, `codeql.yml` by its newest success of any trigger, and any other by the
newest run its `schedule` created, aged against the longest slot its cron allows plus a
day (`SCHEDULE_SLACK_HOURS`). A cron this cannot read a bound from — a day of the month or
a month in the schedule, or a day of the week it cannot parse — fails instead of being
guessed at, because a bound invented for a shape nobody checked is a schedule watched by
nothing.

Every one of those schedules is also aged from a recorded start, as the nightly is from
`NIGHTLY_SINCE`: each `SCHEDULE_SINCE` entry holds the moment a `schedule:` reached `main`,
the cron that landed with it and the commit that set that cron, the first slot of that cron
is read forward from the moment, and a cron that has produced nothing by that slot plus the
bound fails rather than sitting in `waiting` for good. The moment and the cron are one entry
because the wait means
something only while both describe the same trigger, so a cron edited without its moment
re-recorded fails the run instead of being aged from a start that landed with a different
one. That entry can also be written without a date at all — `(None, cron, None)` — and then
the newest commit whose parsed `schedule:` gained that cron dates the wait, by its own
committer date read from the checkout's history. That is what keeps a cron change landable:
the commit that sets a new cron is the one the merge creates, so it does not exist while the
change is written and a squash merge names it something else again, which is a claim no pull
request can write. A derived entry is no weaker than a pinned one — nothing about its date
can be typed, a pinned one is still held to its commit's own date and to the history that set
its cron, and a checkout whose history cannot answer leaves the wait unstarted rather than
aging a cron from a guess.
A scheduled workflow with no record fails at once, because an absence nothing can age
is a schedule nobody watches. A minute field this does not evaluate — `*`, a range, a list
or a step — falls back to one full period, so a shape the bound reader accepts cannot leave
the wait unjudged either. `Tools/check-workflows.py` still holds the audits' and
`codeql.yml`'s triggers, their token and their issue, and `Tools/test_check_audit_runs.py`
holds the derived set to the files, so a cron that lands on a workflow with no watch of its
own is judged on the next run rather than never.

What a cron has produced is a reading here rather than a sentence repeated in the docs. The
header of `main-health-audit.yml` states it once, dated, and every other place that explains
the trigger says only what a merge does; this prints the count on every judged run: for
each audit, how many of its runs were created by `schedule`, asked with `event=schedule`. A
number written in prose goes wrong the first time a scheduled run arrives, which this
repository's did on 2026-12-04, while a number asked here is the answer as of this run. It
is a record and not a judgment, so an answer that cannot be read is printed and does not
fail the run, and a scheduled run appearing is not a failure at all.

A last success is not the whole story, because the run a *merge* creates is the other
half. Each audit carries a push-to-`main` trigger, and the merge is what keeps it fresh
where a cron never fires; but GitHub creates no run at all for a commit whose message
carries the skip token, so a squash merge can land with none of the five asked and
nothing in the Actions tab to say so. The newest success cannot see that: the success
from before the merge is still a day and a half young. So this also reads the tip of
`main` and asks each audit for a run at it — any event, because a hand dispatch at that
tip audits the same state a push there would have — and fails when there is none.

That judges the *tip* rather than a window of commits, and the reason is the repair. A
run cannot be created for an old commit after the fact: the only thing that can cover one
is a later run, and once that exists the gap is covered, since the audits read GitHub's
current state rather than the commit. What is still open is the tip a skipped merge left
behind, and dispatching the five audits at it closes that. The run that is *itself* that
push is not judged: `GITHUB_SHA` names the tip and the five runs are still being created
for it, so reading the API first would call a merge skipped for finishing second. Neither
is a tag build, which here means `release.yml` calling `ci.yml`: a called workflow gets
its caller's event and ref, so `release.yml`'s tag push arrives looking like a push, and
only `GITHUB_REF` says the commit being released is not `main`'s tip. So the tip is
judged from a branch head or a pull request — a dispatch on `main`, a later push, a pull
request — which are the runs that would report a merge nothing was created for. And the
`--dispatch-stale` mode below does not judge it either: that mode repairs a stale audit,
and a missing run at the tip is not something it can dispatch, so failing it there would
report a fault with no repair on that path.

The audit a change *adds* is the one case this cannot judge, and judging it is a fault
about the change rather than about `main`. A workflow that is only in the tree under review
has no success on `main` to age and no run at the tip to find, so the pull request adding it
could never pass this step: the merge landing it is what creates its first run. So one
lookup asks GitHub whether the workflow file is on `main` at all. It is asked at the commit
this run judges, so an answer read at an earlier tip cannot excuse a tip that carries the
file, and only for an audit with no success on `main` at all: one that has succeeded before
and has no run at this tip is the merge this exists to report, even when its file has since
left the branch. A 404 says the file is not at that commit, and the audit is `waiting`
instead: the line says the merge landing it creates its first run and this check judges it
from then on. A workflow that has run on `main` before is not excused that way even with no
file there, because GitHub dispatches it there whatever the default branch carries: one
more lookup asks whether it has, and a red run on `main` is judged rather than waited on.
An answer that cannot be read is no answer, so an outage cannot turn a silent audit into a
waiting one, and the order of requests is unchanged for a repository whose audits all run.
When the success history that decides whether the file matters cannot be read, a tip with no
run for the audit is `unknown` rather than red, unless the file is at the tip: an unreadable
answer is never a failure.

A failing judgment is read twice: if `main` advanced between reading its tip and reading
the audits' runs there, the newer commit's run is the one that covers the merge, so the
tip is read again and judged once more before this fails. That is one request more, and
only on the path that was about to report a merge; if that second read cannot be
answered, the audits are `unknown` rather than red, for the same reason every other
unanswerable request is.

A stale `Pin audit` on `main` has one pull-request exception: a rollback pull request can
remove the bad pin, but it cannot refresh `main` before it merges. On a pull request with a
head commit, a base commit and a number, this accepts a successful `Pin review` run for
that pull request and head only when its pin check step concluded `success`, the base and
triggering pull request number recorded in a step name match, and that base is still the
tip of `main`. The exception is withdrawn if the tip read later in the run has moved or
cannot be read. A review still in flight is read for a bounded time first. A skipped pin
check, an older base, a moved base, an answer that cannot establish the marker, or a
failed lookup still fails. The exception needs an earlier success on `main`, because
an audit that never succeeded is not a stale rollback case. The merge's push then runs
`Pin audit` on the repaired tree.

A merge that landed a moment ago is the other way this can be wrong about itself. GitHub
writes the five audit runs a moment after the push that triggers them, and another
`Validate` can read the new tip in the gap before those rows exist: the commit is real but
its runs are not written yet, and failing there would be this check racing GitHub. So the
tip's own committer date is read, and a merge younger than `--grace-minutes` (5 by
default) is not judged: the commit does not move, so a later run judges the same tip with
the runs then present, and a merge that really was skipped is caught then rather than
never. `Validate` also runs on a daily schedule on `main`, held there by
`Tools/check-workflows.py`, so a repository that sees no other activity still judges a
quiet tip the next morning, hours after the merge and with the audit runs long written;
at that age the grace does not apply. The bound is
measured again if the tip moves while a failure is being confirmed, so a merge that lands
during the check is left the same way, and a tip whose committer date is ahead of the clock
counts as no age at all, so skew cannot hold it unjudged. Its age is taken from the commit
rather than the branch's `pushed_at`, because it is the merge's own age that says whether
its runs have had time to appear.

The request itself is not a verdict. A refused, unreachable or unreadable answer is printed
as `unknown` and does not fail the run, which is the opposite of the other checks on
purpose: this runs inside `Validate`, which is required on `main`, and a merge must not be
blocked by an outage in the API that reports on the audits when nothing in the change is
wrong. A stale date is something the API said; no answer is not.

`GITHUB_TOKEN` lifts the unauthenticated quota, which is 60 requests an hour per address;
this makes seventeen — the tip of `main`, then per audit its newest success, the count of
the runs `schedule` created and its run at the tip, filtered by that tip's sha rather than
listed and scanned so a page of newer runs cannot hide it, plus one for the nightly, one
for the weekly scan's newest success and one for each other scheduled workflow (`macos.yml`
and `security-scan.yml` today) — on each of the two `Validate` legs, plus one more when a
failure is being confirmed, one when that confirmation cannot read the success history it
would excuse the audit with, one per audit the file lookup says `main` does not carry, and
one for the repository's other scheduled runs while the nightly's `schedule` has never
produced one. `--dispatch-stale` skips the counts, the
nightly and the tip, and it reads a schedule's
newest run to start the workflow behind it rather than to age or count it. Its own
requests are two per audit — its last success, then the runs already on their way to the
ref — one for each scheduled workflow it judges beside them (`codeql.yml` and every other
one the tree schedules), and up to `STARTED_TRIES` more for each run it starts, reading for
the run that dispatch created. A press whose
bound is below this script's own reads every audit's last success before it starts
anything, and one that is already stale refuses the press there — those reads are the
loop's own, kept and reused rather than asked twice.

`--dispatch-stale` is the repair, and it is deliberately not part of `Validate`. Starting
a run is `actions: write`, and `ci.yml` is required on every pull request and runs for any
branch anyone pushes, so that job keeps `actions: read`: enough to notice a stale audit,
not enough to start one with the token of a required check. This mode is run by
`dispatch-stale-audits.yml`, on a hand dispatch, and nothing else calls it. A stale audit
is judged and dispatched on `--ref` (`main` by default) unless a run of it is already
queued or working on that same ref: a second run would conclude as well, and no audit
carries a `concurrency:` group to stop it, so both would comment on the one issue that
records how long a fault lasted. A run on another ref is not that run — it would leave
this one stale while the lookup read as taken — so the lookup is filtered by the ref as
well. A refused dispatch fails the run, since that is the one outcome this mode exists to
prevent; a request that cannot be answered is still `unknown` and passes, with nothing
dispatched, because an outage in the API is not a stale audit. A press with a bound below
this script's own — `--max-age-hours 0`, the drill that reaches the dedupe lookup and the
dispatch POST on a tree whose audits are all fresh — is refused outright, before anything
is started, when an audit is already past the default bound: starting it would make that
press's run its newest success, and the finding this script exists to report, a cron that
has stopped, would be spent for the next day and a half. The runs cannot be told apart
afterwards: a drill's audit run and a repair's are the same `workflow_dispatch` of the same
workflow on the same ref by the same bot, and the inputs a dispatch carries are not on the
run it creates, so leaving the drill's rows out of the last-success lookup would need a
`run-name` in each of the five audits naming an input the dispatcher passes — every run's
name on GitHub changed, and a rule over three more workflows, to hide one press's rows.
The drill therefore runs only on a tree the watchdog calls fresh, and the default bound is
what repairs one it does not. Each audit a press does start is
printed with the address of the run it created, because a press's log is the record of what
it actually started and a count alone leaves the reader to find each run among the audits'
rows. The dispatch's answer is a 204 with no body, so that run is read from the listing
after it — the newest of the workflow's dispatch runs on the ref whose id is past every id
the lookup before the dispatch showed, since GitHub numbers runs upwards — and read for a
few times, because GitHub writes it a moment after the answer. A run still not named is
said so without failing the press: the dispatch succeeded, and this only reports where it
went. The audit a press leaves alone, because one of its runs is already on its way to
that ref, is printed with every such run's address too, read from the lookup that found
them and by the same rule, and with the states they are in on that ref: which runs held the
dispatch is what tells a reader whether the fault was already going to be reported or the
repair was skipped, and a run queued behind a working one would otherwise go unmentioned.
It carries the finding that made it stale as well — the age of its last success, the moment
that is measured from and the bound it passed — since a press that leaves an audit alone is
the only record of that fault until the next one. The summary it ends with names the ref
first, because everything counted after it is counted on that ref, and it counts a held
audit apart from what is left stale. Every line this mode prints is appended to the run's
step summary as well, because a hand dispatch's log is read by whoever pressed it and the
page of the run it created is what a reader finds afterwards, a press that refused to
start anything included. The stale line itself names this workflow, so a reader who
reaches it from the required check is handed the repair rather than an instruction to
dispatch something by hand and work out which file that means.

A red line from `macos.yml`, `security-scan.yml` or `codeql.yml` was that same report with
no repair behind it: this mode started the five audits and nothing else, so a schedule one
of those lines reported could only be cleared from the Actions tab. So the press judges
those too — `codeql.yml`'s weekly scan and every other workflow the tree schedules, which is
`other_scheduled()` rather than a list, so a cron that lands tomorrow is here without a name
being added — each by the question its own line asks: the newest run its `schedule` created,
whatever it concluded, against the longest slot its cron allows plus a day. One the file
starts by hand (a `workflow_dispatch` under its `on:`, read from the file) is dispatched on
`--ref` like an audit, with the same lookup for a run already on its way; one without that
trigger fails the press and says so, because that red line really can only be cleared in the
Actions tab. What none of these dispatches can do is make a cron fire: the run one starts is
created by `workflow_dispatch` and the age that failed is read from `schedule` runs, so the
press counts these as started rather than fresh and every line for one says the cron's
question is still open. `ci.yml` stays out of the set: the press does not judge the tip of
`main`, and the nightly's line is that watch's own failure rather than a workflow this mode
starts. A schedule that has never produced a run past the wait its own record computes is
started the same way, with the same caveat; one with no record is not started at all,
because nothing says whether its cron is dropping runs or has not come round.

Usage:
    python Tools/check-audit-runs.py [--repo owner/name] [--max-age-hours 36]
                                    [--grace-minutes 5]
    python Tools/check-audit-runs.py --dispatch-stale [--ref main]
"""

import argparse
import json
import os
import re
import subprocess
import sys
import math
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
# The spelling every scheduled audit in this repository uses. A workflow renamed out of it
# stops being watched, which is why finding none is a failure of its own rather than a
# quiet pass over an empty list.
AUDIT = "*-audit.y*ml"
# The branch whose merges each audit's push trigger is meant to run for.
MAIN = "main"
# The trigger whose record the documentation points at instead of dating it in every file:
# how many runs it created is asked of the API and printed on every run.
SCHEDULE = "schedule"
# Most slots here are skipped rather than an occasional one, so a day and a half of silence
# is the first worth reporting rather than the point a stopped cron is told apart.
MAX_AGE_HOURS = 36.0
# The workflow whose own daily `schedule` is the run that judges a tip of `main` nothing
# else touches. `Tools/check-workflows.py` holds that cron on this file, and
# `Tools/test_check_audit_runs.py` holds this name to the workflow the rules name their
# required checks in, so the two cannot part.
NIGHTLY_WORKFLOW = "ci.yml"
# When `ci.yml`'s `schedule` reached `main`, and the daily cron that landed with it (the
# merge of #109). A `schedule` that has never produced a run is only decidable
# against a start: a cron added a moment ago and one GitHub has stopped creating runs for
# look the same in the run list, and without a recorded start the first would read as the
# second's failure forever — or, as `waiting`, as nothing at all forever. This is the day,
# not the slot: the first slot is read forward from it with the cron the workflow carries
# now, so a schedule moved to another hour moves its own first opportunity with it. The
# cron is recorded beside the moment for the reason `SCHEDULE_SINCE`'s entries are: the pair
# names one trigger, and `nightly_drift` fails the run when the workflow carries another
# rather than aging from a start that landed with a different hour. The commit is the third
# element for the reason it is there too: the moment is a date only if that commit's own
# committer date says so, and `Tools/test_check_audit_runs.py` reads both, so a hand-typed
# date is a pinned claim rather than the one number nothing checked. The commit is spelled
# out in full rather than shortened: a prefix names it only while no other object in the
# checkout shares it, and the checkout that reads this is whatever history CI fetched. The
# moment and the commit are written together or not at all: an entry of `(None, cron, None)`
# names only the cron, and the newest commit whose `schedule:` gained it dates it by its own
# committer date, read from history by `arrival` — the spelling a moved cron is recorded in,
# since the commit that sets a new one is the one the merge creates.
# Updated when the schedule is removed and re-added or its cron moved.
NIGHTLY_SINCE = (
    "2026-12-04T10:02:30Z",
    "23 5 * * *",
    "1c3e6bedf6bef2aae063afadce56e585b95e3210",
)
# When each other schedule reached `main`, the record `NIGHTLY_SINCE` keeps for the
# nightly, one per file because the tree's schedules come and go independently. Each entry
# is the moment, the cron that landed with it and the commit that set that cron: the moment
# in UTC, beside the `- cron:` line the commit added, found by comparing the `schedule:`
# block each commit that touched the file declares with the one before it — the newest
# commit whose schedule gained this cron is the one that set it, so a comment quoting the
# cron is not, and neither is text of another cron this one happens to sit inside. The day
# a file landed is not that day for a workflow scheduled later, and a start that predates
# its cron would end the wait at once; a cron that moved afterwards moves the moment with
# it, because the moment dates the cron the entry names and nothing else. The three are one
# entry rather than three that can disagree, because the wait a schedule with no run is
# given is the first slot of that cron read forward from that moment: an edit that changes
# the cron without re-recording the moment leaves nothing the wait can be measured from, so
# `record_drift` fails it, and a moment that is not the recorded commit's own committer date,
# or a commit that did not set that cron, fails `Tools/test_check_audit_runs.py` — which is
# what keeps a hand-typed date from being the one thing nothing checks. An entry may also
# name only the cron, writing no moment and no commit: `arrival` then finds the newest commit
# whose `schedule:` gained that cron and reads that commit's own committer date, which is how
# a cron moved by a squash merge is recorded without naming a commit that does not exist yet.
# Updated when a
# schedule is removed and re-added or its cron changed, and a scheduled workflow with no
# entry here fails rather than waits: an absence nothing can age is a schedule watched by
# nothing.
SCHEDULE_SINCE = {
    # The commit whose CodeQL workflow carried this cron from its first commit.
    "codeql.yml": (
        "2026-11-22T08:43:44Z",
        "37 21 * * 5",
        "ceb48bd56b11aa793ec6c900cb02d4eb1c056f24",
    ),
    # The commit that moved the macOS checks out of the release gate onto a schedule.
    "macos.yml": (
        "2026-12-03T01:51:16Z",
        "17 5 * * *",
        "7b7b7cc6ddaf03feafafbf1f4872be49aaa027d2",
    ),
    # The commit that set the weekly cron this entry names: the file landed a day earlier on
    # a daily one, so its moment is the move rather than the file's first commit.
    "security-scan.yml": (
        "2026-06-18T20:15:30Z",
        "0 2 * * 0",
        "4706cc090acd06c594929750b560a6d89d98182d",
    ),
}
# The weekly CodeQL scan. Its `schedule` is not the only run of that workflow — every push,
# pull request and hand dispatch runs it — but it is the only one that re-reads unchanged
# code against CodeQL's current queries and advisory data, and a red one opens no issue, so a
# tree that has gone unscanned is reported nowhere else. The run aged is that workflow's
# newest success on the judged ref, whatever event created it, so a dispatch clears the line
# and the cron's own firing is left to the press. A removed `schedule` leaves this watch
# nothing to age, which is why `Tools/check-workflows.py` holds it to a cron that fires at
# least weekly.
CODEQL_WORKFLOW = "codeql.yml"
# The pin audit and the pull-request review that runs the same pin checks on a candidate
# tree. A rollback pull request that removes a bad pin makes Pin audit stale on `main` and
# cannot refresh `main` before it merges; a passing Pin review on that pull request's head
# and current base is the proof that the merged tree passes, so the merge can land and
# refresh `main`.
PIN_AUDIT = "pin-audit.yml"
PIN_REVIEW = "pin-review.yml"
# The Pin review workflow and the checker script it runs. Both files make up the evidence
# that waives a stale Pin audit: a pull request that changes either can change what the
# run reports, so the rollback exception trusts only their unchanged contents at the base
# and head.
PIN_REVIEW_TRUSTED = (
    f".github/workflows/{PIN_REVIEW}",
    "Tools/check-pins.py",
)
# The Pin review step that runs the pin check. A run of the review passes on every pull
# request, and its pin step is skipped unless the change touches a workflow, so a green run
# alone proves nothing about the pins the merge leaves. The rollback exception reads this
# step's own conclusion, and a rename fails closed by no longer matching it.
PIN_CHECK_STEP = "Audit every pin against its release"
# The Pin review step whose name carries the pull request base commit and number. GitHub
# resolves the expressions in the displayed step name, so the jobs API records the base
# and pull request the run checked out; the run object's nested pull-request refs follow
# the current PR instead.
PIN_BASE_PREFIX = "Pin review base "
PIN_BASE_STEP = re.compile(r"Pin review base ([0-9a-f]{40}) for PR ([1-9]\d*)")
# How many times the rollback lookup reads an active Pin review run and how long between
# reads. Validate can reach the lookup before Pin review finishes; twelve reads cover
# about a minute, bounded so a review that never finishes still refuses the exception.
PIN_REVIEW_TRIES = 12
PIN_REVIEW_PAUSE = 5.0
PIN_REVIEW_ACTIVE = ("queued", "in_progress", "waiting", "requested", "pending")
# Per-run outcomes that are not an accept or refuse decision.
PIN_REVIEW_SKIP = "skip"
PIN_REVIEW_WAIT = "wait"
# How much later than its own cron a delivered slot may be before the run is called
# missing: a day. Measured here, a slot arrives hours late at best — the weekly scan's two
# runs came 5h53m and 5h25m after their Friday — and a whole dropped slot of a daily cron
# costs a day, so this still fails one the dispatcher skipped outright. It is deliberately
# not `MAX_AGE_HOURS`, which is the audits' own threshold and a flag a press may lower.
SCHEDULE_SLACK_HOURS = 24.0
# How this file reads a workflow's `schedule:` block: the key on its own line, then the
# `- cron:` entries under it. PyYAML is not imported here — this runs inside a required job
# and in a dispatch, with nothing installed — so the block is text, ended by the first line
# that is not indented under the key. A `cron:` in a `run:` block is not a schedule.
SCHEDULE_KEY = re.compile(r"^(\s*)schedule:\s*(?:#.*)?$", re.MULTILINE)
CRON_ENTRY = re.compile(r"^\s*-\s*cron:\s*['\"]?([^'\"\n#]+?)['\"]?\s*(?:#.*)?$")
# A workflow's `on:` block and the `workflow_dispatch` key under it, which is what decides
# whether the press can start it at all. Read as text for the same reason as the schedule:
# nothing is installed in a required job or a dispatch. A `workflow_dispatch:` written in a
# comment or inside a `run:` block is not a trigger, and the trigger list named on the key's
# own line (`on: [push, workflow_dispatch]`) is the other shape a workflow may use.
ON_KEY = re.compile(r"^(\s*)on:\s*(?:#.*)?$", re.MULTILINE)
ON_INLINE = re.compile(r"^\s*on:\s*([^#\n]+?)\s*(?:#.*)?$", re.MULTILINE)
DISPATCH_KEY = re.compile(r"^\s*workflow_dispatch:\s*(?:#.*)?$")
# `0` and `7` are both Sunday, and a name may be spelled out; anything else is refused.
WEEKDAYS = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}
# A daily cron, as this file reads it out of the workflow: a minute, an hour and `* * *`.
# `Tools/check-workflows.py` is what holds `ci.yml`'s schedule to firing every day.
DAILY_CRON = re.compile(r"-\s*cron:\s*['\"](\d{1,2})\s+(\d{1,2})\s+\*\s+\*\s+\*['\"]")
# How old a tip of `main` has to be before a run missing at it is meant. GitHub creates
# the audit runs just after the push that triggers them, and another `Validate` can read
# the new tip in the gap before those rows exist; five minutes is far longer than that
# takes and short enough that the next run still judges the same commit.
GRACE_MINUTES = 5.0
# The shape GitHub writes both timestamps in.
STAMP = "%Y-%m-%dT%H:%M:%SZ"
# Where GitHub hands a step a file whose Markdown it shows on the run's own page. A hand
# dispatch is read in its log by whoever pressed it and by whoever finds the run afterwards;
# this is the half of that record which outlives the log.
STEP_SUMMARY = "GITHUB_STEP_SUMMARY"
# How many times the listing is read for the run a dispatch started, and how long between
# reads. GitHub writes that run a moment after the dispatch answers, so the first read
# usually finds it and the rest cover a slower write than that; four reads is a few
# seconds of waiting, which a hand dispatch can afford and a required check could not.
STARTED_TRIES = 4
STARTED_PAUSE = 2.0


def audits(directory=WORKFLOWS):
    """Every workflow file named as a scheduled audit, in name order."""
    return sorted(path.name for path in Path(directory).glob(AUDIT))


def crons_in(text):
    """The crons a workflow's own `schedule:` block declares, in order.

    Found by its key and ended by the first line that is not indented under it, so a
    `cron:` written inside a `run:` block, or in a comment, is not read as a schedule.
    A comment is not a key either, so a `#` line at any indentation leaves the block open:
    read as the first unindented line it ended the schedule before its entries, and a pin
    was judged against a workflow with no cron where the file declared one.
    """
    lines = text.splitlines()
    for index, line in enumerate(lines):
        key = SCHEDULE_KEY.match(line)
        if key is None:
            continue
        indent = len(key.group(1))
        crons = []
        for following in lines[index + 1 :]:
            stripped = following.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if len(following) - len(following.lstrip()) <= indent:
                break
            entry = CRON_ENTRY.match(following)
            if entry is not None:
                crons.append(entry.group(1).strip())
        return crons
    return []


def spelled(entry):
    """(moment, cron, commit) for a record, with the halves it leaves out as None.

    An entry is written either with all three — the moment a `schedule:` reached `main`,
    the cron that landed with it and the commit that set it — or with the moment and the
    commit both None, which names only the cron and leaves its date to the commit that
    carried it, read from the checkout's history when the wait is measured. A half-written
    one is neither claim, and `record_problem` is what fails it.
    """
    moment = entry[0] if len(entry) > 0 else None
    cron = entry[1] if len(entry) > 1 else None
    commit = entry[2] if len(entry) > 2 else None
    return moment, cron, commit


def git_out(*args, root=ROOT):
    """What one git command printed, or None when it could not answer at all.

    A checkout this cannot read is not evidence about a schedule: every caller treats None
    as no answer and leaves the wait unstarted rather than aging a cron from a moment
    nobody read. `--no-pager` because a caller inside `Validate` has no terminal, and
    stderr is dropped for the same reason: what is wanted here is a sha and a date, or
    nothing.
    """
    try:
        done = subprocess.run(
            ["git", "--no-pager", *args],
            cwd=str(root),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            encoding="utf-8",
            check=False,
        )
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def schedule_at(commit, name, root=ROOT):
    """The `schedule:` crons one workflow declares at one commit, or None when unreadable.

    Parsed with `crons_in` rather than matched as text, so a cron quoted in a comment or
    printed by a step is not an arrival, and spacing is collapsed so `0  9 * * *` and
    `0 9 * * *` are one schedule. An empty list is a commit that can be read and does not
    carry the file — a branch that deleted the workflow declares no cron there — while
    None is a revision git cannot read at all. `cat-file` separates the two before `show`
    is asked for contents, because `show` fails the same way for a missing path and a
    missing object.
    """
    if git_out("cat-file", "-e", f"{commit}^{{commit}}", root=root) is None:
        return None
    shown = git_out("show", f"{commit}:.github/workflows/{name}", root=root)
    if shown is None:
        return []
    return [" ".join(cron.split()) for cron in crons_in(shown)]


def committer_date(body):
    """The UTC moment a commit object's `committer` line dates, or None.

    Read from the object's own header rather than from a `--format` of `git show`: the
    header is one line per fact and ends at the first blank line, so a commit message that
    quotes a `committer` line is not read as the date, and a date this cannot read is a
    missing object rather than a shape it did not expect.
    """
    for line in body.splitlines():
        if not line.strip():
            break
        if line.startswith("committer "):
            try:
                return datetime.fromtimestamp(int(line.split()[-2]), timezone.utc)
            except (IndexError, ValueError, OSError, OverflowError):
                return None
    return None


def arrival(name, cron, root=ROOT):
    """(full sha, moment) of the commit that put `cron` on the first-parent line, or None.

    This is the date a record written without a moment is aged from, and it is why a cron
    can be moved at all: the commit that sets a new cron is the one the merge creates, so
    no record can name it while the change is written, but it is in the history the branch
    is checked in — as the branch's own commit before the merge and as the squash commit
    after it.

    The walk follows first parents, because a side branch's cron change that never reached
    the checked line — changed and restored before integration — is not where the active
    schedule started. A commit that gained the cron over its first parent is the setter,
    unless it is a merge whose other parent already carried the cron and whose branch set
    it: that is ordinary integration, and the branch commit is the one that set the cron.
    When no branch commit set it, the value came from the shared ancestor, so the merge
    that put it back is the setter. A commit that can be read without the workflow declares
    no cron there; an unreadable revision is no date at all.

    None when the history cannot be read, or when no commit carries the cron — including
    every commit in a shallow checkout, whose oldest row has its parent outside the clone:
    the cron may have arrived before that boundary, so reading the boundary as the arrival
    would date the wait from a commit that did not set it.
    """
    shallow = git_out("rev-parse", "--is-shallow-repository", root=root)
    if shallow is None or shallow.strip() == "true":
        return None
    wanted = " ".join(cron.split())
    tip = git_out("rev-parse", "--verify", "HEAD^{commit}", root=root)
    if tip is None or not tip.strip():
        return None

    def dated(row):
        body = git_out("cat-file", "commit", row, root=root)
        moment = committer_date(body) if body is not None else None
        return (row, moment) if moment is not None else None

    def branch_setter(first, second):
        """(newest branch commit that set the cron, unreadable) reachable only from
        second."""
        rows = git_out(
            "log",
            "--format=%H",
            second,
            f"^{first}",
            "--",
            f".github/workflows/{name}",
            root=root,
        )
        if rows is None:
            return None, True
        for row in rows.split():
            here = schedule_at(row, name, root)
            if here is None:
                return None, True
            if wanted not in here:
                continue
            parents = git_out("rev-list", "--parents", "-n", "1", row, root=root)
            if parents is None:
                return None, True
            fields = parents.split()
            if len(fields) > 1:
                before = schedule_at(fields[1], name, root)
                if before is None:
                    return None, True
                if wanted in before:
                    continue
            return row, False
        return None, False

    current = tip.strip()
    while True:
        here = schedule_at(current, name, root)
        if here is None:
            return None
        parents = git_out("rev-list", "--parents", "-n", "1", current, root=root)
        if parents is None:
            return None
        fields = parents.split()
        if wanted in here:
            if len(fields) == 1:
                return dated(current)
            before = schedule_at(fields[1], name, root)
            if before is None:
                return None
            if wanted not in before:
                for other in fields[2:]:
                    carried = schedule_at(other, name, root)
                    if carried is None:
                        return None
                    if wanted in carried:
                        setter, unreadable = branch_setter(fields[1], other)
                        if unreadable:
                            return None
                        if setter is not None:
                            return dated(setter)
                return dated(current)
        if len(fields) == 1:
            return None
        current = fields[1]


def scheduled_workflows(directory=WORKFLOWS):
    """{workflow name: crons} for every workflow in the tree with a `schedule:` trigger.

    Read from the files rather than written down here, which is the difference between a
    cron that is judged and one nobody aged: `macos.yml`'s daily macOS checks and
    `security-scan.yml`'s weekly scan are watched because they carry a `schedule:`, not
    because their names were added to a list, and a cron that lands on a third file is
    watched on the next run.
    """
    found = {}
    for path in sorted(Path(directory).glob("*.y*ml")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if not SCHEDULE_KEY.search(text):
            continue
        found[path.name] = crons_in(text)
    return found


def other_scheduled(scheduled):
    """The scheduled workflows with no watch of their own, in name order.

    `scheduled` is what `scheduled_workflows()` read. The audits are judged by their last
    success, `ci.yml` by its nightly run and `codeql.yml` by its weekly scan, so what is
    left is everything else: one line each, aged against its own cron.
    """
    named = set(audits())
    return sorted(
        name
        for name in scheduled
        if name not in named and name not in (NIGHTLY_WORKFLOW, CODEQL_WORKFLOW)
    )


def dispatchable(name, directory=WORKFLOWS):
    """Whether GitHub can start this workflow by hand: a `workflow_dispatch` under `on:`.

    The press can only start what the file lets a hand start, so this is read from the
    workflow it would dispatch — the same text scan as `crons_in`, because nothing is
    installed in the required job or in the press. A `workflow_dispatch:` written in a
    comment or inside a `run:` block is not a trigger: the block ends at the first line
    that is not indented under `on:`. A workflow may also name its triggers on the key's
    own line (`on: [push, workflow_dispatch]`), which is read there. A file that cannot be
    read returns False, and the caller prints that it cannot be started rather than
    attempting a dispatch GitHub would refuse.
    """
    try:
        text = (Path(directory) / name).read_text(encoding="utf-8")
    except OSError:
        return False
    lines = text.splitlines()
    for index, line in enumerate(lines):
        key = ON_KEY.match(line)
        if key is None:
            continue
        indent = len(key.group(1))
        for following in lines[index + 1 :]:
            stripped = following.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if len(following) - len(following.lstrip()) <= indent:
                break
            if DISPATCH_KEY.match(following) is not None:
                return True
        return False
    single = ON_INLINE.search(text)
    if single is None:
        return False
    names = single.group(1).strip().strip("[]").split(",")
    return any(part.strip().strip("'\"") == "workflow_dispatch" for part in names)


def newest_run(body):
    """The run the API answered as its newest, or None when it carries none.

    Every caller asks for one run — `status=success` for an audit's last success,
    `event=schedule` for a cron's own fire, on the nightly or the weekly scan — so the first
    entry is the one to read. `total_count` is not trusted on its own: a body that says 0
    while carrying a run would otherwise read as a workflow that has never run.
    """
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list) or not runs:
        return None
    first = runs[0]
    return first if isinstance(first, dict) else None


def newest_success(body):
    """The newest run a `branch=main&status=success&per_page=1` lookup answered, or None.

    The same read as `newest_run`, named for the question its caller asks: an audit's age
    is measured from its last success, where a cron's own is measured from the newest run
    its `schedule` created, whatever conclusion that run reached.
    """
    return newest_run(body)


def stamp_of(value):
    """A GitHub timestamp as a UTC moment, or None when it is not one."""
    if isinstance(value, str):
        try:
            return datetime.strptime(value, STAMP).replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def moment_of(run):
    """When a run concluded, or None when neither stamp can be read.

    `updated_at` is when the run finished, which is what makes it a success; `created_at`
    is when its trigger fired. A run that waited hours for a runner would age from the
    wrong end of its own life if only the second were read, so the first is preferred and
    the second is the fallback for an answer that omits it.
    """
    return stamp_of(run.get("updated_at")) or stamp_of(run.get("created_at"))


def verdict(name, run, now, bound):
    """(state, message) for one audit: True fresh, False not, None nothing is known.

    The bound is exclusive — a run exactly `bound` hours old still counts — so the flag
    is the first age that fails and a test can pin both sides of it. The event is named
    when the answer carries one: a dispatch and a schedule both prove the workflow runs,
    and only the second proves the cron still fires. The repair is named as the workflow
    that performs it rather than as a hand dispatch the reader has to find: the required
    job that prints this holds `actions: read`, so the file it names is the only thing in
    front of a reader that can start the missing run.
    """
    if run is None:
        return False, (
            f"{name} has no successful run at all, so nothing it audits has ever been "
            "confirmed"
        )
    moment = moment_of(run)
    if moment is None:
        return None, (
            f"{name}: the run the API returned carries no readable date, so its age is "
            "unknown"
        )
    event = run.get("event")
    by = f", by {event}" if isinstance(event, str) and event else ""
    age = (now - moment).total_seconds() / 3600.0
    stamp = moment.strftime(STAMP)
    if age > bound:
        return False, (
            f"{name} last succeeded {age:.1f}h ago ({stamp}{by}), more than the "
            f"{bound:g}h bound. A schedule that stops firing reports nothing: GitHub "
            "disables a `schedule` in a public repository after sixty days without "
            "activity, and a scheduled run is dropped whenever the dispatcher skips its "
            "slot, most of them here. Dispatch "
            "`.github/workflows/dispatch-stale-audits.yml` once from the Actions tab, "
            "then confirm this audit's schedule is still enabled"
        )
    return True, f"{name} last succeeded {age:.1f}h ago ({stamp}{by})"


def nightly_cron_text(directory=WORKFLOWS):
    """The daily cron `ci.yml` carries, as `23 5 * * *`, or None when it cannot be read.

    Read from the workflow rather than from `NIGHTLY_SINCE`, because the moment in that
    record is a start only for the cron the file carries: an edit that moves the cron moves
    the first slot the wait counts to, and `nightly_drift` is what fails the run when the
    file and the record no longer name the same trigger. Spacing is normalised rather than
    matched, so a cron written `23  5 * * *` is the same schedule. Which is why an unreadable
    cron is not a failure here — `Tools/check-workflows.py` is what holds that schedule to a
    daily cron in the first place, and this only needs the hour to say when its wait ends.
    """
    try:
        text = (Path(directory) / NIGHTLY_WORKFLOW).read_text(encoding="utf-8")
    except OSError:
        return None
    match = DAILY_CRON.search(text)
    if match is None:
        return None
    minute, hour = int(match.group(1)), int(match.group(2))
    if minute >= 60 or hour >= 24:
        return None
    return f"{minute} {hour} * * *"


def nightly_cron(directory=WORKFLOWS):
    """(minute, hour) the daily cron `ci.yml` carries fires at, or None when unreadable."""
    clock = nightly_cron_text(directory)
    if clock is None:
        return None
    minute, hour = clock.split()[:2]
    return int(minute), int(hour)


def weekday(token):
    """The day of the week one cron field element names, or None when it names none.

    `0` and `7` are both Sunday, as in cron, and a name is read by its first three letters
    so `mon` and `monday` are the same day.
    """
    token = token.strip().lower()
    if token.isdigit():
        value = int(token)
        return value % 7 if 0 <= value <= 7 else None
    return WEEKDAYS.get(token[:3])


def weekday_days(field):
    """The days a cron's last field selects, or None when the field cannot be read.

    `*` is every day, a number is that day, and a comma-separated list names several. A
    range is read when it runs forwards (`mon-fri`); one that wraps is refused rather than
    guessed at, and so is an element this cannot name.
    """
    if field == "*":
        return set(range(7))
    days = set()
    for part in field.split(","):
        part = part.strip()
        if "-" in part:
            start, _, end = part.partition("-")
            first, last = weekday(start), weekday(end)
            if first is None or last is None or last < first:
                return None
            days.update(range(first, last + 1))
        else:
            day = weekday(part)
            if day is None:
                return None
            days.add(day)
    return days or None


def cron_period_hours(cron):
    """The longest gap between this cron's successive firings, in hours, or None.

    Only the shapes a bound can be read from are accepted: five fields, no day of the month
    and no month — either makes a slot rarer than a week — and a day of the week this can
    count. Minutes and hours may be anything, because they can make a cron fire more often
    than its day allows but never less, so the gap is the gap between its days.
    """
    fields = cron.split()
    if len(fields) != 5:
        return None
    _, _, day_of_month, month, day_of_week = fields
    if day_of_month != "*" or month != "*":
        return None
    days = weekday_days(day_of_week)
    if days is None:
        return None
    ordered = sorted(days)
    if len(ordered) == 7:
        return 24.0
    gap = 1
    for index, day in enumerate(ordered):
        following = ordered[(index + 1) % len(ordered)]
        if index == len(ordered) - 1:
            following += 7
        gap = max(gap, following - day)
    return gap * 24.0


def schedule_bound(crons):
    """(bound hours, cron it cannot read) for a workflow's `schedule`, each exclusive.

    The longest slot its crons allow plus `SCHEDULE_SLACK_HOURS`, so a slot the dispatcher
    delivered hours late still passes while one it skipped outright fails. A cron this
    cannot read a period from is a fault rather than a bound: a schedule aged against a
    number invented for it would be watched by nothing, so the caller reports it.
    """
    if not crons:
        return None, None
    periods = []
    for cron in crons:
        period = cron_period_hours(cron)
        if period is None:
            return None, cron
        periods.append(period)
    return max(periods) + SCHEDULE_SLACK_HOURS, None


def first_slot(since, minute, hour):
    """The first moment a daily cron could have fired after `since`.

    Strictly after, because a schedule that landed inside its own minute may not have been
    on the branch when GitHub scanned that minute; the slot after it is 24 hours on, and
    that is the point the bound is measured from.
    """
    slot = since.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if slot <= since:
        slot += timedelta(days=1)
    return slot


def nightly_start(root=None):
    """(since, due) for the nightly's `schedule`, or None in either place it cannot be read.

    `since` is the moment `NIGHTLY_SINCE` records — or, for an entry written without one,
    the committer date of the commit that carried the cron it names, read by `arrival` —
    and `due` the first slot after it, so the two halves of the start point are one read
    rather than two that can disagree.
    """
    moment, recorded, commit = spelled(NIGHTLY_SINCE)
    since = stamp_of(moment) if moment is not None else None
    if since is None and moment is None and isinstance(recorded, str) and recorded.strip():
        found = arrival(NIGHTLY_WORKFLOW, recorded, ROOT if root is None else root)
        since = found[1] if found else None
    if since is None:
        return None, None
    clock = nightly_cron()
    if clock is None:
        return since, None
    return since, first_slot(since, *clock)


def cron_slot(since, cron):
    """The first moment this cron could have fired after `since`.

    Exact when its minute, hour and day of the week can be read: a daily cron landing
    before its own hour fires that morning, while a weekly one waits for its day, and the
    difference is the difference between a wait that ends tomorrow and one that ends next
    week. A cron whose minute or hour is a shape this does not evaluate — `*`, a range, a
    list or a step — falls back to one full period on, because `cron_period_hours` holds
    that period as the longest gap between this cron's firings, so a slot that has not come
    by then was dropped. The fallback is late rather than wrong, and it exists so a shape
    the bound reader accepts cannot leave the wait unjudged over a minute field this was
    never asked to read.
    """
    fields = cron.split()
    if len(fields) != 5:
        return None
    period = cron_period_hours(cron)
    exact = all(field.isdigit() for field in fields[:2])
    days = weekday_days(fields[4])
    if not exact or days is None:
        return None if period is None else since + timedelta(hours=period)
    minute, hour = int(fields[0]), int(fields[1])
    if minute >= 60 or hour >= 24:
        return None if period is None else since + timedelta(hours=period)
    slot = since.replace(hour=hour, minute=minute, second=0, microsecond=0)
    for offset in range(8):
        candidate = slot + timedelta(days=offset)
        # Cron's Sunday is 0 and Python's is 6, so the two counts turn into each other.
        if candidate > since and (candidate.weekday() + 1) % 7 in days:
            return candidate
    return None


def schedule_start(name, crons, root=None):
    """(since, due) for one of the other schedules, or None in either place it is missing.

    `since` is when its `schedule:` reached `main`, as `NIGHTLY_SINCE` is for the nightly,
    and `due` the first slot any of its crons could have fired in after that, so the two
    halves of the start point are one read rather than two that can disagree. The entry
    also records the cron that landed with the moment and the commit that set it, so the
    wait is measured from a start that describes the file rather than from one that predates
    it: `record_drift` is what fails the tree when the two have parted. An entry written
    without a moment is dated instead by `arrival`, the newest commit whose `schedule:`
    gained the cron the entry names, read from the checkout's history. A name with no record,
    a start no commit can date, and a cron no slot can be read from, leave their half None:
    the caller fails on that rather than waiting, because a `waiting` with no end is a check
    that certifies nothing.
    """
    entry = SCHEDULE_SINCE.get(name)
    if entry is None:
        return None, None
    moment, recorded, commit = spelled(entry)
    since = stamp_of(moment) if moment is not None else None
    if since is None and moment is None and isinstance(recorded, str) and recorded.strip():
        found = arrival(name, recorded, ROOT if root is None else root)
        since = found[1] if found else None
    if since is None:
        return None, None
    slots = [slot for slot in (cron_slot(since, cron) for cron in crons) if slot]
    return since, min(slots) if slots else None


def record_problem(name, entry, crons, constant):
    """The failure line for a `(moment, cron)` record the file no longer matches.

    `entry` is the record, `crons` what `crons_in()` read from the file, and `constant` the
    name a reader is sent to. The two halves are worth nothing apart: a wait measured from
    a moment that landed with a different trigger ends before the new cron has had its
    first slot, or after it, and neither says whether this schedule has stopped — which is
    a failure and not another `waiting`, for the same reason a missing record is: a wait
    that certifies nothing is not a watch.

    A file with no cron this can read is not this function's failure; the bound reader and
    the `waiting` line name it, and `Tools/check-workflows.py` holds it in place.
    """
    if len(entry) != 3:
        return (
            f"{name}: its `{constant}` entry carries {len(entry)} field(s), so it records no "
            "start this can read: write the cron the file carries on its own — the commit "
            "that carried it dates it from the history — or the moment, that cron and the "
            "full sha of the commit that landed it, with that commit's own UTC committer "
            "date as the moment"
        )
    moment, recorded, commit = spelled(entry)
    recorded = recorded.strip() if isinstance(recorded, str) else ""
    carried = tuple(cron.strip() for cron in crons if cron.strip())
    if (moment is None) != (commit is None):
        written = "the moment" if commit is None else "the commit"
        return (
            f"{name}: its `{constant}` entry names {written} without the other, so nothing "
            f"dates the cron {recorded!r} it records: write both halves of the pin — the "
            "moment and the full sha of the commit that landed it, with that commit's own "
            "UTC committer date as the moment — or neither, and leave the cron alone so the "
            "commit that carried it dates it from history"
        )
    if not carried or carried == (recorded,):
        return None
    at = f"at {moment}" if moment is not None else ", with no moment of its own"
    return (
        f"{name}: its `{constant}` entry records the cron {recorded!r}{at}, but the file "
        f"carries {', '.join(repr(cron) for cron in carried)}. The wait a schedule that "
        "has produced no run is given is measured from that cron's arrival — the first "
        "slot of the cron the file carries, read forward from it — so a cron changed "
        "after it was recorded leaves the wait ending before the new cron's first slot, or "
        "after it, and neither says whether this schedule has stopped: record the cron the "
        f"file carries in `{constant}` in `Tools/check-audit-runs.py` on its own, and the "
        "commit that landed it dates it — or write the moment and the full sha of the "
        "commit that landed it there too, that commit's own UTC committer date as the "
        "moment"
    )


def record_drift(name, crons):
    """Why `SCHEDULE_SINCE`'s entry no longer dates the cron its file carries, or None.

    Each entry is the moment a `schedule:` reached `main` and the cron that landed with it —
    or, for an entry written without one, only the cron, dated by the commit that carried
    it — because the wait a schedule with no run is given is measured from that moment: the
    first slot of that cron, read forward from the start. A name with no entry is not this
    function's failure, since a schedule nothing has recorded yet is reported where its
    absence is judged.
    """
    entry = SCHEDULE_SINCE.get(name)
    if entry is None:
        return None
    return record_problem(name, entry, crons, "SCHEDULE_SINCE")


def nightly_drift():
    """Why `NIGHTLY_SINCE` no longer dates the cron `ci.yml` carries, or None.

    The nightly's record is one entry rather than a mapping, and it is compared with the
    daily cron the wait is read from rather than with every cron the file lists: that is
    the one `nightly_start` counts to. A file with no daily cron this can read is left to
    `Tools/check-workflows.py` and to the `waiting` line, which name it.
    """
    clock = nightly_cron_text()
    if clock is None:
        return None
    return record_problem(NIGHTLY_WORKFLOW, NIGHTLY_SINCE, [clock], "NIGHTLY_SINCE")


def never_verdict(name, now, bound, since, due):
    """(state, message) for a `schedule` that has produced no run at all.

    An absence is only decidable against a start, so this reads one: `since` is when the
    cron reached the branch and `due` the first moment it could have fired after that. A
    cron that has not come round looks exactly like one GitHub is dropping, so before the
    first slot plus the bound the wait is `waiting`, and the line says when it ends. Past
    that, the cron has had a slot and the next one as well and produced nothing: that fails,
    because a `waiting` with no end is a check that still certifies nothing. An unreadable
    cron or recorded start leaves the wait `waiting` and says which half could not be read:
    a start this could not compute is not evidence that GitHub dropped anything, and the
    daily cron itself is held in place by `Tools/check-workflows.py`.
    """
    if since is None or due is None:
        missing = (
            "`NIGHTLY_SINCE` carries no readable date, and no commit in this checkout's "
            "history carries the cron it names"
            if since is None
            else f"no daily `cron:` could be read from .github/workflows/{NIGHTLY_WORKFLOW}"
        )
        return "never", (
            f"{name}: no run has ever been created by its `schedule` event, so nothing has "
            "judged a quiet tip yet and there is no nightly to age: a cron that has not "
            "come round and one GitHub is dropping look the same from here, and when it was "
            f"first due cannot be worked out ({missing}), so this cannot say when the wait "
            "ends; `Tools/check-workflows.py` holds the daily cron in place"
        )
    red = due + timedelta(hours=bound)
    if now > red:
        return "overdue", (
            f"{name}: no run has ever been created by its `schedule` event, and the cron has "
            f"had a slot since it reached `main` at {since.strftime(STAMP)} — its first was "
            f"{due.strftime(STAMP)}, and the {bound:g}h bound from it ran out at "
            f"{red.strftime(STAMP)}. That schedule is the only run that judges a tip of "
            f"{MAIN} nothing else touches, so this cannot read as 'it has not come round "
            "yet' for good: a `schedule` in a public repository is disabled after sixty days "
            "without activity, and a run is dropped whenever the dispatcher skips its "
            "slot — most of them here — with no row left to say so. Re-enable the "
            "workflow's schedule in the Actions tab and "
            "confirm its cron is unchanged; if the schedule was removed and re-added since, "
            "record the cron the file carries in `NIGHTLY_SINCE` on its own — the commit "
            "that landed it dates it, read from the history — or record the moment it "
            "landed, and the cron beside it, in `NIGHTLY_SINCE` so this ages from it: the "
            "moment is the committer date of the commit that landed the cron, in UTC, and "
            "the crossing names that commit's full sha too"
        )
    return "never", (
        f"{name}: no run has ever been created by its `schedule` event, so nothing has "
        "judged a quiet tip yet and there is no nightly to age: a cron that has not come "
        "round and one GitHub is dropping look the same from here. The cron reached `main` "
        f"at {since.strftime(STAMP)} and its first slot is {due.strftime(STAMP)}, so "
        f"`waiting` ends at {red.strftime(STAMP)}"
    )


def schedule_verdict(name, run, now, bound, since=None, due=None):
    """(state, message) for the workflow's own nightly run.

    The states are named rather than a True/False/None tri-state because each prints a
    different word — `fired`, `missed`, `never`, `overdue` and `unknown` — and the two
    absences are not the same: `never` is a cron whose wait has not ended, `overdue` one
    that has had its slot and more. The bound is the audits' own, exclusive, for the same
    reason: it is the first age worth reporting rather than a count of missed runs, since
    most slots here are dropped and a live daily cron can miss several in a row.

    The run is the newest one the `schedule` event created, whatever its conclusion. The
    question is whether the cron still fires, and a red nightly answers it as well as a
    green one; that red is already reported, as the required check it concluded and as the
    issue `main-health-audit.yml` files for a required check that is red on the tip.
    """
    if run is None:
        return never_verdict(name, now, bound, since, due)
    moment = moment_of(run)
    if moment is None:
        return "unknown", (
            f"{name}: the run the API returned for its `schedule` carries no readable "
            "date, so its age is unknown"
        )
    age = (now - moment).total_seconds() / 3600.0
    stamp = moment.strftime(STAMP)
    if age > bound:
        return "missed", (
            f"{name}'s nightly run last fired {age:.1f}h ago ({stamp}), more than the "
            f"{bound:g}h bound. That schedule is the only run that judges a tip of {MAIN} "
            "nothing else touches, so a cron that stops firing leaves the tip unjudged and "
            "reports nothing: GitHub disables a `schedule` in a public repository after "
            "sixty days without activity, and a scheduled run is dropped whenever the "
            "dispatcher skips its slot, most of them here. Re-enable the workflow's "
            "schedule in the Actions tab and confirm "
            "its cron is unchanged"
        )
    return "fired", f"{name}'s nightly run last fired {age:.1f}h ago ({stamp})"


def repair_clause(name):
    """What a reader of a stale schedule's line can do about it, given the tree.

    A workflow with a `workflow_dispatch` is started by the press, so the line names that
    press instead of the Actions tab; one without it says why no press can help and keeps
    the old advice. Either way the line says a dispatch does not make the cron fire, because
    the run a press starts is created by `workflow_dispatch` and the age that failed is read
    from `schedule` runs: a line that read as "start it and this clears" would be wrong every
    time.
    """
    if dispatchable(name):
        return (
            "Dispatch `.github/workflows/dispatch-stale-audits.yml` once from the Actions "
            "tab: it starts this workflow on `main` now, though a dispatch run is not a "
            "`schedule` run, so this line stays until the cron fires again; if it does not, "
            "confirm this workflow's schedule is still enabled"
        )
    return (
        "Re-enable the workflow's schedule in the Actions tab and confirm its cron is "
        "unchanged: it carries no `workflow_dispatch` this can read, so a press cannot "
        "start it"
    )


def scan_repair_clause(name):
    """What a reader of the weekly scan's line can do about it, given the tree.

    Unlike `repair_clause`, a dispatch is a repair here: the line is aged from the
    workflow's newest success of any trigger, and a dispatch that succeeds re-reads the
    code against the same queries and advisory data as the one a cron starts. A workflow
    without a `workflow_dispatch` keeps the old advice, since no press can start it.
    """
    if dispatchable(name):
        return (
            "Dispatch `.github/workflows/dispatch-stale-audits.yml` once from the Actions "
            "tab: it starts this workflow on `main` now, and a successful run of it, "
            "whatever the trigger, clears this line"
        )
    return (
        "Re-enable the workflow's schedule in the Actions tab and confirm its cron is "
        "unchanged: it carries no `workflow_dispatch` this can read, so a press cannot "
        "start it"
    )


def absence_verdict(name, now, bound, since, due, elsewhere):
    """(state, message) for one of the other schedules that has produced no run at all.

    An absence is only decidable against a start, so this reads the one `schedule_start`
    computed: `waiting` until the first slot its own cron allows plus the bound, and
    `overdue` past it, exactly as the nightly's wait ends.     `unstarted` is the half that
    cannot be read — no record in `SCHEDULE_SINCE`, a derived record whose cron no commit in
    this checkout's history carries, or no slot from the crons — and it is a failure rather
    than another wait: a start that cannot be computed is not evidence that GitHub dropped
    anything, and a `waiting` with no end is a check that certifies nothing.
    `elsewhere` says what the workflow does without its cron, so the line does not read as
    though a silent schedule left its jobs unrun when a push or pull request runs them.
    """
    if since is None:
        return "unstarted", (
            f"{name}: no run has ever been created by its `schedule` event, so there is "
            "nothing to age, and no start point can be read for it: a cron whose first "
            "slot has not come round and one GitHub is dropping look the same from here, "
            "so this cannot say when the wait ends. A start is the cron's own arrival: "
            "record the cron the file carries in `SCHEDULE_SINCE` in "
            "`Tools/check-audit-runs.py` on its own, so the commit that carried it dates it "
            "from the history of `main` — a shallow clone has none to read it from, which "
            "is why both checkouts that run this fetch it — or record the moment its "
            "`schedule:` reached `main`, the cron beside it and the full sha of the commit "
            "that landed it, with that commit's own UTC committer date as the moment, so "
            "the wait that computes ends in a failure rather than sitting in `waiting` for "
            "good"
        )
    if due is None:
        return "unstarted", (
            f"{name}: no run has ever been created by its `schedule` event, and no first "
            "slot could be read from the cron it carries, so the wait has no end: the cron "
            "itself is reported above rather than guessed at, and "
            "`Tools/check-workflows.py` can hold it in place"
        )
    red = due + timedelta(hours=bound)
    if now > red:
        return "overdue", (
            f"{name}: no run has ever been created by its `schedule` event, and the cron "
            f"has had a slot since its schedule reached `main` at {since.strftime(STAMP)} "
            f"— its first was {due.strftime(STAMP)} — and the {bound:g}h bound from it ran "
            f"out at {red.strftime(STAMP)}. A `schedule` in a public repository is disabled "
            "after sixty days without activity, and a run is dropped whenever the "
            "dispatcher skips its slot, with no row left to say so: this cannot read as "
            "'it has not come round yet' for good. "
            f"{repair_clause(name)}; if the schedule was removed and re-added since, record "
            "the new moment, its cron and the full sha of the commit that landed it in "
            "`SCHEDULE_SINCE`, the moment being that commit's own UTC committer date"
        )
    return "waiting", (
        f"{name}: no run has ever been created by its `schedule` event, so there is "
        "nothing to age: a cron whose first slot has not come round and one GitHub is "
        f"dropping look the same from here. The schedule reached `main` at "
        f"{since.strftime(STAMP)} and its first slot is {due.strftime(STAMP)}, so "
        f"`waiting` ends at {red.strftime(STAMP)}. {elsewhere}"
    )


def weekly_absence(name, now, bound, since, due):
    """(state, message) for a scan with no successful run of any trigger yet.

    The wait is the one a `schedule` with no run is given: `waiting` until the first slot
    its own cron allows plus the bound, and `overdue` past it, both measured from the start
    `schedule_start` read. `unstarted` is the half that cannot be read, and it is a failure
    rather than another wait, for the reason `absence_verdict` gives: a `waiting` with no
    end is a check that certifies nothing.

    No success is not the same finding as no run: the scans may all be red, which the
    Security tab already reports, so the line says that rather than blaming the cron alone.
    """
    if since is None:
        return "unstarted", (
            f"{name}: no successful run of any trigger, so there is nothing to age, and "
            "no start point can be read for its schedule: a workflow whose scans have all "
            "failed and one that has not run yet look the same from here, so this cannot "
            "say when the wait ends. Record the cron the file carries in `SCHEDULE_SINCE` "
            "in `Tools/check-audit-runs.py` on its own, so the commit that carried it dates "
            "it from the history of `main` — a shallow clone has none to read it from, "
            "which is why both checkouts that run this fetch it — or record the moment its "
            "`schedule:` reached `main`, the cron beside it and the full sha of the commit "
            "that landed it, with that commit's own UTC committer date as the moment"
        )
    if due is None:
        return "unstarted", (
            f"{name}: no successful run of any trigger, and no first slot could be read "
            "from the cron it carries, so the wait has no end: the cron itself is reported "
            "above rather than guessed at, and `Tools/check-workflows.py` can hold it in "
            "place"
        )
    red = due + timedelta(hours=bound)
    if now > red:
        return "overdue", (
            f"{name}: no successful run of any trigger, and its schedule has had a "
            f"slot since it reached `main` at {since.strftime(STAMP)} — its first was "
            f"{due.strftime(STAMP)} — and the {bound:g}h bound from it ran out at "
            f"{red.strftime(STAMP)}. A scan that fails leaves no success behind, and the "
            "Security tab keeps the last upload either way, so this cannot read as 'it has "
            f"not come round yet' for good. {scan_repair_clause(name)}"
        )
    return "waiting", (
        f"{name}: no successful run of any trigger, so there is nothing to age: a scan "
        "that has not finished yet and one that failed look the same from here. The "
        f"schedule reached `main` at {since.strftime(STAMP)} and its first slot is "
        f"{due.strftime(STAMP)}, so `waiting` ends at {red.strftime(STAMP)}"
    )


def weekly_verdict(name, run, now, bound, since=None, due=None):
    """(state, message) for the newest successful scan, whatever event created it.

    Not the newest run the `schedule` created, which is what the press reads: a dispatch of
    this workflow scans the same code against the same queries and advisory data as the run
    a cron starts, so its success proves the tree was read and is a repair for this line. A
    successful push run is fresh for the same reason, and that is the price of a dispatch
    clearing it: a cron that stopped firing is no longer visible here. The press still reads
    the newest `schedule` run, whatever it concluded, so that question is reported there.

    A workflow with no success at all is aged from the start recorded in `SCHEDULE_SINCE`,
    as the nightly's wait is: see `weekly_absence`.
    """
    if run is None:
        return weekly_absence(name, now, bound, since, due)
    moment = moment_of(run)
    if moment is None:
        return "unknown", (
            f"{name}: the run the API returned as its newest success carries no readable "
            "date, so its age is unknown"
        )
    age = (now - moment).total_seconds() / 3600.0
    stamp = moment.strftime(STAMP)
    event = run.get("event")
    by = f", by {event}" if isinstance(event, str) and event else ""
    if age > bound:
        return "missed", (
            f"{name}'s newest successful scan is {age:.1f}h ago ({stamp}{by}), more than "
            f"the {bound:g}h bound. Nothing else here re-reads unchanged code against "
            "CodeQL's current queries and advisory data, and a red scan opens no issue, so a "
            f"tree that has gone unscanned is reported nowhere else. "
            f"{scan_repair_clause(name)}"
        )
    return "fresh", f"{name}'s newest successful scan is {age:.1f}h ago ({stamp}{by})"


def other_verdict(name, run, now, bound, since=None, due=None):
    """(state, message) for a scheduled workflow nothing else here judges.

    The same question the nightly's line asks — did the cron fire — put to a workflow with
    no watch of its own: `macos.yml`'s daily macOS checks and `security-scan.yml`'s weekly
    scan today, and whatever cron lands next. The conclusion is carried as text rather
    than judged, because a red run still answers whether the cron fired and its red is
    already on the run itself.

    A `schedule` that has never produced a run is aged from its recorded start in
    `SCHEDULE_SINCE`, as the nightly's is: `waiting` until the first slot its cron allows
    plus the bound, a failure past that, and a failure at once when no start is recorded,
    because an absence nothing can age is watched by nothing.
    """
    if run is None:
        return absence_verdict(
            name,
            now,
            bound,
            since,
            due,
            "nothing else runs this workflow's jobs on a schedule",
        )
    moment = moment_of(run)
    if moment is None:
        return "unknown", (
            f"{name}: the run the API returned for its `schedule` carries no readable "
            "date, so its age is unknown"
        )
    age = (now - moment).total_seconds() / 3600.0
    stamp = moment.strftime(STAMP)
    conclusion = run.get("conclusion")
    by = f", {conclusion}" if isinstance(conclusion, str) and conclusion else ""
    if age > bound:
        return "missed", (
            f"{name}'s `schedule` last fired {age:.1f}h ago ({stamp}{by}), more than the "
            f"{bound:g}h bound its own cron allows. Only that cron starts what this "
            "workflow does on a schedule, and a slot the dispatcher skips leaves no run "
            "behind to say so: the tab keeps the last one either way. "
            f"{repair_clause(name)}"
        )
    return "fired", f"{name}'s `schedule` last fired {age:.1f}h ago ({stamp}{by})"


def silence_note(name, elsewhere, problem, now):
    """Which silence a `waiting` for a `schedule` that has never produced a run is.

    The wait itself is decided against a recorded start — `NIGHTLY_SINCE` for the nightly,
    `SCHEDULE_SINCE` for every other schedule — so timing is not what this adds: past the
    first slot its cron allows and the bound, the absence fails on its own. What timing
    cannot say is whose silence it is, since GitHub's scheduler is the repository's:
    another workflow's cron firing makes the silence this workflow's, while nothing firing
    anywhere leaves the question one level out. Neither reading is a failure — a cron
    added a moment ago has not had its minute either — so both are printed on a `waiting`
    line, and neither is red.
    """
    if problem:
        return (
            f", and the repository's other scheduled runs could not be read ({problem}), "
            "so whether GitHub's scheduler works here is unknown"
        )
    if elsewhere is None:
        return (
            ", and no workflow in this repository has produced a run from a `schedule` "
            "either, so the silence is not this workflow's alone"
        )
    moment = moment_of(elsewhere)
    if moment is None:
        return (
            " and another workflow's `schedule` has run, but at a date this could not read"
        )
    age = (now - moment).total_seconds() / 3600.0
    return (
        f", while another workflow's `schedule` ran {age:.1f}h ago: GitHub's scheduler is "
        f"alive here, so the silence is {name}'s own cron rather than the queue's"
    )


def age_note(span):
    """A span a reader can weigh against the grace: seconds under a minute, then minutes."""
    seconds = int(span.total_seconds())
    return f"{seconds}s" if seconds < 60 else f"{seconds / 60.0:.1f} min"


def commits_url(repo, branch=MAIN):
    """The tip of the branch the audits run for."""
    return f"https://api.github.com/repos/{repo}/commits?sha={branch}&per_page=1"


def runs_at_url(repo, workflow, sha, branch=MAIN):
    """The runs an audit has at one commit of the branch, whatever event produced them.

    Filtered by `head_sha` rather than listed and scanned: a page of runs is the newest
    ones, and a tip a few merges back would fall off it and read as never run.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
        f"?branch={branch}&head_sha={sha}&per_page=1"
    )


def file_contents_url(repo, path, ref=MAIN):
    """The contents lookup for one repository file at a ref."""
    return f"https://api.github.com/repos/{repo}/contents/{path}?ref={ref}"


def contents_url(repo, workflow, ref=MAIN):
    """Whether one workflow file is at a ref, asked only for an audit with no success.

    `ref` is the commit being judged in the tip check, so the answer is about that commit
    rather than about wherever `main` pointed when the run started, and `main` itself in the
    repair mode, which dispatches there. A 404 is the answer this reads for: the file is not
    at that ref, so the audit has no run there and the merge landing it creates the first —
    the one case where a fault about a missing success or a missing run at the tip is a
    fault about a change that has not landed yet.
    """
    return file_contents_url(repo, f".github/workflows/{workflow}", ref)


def tip_of(body):
    """(sha, moment) for the newest commit on the branch, or None when unreadable.

    None means the answer cannot be read as a commit, which is unknown rather than
    empty: a body that parses to no commit would otherwise report the branch as unborn,
    and an unborn branch would pass every audit by having no merge to judge.
    """
    if not isinstance(body, list) or not body:
        return None
    entry = body[0]
    if not isinstance(entry, dict):
        return None
    sha = entry.get("sha")
    commit = entry.get("commit")
    committer = commit.get("committer") if isinstance(commit, dict) else None
    moment = stamp_of(committer.get("date")) if isinstance(committer, dict) else None
    if not isinstance(sha, str) or not sha or moment is None:
        return None
    return {"sha": sha, "moment": moment}


def ran_for(body):
    """The commit shas an audit has a run at, or None when the answer is unreadable."""
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        return None
    shas = set()
    for run in runs:
        if not isinstance(run, dict):
            return None
        sha = run.get("head_sha")
        if not isinstance(sha, str) or not sha:
            return None
        shas.add(sha)
    return shas


def coverage(name, tip, shas):
    """(state, message) for one audit against the tip of `main`.

    A run or no run at that commit is the whole question, whichever event created it: a
    dispatch at the tip audits the same state the merge would have, so it closes the gap
    a skipped one left, while a run at an older commit says nothing about this one.
    """
    stamp = tip["moment"].strftime(STAMP)
    if tip["sha"] in shas:
        return True, f"{name} ran for the tip of {MAIN} ({tip['sha'][:7]})"
    return False, (
        f"{name} has no run at the tip of {MAIN}, {tip['sha'][:7]} ({stamp}), so the "
        "merge that landed there was never audited by it: GitHub creates no run at all "
        "for a commit whose message carries the skip token. Dispatch the audits by "
        "hand, or merge that change again with a message that does not carry the token"
    )


def runs_url(repo, workflow, ref):
    """The one-request lookup for a workflow's newest successful run on `ref`.

    Filtered by the ref being judged, because a run on another ref is not a run of this
    one: a pull request's branch, or a dispatch someone pointed elsewhere, proves that copy
    runs rather than that the audit still runs where it is watched, and counting it would
    let a `main` whose triggers have stopped read as fresh. The watchdog judges `main`,
    where the audits' push and `schedule` triggers fire; the repair judges the ref it
    dispatches on, the same ref it then looks for the started run under, so a press cannot
    read one branch's successes and report a run on another as that branch's repair.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
        f"?branch={ref}&status=success&per_page=1"
    )


def review_runs_url(repo, sha):
    """The lookup for Pin review runs on a pull request head, newest first.

    The status filter is left off so an in-flight review can be awaited instead of read
    as missing. Two pull requests can share a head commit, so the jobs marker records
    which pull request and base the run reviewed.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{PIN_REVIEW}/runs"
        f"?head_sha={sha}&event=pull_request&per_page=10"
    )


def review_jobs_url(repo, run_id):
    """The jobs of a Pin review run, with the conclusion of each step.

    Read to tell a review that ran its pin check from one that skipped it: the review runs
    on every pull request, so a green run on an unrelated one proves nothing about pins.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/runs/{run_id}/jobs?per_page=100"
    )


def pin_check_ran(body):
    """Whether the Pin review run's pin check step completed successfully.

    False for a skipped step, a missing step, or an answer this cannot read: the exception
    is proof that the pins were checked, so anything short of that proof refuses it.
    """
    jobs = body.get("jobs") if isinstance(body, dict) else None
    if not isinstance(jobs, list) or not all(
        isinstance(job, dict) for job in jobs
    ):
        return False
    steps = [
        step
        for job in jobs
        if isinstance(job.get("steps"), list)
        for step in job["steps"]
    ]
    if not all(isinstance(step, dict) for step in steps):
        return False
    return any(
        step.get("name") == PIN_CHECK_STEP
        and step.get("conclusion") == "success"
        for step in steps
    )


def pin_review_step_names(body):
    """Every step name in the jobs listing, or None when any part is malformed."""
    jobs = body.get("jobs") if isinstance(body, dict) else None
    if not isinstance(jobs, list) or not all(isinstance(job, dict) for job in jobs):
        return None
    names = []
    for job in jobs:
        steps = job.get("steps")
        if not isinstance(steps, list):
            continue
        if not all(isinstance(step, dict) for step in steps):
            return None
        names.extend(
            name
            for step in steps
            if isinstance((name := step.get("name")), str)
        )
    return names


def pin_review_identity(body):
    """Return the unique (base, PR number) marker recorded by the review's jobs.

    The run's pull_requests list can be empty for forks, and its nested refs do not
    record the base the workflow checked out.
    """
    names = pin_review_step_names(body)
    if names is None:
        return None
    markers = set()
    for name in names:
        if not name.startswith(PIN_BASE_PREFIX):
            continue
        match = PIN_BASE_STEP.fullmatch(name)
        if match is None:
            return None
        markers.add(match.groups())
    return markers.pop() if len(markers) == 1 else None


def any_runs_url(repo, workflow, ref):
    """The one-request lookup for a workflow's newest run on `ref`, whatever it concluded.

    A run that failed is still a run for the question this answers: GitHub dispatches a
    workflow on a branch it has run on, whether or not `main` carries the file, so a press
    that skipped on the file lookup alone would leave such an audit stale.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
        f"?branch={ref}&per_page=1"
    )


def schedule_runs_url(repo, workflow=NIGHTLY_WORKFLOW):
    """The newest run a workflow's own `schedule` created, whatever its conclusion.

    Filtered by the event rather than listed and scanned: `ci.yml` runs all day on pushes
    and pull requests, so its newest run answers a different question and would read as a
    fresh cron forever.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
        "?event=schedule&per_page=1"
    )


def any_schedule_runs_url(repo):
    """The newest run any workflow in the repository created from a `schedule`.

    Read only while the nightly has never fired, and only to say which of the two silences
    a reader is looking at: a cron firing for another workflow proves GitHub's scheduler is
    alive here, so the absence is this workflow's own.
    """
    return f"https://api.github.com/repos/{repo}/actions/runs?event=schedule&per_page=1"


def scheduled_total(body):
    """How many runs the answer says `schedule` created, or None when it does not say.

    A body without a number is unreadable rather than zero: zero is the finding worth
    printing, and a missing count is not the same finding.
    """
    count = body.get("total_count") if isinstance(body, dict) else None
    if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
        return count
    return None


def scheduled_note(name, body, problem):
    """The record line: the runs an audit's `schedule` had created when this read it."""
    if problem:
        return f"{name}: the runs `{SCHEDULE}` created could not be counted ({problem})"
    count = scheduled_total(body)
    if count is None:
        return f"{name}: the answer did not say how many runs `{SCHEDULE}` created"
    if count == 0:
        return f"{name}: no run created by `{SCHEDULE}` so far"
    if count == 1:
        return f"{name}: 1 run created by `{SCHEDULE}` so far"
    return f"{name}: {count} runs created by `{SCHEDULE}` so far"


def scan_record_note(name, body, problem, now):
    """The record line for the weekly scan: what its own cron did, aged.

    A record, not a judgment. The scan's line is aged from its newest success of any
    trigger, so a dispatch that succeeds clears it; without this line a cron that has
    stopped firing would leave no mark at all. The run read here is the newest one
    `schedule` created, whatever it concluded, so a red cron is still an age. An answer
    that cannot be read prints as such and changes nothing, as every other record does.
    """
    if problem:
        return f"{name}: the runs `schedule` created could not be read ({problem})"
    if not isinstance(body, dict):
        return (
            f"{name}: the runs `schedule` created could not be read "
            "(not a JSON object)"
        )
    run = newest_run(body)
    if run is None:
        return f"{name}: no run created by `schedule` so far"
    moment = moment_of(run)
    if moment is None:
        return f"{name}: the newest run `schedule` created carries no readable date"
    age = (now - moment).total_seconds() / 3600.0
    conclusion = run.get("conclusion")
    by = f", {conclusion}" if isinstance(conclusion, str) and conclusion else ""
    return (
        f"{name}'s `schedule` last fired {age:.1f}h ago "
        f"({moment.strftime(STAMP)}{by})"
    )


def base_is_current(repo, base, read):
    """Whether the saved pull request base is still the tip of `main`.

    `PR_BASE_SHA` comes from the event that started the run. If `main` moved after that
    event, a Pin review of the saved base no longer covers the tree the merge will make.
    """
    body, problem = read(commits_url(repo))
    if problem is not None:
        return False
    tip = tip_of(body)
    return tip is not None and tip["sha"] == base


def file_blob_sha(repo, path, ref, read):
    """The blob sha GitHub records for one repository file at a ref, or None if unreadable.

    The contents API's `sha` is the Git blob hash: equal hashes at two commits mean the
    same file bytes, without decoding the base64 content. A missing file or an unreadable
    answer is None, which refuses trust rather than assuming the file is unchanged.
    """
    body, problem = read(file_contents_url(repo, path, ref))
    if problem is not None or not isinstance(body, dict):
        return None
    if body.get("type") != "file":
        return None
    sha = body.get("sha")
    return sha if isinstance(sha, str) and sha else None


def pin_review_unchanged(repo, base, head, read):
    """Whether the Pin review workflow and its checker match at base and head.

    A pull request that modifies `pin-review.yml` runs its own copy of the workflow, and
    one that modifies `Tools/check-pins.py` changes the code that workflow runs. Either
    can make the pin-check step and base marker report a result the trusted code did not
    produce. Only unchanged contents of both files are trusted for the rollback
    exception; any difference or unreadable answer refuses it.
    """
    for path in PIN_REVIEW_TRUSTED:
        base_sha = file_blob_sha(repo, path, base, read)
        if base_sha is None:
            return False
        head_sha = file_blob_sha(repo, path, head, read)
        if head_sha is None or head_sha != base_sha:
            return False
    return True


def ask(url, token=None):
    """The parsed body, or None and why there is none.

    Every way the answer can fail to arrive is one message: this reports on audits, and a
    reader needs to know that nothing was judged rather than which layer refused.
    """
    headers = {"User-Agent": "check-audit-runs", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8")), None
    except urllib.error.HTTPError as error:
        return None, f"api.github.com answered HTTP {error.code}"
    except urllib.error.URLError as error:
        return None, f"cannot reach api.github.com: {error.reason}"
    except (ValueError, OSError) as error:
        return None, f"api.github.com returned something this cannot read ({error})"


def lookup_with(request, token):
    """A request callable that uses the given request function and token."""
    return lambda url: (request or ask)(url, token)


def pin_review_checked(repo, pull, read, pause=None):
    """Whether Pin review completed its pin check and passed on a head and current base.

    The review reports green on every pull request and skips its pin check unless the
    change touches a workflow, so a green run alone proves nothing: the step's own
    conclusion is the proof, read through the run's jobs. Only runs for this pull request
    are read, and the run must have completed on the current base, because a review of an
    earlier base did not check the tree the merge will create. The workflow records
    both the base and pull request number in a step name. A pull request that modifies
    `pin-review.yml` or the `Tools/check-pins.py` script it runs can change what the
    review reports, so the exception is refused unless both files match at base and head.
    A queued or working run is read again up to `PIN_REVIEW_TRIES` times, so Validate
    does not fail a rollback while Pin review is finishing. Any answer short of a
    successful pin check on this head and base, a changed Pin review workflow or checker
    script, or a base that is no longer the tip of `main`, refuses the rollback exception.
    """
    head, base, number = pull
    if not isinstance(base, str) or not base or not number:
        return False
    if not pin_review_unchanged(repo, base, head, read):
        return False
    return pin_review_wait(repo, pull, read, pause)


def pin_review_wait(repo, pull, read, pause):
    """Read the pull request's Pin review runs up to the retry bound."""
    head = pull[0]
    for attempt in range(PIN_REVIEW_TRIES):
        body, problem = read(review_runs_url(repo, head))
        if problem is not None:
            return False
        outcome = pin_review_runs(repo, pull, body, read)
        if outcome is not None:
            return outcome
        if attempt + 1 < PIN_REVIEW_TRIES:
            (pause or time.sleep)(PIN_REVIEW_PAUSE)
    return False


def pin_review_runs(repo, pull, body, read):
    """Decide from one runs listing: True, False, or None to wait."""
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        return False
    return pin_review_listed(repo, pull, runs, read)


def pin_review_listed(repo, pull, runs, read):
    """Read listed runs until one refuses, accepts, or waits."""
    for run in runs:
        outcome = pin_review_run(repo, pull, run, read)
        if outcome == PIN_REVIEW_WAIT:
            return None
        if outcome != PIN_REVIEW_SKIP:
            return outcome
    return False


def pin_review_run(repo, pull, run, read):
    """'skip', 'wait', True, or False for one listed Pin review run."""
    if not isinstance(run, dict):
        outcome = False
    elif run.get("head_sha") != pull[0]:
        outcome = PIN_REVIEW_SKIP
    else:
        outcome = pin_review_matching_run(repo, pull, run, read)
    return outcome


def pin_review_matching_run(repo, pull, run, read):
    """Read the run's jobs and decide its outcome for this pull request."""
    number = pull[2]
    jobs, identity, readable = read_review_jobs(repo, run, read)
    if not readable:
        outcome = False
    elif identity is not None and identity[1] != str(number):
        outcome = PIN_REVIEW_SKIP
    elif run.get("status") in PIN_REVIEW_ACTIVE:
        # A queued review may not have published its marker yet. Wait
        # rather than passing over a potentially newer run for this PR.
        outcome = PIN_REVIEW_WAIT
    elif identity is None:
        outcome = False
    else:
        outcome = pin_review_passed(repo, pull[1], (identity, run, jobs), read)
    return outcome


def pin_review_passed(repo, base, found, read):
    """Whether one completed review proves the pin check passed on this base."""
    identity, run, jobs = found
    if (
        identity[0] != base
        or run.get("status") != "completed"
        or run.get("conclusion") != "success"
    ):
        return False
    if not pin_check_ran(jobs):
        return False
    return base_is_current(repo, base, read)


def read_review_jobs(repo, run, read):
    """The jobs, identity marker, and readability of one Pin review run."""
    run_id = run.get("id")
    if not isinstance(run_id, int) or isinstance(run_id, bool):
        return None, None, False
    jobs, problem = read(review_jobs_url(repo, run_id))
    if problem is not None:
        return None, None, False
    return jobs, pin_review_identity(jobs), True


def open_runs_url(repo, workflow, ref):
    """The lookup a dispatch would be added to: the runs of `ref`, whatever state.

    Filtered by the ref the press starts its run on, because a run queued anywhere else is
    not a run of this ref: a run queued on another branch would leave the audit stale on
    `main` while the lookup meant to guard a second run read as taken, so this ref would get
    neither the run nor the repair.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
        f"?branch={ref}&per_page=10"
    )


def started_url(repo, workflow, ref):
    """The listing the run a dispatch started appears in: this workflow's runs on `ref`.

    Filtered by the event and the ref rather than listed and scanned, so a run some other
    event created, on some other branch, cannot be offered as the one this press started.
    """
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/runs"
        f"?branch={ref}&event=workflow_dispatch&per_page=10"
    )


def dispatch_url(repo, workflow):
    """The one request that starts a workflow run on a ref."""
    return (
        f"https://api.github.com/repos/{repo}/actions/workflows/{workflow}/dispatches"
    )


def open_runs(body):
    """Every run of a workflow that is waiting or working, newest first as listed.

    A dispatch beside one is another run of the same audit: none of the five carries a
    `concurrency:` group, so both conclude, and both report on the one issue — the record
    of how long a fault lasted, doubled. The newest few are read rather than only the
    first, because a run that queued behind one that has since finished will still
    conclude, and every one of them is returned rather than the first: it is the whole set
    a press leaves the audit to, which is what its line has to name. A body that carries no
    run list is read as no open run: whether the audit is stale has already been answered,
    and this only decides whether to add another.
    """
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        return []
    return [
        run
        for run in runs
        if isinstance(run, dict) and str(run.get("status") or "") != "completed"
    ]


def joined(parts):
    """A list as one clause: `a`, `a and b`, `a, b and c`."""
    if len(parts) == 1:
        return parts[0]
    return f"{', '.join(parts[:-1])} and {parts[-1]}"


def open_status_note(runs, ref):
    """What the runs holding a dispatch are doing on `ref`, as the queued line states it.

    The states are deduplicated and kept in the order the listing gave them, so two queued
    runs read `runs are already queued` rather than `queued and queued`, while a queued run
    behind a working one says both: every run named after this clause is still on its way.
    A run that names no status, or names one as something other than a string, is read as
    `open`: the status is prose in the line, and an object or a number printed as it came
    would put a repr in the log mid-sentence.
    The ref is stated because it is the one the lookup asked about and the one this press
    would have dispatched on: a run on another branch held nothing here, so a line that
    leaves the ref out reads as a run on whatever branch the reader has in mind.
    """
    states = []
    for run in runs:
        status = run.get("status")
        state = status if isinstance(status, str) and status else "open"
        if state not in states:
            states.append(state)
    return (
        f"{'a run is' if len(runs) == 1 else 'runs are'} already {joined(states)} on {ref}"
    )


def open_address_note(runs, repo):
    """Every run that held a dispatch, named by its address.

    One run reads as it always has. More than one is every address the listing gave, joined
    as one clause, and a run without one is said to carry none rather than dropped: it is
    still a run this audit will conclude in, and a reader counting the runs that held the
    press needs all of them.
    """
    addresses = [run_address(run, repo) for run in runs]
    if len(addresses) == 1:
        address = addresses[0]
        return (
            f"the run holding it is {address}"
            if address
            else "the run holding it carries no address"
        )
    named = [address or "one the API gave no address for" for address in addresses]
    return f"the runs holding it are {joined(named)}"


def highest_id(body):
    """The highest run id in a listing, or 0 when it names none.

    Read before a dispatch and compared with the listing after it: GitHub numbers runs
    upwards, so the run a dispatch created is the first one whose id is beyond every id
    the earlier lookup showed. A page that names no run — the workflow has none, or none
    this can read an id from — is 0, and then any run found afterwards is newer than what
    was seen.
    """
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        return 0
    ids = [
        run.get("id")
        for run in runs
        if isinstance(run, dict) and isinstance(run.get("id"), int)
    ]
    return max(ids, default=0)


def started_run(body, seen):
    """The newest run in a listing that is newer than `seen`, or None when there is none.

    The API answers newest first, so the first run past `seen` is the one the dispatch just
    created; a run at or below it was already there when the dedupe lookup was made, and
    naming that one would point a press's log at an earlier press's run.
    """
    runs = body.get("workflow_runs") if isinstance(body, dict) else None
    if not isinstance(runs, list):
        return None
    for run in runs:
        if not isinstance(run, dict):
            continue
        identifier = run.get("id")
        if isinstance(identifier, int) and identifier > seen:
            return run
    return None


def run_address(run, repo):
    """A run's web address: the one the API gave, or the one its id implies."""
    url = run.get("html_url")
    if isinstance(url, str) and url:
        return url
    identifier = run.get("id")
    if isinstance(identifier, int):
        return f"https://github.com/{repo}/actions/runs/{identifier}"
    return None


def started_note(repo, workflow, ref, seen, token=None, request=None, pause=None):
    """The clause naming the run a dispatch started, read from the listing after it.

    A press's log is the record of what it started, and a count alone leaves a reader to
    find each run among the audits' rows, so the address is printed beside the dispatch.
    The dispatch's own answer is a 204 with no body, so the run is the newest of the
    workflow's dispatch runs on `ref` whose id is past every id the dedupe lookup showed.
    GitHub writes it a moment after the answer, which is why the listing is read again a
    few times; a run still not named is said so rather than failing, because the dispatch
    itself succeeded and this only reports where it went.
    """
    why = "no newer run is listed yet"
    for attempt in range(STARTED_TRIES):
        if attempt:
            (pause or time.sleep)(STARTED_PAUSE)
        body, trouble = (request or ask)(started_url(repo, workflow, ref), token)
        if trouble is None and not isinstance(body, dict):
            trouble = (
                "api.github.com returned something this cannot read (not a JSON object)"
            )
        if trouble:
            why = trouble
            continue
        run = started_run(body, seen)
        if run is None:
            why = "no newer run is listed yet"
            continue
        address = run_address(run, repo)
        if address is None:
            why = "the run the API named carries no address"
            continue
        return f"; the run it started is {address}"
    return f"; the run it started is not named yet ({why})"


def submit(url, ref, token=None):
    """Ask GitHub to start a run of a workflow on `ref`; why it could not, or None.

    The answer is a 204 with no body, so the run it started is not in this answer: it is
    read from the listing afterwards, which is what `started_note` does. Every refusal is
    one message, as in `ask`, because the reader's next step is the same for all of them —
    check the token's scope, which is what `actions: write` is for.
    """
    payload = json.dumps({"ref": ref}).encode("utf-8")
    headers = {
        "User-Agent": "check-audit-runs",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20):
            return None
    except urllib.error.HTTPError as error:
        return f"api.github.com answered HTTP {error.code}"
    except urllib.error.URLError as error:
        return f"cannot reach api.github.com: {error.reason}"
    except OSError as error:
        return f"api.github.com returned something this cannot read ({error})"


def dispatch_note(run, now, bound):
    """Why an audit was dispatched, in the line the repair prints for it.

    The moment the age is measured from is printed with it, as `verdict` prints it: the line
    for an audit a press left alone carries the same finding as the one for an audit it
    started, and a log read beside the audits' own rows has to say which success it counts
    from. The refusal a lowered bound prints reads it too.
    """
    if run is None:
        return "has no successful run at all"
    moment = moment_of(run)
    if moment is None:
        return "last succeeded at a date the API did not make readable"
    age = (now - moment).total_seconds() / 3600.0
    return (
        f"last succeeded {age:.1f}h ago ({moment.strftime(STAMP)}), past the "
        f"{bound:g}h bound"
    )


def schedule_dispatch_note(run, now, bound):
    """Why a scheduled workflow was started, in the line the press prints for it.

    The finding `other_verdict` prints, without the advice a judged run gives: a press that
    starts the workflow is what the reader of this log is looking for, and the moment the
    age is measured from is printed with it so the line can be read beside that workflow's
    own rows. The conclusion is carried as text because a red schedule still answers whether
    the cron fired.
    """
    if run is None:
        return "has no run its `schedule` created"
    moment = moment_of(run)
    if moment is None:
        return "last fired its `schedule` at a date the API did not make readable"
    age = (now - moment).total_seconds() / 3600.0
    conclusion = run.get("conclusion")
    by = f", {conclusion}" if isinstance(conclusion, str) and conclusion else ""
    return (
        f"last fired its `schedule` {age:.1f}h ago ({moment.strftime(STAMP)}{by}), past "
        f"the {bound:g}h bound its own cron allows"
    )


def press_step_summary(lines, bound, ref):
    """Append what a press did to the run's step summary, when the run has one.

    A hand dispatch's log is read by whoever pressed it and by whoever finds the run
    afterwards; the summary on that run's own page is the part that outlives the log. The
    lines written are the ones the log carried, so the two cannot come to say different
    things. They go in a fenced block rather than a table because they are sentences this
    script builds with answers the API gave it quoted: a table would have to escape every
    cell to stop a hostile answer rewriting the page, where a fence only has to be longer
    than the backticks it wraps. Writing is best effort, as the main-health audit's summary
    is: a file that cannot be written is a warning and never a failure, because the press's
    verdict is about the audits and not about this file.
    """
    path = os.environ.get(STEP_SUMMARY)
    if not path or not lines:
        return False
    # One backtick longer than any run the lines carry, or an answer the API quoted could
    # close the block and write the rest of the page itself.
    ticks = re.findall(r"`+", "\n".join(lines))
    fence = "`" * max(3, max((len(tick) for tick in ticks), default=0) + 1)
    rows = [
        "## Audits dispatched by a press",
        "",
        f"A press at a {bound:g}h bound on {ref}. What it printed, in order:",
        "",
        fence,
        *lines,
        fence,
        "",
    ]
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(rows) + "\n")
    except OSError as error:
        print(
            f"warning: could not write the step summary {path}: {error}",
            file=sys.stderr,
        )
        return False
    return True


def pull_request_ref():
    """The head, base and number GitHub gives a pull request run, or None."""
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        return None
    values = tuple(
        os.environ.get(key)
        for key in ("PR_HEAD_SHA", "PR_BASE_SHA", "PR_NUMBER")
    )
    return values if all(values) else None


def rollback_candidate(name, state, body, args):
    """Whether this run can excuse a stale Pin audit with a Pin review."""
    if args.dispatch_stale or name != PIN_AUDIT or state is not False:
        return False
    return newest_success(body) is not None


def main(argv=None, request=None, send=None, now=None, pause=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY"),
        help="owner/name; defaults to $GITHUB_REPOSITORY, which a workflow sets",
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=MAX_AGE_HOURS,
        help=f"hours a last success may be old (default: {MAX_AGE_HOURS:g})",
    )
    parser.add_argument(
        "--grace-minutes",
        type=float,
        default=GRACE_MINUTES,
        help=(
            "minutes a tip of main must be old before a run missing at it is judged, so "
            f"the audit runs a merge creates can be written first (default: {GRACE_MINUTES:g})"
        ),
    )
    parser.add_argument(
        "--dispatch-stale",
        action="store_true",
        help=(
            "start a run for each stale audit instead of failing, judging each on the ref "
            "it dispatches on and skipping one that already has a run queued or working "
            "there; a bound below the default is refused while any audit is already past "
            "it; needs a token with `actions: write`"
        ),
    )
    parser.add_argument(
        "--ref",
        default="main",
        help="branch to judge and dispatch on (default: main)",
    )
    args = parser.parse_args(argv)
    # `float` takes NaN, infinity and negatives, and `timedelta` then either raises or,
    # for a negative bound, quietly judges nothing: the bound is a length of time.
    if not math.isfinite(args.grace_minutes) or args.grace_minutes < 0:
        parser.error("--grace-minutes must be a number of minutes, 0 or more")

    names = audits()
    # Every workflow the tree schedules, and the ones with no watch of their own. Read once,
    # so the bound each schedule is aged against and the loop that ages it cannot disagree.
    scheduled = scheduled_workflows()
    others = other_scheduled(scheduled)
    if not names:
        print(
            "FAIL: no `*-audit.yml` under .github/workflows, so there is no scheduled "
            "audit to watch: a workflow renamed out of that spelling stops being checked "
            "by this, which is not the same as being fresh",
            file=sys.stderr,
        )
        return 1
    if not args.repo:
        print(
            "FAIL: no repository: pass --repo owner/name, or set GITHUB_REPOSITORY, "
            "which a workflow sets",
            file=sys.stderr,
        )
        return 1

    token = os.environ.get("GITHUB_TOKEN") or None
    moment_now = now or datetime.now(timezone.utc)
    fresh = stale = unknown = dispatched = queued = missed = 0
    # The audits this tree adds and `main` does not carry yet, so nothing about them is
    # judged: counted once each, and named in the summary. `not_yet` is the ones the tip
    # could not be judged for, so the summary says that rather than claiming every audit ran.
    added = 0
    not_yet = []
    # The schedules the audits' lines do not cover, which the press starts as well.
    sched_started = sched_stale = sched_held = sched_unknown = sched_waiting = 0

    # A bound below this script's own is the drill: it starts audits the watchdog would
    # still call fresh, which is the only way to reach the dedupe lookup and the dispatch
    # POST on GitHub when the tree is green. Every run it starts becomes that audit's last
    # success, so an audit that is *already* past the bound would have its finding — the
    # cron that has stopped, which is what this script exists to report — replaced by a
    # fresh success for the next `MAX_AGE_HOURS`. Those rows cannot be told apart
    # afterwards: a drill's audit run and a repair's are the same `workflow_dispatch` of
    # the same workflow on the same ref by the same bot, and the inputs a dispatch carries
    # are not on the run it creates, so excluding the drill's would need a `run-name` in
    # each audit naming an input the dispatcher passes. So the press refuses instead,
    # before anything is started: a drill is for a tree the watchdog calls fresh, and the
    # default bound is what repairs one it does not.
    read = {}

    def success(name):
        """One audit's newest success, asked once and shared with the loop below.

        The drill reads every audit before it decides, and the loop then judges from the
        same answers: still one request per audit, moved earlier.
        """
        if name in read:
            return read[name]
        body, problem = (request or ask)(runs_url(args.repo, name, args.ref), token)
        if problem is None and not isinstance(body, dict):
            # A 200 carrying something other than an object is unreadable, not a workflow
            # with no runs: calling it "never succeeded" would blame the schedule for an
            # answer this could not parse.
            problem = "api.github.com returned something this cannot read (not a JSON object)"
        read[name] = (body, problem)
        return body, problem

    # The lines this mode prints, kept in the same words for the run's step summary: a
    # reader who finds the run afterwards reads its own page and not the log, so the summary
    # is written from these rather than rebuilt beside them.
    press = []

    def say(message, problem=False):
        press.append(message)
        print(message, file=sys.stderr if problem else sys.stdout)

    # Whether an audit's workflow file is at the commit being judged, asked once per audit
    # and commit and only when there is no success to judge: that is the shape of a workflow
    # the tree under review adds, which has no run on `main` to age or to find at the tip.
    # Both faults would then be reported against a change that has not landed, so the audit
    # waits instead, from the merge that lands it. The answer is kept per commit because the
    # tip can move between the read and this lookup, and a 404 read at one commit must not
    # excuse the next. Zero requests are spent on a repository whose audits all run, and an
    # answer this cannot read is no answer, so an outage cannot excuse a silent audit.
    on_main = {}

    def here(name, ref):
        if (name, ref) not in on_main:
            body, problem = (request or ask)(contents_url(args.repo, name, ref), token)
            if problem is None and not (isinstance(body, dict) and body.get("path")):
                problem = "api.github.com returned something this cannot read (not a file)"
            if problem is None:
                on_main[(name, ref)] = True
            elif "HTTP 404" in problem:
                on_main[(name, ref)] = False
            else:
                on_main[(name, ref)] = None
        return on_main[(name, ref)]

    # Whether an audit has ever run on the ref being judged, whatever conclusion that run
    # reached. GitHub dispatches a workflow on a branch it has run on even when the file has
    # left the default branch, so the file lookup alone is not what decides that a press has
    # nothing to start. Asked once per audit and ref, and only where the file lookup says
    # `main` does not carry the audit: a repository whose audits all run there spends
    # nothing on it.
    ran = {}

    def has_run(name, ref):
        if (name, ref) not in ran:
            body, problem = (request or ask)(any_runs_url(args.repo, name, ref), token)
            if problem is None and not isinstance(body, dict):
                problem = "api.github.com returned something this cannot read (not a JSON object)"
            if problem is None:
                ran[(name, ref)] = newest_run(body) is not None
            else:
                ran[(name, ref)] = None
        return ran[(name, ref)]

    # A recorded start dates the cron that landed with it, and the wait a schedule with no
    # run is given is measured from that moment, so an edit to either half alone leaves a
    # wait that certifies nothing. Read once, before either mode judges anything: both age
    # from these entries, and through `say` a press writes them to its summary too.
    drifted = 0
    for name in sorted(scheduled):
        problem = record_drift(name, scheduled[name])
        if problem:
            drifted += 1
            say(f"FAIL: {problem}", problem=True)
    # The nightly's record is one entry rather than a mapping, so it is read beside them
    # rather than in them. The press does not age `ci.yml`, but it reports this all the
    # same: a record that no longer describes its file is wrong in either mode, and a press
    # that stayed quiet about it would be the one run that did.
    problem = nightly_drift()
    if problem:
        drifted += 1
        say(f"FAIL: {problem}", problem=True)

    if args.dispatch_stale and args.max_age_hours < MAX_AGE_HOURS:
        overdue = []
        for name in names:
            body, problem = success(name)
            if problem is None:
                run = newest_success(body)
                if (
                    run is None
                    and here(name, MAIN) is False
                    and has_run(name, args.ref) is False
                ):
                    # A workflow `main` does not carry can be dispatched on this ref only
                    # when it has run there, so a press that would start it has something
                    # to offer this audit then, and nothing when it never ran on the ref.
                    continue
                state, _ = verdict(name, run, moment_now, MAX_AGE_HOURS)
                if state is False:
                    overdue.append(name)
        if overdue:
            for name in overdue:
                body, _ = success(name)
                note = dispatch_note(newest_success(body), moment_now, MAX_AGE_HOURS)
                say(
                    f"FAIL: {name} {note}, so this {args.max_age_hours:g}h press would "
                    "start it, and the success that start produces would stand in for that "
                    f"finding for the next {MAX_AGE_HOURS:g}h; nothing was dispatched: "
                    "press again at the default "
                    f"{MAX_AGE_HOURS:g}h bound, which repairs it",
                    problem=True,
                )
            say(
                f"refused: {len(overdue)} audit(s) already past the {MAX_AGE_HOURS:g}h "
                f"bound, so the {args.max_age_hours:g}h press started nothing"
            )
            press_step_summary(press, args.max_age_hours, args.ref)
            return 1

    rollback = None
    for name in names:
        body, problem = success(name)
        if problem:
            state = None
            message = f"{name}: {problem}, so nothing is known about it"
        elif (
            newest_success(body) is None
            and here(name, MAIN) is False
            and has_run(name, args.ref) is False
        ):
            state = "new"
            message = (
                f"{name} is not on {MAIN} yet, so it has never run there: the merge that "
                "lands it creates its first run, and this check judges it from then on"
            )
        else:
            state, message = verdict(
                name, newest_success(body), moment_now, args.max_age_hours
            )
            # A rollback pull request can remove the bad pin that made Pin audit stale on
            # `main`, but required Validate still reads `main`'s last success. On a pull
            # request only, accept that Pin review ran its pin check and passed on its head
            # and current base as proof that the merged tree passes: the merge's push runs
            # Pin audit on the repaired `main`. A review that skipped the pin check or ran
            # against an earlier base proves nothing, and a review still in flight is
            # awaited for a bounded time before it is refused.
            event = pull_request_ref()
            if (
                rollback_candidate(name, state, body, args)
                and event is not None
            ):
                head, base, number = event
                lookup = lookup_with(request, token)
                if pin_review_checked(
                    args.repo, (head, base, number), lookup, pause
                ):
                    stale_message = message
                    message = (
                        f"{name} last succeeded on {MAIN} more than the "
                        f"{args.max_age_hours:g}h bound ago, but {PIN_REVIEW}'s pin "
                        f"check passed on this pull request's head {head[:7]} "
                        f"against base {base[:7]}: the merge runs Pin audit on {MAIN}"
                    )
                    rollback = (base, stale_message, message)
        # The count the documentation points at instead of writing down, asked for every
        # audit on every judged run and printed whatever the audit's own state is: it
        # records what the trigger has done rather than judging the audit. An answer that
        # cannot be read is printed and changes nothing, as with every other request here;
        # the repair mode skips it, reading only what a dispatch needs.
        if not args.dispatch_stale:
            counted, trouble = (request or ask)(
                schedule_runs_url(args.repo, name), token
            )
            print(f"record {scheduled_note(name, counted, trouble)}")
        if name == PIN_AUDIT and rollback is not None:
            continue  # Report the exemption after the later tip lookups.
        if state == "new":
            added += 1
            say(f"waiting {message}")
        elif state is None:
            unknown += 1
            say(f"unknown {message}")
        elif state:
            fresh += 1
            say(f"ok {message}")
        elif not args.dispatch_stale:
            stale += 1
            print(f"FAIL: {message}", file=sys.stderr)
        else:
            # The finding that made the audit stale is printed on either line this mode can
            # reach, because a press that leaves the audit alone is all its log says about
            # that fault until the next press: the summary counts what the press left stale,
            # and a held audit is not in that count, so the finding cannot be read off it.
            # `dispatch_note` is what the two lines share, so they quote one date.
            note = dispatch_note(newest_success(body), moment_now, args.max_age_hours)
            # The audit is stale, which is what this mode exists to repair, so the one
            # question left is whether something is already on its way to the ref this press
            # would start it on: a dispatch beside a run that has not concluded doubles the
            # issue comment and nothing else, while a run queued on another ref is not this
            # ref's and must not suppress the dispatch.
            waiting, trouble = (request or ask)(
                open_runs_url(args.repo, name, args.ref), token
            )
            if trouble is None and not isinstance(waiting, dict):
                trouble = (
                    "api.github.com returned something this cannot read (not a JSON object)"
                )
            if trouble:
                unknown += 1
                say(
                    f"unknown {name}: {trouble}, so nothing was dispatched for it: it may "
                    "already have a run on its way"
                )
                continue
            # What the lookup before this dispatch showed, so the run found afterwards can
            # be told apart from the ones already there: GitHub numbers runs upwards.
            seen = highest_id(waiting)
            held = open_runs(waiting)
            if held:
                queued += 1
                # Every run that held the dispatch is named by its address, as the started
                # one is: whether this audit's fault was already going to be reported, or
                # the repair was simply skipped, is the question a reader of this log has —
                # and a run queued behind a working one answers it too.
                say(
                    f"queued {name}: it {note}, and {open_status_note(held, args.ref)}, "
                    "so nothing "
                    f"was dispatched for it; {open_address_note(held, args.repo)}"
                )
                continue
            trouble = (send or submit)(dispatch_url(args.repo, name), args.ref, token)
            if trouble:
                stale += 1
                say(
                    f"FAIL: {message}; dispatching it on {args.ref} failed as well, so it "
                    f"will stay stale: {trouble}",
                    problem=True,
                )
                continue
            dispatched += 1
            started = started_note(
                args.repo, name, args.ref, seen, token, request, pause
            )
            say(f"dispatched {name} on {args.ref}: it {note}{started}")

    # The schedules the audits' lines do not cover: `codeql.yml`'s weekly scan and every
    # other workflow the tree schedules. A red line from one of them named only the Actions
    # tab, because this mode started an audit and nothing else. Each is judged by the
    # question its own line asks — the newest run its `schedule` created, whatever it
    # concluded, against the longest slot its cron allows plus a day — and one that is stale
    # is started on the ref the press judges, when the file carries a `workflow_dispatch`,
    # with the same lookup for a run already on its way as an audit. What that cannot do is
    # make the cron fire: no request creates a `schedule` run, so these are counted as
    # started rather than fresh and every line for one says the cron's question is open.
    # `ci.yml` is not in the set: the press does not judge the tip of `main`, and the
    # nightly's line is that watch's own failure.
    if args.dispatch_stale:
        sched_starts = [CODEQL_WORKFLOW] + [
            name for name in others if name != CODEQL_WORKFLOW
        ]
        for name in sched_starts:
            bound, unreadable = schedule_bound(scheduled.get(name) or [])
            if bound is None:
                # Nothing here can say whether this schedule is stale, so nothing is
                # started for it: the judged run is where an unreadable cron is a failure,
                # and a bound invented here would be a schedule started by a guess.
                sched_unknown += 1
                what = (
                    f"the cron {unreadable!r}, which this cannot read a slot from"
                    if unreadable
                    else "no `schedule:` cron this can read"
                )
                say(
                    f"unknown {name}: it carries {what}, so nothing said whether its "
                    "schedule is stale and nothing was dispatched for it; the judged run "
                    "names it"
                )
                continue
            body, trouble = (request or ask)(
                schedule_runs_url(args.repo, name), token
            )
            if trouble is None and not isinstance(body, dict):
                trouble = (
                    "api.github.com returned something this cannot read (not a JSON "
                    "object)"
                )
            if trouble:
                sched_unknown += 1
                say(
                    f"unknown {name}: {trouble}, so nothing was dispatched for it: it may "
                    "need a run and this cannot tell"
                )
                continue
            run = newest_run(body)
            since, due = schedule_start(name, scheduled.get(name) or [])
            state, line = other_verdict(name, run, moment_now, bound, since, due)
            if state == "fired":
                say(f"ok {line}")
                continue
            if state == "waiting":
                sched_waiting += 1
                say(f"waiting {line}")
                continue
            if state == "unknown":
                sched_unknown += 1
                say(f"unknown {line}")
                continue
            if state == "unstarted":
                # No recorded start, so nothing here says whether the cron is dropping runs
                # or has not come round: starting it would be a guess, and the judged run
                # is where the missing record fails.
                sched_unknown += 1
                say(f"unknown {line}; nothing was dispatched for it")
                continue
            # `missed` or `overdue`: the cron has stopped creating runs or never started,
            # which is what this press can deliver once by starting the workflow itself.
            if state == "overdue":
                red = due + timedelta(hours=bound)
                note = (
                    "has no run its `schedule` created since its schedule reached `main` "
                    f"at {since.strftime(STAMP)}: its first slot was {due.strftime(STAMP)} "
                    f"and the {bound:g}h bound from it ran out at {red.strftime(STAMP)}"
                )
            else:
                note = schedule_dispatch_note(run, moment_now, bound)
            if not dispatchable(name):
                sched_stale += 1
                say(
                    f"FAIL: {name}: it {note}, and it carries no `workflow_dispatch`, so "
                    "this press cannot start it: re-enable its schedule in the Actions tab",
                    problem=True,
                )
                continue
            waiting_body, trouble = (request or ask)(
                open_runs_url(args.repo, name, args.ref), token
            )
            if trouble is None and not isinstance(waiting_body, dict):
                trouble = (
                    "api.github.com returned something this cannot read (not a JSON "
                    "object)"
                )
            if trouble:
                sched_unknown += 1
                say(
                    f"unknown {name}: {trouble}, so nothing was dispatched for it: it may "
                    "already have a run on its way"
                )
                continue
            seen = highest_id(waiting_body)
            held = open_runs(waiting_body)
            if held:
                sched_held += 1
                # The same clause and address as an audit's held line, with this
                # workflow's finding in front of it and the ref the lookup asked about.
                say(
                    f"queued {name}: it {note}, and "
                    f"{open_status_note(held, args.ref)}, so nothing was dispatched for it; "
                    f"{open_address_note(held, args.repo)}"
                )
                continue
            trouble = (send or submit)(dispatch_url(args.repo, name), args.ref, token)
            if trouble:
                sched_stale += 1
                say(
                    f"FAIL: {name}: it {note}, and dispatching it on {args.ref} failed as "
                    f"well, so its schedule's work is still missing: {trouble}",
                    problem=True,
                )
                continue
            sched_started += 1
            started = started_note(
                args.repo, name, args.ref, seen, token, request, pause
            )
            say(
                f"dispatched {name} on {args.ref}: it {note}{started}; that is the "
                "workflow's work now and not its cron, because no dispatch creates a "
                "`schedule` run, so a cron still silent at the next judged run is "
                "reported again"
            )
        if sched_starts:
            say(
                f"on {args.ref}: {sched_started} of {len(sched_starts)} scheduled "
                "workflow(s) started, "
                f"{sched_stale} left stale, {sched_held} held by a run, "
                f"{sched_unknown} unknown, {sched_waiting} waiting"
            )

    # One step further out: the nightly run itself. `ci.yml`'s `schedule` is the only run
    # that judges a tip of `main` nothing else touches, and nothing else here would notice
    # the cron stopping — the audits' successes are their own, and the tip lookup reads the
    # audits' runs at the tip. Filtered by the event, because the workflow runs all day on
    # pushes and its newest run would read as a fresh cron forever.
    nightly = ""
    nightly_clause = ""
    if not args.dispatch_stale:
        nightly_body, nightly_trouble = (request or ask)(
            schedule_runs_url(args.repo), token
        )
        if nightly_trouble is None and not isinstance(nightly_body, dict):
            nightly_trouble = (
                "api.github.com returned something this cannot read (not a JSON object)"
            )
        if nightly_trouble:
            nightly = "unknown"
            nightly_clause = f"nothing is known about the nightly {NIGHTLY_WORKFLOW}"
            print(
                f"unknown {NIGHTLY_WORKFLOW}: {nightly_trouble}, so nothing is known "
                "about its nightly run"
            )
        else:
            nightly_since, nightly_due = nightly_start()
            nightly, nightly_line = schedule_verdict(
                NIGHTLY_WORKFLOW,
                newest_run(nightly_body),
                moment_now,
                args.max_age_hours,
                nightly_since,
                nightly_due,
            )
            if nightly == "never":
                # An absence still inside its wait says nothing this can fail on yet, but
                # it does leave one question open: whether GitHub's scheduler is firing
                # anything here at all. Read once, only on this path, and never a failure
                # of its own.
                other_body, other_trouble = (request or ask)(
                    any_schedule_runs_url(args.repo), token
                )
                if other_trouble is None and not isinstance(other_body, dict):
                    other_trouble = (
                        "api.github.com returned something this cannot read (not a JSON "
                        "object)"
                    )
                nightly_line += silence_note(
                    NIGHTLY_WORKFLOW,
                    None if other_trouble else newest_run(other_body),
                    other_trouble,
                    moment_now,
                )
                nightly_clause = f"the nightly {NIGHTLY_WORKFLOW} has never fired here"
                print(f"waiting {nightly_line}")
            elif nightly == "fired":
                nightly_clause = f"the nightly {NIGHTLY_WORKFLOW} fired"
                print(f"ok {nightly_line}")
            elif nightly == "unknown":
                nightly_clause = f"nothing is known about the nightly {NIGHTLY_WORKFLOW}"
                print(f"unknown {nightly_line}")
            elif nightly == "overdue":
                missed += 1
                nightly_clause = (
                    f"the nightly {NIGHTLY_WORKFLOW} has produced no run since its schedule "
                    "reached main"
                )
                print(f"FAIL: {nightly_line}", file=sys.stderr)
            else:
                missed += 1
                nightly_clause = f"the nightly {NIGHTLY_WORKFLOW} has stopped firing"
                print(f"FAIL: {nightly_line}", file=sys.stderr)

    # A step out again: the weekly scan. Its cron is not the only run of that workflow, so
    # this is not about a tip going unjudged — it is the only run that re-reads unchanged
    # code, and nothing else would report it stopping. The run aged is the workflow's newest
    # success of any trigger, so a dispatch that read the same code against the same queries
    # clears this line. The cron's own firing is recorded below, not judged here.
    codeql = ""
    codeql_clause = ""
    # The bound is read from the cron this workflow carries now, so a schedule edited to a
    # different cadence moves its own bound with it instead of keeping a number written
    # beside it, which is how a daily cron came to be judged against eight days. A cron this
    # cannot read a slot from fails here rather than being aged against a number nothing
    # derived: that is the difference between a watch and a row nobody ages.
    weekly_bound, unreadable = schedule_bound(scheduled.get(CODEQL_WORKFLOW) or [])
    if not args.dispatch_stale and weekly_bound is None:
        missed += 1
        codeql_clause = f"the weekly {CODEQL_WORKFLOW} scan cannot be aged"
        print(
            f"FAIL: .github/workflows/{CODEQL_WORKFLOW} "
            + (
                f"carries the cron {unreadable!r}, which this cannot read a slot from"
                if unreadable
                else "carries no `schedule:` cron this can read"
            )
            + ", so the weekly scan it starts is watched by nothing; "
            "`Tools/check-workflows.py` holds that schedule in place",
            file=sys.stderr,
        )
    elif not args.dispatch_stale:
        # Asked before the success lookup, so an unreadable answer there cannot hide it.
        scan_body, scan_trouble = (request or ask)(
            schedule_runs_url(args.repo, CODEQL_WORKFLOW), token
        )
        print(
            "record "
            + scan_record_note(CODEQL_WORKFLOW, scan_body, scan_trouble, moment_now)
        )
        codeql_body, codeql_trouble = (request or ask)(
            runs_url(args.repo, CODEQL_WORKFLOW, args.ref), token
        )
        if codeql_trouble is None and not isinstance(codeql_body, dict):
            codeql_trouble = (
                "api.github.com returned something this cannot read (not a JSON object)"
            )
        if codeql_trouble:
            codeql_clause = f"nothing is known about the weekly {CODEQL_WORKFLOW} scan"
            print(
                f"unknown {CODEQL_WORKFLOW}: {codeql_trouble}, so nothing is known "
                "about its weekly scan"
            )
        else:
            codeql_since, codeql_due = schedule_start(
                CODEQL_WORKFLOW, scheduled.get(CODEQL_WORKFLOW) or []
            )
            codeql, codeql_line = weekly_verdict(
                CODEQL_WORKFLOW,
                newest_run(codeql_body),
                moment_now,
                weekly_bound,
                codeql_since,
                codeql_due,
            )
            if codeql == "fresh":
                codeql_clause = f"the weekly {CODEQL_WORKFLOW} scan is fresh"
                print(f"ok {codeql_line}")
            elif codeql == "missed":
                missed += 1
                codeql_clause = f"the weekly {CODEQL_WORKFLOW} scan is stale"
                print(f"FAIL: {codeql_line}", file=sys.stderr)
            elif codeql == "unknown":
                codeql_clause = f"nothing is known about the weekly {CODEQL_WORKFLOW} scan"
                print(f"unknown {codeql_line}")
            elif codeql == "waiting":
                codeql_clause = (
                    f"the weekly {CODEQL_WORKFLOW} scan has no successful run here"
                )
                print(f"waiting {codeql_line}")
            else:
                # `overdue` and `unstarted`: a cron that has had its first slot and the
                # bound without producing a run, or one no recorded start can age. Both are
                # failures, because a `waiting` with no end is a check that certifies
                # nothing.
                missed += 1
                codeql_clause = (
                    f"the weekly {CODEQL_WORKFLOW} scan has no successful run since its "
                    "schedule reached main"
                    if codeql == "overdue"
                    else f"the weekly {CODEQL_WORKFLOW} scan has no start point to age"
                )
                print(f"FAIL: {codeql_line}", file=sys.stderr)

    # The rest of the tree's schedules: the ones with no watch of their own. `macos.yml`'s
    # daily macOS checks and `security-scan.yml`'s weekly scan are the two today, and a cron
    # added to a third workflow is judged here on the next run instead of landing unwatched,
    # which is what a list in this file would have let happen.
    others_clause = ""
    other_missed = other_fired = other_unjudged = other_unstarted = 0
    if not args.dispatch_stale:
        for name in others:
            bound, unreadable = schedule_bound(scheduled[name])
            if bound is None:
                missed += 1
                other_missed += 1
                print(
                    f"FAIL: .github/workflows/{name} "
                    + (
                        f"carries the cron {unreadable!r}, which this cannot read a slot "
                        "from"
                        if unreadable
                        else "carries a `schedule:` with no `- cron:` entry this can read"
                    )
                    + ", so the run it starts on a schedule is watched by nothing",
                    file=sys.stderr,
                )
                continue
            body, trouble = (request or ask)(
                schedule_runs_url(args.repo, name), token
            )
            if trouble is None and not isinstance(body, dict):
                trouble = (
                    "api.github.com returned something this cannot read (not a JSON "
                    "object)"
                )
            if trouble:
                other_unjudged += 1
                print(
                    f"unknown {name}: {trouble}, so nothing is known about its `schedule`"
                )
                continue
            since, due = schedule_start(name, scheduled[name])
            state, line = other_verdict(
                name, newest_run(body), moment_now, bound, since, due
            )
            if state == "fired":
                other_fired += 1
                print(f"ok {line}")
            elif state == "missed":
                missed += 1
                other_missed += 1
                print(f"FAIL: {line}", file=sys.stderr)
            elif state == "unknown":
                other_unjudged += 1
                print(f"unknown {line}")
            elif state == "waiting":
                other_unjudged += 1
                print(f"waiting {line}")
            else:
                # `overdue` and `unstarted`, counted apart from a cron that fired and aged
                # out: "stopped firing" is not what an unrecorded schedule did.
                missed += 1
                if state == "overdue":
                    other_missed += 1
                else:
                    other_unstarted += 1
                print(f"FAIL: {line}", file=sys.stderr)
        clauses = []
        if other_missed:
            clauses.append(
                f"{other_missed} of {len(others)} other scheduled workflow(s) stopped "
                "firing"
            )
        if other_unstarted:
            clauses.append(
                f"{other_unstarted} of {len(others)} other scheduled workflow(s) have no "
                "start point to age against"
            )
        elif not clauses and other_unjudged:
            clauses.append(
                f"{other_unjudged} of {len(others)} other scheduled workflow(s) not judged"
            )
        elif not clauses and others:
            clauses.append(f"{len(others)} other scheduled workflow(s) fired")
        others_clause = "; ".join(clauses)

    # The other half: the merge to `main` that no audit was created for. The tip is read
    # once for all five, because it is the branch's own and each audit asks the same
    # question of it, and `--dispatch-stale` does not judge it: that mode repairs stale
    # audits, and a missing run at the tip is not one it can dispatch.
    uncovered = unjudged = 0
    pushes = ""
    if not args.dispatch_stale:
        commits_body, problem = (request or ask)(commits_url(args.repo), token)
        tip = tip_of(commits_body) if problem is None else None
        if problem is None and tip is None:
            problem = "api.github.com returned something this cannot read (not a commit)"
        # Two runs cannot judge the tip. The push that landed it is still creating the
        # four runs this looks for, so its own run of this step would call it skipped; and
        # a tag build — `release.yml` calling this workflow, which receives the caller's tag
        # push as its own event, so the event cannot tell it apart — is releasing a commit
        # that is not main's tip at all. The ref is what separates that: only a branch head
        # or a pull request is judging `main`.
        event = os.environ.get("GITHUB_EVENT_NAME")
        ref = os.environ.get("GITHUB_REF")
        off_branch = ref is not None and not (
            ref.startswith("refs/heads/") or event == "pull_request"
        )
        running_as_tip = event == "push" and tip is not None and (
            os.environ.get("GITHUB_SHA") == tip["sha"]
        )
        if off_branch:
            print(
                f"ok this run is for {ref}, not {MAIN}'s tip: a tag release judges its own "
                "commit, so the tip is not judged"
            )
        elif running_as_tip:
            print(
                f"ok {MAIN} is at {tip['sha'][:7]} and this run is that push: the audit "
                "runs it is creating are not judged yet"
            )
        young = None
        grace = timedelta(minutes=args.grace_minutes)
        judgements = {}
        for attempt in (1, 2):
            if off_branch or running_as_tip:
                break
            # A merge that landed a moment ago is the case this must not call skipped:
            # GitHub writes the five audit runs shortly after the push, and this step can
            # read the new tip in the gap before they exist. The commit then does not move,
            # so a later run judges it with the runs present. That is measured on the
            # second attempt too, because the tip it judges may be one that landed since
            # the first. A committer date ahead of this clock counts as no age at all, so
            # clock skew cannot hold a tip unjudged and `--grace-minutes 0` still judges.
            if tip is not None:
                age = moment_now - tip["moment"]
                if age < timedelta(0):
                    age = timedelta(0)
                if age < grace:
                    young = age
                    break
            judgements = {}
            for name in names:
                if tip is None:
                    judgements[name] = (
                        None,
                        f"{name}: the tip of {MAIN} could not be read ({problem}), so its "
                        "runs there are not judged",
                    )
                    continue
                body, problem = (request or ask)(
                    runs_at_url(args.repo, name, tip["sha"]), token
                )
                shas = None if problem else ran_for(body)
                if problem is None and shas is None:
                    problem = (
                        "api.github.com returned something this cannot read (not a run list)"
                    )
                if problem:
                    judgements[name] = (
                        None,
                        f"{name}: {problem}, so its runs there are not judged",
                    )
                else:
                    state, message = coverage(name, tip, shas)
                    if state is False:
                        # The excuse is for a workflow `main` does not carry at all. An
                        # audit that has succeeded before and has no run at this tip is
                        # the merge this exists to report, even when its file has since
                        # left the branch, so the success is read before the lookup.
                        served, trouble = success(name)
                        if trouble is None and newest_success(served) is None:
                            if here(name, tip["sha"]) is False:
                                state = "new"
                                message = (
                                    f"{name} is not on {MAIN} yet, so it has no run at "
                                    f"{tip['sha'][:7]} to judge: the merge that lands it "
                                    "creates its first run there"
                                )
                        elif trouble is not None and here(name, tip["sha"]) is not True:
                            # The success history is what says whether the file matters, and
                            # it could not be read: whether this audit ran before is
                            # unknown, so a tip with no run for it is unknown too. A file
                            # at the tip is the one other answer that says the audit
                            # belongs there, and that keeps the failure.
                            state = None
                            message = (
                                f"{name} has no run at {tip['sha'][:7]}, and the success "
                                f"history that would excuse it on {MAIN} could not be "
                                f"read ({trouble}), so its coverage is unknown"
                            )
                    judgements[name] = (state, message)
            if not any(state is False for state, _ in judgements.values()):
                break
            if attempt == 2:
                break
            # The tip can move between the read above and these lookups, and the newer
            # commit's run is the one that covers the merge: read it again before failing.
            again_body, problem = (request or ask)(commits_url(args.repo), token)
            again = tip_of(again_body) if problem is None else None
            if again is None:
                # Which commit covers the merge is now unknown, and an answer this could
                # not read is never a failure: the red would be this tool's own outage.
                # A rollback exemption accepted earlier cannot stand without this read.
                tip = None
                problem = problem or (
                    "api.github.com returned something this cannot read (not a commit)"
                )
                judgements = {
                    name: (
                        None,
                        f"{name}: {MAIN} could not be read again to confirm its tip "
                        f"({problem}), so its run there is unknown",
                    )
                    for name in names
                }
                break
            if again["sha"] == tip["sha"]:
                break
            tip = again
        if rollback is not None:
            base, stale_message, passed_message = rollback
            if tip is None or tip["sha"] != base:
                stale += 1
                say(f"FAIL: {stale_message}", problem=True)
            else:
                fresh += 1
                say(f"ok {passed_message}")

        if young is not None:
            judgements = {
                name: (
                    None,
                    f"{name}: not judged yet, because {MAIN} is at {tip['sha'][:7]} and "
                    f"that merge is {age_note(young)} old, under the "
                    f"{args.grace_minutes:g} min grace, so the audit runs it is creating may "
                    "not exist yet",
                )
                for name in names
            }
        for name in names:
            if name not in judgements:
                break
            state, message = judgements[name]
            if state == "new":
                not_yet.append(name)
                print(f"waiting {message}")
            elif state is None:
                if young is not None:
                    print(f"waiting {message}")
                    continue
                unknown += 1
                unjudged += 1
                print(f"unknown {message}")
            elif state:
                print(f"ok {message}")
            else:
                uncovered += 1
                print(f"FAIL: {message}", file=sys.stderr)

        if uncovered:
            pushes = f"{uncovered} audit(s) with no run at the tip of {MAIN}"
        elif not_yet and not unjudged:
            pushes = (
                f"{len(not_yet)} audit(s) are not on {MAIN} yet, so the tip could not be "
                "judged for them"
            )
        elif young is not None:
            pushes = (
                f"the tip of {MAIN} was not judged, because its merge is {age_note(young)} "
                "old and the audit runs for it may still be being created"
            )
        elif unjudged:
            pushes = f"{unjudged} audit(s) not judged at the tip of {MAIN}"
        elif off_branch:
            pushes = "the tip of main was not judged, because this run is releasing a tag"
        elif running_as_tip:
            pushes = (
                "the tip of main was not judged, because this run is the push that landed it"
            )
        else:
            pushes = f"every audit ran for the tip of {MAIN}"

    if args.dispatch_stale:
        # `left stale` and `held`, not `stale` and `already running`: an audit whose run is
        # already on its way is stale as well — the repair this mode exists for still has
        # not happened — so counting it as `stale` only when the dispatch failed made a
        # press that held an audit print `0 stale`, which reads as nothing stale on the
        # tree. What is left stale is what nothing is on its way for; what a run holds is
        # counted as held.
        # The ref leads, because every count after it is a count on that ref: the audits
        # judged there, the runs held there and the dispatches sent there.
        say(
            f"on {args.ref}: {fresh} of {len(names)} audit(s) fresh, {stale} left stale, "
            f"{dispatched} dispatched, {queued} held by a run, {unknown} unknown"
            + (f", {added} not on {MAIN} yet" if added else "")
            + (
                f", and {drifted} recorded start(s) no longer date their cron"
                if drifted
                else ""
            )
        )
        press_step_summary(press, args.max_age_hours, args.ref)
    else:
        clauses = [pushes, nightly_clause, codeql_clause, others_clause]
        if drifted:
            clauses.append(
                f"{drifted} recorded start(s) no longer date the cron their file carries"
            )
        print(
            f"{fresh} of {len(names)} audit(s) fresh, {stale} stale, {unknown} unknown"
            + (f", {added} not on {MAIN} yet" if added else "")
            + "; "
            + "; ".join(clause for clause in clauses if clause)
        )
    return 1 if stale or uncovered or missed or sched_stale or drifted else 0


if __name__ == "__main__":
    sys.exit(main())
