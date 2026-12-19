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
must set the name the code reads. Each name a `wrangler secret put` command passes is held
to the same binding whatever its spelling or suffix, quoted or not, and even when a
backslash continues the command onto the next line. A command that writes another name is
a finding even when that name is not credential-shaped. The error line is derived from
the code's own `throw`, not written here: its first clause is the sentence a log row
carries, and each documented quote of it is checked on its own, so a reworded quote fails
here even when another quote is correct.

Two runbook notes also give the name by hand: `docs/Workers-Builds.md` and its
`.artifact.md` twin. They are dated readings rather than instructions, but a reader takes
the name in them as current. Both notes cover many credentials, so only the paragraphs
that name the Worker itself (its directory name, taken from `CODE`) are read: every
credential-shaped name in one of those paragraphs is held to the same binding, and at
least one of them must name it. A placeholder for another token, like `API_TOKEN` in
Part G, sits in a paragraph that names no Worker there and is left alone.

The code is read as text rather than through a parser. No parser of JavaScript is in the
suite's packages, and the facts this needs — the bindings, the primary thrown message,
the names — are each a single pattern. The first binding is the token whose thrown line
the README quotes; every other binding the code reads must also be named in the README,
and no README line may name a credential the code does not read.

    python3 Tools/check-worker-secret.py

Stdlib only, and nothing here reads anything but the Worker's code, its README and those
two runbook notes.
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
# The Worker's directory name, which is its script name. A runbook paragraph that names
# it is read for copies of its secret; any other paragraph speaks of something else.
WORKER = Path(INFRA).name
# The runbook notes that also give the secret's name by hand, each with the name it is
# reported under. The second is a copy of the first that `check-runbook-copies.py`
# already holds to it; both are read here so neither can carry a stale name.
DOCS = (
    ("docs/Workers-Builds.md", ROOT / "docs" / "Workers-Builds.md"),
    (
        "docs/Workers-Builds.artifact.md",
        ROOT / "docs" / "Workers-Builds.artifact.md",
    ),
)
# The bindings the Worker reads: `env.NAME`. The first is the token whose thrown line the
# README quotes; later bindings are additional secrets the Worker needs, and every
# credential name the README or a runbook paragraph gives must be one of them.
BINDING = re.compile(r"\benv\.([A-Za-z_$][\w$]*)")
# The message a `throw new Error` is given, quoted either way or as a template. The
# message is what a cron's log row carries, so it is the sentence the README quotes.
THROWN = re.compile(
    r"""throw\s+new\s+Error\s*\(\s*(?:"([^"]*)"|'([^']*)'|`([^`]*)`)""", re.S
)
# A name shaped like a GitHub credential, which is the shape this secret's name has. A
# name like `CLOUDFLARE_ACCOUNT_ID` is not one, so it is not compared.
CREDENTIAL = re.compile(r"\b[A-Z][A-Z0-9_]*_(?:TOKEN|SECRET|KEY)\b")
# A name passed to `wrangler secret put`, read whatever its spelling or suffix, quoted
# with either mark or not: a command naming another entry writes a secret the Worker does
# not read.
PUT_NAME = re.compile(
    r"""\bwrangler\s+secret\s+put\s+"""
    r"""(?P<name>"[^"\n]*"|'[^'\n]*'|[^\s`"'<>),;.:]+)"""
)
# An inline code span, which is how the README quotes a log line.
INLINE_CODE = re.compile(r"`([^`\n]+)`")
# A shell command is not an error quote even when it names the secret, and a bare
# property reference like `env.NAME` is not one either; a reworded sentence is.
COMMAND = re.compile(r"^\s*(?:npx\s+)?wrangler\b")
PROPERTY = re.compile(r"env\.[A-Za-z_$][\w$]*")


def binding_names(code_text):
    """Every distinct name the code reads from `env`, in first-seen order."""
    names = []
    for found in BINDING.finditer(code_text):
        name = found.group(1)
        if name not in names:
            names.append(name)
    return names


