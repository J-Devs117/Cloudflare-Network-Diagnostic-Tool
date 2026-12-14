#!/usr/bin/env python3
"""Self-test for the rules in Tools/check-dependabot.py.

GitHub reads `dependabot.yml` only from the default branch and reports nothing when it
is wrong, so every rule the check asserts is pinned here both ways: a config that breaks
the rule must fail, and one that satisfies it must stay quiet. The warning path is
pinned too, because keeping an unrecognized key a warning is what stops a new GitHub
key from failing a sound config.

    python3 Tools/test_check_dependabot.py

Stdlib only, and the tool imports PyYAML inside main(), so this runs without it.
"""

import contextlib
import importlib.util
import io
import pathlib
import tempfile
import unittest

TOOL = pathlib.Path(__file__).resolve().parent / "check-dependabot.py"
SPEC = importlib.util.spec_from_file_location("check_dependabot", TOOL)
check_dependabot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check_dependabot)


def entry(**fields):
    """A sound update entry, with the given fields replacing or adding to it."""
    base = {
        "package-ecosystem": "github-actions",
        "directory": "/",
        "schedule": {"interval": "weekly"},
    }
    base.update(fields)
    return base


def group(**rules):
    """A sound group, with the given rules replacing or adding to them."""
    base = {"patterns": ["github/codeql-action*"]}
    base.update(rules)
    return base


