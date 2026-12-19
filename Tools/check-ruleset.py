#!/usr/bin/env python3
"""Fail when the ruleset that blocks merges no longer requires the checks `main` pins.

`REQUIRED_CONTEXTS` in `Tools/check-workflows.py` says which checks `ci.yml` must report
on every pull request, and `REVIEW_CHECK` names the pin review the same file pins. The
ruleset is what makes them block, and it is stored in GitHub
rather than in the tree: a context removed from it, or replaced by a name no workflow
reports, leaves every check in this repository green and the merge button back. Nothing
else can see that, because nothing else reads the stored state. This asks the API what
the ruleset requires and compares it with the list.

Two failures are reported for that reason, and they are opposites:

- a context in `REQUIRED_CONTEXTS` that the ruleset no longer requires stops blocking a
  merge, which is the hand edit this exists to catch;
- a context the ruleset requires that `REQUIRED_CONTEXTS` does not name has nothing held
  to report it, so it can wait forever and block every merge instead;
- a required context the ruleset does not pin to app `15368` — GitHub Actions — is
  satisfied by a run any app posts under that name, so a stranger's run stands in for the
  app's own while every other rule here passes, because the contexts are all present;
- an entry in `bypass_actors` can merge past the ruleset, and a `ref_name` condition that
  no longer covers `~DEFAULT_BRANCH` applies the checks to some other branch, so both are
  reported — as is a missing condition, which nothing else would confirm;
- a `pull_request` rule is absent, so a commit can be pushed straight to the default
  branch without one, and neither the pin review nor the required checks are ever created
  for it. Its review settings only add gates, so its presence is what is held, not its
  parameters: tightening an approval count must not fail this audit the way dropping the
  rule does.

A ruleset that is not `active` — `evaluate` or `disabled` — keeps every context and
enforces none of them, so it is reported too.

So is one retargeted to tags. `target` is `branch` or `tag`, and a ruleset moved to `tag`
still satisfies every rule above: its contexts are intact, `enforcement` is `active`, and
an `include` of `~ALL` still covers the default branch, so nothing here fails while the
checks enforce on tags and a merge into `main` is blocked by nothing. A `target` other
than `branch` — including one the API omits — is reported for that reason.

Two more changes unblock a merge without touching a context, so they are reported as
well: an entry in `bypass_actors` can merge past the ruleset, and a `conditions.ref_name`
that no longer covers `~DEFAULT_BRANCH` leaves the checks applying to some other branch.
A condition that says nothing about the default branch at all is reported too, because
this audit is what confirms the checks still apply to `main`. Both globs and the
`refs/heads/...` spelling are read as GitHub reads them, so `refs/heads/*` still covers
the default branch and is not a fault.

The read needs no secret while this repository is public: the endpoint answers an
unauthenticated request, which is how the daily run works, and `GITHUB_TOKEN` is only
passed to lift the unauthenticated quota. A private repository is different: reading a
ruleset needs `Administration: read`, and a workflow cannot request it, because
`administration` is not one of the keys a `permissions:` block accepts. `GITHUB_TOKEN`
would then be refused (a 404, not a 403), and the fix is a fine-grained token with that
permission stored as `RULESET_TOKEN`; the message this script prints for a refused read
says so instead of blaming the ruleset for not existing.

A 403 has a second meaning, and the status alone does not separate them: GitHub answers an
exhausted request quota with 403 too — the unauthenticated 60-an-hour limit, and a
secondary limit — which carries `x-ratelimit-remaining: 0`, `retry-after`, or a body that
says "rate limit". Reporting that as the permission message would send the reader to
`RULESET_TOKEN` for something that token cannot fix, and would say the ruleset could not
be read without saying nothing was judged. The headers and body are read first, and a
rate-limited read says so.

A scheduled failure is a red row in a list nobody watches, so `.github/workflows/
ruleset-audit.yml` writes a failure where it will be read, the way the pin audit does: one
issue, opened by the first failure with the `FAIL` lines in it, refreshed by each later one
and closed again when the audit passes. That is why the workflow asks for `issues: write`,
and `Tools/check-workflows.py` holds its issue steps in place beside the pin audit's.
Those steps are the half a passing run never reaches, so a dispatch may set
`simulate_failure` and fail the job with a canned `FAIL: ` line instead of reading the
ruleset — which is how they are exercised against real GitHub without editing it, and why
the stored ruleset is not what that run tests. A second input, `simulate_drift`, writes a
canned line shaped like one of the findings below, so the reporter's branch for a real
drift runs too; its issue says first that the failure was asked for, so a drilled one is
not read as a drift, and it reads nothing from the stored ruleset either. Two more inputs,
`simulate_silence` and `simulate_traceback`, fail the job with no log at all and with a
traceback naming no check, so the reporter's two remaining branches run against real GitHub
too; each says first that the failure was asked for. No further drill inputs follow: those
are the last branches the reporter can take. The body those branches build is composed in
`Tools/ruleset-audit-issue.sh` rather than in the step,
so `Tools/test_ruleset_audit_issue.py`
can run all four against fake logs on every `Tools/run-tests.py` run, and the workflow hands
the script the log, the run URL and the four inputs as they are.

A flaky response is not a drifted ruleset, and that workflow files an issue when this
fails, so every read goes through `with_retries`: a connection that does not open, a
timeout (including Python 3.8's `socket.timeout` during the read), and a status in
`RETRY_STATUSES` — 500, 502, 503 or 504, 408, 425, 429, and the bare 400 GitHub answers
while it sheds load — are asked again, up to five times with the pause doubling from five
seconds, the window the pin audit and the image check use: three
attempts from two seconds were six seconds in all, and a shed outlasted them on a tree
that was sound. A 401, 403 or 404 is never retried: it is the whole answer,
and the `Administration: read` message above would only be delayed. Neither is a body
that does not parse, since a second attempt reads the same bytes; the read is repeated,
the parse is not. The last failure is reported unchanged, so the `FAIL` line still names
the status that never cleared.

A redirect away from HTTPS is refused before it is followed, so a fixed HTTPS ruleset URL
cannot move the read to cleartext.

Usage:
    python Tools/check-ruleset.py [--repo owner/name] [--ruleset ID]
"""

