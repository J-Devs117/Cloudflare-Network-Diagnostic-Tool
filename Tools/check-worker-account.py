#!/usr/bin/env python3
"""Fail when the account id in the dispatch Worker's config and the ids its README names
part company, or when the config pins no account at all.

`wrangler.toml` now carries `account_id`, so a deploy or a `wrangler secret put` lands on
that account whatever account `wrangler login` picked. The README names the same id in four
places: the dashboard step, its "check the id there" sentence, the entry link, and the
paragraph about the wrangler commands. Two copies of a 32-character hex string part in
silence: a deploy still works, a reader still follows the dashboard steps, and the one
place that would say they disagree says nothing — the link opens the wrong account's page,
or the reader types an id the file does not pin. This check is that place.

The config is read as text rather than through a TOML parser, because `ci.yml` runs this
suite on CPython 3.8 as well, where `tomllib` does not exist. Only the root-level
`account_id` is read: a table header scopes every key after it, indented or not, and
`wrangler` ignores an `account_id` under a table.

Every 32-character hex run in the README is compared, quoted or linked or not, because the
link the dashboard steps open holds the id too and a stale link is the same drift. The
README must name the id at least once for the same reason from the other side: a paragraph
rewritten without it leaves a reader no id to check against the file.

    python3 Tools/check-worker-account.py

Stdlib only, and nothing here reads anything but those two files.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INFRA = "infra/main-health-dispatch"
CONFIG = ROOT / INFRA / "wrangler.toml"
README = ROOT / INFRA / "README.md"
CONFIG_NAME = INFRA + "/wrangler.toml"
README_NAME = INFRA + "/README.md"
# A root assignment on one line, quoted either way, with leading whitespace allowed.
# Only lines before the first table header are tested against it.
ACCOUNT_KEY = re.compile(r"""^\s*account_id\s*=\s*["'](?P<value>[^"'\n]*)["']""")
# An account id: a 32-character run of lowercase hex, not part of a longer run.
IDENTIFIER = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{32}(?![0-9a-fA-F])")


def account_id(config_text):
    """The value the config's root assigns to `account_id`; None when none.

    TOML scopes keys by table header, not by indentation: after a `[table]` header every
    line belongs to a table, so an `account_id` there pins nothing.
    """
    for line in config_text.splitlines():
        if line.lstrip().startswith("["):
            return None
        found = ACCOUNT_KEY.match(line)
        if found:
            return found.group("value")
    return None


def named(text):
    """Every account id the text names, as `(line number, id)`, in the order read."""
    return [
        (text.count("\n", 0, found.start()) + 1, found.group(0))
        for found in IDENTIFIER.finditer(text)
    ]


def check(config_text, readme_text):
    """Every finding for one config and one README, one line each, ready to print."""
    findings = []
    pinned = account_id(config_text)
    if pinned is None:
        # With no pin there is nothing a README id could agree with, so every mention
        # would be reported as a second finding about the one fault.
        findings.append(
            f"{CONFIG_NAME} pins no account_id: a deploy or a secret write follows "
            "whichever account `wrangler login` picked"
        )
        return findings
    elif not IDENTIFIER.fullmatch(pinned):
        # A value that is not an id has no spelling a README id could match, so comparing
        # it would report every mention in the README as a second finding about one fault.
        findings.append(
            f"{CONFIG_NAME} sets account_id to {pinned!r}, which is not a 32-character "
            "account id"
        )
        return findings
    ids = named(readme_text)
    if not ids:
        findings.append(
            f"{README_NAME} names no account id: the dashboard step leaves a reader "
            "no id to check the file against"
        )
    for line, found in ids:
        if found != pinned:
            findings.append(
                f"{README_NAME}:{line} names the account id {found}, but "
                f"{CONFIG_NAME} pins {pinned}"
            )
    return findings


def main(config=CONFIG, readme=README):
    """Print every finding; 1 if there is one, 0 when the two agree."""
    findings = check(
        config.read_text(encoding="utf-8"), readme.read_text(encoding="utf-8")
    )
    for finding in findings:
        print(finding)
    if findings:
        print(
            f"{len(findings)} finding(s): pin one account id in {CONFIG_NAME} and use "
            f"that id everywhere {README_NAME} names it"
        )
        return 1
    print(
        f"ok {README_NAME}: every account id matches the one {CONFIG_NAME} pins"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
