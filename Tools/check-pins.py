#!/usr/bin/env python3
"""Audit every pinned action and image in the workflows against its release comment.

Dependabot's `github-actions` updater moves a pinned SHA and the comment beside it
together, but it cannot notice that the comment was wrong in the first place: a pin
copied from another release, or a tag that points somewhere else than the SHA, passes
every offline check this repository runs. This script asks the registries:

- for `owner/repo[/subpath]@<40-hex>  # vX.Y.Z`, that `vX.Y.Z` in `owner/repo`
  resolves to that commit;
- for `docker://image[:tag]@sha256:<digest>`, that the registry serves that digest,
  and that the tag resolves to it when the reference carries one.

It needs network access, so it is not part of `Validate`. `Tools/test_check_pins.py`
pins its rules offline and `Validate` runs that as `Self-test the pin check`.
`.github/workflows/pin-audit.yml` runs this file daily and on demand with `GITHUB_TOKEN`
set, which the script reads: its lookups outrun the unauthenticated GitHub API quota (60
requests an hour) and every pin would report `HTTP 403` instead of a verdict. Also run it
by hand after a pin changes, with the same variable set.

That workflow's issue steps are the half a passing run never reaches, so a dispatch may set
`simulate_failure` and fail the job with a canned `FAIL: ` line instead of auditing the
pins — which is how they are exercised against real GitHub without moving a tag, and why
the run that files the drill's issue checks nothing.

Two traps it handles, because each looks like a mismatch when it is not:

- a subpath is not a repository: `github/codeql-action/init` and `.../analyze` live in
  `github/codeql-action`, so only the first two path segments go into the API path;
- release tags are often annotated: the ref then points at a tag object whose `object`
  is the commit, so the ref has to be dereferenced once before the comparison.

A repository pinned at more than one subpath is one release: `github/codeql-action/init`
and `.../analyze` ship together, and the analyzer refuses a run whose steps disagree. Each
pin resolves against its own release comment, so the per-pin verdict reads a split pair as
two sound pins — the reason `Tools/check-runtimes.py` has a rule for the pair. This audit
makes the same comparison with what the registry answered: the subpaths of one repository
must carry one commit, and a pair on two is a failure naming each pin with its file and
line. A subpath added later is compared by being written, and a repository pinned once is
not a pair and is not reported.

A flaky registry is not a wrong pin, so both lookups go through `with_retries`: a
connection that does not open, a timeout, and a status in `RETRY_STATUSES` — a 5xx, 408,
425, 429, and the bare 400 Docker Hub answers instead of 429 while it sheds anonymous
load — are asked again, up to five times with the pause doubling from five seconds, the
window every copy of this retry uses and `Tools/test_retry_drift.py` holds equal. That
bare 400 is exactly how Docker Hub answered once while it shed anonymous load, failing a
check on a tree that was fine; here it would have
filed an issue about nothing, since a failed run files one. Three attempts from two
seconds were six seconds in all and that shed outlasted them, which is why the window is
this one. A status outside that set, a body that does not parse and a digest that differs
are never retried: a second attempt fails the same way, and retrying would only hide the
reason. The last failure is raised unchanged, so the line still names the status that
never cleared.

A 403 is not retried, but it has two meanings, and they need different fixes: a token that
may not read the repository, and the request quota, which GitHub also answers with 403
(rather than 429) for the 60-an-hour unauthenticated limit and for a secondary limit — the
latter carries `x-ratelimit-remaining: 0`, `retry-after`, or a body that says "rate
limit". Reading the status alone printed `api.github.com returned HTTP 403` beside every
pin, which reads like a stale pin and sends the reader to check a pin that is fine; the
headers and body are read first, and a rate-limited lookup says the tag was not resolved
rather than that it resolved elsewhere.

Every entry is printed, one line each, whether it passed, failed or was skipped. A skip
is a local reusable workflow (`uses: ./.github/workflows/x.yml`): there is no SHA or tag
to resolve, so it is not a fault, but it is named with its file, line and reason all the
same, so the summary's count can be reconciled with the log instead of taken on trust.

Usage:
    python Tools/check-pins.py
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"

ACTION = re.compile(r"^(?P<action>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./-]+)?)"
                    r"@(?P<sha>[0-9a-f]{40})$")
IMAGE = re.compile(r"^docker://(?P<image>[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)"
                   r"(?::(?P<tag>[A-Za-z0-9_.-]+))?@sha256:(?P<digest>[0-9a-f]{64})$")
RELEASE = re.compile(r"^v\d+(?:\.\d+)*$")
IMAGE_TAG = re.compile(r"^v?\d+(?:\.\d+)*$")
# A `uses:` may carry a YAML anchor (`uses: &checkout owner/repo@<sha> # vX.Y.Z`);
# its aliases (`uses: *checkout`) are skipped, since a pin is audited where written.
USES = re.compile(
    r"^\s*-?\s*uses:\s*(?:&[A-Za-z0-9_-]+\s+)?(?P<target>\S+)\s*"
    r"(?:#\s*(?P<comment>.+?))?\s*$"
)
IMAGE_TYPES = (
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
)
# The pause doubles from `RETRY_DELAY`, so these two set the window a shed has to clear.
# The three copies of this retry hold the same bounds, and `Tools/test_retry_drift.py` is
# what keeps them equal.
ATTEMPTS = 5
RETRY_DELAY = 5.0
# 400 is here on purpose: Docker Hub's token endpoint answers it instead of 429 when it
# is shedding anonymous load, which is what failed the image check once with nothing wrong.
RETRY_STATUSES = frozenset({400, 408, 425, 429, 500, 502, 503, 504})


class Pin(NamedTuple):
    target: str
    comment: str
    where: str


def pins_from_workflows(directory=WORKFLOWS):
    """Every `uses:` in the workflow files, in file and line order.

    Both spellings GitHub accepts are read (`.yml` and `.yaml`): a workflow renamed to
    the other one would otherwise drop out of the audit with nothing to show it.

    A line may anchor its pin (`uses: &checkout owner/repo@<sha> # vX.Y.Z`); the other
    jobs then alias it (`uses: *checkout`), and those lines are skipped because the pin
    they point at is audited once, where it is written.
    """
    pins = []
    for path in sorted(Path(directory).glob("*.y*ml")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("#"):
                continue  # a commented-out example is not a pin
            match = USES.match(line)
            if match and not match.group("target").startswith("*"):
                pins.append(
                    Pin(
                        target=match.group("target"),
                        comment=(match.group("comment") or "").strip(),
                        where=f"{path.name}:{number}",
                    )
                )
    return pins


def repo_of(action):
    """The repository of an action reference, dropping any subpath (`.../init`)."""
    return "/".join(action.split("/")[:2])


def commit_of_ref(ref, fetch_tag_object):
    """The commit SHA a tag ref points at, dereferencing one annotated tag."""
    obj = ref["object"]
    if obj["type"] == "commit":
        return obj["sha"]
    if obj["type"] != "tag":
        raise LookupError(f"the tag points at a {obj['type']}")
    tag = fetch_tag_object(obj["sha"])
    if tag["object"]["type"] != "commit":
        raise LookupError(f"the tag object points at a {tag['object']['type']}")
    return tag["object"]["sha"]


def check_pin(pin, resolve_tag, resolve_image):
    """Return (ok, message); ok is None for a local workflow, which has nothing to pin."""
    target, comment = pin.target, pin.comment

    if target.startswith("./"):
        return None, "local workflow, nothing to pin"

    image = IMAGE.match(target)
    if image:
        if comment and not IMAGE_TAG.match(comment):
            return False, f"comment {comment!r} is not a release tag such as v1.7.12"
        reference = image.group("tag") or f"sha256:{image.group('digest')}"
        try:
            served = resolve_image(image.group("image"), reference)
        except LookupError as error:
            return False, f"cannot reach {image.group('image')}:{reference}: {error}"
        pinned = f"sha256:{image.group('digest')}"
        if served != pinned:
            return False, f"registry serves {served or 'no digest'} for {reference}, not {pinned}"
        return True, f"image digest resolves ({reference})"

    action = ACTION.match(target)
    if not action:
        return False, "not owner/repo[/subpath]@<40-hex SHA> or a docker image digest"
    if not comment:
        return False, "no release comment; expected `# vX.Y.Z` after the pin"
    if not RELEASE.match(comment):
        return False, f"comment {comment!r} is not a release tag such as v4.4.0"
    try:
        resolved = resolve_tag(action.group("action"), comment)
    except LookupError as error:
        return False, f"cannot confirm {comment}: {error}"
    if resolved != action.group("sha"):
        return False, (
            f"pinned {action.group('sha')}, but {comment} in "
            f"{repo_of(action.group('action'))} is {resolved}"
        )
    return True, f"{comment} resolves to the pinned commit"


def check_pairs(pins):
    """`(passed, problems)` for every repository pinned at more than one subpath.

    The subpaths of one repository are released together, so they must carry one commit:
    `github/codeql-action/init` and `.../analyze` are the pair here, and a third such as
    `upload-sarif` joins the rule by being written. Nothing is resolved: two different
    SHAs are a split pair whatever the tags say, and that is the state the per-pin
    verdict cannot see. Each line is ready to print.
    """
    grouped = {}
    for pin in pins:
        match = ACTION.match(pin.target)
        if match is None:
            continue  # an image or an unpinned reference has no subpath to compare
        name = match.group("action")
        subpath = name.split("/", 2)[2] if name.count("/") > 1 else ""
        grouped.setdefault(repo_of(name), []).append((name, subpath, match.group("sha"), pin.where))

    passed, problems = [], []
    for repo, entries in sorted(grouped.items()):
        subpaths = {subpath for _, subpath, _, _ in entries}
        if len(subpaths) < 2:
            continue
        commits = {sha for _, _, sha, _ in entries}
        # Named by subpath, since the repository is already the first word of the line.
        names = ", ".join(sorted(subpath or repo for subpath in subpaths))
        if len(commits) == 1:
            passed.append(f"{repo} is pinned to one commit by {names}: {commits.pop()}")
            continue
        listed = "; ".join(f"{name}@{sha} ({where})" for name, _, sha, where in entries)
        problems.append(
            f"{repo} is on {len(commits)} commits across the workflows: {listed}; its "
            "subpaths ship in one release, so a run whose steps disagree fails even "
            "though each pin's release comment resolves"
        )
    return passed, problems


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
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == attempts:
                raise
        (sleep or time.sleep)(delay * 2 ** (attempt - 1))
    raise AssertionError("attempts must be positive")  # pragma: no cover


def retrieve(request, timeout):
    """One request's body and headers, with a transient failure retried."""

    def ask():
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read(), response.headers

    return with_retries(ask)


