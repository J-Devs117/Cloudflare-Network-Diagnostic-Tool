#!/usr/bin/env python3
"""Fail when `docs/Security-Alerts.md` stops matching the code-scanning list.

The register records a reading of the repository's Security → Code scanning tab: how many
alerts are open, how many are dismissed, and one row per alert naming the fix and the
commit that carries it. Nothing in the tree could see the tab, so those numbers were typed
by hand and could drift in silence: an alert dismissed after the reading, a dismissal that
never landed, or a row added for an alert GitHub does not hold left the file claiming a
state the tab no longer had, and every check in this repository stayed green.

This asks the API for the `open` and `dismissed` alerts of the tool the register names, and
compares three things with the file:

- the count on its `Open alerts` row, against the open alerts the API reports;
- the count on its `Dismissed` row, against the dismissed alerts the API reports;
- every row's id and state — read from the column its header names `State` — against the
  ids in each list, so a row cannot claim a dismissal the API does not hold and an alert
  cannot arrive without one.

A reading that cannot be found is a failure too, since a file this cannot parse would
otherwise pass by saying nothing: a renamed `Open alerts`, `Dismissed` or `Tool` row, a
row with no `State` cell, a `State` word that is neither `Dismissed` nor `Open`, and two
rows for one alert each fail naming what to restore.

The two lists are asked one after the other, so an alert dismissed between the reads
appears in the stale open list and the fresh dismissed one — drift that is not there. A
disagreement is therefore read a second time: a real one survives it, and a race does not,
and the run says which happened rather than reporting a move as a wrong register.

The read needs `security-events: read`, and `.github/workflows/security-scan.yml` passes
`GITHUB_TOKEN` with it. The register records what GitHub stores, not what the commit under
test changes, so a pull request's run must not turn red because another merge moved the
tab: `--report-only` runs the same comparison, prints each finding as a `::warning` and
writes the step summary as it would otherwise, and exits 0 whatever it finds, while the run
on the merge still fails. A finding is also written where it is read — an annotation on the
file, and the findings on the run's step summary — because a red row in a list nobody
watches is what this replaced. The retry and the rate-limit wording are
`Tools/check-ruleset.py`'s, imported rather than copied the way `Tools/check-main-health.py`
uses them, so a flaky read is not reported as drift.

    python3 Tools/check-security-alerts.py [--repo owner/name] [--report-only]
"""

import argparse
import importlib.util
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RULESET_AUDIT = HERE / "check-ruleset.py"
REGISTER = ROOT / "docs" / "Security-Alerts.md"
# The path a reader acts on, used in every message and in the annotation's `file=`.
REGISTER_NAME = "docs/Security-Alerts.md"
API = "https://api.github.com/repos/{repo}/code-scanning/alerts"
TIMEOUT = 30
PAGE_SIZE = 100
# The ceiling that keeps a repository answering full pages forever from looping; ten pages
# is a thousand alerts, far past any list this register describes. Reaching it fails the
# read, so a truncated list can never pass for the whole one.
MAX_PAGES = 10
# GitHub shows at most ten annotations on a step; the rest stay in the log and the line
# after them says how many.
ANNOTATION_BUDGET = 10
STEP_SUMMARY = "GITHUB_STEP_SUMMARY"
OPEN = "open"
DISMISSED = "dismissed"
# The two levels a finding is written at. An error fails the run; a warning reports the
# same finding on a pull request, where the register's reading is compared but not enforced.
ERROR = "error"
WARNING = "warning"

_LOADED = {}


class ReadError(Exception):
    """A read that could not say what the API holds, so nothing was judged."""


class Reading(NamedTuple):
    """What `docs/Security-Alerts.md` states, as the tables state it."""

    tool: str
    open_count: int
    dismissed_count: int
    # Alert number -> "open" or "dismissed", from the register's `State` column.
    rows: dict


