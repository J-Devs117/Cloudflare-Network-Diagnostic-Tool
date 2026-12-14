#!/usr/bin/env python3
"""Fail when the secret `src/index.js` reads and the name its README gives part company.

A Cloudflare Worker secret is a name and a value. The value is in the dashboard; the name
lives twice: in the code that reads `env.<name>`, and in the README that tells a reader
what to put in the dashboard. Rename one and nothing in the tree says so — the deploy
succeeds, the dashboard save succeeds, and every cron throws a line naming a secret the
README never mentions. The only record of that is Workers Logs, which is the fault behind
issue #399, so this check is the place that would say so before a deploy.

The README gives this name in several places: the token step, the dashboard step, the two
commands, the `secret list` line, and the error line a reader is told to search the logs
for. Every one is held to `env.<name>`, because a reader who sets the name the prose gives
must set the name the code reads. The error line is derived from the code's own `throw`,
not written here: its first clause is the sentence a log row carries, and the README has to
quote that sentence, so a reworded throw fails here rather than leaving a reader searching
for a line nothing prints.

The code is read as text rather than through a parser. No parser of JavaScript is in the
suite's packages, and the three facts this needs — one binding, one thrown message, one
name — are each a single pattern.

    python3 Tools/check-worker-secret.py

Stdlib only, and nothing here reads anything but those two files.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INFRA = "infra/main-health-dispatch"
CODE = ROOT / INFRA / "src" / "index.js"
README = ROOT / INFRA / "README.md"
CODE_NAME = INFRA + "/src/index.js"
README_NAME = INFRA + "/README.md"
# The binding the Worker reads: `env.NAME`, or the same name in brackets. Only the first
# is taken, since one Worker here has one secret to set.
BINDING = re.compile(
    r"""\benv\s*(?:\.\s*(?P<dot>[A-Za-z_$][\w$]*)"""
    r"""|\[\s*["'](?P<bracket>[A-Za-z_$][\w$]*)["']\s*\])"""
)
# The message a `throw new Error` is given, quoted either way or as a template. The
# message is what a cron's log row carries, so it is the sentence the README quotes.
THROWN = re.compile(
    r"""throw\s+new\s+Error\s*\(\s*(?:"([^"]*)"|'([^']*)'|`([^`]*)`)""", re.S
)
# A name shaped like a GitHub credential, which is the shape this secret's name has. A
# name like `CLOUDFLARE_ACCOUNT_ID` is not one, so it is not compared.
CREDENTIAL = re.compile(r"\b[A-Z][A-Z0-9_]*_(?:TOKEN|SECRET|KEY)\b")
# The command that sets a secret, and the name it sets. Held as well as the credential
# shape, so a name in another spelling is still a copy to compare.
SECRET_PUT = re.compile(r"\bwrangler\s+secret\s+put\s+([A-Za-z_][\w]*)")


def binding_name(code_text):
    """The name the code reads from `env`; None when it reads none."""
    found = BINDING.search(code_text)
    if found is None:
        return None
    return found.group("dot") or found.group("bracket")


def error_line(code_text, binding):
    """The thrown message that names the binding; None when no throw names it.

    A dispatch that fails throws a message of its own, and that one names no secret, so
    the first message carrying the binding is the one a missing secret prints.
    """
    for found in THROWN.finditer(code_text):
        message = next(group for group in found.groups() if group is not None)
        if binding in message:
            return message
    return None


def names_on(line):
    """Every name one README line gives a secret, deduped."""
    return set(CREDENTIAL.findall(line)) | set(SECRET_PUT.findall(line))


def check(code_text, readme_text):
    """Every finding for one Worker and its README, one line each, ready to print."""
    binding = binding_name(code_text)
    if binding is None:
        # With no binding there is no name a README copy could agree with, so every copy
        # would be reported as a second finding about the one fault.
        return [
            f"{CODE_NAME} reads no env.<name>: nothing says which secret the Worker "
            "expects, so no copy in the README can be checked against it"
        ]
    message = error_line(code_text, binding)
    if message is None:
        return [
            f"{CODE_NAME} throws no line naming {binding}: a cron that found the secret "
            "unset would log nothing that says which name to add"
        ]
    clause = message.split(":", 1)[0].strip()
    # The words after the name are what a line quoting the error must carry too. A
    # message that does not open with the name has no sound to search for, so only the
    # whole clause is asked for.
    tail = clause[len(binding):].strip() if clause.startswith(binding) else ""
    findings = []
    for index, line in enumerate(readme_text.splitlines(), 1):
        wrong = sorted(name for name in names_on(line) if name != binding)
        if wrong:
            findings.append(
                f"{README_NAME}:{index} names the secret {', '.join(wrong)}, but "
                f"{CODE_NAME} reads {binding}"
            )
        elif tail and tail in line and clause not in line:
            findings.append(
                f"{README_NAME}:{index} quotes {tail!r} but not {clause!r}, the line "
                f"{CODE_NAME} throws"
            )
    # A line quoting part of the sentence is already a finding above, so the missing
    # whole quote is reported only when no line carries even the words after the name.
    marker = tail or clause
    if not any(marker in line for line in readme_text.splitlines()):
        findings.insert(
            0,
            f"{README_NAME} quotes no {clause!r} line: that line is what a reader "
            "searches the logs for when every cron fails",
        )
    return findings


def main(code=CODE, readme=README):
    """Print every finding; 1 if there is one, 0 when the two agree."""
    code_text = code.read_text(encoding="utf-8")
    findings = check(code_text, readme.read_text(encoding="utf-8"))
    for finding in findings:
        print(finding)
    if findings:
        print(
            f"{len(findings)} finding(s): the secret {CODE_NAME} reads must be the "
            f"name every copy in {README_NAME} gives it"
        )
        return 1
    print(
        f"ok {README_NAME}: every copy names {binding_name(code_text)}, the secret "
        f"{CODE_NAME} reads"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