def binding_name(code_text):
    """The first name the code reads from `env`; None when it reads none."""
    names = binding_names(code_text)
    return names[0] if names else None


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
    return set(CREDENTIAL.findall(line))


def put_names(line):
    """Every name one line passes to `wrangler secret put`, deduped."""
    names = set()
    for found in PUT_NAME.finditer(line):
        name = found.group("name")
        if len(name) >= 2 and name[0] == name[-1] and name[0] in "\"'":
            name = name[1:-1]
        names.add(name)
    return names


def error_quotes(line, binding, tail):
    """Every inline code quote that quotes the thrown error line."""
    quotes = []
    name = re.compile(
        r"(?<![A-Za-z0-9_$])" + re.escape(binding) + r"(?![A-Za-z0-9_$])"
    )
    for found in INLINE_CODE.finditer(line):
        quote = found.group(1).strip()
        names_secret = name.search(quote) is not None
        quotes_error = (
            names_secret
            and quote != binding
            and not COMMAND.match(quote)
            and not PROPERTY.fullmatch(quote)
        )
        if quotes_error or (tail and tail in quote):
            quotes.append(quote)
    return quotes


def logical_lines(lines):
    """Join backslash continuation lines, keeping each command's first line number."""
    joined = []
    parts = []
    start = None
    for index, line in lines:
        if start is None:
            start = index
        if line.endswith("\\"):
            parts.append(line[:-1])
            continue
        parts.append(line)
        joined.append((start, "".join(parts)))
        parts = []
        start = None
    if start is not None:
        joined.append((start, "".join(parts)))
    return joined


def paragraphs(text):
    """Each paragraph as `(line number, line)` pairs, split on blank lines."""
    lines = []
    for index, line in enumerate(text.splitlines(), 1):
        if line.strip():
            lines.append((index, line))
        elif lines:
            yield lines
            lines = []
    if lines:
        yield lines


def stale_quotes(quotes, clause):
    """Quotes that differ from the thrown line, deduped in line order."""
    stale = []
    for quote in quotes:
        if quote == clause or quote.startswith(clause + ":"):
            continue
        if quote not in stale:
            stale.append(quote)
    return stale


def readme_line_findings(index, line, bindings, clause, tail):
    """Findings for one README line, plus whether it quotes the error line."""
    primary = bindings[0]
    observed = names_on(line) | put_names(line)
    wrong = sorted(name for name in observed if name not in bindings)
    quotes = error_quotes(line, primary, tail)
    if wrong:
        return [
            f"{README_NAME}:{index} names the secret {', '.join(wrong)}, but "
            f"{CODE_NAME} reads {primary}"
        ], bool(quotes)
    stale = stale_quotes(quotes, clause)
    if stale:
        # Each documented quote stands on its own: a correct quote elsewhere in the
        # README cannot hide a reworded or partial one.
        return [
            f"{README_NAME}:{index} quotes {quote!r} without {clause!r}, the "
            f"line {CODE_NAME} throws"
            for quote in stale
        ], True
    if not quotes and tail and tail in line and clause not in line:
        return [
            f"{README_NAME}:{index} quotes {tail!r} but not {clause!r}, the line "
            f"{CODE_NAME} throws"
        ], True
    return [], bool(quotes)


def readme_findings(readme_text, bindings, clause, tail):
    """Every finding in the README, in line order."""
    findings = []
    quoted_error = False
    numbered = list(enumerate(readme_text.splitlines(), 1))
    for index, line in logical_lines(numbered):
        line_findings, quotes_error = readme_line_findings(
            index, line, bindings, clause, tail
        )
        findings.extend(line_findings)
        if quotes_error:
            quoted_error = True
    # With no quote at all, the reader has nothing to search the logs for. A stale quote
    # already has its own finding above.
    if not quoted_error and not any(
        (tail or clause) in line for line in readme_text.splitlines()
    ):
        findings.append(
            f"{README_NAME} quotes no {clause!r} line: that line is what a reader "
            "searches the logs for when every cron fails"
        )
    return findings


