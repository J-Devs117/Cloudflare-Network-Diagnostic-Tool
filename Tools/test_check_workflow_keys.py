#!/usr/bin/env python3
"""Test the workflow-key audit's rules offline, with a schema-shaped fixture.

The live read is exercised by `.github/workflows/key-drift-audit.yml`; this file pins what
that run would mean, so a difference cannot stop being reported (and a reading cannot start
failing) without a `Validate` run saying so:

- the four sets are read from the definitions `actions/runner`'s schema uses, and the
  `-string` names that are not events are left out by name, each with the reason it is one;
- a key the schema lists and the record does not hold fails, naming the key and saying the
  reading was never re-taken — that is the fault the audit exists for, one run before the
  rule is the thing that is wrong;
- a key the record holds and the rule does not accept fails, naming it, because the rule
  would then fail a workflow GitHub runs; a key the rule accepts and this schema does not
  list is a note rather than a failure, since the rule is lenient there rather than
  blocking;
- the record round-trips: what `--record` writes is what the reader reads, and the shipped
  record names the pinned commit and a dated reading;
- every key in the shipped record is one `Tools/check-workflows.py` accepts, which is the
  gate that reaches `Validate` with no network: a schema key the rule lacks is red there,
  not only in the daily audit;
- a schema missing a definition this reads — the filter union, an entry, the strategy —
  exits 1 and leaves the state file alone, so `--record` cannot overwrite the reading with
  a partial one, and so does one whose definitions are complete but read as no event;
- `--record` on a fixture writes the reading and passes, a schema key the rule refuses
  exits 1 and names it, an unreadable schema exits 1, and an unknown argument exits 2;
- the schema read is retried and a refusal is not: every status in `RETRY_STATUSES`
  (HTTP 500, 502, 503 or 504, 408, 425, 429 or the shedding 400) is asked again, and a
  Python 3.8 `socket.timeout` during the read is retried too, a 401, 403 or 404 is
  reported at once, the pause doubles, the attempts are bounded and the last failure
  keeps its code, while a body that does not parse is read once because asking again
  returns the same bytes and an HTTPS-to-HTTP redirect is refused before it is followed.

Stdlib only, and no network: the fixture is a dictionary, and `--schema` reads it from a
temporary file.

    python3 Tools/test_check_workflow_keys.py
"""

import contextlib
import importlib.util
import io
import json
import pathlib
import socket
import tempfile
import unittest
import urllib.error
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_keys = load("check_workflow_keys", "check-workflow-keys.py")
check_workflows = load("check_workflows", "check-workflows.py")


def http_error(code):
    return urllib.error.HTTPError(
        "https://raw.githubusercontent.com/", code, "error", {}, io.BytesIO(b"")
    )


def definitions(
    events=None,
    filters=None,
    inputs=None,
    outputs=None,
    secrets=None,
    strategy=None,
):
    """A schema-shaped mapping, small enough to read, with the definitions this uses."""
    events = ["push-string", "pull-request-string", "schedule-string"] if events is None else events
    filters = ["branches", "paths", "types"] if filters is None else filters
    inputs = ["default", "description", "required", "type"] if inputs is None else inputs
    outputs = ["description", "value"] if outputs is None else outputs
    secrets = ["description", "required"] if secrets is None else secrets
    strategy = ["fail-fast", "matrix", "max-parallel"] if strategy is None else strategy
    return {
        "on-string": {"one-of": list(events)},
        "on-event-config-mapping-relaxed": {
            "mapping": {"properties": {key: "string" for key in filters}}
        },
        "workflow-dispatch-input-mapping-relaxed": {
            "mapping": {"properties": {key: "string" for key in inputs}}
        },
        "workflow-call-input-definition": {
            "mapping": {"properties": {key: "string" for key in inputs}}
        },
        "workflow-call-output-definition": {
            "mapping": {"properties": {key: "string" for key in outputs}}
        },
        "workflow-call-secret-mapping-definition": {
            "mapping": {"properties": {key: "string" for key in secrets}}
        },
        "strategy": {"mapping": {"properties": {key: "string" for key in strategy}}},
    }


