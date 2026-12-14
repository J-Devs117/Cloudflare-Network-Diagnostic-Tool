#!/usr/bin/env python3
"""Check .github/dependabot.yml so a typo cannot silently stop the action updates.

GitHub reads this file only from the default branch and says nothing when it is
malformed or a key is misspelled: the updates simply never arrive. No workflow reads
it either, so without this check a broken file is invisible until someone notices the
Dependabot pull requests stopped.

The npm entry is held to the lockfiles that exist, because Dependabot reads only the ones
under a directory the entry names: a lockfile outside them is one whose dependencies never
move, and GitHub says nothing about it.

It also holds the rule that keeps a bump whole: the `github-actions` entry groups the
actions the workflows pin, so one pull request moves them together, and a second group
covers security updates because `groups` defaults to version updates. A group that is
deleted, renamed, narrowed or mistyped splits the next bump in two, which
`Tools/check-runtimes.py` then fails for CodeQL, and Dependabot says nothing about a rule
it cannot read. The actions are read from the workflows rather than listed, so a step
added under any owner is covered without this file changing — and a group that leaves one
out fails here, rather than handing back a pull request for each action.

The repository's own tools are stdlib-only; this one needs PyYAML, because writing a
YAML parser to validate a YAML file would be a worse failure mode than installing the
parser. CI installs it before running this. Every rule below is pinned both ways by
`Tools/test_check_dependabot.py`, which runs the checks against mappings rather than
files, so it needs no PyYAML itself.
"""

import fnmatch
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / ".github" / "dependabot.yml"
WORKFLOWS = ROOT / ".github" / "workflows"

# The keys this check knows about. Anything else is a warning rather than a failure:
# GitHub keeps adding keys, and a stale list here should not fail a sound config.
TOP_LEVEL = {
    "version",
    "updates",
    "registries",
    "enable-beta-ecosystems",
    "multi-ecosystem-groups",
}
ENTRY = {
    "package-ecosystem",
    "directory",
    "directories",
    "schedule",
    "allow",
    "assignees",
    "cooldown",
    "commit-message",
    "groups",
    "ignore",
    "insecure-external-code-execution",
    "labels",
    "milestone",
    "multi-ecosystem-group",
    "open-pull-requests-limit",
    "pull-request-branch-name",
    "rebase-strategy",
    "registries",
    "reviewers",
    "target-branch",
    "vendor",
    "versioning-strategy",
}
SCHEDULE = {"interval", "day", "time", "timezone", "cronjob"}
INTERVALS = {"daily", "weekly", "monthly", "quarterly", "semiannually", "yearly", "cron"}
# The keys a group holds. `patterns` is the only one required: without it Dependabot has
# nothing to match, and a misspelling of it is a group that silently does not exist.
GROUP = {
    "applies-to",
    "dependency-type",
    "exclude-patterns",
    "group-by",
    "patterns",
    "update-types",
}
APPLIES_TO = {"version-updates", "security-updates"}
# A group's `update-types` is a filter. A value Dependabot does not know is a filter it
# drops, which lets every bump back into the pull request the group was added for. A
# security group takes no filter at all: a fix of another size would arrive on its own.
UPDATE_TYPES = {"major", "minor", "patch"}
# What a group that leaves a pin out costs, named for the reader: a CodeQL pair on two
# commits is a run that fails, and any other action arrives alone. Every action is held to
# the same coverage rule, so an owner nobody has grouped yet cannot split either.
CODEQL_PREFIX = "github/codeql-action/"
ONE_BY_ONE = "arrive as one pull request for each action"
# A `uses:` value that names a repository. A local action (`./dir`) is not one Dependabot
# can update, so it is not one a group has to cover. An owner starts with a letter or a
# digit, which is what tells a repository apart from a path.
ACTION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")
# An npm lockfile is the dependency list Dependabot updates, and it reads only the ones in
# the directories an npm entry names. A lockfile outside them never gets an update, and
# nothing would say so.
LOCKFILE = "package-lock.json"

problems = []


def fail(message):
    problems.append(message)


def unrecognized(label, keys, known):
    unknown = sorted(set(keys) - known)
    if unknown:
        print(
            f"warning: {label}: unrecognized key(s) {', '.join(unknown)}; "
            "add them to this check if they are real Dependabot keys",
            file=sys.stderr,
        )


