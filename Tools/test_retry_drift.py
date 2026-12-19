#!/usr/bin/env python3
"""Self-test for the copies of the retry helpers, compared with each other.

`Tools/check-pins.py`, `Tools/check-ruleset.py` and `Tools/check-workflow-keys.py` each
carry their own `with_retries` and `retrieve`, because a file in `Tools/` is run on its
own — by the suite runner, by a workflow — and importing a shared module would make one
tool's landing depend on another's. The cost is that a fix reaches one copy and not the
others and nothing notices: each self-test exercises only its own audit, so a retry
corrected in one, or a status added to `RETRY_STATUSES` in one, stays green everywhere
and comes back as the same flake in the tools that were not edited.

This compares them instead, read as source rather than imported. The retry bounds —
`ATTEMPTS`, `RETRY_DELAY`, `RETRY_STATUSES` — must hold the same value in all of them, and
`with_retries` must be the same function down to its statements, defaults included.
`retrieve` must be the same body, including the refusal of a redirect away from HTTPS,
since the copies differ in one way that is not drift:
`check-pins.py` returns the response headers beside the body, because its 403
classification reads `x-ratelimit-remaining` and `retry-after` from them, while the ruleset
and key-audit copies default the timeout to their own `TIMEOUT` and the pins copy requires
one. Type annotations and docstrings are not compared either, so the typed copy is held to
the same code as the untyped ones. What is left is the retry itself.

The comparison is handed strings, so the self-test also proves it catches drift: a copy
with a changed attempt count, a retry status dropped from the set, a pause that no longer
doubles, a `retrieve` that stops opening with its timeout, one that allows an HTTPS
downgrade, a helper that went missing, an unparseable copy, and a copy returning its
headers first are each shown to fail with the file named. Two more hold the comparison
open: annotations and docstrings of their own are not drift, and a copy of either helper
in `Tools/` that is not one of the three listed below fails the list rather than being
compared with nothing.

    python3 Tools/test_retry_drift.py

Stdlib only, and nothing here reaches the network.
"""

import ast
import copy
import pathlib
import re
import unittest

HERE = pathlib.Path(__file__).resolve().parent
COPIES = ("check-pins.py", "check-ruleset.py", "check-workflow-keys.py")
FUNCTIONS = ("with_retries", "retrieve")
CONSTANTS = ("ATTEMPTS", "RETRY_DELAY", "RETRY_STATUSES")
CONSTRAINT = (
    "The retry helpers are copies in three standalone tools, so one fix has to land in "
    "all of them"
)
SOURCES = {name: (HERE / name).read_text(encoding="utf-8") for name in COPIES}


def defining_copies(directory=HERE):
    """Every Python file in `Tools/` that holds a copy of either helper.

    A module-level `def` is what a copy is, so the search is anchored to the start of a
    line: a name quoted in a docstring or a test proves nothing on its own.
    """
    found = set()
    for path in sorted(directory.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        if any(re.search(rf"^def {name}\(", text, re.M) for name in FUNCTIONS):
            found.add(path.name)
    return found


def function(parsed, name):
    """The module-level `def name` in one parsed copy."""
    for node in parsed.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise LookupError(f"it has no module-level def {name}")


def constant(parsed, name):
    """The module-level `name = ...` in one parsed copy."""
    for node in parsed.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return node.value
    raise LookupError(f"it has no module-level {name} = ...")


def text_of(node):
    """Whether `node` is a string literal, a docstring where one is expected."""
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def untyped(node):
    """A copy of a function with its docstring and every type annotation dropped.

    The copies need not be annotated and are compared as code, which says nothing about
    the retry, so the annotations are removed before they are compared. A
    docstring belongs to the tool that holds it — each says what its own caller does with
    the body — so it is not compared either.
    """
    clone = copy.deepcopy(node)
    holders = [child for child in ast.walk(clone) if isinstance(child, ast.FunctionDef)]
    for holder in holders:
        holder.returns = None
        arguments = [holder.args.vararg, holder.args.kwarg]
        arguments += list(holder.args.args) + list(holder.args.kwonlyargs)
        arguments += list(getattr(holder.args, "posonlyargs", []))
        for argument in arguments:
            if argument is not None:
                argument.annotation = None
        if holder.body and isinstance(holder.body[0], ast.Expr) and text_of(holder.body[0].value):
            holder.body = holder.body[1:]
    return clone


def headers_of(node):
    """Whether `node` is `response.headers`."""
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "headers"
        and isinstance(node.value, ast.Name)
        and node.value.id == "response"
    )


