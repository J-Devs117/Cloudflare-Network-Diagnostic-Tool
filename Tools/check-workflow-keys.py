#!/usr/bin/env python3
"""Audit the key sets in `Tools/check-workflows.py` against GitHub's workflow schema.

`Tools/check-workflows.py` holds four lists of the keys GitHub reads: the events `on:` may
name, the filters an event reads, the entries under `workflow_dispatch` and `workflow_call`,
and the keys under `strategy`. It holds them by hand, on purpose — a check that asked a
network service what a file means could not run in `Validate` — so a key GitHub adds later
is a valid workflow the rule fails, and a merge is blocked by an audit that is out of date
rather than by anything wrong in the change. This script is the other half: it reads
`actions/runner`'s own workflow schema, `workflow-v1.0.json`, extracts the same four sets
from it, and compares them with the rule.

The schema is read at a pinned commit rather than at `main`. A schema that moved would
change what this audit judges under a commit that already passed, which is the failure the
pin, ruleset and main-health audits exist for; the commit is recorded in
`docs/Workflow-Keys.state` beside the reading, and a record written from another commit
fails rather than being compared.

The comparison has a direction, because the two sides make different promises. A key the
schema reads and the rule does not accept makes the rule fail a valid workflow, so it is a
`FAIL:` line: the record is the last reading, and a schema key the record does not hold is
the same fault one step out — the schema moved and nobody re-read it. A key the rule
accepts and the schema does not list is the other way round: the rule is then lenient, it
accepts a key GitHub ignores, and the loss is a typo that is not caught rather than a merge
that is blocked. That direction is printed as a `note` with its count and does not fail the
run, since `options` under a `workflow_dispatch` input is one of them and the workflow
syntax documents it.

`--record` writes what it read to `docs/Workflow-Keys.state`, and that file is what the
offline self-test holds the rule to: every key in the record must be one the rule accepts,
so the reading reaches the rule in `Validate` as well as in this audit. Running `--record`
alone does not silence a schema key the rule lacks — the record then holds it and the same
run fails on the rule side.

A schema that lacks one of the definitions this reads — a file cut down to the event list,
or one from another project — is refused before it is compared or recorded. Every definition
is required to hold a key, and a reading that comes out empty is refused too: `on-string`
may name only the strings this audit excludes, which are shapes rather than events. So
`--record` cannot write a partial reading over the state file and call it a pass.

It needs network access, so it is not part of `Validate`. `Tools/test_check_workflow_keys.py`
pins its rules offline and `Validate` runs that as a self-test. `.github/workflows/
key-drift-audit.yml` runs this file daily and on demand, with `GITHUB_TOKEN` set so the
request is authenticated.

A flaky response is not a schema that moved, and the audit files an issue when it fails,
so the schema read goes through `with_retries`: a connection that does not open, a timeout
(including Python 3.8's `socket.timeout` during the read), and a status in
`RETRY_STATUSES` — 500, 502, 503 or 504, 408, 425, 429, and the bare 400 GitHub answers
while it sheds load — are asked again, up to five times with the pause doubling from five
seconds. A 401, 403 or 404 is never retried: it is the whole answer. Neither is a body that
does not parse, since a second attempt reads the same bytes; the read is repeated, the
parse is not. The last failure is reported unchanged, so the `FAIL` line still names the
status or reason that never cleared.

An HTTPS read never follows a redirect to a URL outside HTTPS: the redirect is refused
before it is followed, so a fixed HTTPS start URL cannot move the read to cleartext.

Usage:
    python Tools/check-workflow-keys.py
    python Tools/check-workflow-keys.py --schema workflow-v1.0.json
    python Tools/check-workflow-keys.py --record
"""