import argparse
import fnmatch
import importlib.util
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKFLOW_RULE = HERE / "check-workflows.py"
# The ruleset this repository keeps `main` behind. The API has no notion of "the one that
# matters", so the id is named here and the workflow passes nothing.
DEFAULT_RULESET = 27486599
# The app every required context is pinned to: GitHub Actions' own id. A context without
# it is satisfied by a run any app posts under that name, which is the hole the pin closes.
# The numeric id rather than the slug because that is what the ruleset stores.
REQUIRED_APP_ID = 15368
API = "https://api.github.com/repos/{repo}/rulesets/{ruleset}"
TIMEOUT = 30
# The pause doubles from `RETRY_DELAY`, so these two set the window a shed has to clear.
# The three copies of this retry hold the same bounds, and `Tools/test_retry_drift.py` is
# what keeps them equal.
ATTEMPTS = 5
RETRY_DELAY = 5.0
RETRY_STATUSES = frozenset({400, 408, 425, 429, 500, 502, 503, 504})


def expected_contexts(tool=WORKFLOW_RULE):
    """The checks `main` pins, from `Tools/check-workflows.py`, in one list.

    That is `REQUIRED_CONTEXTS` — the checks `ci.yml` reports — plus `REVIEW_CHECK`, the
    pin review. The review is required on `main` as well, but its name is held by its own
    rule and by `pin-review.yml`'s job rather than by `REQUIRED_CONTEXTS`, which only
    `ci.yml` can satisfy. The ruleset requires both, so this comparison must too: a
    pin-review check dropped from the ruleset stops blocking merges just as quietly.
    """
    spec = importlib.util.spec_from_file_location("check_workflows", tool)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return tuple(dict.fromkeys((*module.REQUIRED_CONTEXTS, module.REVIEW_CHECK)))


def bypasses(data):
    """The actors the ruleset lets past it; the API's `null` and `[]` both mean none."""
    return [
        actor for actor in data.get("bypass_actors") or [] if isinstance(actor, dict)
    ]


def branch_conditions(data):
    """(include, exclude) from the ruleset's `ref_name` condition, or (None, None)."""
    conditions = data.get("conditions")
    ref_name = conditions.get("ref_name") if isinstance(conditions, dict) else None
    if not isinstance(ref_name, dict):
        return None, None
    return list(ref_name.get("include") or []), list(ref_name.get("exclude") or [])


def covers_default_branch(patterns):
    """Whether any `ref_name` pattern applies to this repository's default branch."""
    for pattern in patterns:
        if pattern in ("~DEFAULT_BRANCH", "~ALL"):
            return True
        if fnmatch.fnmatchcase("refs/heads/main", str(pattern)):
            return True
    return False


def has_pull_request_rule(data):
    """Whether the ruleset requires every change to arrive through a pull request."""
    return any(
        isinstance(rule, dict) and rule.get("type") == "pull_request"
        for rule in data.get("rules") or []
    )


def entries_in(data):
    """The required-status-check entries, or None when the ruleset carries no such rule.

    Each entry carries a `context` and the `integration_id` of the app it is pinned to;
    the pin is read from the same entry, so a context cannot be checked for one and
    trusted for the other.
    """
    for rule in data.get("rules") or []:
        if isinstance(rule, dict) and rule.get("type") == "required_status_checks":
            parameters = rule.get("parameters") or {}
            return [
                entry
                for entry in parameters.get("required_status_checks") or []
                if isinstance(entry, dict)
            ]
    return None