def body_read(node):
    """`retrieve`'s body with the one intended difference reduced to a common shape.

    `check-pins.py` returns the headers beside the body and the other two return the body
    alone, so that pair is reduced to its first element. A pair that is not
    `(body, response.headers)` is left as written and shows up as drift.
    """
    clone = copy.deepcopy(node)
    for child in ast.walk(clone):
        if not isinstance(child, ast.Return) or not isinstance(child.value, ast.Tuple):
            continue
        elements = child.value.elts
        if len(elements) == 2 and headers_of(elements[1]):
            child.value = elements[0]
    return clone


def pieces(parsed, name):
    """The part of one copy that has to match its siblings, statement by statement.

    `with_retries` is compared whole, signature included, since its defaults are two of
    the retry bounds. `retrieve` is compared by body only, because its signature is where
    the copies deliberately differ: the pins copy requires its timeout, and the others
    default it.
    """
    helper = function(parsed, name)
    if name == "with_retries":
        return [untyped(helper)]
    return list(untyped(body_read(helper)).body)


def bound(parsed, subject):
    """A retry bound as text, with a set's members in sorted order.

    `RETRY_STATUSES = frozenset({400, 408, …})` is written with no meaning in its order,
    so reordering it is not drift and its members are sorted before they are compared.
    """
    value = constant(parsed, subject)
    if (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Name)
        and value.func.id == "frozenset"
        and len(value.args) == 1
        and isinstance(value.args[0], ast.Set)
    ):
        members = sorted(ast.dump(element) for element in value.args[0].elts)
        return "frozenset({" + ", ".join(members) + "})"
    return ast.dump(value)


def shown(source, piece):
    """One statement as a line, cut short so the message stays readable."""
    text = " ".join((ast.get_source_segment(source, piece) or "").split())
    return text if len(text) <= 160 else text[:157] + "..."


def compared(parsed, sources, reference, name, helper):
    """Where `name`'s copy of one helper stops matching `reference`'s."""
    try:
        wanted = pieces(parsed[reference], helper)
    except LookupError as error:
        return [f"{reference}: {error}, so nothing there was compared"]
    try:
        found = pieces(parsed[name], helper)
    except LookupError as error:
        return [f"{name}: {error}, so {reference}'s {helper} was held to nothing"]
    if [ast.dump(piece) for piece in found] == [ast.dump(piece) for piece in wanted]:
        return []
    if len(found) != len(wanted):
        return [
            f"{name}'s {helper} has {len(found)} statement(s) where {reference}'s has "
            f"{len(wanted)}. {CONSTRAINT}."
        ]
    index = next(
        position
        for position, (left, right) in enumerate(zip(wanted, found))
        if ast.dump(left) != ast.dump(right)
    )
    return [
        f"{name}'s {helper} differs from {reference}'s at statement {index + 1}: "
        f"{name} has {shown(sources[name], found[index])} where {reference} has "
        f"{shown(sources[reference], wanted[index])}. {CONSTRAINT}."
    ]


def bounded(parsed, reference, name, subject):
    """Where one copy's retry bound stops matching the reference's."""
    try:
        wanted = bound(parsed[reference], subject)
    except LookupError as error:
        return [f"{reference}: {error}, so the retry bounds were not compared"]
    try:
        found = bound(parsed[name], subject)
    except LookupError as error:
        return [f"{name}: {error}, so {reference}'s {subject} was held to nothing"]
    if found == wanted:
        return []
    return [f"{name}'s {subject} is {found}, but {reference}'s is {wanted}. {CONSTRAINT}."]


def drift(sources):
    """Every way these copies of the retry helpers have come apart, as messages.

    `sources` maps a file name to the text it holds, so the comparison runs on this tree
    and the self-test can hand it an edited copy. The first name in sorted order is the
    one the others are compared with, so a message names the copy that moved.
    """
    if len(sources) < 2:
        return [
            f"only {', '.join(sorted(sources))} was compared, so nothing held it to "
            "anything: the comparison needs at least two copies"
        ]
    parsed = {}
    messages = []
    for name in sorted(sources):
        try:
            parsed[name] = ast.parse(sources[name])
        except SyntaxError as error:
            messages.append(f"{name} does not parse, so none of it was compared: {error}")
    if len(parsed) < 2:
        return messages
    reference = sorted(parsed)[0]
    for name in sorted(parsed)[1:]:
        for helper in FUNCTIONS:
            messages.extend(compared(parsed, sources, reference, name, helper))
        for subject in CONSTANTS:
            messages.extend(bounded(parsed, reference, name, subject))
    return messages