import datetime
import importlib.util
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORD = ROOT / "docs" / "Workflow-Keys.state"
RULE = ROOT / "Tools" / "check-workflows.py"
# The commit `actions/runner`'s schema was read at on 2026-12-12. Bumping it is a deliberate
# act: the reading is recorded again, and any key the new schema adds is added to the rule
# before the pin moves, so the two never disagree in the tree for a moment.
SCHEMA_COMMIT = "75697f7df6b1104a47f8109b276e38f700fd921f"
SCHEMA_URL = (
    "https://raw.githubusercontent.com/actions/runner/"
    + SCHEMA_COMMIT
    + "/src/Sdk/WorkflowParser/workflow-v1.0.json"
)
TIMEOUT = 30
# The pause doubles from `RETRY_DELAY`, so these two set the window a shed has to clear.
# The three copies of this retry hold the same bounds, and `Tools/test_retry_drift.py` is
# what keeps them equal.
ATTEMPTS = 5
RETRY_DELAY = 5.0
RETRY_STATUSES = frozenset({400, 408, 425, 429, 500, 502, 503, 504})
# Where each of the four sets lives in the schema. The names are the schema's own, checked
# against the file at `SCHEMA_COMMIT`: `on-string` lists the events as `-string` definitions,
# `on-event-config-mapping-relaxed` is the union of every event's filters, the three entry
# kinds are one definition each, and `strategy` is a mapping of its own.
EVENTS_DEFINITION = "on-string"
EVENT_SUFFIX = "-string"
FILTER_DEFINITION = "on-event-config-mapping-relaxed"
ENTRY_DEFINITIONS = {
    "inputs": (
        "workflow-dispatch-input-mapping-relaxed",
        "workflow-call-input-definition",
    ),
    "outputs": ("workflow-call-output-definition",),
    "secrets": ("workflow-call-secret-mapping-definition",),
}
STRATEGY_DEFINITION = "strategy"
# The `-string` definitions in `on-string` that are not event names. Each is named with what
# it is instead, so the exclusion is read rather than trusted: `dynamic` is what the schema
# calls an expression where an event name goes, and the rest are shapes shared by other
# definitions, which a workflow never writes in `on:`.
NON_EVENTS = {
    "sequence-of-on-string": "a sequence of event names, not an event name",
    "dynamic-string": "the placeholder for an expression, not an event name",
    "input-type-string": "an input's type, not an event name",
    "non-empty-string": "a shared string shape, not an event name",
    "sequence-of-non-empty-string": "a shared sequence shape, not an event name",
}
THE_GROUPS = ("events", "filters", "entries", "strategy")
# The definitions this reads, each with the word for what it holds, in the order a fault is
# printed. Every one is required to hold a key, because a definition that is absent and one
# whose key list is empty both read as no key at all, and a partial reading written by
# `--record` would replace the state file with one that holds less than the schema does.
REQUIRED = (
    (EVENTS_DEFINITION, "event"),
    (FILTER_DEFINITION, "filter"),
) + tuple(
    (name, kind[:-1] + " key")
    for kind, names in ENTRY_DEFINITIONS.items()
    for name in names
) + (
    (STRATEGY_DEFINITION, "strategy key"),
)
# A reading, as the record writes it: one line per key, so a diff of the record names the
# one key that arrived rather than a line of JSON nobody reads.
RECORD_KEYS = ("schema", "recorded")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def properties(definitions, name):
    """The property names of one schema definition, sorted; empty for an unknown one."""
    mapping = definitions.get(name, {}).get("mapping") or {}
    return sorted(mapping.get("properties") or {})


def definition_keys(definitions, name):
    """The names one definition holds, read from where that kind of definition keeps them."""
    definition = definitions.get(name)
    if not isinstance(definition, dict):
        return []
    if name == EVENTS_DEFINITION:
        return list(definition.get("one-of") or [])
    return properties(definitions, name)


def missing_definitions(definitions):
    """The definitions this reads that hold no key, each with what is therefore unread.

    A definition that is absent, one that is not a mapping, and one whose key list is empty
    all say the same thing: there is no key to compare. `main` prints these as `FAIL:` lines
    and stops before it writes, so a partial schema leaves `docs/Workflow-Keys.state` as it
    was rather than replacing it with a partial reading.
    """
    faults = []
    for name, what in REQUIRED:
        if definition_keys(definitions, name):
            continue
        if not isinstance(definitions.get(name), dict):
            faults.append(f"holds no {name} definition, so no {what} was read")
        else:
            faults.append(f"lists no {what} in its {name} definition")
    return faults


