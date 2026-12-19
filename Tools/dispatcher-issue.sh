#!/bin/sh
# Compose what the dispatcher watch files, and say which of three things the step does
# with it.
#
# `.github/workflows/main-health-audit.yml` files one issue when the Cloudflare Worker in
# `infra/main-health-dispatch/` has stopped starting this workflow, and closes it when a
# dispatch turns up again. Those branches used to sit in the step's `run:` block, where only
# a real stop could reach the filing one, and a stop cannot be staged. They live here
# instead so `Tools/test_dispatcher_issue.py` can feed this script every shape of log on
# every `Tools/run-tests.py` run.
#
#     sh Tools/dispatcher-issue.sh --log PATH --run-url URL --drill BOOL \
#         --attempt N --observed-at EPOCH --body PATH --comment PATH --cleanup PATH
#
# `--drill` is the `simulate_dispatcher` input: `true` on the run that asked for that drill,
# and `false` — or empty, which is what an input renders to on a schedule and on a push — on
# every other. It is required, so no branch has to pick one, and a value that is none of the
# three is refused rather than read as off: reading it as off would file a drilled run's
# issue as a real fault.
#
# The three paths are written on every run and used by the branch the plan names, so a file
# left by an earlier step cannot be filed: `--body` is the issue body, `--comment` the
# comment a clear closes with, and `--cleanup` the comment that closes an issue a drill left
# behind. `gh issue close` takes no file of its own, so the step reads them back.
#
# The plan goes to stdout, one `key: value` line each, in the shape the step already reads
# from `Tools/check-dispatcher.py`:
#
#     action: file    file or refresh the issue from `--body`: a dispatch is past the bound
#     action: close   close the issue with `--comment`: two dispatches are inside the bound,
#                     which is a timer asking every fifteen minutes rather than one press
#     action: keep    close nothing. One dispatch inside the bound is not a clear, because a
#                     press or a drill leaves exactly one; an answer that could not be read
#                     is not a clear either, and a step that never ran leaves no state at
#                     all. Either way the issue stays open for a run that can judge the
#                     timer
#     title: real     the issue a finding is filed in
#     title: drill    the drill's own issue, so canned text never replaces a real finding
#     cleanup: yes    also close an issue a drill left behind; `no` on the drill's own run
#     notice: WORD    the sentence the step prints when it keeps an issue open; the line is
#                     absent when the action closes something
#
# Nothing here reads GitHub, and the only file it reads is the log it is given.

set -u

log=''
run_url=''
drill=''
attempt=1
observed_at=0
body_out=''
comment_out=''
cleanup_out=''
drill_given=''

usage() {
    printf 'usage: %s --log PATH --run-url URL --drill BOOL --attempt N --observed-at EPOCH --body PATH --comment PATH --cleanup PATH\n' "${0##*/}" >&2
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
        --drill)
            drill=$option_value
            drill_given=true
            ;;
        --attempt)
            attempt=$option_value
            ;;
        --observed-at)
            observed_at=$option_value
            ;;
        --body)
            body_out=$option_value
            ;;
        --comment)
            comment_out=$option_value
            ;;
        --cleanup)
            cleanup_out=$option_value
            ;;
        *)
            usage
            ;;
    esac
done

[ -n "$log" ] || usage
[ -n "$run_url" ] || usage
# Without it every branch would have to choose a title, and the one a branch chose next
# would be the real one: a workflow that stopped passing the input would file a drill's
# canned text over a real finding.
[ -n "$drill_given" ] || usage
[ -n "$body_out" ] || usage
[ -n "$comment_out" ] || usage
[ -n "$cleanup_out" ] || usage

case $drill in
    true | false | '')
        ;;
    *)
        printf '%s: --drill takes true, false or an empty value, not %s\n' "${0##*/}" "$drill" >&2
        exit 2
        ;;
esac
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

# Each of the three files is emptied first, so a file left by an earlier step in the same
# job cannot be filed or commented by a branch that writes none of it.
: > "$body_out"
: > "$comment_out"
: > "$cleanup_out"

