#!/usr/bin/env python3
"""Record the observation time of a scheduled audit from its API response Date header.

Each scheduled audit stamps its failure and resolution markers with the time it observed
what it judged. That time must not come from the runner's clock, because two runners whose
clocks differ can order an older observation after a newer one. The audit script therefore
reads the `Date` header from its own API response, converts it to Unix seconds, and appends
`OBSERVED_AT=<seconds>` to the job's environment file (`GITHUB_ENV`) from the first response
that carries the header. The workflow's issue and close steps require that value and fail
when it is missing, rather than asking GitHub for a separate time.

This is a module the audit scripts import, not a script of its own. It uses only the
standard library, so every audit stays runnable with nothing installed.
"""

import calendar
from email.utils import parsedate_to_datetime
import os

_recorded = False


def reset():
    """Forget the previous run's recorded time, so the next API response is dated."""
    global _recorded
    _recorded = False


def epoch_of(headers):
    """The response Date header as Unix seconds, or None when absent or malformed."""
    if not headers:
        return None
    raw = headers.get("Date") or headers.get("date")
    text = str(raw).strip() if raw is not None else ""
    if not text:
        return None
    try:
        moment = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if moment is None:
        return None
    return int(calendar.timegm(moment.utctimetuple()))


def record(headers):
    """Write OBSERVED_AT to GITHUB_ENV from the first response with a Date header.

    Returns the recorded epoch, or None when this run has already recorded one or the
    response carries no usable Date header. A missing GITHUB_ENV is a local run: the
    header is still parsed, and nothing is written.
    """
    global _recorded
    if _recorded:
        return None
    epoch = epoch_of(headers)
    if epoch is None:
        return None
    _recorded = True
    destination = os.environ.get("GITHUB_ENV")
    if destination:
        with open(destination, "a", encoding="utf-8") as stream:
            stream.write(f"OBSERVED_AT={epoch}\n")
    return epoch