def support(tool=RULESET_AUDIT):
    """`Tools/check-ruleset.py`, which owns the retry and the rate-limit wording.

    It is loaded by path because its name is not a Python identifier, the way the
    main-health audit loads it. One copy of the retry is the point: a second copy is a
    second place to fix, and `Tools/test_retry_drift.py` holds every copy equal.
    """
    key = str(tool)
    if key not in _LOADED:
        try:
            spec = importlib.util.spec_from_file_location("check_ruleset", tool)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        except (OSError, ImportError, SyntaxError, AttributeError) as error:
            raise ReadError(f"could not load {Path(tool).name}: {error}") from error
        _LOADED[key] = module
    return _LOADED[key]


def cells(line):
    """The cells of one Markdown table row, trimmed."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def number(text):
    """The count a reading cell states: `none`, or the whole number it starts with."""
    flat = " ".join(text.split())
    if flat.lower() in ("none", "no alerts", "nothing"):
        return 0
    found = re.match(r"(\d+)\b", flat)
    return int(found.group(1)) if found else None


def alert_number(cell):
    """The alert a register row is about, from its `` `#n` `` first cell; None otherwise."""
    found = re.fullmatch(r"`#(\d+)`", cell)
    return int(found.group(1)) if found else None


def tool_of(cell):
    """The tool a `Tool` cell names: its code span when it has one, the cell otherwise."""
    found = re.search(r"`([^`]+)`", cell)
    return (found.group(1) if found else cell).strip()


def state_of(cell):
    """The state a `State` cell begins with: "dismissed", "open", or None if neither.

    The cell carries more than the word — `**Dismissed** 2026-12-08, fix on main` — so the
    leading Markdown is trimmed before the word is read, and a cell saying anything else
    (a state this check does not know, or prose) is reported rather than guessed at.
    """
    flat = " ".join(cell.split()).lstrip("*_ ").lower()
    for word in (DISMISSED, OPEN):
        if flat.startswith(word):
            return word
    return None


def read_register(text):
    """(Reading, []) as the register states it, or (None, problems) when it cannot be read.

    The state column is found by its header rather than by position, so a column added
    after `State` cannot flip every row. Duplicate ids are a problem of their own: two
    rows for one alert would let the same dismissal be counted twice while the count row
    beside them stayed plausible.
    """
    tool = None
    open_count = dismissed_count = None
    rows = {}
    duplicated = []
    unreadable = []
    seen_rows = 0
    state_column = None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        found = cells(line)
        if not found:
            continue
        head = found[0]
        if head == "Tool" and len(found) > 1:
            tool = tool_of(found[1])
            continue
        if head == "Open alerts" and len(found) > 1:
            open_count = number(found[1])
            continue
        if head == "Dismissed" and len(found) > 1:
            dismissed_count = number(found[1])
            continue
        if "Alert" in found and "State" in found:
            state_column = found.index("State")
            continue
        known = alert_number(head)
        if known is None:
            continue
        seen_rows += 1
        if state_column is None or len(found) <= state_column:
            unreadable.append((known, None))
            continue
        state = state_of(found[state_column])
        if state is None:
            unreadable.append((known, found[state_column]))
            continue
        if known in rows:
            duplicated.append(known)
        rows[known] = state

    problems = []
    for alert in duplicated:
        problems.append(
            f"{REGISTER_NAME}: alert #{alert} has more than one row in the register, so "
            "one dismissal or finding is counted twice; keep one row per alert"
        )
    if state_column is None and seen_rows:
        problems.append(
            f"{REGISTER_NAME}: the register's table has no `State` column, so no row's "
            "state can be read; restore the column and its header"
        )
    for alert, cell in unreadable:
        if cell is None:
            problems.append(
                f"{REGISTER_NAME}: alert #{alert}'s row has no cell under the `State` "
                "column, so its state cannot be read; restore the cell"
            )
        else:
            problems.append(
                f"{REGISTER_NAME}: alert #{alert}'s `State` cell says {cell!r}, which is "
                "neither `Dismissed` nor `Open`; this check reads one of those words"
            )
    if tool is None:
        problems.append(
            f"{REGISTER_NAME}: the reading table has no `Tool` row, so the tool whose "
            "alerts should be compared is not named; restore the row"
        )
    if open_count is None:
        problems.append(
            f"{REGISTER_NAME}: the reading table has no `Open alerts` row carrying a "
            "count (`none` or a number), so the open count cannot be compared; restore it"
        )
    if dismissed_count is None:
        problems.append(
            f"{REGISTER_NAME}: the reading table has no `Dismissed` row carrying a "
            "count, so the dismissed count cannot be compared; restore it"
        )
    if problems:
        return None, problems
    return Reading(tool, open_count, dismissed_count, rows), []


def listed(alerts):
    """` (#1, #2)` for a sorted list of alert numbers, or '' when there are none."""
    return f" ({', '.join(f'#{alert}' for alert in sorted(alerts))})" if alerts else ""


def numbers(alerts):
    """The alert numbers in one API answer, skipping an entry that carries none."""
    found = []
    for alert in alerts:
        value = alert.get("number") if isinstance(alert, dict) else None
        if isinstance(value, int):
            found.append(value)
    return found


def compare(reading, open_alerts, dismissed_alerts):
    """Every way the register and the API disagree, as messages; [] when they agree."""
    messages = []
    for alert in list(open_alerts) + list(dismissed_alerts):
        tool = alert.get("tool") if isinstance(alert, dict) else None
        name = str((tool or {}).get("name") or "")
        if name and name != reading.tool:
            messages.append(
                f"{REGISTER_NAME}: the API answered with a {name!r} alert, but the "
                f"register names the tool {reading.tool!r}; the comparison would judge "
                "one tool's list against another's reading"
            )
            break

    api_open = numbers(open_alerts)
    api_dismissed = numbers(dismissed_alerts)
    for state, alerts, found in (
        ("open", open_alerts, api_open),
        ("dismissed", dismissed_alerts, api_dismissed),
    ):
        if len(found) != len(alerts):
            messages.append(
                f"{REGISTER_NAME}: the API returned {len(alerts)} {state} alert(s) for "
                f"{reading.tool}, and {len(alerts) - len(found)} of them carry no number; "
                "a list this check cannot name cannot be compared with the register"
            )
    if len(api_open) != reading.open_count:
        messages.append(
            f"{REGISTER_NAME}: the `Open alerts` row says {reading.open_count}, but the "
            f"code-scanning API reports {len(api_open)} open {reading.tool} alert(s)"
            f"{listed(api_open)}; record the new reading, naming the fix for each alert"
        )
    if len(api_dismissed) != reading.dismissed_count:
        messages.append(
            f"{REGISTER_NAME}: the `Dismissed` row says {reading.dismissed_count}, but "
            f"the code-scanning API reports {len(api_dismissed)} dismissed "
            f"{reading.tool} alert(s){listed(api_dismissed)}; record the new reading, "
            "with the date and the reason each dismissal was made"
        )

    rows_open = {alert for alert, state in reading.rows.items() if state == OPEN}
    rows_dismissed = {alert for alert, state in reading.rows.items() if state == DISMISSED}
    for alert in sorted(set(api_open) - rows_open):
        if alert in rows_dismissed:
            messages.append(
                f"{REGISTER_NAME}: the register records #{alert} as dismissed, but the "
                "code-scanning API reports it open; the dismissal did not land, or an "
                "analysis reopened it"
            )
        else:
            messages.append(
                f"{REGISTER_NAME}: #{alert} is open in the code-scanning API, and the "
                "register has no row for it; add one naming the fix, or dismiss it"
            )
    for alert in sorted(rows_open - set(api_open)):
        messages.append(
            f"{REGISTER_NAME}: the register records #{alert} as open, but the "
            "code-scanning API does not report it open; record what GitHub now says"
        )
    for alert in sorted(set(api_dismissed) - rows_dismissed):
        if alert in rows_open:
            messages.append(
                f"{REGISTER_NAME}: the register records #{alert} as open, but the "
                "code-scanning API reports it dismissed; record the dismissal and its "
                "date"
            )
        else:
            messages.append(
                f"{REGISTER_NAME}: the code-scanning API reports #{alert} dismissed, and "
                "the register has no row for it; add one naming the fix and the day it "
                "was dismissed"
            )
    for alert in sorted(rows_dismissed - set(api_dismissed)):
        messages.append(
            f"{REGISTER_NAME}: the register records #{alert} as dismissed, but the "
            "code-scanning API does not report it dismissed; re-read the alert before "
            "recording it"
        )
    return messages


def audit(text, read):
    """Every problem for one register text, with `read(state, tool)` supplying the lists.

    `read` raises `ReadError` when the API cannot be asked, and that is the one problem:
    a run that could not read the alerts has not judged the register. A disagreement is
    read a second time, because the two lists are asked one after the other and an alert
    dismissed between them reads as a dismissal that did not land. A real one survives
    the second read; a race does not, and the run says so instead of failing.
    """
    reading, problems = read_register(text)
    if reading is None:
        return problems
    try:
        first = compare(
            reading, read(OPEN, reading.tool), read(DISMISSED, reading.tool)
        )
        if not first:
            return []
        again = compare(
            reading, read(OPEN, reading.tool), read(DISMISSED, reading.tool)
        )
    except ReadError as error:
        return [str(error)]
    if not again:
        print(
            "notice: the first read saw the two alert lists move as it asked them — an "
            "alert dismissed between the reads — and the second read agrees with the "
            "register, so nothing here needs fixing"
        )
    return again


def detail_of(error):
    """The body GitHub sent with a refusal, flattened to one short line."""
    try:
        return " ".join(error.read().decode("utf-8", "replace").split())[:200]
    except (OSError, UnicodeDecodeError):
        return ""


def refused(url, error, support_module):
    """What a refused read means, with the reason the status alone cannot give."""
    detail = detail_of(error)
    said = f": {detail}" if detail else ""
    if error.code == 403 and support_module.rate_limited(error, detail):
        return (
            f"HTTP 403 reading {url}: GitHub rate-limited the request, so the alerts "
            f"were not read and the register was not judged{said}"
            f"{support_module.waiting(getattr(error, 'headers', None) or {})}. A token "
            "raises the quota, and the workflow passes `GITHUB_TOKEN`; this is not a "
            "permissions problem"
        )
    if error.code in (401, 403, 404):
        return (
            f"HTTP {error.code} reading {url}: {detail or 'refused'}. This read needs an "
            "authenticated token with `security-events: read`, which the workflow passes "
            "as `GITHUB_TOKEN`; without one GitHub answers 401, and a token without that "
            "permission, or without sight of this repository, is refused the same way"
        )
    return f"HTTP {error.code} reading {url}: {detail or 'no body'}"


def fetch(url, token=None):
    """One JSON answer from the API, with a transient failure retried."""
    module = support()
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "security-alert-register",
        },
    )
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        body = module.retrieve(request, TIMEOUT)
        return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise ReadError(refused(url, error, module)) from error
    except (urllib.error.URLError, TimeoutError, ConnectionError, LookupError) as error:
        raise ReadError(f"could not read {url}: {error}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReadError(f"could not parse the answer from {url}: {error}") from error


def api_alerts(repo, state, tool, token=None):
    """Every alert in one state that the API reports for one tool, page by page.

    A list that fills every page this will ask for is a truncated read rather than the
    whole one, so it fails instead of being compared: judging the register against part of
    its own alert list would report every row past the cut as missing.
    """
    alerts = []
    for page in range(1, MAX_PAGES + 1):
        query = urllib.parse.urlencode(
            {
                "state": state,
                "tool_name": tool,
                "per_page": PAGE_SIZE,
                "page": page,
            }
        )
        url = API.format(repo=repo) + "?" + query
        answer = fetch(url, token)
        if not isinstance(answer, list):
            raise ReadError(
                f"the API answered for the {state} alerts of {repo} with no list, so "
                "the alerts were not read; the reading of the register would judge "
                "nothing against a list that was never returned"
            )
        alerts.extend(alert for alert in answer if isinstance(alert, dict))
        if len(answer) < PAGE_SIZE:
            return alerts
    raise ReadError(
        f"the API was still answering full pages of {state} alerts for {repo} after "
        f"{MAX_PAGES} of them, so the list was cut at {len(alerts)} and the register was "
        "not judged against part of it"
    )


def annotated(problem):
    """One finding as a workflow command's message, with its escapes applied."""
    flat = " ".join(str(problem).split())
    return flat.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def annotate(problems, level=ERROR):
    """Write each finding on the register's file, up to the ten a step may carry."""
    for problem in problems[:ANNOTATION_BUDGET]:
        print(f"::{level} file={REGISTER_NAME}::{annotated(problem)}")
    if len(problems) > ANNOTATION_BUDGET:
        print(
            f"{len(problems) - ANNOTATION_BUDGET} further finding(s) are in the log above"
        )