class Base(unittest.TestCase):
    def setUp(self):
        check_dependabot.problems.clear()

    def run_quietly(self, call, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            call(*args)
        return output.getvalue()

    def failures(self, call, *args):
        self.run_quietly(call, *args)
        return check_dependabot.problems


class EntryRule(Base):
    def failures(self, value):
        return super().failures(check_dependabot.check_entry, 0, value)

    def assert_sound(self, value):
        self.assertEqual(self.failures(value), [])

    def assert_fails(self, value, expected):
        problems = self.failures(value)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_sound_entry_passes(self):
        self.assert_sound(entry())

    def test_directories_passes(self):
        value = entry()
        value.pop("directory")
        value["directories"] = ["/", "/installers"]
        self.assert_sound(value)

    def test_non_mapping_entry_fails(self):
        self.assert_fails("github-actions", "must be a mapping")

    def test_missing_ecosystem_fails(self):
        value = entry()
        value.pop("package-ecosystem")
        self.assert_fails(value, "package-ecosystem must be a name")

    def test_blank_ecosystem_fails(self):
        self.assert_fails(entry(**{"package-ecosystem": "  "}), "package-ecosystem must be a name")

    def test_both_paths_fail(self):
        self.assert_fails(entry(directories=["/"]), "exactly one of directory or directories")

    def test_neither_path_fails(self):
        value = entry()
        value.pop("directory")
        self.assert_fails(value, "exactly one of directory or directories")

    def test_directory_must_be_a_string(self):
        self.assert_fails(entry(directory=1), "directory must be a string")

    def test_directories_must_be_non_empty_strings(self):
        value = entry()
        value.pop("directory")
        value["directories"] = []
        self.assert_fails(value, "non-empty list of strings")

    def test_directories_with_non_string_item_fails(self):
        value = entry()
        value.pop("directory")
        value["directories"] = ["/", 1]
        self.assert_fails(value, "non-empty list of strings")

    def test_missing_schedule_fails(self):
        value = entry()
        value.pop("schedule")
        self.assert_fails(value, "needs a schedule mapping")

    def test_schedule_must_be_a_mapping(self):
        self.assert_fails(entry(schedule="weekly"), "needs a schedule mapping")

    def test_unknown_interval_fails(self):
        self.assert_fails(entry(schedule={"interval": "hourly"}), "interval must be one of")

    def test_missing_interval_fails(self):
        self.assert_fails(entry(schedule={"day": "monday"}), "interval must be one of")

    def test_cron_interval_needs_a_cronjob(self):
        self.assert_fails(entry(schedule={"interval": "cron"}), "needs a cronjob string")

    def test_cron_interval_with_a_cronjob_passes(self):
        self.assert_sound(entry(schedule={"interval": "cron", "cronjob": "0 4 * * 1"}))

    def test_sound_group_passes(self):
        self.assert_sound(entry(groups={"codeql-action": group()}))

    def test_security_updates_group_passes(self):
        rules = group(**{"applies-to": "security-updates"})
        self.assert_sound(entry(groups={"codeql-action-security": rules}))

    def test_groups_must_be_a_mapping(self):
        self.assert_fails(entry(groups=["codeql-action"]), "non-empty mapping of group name")

    def test_empty_groups_fails(self):
        self.assert_fails(entry(groups={}), "non-empty mapping of group name")

    def test_group_must_be_a_mapping(self):
        self.assert_fails(
            entry(groups={"codeql-action": ["github/codeql-action*"]}),
            "must be a mapping with patterns",
        )

    def test_misspelled_patterns_key_fails(self):
        rules = {"pattern": ["github/codeql-action*"]}
        self.assert_fails(entry(groups={"codeql-action": rules}), "patterns must be")

    def test_empty_patterns_fails(self):
        self.assert_fails(entry(groups={"codeql-action": group(patterns=[])}), "patterns must be")

    def test_non_string_pattern_fails(self):
        rules = group(patterns=["github/codeql-action*", 1])
        self.assert_fails(entry(groups={"codeql-action": rules}), "patterns must be")

    def test_unknown_applies_to_fails(self):
        rules = group(**{"applies-to": "security-update"})
        self.assert_fails(entry(groups={"codeql-action": rules}), "applies-to must be one of")

    def test_update_types_pass(self):
        rules = group(**{"update-types": ["minor", "patch"]})
        self.assert_sound(entry(groups={"actions": rules}))

    def test_an_unknown_update_type_fails_naming_the_value(self):
        # Dependabot drops a filter it cannot read, so every bump would come back in.
        rules = group(**{"update-types": ["minors"]})
        self.assert_fails(entry(groups={"actions": rules}), "got ['minors']")

    def test_update_types_must_be_a_non_empty_list(self):
        # An empty list is a filter that drops every bump size.
        rules = group(**{"update-types": []})
        self.assert_fails(entry(groups={"actions": rules}), "non-empty list")

    def test_update_types_must_be_a_list(self):
        rules = group(**{"update-types": "minor"})
        self.assert_fails(entry(groups={"actions": rules}), "non-empty list")

    def test_a_narrowed_security_group_fails(self):
        # The file says a fix is not held back by its size; this holds it to that.
        rules = group(**{"applies-to": "security-updates"})
        rules["update-types"] = ["minor", "patch"]
        problems = self.failures(entry(groups={"codeql-action-security": rules}))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("must not be set on a security group", problems[0])
        self.assertIn("got ['minor', 'patch']", problems[0])

    def test_a_security_group_listing_every_size_still_fails(self):
        # The rule is "none at all": a filter on a security group is one to keep in step.
        rules = group(**{"applies-to": "security-updates"})
        rules["update-types"] = ["major", "minor", "patch"]
        problems = self.failures(entry(groups={"codeql-action-security": rules}))
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("must not be set on a security group", problems[0])

    def test_exclude_patterns_must_be_strings(self):
        rules = group(**{"exclude-patterns": [1]})
        self.assert_fails(entry(groups={"codeql-action": rules}), "exclude-patterns must be")

    def test_unrecognized_group_key_warns_without_failing(self):
        rules = group(**{"made-up-key": True})
        output = self.run_quietly(check_dependabot.check_entry, 0, entry(groups={"codeql-action": rules}))
        self.assertEqual(check_dependabot.problems, [])
        self.assertIn("updates[0].groups.codeql-action: unrecognized key(s) made-up-key", output)

    def test_unrecognized_entry_key_warns_without_failing(self):
        output = self.run_quietly(check_dependabot.check_entry, 0, entry(**{"made-up-key": True}))
        self.assertEqual(check_dependabot.problems, [])
        self.assertIn("unrecognized key(s) made-up-key", output)
        self.assertIn("warning:", output)

    def test_unrecognized_schedule_key_warns_without_failing(self):
        value = entry(schedule={"interval": "weekly", "made-up-key": 1})
        output = self.run_quietly(check_dependabot.check_entry, 0, value)
        self.assertEqual(check_dependabot.problems, [])
        self.assertIn("updates[0].schedule: unrecognized key(s) made-up-key", output)


class ConfigRule(Base):
    def failures(self, config, pinned=()):
        return super().failures(check_dependabot.check_config, config, list(pinned))

    def assert_sound(self, config, pinned):
        self.assertEqual(self.failures(config, pinned), [])

    def assert_fails(self, config, pinned, expected):
        problems = self.failures(config, pinned)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])

    def test_sound_config_passes(self):
        config = {"version": 2, "updates": [entry()]}
        self.assert_sound(config, ["ci.yml"])

    def test_version_must_be_two(self):
        self.assert_fails({"version": 1, "updates": [entry()]}, [], "version must be 2")

    def test_version_must_be_a_number(self):
        self.assert_fails({"version": "2", "updates": [entry()]}, [], "version must be 2")

    def test_missing_version_fails(self):
        self.assert_fails({"updates": [entry()]}, [], "version must be 2")

    def test_missing_updates_fails(self):
        self.assert_fails({"version": 2}, [], "updates must be a non-empty list")

    def test_empty_updates_fails(self):
        self.assert_fails({"version": 2, "updates": []}, [], "updates must be a non-empty list")

    def test_updates_must_be_a_list(self):
        self.assert_fails({"version": 2, "updates": entry()}, [], "updates must be a non-empty list")

    def test_uncovered_action_pins_fail(self):
        config = {
            "version": 2,
            "updates": [entry(**{"package-ecosystem": "npm", "directory": "/installers"})],
        }
        problems = self.failures(config, ["ci.yml", "codeql.yml"])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("would never be updated", problems[0])
        self.assertIn("ci.yml, codeql.yml", problems[0])

    def test_github_actions_entry_elsewhere_does_not_cover(self):
        config = {
            "version": 2,
            "updates": [entry(directory="/installers"), entry(**{"package-ecosystem": "npm"})],
        }
        problems = self.failures(config, ["ci.yml"])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("would never be updated", problems[0])

    def test_no_action_pins_need_no_github_actions_entry(self):
        config = {
            "version": 2,
            "updates": [entry(**{"package-ecosystem": "npm", "directory": "/installers"})],
        }
        self.assert_sound(config, [])

    def test_entry_problems_are_collected(self):
        broken = entry()
        broken.pop("schedule")
        problems = self.failures({"version": 2, "updates": [broken]}, [])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("updates[0]", problems[0])

    def test_every_broken_entry_is_reported(self):
        first = entry(schedule={"interval": "hourly"})
        second = entry(**{"package-ecosystem": ""})
        problems = self.failures({"version": 2, "updates": [first, second]}, [])
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("updates[0].schedule", problems[0])
        self.assertIn("updates[1]", problems[1])