# A missing log and an empty one are the same shape here — no line, so nothing was read —
# and that is what a step that never ran leaves: a run the dispatcher started skips the
# read, and a dispatch cannot judge the timer it created. Neither is a clear, so neither
# closes an issue.
stalled=$(grep '^stalled: ' "$log" 2>/dev/null || true)
state=$(sed -n 's/^state: \([a-z]*\).*/\1/p' "$log" 2>/dev/null | head -1)

# The finding is the age of a dispatch, so the body is replaced by every run that finds one
# and never appended to: an issue open for hours would otherwise keep naming a dispatch that
# has long been superseded.
list=$(printf '%s\n' "$stalled" | sed 's/^stalled: /- /')

# A drill judged nothing, so the sentence saying so goes first; the claim under it is the
# one a real finding files, which is what the drill is for. The trailing space keeps the
# blank line: a command substitution strips the newlines at the end of printf's answer, so
# the space holds them and the line below takes it off.
canned=''
if [ "$drill" = true ]; then
    canned=$(printf 'The main health audit was drilled with simulate_dispatcher on run %s. No dispatch was read, so nothing here is known to have stopped: the line below is canned, and it is the one a real finding files.\n\n ' "$run_url")
    canned=${canned% }
fi

if [ -n "$stalled" ]; then
    action='file'
    {
        printf '%s' "$canned"
        # shellcheck disable=SC2016 # the backticks are Markdown for the issue, not a command
        printf 'The main health audit on run %s found that the Cloudflare Worker in `infra/main-health-dispatch/` has stopped starting this workflow inside the bound it gives it. The timer lives outside this repository, so the record of why it stopped is in that Worker, not here.\n\n' "$run_url"
        printf '%s\n\n' "$list"
        # shellcheck disable=SC2016 # prose again: `main` here is the branch, not a command
        printf '`infra/main-health-dispatch/README.md` names the token, the two ways to set it, and the logs a failed cron writes. Before you write the secret, check the failing log line in Workers Logs to confirm the binding the live Worker reads, especially after a rename or rollback. This workflow keeps its own cron as the fallback, so `main` is still judged: what stopped is the quarter-hour timer. A hand dispatch of this workflow creates the same event, so this line can also be a press that arrived long before the timer did. A press alone closes nothing, because a clear needs two dispatches inside the bound. A later run that finds the timer starting this workflow again closes this issue.\n'
        printf '<!-- failure-report: %s attempt=%s at=%s -->\n' "$run_url" "$attempt" "$observed_at"
    } > "$body_out"
elif [ "$state" = 'complete' ]; then
    action=close
    printf 'The main health audit on run %s found two dispatches inside the bound, so the timer is starting this workflow again. One press of Run workflow leaves one run, and a timer asking every fifteen minutes leaves more. Another stop files a new issue.\n\n<!-- resolution: %s attempt=%s at=%s -->\n' "$run_url" "$run_url" "$attempt" "$observed_at" > "$comment_out"
else
    action=keep
    # An answer that could not be read is not a clear, and a step that never ran leaves no
    # state at all: closing on either would end a fault nobody repaired. The sentence the
    # step prints in place of a close goes in the plan, since only the step knows whether an
    # issue is open to print it about.
    notice='no clear was read on this run, so no finding here is not a clear: the dispatcher issue stays open for a run that can judge the timer'
fi

# A drill files and closes under a title of its own, and the title is chosen whatever the
# branch reaches: a staged log under the real title would read as a timer nobody repaired.
if [ "$drill" = true ]; then
    title=drill
    cleanup=no
else
    title=real
    cleanup=yes
    printf "A drill's issue is closed by the next run that is not a drill: the main health audit on run %s judged the timer for real, and the drill that filed this staged a finding rather than reading one. No dispatch was read by that drill.\n\n<!-- resolution: %s attempt=%s at=%s -->\n" "$run_url" "$run_url" "$attempt" "$observed_at" > "$cleanup_out"
fi

printf 'action: %s\n' "$action"
printf 'title: %s\n' "$title"
printf 'cleanup: %s\n' "$cleanup"
if [ "$action" = keep ]; then
    printf 'notice: %s\n' "$notice"
fi