def github_rate_limited(error, detail=""):
    """Whether a GitHub 403 is the request quota rather than a refusal of the token.

    Both come back as 403, so the headers and the body decide: an exhausted primary quota
    carries `x-ratelimit-remaining: 0` with a reset time, a secondary limit carries
    `retry-after`, and either body says "rate limit". Reading only the status reported a
    quota-exhausted audit as `api.github.com returned HTTP 403` beside every pin, which
    reads like a stale pin.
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
    """What a rate-limited lookup means: the tag was not resolved, so the pin is not
    wrong."""
    headers = getattr(error, "headers", None) or {}
    body = " ".join(str(detail).split())[:200]
    said = f": {body}" if body else ""
    return (
        f"GitHub rate-limited the request (HTTP {error.code}){waiting(headers)}, and the "
        f"tag was not resolved: no pin was judged{said}. The unauthenticated quota is 60 "
        "requests an hour per address and GitHub answers 403 for it rather than 429; a "
        "token raises that to 5000 an hour, which is what GITHUB_TOKEN is for in "
        "pin-audit.yml. This is not a stale pin, and re-pinning would not fix it"
    )


def github_json(path, token=None):
    headers = {"User-Agent": "check-pins", "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request("https://api.github.com" + path, headers=headers)
    try:
        body, _ = retrieve(request, 20)
        return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")
        if error.code == 403 and github_rate_limited(error, detail):
            raise LookupError(rate_limited_message(error, detail)) from error
        raise LookupError(f"api.github.com returned HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise LookupError(f"cannot reach api.github.com: {error.reason}") from error


def resolve_action_tag(action, tag, token=None):
    """The commit `tag` points at in the repository that holds `action`."""
    repo = repo_of(action)
    ref = github_json(f"/repos/{repo}/git/ref/tags/{urllib.parse.quote(tag)}", token)
    return commit_of_ref(ref, lambda sha: github_json(f"/repos/{repo}/git/tags/{sha}", token))


def resolve_image_digest(image, reference):
    """The digest the Docker Hub registry serves for `image:reference`."""
    scope = urllib.parse.quote(f"repository:{image}:pull", safe=":/")
    auth = urllib.request.Request(
        "https://auth.docker.io/token?service=registry.docker.io&scope=" + scope,
        headers={"User-Agent": "check-pins"},
    )
    try:
        body, _ = retrieve(auth, 20)
        token = json.loads(body.decode("utf-8"))["token"]
        request = urllib.request.Request(
            f"https://registry-1.docker.io/v2/{image}/manifests/{reference}",
            method="HEAD",
            headers={
                "User-Agent": "check-pins",
                "Authorization": f"Bearer {token}",
                "Accept": ", ".join(IMAGE_TYPES),
            },
        )
        _, answer = retrieve(request, 20)
        return answer.get("Docker-Content-Digest", "")
    except urllib.error.HTTPError as error:
        raise LookupError(f"registry returned HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise LookupError(f"cannot reach the registry: {error.reason}") from error


def main(argv):
    if argv:
        print(f"usage: check-pins.py takes no arguments (got: {' '.join(argv)})", file=sys.stderr)
        return 2

    pins = pins_from_workflows()
    if not pins:
        print("FAIL: no `uses:` entries found under .github/workflows", file=sys.stderr)
        return 1

    token = os.environ.get("GITHUB_TOKEN") or None
    image_cache = {}

    def cached(kind, key, resolve):
        """One registry call per unique pin, failures included."""
        if key not in image_cache:
            try:
                image_cache[key] = (True, resolve())
            except LookupError as error:
                image_cache[key] = (False, error)
        ok, value = image_cache[key]
        if not ok:
            raise value
        return value

    def cached_tag(action, tag):
        return cached("tag", (action, tag), lambda: resolve_action_tag(action, tag, token))

    def cached_image(image, reference):
        return cached("image", (image, reference), lambda: resolve_image_digest(image, reference))

    checked = skipped = failures = 0
    for pin in pins:
        ok, message = check_pin(pin, cached_tag, cached_image)
        label = pin.target + (f" # {pin.comment}" if pin.comment else "")
        if ok is None:
            skipped += 1
            # Named, not just counted: a bare total leaves a reader unable to tell which
            # line was skipped or whether a new one appeared, so print the entry and its
            # reason beside the verdicts, in file and line order.
            print(f"skip {label} ({pin.where}): {message}")
            continue
        checked += 1
        if ok:
            print(f"ok {label} ({pin.where}): {message}")
        else:
            print(f"FAIL: {label} ({pin.where}): {message}", file=sys.stderr)
            failures += 1

    passed, problems = check_pairs(pins)
    for line in passed:
        print(f"ok {line}")
    for line in problems:
        print(f"FAIL: {line}", file=sys.stderr)
        failures += 1

    print(f"{checked} pin(s) audited, {skipped} skipped, {failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