def contexts_in(data):
    """The contexts a ruleset requires, or None when it carries no such rule."""
    entries = entries_in(data)
    return None if entries is None else [entry.get("context") for entry in entries]


def compare(data, required):
    """Every way this ruleset stops `required` from blocking a merge, as messages."""
    messages = []
    target = data.get("target")
    if target != "branch":
        messages.append(
            f"the ruleset targets {target!r}, not 'branch', so it enforces on tags rather "
            "than on `main` and its required checks block no merge into it; target must "
            "be 'branch'"
        )
    enforcement = data.get("enforcement")
    if enforcement != "active":
        messages.append(
            f"the ruleset is {enforcement!r}, not 'active', so it is not enforced and its "
            "required checks block nothing"
        )
    for actor in bypasses(data):
        who = str(actor.get("actor_type") or "unknown actor")
        if actor.get("actor_id"):
            who = f"{who} {actor['actor_id']}"
        messages.append(
            f"the ruleset lets {who} bypass it ({actor.get('bypass_mode') or 'always'}), "
            "so a merge can land without the required checks; bypass_actors must be empty"
        )
    include, exclude = branch_conditions(data)
    if include is None:
        messages.append(
            "the ruleset has no ref_name condition, so nothing shows it applies to the "
            "default branch; include '~DEFAULT_BRANCH'"
        )
    else:
        if not covers_default_branch(include):
            messages.append(
                f"the ruleset applies to {include!r}, which no longer covers the default "
                "branch, so its required checks do not block merges into main; include "
                "'~DEFAULT_BRANCH'"
            )
        if covers_default_branch(exclude):
            messages.append(
                f"the ruleset excludes the default branch ({exclude!r}), so its required "
                "checks do not block merges into main"
            )
    if not has_pull_request_rule(data):
        messages.append(
            "the ruleset has no pull_request rule, so a commit can be pushed straight to "
            "the default branch and never becomes a pull request: the pin review and the "
            "required checks are never created for it"
        )
    contexts = contexts_in(data)
    if contexts is None:
        messages.append(
            "the ruleset has no required_status_checks rule, so no check blocks a merge"
        )
        return messages
    for context in required:
        if context not in contexts:
            messages.append(
                f"the ruleset does not require {context!r}, so a pull request can merge "
                "without it; a hand edit here silently unblocks a check `main` pins"
            )
    for context in sorted(set(contexts)):
        if context not in required:
            messages.append(
                f"the ruleset requires {context!r}, which no workflow here is held to "
                "report; it can wait forever and block every merge"
            )
    pinned = {
        entry.get("context")
        for entry in entries_in(data) or []
        if entry.get("integration_id") == REQUIRED_APP_ID
    }
    reported = set()
    for entry in entries_in(data) or []:
        context = entry.get("context")
        if context not in required or context in pinned or context in reported:
            continue
        reported.add(context)
        app = entry.get("integration_id")
        source = "any app" if app is None else f"app {app}"
        messages.append(
            f"the ruleset requires {context!r} from {source}, not from app "
            f"{REQUIRED_APP_ID} (GitHub Actions), so a run another app posts under that "
            "name can stand in for the app's own and decide the merge; set "
            f"integration_id to {REQUIRED_APP_ID} on that context"
        )
    return messages


def refused(code, detail=""):
    """What a refused read means, naming the permission a private repository would need."""
    body = " ".join(str(detail).split())[:200]
    if code in (403, 404):
        return (
            f"HTTP {code} reading the ruleset: {body}. A public repository answers this "
            "read without a token; a private one needs Administration: read, which a "
            "workflow's permissions cannot grant — store a fine-grained token with that "
            "permission as RULESET_TOKEN and pass it here"
        )
    return f"HTTP {code} reading the ruleset: {body}"


def rate_limited(error, detail=""):
    """Whether a 403 is GitHub's request quota rather than a refusal of this token.

    Both come back as 403, so the headers and the body decide: an exhausted primary quota
    carries `x-ratelimit-remaining: 0` with a reset time, a secondary limit carries
    `retry-after`, and either body says "rate limit". Reading only the status reported a
    quota-exhausted run as a private repository needing `Administration: read`, which
    points at a fix that cannot help.
    """
    headers = getattr(error, "headers", None) or {}
    if str(headers.get("x-ratelimit-remaining", "")).strip() == "0":
        return True
    if headers.get("retry-after"):
        return True
    return "rate limit" in str(detail).lower()


