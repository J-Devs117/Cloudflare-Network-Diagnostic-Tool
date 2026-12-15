#!/usr/bin/env python3
"""Write the runbook's two copies and its pin from one read of the doc, then run the guard.

`Tools/check-runbook-copies.py` judges a pin but never writes one: the doc lives in an app
this repository cannot open, so the text it was recorded from is copied in by hand, the
digest is taken from the file that was written, and the date is typed into the state. Each
of those is a place a correct pin becomes a wrong one without a word: a body pasted without
its trailing seal lines is the doc copied beside itself, a digest taken from the doc copy
names a file that is not the record, and a date typed as the day of the copy rather than the
day of the read moves the pin's age.

This takes the three things a reader with the doc open has — the text as the app serves it,
the block outline it serves beside that text, and the revision it shows — and writes
`docs/Workers-Builds.artifact.md` as that text, `docs/Workers-Builds.md` as its body,
`docs/Workers-Builds.outline.txt` as that outline, and `docs/Workers-Builds.state` with the
artifact, the revision, the record's own sha256, the day of the read and the outline's own
sha256. The outline is written with its digest for the same reason the record is: the guard
reads it on every run, and a file nobody pinned is a block list that can be edited alone. The
record is written byte for byte, so it holds the app's own characters; the app's `totalChars`
is not their count, since it counts UTF-16 code units and a character past `U+FFFF` takes two
of them — the `🪵` marker in the 2026-12-10 build log is one, so the app's number there is
one more than the record's characters. The copy is the body with the trailing blank lines
dropped and one final newline, which is the shape the runbook has. The guard is then run on
what was written — the copies, the pin and the committed outline, with the live read and its
revision — so the run `ci.yml` makes on every commit is the one this command just passed; a
pin the guard refuses is put back, and the tree is read before anything is written and
restored on a failure, so a refused command leaves what was there.

The seal and state rules are the guard's own, loaded from it rather than written again: this
tool writes the files that guard judges, and a second reader of a seal line or of the
state's keys would agree with it only until one of the two changed. A read without seal
lines, a seal the outline does not carry, a revision older than the pin, a `recorded` that
is not a day or is after today, and a text that carries carriage returns or no final
newline are refused before anything is written, since each is a reason to re-read the doc
rather than a reason to write: CRLF is not the app's text, and a missing last newline is a
read cut short. So is a `--live` that names one of the three files, because a pin of the
copy proves nothing about the doc.

    python3 Tools/pin-runbook.py --live <doc-as-served.md> --outline <block-outline.txt> \\
        --revision <n>
"""

import argparse
import hashlib
import importlib.util
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = "docs/Workers-Builds.md"
RECORD = "docs/Workers-Builds.artifact.md"
STATE = "docs/Workers-Builds.state"
OUTLINE = "docs/Workers-Builds.outline.txt"
COPIES = (DOC, RECORD, STATE, OUTLINE)


