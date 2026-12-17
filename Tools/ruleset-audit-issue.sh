#!/bin/sh
# Compose the body of the issue `.github/workflows/ruleset-audit.yml` opens when the
# ruleset audit fails.
#
# The body has four shapes, one per way the run can end, and only the last happens on its
# own: a drilled run, a run that left no log at all, a run whose output named no check, and
# a run that found something. The four drills exercise those shapes on purpose, so those
# branches used to be exercised only when someone dispatched one. They live here instead of in the workflow's
# `run:` block so `Tools/test_ruleset_audit_issue.py` can feed this script a fake log and
# check the body for all four shapes, which means `Tools/run-tests.py` exercises every
# branch on every run; `Tools/check-workflows.py` then holds each drill to the branch that
# reaches it, and the sentence saying the failure was asked for to sitting inside that
# branch rather than anywhere in the body.
#
#     sh Tools/ruleset-audit-issue.sh --log PATH --run-url URL --trigger WORD
#         [--attempt N] [--observed-at EPOCH]
#         [--simulate_failure BOOL] [--simulate_drift BOOL]
#         [--simulate_silence BOOL] [--simulate_traceback BOOL]
#
# `--trigger` is how the run that filed the issue was started — `scheduled`, `push-triggered`
# or `dispatch-triggered`, derived by the workflow from `github.event_name` — and every branch
# opens with it. It used to say "scheduled" whatever started the run, so a merge and a hand
# dispatch filed an issue about a scheduled run that may never have happened.
#
# Each `--simulate_…` flag is the dispatch input of the same name. It is `true` on the run
# that asked for that drill and `false` — or empty, which is what an input renders to on a
# schedule — on every other, so nothing here decides anything on a real failure. The body
# goes to stdout. Nothing here reads GitHub, and the only file it reads is the cap script
# beside it.
#
# The body is capped at what GitHub accepts. An issue body past 65,536 characters is refused
# with a 422, and `gh issue create` then exits nonzero having filed nothing at all — the
# silence this reporter exists to break — while the log is the one input whose size nobody
# controls: a single line can hold a whole HTTP response. So the output quoted here keeps
# its first lines, each cut to a line, and says what it left out, rather than letting a
# short list be read as the whole finding.

set -u

# The cap on what the body quotes lives beside this script, in `Tools/cap-issue-body.sh`, so
# this reporter and the pin and main-health ones cut the same way and none of the three can
# keep a cap another lost. A checkout that fails leaves neither file, which the workflow
# covers with a body of its own.
body_dir=$(dirname "$0")

log=''
run_url=''
trigger=''
attempt=1
observed_at=0
simulate_failure=false
simulate_drift=false
simulate_silence=false
simulate_traceback=false

usage() {
    printf 'usage: %s --log PATH --run-url URL --trigger WORD [--attempt N] [--observed-at EPOCH] [--simulate_failure BOOL] [--simulate_drift BOOL] [--simulate_silence BOOL] [--simulate_traceback BOOL]\n' "${0##*/}" >&2
    exit 2
}

while [ "$#" -gt 0 ]; do
    option=$1
    shift
    [ "$#" -gt 0 ] || usage
    option_value=$1
    shift
    case $option in
        --log)
            log=$option_value
            ;;
        --run-url)
            run_url=$option_value
            ;;
        --attempt)
            attempt=$option_value
            ;;
        --observed-at)
            observed_at=$option_value
            ;;
        --trigger)
            trigger=$option_value
            ;;
        --simulate_failure)
            simulate_failure=$option_value
            ;;
        --simulate_drift)
            simulate_drift=$option_value
            ;;
        --simulate_silence)
            simulate_silence=$option_value
            ;;
        --simulate_traceback)
            simulate_traceback=$option_value
            ;;
        *)
            usage
            ;;
    esac
done

[ -n "$log" ] || usage
[ -n "$run_url" ] || usage
# Without it every branch would have to choose a trigger, and the one it used to choose was
# "scheduled": a workflow that stopped passing it would file a false one rather than fail.
[ -n "$trigger" ] || usage
case $attempt in
    '' | *[!0-9]*)
        printf '%s: --attempt takes digits, not %s\n' "${0##*/}" "$attempt" >&2
        exit 2
        ;;
esac
case $observed_at in
    '' | *[!0-9]*)
        printf '%s: --observed-at takes digits, not %s\n' "${0##*/}" "$observed_at" >&2
        exit 2
        ;;
esac

# A drill's value is the input a dispatch renders, so anything else is a mistake in the
# workflow rather than a false: reading `trueish` as off would file a drilled run's issue as
# a real fault, which is the one thing the drills exist to prevent. Two drills in one
# dispatch are not refused: the chain below takes the first branch that matches, the way it
# always has, and refusing would leave a failing run with no issue at all.
for value in "$simulate_failure" "$simulate_drift" "$simulate_silence" "$simulate_traceback"; do
    case $value in
        true | false | '') ;;
        *)
            printf '%s: a drill flag takes true, false or an empty value, not %s\n' "${0##*/}" "$value" >&2
            exit 2
            ;;
    esac
done

# Every drill input the dispatch set, in the order the workflow declares them. A dispatch
# can tick more than one box, and the branch chain below still reaches only the first one;
# the issue names all of them so a reader is not told only the branch that ran was asked
# for. Reading the flags here rather than taking another argument means the workflow cannot
# pass a list that disagrees with the branches it selects.
drills=''
add_drill() {
    if [ "$1" = true ]; then
        drills="${drills:+$drills, }$2"
    fi
}
add_drill "$simulate_failure" simulate_failure
add_drill "$simulate_drift" simulate_drift
add_drill "$simulate_silence" simulate_silence
add_drill "$simulate_traceback" simulate_traceback
if [ -n "$drills" ]; then
    drills=$(printf '%s' "$drills" | sed 's/, \([^,]*\)$/ and \1/')