def empty_sets(schema):
    """The groups a reading holds no key in, as the words a fault prints.

    A definition can hold a key and still read as nothing: every name in `on-string` may be
    one `NON_EVENTS` excludes, and a property mapping may list a name this takes for a
    shape rather than a key. `--record` would then write a reading with no event in it and
    exit 0, so `main` refuses the reading before it writes.
    """
    nouns = {"events": "events", "filters": "filters", "strategy": "strategy keys"}
    empty = [nouns[group] for group in nouns if not schema[group]]
    empty.extend(kind + " keys" for kind, keys in schema["entries"].items() if not keys)
    return empty


def schema_sets(definitions):
    """The four sets as `actions/runner`'s schema states them.

    `unions` is `events` in `one-of` order, which is the schema's own order, and every
    other set is a property list, which has no order to keep.
    """
    order = definitions.get(EVENTS_DEFINITION, {}).get("one-of") or []
    events = []
    for name in order:
        if not name.endswith(EVENT_SUFFIX) or name in NON_EVENTS:
            continue
        events.append(name[: -len(EVENT_SUFFIX)].replace("-", "_"))
    entries = {
        kind: sorted({key for name in names for key in properties(definitions, name)})
        for kind, names in ENTRY_DEFINITIONS.items()
    }
    return {
        "events": sorted(events),
        "filters": properties(definitions, FILTER_DEFINITION),
        "entries": entries,
        "strategy": properties(definitions, STRATEGY_DEFINITION),
    }


def rule_sets(module):
    """The four sets as `Tools/check-workflows.py` holds them.

    The rule keeps a filter list per event and a default for every event it does not name,
    because a filter one event reads is not one another reads; the audit compares the union
    of those lists, which is the same question the schema's union answers. The rule being
    permissive in one event's list is a lenient rule, not a blocked merge.
    """
    filters = set(module.EVENT_DEFAULT_KEYS)
    for keys in module.EVENT_KEYS.values():
        filters.update(keys)
    return {
        "events": sorted(module.EVENTS),
        "filters": sorted(filters),
        "entries": {kind: sorted(keys) for kind, keys in module.ENTRY_KEYS.items()},
        "strategy": sorted(module.STRATEGY_KEYS),
    }


def read_record(path):
    """The last reading, as `docs/Workflow-Keys.state` writes it; None when it is unreadable.

    A line this does not understand is left out rather than guessed at, and the reason
    travels back with the reading, so a record edited by hand says what it lost.
    """
    text = Path(path).read_text(encoding="utf-8")
    reading = {
        "commit": "",
        "recorded": "",
        "events": [],
        "filters": [],
        "entries": {"inputs": [], "outputs": [], "secrets": []},
        "strategy": [],
    }
    problems = []
    for number, line in enumerate(text.splitlines(), 1):
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        head, rest = words[0], words[1:]
        if head == "schema" and len(rest) == 1:
            reading["commit"] = rest[0]
        elif head == "recorded" and len(rest) == 1:
            reading["recorded"] = rest[0]
        elif head == "event" and len(rest) == 1:
            reading["events"].append(rest[0])
        elif head == "filter" and len(rest) == 1:
            reading["filters"].append(rest[0])
        elif head == "entry" and len(rest) == 2:
            if rest[0] not in reading["entries"]:
                reading["entries"][rest[0]] = []
            reading["entries"][rest[0]].append(rest[1])
        elif head == "strategy" and len(rest) == 1:
            reading["strategy"].append(rest[0])
        else:
            problems.append(f"docs/Workflow-Keys.state:{number}: {line!r} is not a reading")
    for kind in ("events", "filters", "strategy"):
        reading[kind].sort()
    for kind in reading["entries"]:
        reading["entries"][kind].sort()
    return reading, problems


def record_text(schema, commit, today):
    """The record's lines for a reading: one key per line, short, and in a fixed order."""
    lines = [f"schema {commit}", f"recorded {today}"]
    lines.extend(f"event {name}" for name in schema["events"])
    lines.extend(f"filter {key}" for key in schema["filters"])
    for kind in sorted(ENTRY_DEFINITIONS):
        lines.extend(f"entry {kind} {key}" for key in schema["entries"].get(kind, []))
    lines.extend(f"strategy {key}" for key in schema["strategy"])
    return "\n".join(lines) + "\n"


