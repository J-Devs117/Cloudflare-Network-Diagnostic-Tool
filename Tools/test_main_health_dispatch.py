#!/usr/bin/env python3
"""Pin the line the main-health Worker writes when GitHub refuses a dispatch.

`infra/main-health-dispatch/src/index.js` throws one `Error` for a reply that is not 204,
and that message is the row Workers Logs holds. GitHub answers with pretty-printed JSON
and CR line endings, so the reply has to be collapsed and trimmed before it is cut: a
consumer of the row reads one line, and the 300 characters are text rather than
indentation. This runs the Worker's own `scheduled` handler under node with a stubbed
`fetch`, so the message is the one the Worker throws, not a copy of it:

- the runs of whitespace in the reply, spaces, tabs and CRLF, become single spaces;
- the leading and trailing whitespace is trimmed, so the message ends on the reply's own
  last character;
- the cut is 300 characters of the collapsed text, so the message carries the words a
  reader sees in the first 300 characters rather than a shorter, padded slice of the raw
  reply.

What it does not prove: no request is made to GitHub, so the reply is one this test wrote,
and Workers Logs is not read. A dispatch that GitHub accepts is not covered here; the
Worker prints its `dispatched …` line for that, and a local `wrangler dev` run is what
shows it.

    python3 Tools/test_main_health_dispatch.py

Stdlib plus node, which `Validate` sets up.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKER = ROOT / "infra" / "main-health-dispatch" / "src" / "index.js"
HANDLER = "could not dispatch main-health-audit.yml on main: GitHub answered 401: "
CUT = 300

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


def dispatch_message(directory, number, reply):
    """The message the Worker throws when GitHub answers `reply` with 401."""
    harness = directory / f"harness-{number}.mjs"
    harness.write_text(
        "globalThis.fetch = async () =>\n"
        f"  new Response({json.dumps(reply)}, {{ status: 401 }});\n"
        f"const {{ default: worker }} = await import({json.dumps(WORKER.as_uri())});\n"
        "try {\n"
        "  await worker.scheduled({ scheduledTime: Date.now() }, "
        "{ GITHUB_DISPATCH_TOKEN: 'stub' });\n"
        "  process.stdout.write(JSON.stringify({ threw: false }));\n"
        "} catch (error) {\n"
        "  process.stdout.write(\n"
        "    JSON.stringify({ threw: true, message: error.message })\n"
        "  );\n"
        "}\n",
        encoding="utf-8",
    )
    completed = subprocess.run(
        ["node", str(harness)],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"node harness exited {completed.returncode}: {completed.stderr.strip()[:400]}"
        )
    answer = json.loads(completed.stdout)
    if not answer.get("threw"):
        raise RuntimeError("the Worker did not throw for a 401 reply")
    return answer["message"]


def main():
    if shutil.which("node") is None:
        print("FAIL: node is not on PATH; Validate sets it up", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        pretty = dispatch_message(directory, 1, PRETTY)
        padded = dispatch_message(directory, 2, PADDED)
        many = dispatch_message(directory, 3, MANY_LINES)

    # 1. Runs of whitespace become single spaces, and the row is one line.
    expect(pretty.startswith(HANDLER), "the message names the workflow and the status", pretty)
    expect(
        pretty == HANDLER + collapsed(PRETTY),
        "the reply's whitespace collapses to single spaces",
        pretty,
    )
    expect("\n" not in pretty and "\r" not in pretty, "the message is one line", pretty)
    expect("  " not in pretty, "the message holds no run of spaces left", pretty)

    # 2. The whitespace either side of the reply is trimmed.
    expect(
        padded == HANDLER + '{"message": "Bad credentials"}',
        "the reply's leading and trailing whitespace is trimmed",
        repr(padded),
    )
    expect(not padded.endswith(" "), "the message ends on a character, not a space", repr(padded))

    # 3. The cut is 300 characters of the collapsed text.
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
    print("dispatch error: one line, collapsed, trimmed and cut at 300 characters")
    return 0


if __name__ == "__main__":
    sys.exit(main())
