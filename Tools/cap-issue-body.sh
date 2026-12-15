#!/bin/sh
# Cut the output an audit quotes to what an issue body can carry.
#
# GitHub refuses an issue body past 65,536 characters with a 422, and `gh issue create`
# then exits nonzero having filed nothing at all — the silence the audit reporters exist to
# break — while the output they quote is the one input whose size nobody controls: a single
# line can hold a whole HTTP response or a traceback. So the detail keeps its first lines,
# each cut to a width, and a line of its own names what was left out, rather than letting a
# short list be read as the whole finding.
#
#     ... | sh Tools/cap-issue-body.sh
#
# It reads the detail on stdin and writes the capped detail to stdout. Every reporter that
# quotes a log shares it — `.github/workflows/pin-audit.yml`,
# `.github/workflows/key-drift-audit.yml`, `.github/workflows/verify-release.yml`,
# `.github/workflows/verify-release-audit.yml`, `Tools/ruleset-audit-issue.sh` and
# `Tools/main-health-issue.sh` — so one audit's body
# cannot keep a cap another one lost. It exits 0 even when it cuts nothing, because the reporters run under
# `set -o errexit`: an exit status that said "nothing was cut" would kill the step and file
# no issue at all.

set -u

# What an issue body can carry: 65,536 characters, past which GitHub refuses it. Twenty
# lines of 500 bytes leave the fixed opening and closing far inside that, and 500 bytes is
# never more than 500 characters. The lines are read from the start — a finding is named
# near the top of an audit's output, and the branch for output that named no check already
# quotes from the end.
DETAIL_LINES=20
DETAIL_CHARS=500

detail=$(cat)
# `cut -c` counts bytes on GNU cut, whatever the locale, so a cut can land inside a
# multi-byte character and leave a broken sequence in the body. `iconv` drops that
# incomplete character — and any byte the log itself already had wrong — so what is quoted
# is valid UTF-8. A runner without iconv keeps the bare cut: still bounded, which is what
# keeps the body inside what GitHub accepts.
if command -v iconv >/dev/null 2>&1; then
    kept=$(printf '%s\n' "$detail" | cut -c "1-$DETAIL_CHARS" | iconv -f UTF-8 -t UTF-8 -c | head -n "$DETAIL_LINES")
else
    kept=$(printf '%s\n' "$detail" | cut -c "1-$DETAIL_CHARS" | head -n "$DETAIL_LINES")
fi
printf '%s\n' "$kept"
note=''
lines=$(printf '%s\n' "$detail" | grep -c '')
if [ "$lines" -gt "$DETAIL_LINES" ]; then
    note="$((lines - DETAIL_LINES)) more line(s)"
fi
if printf '%s\n' "$detail" | cut -c "$((DETAIL_CHARS + 1))-" | grep -q .; then
    note="${note:+$note, and }cut at $DETAIL_CHARS characters a line"
fi
if [ -n "$note" ]; then
    printf '… the output above is cut: %s. The run log has the rest.\n' "$note"
fi
exit 0