def check_entry(index, entry):
    label = f"updates[{index}]"
    if not isinstance(entry, dict):
        return fail(f"{label}: must be a mapping, got {type(entry).__name__}")
    unrecognized(label, entry, ENTRY)

    ecosystem = entry.get("package-ecosystem")
    if not isinstance(ecosystem, str) or not ecosystem.strip():
        fail(f"{label}: package-ecosystem must be a name such as 'github-actions'")

    paths = [key for key in ("directory", "directories") if key in entry]
    if len(paths) != 1:
        fail(f"{label}: set exactly one of directory or directories")
    elif paths[0] == "directory" and not isinstance(entry["directory"], str):
        fail(f"{label}: directory must be a string")
    elif paths[0] == "directories" and not (
        isinstance(entry["directories"], list)
        and entry["directories"]
        and all(isinstance(item, str) for item in entry["directories"])
    ):
        fail(f"{label}: directories must be a non-empty list of strings")

    schedule = entry.get("schedule")
    if not isinstance(schedule, dict):
        return fail(f"{label}: needs a schedule mapping with an interval")
    unrecognized(f"{label}.schedule", schedule, SCHEDULE)
    interval = schedule.get("interval")
    if interval not in INTERVALS:
        fail(
            f"{label}.schedule: interval must be one of {', '.join(sorted(INTERVALS))}, "
            f"got {interval!r}"
        )
    if interval == "cron" and not isinstance(schedule.get("cronjob"), str):
        fail(f"{label}.schedule: interval cron needs a cronjob string")

    if "groups" in entry:
        check_groups(index, entry["groups"])


def group_fault(where, rules):
    """The message a group deserves when Dependabot could not match with it, else None.

    `patterns` is the key that decides what a group takes, and a misspelling of it leaves
    a group that matches nothing while GitHub reports nothing. `applies-to` says which
    update type the group moves, version updates by default, and `update-types` narrows
    that to some bump sizes — a value it cannot read is a filter Dependabot drops. A
    security group carries no such filter: the second group exists because a security
    update would otherwise arrive alone, and narrowing it brings that split back for
    every fix outside the sizes named.
    """
    patterns = rules.get("patterns")
    if not (
        isinstance(patterns, list)
        and patterns
        and all(isinstance(item, str) and item.strip() for item in patterns)
    ):
        return (
            f"{where}: patterns must be a non-empty list of dependency names or wildcard "
            "patterns; a group without one matches nothing, so the update it was added "
            "for arrives in two pull requests again"
        )
    excluded = rules.get("exclude-patterns")
    if excluded is not None and not (
        isinstance(excluded, list) and all(isinstance(item, str) for item in excluded)
    ):
        return f"{where}: exclude-patterns must be a list of strings"
    applies = rules.get("applies-to", "version-updates")
    if applies not in APPLIES_TO:
        return (
            f"{where}: applies-to must be one of {', '.join(sorted(APPLIES_TO))}, "
            f"got {applies!r}"
        )
    kinds = rules.get("update-types")
    if kinds is not None and not (
        isinstance(kinds, list)
        and kinds
        and all(kind in UPDATE_TYPES for kind in kinds)
    ):
        return (
            f"{where}: update-types must be a non-empty list of "
            f"{', '.join(sorted(UPDATE_TYPES))}, got {kinds!r}"
        )
    if applies == "security-updates" and kinds is not None:
        return (
            f"{where}: update-types must not be set on a security group, got {kinds!r}; "
            "a fix of another size would arrive in a pull request of its own and split "
            "the actions this group exists to keep together"
        )
    return None


def check_groups(index, groups):
    """Every group must be one Dependabot can read, since GitHub reports nothing."""
    label = f"updates[{index}].groups"
    if not isinstance(groups, dict) or not groups:
        return fail(f"{label}: must be a non-empty mapping of group name to rules")
    for name, rules in groups.items():
        where = f"{label}.{name}"
        if not isinstance(name, str) or not name.strip():
            fail(f"{label}: every group needs a name")
        elif not isinstance(rules, dict):
            fail(f"{where}: must be a mapping with patterns")
        else:
            unrecognized(where, rules, GROUP)
            message = group_fault(where, rules)
            if message:
                fail(message)


def grouped_actions(root=None):
    """Every action the workflows pin, sorted, so the group rule can hold each one.

    Read from the files rather than listed: Dependabot gives each subpath its own
    dependency name, so a step added later would arrive in a pull request of its own
    unless a group already matches it, whoever the owner is. A step writes `uses:` either
    on its `- ` line or on the next one, so both are read, and a commented example is not
    a step. A local action is skipped, because Dependabot does not update one.
    """
    directory = Path(ROOT if root is None else root) / ".github" / "workflows"
    found = set()
    for path in sorted(directory.glob("*.y*ml")):
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            step = re.match(r"\s*(?:-\s*)?uses:\s*(\S+)", line)
            if step is None:
                continue
            action = step.group(1).split("@", 1)[0]
            if ACTION.match(action):
                found.add(action)
    return sorted(found)