def reading(events=None, filters=None, commit=None, recorded="2026-12-12"):
    """A record shaped like the one on disk, with the fixture's own defaults."""
    return {
        "commit": check_keys.SCHEMA_COMMIT if commit is None else commit,
        "recorded": recorded,
        "events": sorted(["pull_request", "push", "schedule"] if events is None else events),
        "filters": sorted(["branches", "paths", "types"] if filters is None else filters),
        "entries": {
            "inputs": ["default", "description", "required", "type"],
            "outputs": ["description", "value"],
            "secrets": ["description", "required"],
        },
        "strategy": ["fail-fast", "matrix", "max-parallel"],
    }


class Extraction(unittest.TestCase):
    def test_the_events_are_the_schema_strings_and_nothing_else(self):
        sets = check_keys.schema_sets(definitions())
        self.assertEqual(sets["events"], ["pull_request", "push", "schedule"])

    def test_a_dashed_event_name_is_spelled_with_an_underscore(self):
        sets = check_keys.schema_sets(definitions(events=["merge-group-string", "push-string"]))
        self.assertEqual(sets["events"], ["merge_group", "push"])

    def test_each_excluded_name_says_what_it_is_instead(self):
        self.assertEqual(
            sorted(check_keys.NON_EVENTS),
            [
                "dynamic-string",
                "input-type-string",
                "non-empty-string",
                "sequence-of-non-empty-string",
                "sequence-of-on-string",
            ],
        )
        for name, reason in check_keys.NON_EVENTS.items():
            self.assertTrue(reason.strip(), f"{name} carries no reason")
            self.assertIn("not an event", reason)

    def test_an_excluded_name_never_reaches_the_events(self):
        sets = check_keys.schema_sets(
            definitions(events=["push-string", "dynamic-string", "sequence-of-on-string"])
        )
        self.assertEqual(sets["events"], ["push"])

    def test_the_filters_are_the_union_mapping(self):
        sets = check_keys.schema_sets(
            definitions(filters=["branches", "paths", "reuse-previous-outcome", "types"])
        )
        self.assertIn("reuse-previous-outcome", sets["filters"])
        self.assertNotIn("workflows", sets["filters"])

    def test_the_entries_are_grouped_by_kind(self):
        sets = check_keys.schema_sets(definitions())
        self.assertEqual(sets["entries"]["inputs"], ["default", "description", "required", "type"])
        self.assertEqual(sets["entries"]["outputs"], ["description", "value"])
        self.assertEqual(sets["entries"]["secrets"], ["description", "required"])

    def test_a_dispatch_only_input_key_reaches_the_inputs(self):
        sets = check_keys.schema_sets(definitions(inputs=["options", "type"]))
        self.assertEqual(sets["entries"]["inputs"], ["options", "type"])

    def test_the_strategy_is_the_three_keys(self):
        sets = check_keys.schema_sets(definitions(strategy=["fail-fast", "matrix"]))
        self.assertEqual(sets["strategy"], ["fail-fast", "matrix"])

    def test_a_definition_whose_names_are_all_excluded_reads_as_empty(self):
        schema = check_keys.schema_sets(definitions(events=["dynamic-string", "push-string"]))
        excluded = check_keys.schema_sets(definitions(events=["dynamic-string"]))
        self.assertEqual(check_keys.empty_sets(schema), [])
        self.assertEqual(check_keys.empty_sets(excluded), ["events"])

    def test_an_empty_group_is_named_in_the_plural_a_fault_prints(self):
        excluded = check_keys.schema_sets(
            definitions(events=["dynamic-string"], filters=[], strategy=[])
        )
        self.assertEqual(
            check_keys.empty_sets(excluded), ["events", "filters", "strategy keys"]
        )

    def test_an_unknown_definition_reads_as_no_key(self):
        self.assertEqual(check_keys.properties(definitions(), "no-such-definition"), [])

    def test_a_complete_schema_has_no_missing_definition(self):
        self.assertEqual(check_keys.missing_definitions(definitions()), [])

    def test_a_definition_that_is_gone_is_named_with_what_was_not_read(self):
        partial = definitions()
        del partial["workflow-call-secret-mapping-definition"]
        faults = check_keys.missing_definitions(partial)
        self.assertEqual(len(faults), 1)
        self.assertIn("workflow-call-secret-mapping-definition", faults[0])
        self.assertIn("no secret key was read", faults[0])

    def test_a_definition_with_no_key_is_named_as_a_partial_reading(self):
        partial = definitions(filters=[], strategy=[])
        del partial["workflow-call-output-definition"]
        faults = check_keys.missing_definitions(partial)
        self.assertEqual(len(faults), 3)
        self.assertTrue(any("lists no filter" in fault for fault in faults))
        self.assertTrue(any("lists no strategy key" in fault for fault in faults))
        self.assertTrue(any("no output key was read" in fault for fault in faults))