fi

# The audit may never have run: a failed checkout fails this job with no log at all, and a
# missing file is the same shape as an empty one here — no output, so no check was named.
output=$(cat "$log" 2>/dev/null || true)
failures=$(printf '%s\n' "$output" | grep '^FAIL' || true)
count=$(printf '%s\n' "$failures" | grep -c '^FAIL' || true)

if [ "$simulate_failure" = true ]; then
    # A drilled run is not a drift, so it must not read like one: this branch comes first,
    # before any branch that claims the audit found something, and says that nothing was
    # judged.
    opening=$(printf 'The ruleset audit was drilled on run %s by workflow_dispatch (%s). No ruleset check was judged, so the stored ruleset is not known to be wrong: this issue exists to exercise these steps, and the next run without the input closes it.' "$run_url" "$drills")
    detail=$failures
    closing=$(printf 'This run asked for a drill by setting %s, so there is nothing to fix. The next run without it closes this issue.' "$drills")
elif [ -z "$output" ]; then
    opening=$(printf 'The %s ruleset audit failed on run %s before it printed anything, so it stopped in a step ahead of the audit and no ruleset check was judged.' "$trigger" "$run_url")
    detail='no audit output: the job failed before the audit step ran'
    closing='The failure is in a step ahead of the audit, so the run log names it: checkout or the workflow itself.'
    # The silence drill reaches this branch on purpose, and its issue has to say the failure
    # was asked for before it says anything else: a missing log is exactly what a real
    # checkout failure leaves. The sentence is prefixed to the wording above rather than
    # given a branch of its own, which would leave that wording unexercised.
    if [ "$simulate_silence" = true ]; then
        opening=$(printf 'The ruleset audit was drilled with no audit log at all on run %s by workflow_dispatch (%s). No ruleset check was judged, so the stored ruleset is not known to be wrong: the failure below was asked for, and the audit never ran.\n\n%s' "$run_url" "$drills" "$opening")
        closing=$(printf 'This run asked for a drill by setting %s, so there is nothing to fix. The next run without it closes this issue.' "$drills")
    fi
elif [ "$count" = '0' ]; then
    opening=$(printf 'The %s ruleset audit failed on run %s before it could judge the ruleset; the tail of its output is below.' "$trigger" "$run_url")
    detail=$(printf '%s\n' "$output" | tail -20)
    closing='The audit stopped without naming a check, so the run log and the output above are where the cause is.'
    # The traceback drill reaches this branch on purpose, and its issue opens by saying so,
    # for the same reason as the two above: an audit that died and a drilled one leave the
    # same output.
    if [ "$simulate_traceback" = true ]; then
        opening=$(printf 'The ruleset audit was drilled with traceback output on run %s by workflow_dispatch (%s). No ruleset check was judged, so the stored ruleset is not known to be wrong: the failure below was asked for, and nothing was read from the stored ruleset.\n\n%s' "$run_url" "$drills" "$opening")
        closing=$(printf 'This run asked for a drill by setting %s, so there is nothing to fix. The next run without it closes this issue.' "$drills")
    fi
else
    opening=$(printf 'The %s ruleset audit failed on run %s: %s ruleset check(s) failed.' "$trigger" "$run_url" "$count")
    detail=$failures
    closing='Each line names what the stored ruleset does differently from the checks main pins: a context it dropped (it no longer blocks), a context it carries that nothing pins (it can wait forever), a missing required_status_checks or pull_request rule, a ruleset that is not active, one whose target is not branches (it then enforces on tags while main is blocked by nothing), a bypass actor, or a ref_name condition that no longer covers the default branch. Fix the ruleset, then re-run the audit with workflow_dispatch.'
    # The drift drill reaches this branch on purpose, so the sentence above is the one that
    # gets exercised. Its issue still opens by saying the failure was asked for, which is
    # why this check sits after that sentence and adds to it instead of taking a branch of
    # its own: a branch of its own would never reach the wording the drill exists to
    # exercise.
    if [ "$simulate_drift" = true ]; then
        opening=$(printf 'The ruleset audit was drilled with drift-shaped output on run %s by workflow_dispatch (%s). No ruleset check was judged, so the stored ruleset is not known to be wrong: the failure below was asked for, and nothing was read from the stored ruleset.\n\n%s' "$run_url" "$drills" "$opening")
        closing=$(printf 'This run asked for a drill by setting %s, so there is nothing to fix. The next run without it closes this issue.' "$drills")
    fi
fi

# Cut to fit the issue before it is printed, so a log whose size nobody controls cannot
# turn the report into the 422 that files nothing. A tree without the cap script composes
# nothing here rather than an uncapped body: the workflow writes its own body for that run.
detail=$(printf '%s\n' "$detail" | sh "$body_dir/cap-issue-body.sh") || exit 1

# The closer reads only text inside this marker as a failure report, so a passing run's
# close comment cannot keep the issue open or reopen it after the close.
printf '%s\n\n' "$opening"
printf '%s\n' "$detail" | sed 's/^/    /'
printf '\n%s\n' "$closing"
printf '<!-- failure-report: %s attempt=%s at=%s -->\n' "$run_url" "$attempt" "$observed_at"