def doc_line_findings(doc_name, index, line, bindings):
    """Findings for one runbook line, its allowed bindings and its stale name."""
    primary = bindings[0]
    observed = names_on(line) | put_names(line)
    wrong = sorted(name for name in observed if name not in bindings)
    findings = []
    if wrong:
        findings.append(
            f"{doc_name}:{index} names the secret {', '.join(wrong)}, but "
            f"{CODE_NAME} reads {primary}"
        )
    return findings, primary in observed, bool(wrong)


def doc_paragraph_findings(doc_name, lines, bindings):
    """Line findings in one Worker paragraph, and whether it names or drifts."""
    primary = bindings[0]
    findings = []
    named = False
    stale = False
    for index, line in logical_lines(lines):
        line_findings, names_binding, names_stale = doc_line_findings(
            doc_name, index, line, bindings
        )
        findings.extend(line_findings)
        if names_binding:
            named = True
        if names_stale:
            stale = True
    return findings, named, stale


def doc_findings(doc_name, doc_text, bindings):
    """Every finding in one runbook note."""
    primary = bindings[0]
    findings = []
    named = False
    stale = False
    for lines in paragraphs(doc_text):
        if not any(WORKER in line for _, line in lines):
            continue
        paragraph_findings, paragraph_named, paragraph_stale = (
            doc_paragraph_findings(doc_name, lines, bindings)
        )
        findings.extend(paragraph_findings)
        if paragraph_named:
            named = True
        if paragraph_stale:
            stale = True
    # A note whose name was renamed has its finding on that line above; one with no
    # name at all cannot say whether it followed a rename.
    if not named and not stale:
        findings.append(
            f"{doc_name} names no {primary} in a paragraph naming {WORKER}: the "
            f"note must give the name {CODE_NAME} reads"
        )
    return findings


def check(code_text, readme_text, docs=()):
    """Every finding for one Worker, its README and its runbook notes, one line each."""
    bindings = binding_names(code_text)
    if not bindings:
        # With no binding there is no name a README copy could agree with, so every copy
        # would be reported as a second finding about the one fault.
        return [
            f"{CODE_NAME} reads no env.<name>: nothing says which secret the Worker "
            "expects, so no copy in the README can be checked against it"
        ]
    binding = bindings[0]
    message = error_line(code_text, binding)
    if message is None:
        return [
            f"{CODE_NAME} throws no line naming {binding}: a cron that found the secret "
            "unset would log nothing that says which name to add"
        ]
    # The first clause is the sentence a log row carries, and the words after the name
    # within it are what a line quoting that sentence carries too.
    clause = message.split(":", 1)[0].strip()
    tail = clause[len(binding):].strip() if clause.startswith(binding) else ""
    findings = readme_findings(readme_text, bindings, clause, tail)
    for doc_name, doc_text in docs:
        findings.extend(doc_findings(doc_name, doc_text, bindings))
    return findings


def main(code=CODE, readme=README, docs=DOCS):
    """Print every finding; 1 if there is one, 0 when the Worker and its copies agree."""
    code_text = code.read_text(encoding="utf-8")
    findings = check(
        code_text,
        readme.read_text(encoding="utf-8"),
        [(name, path.read_text(encoding="utf-8")) for name, path in docs],
    )
    for finding in findings:
        print(finding)
    if findings:
        print(
            f"{len(findings)} finding(s): the secret {CODE_NAME} reads must be the "
            f"name {README_NAME} and the docs give it"
        )
        return 1
    print(
        f"ok {README_NAME} and {len(docs)} docs: every copy names "
        f"{binding_name(code_text)}, the secret {CODE_NAME} reads"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