class ActionCoverage(Base):
    """Every action the workflows pin must be in a group, for both update types."""

    ACTIONS = []

    def failures(self, groups, actions=None):
        updates = [entry()] if groups is None else [entry(groups=groups)]
        config = {"version": 2, "updates": updates}
        found = self.ACTIONS if actions is None else actions
        return Base.failures(self, check_dependabot.check_config, config, [], found)

    def assert_sound(self, groups, actions=None):
        self.assertEqual(self.failures(groups, actions), [])

    def assert_fails(self, groups, expected, actions=None):
        problems = self.failures(groups, actions)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(expected, problems[0])


class CodeQLGroupCoverage(ActionCoverage):
    """The `github-actions` entry must group both CodeQL actions for both update types.

    Coverage is what is asserted, not a group's name: a renamed group that still matches
    both actions keeps the pair whole, and a deleted one, or one narrowed to a single
    action, is the split `Tools/check-runtimes.py` fails.
    """

    ACTIONS = ["github/codeql-action/analyze", "github/codeql-action/init"]

    def both(self, **security):
        return {
            "codeql-action": group(),
            "codeql-action-security": group(**{"applies-to": "security-updates", **security}),
        }

    def test_both_groups_pass(self):
        self.assert_sound(self.both())

    def test_a_renamed_group_still_covers(self):
        self.assert_sound(
            {
                "codeql": group(),
                "codeql-security": group(**{"applies-to": "security-updates"}),
            }
        )

    def test_no_group_fails_for_both_update_types(self):
        # Dropping the block is one edit with two consequences, and the two messages say
        # which group each one wants.
        problems = self.failures(None)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("no group covers", problems[0])
        self.assertIn("github/codeql-action/init", problems[0])
        self.assertIn("github/codeql-action/analyze", problems[0])
        self.assertIn("security updates", problems[1])

    def test_version_group_without_security_group_fails(self):
        self.assert_fails({"codeql-action": group()}, "security updates")

    def test_narrowed_patterns_fail(self):
        narrowed = group(patterns=["github/codeql-action/init"])
        groups = self.both()
        groups["codeql-action"] = narrowed
        self.assert_fails(groups, "no group covers")

    def test_security_group_narrowed_fails(self):
        groups = self.both(**{"patterns": ["github/codeql-action/analyze"]})
        self.assert_fails(groups, "security updates")

    def test_an_ungrouped_action_is_named_with_the_pair_it_splits(self):
        # The pair is the reason the CodeQL groups exist, so the message says so.
        groups = {"codeql-action": group(patterns=["github/codeql-action/init"])}
        problems = self.failures(groups)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("split the pair", problems[0])
        self.assertIn("github/codeql-action/analyze", problems[0])

    def test_a_narrowed_security_group_is_named_once(self):
        # The fault is the filter, not the coverage: a reader fixes the one the message
        # names, and the group that already matches both actions stays quiet.
        groups = self.both(**{"update-types": ["minor", "patch"]})
        problems = self.failures(groups)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("must not be set on a security group", problems[0])

    def test_excluding_an_action_from_the_security_group_fails(self):
        groups = self.both(**{"exclude-patterns": ["github/codeql-action/init"]})
        problems = self.failures(groups)
        # `exclude-patterns` is honoured by Dependabot, so a pattern-wide group that
        # excludes one pin leaves it out; the shape rule alone does not catch that.
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("security updates", problems[0])

    def test_a_misspelled_patterns_key_fails_once(self):
        groups = self.both()
        groups["codeql-action"] = {"pattern": ["github/codeql-action*"]}
        problems = self.failures(groups)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("updates[0].groups.codeql-action: patterns must be", problems[0])

    def test_a_misspelled_applies_to_fails_once_naming_the_value(self):
        groups = self.both(**{"applies-to": "security-update"})
        problems = self.failures(groups)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn(
            "updates[0].groups.codeql-action-security: applies-to must be one of",
            problems[0],
        )
        self.assertIn("got 'security-update'", problems[0])

    def test_groups_that_cannot_be_read_are_named_once(self):
        groups = {"codeql-action": {"pattern": ["github/codeql-action*"]}}
        problems = self.failures(groups)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("patterns must be", problems[0])

    def test_a_groups_value_that_is_not_a_mapping_fails_once(self):
        config = {"version": 2, "updates": [entry(groups=["codeql-action"])]}
        problems = Base.failures(
            self, check_dependabot.check_config, config, [], self.ACTIONS
        )
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("non-empty mapping of group name", problems[0])

    def test_no_codeql_action_needs_no_group(self):
        self.assert_sound(None, [])

    def test_a_third_codeql_action_must_be_grouped_too(self):
        """Patterns that name the two actions leave a third one out once it is pinned."""
        actions = [*self.ACTIONS, "github/codeql-action/upload-sarif"]
        groups = {
            "codeql-action": group(patterns=self.ACTIONS),
            "codeql-action-security": group(
                patterns=self.ACTIONS, **{"applies-to": "security-updates"}
            ),
        }
        problems = self.failures(groups, actions)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("upload-sarif", problems[0])
        self.assertIn("upload-sarif", problems[1])


