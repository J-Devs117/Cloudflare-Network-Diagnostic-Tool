#!/usr/bin/env python3
"""Pin the two lines the main-health Worker writes: one for a refused dispatch, one accepted.

`infra/main-health-dispatch/src/index.js` has two outcomes. A 204 answer returns, and the
Worker writes its `dispatched main-health-audit.yml on main at …` line, which the README
names and Workers Logs holds. Any other status throws one `Error`, and that message is the
row. GitHub answers with pretty-printed JSON and CR line endings, so the reply has to be
collapsed and trimmed before it is cut: a consumer of the row reads one line, and the 300
characters are text rather than indentation. This runs the Worker's own `scheduled` handler
under node with a stubbed `fetch`, so the lines are the ones the Worker writes, not copies:

- a 204 answer throws nothing and writes exactly one line, with the workflow, the ref and
  the time of the cron in it;
- the runs of whitespace in a refused reply, spaces, tabs and CRLF, become single spaces;
- the leading and trailing whitespace is trimmed, so the message ends on the reply's own
  last character;
- the cut is 300 characters of the collapsed text, so the message carries the words a
  reader sees in the first 300 characters rather than a shorter, padded slice of the raw
  reply.

What it does not prove: no request is made to GitHub, so the reply is one this test wrote,
`console.log` is captured in place of Workers Logs, and the `dispatched …` line is not read
back from Cloudflare. A local `wrangler dev` run is what shows the real row.

    python3 Tools/test_main_health_dispatch.py

Stdlib plus node, which `Validate` sets up.
"""

import json
import shutil
# qlty-ignore(bandit:B404): the test starts the Worker's harness as a child process.
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKER = ROOT / "infra" / "main-health-dispatch" / "src" / "index.js"
README = ROOT / "infra" / "main-health-dispatch" / "README.md"
HANDLER = "could not dispatch main-health-audit.yml on main: GitHub answered 401: "
DISPATCH_WORKFLOW = "dispatched main-health-audit.yml on main at "
CUT = 300
# 2026-12-13T00:00:00.000Z, so the time the Worker prints is known here.
SCHEDULED_TIME = 1797120000000
DISPATCHED = DISPATCH_WORKFLOW + "2026-12-13T00:00:00.000Z"

# Pretty-printed JSON with CRLF line endings and tabs, which is the shape GitHub sends.
PRETTY = '{\r\n\t"message":\t"Bad   credentials",\r\n\t"status": "401"\r\n}'
# The same answer with the whitespace a gateway can add either side of it.
PADDED = '\n\n   {"message": "Bad credentials"}\r\n\r\n '
# Enough lines that the raw reply is longer than 300 characters by padding alone, so a cut
# on the raw text would stop in indentation and carry fewer than 300 characters of words.
MANY_LINES = "\r\n".join(f"  line-{number:03d}  " for number in range(60)) + "\r\n"

failures = []


def expect(condition, label, detail=""):
    if condition:
        print(f"ok {label}")
    else:
        failures.append(f"{label}{': ' + detail if detail else ''}")
        print(f"FAIL {label}{': ' + detail if detail else ''}", file=sys.stderr)


def collapsed(text):
    """What the reads should say: the reply's words, one space between them."""
    return " ".join(text.split())


def run(directory, number, status, reply):
    """The Worker's own `scheduled` run, with `fetch` answering `status` and `reply`."""
    harness = directory / f"harness-{number}.mjs"
    body = "null" if reply is None else json.dumps(reply)
    harness.write_text(
        "globalThis.fetch = async () =>\n"
        f"  new Response({body}, {{ status: {status} }});\n"
        "const lines = [];\n"
        "console.log = (...parts) => lines.push(parts.join(' '));\n"
        f"const {{ default: worker }} = await import({json.dumps(WORKER.as_uri())});\n"
        "let threw = false;\n"
        "let message = null;\n"
        "try {\n"
        "  await worker.scheduled(\n"
        f"    {{ scheduledTime: {SCHEDULED_TIME} }},\n"
        "    { GITHUB_DISPATCH_TOKEN: 'stub' }\n"
        "  );\n"
        "} catch (error) {\n"
        "  threw = true;\n"
        "  message = error.message;\n"
        "}\n"
        "process.stdout.write(JSON.stringify({ threw, message, lines }));\n",
        encoding="utf-8",
    )
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("node is not on PATH")
    # qlty-ignore(bandit:B603): argv is a fixed list, no shell.
    completed = subprocess.run(
        [node, str(harness)],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"node harness exited {completed.returncode}: {completed.stderr.strip()[:400]}"
        )
    return json.loads(completed.stdout)


def dispatch_message(directory, number, reply):
    """The message the Worker throws when GitHub answers `reply` with 401."""
    answer = run(directory, number, 401, reply)
    if not answer.get("threw"):
        raise RuntimeError("the Worker did not throw for a 401 reply")
    return answer["message"]


def main():
    if shutil.which("node") is None:
        print("FAIL: node is not on PATH; Validate sets it up", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        accepted = run(directory, 1, 204, None)
        pretty = dispatch_message(directory, 2, PRETTY)
        padded = dispatch_message(directory, 3, PADDED)
        many = dispatch_message(directory, 4, MANY_LINES)

    # 1. A 204 answer throws nothing and writes the line the README names.
    lines = accepted["lines"]
    expect(not accepted["threw"], "a 204 answer throws nothing", str(accepted["message"]))
    expect(len(lines) == 1, "a 204 answer writes one line", repr(lines))
    expect(
        lines and lines[0] == DISPATCHED,
        "the line names the workflow, the ref and the time",
        repr(lines),
    )
    expect(
        "\n" not in (lines[0] if lines else "\n"),
        "the dispatched line is one line",
        repr(lines),
    )
    expect(
        DISPATCH_WORKFLOW.strip() in README.read_text(encoding="utf-8"),
        "the README names the dispatched line",
        DISPATCH_WORKFLOW.strip(),
    )

    # 2. Runs of whitespace become single spaces, and the row is one line.
    expect(pretty.startswith(HANDLER), "the message names the workflow and the status", pretty)
    expect(
        pretty == HANDLER + collapsed(PRETTY),
        "the reply's whitespace collapses to single spaces",
        pretty,
    )
    expect("\n" not in pretty and "\r" not in pretty, "the message is one line", pretty)
    expect("  " not in pretty, "the message holds no run of spaces left", pretty)

    # 3. The whitespace either side of the reply is trimmed.
    expect(
        padded == HANDLER + '{"message": "Bad credentials"}',
        "the reply's leading and trailing whitespace is trimmed",
        repr(padded),
    )
    expect(not padded.endswith(" "), "the message ends on a character, not a space", repr(padded))

    # 4. The cut is 300 characters of the collapsed text.
    text = many[len(HANDLER):]
    expect(len(collapsed(MANY_LINES)) > CUT, "the reply is longer than the cut", str(len(collapsed(MANY_LINES))))
    expect(len(text) == CUT, "the message keeps exactly 300 characters", str(len(text)))
    expect(text == collapsed(MANY_LINES)[:CUT], "the cut lands on the collapsed text", text)
    expect(
        text != collapsed(MANY_LINES[:CUT])[:CUT],
        "the cut is not taken on the raw reply",
        text,
    )

    if failures:
        print(f"{len(failures)} failure(s)", file=sys.stderr)
        return 1
    print("dispatch: one accepted line, and a refused reply on one line, cut at 300")
    return 0


if __name__ == "__main__":
    sys.exit(main())