class Record(unittest.TestCase):
    def test_the_schema_and_record_agree_when_both_are_the_fixture(self):
        problems, notes = check_keys.compare_record(
            reading(), check_keys.schema_sets(definitions()), check_keys.SCHEMA_COMMIT
        )
        self.assertEqual(problems, [])
        self.assertEqual(notes, [])

    def test_a_schema_event_the_record_lacks_fails_and_names_it(self):
        sets = check_keys.schema_sets(definitions(events=["member-string", "push-string"]))
        problems, _ = check_keys.compare_record(reading(), sets, check_keys.SCHEMA_COMMIT)
        self.assertEqual(len(problems), 1)
        self.assertIn("'member'", problems[0])
        self.assertIn("does not hold", problems[0])

    def test_a_schema_filter_the_record_lacks_fails(self):
        sets = check_keys.schema_sets(
            definitions(filters=["branches", "reuse-previous-outcome"])
        )
        problems, _ = check_keys.compare_record(reading(), sets, check_keys.SCHEMA_COMMIT)
        self.assertTrue(any("reuse-previous-outcome" in problem for problem in problems))

    def test_a_schema_entry_key_the_record_lacks_fails(self):
        sets = check_keys.schema_sets(definitions(outputs=["description", "value", "name"]))
        problems, _ = check_keys.compare_record(reading(), sets, check_keys.SCHEMA_COMMIT)
        self.assertEqual(len(problems), 1)
        self.assertIn("outputs key 'name'", problems[0])

    def test_a_record_read_from_another_commit_fails(self):
        problems, _ = check_keys.compare_record(
            reading(commit="0" * 40), check_keys.schema_sets(definitions()), "a" * 40
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("--record", problems[0])

    def test_a_record_without_a_date_fails(self):
        problems, _ = check_keys.compare_record(
            reading(recorded=""), check_keys.schema_sets(definitions()), check_keys.SCHEMA_COMMIT
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("YYYY-MM-DD", problems[0])

    def test_a_key_the_schema_dropped_is_a_note(self):
        _, notes = check_keys.compare_record(
            reading(events=["gone", "push"]), check_keys.schema_sets(definitions()), check_keys.SCHEMA_COMMIT
        )
        self.assertTrue(any("'gone'" in note for note in notes))

    def test_a_line_that_is_not_a_reading_is_reported_with_its_number(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "Workflow-Keys.state"
            path.write_text("schema " + "a" * 40 + "\nnonsense\n", encoding="utf-8")
            _, problems = check_keys.read_record(path)
        self.assertEqual(len(problems), 1)
        self.assertIn(":2:", problems[0])

    def test_the_record_round_trips(self):
        sets = check_keys.schema_sets(definitions(events=["member-string", "push-string"]))
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "nested" / "Workflow-Keys.state"
            check_keys.write_record(path, sets, "b" * 40, "2026-12-12")
            read, problems = check_keys.read_record(path)
        self.assertEqual(problems, [])
        self.assertEqual(read["commit"], "b" * 40)
        self.assertEqual(read["recorded"], "2026-12-12")
        self.assertEqual(read["events"], ["member", "push"])
        self.assertEqual(read["filters"], sets["filters"])
        self.assertEqual(read["entries"], sets["entries"])
        self.assertEqual(read["strategy"], sets["strategy"])


class Rule(unittest.TestCase):
    def test_a_record_key_the_rule_lacks_fails_and_names_the_rule(self):
        problems, _ = check_keys.compare_rule(
            reading(events=["no_such_event", "push"]), check_keys.rule_sets(check_workflows)
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("'no_such_event'", problems[0])
        self.assertIn("does not accept", problems[0])

    def test_a_record_filter_the_rule_lacks_fails(self):
        problems, _ = check_keys.compare_rule(
            reading(filters=["branches", "no-such-filter"]),
            check_keys.rule_sets(check_workflows),
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("no-such-filter", problems[0])

    def test_a_rule_key_the_schema_lacks_is_a_note(self):
        problems, notes = check_keys.compare_rule(
            reading(), check_keys.rule_sets(check_workflows)
        )
        self.assertEqual(problems, [])
        self.assertTrue(notes)

    def test_the_rule_sets_are_read_from_the_workflow_rule(self):
        sets = check_keys.rule_sets(check_workflows)
        self.assertEqual(sets["events"], sorted(check_workflows.EVENTS))
        self.assertIn("branches", sets["filters"])
        self.assertEqual(sets["entries"]["secrets"], sorted(check_workflows.ENTRY_KEYS["secrets"]))
        self.assertEqual(sets["strategy"], sorted(check_workflows.STRATEGY_KEYS))

    def test_the_url_names_the_pinned_commit(self):
        self.assertIn(check_keys.SCHEMA_COMMIT, check_keys.SCHEMA_URL)
        self.assertTrue(check_keys.SCHEMA_URL.startswith("https://raw.githubusercontent.com/"))
        self.assertTrue(check_keys.SCHEMA_URL.endswith("/workflow-v1.0.json"))


class Shipped(unittest.TestCase):
    def test_the_shipped_record_names_the_pinned_commit_and_a_date(self):
        record, problems = check_keys.read_record(check_keys.RECORD)
        self.assertEqual(problems, [])
        self.assertEqual(record["commit"], check_keys.SCHEMA_COMMIT)
        self.assertRegex(record["recorded"], r"^\d{4}-\d{2}-\d{2}$")

    def test_every_recorded_key_is_one_the_rule_accepts(self):
        record, problems = check_keys.read_record(check_keys.RECORD)
        self.assertEqual(problems, [])
        compared, _ = check_keys.compare_rule(record, check_keys.rule_sets(check_workflows))
        self.assertEqual(compared, [])

    def test_the_shipped_record_holds_the_four_sets(self):
        record, _ = check_keys.read_record(check_keys.RECORD)
        for group in ("events", "filters", "strategy"):
            self.assertTrue(record[group], f"the record holds no {group}")
        for kind in ("inputs", "outputs", "secrets"):
            self.assertTrue(record["entries"][kind], f"the record holds no {kind} keys")


class ReadSchema(unittest.TestCase):
    """The schema read goes through the retry; an unparseable body is read once."""

    def setUp(self):
        self.asked = []
        self.slept = []
        self.handlers = []
        self.addCleanup(mock.patch.stopall)

    def patched(self, *answers):
        """Point the opener at `answers` in turn and record every URL asked for."""
        queue = list(answers)
        opener = mock.Mock()

        def open_request(request, timeout=None):
            self.asked.append(request.full_url)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        def build_opener(*handlers):
            self.handlers.extend(handlers)
            return opener

        opener.open.side_effect = open_request
        mock.patch.object(
            check_keys.urllib.request, "build_opener", build_opener
        ).start()
        mock.patch.object(check_keys.time, "sleep", self.slept.append).start()

    def test_every_retry_status_is_retried(self):
        for code in sorted(check_keys.RETRY_STATUSES):
            with self.subTest(code=code):
                self.asked.clear()
                self.slept.clear()
                self.patched(http_error(code), io.BytesIO(b"schema"))
                self.assertEqual(
                    check_keys.fetch("https://example.test/schema"), b"schema"
                )
                self.assertEqual(len(self.asked), 2)
                self.assertEqual(self.slept, [check_keys.RETRY_DELAY])

    def test_a_read_timeout_is_retried(self):
        class TimedOut(io.BytesIO):
            def read(self, *args, **kwargs):
                raise socket.timeout("timed out")

        self.patched(TimedOut(), io.BytesIO(b"schema"))
        self.assertEqual(check_keys.fetch("https://example.test/schema"), b"schema")
        self.assertEqual(len(self.asked), 2)
        self.assertEqual(self.slept, [check_keys.RETRY_DELAY])

    def test_refused_statuses_are_reported_at_once(self):
        for code in (401, 403, 404):
            with self.subTest(code=code):
                self.asked.clear()
                self.slept.clear()
                self.patched(http_error(code))
                with self.assertRaises(LookupError) as caught:
                    check_keys.fetch("https://example.test/schema")
                self.assertIn(f"HTTP {code}", str(caught.exception))
                self.assertEqual(len(self.asked), 1)
                self.assertEqual(self.slept, [])

    def handler(self):
        self.patched(io.BytesIO(b"schema"))
        self.assertEqual(check_keys.fetch("https://example.test/schema"), b"schema")
        self.assertEqual(len(self.handlers), 1)
        return self.handlers[0]

    def test_an_https_to_http_redirect_is_refused(self):
        handler = self.handler()
        request = check_keys.urllib.request.Request("https://example.test/schema")
        with self.assertRaisesRegex(LookupError, "refused redirect to non-HTTPS"):
            handler.redirect_request(
                request, None, 302, "Found", {}, "http://example.test/schema"
            )

    def test_an_https_redirect_is_followed(self):
        handler = self.handler()
        request = check_keys.urllib.request.Request("https://example.test/schema")
        redirect = handler.redirect_request(
            request, None, 302, "Found", {}, "https://other.test/schema"
        )
        self.assertEqual(redirect.full_url, "https://other.test/schema")

    def test_attempts_are_bounded_and_the_last_error_keeps_its_code(self):
        codes = (500, 502, 503, 504, 429)
        self.assertEqual(len(codes), check_keys.ATTEMPTS)
        self.patched(*[http_error(code) for code in codes])
        with self.assertRaises(LookupError) as caught:
            check_keys.fetch("https://example.test/schema")
        self.assertIn("HTTP 429", str(caught.exception))
        self.assertEqual(len(self.asked), check_keys.ATTEMPTS)
        self.assertEqual(
            self.slept,
            [check_keys.RETRY_DELAY * 2**n for n in range(check_keys.ATTEMPTS - 1)],
        )

    def test_a_body_that_does_not_parse_is_read_once(self):
        self.patched(io.BytesIO(b"not json"))
        with self.assertRaises(LookupError) as caught:
            check_keys.load_schema(url="https://example.test/schema")
        self.assertIn("is not JSON", str(caught.exception))
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.slept, [])


class CommandLine(unittest.TestCase):
    def run_main(self, arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_keys.main(arguments)
        return code, out.getvalue(), err.getvalue()

    def fixture_file(self, folder, schema):
        path = pathlib.Path(folder) / "workflow-v1.0.json"
        path.write_text(json.dumps({"definitions": schema}), encoding="utf-8")
        return path

    def test_record_writes_the_reading_and_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            schema = self.fixture_file(folder, definitions())
            state = pathlib.Path(folder) / "Workflow-Keys.state"
            code, out, err = self.run_main(
                ["--schema", str(schema), "--state", str(state), "--record"]
            )
            self.assertEqual((code, err), (0, ""))
            self.assertIn("wrote", out)
            written = state.read_text(encoding="utf-8")
        self.assertIn(f"schema {check_keys.SCHEMA_COMMIT}\n", written)
        self.assertIn("event push\n", written)

    def test_a_schema_event_the_rule_refuses_exits_one_and_names_it(self):
        with tempfile.TemporaryDirectory() as folder:
            schema = self.fixture_file(
                folder, definitions(events=["push-string", "no_such_event-string"])
            )
            state = pathlib.Path(folder) / "Workflow-Keys.state"
            code, _, err = self.run_main(
                ["--schema", str(schema), "--state", str(state), "--record"]
            )
        self.assertEqual(code, 1)
        self.assertIn("no_such_event", err)
        self.assertIn("does not accept", err)

    def test_an_unreadable_schema_exits_one(self):
        with tempfile.TemporaryDirectory() as folder:
            code, _, err = self.run_main(
                ["--schema", str(pathlib.Path(folder) / "missing.json")]
            )
        self.assertEqual(code, 1)
        self.assertIn("cannot read the schema", err)

    def test_a_schema_with_no_event_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            schema = self.fixture_file(folder, definitions(events=[]))
            state = pathlib.Path(folder) / "Workflow-Keys.state"
            code, _, err = self.run_main(["--schema", str(schema), "--state", str(state)])
        self.assertEqual(code, 1)
        self.assertIn("lists no event", err)

    def test_a_partial_schema_exits_one_and_leaves_the_state_alone(self):
        kept = "schema " + "c" * 40 + "\nrecorded 2026-12-12\nevent push\n"
        with tempfile.TemporaryDirectory() as folder:
            partial = definitions()
            for name in (
                "on-event-config-mapping-relaxed",
                "workflow-call-output-definition",
                "strategy",
            ):
                del partial[name]
            schema = self.fixture_file(folder, partial)
            state = pathlib.Path(folder) / "Workflow-Keys.state"
            state.write_text(kept, encoding="utf-8")
            code, out, err = self.run_main(
                ["--schema", str(schema), "--state", str(state), "--record"]
            )
            after = state.read_text(encoding="utf-8")
        self.assertEqual(code, 1)
        self.assertNotIn("wrote", out)
        self.assertIn("on-event-config-mapping-relaxed", err)
        self.assertIn("workflow-call-output-definition", err)
        self.assertIn("no strategy key was read", err)
        self.assertIn("nothing was recorded", err)
        self.assertEqual(after, kept)

    def test_a_schema_whose_events_are_all_excluded_keeps_the_state(self):
        kept = "schema " + "d" * 40 + "\nrecorded 2026-12-12\nevent push\n"
        with tempfile.TemporaryDirectory() as folder:
            schema = self.fixture_file(folder, definitions(events=["dynamic-string"]))
            state = pathlib.Path(folder) / "Workflow-Keys.state"
            state.write_text(kept, encoding="utf-8")
            code, out, err = self.run_main(
                ["--schema", str(schema), "--state", str(state), "--record"]
            )
            after = state.read_text(encoding="utf-8")
        self.assertEqual(code, 1)
        self.assertNotIn("wrote", out)
        self.assertIn("reads no events", err)
        self.assertIn("nothing was recorded", err)
        self.assertEqual(after, kept)

    def test_an_unknown_argument_exits_two(self):
        code, _, err = self.run_main(["--no-such-flag"])
        self.assertEqual(code, 2)
        self.assertIn("--no-such-flag", err)

    def test_an_option_without_its_path_exits_two(self):
        code, _, err = self.run_main(["--schema"])
        self.assertEqual(code, 2)
        self.assertIn("needs a path", err)


if __name__ == "__main__":
    unittest.main()