def rules():
    """The guard beside this tool, loaded for its seal, state and outline rules.

    Imported by path because its name has dashes and it is not a module anything imports;
    loading it runs no check, since its `main` is under its own `__main__` guard.
    """
    path = Path(__file__).resolve().parent / "check-runbook-copies.py"
    spec = importlib.util.spec_from_file_location("check_runbook_copies", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_of(body):
    """The doc copy: the body's lines with one final newline, its blank tail already gone.

    The guard pairs the two texts once the seals and the trailing blank lines are set
    aside, so this shape is what the runbook already has, and a copy written any other way
    would either lose its last line or carry the app's blank line above the seals.
    """
    return "\n".join(body) + "\n"


def state_text(artifact, revision, digest, recorded, outline):
    """The state's lines, in the order the guard reads them; the outline's last."""
    return (
        f"artifact {artifact}\n"
        f"revision {revision}\n"
        f"record {digest}\n"
        f"recorded {recorded}\n"
        f"outline {outline}\n"
    )


def restore(root, olds):
    """Put back what was there before a write, so a refused pin leaves the tree as it was."""
    for name, data in olds.items():
        path = root / name
        try:
            if data is None:
                if path.exists():
                    path.unlink()
            else:
                path.write_bytes(data)
        except OSError as error:
            print(
                f"WARN: cannot put {name} back: {error.strerror or error}",
                file=sys.stderr,
            )


def previous_state(path):
    """The state's text, or None where there is none; the problems where unreadable."""
    if not path.exists():
        return None, []
    try:
        return path.read_text(encoding="utf-8"), []
    except OSError as error:
        return None, [f"cannot read {STATE}: {error.strerror or error}"]
    except UnicodeDecodeError as error:
        return None, [f"{STATE} is not UTF-8 text: {error}"]


def pin(root=ROOT, served=None, outline=None, revision=None, artifact=None, recorded=None):
    """Write both copies and the state from one read of the doc; 0, or the problems.

    `served` is the doc's text as the app serves it, seals and all; `outline` is the block
    list the app serves beside it, against which every seal is held before anything is
    written; `revision` is the number the app shows. `artifact` names the doc where the
    state pins none, and `recorded` the day of the read, today where none is given. The
    guard is run on what was written, and a failure in it puts the three files back.
    """
    check = rules()
    if served is None or outline is None or revision is None:
        return ["pass --live, --outline and --revision together: they are one read of the doc"]
    revision = str(revision)
    if not revision.isdigit():
        return [f"--revision {revision!r} is not a number"]
    # Read the bytes, not the text: `read_text` turns CRLF into LF as it decodes, and a
    # read that arrived with CRLF has to be refused by what it really holds, not by what a
    # reading that normalised it would say.
    try:
        data = Path(served).read_bytes()
    except OSError as error:
        return [f"cannot read the served text at {served}: {error.strerror or error}"]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        return [f"the served text at {served} is not UTF-8: {error}"]
    if "\r" in text:
        return [
            f"the served text at {served} has carriage returns: the app serves LF, and a "
            "record carrying CRLF is not the doc's own text, so save the read again as "
            "LF and pin that"
        ]
    if not text.endswith("\n"):
        return [
            f"the served text at {served} does not end with a newline: the read was cut "
            "short, so copy it again in one piece"
        ]
    for name in COPIES:
        tree = (root / name).resolve()
        if tree.exists() and Path(served).resolve() == tree:
            return [
                f"{served} is {name} itself: pinning the copy proves nothing about the "
                "doc, so pass the text as the app serves it"
            ]
    body, sealed, problems, _ = check.seals(text.splitlines())
    if not sealed:
        return [
            f"the served text at {served} carries no app seal lines, so nothing says it "
            "is the doc's text: copy it as the app serves it, the trailing "
            '`[//]: # "fb-suggestion: …"` lines included'
        ]
    if problems:
        return problems
    outline_problems, _, _ = check.outline_read(str(outline), text)
    if outline_problems:
        return outline_problems
    # The bytes, for the same reason as the served text: what is written and what is
    # pinned has to be the read itself, not a reading of it that normalised its line ends.
    try:
        listed = Path(outline).read_bytes()
    except OSError as error:
        return [f"cannot read the outline at {outline}: {error.strerror or error}"]
    if b"\r" in listed:
        return [
            f"the outline at {outline} has carriage returns: the app serves LF, so a "
            "state pinned to it would name bytes that are not the read"
        ]
    if not listed.endswith(b"\n"):
        return [
            f"the outline at {outline} does not end with a newline: the read was cut "
            "short, so copy it again in one piece"
        ]
    previous, problems = previous_state(root / STATE)
    if problems:
        return problems
    pinned = check.read_state(previous)[0] if previous is not None else {}
    chosen = artifact if artifact is not None else pinned.get("artifact", "")
    if not check.ARTIFACT.match(chosen):
        return [
            f"{chosen!r} is not an artifact id: {STATE} pins "
            f"{pinned.get('artifact', 'nothing')!r}, so pass --artifact <id>"
        ]
    pinned_revision = pinned.get("revision", "")
    if pinned_revision.isdigit() and int(revision) < int(pinned_revision):
        return [
            f"revision {revision} is older than {STATE}'s {pinned_revision}: a read that "
            "moves the pin back is not a new read, so reload the doc and read it again"
        ]
    now = date.today()
    day = recorded or now.isoformat()
    when = check.recorded_day(day)
    if when is None:
        return [f"--recorded {day!r} is not a date written YYYY-MM-DD"]
    if when > now:
        return [
            f"--recorded {day} is after today ({now.isoformat()}): the guard refuses a "
            "pin dated from the future, since the day it asks for would never come due"
        ]
    digest = hashlib.sha256(data).hexdigest()
    writes = {
        DOC: copy_of(check.trimmed(body)).encode("utf-8"),
        RECORD: data,
        OUTLINE: listed,
        STATE: state_text(
            chosen, revision, digest, day, hashlib.sha256(listed).hexdigest()
        ).encode("utf-8"),
    }
    olds = {}
    for name in COPIES:
        path = root / name
        if path.is_symlink():
            return [f"{name} is a symlink, so writing it would change another file"]
        olds[name] = path.read_bytes() if path.is_file() else None
    unchanged = all(olds[name] == writes[name] for name in writes)
    if unchanged:
        print(
            f"ok {STATE} already pins revision {revision}, artifact {chosen}, "
            f"recorded {day}: nothing to write"
        )
        result = check.main(root=root, live=str(served), revision=revision)
        return [result] if isinstance(result, str) else 0
    try:
        for name in COPIES:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(writes[name])
    except OSError as error:
        restore(root, olds)
        return [f"cannot write {name}: {error.strerror or error}"]
    if (
        pinned_revision.isdigit()
        and int(pinned_revision) == int(revision)
        and olds[RECORD] != writes[RECORD]
    ):
        print(
            f"note the text changed while the revision stayed at {revision}: the app "
            "usually moves it, so check the read is the one you meant to pin",
            file=sys.stderr,
        )
    result = check.main(root=root, live=str(served), revision=revision)
    if isinstance(result, str):
        restore(root, olds)
        return [f"the guard refused the pin and the tree was put back: {result}"]
    print(
        f"ok pinned revision {revision}, artifact {chosen}: {DOC} is "
        f"{len(writes[DOC].decode('utf-8').splitlines())} lines, {RECORD} is "
        f"{len(text):,} chars (the app's totalChars "
        f"{len(text.encode('utf-16-le')) // 2:,}), {len(sealed)} seal(s), "
        f"sha256 {digest[:12]}, recorded {day}"
    )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Write the runbook's copies and pin from one read of the doc."
    )
    parser.add_argument(
        "--live", metavar="FILE", help="the doc's text as the app serves it, seals and all"
    )
    parser.add_argument(
        "--outline",
        metavar="FILE",
        help="the block outline the app serves beside that text, held to every seal",
    )
    parser.add_argument(
        "--revision", metavar="N", help="the revision the app shows for that read"
    )
    parser.add_argument(
        "--artifact",
        metavar="ID",
        help="the doc's artifact id, where the state pins none",
    )
    parser.add_argument(
        "--recorded",
        metavar="YYYY-MM-DD",
        help="the day the doc was read, today where none is given",
    )
    parser.add_argument(
        "--root",
        metavar="DIR",
        default=str(ROOT),
        help="the tree to write, this checkout where none is given",
    )
    arguments = parser.parse_args()
    found = pin(
        root=Path(arguments.root),
        served=arguments.live,
        outline=arguments.outline,
        revision=arguments.revision,
        artifact=arguments.artifact,
        recorded=arguments.recorded,
    )
    if found:
        for problem in found:
            print(f"FAIL: {problem}", file=sys.stderr)
        sys.exit(1)
    sys.exit(0)