def write_record(path, schema, commit, today):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(record_text(schema, commit, today), encoding="utf-8")
    counts = ", ".join(f"{len(schema[group])} {group}" for group in THE_GROUPS)
    print(f"wrote {path} from the schema at {commit}: {counts}")


def shortfall(want, have):
    """The keys in `want` that `have` does not hold, in `want`'s order."""
    return [key for key in want if key not in have]


def compare_record(record, schema, commit):
    """The keys the schema reads that the record does not hold, and the record's own faults.

    The record is the last reading, so a schema key it lacks is the schema having moved;
    that is the fault this audit exists to report, one run before the rule is the thing
    that is wrong. A key the record holds and the schema no longer lists is the other
    direction and prints as a note.
    """
    problems = []
    notes = []
    if record["commit"] != commit:
        problems.append(
            f"the record was read from the schema at {record['commit'] or 'no commit'}, "
            f"and this audit reads {commit}; run --record against the pinned commit"
        )
    if not DATE.match(record["recorded"] or ""):
        problems.append(
            f"the record's `recorded` line is {record['recorded']!r}, and a reading is "
            "dated `YYYY-MM-DD`"
        )
    for group in ("events", "filters", "strategy"):
        for key in shortfall(schema[group], record[group]):
            problems.append(
                f"the schema lists the {group[:-1]} {key!r}, which the record does not "
                "hold; run --record, then add the key to Tools/check-workflows.py"
            )
        for key in shortfall(record[group], schema[group]):
            notes.append(f"the record holds the {group[:-1]} {key!r}, which the schema dropped")
    for kind, keys in schema["entries"].items():
        held = record["entries"].get(kind, [])
        for key in shortfall(keys, held):
            problems.append(
                f"the schema lists the {kind} key {key!r}, which the record does not "
                "hold; run --record, then add the key to Tools/check-workflows.py"
            )
        for key in shortfall(held, keys):
            notes.append(f"the record holds the {kind} key {key!r}, which the schema dropped")
    return problems, notes


# What each of the four sets is called in a message, in the place a key is written.
LABELS = {"events": "event", "filters": "`on:` key", "strategy": "strategy key"}


def compare_rule(record, rule):
    """The record's keys the rule does not accept, and the rule's keys the schema lacks.

    A key in the record that the rule refuses is a valid workflow the rule would fail, and
    the record is there so that fault reaches `Validate` with no network. The other way is
    a rule that accepts more than this schema lists: it cannot fail a valid workflow, so it
    is printed as a note rather than failed here.
    """
    problems = []
    notes = []
    for group in ("events", "filters", "strategy"):
        # The filter group is every key an event config may hold, and `workflow_dispatch`
        # and `workflow_call` hold `inputs`, `outputs` and `secrets` there, so the group is
        # named for the place rather than called a filter: a note reading "the rule also
        # accepts the filter 'inputs'" would name a filter that no event has.
        label = LABELS[group]
        for key in shortfall(record[group], rule[group]):
            problems.append(
                f"the record holds the {label} {key!r}, which Tools/check-workflows.py "
                "does not accept, so the rule fails a workflow GitHub runs"
            )
        for key in shortfall(rule[group], record[group]):
            notes.append(f"the rule also accepts the {label} {key!r}")
    for kind, keys in record["entries"].items():
        accepted = rule["entries"].get(kind, [])
        for key in shortfall(keys, accepted):
            problems.append(
                f"the record holds the {kind} key {key!r}, which Tools/check-workflows.py "
                "does not accept, so the rule fails a workflow GitHub runs"
            )
        for key in shortfall(accepted, keys):
            notes.append(f"the rule also accepts the {kind} key {key!r}")
    return problems, notes