class ActionsGroupCoverage(ActionCoverage):
    """The rest of `actions/` is grouped the same way, so its updates arrive together."""

    ACTIONS = ["actions/checkout", "actions/setup-node", "actions/upload-artifact"]

    def both(self, **security):
        return {
            "actions": group(patterns=["actions/*"]),
            "actions-security": group(
                patterns=["actions/*"], **{"applies-to": "security-updates", **security}
            ),
        }

    def test_both_groups_pass(self):
        self.assert_sound(self.both())

    def test_no_group_fails_for_both_update_types(self):
        problems = self.failures(None)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("no group covers", problems[0])
        self.assertIn("actions/checkout", problems[0])
        # The fault for these actions is the pile of pull requests, not a broken run.
        self.assertIn("one pull request for each action", problems[0])
        self.assertIn("security updates", problems[1])

    def test_version_group_without_security_group_fails(self):
        self.assert_fails({"actions": group(patterns=["actions/*"])}, "security updates")

    def test_one_action_left_out_fails(self):
        narrow = group(patterns=["actions/checkout", "actions/setup-node"])
        groups = self.both()
        groups["actions"] = narrow
        self.assert_fails(groups, "actions/upload-artifact")

    def test_one_group_can_cover_every_action(self):
        groups = {
            "all": group(patterns=["*"]),
            "all-security": group(patterns=["*"], **{"applies-to": "security-updates"}),
        }
        config = {"version": 2, "updates": [entry(groups=groups)]}
        actions = ["github/codeql-action/init", "actions/checkout"]
        self.assertEqual(
            Base.failures(self, check_dependabot.check_config, config, [], actions), []
        )

    def test_no_other_action_needs_a_group(self):
        self.assert_sound(None, [])