def waiting(headers):
    """`; the quota resets at <UTC>` or `; GitHub asks for an N-second wait`, or ''."""
    reset = headers.get("x-ratelimit-reset")
    if reset:
        try:
            moment = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(reset)))
        except (TypeError, ValueError):
            moment = ""
        if moment:
            return f"; the quota resets at {moment}"
    after = headers.get("retry-after")
    if after:
        return f"; GitHub asks for a {after}-second wait"
    return ""


def rate_limited_message(error, detail=""):
    """What a rate-limited read means: nothing was judged, and a token is the fix."""
    headers = getattr(error, "headers", None) or {}
    body = " ".join(str(detail).split())[:200]
    said = f": {body}" if body else ""
    return (
        f"HTTP {error.code} reading the ruleset: GitHub rate-limited the request, so the "
        f"ruleset was not read and nothing is known about the checks it requires{said}"
        f"{waiting(headers)}. The unauthenticated quota is 60 requests an hour per "
        "address and GitHub answers 403 for it rather than 429; a token raises that to "
        "5000 an hour, and this audit already passes one as GITHUB_TOKEN. This is not a "
        "permissions problem, so no role's scopes or token's permissions would change it"
    )


def with_retries(action, attempts=ATTEMPTS, delay=RETRY_DELAY, sleep=None):
    """What `action` returns, retrying a failure a second attempt could survive.

    A connection that does not open, a timeout and a status in `RETRY_STATUSES` are
    retried, `delay` doubling between attempts, for at most `attempts` calls in all. The
    last failure is raised unchanged, so the caller still reports the status that never
    cleared rather than a wrapper around it.
    """
    for attempt in range(1, attempts + 1):
        try:
            return action()
        except urllib.error.HTTPError as error:
            if error.code not in RETRY_STATUSES or attempt == attempts:
                raise
        except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError):
            if attempt == attempts:
                raise
        (sleep or time.sleep)(delay * 2 ** (attempt - 1))
    raise AssertionError("attempts must be positive")  # pragma: no cover


# qlty-ignore(bandit:B310): every lookup URL is fixed HTTPS and a redirect away is refused.
def retrieve(request, timeout=TIMEOUT):
    """One response body, with a transient failure retried rather than fatal."""

    class HTTPSOnlyRedirects(urllib.request.HTTPRedirectHandler):
        """Follow a redirect only when it stays on HTTPS."""

        def redirect_request(self, req, fp, code, msg, headers, newurl):
            source = urllib.parse.urlsplit(req.full_url).scheme
            target = urllib.parse.urlsplit(
                urllib.parse.urljoin(req.full_url, newurl)
            )
            if source == "https" and target.scheme != "https":
                raise LookupError(f"refused redirect to non-HTTPS URL {newurl}")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    opener = urllib.request.build_opener(HTTPSOnlyRedirects())

    def ask():
        with opener.open(request, timeout=timeout) as response:
            return response.read()

    return with_retries(ask)


def read_ruleset(repo, ruleset, token=None):
    """(the ruleset, None) as the API returns it, or (None, why it could not be read)."""
    request = urllib.request.Request(
        API.format(repo=repo, ruleset=ruleset),
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ruleset-audit",
        },
    )
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        return json.loads(retrieve(request).decode("utf-8")), None
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        if error.code == 403 and rate_limited(error, detail):
            return None, rate_limited_message(error, detail)
        return None, refused(error.code, detail)
    except (
        urllib.error.URLError,
        TimeoutError,
        socket.timeout,
        LookupError,
        json.JSONDecodeError,
    ) as error:
        return None, f"could not read {request.full_url}: {error}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY"),
        help="owner/name; defaults to $GITHUB_REPOSITORY, which a workflow sets",
    )
    parser.add_argument(
        "--ruleset",
        type=int,
        default=DEFAULT_RULESET,
        help=f"ruleset id (default: {DEFAULT_RULESET})",
    )
    args = parser.parse_args(argv)

    problems = []
    if not args.repo:
        problems.append(
            "no repository: pass --repo owner/name, or set GITHUB_REPOSITORY, which a "
            "workflow already sets"
        )
    else:
        token = os.environ.get("RULESET_TOKEN") or os.environ.get("GITHUB_TOKEN")
        data, problem = read_ruleset(args.repo, args.ruleset, token)
        if problem:
            problems.append(problem)
        else:
            problems.extend(compare(data, expected_contexts()))

    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        print(f"{len(problems)} ruleset check(s) failed", file=sys.stderr)
        return 1

    print(
        f"ok ruleset {args.ruleset} on {args.repo} targets branches, requires exactly the "
        f"{len(expected_contexts())} check(s) main pins from app {REQUIRED_APP_ID} (GitHub "
        "Actions) and a pull request before merging, is enforced, covers the default "
        "branch and has no bypass actor"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