def lockfile_directories(root=None):
    """The directories under `root` that hold an npm lockfile, as Dependabot paths.

    Read from the tree rather than listed, because a workspace added later would otherwise
    never get an update and nothing would say so. `node_modules` is skipped: an installed
    package ships a lockfile of its own, which this repository does not own.
    """
    directory = Path(ROOT if root is None else root)
    found = set()
    for path in directory.glob(f"**/{LOCKFILE}"):
        if not path.is_file() or "node_modules" in path.parts:
            continue
        relative = path.parent.relative_to(directory).as_posix()
        found.add("/" if relative == "." else "/" + relative)
    return sorted(found)


def covered(pattern, directory):
    """Whether one `directories` pattern names a lockfile directory.

    `directories` takes `*` for one path segment and `**` for the rest. A plain string
    compare would read `/packages/*` as not naming `/packages/web` and so fail a config
    GitHub accepts. Comparing the parts also makes `/server/` and `/server` the same.
    """
    pattern = pattern.strip("/").split("/")
    directory = directory.strip("/").split("/")
    for index, part in enumerate(pattern):
        if part == "**":
            return len(directory) >= index
        if index == len(directory):
            return False
        if part not in ("*", directory[index]):
            return False
    return len(pattern) == len(directory)


def check_lockfile_coverage(config, lockfiles):
    """Every npm lockfile must sit in a directory an npm entry names.

    Dependabot reads the lockfile of each directory it is given, so a lockfile outside
    every `directories` pattern is one whose dependencies never move. GitHub says nothing
    about a directory no entry names, which is why this is a failure rather than a note.
    """
    patterns = [
        path
        for entry in config.get("updates") or []
        if isinstance(entry, dict) and entry.get("package-ecosystem") == "npm"
        for path in entry.get("directories") or [entry.get("directory")]
        if isinstance(path, str)
    ]
    for directory in lockfiles:
        if not any(covered(pattern, directory) for pattern in patterns):
            fail(
                f"{directory} holds a {LOCKFILE}, but no npm entry names it, so its "
                "dependencies would never be updated; add it to the entry's directories"
            )


def grouped(rules, action):
    """Whether one readable group takes `action`: matched by its patterns, not excluded.

    Dependabot honours `exclude-patterns`, so a group as wide as the whole action that
    excludes one subpath leaves that pin to its own pull request, which splits the pair
    as surely as a narrower pattern would.
    """
    excluded = rules.get("exclude-patterns") or []
    if any(fnmatch.fnmatchcase(action, pattern.strip()) for pattern in excluded):
        return False
    patterns = rules.get("patterns") or []
    return any(fnmatch.fnmatchcase(action, pattern.strip()) for pattern in patterns)


def harm_for(actions):
    """What the pin(s) a group left out would cost, in the words of the failing check."""
    if all(action.startswith(CODEQL_PREFIX) for action in actions):
        return "split the pair `Tools/check-runtimes.py` refuses"
    return ONE_BY_ONE


def check_action_groups(config, actions):
    """The `github-actions` entry must group every action the workflows pin, both ways.

    One group keeps the pins in one pull request; `groups` defaults to version updates, so
    a security update without a group of its own arrives alone. Coverage is the test,
    rather than a group's name or an owner the check knows in advance, so renaming a group
    keeps the rule green and deleting, narrowing or excluding a pin fails it. An owner
    nobody has grouped is held to the same rule: a new action cannot bring back one pull
    request for each action.
    """
    if not actions:
        return
    groups = None
    for entry in config.get("updates") or []:
        if (
            isinstance(entry, dict)
            and entry.get("package-ecosystem") == "github-actions"
            and entry.get("directory") == "/"
        ):
            if "groups" not in entry:
                groups = {}
            elif not isinstance(entry["groups"], dict) or not entry["groups"]:
                return  # the groups rule above names what is wrong with this one
            else:
                groups = entry["groups"]
            break
    if groups is None:
        return  # no github-actions entry at all is the failure of the rule above

    # A group the shape rule already refused is not one this rule may rely on, and the
    # fault it named is the one to fix: a mistyped `applies-to` is reported once, with the
    # value, rather than a second time as a group that does not cover the pair.
    if any(
        isinstance(rules, dict) and group_fault(name, rules)
        for name, rules in groups.items()
    ):
        return

    for applies in ("version-updates", "security-updates"):
        uncovered = [
            action
            for action in actions
            if not any(
                isinstance(rules, dict)
                and rules.get("applies-to", "version-updates") == applies
                and grouped(rules, action)
                for rules in groups.values()
            )
        ]
        if not uncovered:
            continue
        listed = ", ".join(uncovered)
        harm = harm_for(uncovered)
        if applies == "security-updates":
            fail(
                f"no group applies to security updates and covers {listed}; "
                "`groups` defaults to version updates, so a security update would "
                f"{harm}; add a group with `applies-to: security-updates` and the "
                "same patterns"
            )
        else:
            fail(
                f"no group covers {listed}, so a Dependabot update would {harm}; "
                "add a group whose patterns match them"
            )