def step_summary(problems, report_only=False):
    """Append the findings to the run's step summary, when the run has one.

    A run's log is read by nobody who was not already looking for a failure, so the
    summary is the one surface a run shows on its own page; the weekly cron is the only
    run that sees an alert dismissed out of band, and its page is where that is read, and
    a pull request's run is where a register edited before merge is read beside the tab it
    describes. Writing it is best effort: a summary that cannot be written must not change
    the verdict, so the failure is a warning line, never a `FAIL`. A green run writes
    nothing, so the file's presence keeps meaning the page said something.
    """
    path = os.environ.get(STEP_SUMMARY)
    if not path or not problems:
        return False
    rows = [
        "## Alert register: findings",
        "",
        f"`{REGISTER_NAME}` disagrees with the code-scanning API; each line below is one "
        "disagreement.",
    ]
    if report_only:
        rows += [
            "",
            "This run is report-only, since it judged a pull request: each finding is a "
            "warning and the run stays green. The run on the merge judges the same "
            "reading for real.",
        ]
    rows.append("")
    rows += [f"- {problem}" for problem in problems]
    rows.append("")
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write("\n".join(rows) + "\n")
    except OSError as error:
        print(
            f"warning: could not write the step summary {path}: {error}", file=sys.stderr
        )
        return False
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY"),
        help="owner/name; defaults to $GITHUB_REPOSITORY, which a workflow sets",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help=(
            "print each finding as a warning and exit 0; a pull request runs this way, "
            "since the register records GitHub's state rather than the commit under test"
        ),
    )
    args = parser.parse_args(argv)

    problems = []
    reading = None
    try:
        text = REGISTER.read_text(encoding="utf-8")
    except OSError as error:
        problems.append(f"cannot read {REGISTER_NAME}: {error.strerror or error}")
    else:
        reading, problems = read_register(text)
    if not args.repo:
        problems.append(
            "no repository: pass --repo owner/name, or set GITHUB_REPOSITORY, which a "
            "workflow already sets"
        )
    if reading is not None and args.repo:
        token = os.environ.get("GITHUB_TOKEN") or None

        def read(state, tool):
            return api_alerts(args.repo, state, tool, token)

        problems = audit(text, read)

    for problem in problems:
        if args.report_only:
            print(f"WARNING: {problem}")
        else:
            print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        annotate(problems, WARNING if args.report_only else ERROR)
        if args.report_only:
            print(
                f"{len(problems)} register finding(s); this run is report-only, so each "
                "is a warning and the run stays green — the run on the merge to `main` "
                "fails on them instead"
            )
            step_summary(problems, report_only=True)
            return 0
        print(
            f"{len(problems)} register check(s) failed; the reading in {REGISTER_NAME} "
            "disagrees with the code-scanning API",
            file=sys.stderr,
        )
        step_summary(problems)
        return 1

    note = " (report-only run)" if args.report_only else ""
    print(
        f"ok {REGISTER_NAME}: {reading.open_count} open and "
        f"{reading.dismissed_count} dismissed {reading.tool} alert(s) match the "
        f"code-scanning API, and every row names an alert it holds{note}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