def load_rule(path=RULE):
    """`Tools/check-workflows.py` by path, so its four constants are read, not its main."""
    spec = importlib.util.spec_from_file_location("check_workflows_rule", str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def fetch(url, token=None, timeout=TIMEOUT):
    """The schema's bytes, with the token when one is set, so the request is signed."""
    headers = {"User-Agent": "check-workflow-keys"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        return retrieve(request, timeout)
    except urllib.error.HTTPError as error:
        raise LookupError(f"the schema answered HTTP {error.code}") from error
    except urllib.error.URLError as error:
        raise LookupError(f"cannot reach the schema: {error.reason}") from error


def load_schema(path=None, url=SCHEMA_URL, token=None):
    """The schema's `definitions`, from a file when one is named, the network otherwise."""
    if path:
        body = Path(path).read_bytes()
        where = str(path)
    else:
        body = fetch(url, token=token)
        where = url
    try:
        document = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as error:
        raise LookupError(f"{where} is not JSON: {error}") from error
    definitions = document.get("definitions")
    if not isinstance(definitions, dict) or not definitions:
        raise LookupError(f"{where} holds no `definitions` mapping")
    return definitions, where


def parse_arguments(argv):
    """The options this takes, parsed by hand so an unknown one is named, not ignored."""
    options = {"schema": None, "state": RECORD, "record": False, "help": False}
    rest = list(argv)
    while rest:
        argument = rest.pop(0)
        if argument in ("--schema", "--state"):
            if not rest:
                raise ValueError(f"{argument} needs a path")
            options[argument[2:]] = rest.pop(0)
        elif argument == "--record":
            options["record"] = True
        elif argument in ("-h", "--help"):
            options["help"] = True
        else:
            raise ValueError(f"unknown argument {argument!r}")
    return options


def usage():
    print(
        "usage: check-workflow-keys.py [--schema PATH] [--state PATH] [--record]",
        file=sys.stderr,
    )


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else list(argv)
    try:
        options = parse_arguments(arguments)
    except ValueError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        usage()
        return 2
    if options["help"]:
        usage()
        return 0

    token = os.environ.get("GITHUB_TOKEN") or None
    try:
        definitions, where = load_schema(options["schema"], token=token)
    except (LookupError, OSError) as error:
        print(f"FAIL: cannot read the schema: {error}", file=sys.stderr)
        return 1
    try:
        schema = schema_sets(definitions)
    except (AttributeError, TypeError) as error:
        print(f"FAIL: {where} is not the shape this reads: {error}", file=sys.stderr)
        return 1
    faults = missing_definitions(definitions)
    if faults:
        for fault in faults:
            print(f"FAIL: {where} {fault}", file=sys.stderr)
        print(
            f"FAIL: {len(faults)} definition(s) this audit reads hold no key, so nothing "
            "was recorded and nothing was judged",
            file=sys.stderr,
        )
        return 1

    empty = empty_sets(schema)
    if empty:
        print(
            f"FAIL: {where} reads no {', '.join(empty)}, so nothing was recorded and "
            "nothing was judged",
            file=sys.stderr,
        )
        return 1

    try:
        rule = rule_sets(load_rule())
    except (OSError, AttributeError) as error:
        print(f"FAIL: cannot read the rule's key sets: {error}", file=sys.stderr)
        return 1

    if options["record"]:
        today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
        write_record(options["state"], schema, SCHEMA_COMMIT, today)

    try:
        record, problems = read_record(options["state"])
    except OSError as error:
        print(f"FAIL: cannot read {options['state']}: {error}", file=sys.stderr)
        return 1

    schema_problems, schema_notes = compare_record(record, schema, SCHEMA_COMMIT)
    rule_problems, rule_notes = compare_rule(record, rule)
    problems.extend(schema_problems)
    problems.extend(rule_problems)

    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    for note in schema_notes + rule_notes:
        print(f"note: {note}")

    counts = ", ".join(f"{len(schema[group])} {group}" for group in THE_GROUPS)
    print(f"ok {where}: {counts} read from the schema at {SCHEMA_COMMIT}")
    print(f"ok the record names {SCHEMA_COMMIT} and is dated {record['recorded'] or 'never'}")
    if not problems:
        print(
            "ok every key the record holds is one Tools/check-workflows.py accepts; "
            f"{len(schema_notes) + len(rule_notes)} key(s) it accepts and the schema does "
            "not list are named above, which is lenient rather than blocking"
        )
    if problems:
        print(f"{len(problems)} difference(s) between the schema, the record and the rule")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