def pinned_workflows():
    """Names of the workflow files that use an action, so a pin updater must cover them.

    Both spellings GitHub accepts are read (`.yml` and `.yaml`), because a workflow
    renamed to the other one would otherwise go uncovered with nothing to show it.
    """
    return sorted(
        path.name
        for path in WORKFLOWS.glob("*.y*ml")
        if any(
            line.strip().startswith("uses: ")
            for line in path.read_text(encoding="utf-8").splitlines()
        )
    )


def check_config(config, pinned, actions=(), lockfiles=()):
    """Assert the top-level keys, every entry, the group coverage of `actions`, and that
    every lockfile in `lockfiles` is a directory an npm entry names.

    Returns the `updates` list so the caller can report what it found.
    """
    if config.get("version") != 2:
        fail(f"version must be 2, got {config.get('version')!r}")

    updates = config.get("updates")
    if not isinstance(updates, list) or not updates:
        fail("updates must be a non-empty list")
        updates = []
    for index, entry in enumerate(updates):
        check_entry(index, entry)

    # The workflows pin every action to a commit SHA, so the file has to keep the
    # github-actions entry that moves those pins; otherwise they never get updated.
    covered = any(
        isinstance(entry, dict)
        and entry.get("package-ecosystem") == "github-actions"
        and entry.get("directory") == "/"
        for entry in updates
    )
    if pinned and not covered:
        fail(
            "the workflows use actions in "
            + ", ".join(pinned)
            + ", but no github-actions entry with directory '/' exists, "
            "so those actions would never be updated"
        )
    check_action_groups(config, actions)
    check_lockfile_coverage(config, lockfiles)
    return updates


def main():
    try:
        import yaml
    except ModuleNotFoundError:
        return (
            "check-dependabot.py needs PyYAML: python3 -m pip install pyyaml==6.0.3 "
            "(CI installs it before running this check)"
        )

    if not CONFIG.is_file():
        return f"{CONFIG.relative_to(ROOT)} is missing; Dependabot is not configured at all"
    try:
        config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" (line {mark.line + 1}, column {mark.column + 1})" if mark else ""
        return f"{CONFIG.relative_to(ROOT)} is not valid YAML{where}: {error}"
    if not isinstance(config, dict):
        return f"{CONFIG.relative_to(ROOT)} must be a mapping at the top level"
    unrecognized(CONFIG.relative_to(ROOT), config, TOP_LEVEL)

    updates = check_config(
        config, pinned_workflows(), grouped_actions(), lockfile_directories()
    )

    if problems:
        for message in problems:
            print(f"FAIL: {message}", file=sys.stderr)
        return f"{len(problems)} problem(s) in {CONFIG.relative_to(ROOT)}"

    summary = ", ".join(
        f"{entry['package-ecosystem']} in {entry.get('directory', entry.get('directories'))}"
        for entry in updates
        if isinstance(entry, dict)
    )
    grouped = ", ".join(
        f"{name} ({rules.get('applies-to', 'version-updates')})"
        for entry in updates
        if isinstance(entry, dict) and isinstance(entry.get("groups"), dict)
        for name, rules in entry["groups"].items()
        if isinstance(rules, dict)
    )
    groups = f"; groups: {grouped}" if grouped else ""
    print(f"{CONFIG.relative_to(ROOT)}: {len(updates)} update entry(ies): {summary}{groups}")
    return 0


if __name__ == "__main__":
    result = main()
    if isinstance(result, str):
        print(result, file=sys.stderr)
        sys.exit(1)
    sys.exit(result)