def edited(name, before, after, sources=None):
    """`SOURCES` with one substring of one copy replaced, ready for `drift`."""
    sources = dict(SOURCES if sources is None else sources)
    text = sources[name]
    if before not in text:
        raise AssertionError(f"{name} no longer holds {before!r}, so this proves nothing")
    sources[name] = text.replace(before, after, 1)
    return sources


class ThisTree(unittest.TestCase):
    """The copies as they stand in `Tools/`, held to each other."""

    def test_the_copies_of_the_retry_helpers_have_not_come_apart(self):
        found = drift(SOURCES)
        self.assertEqual([], found, "\n".join(found))

    def test_the_files_compared_are_the_files_that_define_a_copy(self):
        # A third copy, or a renamed one, would otherwise be compared with nothing.
        self.assertEqual(list(COPIES), sorted(defining_copies()))

    def test_the_comparison_reaches_the_retry_itself(self):
        # A normalisation that emptied both sides would pass every test above.
        parsed = ast.parse(SOURCES["check-ruleset.py"])
        retry = ast.dump(pieces(parsed, "with_retries")[0])
        read = " ".join(ast.dump(piece) for piece in pieces(parsed, "retrieve"))
        for wanted in ("RETRY_STATUSES", "Pow", "URLError", "HTTPError"):
            self.assertIn(wanted, retry)
        for wanted in (
            "build_opener",
            "HTTPRedirectHandler",
            "HTTPSOnlyRedirects",
            "LookupError",
            "with_retries",
        ):
            self.assertIn(wanted, read)


class Drift(unittest.TestCase):
    """An edited copy is named, so the comparison is what fails and not something else."""

    def test_a_changed_attempt_count_is_named(self):
        found = drift(edited("check-ruleset.py", "attempts=ATTEMPTS", "attempts=4"))
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py's with_retries differs", found[0])

    def test_a_retry_status_dropped_from_one_copy_is_named(self):
        found = drift(edited("check-ruleset.py", "400, 408, 425", "408, 425"))
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py's RETRY_STATUSES is", found[0])

    def test_a_pause_that_stops_doubling_is_named(self):
        found = drift(edited("check-ruleset.py", "(delay * 2 ** (attempt - 1))", "(delay)"))
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py's with_retries differs", found[0])

    def test_a_retrieve_that_forgets_its_timeout_is_named(self):
        found = drift(
            edited("check-ruleset.py", "timeout=timeout", "timeout=None")
        )
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py's retrieve differs", found[0])

    def test_a_retrieve_that_allows_an_https_downgrade_is_named(self):
        found = drift(
            edited(
                "check-ruleset.py",
                'if source == "https" and target.scheme != "https":',
                "if False:",
            )
        )
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py's retrieve differs", found[0])

    def test_a_helper_that_went_missing_is_named(self):
        found = drift(edited("check-ruleset.py", "def retrieve(", "def fetch_body("))
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py: it has no module-level def retrieve", found[0])

    def test_a_copy_that_does_not_parse_is_named(self):
        found = drift(edited("check-pins.py", "def with_retries(", "def with_retries(("))
        self.assertEqual(1, len(found), found)
        self.assertIn("check-pins.py does not parse", found[0])

    def test_headers_before_the_body_is_not_the_accepted_difference(self):
        found = drift(
            edited(
                "check-ruleset.py",
                "return response.read()",
                "return response.headers, response.read()",
            )
        )
        self.assertEqual(1, len(found), found)
        self.assertIn("check-ruleset.py's retrieve differs", found[0])
        self.assertIn("response.headers, response.read()", found[0])

    def test_annotations_and_a_docstring_of_its_own_are_not_drift(self):
        sources = edited(
            "check-pins.py",
            "def with_retries(action, attempts=ATTEMPTS",
            "def with_retries(action: object, attempts: int = ATTEMPTS",
        )
        sources = edited(
            "check-pins.py",
            "a second attempt could survive.",
            "an attempt that a second one could survive.",
            sources,
        )
        self.assertEqual([], drift(sources))

    def test_one_copy_alone_is_not_compared(self):
        found = drift({"check-pins.py": SOURCES["check-pins.py"]})
        self.assertEqual(1, len(found), found)
        self.assertIn("needs at least two copies", found[0])


if __name__ == "__main__":
    unittest.main()
