#!/usr/bin/env python3
"""Read the newest run an issue names, then edit or close it only when this run is newest.

Every scheduled audit's issue steps share this script. A delayed older run must not
replace a newer failure report or close the issue over it. The caller passes its run id,
the issue number, the repository and the source to read:

- ``body`` reads the opening line of the issue body only, where the reporter names the run
  that wrote it. Quoted details and comments cannot affect the result.
- ``body-comments`` reads the whole body and every paged comment written by
  ``github-actions[bot]``. A comment from another account cannot affect the result.

When a newer run is named, the script prints a notice and exits 0 without writing. Run
ids longer than 18 digits are ignored, so an oversized link cannot become the newest
report. When this run is newest, it runs ``gh issue edit`` or ``gh issue close`` with the
given body or comment. A failed read exits nonzero and writes nothing.
"""

import argparse
import re
import shutil
# qlty-ignore(bandit:B404): the helper starts gh as a child process.
import subprocess
import sys

BOT_FILTER = '.[] | select(.user.login == "github-actions[bot]") | .body'
WRITER_ID = re.compile(r"on run https?://[^ ]*actions/runs/([0-9]+)")
RUN_ID = re.compile(r"actions/runs/([0-9]+)")
MAX_RUN_ID_DIGITS = 18


def gh(args, *, capture=False):
    """Run one `gh` command, returning stdout when `capture` is true."""
    binary = shutil.which("gh")
    if binary is None:
        raise SystemExit("gh not found on PATH")
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    result = subprocess.run(
        [binary, *args],
        capture_output=capture,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        raise SystemExit(result.returncode or 1)
    return result.stdout if capture else ""


def run_id_value(raw):
    """The run id as an int, or None when it is empty past leading zeros or over 18 digits."""
    digits = raw.lstrip("0")
    if not digits or len(digits) > MAX_RUN_ID_DIGITS:
        return None
    return int(digits)


def newest_writer_id(body):
    """The run id in the body's opening line, or None."""
    first = body.splitlines()[0] if body.splitlines() else ""
    ids = []
    for raw in WRITER_ID.findall(first):
        value = run_id_value(raw)
        if value is not None:
            ids.append(value)
    return max(ids) if ids else None


def newest_issue_id(body, comments):
    """The newest run id named anywhere in the body or bot-authored comments, or None."""
    ids = []
    for text in (body, comments):
        for raw in RUN_ID.findall(text):
            value = run_id_value(raw)
            if value is not None:
                ids.append(value)
    return max(ids) if ids else None


def read_newest(issue, repo, source):
    """Read the newest run id from the chosen issue source."""
    body = gh(
        ["issue", "view", str(issue), "--json", "body", "--jq", ".body"],
        capture=True,
    )
    if source == "body":
        return newest_writer_id(body)
    comments = gh(
        [
            "api",
            "--paginate",
            f"repos/{repo}/issues/{issue}/comments",
            "--jq",
            BOT_FILTER,
        ],
        capture=True,
    )
    return newest_issue_id(body, comments)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--issue", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--source", choices=("body", "body-comments"), required=True)
    parser.add_argument("--action", choices=("edit", "close"), required=True)
    parser.add_argument("--body-file")
    parser.add_argument("--body")
    parser.add_argument("--comment")
    parser.add_argument("--comment-file")
    args = parser.parse_args(argv)
    if not args.issue.isdigit():
        parser.error("--issue must be a number")
    if not args.run_id.isdigit():
        parser.error("--run-id must be a number")
    if not re.fullmatch(r"[^/\s]+/[^/\s]+", args.repo):
        parser.error("--repo must be owner/name")
    if args.action == "edit":
        if (args.body_file is None) == (args.body is None):
            parser.error("--action edit needs exactly one of --body-file or --body")
        if args.comment is not None or args.comment_file is not None:
            parser.error("--comment and --comment-file need --action close")
    else:
        if (args.comment is None) == (args.comment_file is None):
            parser.error("--action close needs exactly one of --comment or --comment-file")
        if args.body is not None or args.body_file is not None:
            parser.error("--body and --body-file need --action edit")
    return args


def run(args):
    issue = int(args.issue)
    run_id = int(args.run_id)
    reported = read_newest(issue, args.repo, args.source)
    if reported is not None and reported > run_id:
        noun = "body stays" if args.action == "edit" else "issue stays open"
        print(
            f"run {reported} already wrote issue #{issue}, newer than this run "
            f"{run_id}, so the {noun}"
        )
        return 0
    if args.action == "edit":
        if args.body_file is not None:
            gh(["issue", "edit", str(issue), "--body-file", args.body_file])
        else:
            gh(["issue", "edit", str(issue), "--body", args.body])
        return 0
    if args.comment_file is not None:
        try:
            with open(args.comment_file, encoding="utf-8") as handle:
                comment = handle.read()
        except OSError as error:
            print(error, file=sys.stderr)
            return 1
    else:
        comment = args.comment
    gh(["issue", "close", str(issue), "--comment", comment])
    return 0


def main(argv=None):
    return run(parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