class OtherOwnerCoverage(ActionCoverage):
    """An owner the file has no group for is held to the same rule, so it cannot split.

    The rule is coverage of every pin, not a list of owners this check knows, so a step
    added under a new owner fails the check until its group covers it.
    """

    ACTIONS = ["actions/checkout", "rhysd/actionlint"]

    def both(self):
        return {
            "actions": group(patterns=["actions/*"]),
            "actions-security": group(
                patterns=["actions/*"], **{"applies-to": "security-updates"}
            ),
        }

    def test_an_ungrouped_owner_fails_for_both_update_types(self):
        problems = self.failures(self.both())
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("rhysd/actionlint", problems[0])
        self.assertIn("rhysd/actionlint", problems[1])
        # The grouped action is named by neither, so the message is about the new one.
        self.assertNotIn("actions/checkout", problems[0])
        self.assertNotIn("actions/checkout", problems[1])

    def test_a_new_owner_under_a_wildcard_group_passes(self):
        groups = {
            "all": group(patterns=["*"]),
            "all-security": group(patterns=["*"], **{"applies-to": "security-updates"}),
        }
        self.assert_sound(groups)


class LockfileCoverage(Base):
    """An npm lockfile outside every entry's directories would never get an update.

    Dependabot reads the lockfile of the directory it is given, so the directories have to
    be the ones that hold a lockfile. A workspace added later is the case this holds.
    """

    DIRECTORIES = ["/installers", "/server"]

    def config(self, **npm):
        fields = {"package-ecosystem": "npm", "directories": self.DIRECTORIES}
        fields.update(npm)
        value = entry(**fields)
        value.pop("directory")
        return {"version": 2, "updates": [value]}

    def failures(self, config, lockfiles):
        return Base.failures(
            self, check_dependabot.check_config, config, [], [], lockfiles
        )

    def test_every_named_lockfile_passes(self):
        self.assertEqual(self.failures(self.config(), self.DIRECTORIES), [])

    def test_a_lockfile_outside_the_list_fails(self):
        problems = self.failures(self.config(), [*self.DIRECTORIES, "/web"])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("/web", problems[0])
        self.assertIn("would never be updated", problems[0])

    def test_a_single_directory_entry_covers_its_lockfile(self):
        config = self.config()
        config["updates"][0].pop("directories")
        config["updates"][0]["directory"] = "/server"
        self.assertEqual(self.failures(config, ["/server"]), [])

    def test_a_trailing_slash_names_the_same_directory(self):
        config = self.config(directories=["/installers/", "/server"])
        self.assertEqual(self.failures(config, self.DIRECTORIES), [])

    def test_a_star_covers_one_segment(self):
        # `directories` takes a `*` for one path segment, so a config GitHub accepts must
        # not fail here just for using one.
        config = self.config(directories=["/installers", "/apps/*"])
        self.assertEqual(self.failures(config, ["/apps/web"]), [])

    def test_a_star_does_not_reach_one_segment_deeper(self):
        config = self.config(directories=["/apps/*"])
        problems = self.failures(config, ["/apps/web/sub"])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("/apps/web/sub", problems[0])

    def test_a_double_star_covers_any_depth(self):
        config = self.config(directories=["/apps/**"])
        self.assertEqual(self.failures(config, ["/apps/a/b"]), [])

    def test_an_entry_for_another_ecosystem_does_not_cover(self):
        config = {"version": 2, "updates": [entry()]}
        problems = self.failures(config, ["/server"])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("/server", problems[0])

    def test_no_lockfile_needs_no_entry(self):
        self.assertEqual(self.failures(self.config(), []), [])


