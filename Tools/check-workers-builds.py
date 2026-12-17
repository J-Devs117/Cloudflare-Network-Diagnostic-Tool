#!/usr/bin/env python3
"""Judge a commit by the Workers Builds check runs it carries.

This is Part C of `docs/Workers-Builds.md` as a tool. The runbook disconnects two
Cloudflare Workers Builds Git connections, and the only evidence that the disconnect
worked is the next commit's check list: no row at all may start with `Workers Builds:`.

A count alone cannot say that. A commit with no check runs at all also holds zero Workers
Builds rows, and a list still being posted does too, so the judged commit is read beside
one from before the disconnect: the checks that are not Workers Builds must still reach
the count the older commit carried. That is why this takes two refs and no hand-counted
number — a fixed count goes stale as the tree's own checks grow.

Three endings are not a pass, and each says which one it is:

- `still firing:` a Workers Builds row is listed, and the before count is not consulted;
- `inconclusive, not a pass:` the list is short, a read stopped at the page limit of 100,
  or the before ref carries nothing to compare with, so a Workers Builds row could be out
  of sight or a clean count could be an empty list;
- `no check runs for that ref:` GitHub answered with an error or something that is not a
  check list, so the ref is wrong, deleted, or the quota is spent.

A check already posted is never retracted, so an old commit keeps its red rows. Judge a
commit pushed after the disconnect, read it again at least thirty minutes after the push,
and judge at least two commits before calling it done. The repository is public, so the
read needs no token; `GITHUB_TOKEN` is optional and only lifts the unauthenticated quota
of 60 requests an hour.

    python3 Tools/check-workers-builds.py <after-ref> <before-ref>
    python3 Tools/check-workers-builds.py b714d18 02d4c7c
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

REPO = "hyrated117/Cloudflare-Network-Diagnostic-Tool"
API = f"https://api.github.com/repos/{REPO}/commits/{{ref}}/check-runs?per_page=100"
TIMEOUT = 30


def read(ref):
    """The check-runs answer as text, or a one-line reason it could not be read."""
    request = urllib.request.Request(
        API.format(ref=ref),
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "check-workers-builds",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read().decode("utf-8", "replace"), None
    except urllib.error.HTTPError as error:
        headers = error.headers or {}
        body = error.read().decode("utf-8", "replace")
        if error.code == 403 and (
            str(headers.get("x-ratelimit-remaining", "")).strip() == "0"
            or headers.get("retry-after")
            or "rate limit" in body.lower()
        ):
            return None, f"GitHub rate-limited the request, so nothing was judged; {waiting(headers)}"
        said = " ".join(body.split())[:200]
        return None, f"GitHub answered HTTP {error.code}" + (f": {said}" if said else "")
    except (urllib.error.URLError, TimeoutError) as error:
        return None, f"GitHub could not be reached ({error})"


def waiting(headers):
    """When the quota resets, from the headers GitHub sends with the refusal."""
    reset = headers.get("x-ratelimit-reset")
    if reset:
        try:
            moment = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(reset)))
        except (TypeError, ValueError):
            moment = ""
        if moment:
            return f"the unauthenticated quota resets at {moment}, and GITHUB_TOKEN lifts it"
    after = headers.get("retry-after")
    if after:
        return f"GitHub asks for a {after}-second wait, and GITHUB_TOKEN lifts the limit"
    return "the unauthenticated quota is spent, and GITHUB_TOKEN lifts it"


def answer(side, ref):
    """One ref's runs, its reported total and its Workers Builds rows, or an exit."""
    raw, problem = read(ref)
    if raw is None:
        sys.exit(f"no check runs for the {side} ref: {problem}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(
            f"no check runs for the {side} ref: GitHub returned an error, so the SHA or "
            "branch is wrong or deleted"
        )
    if not isinstance(data, dict) or "check_runs" not in data:
        message = data.get("message") if isinstance(data, dict) else None
        sys.exit(
            f"no check runs for the {side} ref: GitHub answered with %r instead of a "
            "check list" % (message or "no check_runs key")
        )
    runs = data["check_runs"]
    total = data.get("total_count", len(runs))
    hits = [c for c in runs if str(c.get("name", "")).startswith("Workers Builds")]
    return runs, total, hits


def main(argv):
    if len(argv) != 3:
        sys.exit("usage: check-workers-builds.py <after-ref> <before-ref>")
    after_runs, after_total, after_hits = answer("after", argv[1])
    before_runs, before_total, before_hits = answer("before", argv[2])
    after = after_total - len(after_hits)
    before = before_total - len(before_hits)
    print(
        "after: ",
        after_runs[0]["head_sha"] if after_runs else "none",
        "| not Workers Builds:",
        after,
    )
    print(
        "before:",
        before_runs[0]["head_sha"] if before_runs else "none",
        "| not Workers Builds:",
        before,
    )
    print("workers build checks after:", len(after_hits))
    for check in after_hits:
        print(" -", check["name"], check.get("conclusion"))
    if after_hits:
        sys.exit(
            "still firing: %d Workers Builds check run(s) are listed above; this is not "
            "done until they are gone" % len(after_hits)
        )
    if after_total > len(after_runs):
        sys.exit(
            "inconclusive, not a pass: GitHub reports %d check runs and this read only the "
            "first %d, so a Workers Builds row could be on a later page."
            % (after_total, len(after_runs))
        )
    if before_total > len(before_runs):
        sys.exit(
            "inconclusive, not a pass: the before ref reports %d check runs and this read "
            "only the first %d, so the count it sets is not complete; pass a commit whose "
            "list is shorter, or read it again." % (before_total, len(before_runs))
        )
    if before < 1:
        sys.exit(
            "inconclusive, not a pass: the before ref lists %d check(s) that are not "
            "Workers Builds, so it sets no bar; pass a commit from before the disconnect "
            "whose checks had finished posting." % before
        )
    if after < before:
        sys.exit(
            "inconclusive, not a pass: only %d checks are listed that are not Workers "
            "Builds, below the %d on the before ref, so this list is not complete or a "
            "check was removed. Read this commit again later, or pass an older before ref."
            % (after, before)
        )
    print("pass: no Workers Builds check runs, and %d other checks are listed" % after)


if __name__ == "__main__":
    main(sys.argv)