class LockfileDiscovery(unittest.TestCase):
    """The lockfiles are read from the tree, so a new one joins the rule by existing."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = pathlib.Path(self.temporary.name)

    def lockfile(self, relative):
        path = self.directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n", encoding="utf-8")

    def test_a_root_lockfile_is_the_root(self):
        self.lockfile("package-lock.json")
        self.assertEqual(check_dependabot.lockfile_directories(self.directory), ["/"])

    def test_nested_lockfiles_are_found(self):
        self.lockfile("server/package-lock.json")
        self.lockfile("web/app/package-lock.json")
        self.assertEqual(
            check_dependabot.lockfile_directories(self.directory),
            ["/server", "/web/app"],
        )

    def test_an_installed_lockfile_is_not_ours(self):
        # An installed package ships a lockfile of its own, which this repository does
        # not own and Dependabot does not update.
        self.lockfile("node_modules/pkg/package-lock.json")
        self.assertEqual(check_dependabot.lockfile_directories(self.directory), [])

    def test_a_tree_without_a_lockfile_is_empty(self):
        self.assertEqual(check_dependabot.lockfile_directories(self.directory), [])


class ActionDiscovery(unittest.TestCase):
    """The grouped actions are read from the workflows, so a new one joins a rule."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = pathlib.Path(self.temporary.name)
        (self.directory / ".github" / "workflows").mkdir(parents=True)

    def workflow(self, name, uses, named=True):
        """A workflow whose step writes `uses:` on its `- ` line or on the next one."""
        step = (
            f"      - name: Probe\n        uses: {uses}\n"
            if named
            else f"      - uses: {uses}\n"
        )
        body = f"jobs:\n  probe:\n    steps:\n{step}"
        (self.directory / ".github" / "workflows" / name).write_text(body, encoding="utf-8")

    def test_a_named_step_is_read(self):
        """`uses:` on the line after `- name:`, which is how every step here is written."""
        self.workflow("probe.yml", "github/codeql-action/init@abc123 # v4.39.6")
        self.assertEqual(
            check_dependabot.grouped_actions(self.directory),
            ["github/codeql-action/init"],
        )

    def test_a_step_with_an_inline_uses_is_read(self):
        self.workflow("probe.yml", "github/codeql-action/analyze@abc123", named=False)
        self.assertEqual(
            check_dependabot.grouped_actions(self.directory),
            ["github/codeql-action/analyze"],
        )

    def test_both_actions_are_sorted_and_deduplicated(self):
        self.workflow("probe.yml", "github/codeql-action/init@abc123 # v4.39.6")
        self.workflow("other.yaml", "github/codeql-action/analyze@abc123 # v4.39.6")
        self.workflow("third.yml", "github/codeql-action/init@abc123 # v4.39.6")
        self.assertEqual(
            check_dependabot.grouped_actions(self.directory),
            ["github/codeql-action/analyze", "github/codeql-action/init"],
        )

    def test_an_action_of_actions_is_read(self):
        self.workflow("probe.yml", "actions/checkout@abc123 # v6.0.1")
        self.assertEqual(
            check_dependabot.grouped_actions(self.directory),
            ["actions/checkout"],
        )

    def test_actions_of_two_owners_are_read(self):
        self.workflow("probe.yml", "actions/checkout@abc123 # v6.0.1")
        self.workflow("other.yml", "github/codeql-action/init@abc123 # v4.39.6")
        self.assertEqual(
            check_dependabot.grouped_actions(self.directory),
            ["actions/checkout", "github/codeql-action/init"],
        )

    def test_an_action_of_another_owner_is_read(self):
        """The rule is coverage of every pin, so no owner is left out by name."""
        self.workflow("probe.yml", "rhysd/actionlint@abc123 # v1.7.12")
        self.assertEqual(
            check_dependabot.grouped_actions(self.directory), ["rhysd/actionlint"]
        )

    def test_a_local_action_is_not_read(self):
        # Dependabot does not update a local action, so it needs no group.
        self.workflow("probe.yml", "./.github/actions/probe@abc123")
        self.assertEqual(check_dependabot.grouped_actions(self.directory), [])

    def test_a_commented_step_is_not_a_pin(self):
        body = "jobs:\n  probe:\n    steps:\n      # - uses: github/codeql-action/init@abc123\n"
        (self.directory / ".github" / "workflows" / "probe.yml").write_text(body, encoding="utf-8")
        self.assertEqual(check_dependabot.grouped_actions(self.directory), [])


class WorkflowDiscovery(unittest.TestCase):
    """Both workflow spellings are found, so a renamed file cannot go uncovered."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = pathlib.Path(self.temporary.name)
        self.addCleanup(setattr, check_dependabot, "WORKFLOWS", check_dependabot.WORKFLOWS)
        check_dependabot.WORKFLOWS = self.directory

    def workflow(self, name, uses=True):
        body = (
            "jobs:\n  probe:\n    steps:\n      - name: Check out\n"
            "        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1\n"
            if uses
            else "on: push\n"
        )
        (self.directory / name).write_text(body, encoding="utf-8")

    def test_a_yaml_workflow_is_covered(self):
        self.workflow("probe.yaml")
        self.assertEqual(check_dependabot.pinned_workflows(), ["probe.yaml"])

    def test_both_spellings_are_covered(self):
        self.workflow("probe.yml")
        self.workflow("probe.yaml")
        self.assertEqual(
            check_dependabot.pinned_workflows(), ["probe.yaml", "probe.yml"]
        )

    def test_a_workflow_without_an_action_is_not_covered(self):
        self.workflow("probe.yaml", uses=False)
        self.assertEqual(check_dependabot.pinned_workflows(), [])


if __name__ == "__main__":
    unittest.main()
