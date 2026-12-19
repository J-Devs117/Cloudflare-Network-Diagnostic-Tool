# Disconnecting Workers Builds: runbook for two Cloudflare accounts

Two check runs appear on most commits to `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0` — of the last twenty on `main` at the time of writing, eighteen carried both and two carried only one — and every run sampled failed within the same second it started. Nothing in this repository deploys a Worker, so the failures come from Cloudflare's Git integration, not from repo code. This runbook turns those two connections off and then proves two things: the checks stop firing, and the live Worker deployments are untouched.

It was written on 2026-12-04 from GitHub API data on this repository. No Cloudflare dashboard access was available, so every dashboard detail the documentation does not state is marked **[unconfirmed]**. It was read twice on 2026-12-07, on four commits including the register merge and then on the twelve newest `main` commits, and once more that day on the squash merge `02d4c7c`; the three reads are recorded under **Reading, 2026-12-07**, **Second read, 2026-12-07** and **Reading, 2026-12-07 (after the cron merge)** below. It was read again on 2026-12-08 on `1066517`, the tip of `main` at the time, to date each connection and to ask whether either check had ever passed; that reading is recorded under **Reading, 2026-12-08** below. It was read once more at the end of that day on `b4409bc`, the last push of 2026-12-08, recorded under **Reading, 2026-12-08 (late): `b4409bc`** below. It was read once more on the merge of that reading, `4795345`, recorded under **Reading, 2026-12-09: `4795345`** below, and then again at 12:44Z on 2026-12-09, recorded under **Reading, 2026-12-09 (later)** below, and once more on the push that merged #299, `5dfd260`, recorded under **Reading, 2026-12-09 (after #299)** below. It was read once more on the push that merged #308, `83cf9a8`, recorded under **Reading, 2026-12-09 (after #308)** below. It was read once more on the push that merged #309, `18b1189`, recorded under **Reading, 2026-12-09 (after #309)** below. It was read once more at 16:10Z on 2026-12-09, on the build that merged #278, `642f91b`, when the Builds API returned a build log for the first time in these readings, recorded under **Reading, 2026-12-09 (cause confirmed): `642f91b`** below. It was read once more at 01:47Z on 2026-12-10, on the push that merged #322, `73209eb`, recorded under **Reading, 2026-12-10 (after #322): `73209eb`** below. It was read once more on 2026-12-10, on the push that merged #324, `fa15fc7`, recorded under **Reading, 2026-12-10 (after #324): `fa15fc7`** below. It was read once more at 06:40Z on 2026-12-10, on the push that merged #330, `22c0c1b`, recorded under **Reading, 2026-12-10 (after #330): `22c0c1b`** below. It was read once more at 09:05Z on 2026-12-10, on the push that merged #333, `6846054`, recorded under **Reading, 2026-12-10 (after #333): `6846054`** below. It was read once more at 09:08Z on 2026-12-10, on the push that merged #334, `ad629db`, recorded under **Reading, 2026-12-10 (after #334): `ad629db`** below. It was read once more at 09:17Z on 2026-12-10, on the push that merged #335, `4b7c800`, recorded under **Reading, 2026-12-10 (after #335): `4b7c800`** below. It was read once more at 09:30Z on 2026-12-10, on the push that merged #337, `de382a1`, recorded under **Reading, 2026-12-10 (after #337): `de382a1`** below. It was read once more at 09:40Z on 2026-12-10, on the push that merged #331, `85207a5`, recorded under **Reading, 2026-12-10 (after #331): `85207a5`** below. It was read once more at 09:41Z on 2026-12-10, on the push that merged #320, `b4a540b`, recorded under **Reading, 2026-12-10 (after #320): `b4a540b`** below. It was read once more at 10:40Z on 2026-12-10, on the push that merged #336, `1c41627`, recorded under **Reading, 2026-12-10 (after #336): `1c41627`** below. It was read once more at 10:47Z on 2026-12-10, on the push that merged #340, `57c323b`, recorded under **Reading, 2026-12-10 (after #340): `57c323b`** below. It was read once more at 11:19Z on 2026-12-10, on the push that merged #343, `91be125`, recorded under **Reading, 2026-12-10 (after #343): `91be125`** below. It was read once more at 11:20Z on 2026-12-10, on the push that merged #341, `fedfa9e`, recorded under **Reading, 2026-12-10 (after #341): `fedfa9e`** below. It was read once more at 21:34Z on 2026-12-10, on the push that merged #348, `7807c66`, recorded under **Reading, 2026-12-10 (after #348): `7807c66`** below. It was read once more at 23:00Z on 2026-12-10, on the tip `0198291`, with the Builds API's trigger and the log of build `b60251f2…`, recorded under **Reading, 2026-12-10 (trigger config and build log): `0198291`** below. It was read once more at 23:19Z on 2026-12-10, on the push that merged #357, `a63750b`, recorded under **Reading, 2026-12-10 (after #357): `a63750b`** below. It was read once more at 04:43Z on 2026-12-12, on the merge of #379, `e22b18f`, recorded under **Reading, 2026-12-12: `e22b18f`, read at 04:43Z** below. It was read once more at 01:05Z on 2026-12-14, on the head of PR #407, `a8f3923`, recorded under **Reading, 2026-12-14: `a8f3923`, read at 01:05Z** below.

**Markers.** A detail followed by **[unconfirmed]** is dashboard chrome that Cloudflare's documentation does not state: where a button, the account switcher or a section sits, whether a dialog appears, whether there is a save step, and what a card looks like after a click. The documented parts are the menu names, the **Workers & Pages** page, **Settings**, **Builds**, the **Git Repository** card, **Manage**, **Disconnect**, and **Connect**. If an **[unconfirmed]** detail differs on your screen, follow the documented label and ignore the described position, dialog or save step.

## State of the two Workers, 2026-12-04

Worker A is serving a live API. Worker B does not answer under that account's `workers.dev` subdomain.

- `https://cloudflarediagnostictool-v1.hyrated117.workers.dev/` returns `200` with `content-type: application/json` and an endpoint index: `GET /api/health`, `POST /api/dns`, `POST /api/ssl`, `POST /api/http`, `POST /api/ai`, `GET /api/r2`, `GET /api/history`, `GET /api/kv/:key`, `POST /api/kv`, `POST /api/full`.
- `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` returns `404` with `error code: 1042`, the same response a name that does not exist gets, so that Worker is not published on this account's `workers.dev` subdomain. It still exists in its own account, because the build links name it, but its public hostname is unknown from here.
- Neither Worker name appears anywhere in this repository, so nothing in this tree calls them. Whoever uses them is outside the repository.
- A live endpoint is not proof of use. Nothing here can read Cloudflare request analytics, routes or DNS. Before deleting either Worker, read its request analytics and its route and custom-domain list in the dashboard. The disconnect below does not depend on that answer.

The readings below re-check both deployments. The newest, **Reading, 2026-12-14: `a8f3923`, read at 01:05Z**, read the two builds but not the hostnames; the hostnames were last read at 04:43Z on 2026-12-12 on `e22b18f`, under **Reading, 2026-12-12: `e22b18f`, read at 04:43Z**.

## What you are turning off

Both check runs are posted by the GitHub App **Cloudflare Workers and Pages** (app slug `cloudflare-workers-and-pages`, app id `85455`) on `push` and `pull_request`. Each run belongs to a Worker in a different Cloudflare account:

| Check run name | Cloudflare account id | Worker |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `28812e930e353da2e817e82da88582f1` | `cloudflarediagnostictool-v1` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `3ba49383db688b0be60074c7c47f473b` | `cloudflare-network-diagnostic-tool-v1-0` |

Every sampled run has `started_at` equal to `completed_at` to the second, and its check output is empty. **The build error is read now for one Worker:** the trigger's command is `npx wrangler preview`, and build `345eb07a…` stops because this tree has no Wrangler configuration carrying the `previews` block that command needs; the log is quoted under **Reading, 2026-12-14: `a8f3923`, read at 01:05Z** below. The 2026-12-09 reading quoted `npx wrangler deploy` stopping on missing static files, so the command moved and the error moved with it. The other Worker's log is still unread: a token that reads the first account answers `403` on the second. The repository's own audit reads that streak too: [`Tools/check-main-health.py`](https://github.com/hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0/blob/main/Tools/check-main-health.py), which [`.github/workflows/main-health-audit.yml`](https://github.com/hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0/blob/main/.github/workflows/main-health-audit.yml) runs on every push to `main`, every fifteen minutes and once a day at 05:13Z, names both checks with the zero-second duration each run reported, dates the streak against a seven-day deadline and, once it passes, prints an `escalate: ` line and files one issue instead of the notice; none of that fails the audit, since a check nothing requires cannot gate a merge. Whether removing the Git connection stops the app posting these checks is what Part C tests. **Enable Preview Builds** is a separate switch and is not part of this runbook: the checks on pull request heads link to `/production/builds/…`, so preview builds are not what posts them.

Two things worth knowing before you start:

- **These checks are not required.** Ruleset `27486599` on `main` requires exactly eight checks and none of them are `Workers Builds`. PR #53 merged while both were red. Nothing here blocks a merge.
- **You are disconnecting builds, not deleting Workers.** `Disconnect` removes the link between the repository and the Worker; Cloudflare states that previous deployments continue to be hosted, and no documented step deletes the Worker or its versions. Never use the Worker's own **Delete** action while following this runbook.

## Reading, 2026-12-07: the same failure on four more commits

Read again after the register merge, to see whether anything had changed. Nothing had: both Workers still fail on every commit sampled, and every build still starts and finishes within the same second.

| Commit | `cloudflarediagnostictool-v1` build, started to completed | `cloudflare-network-diagnostic-tool-v1-0` build, started to completed |
| --- | --- | --- |
| `168525c` (the register squash merge) | `a66ab9e2-0f9b-4a5d-83ed-cecf17c5ae82`, 06:55:29Z to 06:55:29Z | `e91383d4-42e9-4621-ae8a-10c7a5c754ad`, 06:55:29Z to 06:55:29Z |
| `9aac580` | `0bb77d46-aa69-42a5-b493-68ac80936130`, 04:48:57Z to 04:48:57Z | `0e835bef-d0fd-48ee-ac58-4b173380b263`, 04:48:59Z to 04:48:59Z |
| `6da3fce` | `7b94aa89-f97f-4892-b1a5-aa222b5d74a7`, 04:48:15Z to 04:48:15Z | `89441502-6cbd-40f7-9a41-6d2807c5cf06`, 04:48:15Z to 04:48:15Z |
| `c953223` | `6fc72550-7700-476e-b37d-e331892a63d4`, 02:23:04Z to 02:23:04Z | `90c850bb-f6a1-42c7-a9fc-6db2a158b5e7`, 02:23:05Z to 02:23:05Z |

In all eight runs `started_at` equals `completed_at` to the second, so GitHub records no build that lasted even a second. Two commits' pairs begin in the same second as each other — `168525c` at 06:55:29Z and `6da3fce` at 04:48:15Z — while on `9aac580` and `c953223` the second Worker's run starts two seconds and one second later. All eight are `failure`, and all eight carry `output.text: null` with `annotations_count: 0`, so the check itself says nothing about what went wrong. **[unconfirmed: the actual build error — the same tag as above, because this reading adds no log text either]**

**Why the log still is not quoted here.** Each build ID's detail link is a dashboard page under `dash.cloudflare.com`, and requesting one without a signed-in Cloudflare session returns `403`. The matching API route, `GET https://api.cloudflare.com/client/v4/accounts/<account id>/builds/builds/<build id>`, returns `400` with error `9106`, `Missing X-Auth-Key, X-Auth-Email or Authorization headers`, so it needs an API token scoped to Workers Builds for that account. Neither is available from this repository, which is why the error text stays with whoever opens the dashboard and why the checklist at the end still lists it as unanswered.

**What is not affected.** The deployments answering today are the ones that answered on 2026-12-04. `https://cloudflarediagnostictool-v1.hyrated117.workers.dev/` still returns `200` with `content-type: application/json` and the identical endpoint index — `GET /api/health`, `POST /api/dns`, `POST /api/ssl`, `POST /api/http`, `POST /api/ai`, `GET /api/r2`, `GET /api/history`, `GET /api/kv/:key`, `POST /api/kv`, `POST /api/full` — and `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` still returns `404` with `error code: 1042`. A build that fails in under a second probably never reached a deploy step, so the deployments either Worker serves probably did not change when these checks went red; only each Worker's Deployments tab can confirm that. **[unconfirmed: whether any build in either account deployed anything since 2026-12-04 — only each Worker's Deployments tab can show that]**

## Second read, 2026-12-07: a stranded run beside every failure

Read again later the same day, against the twelve newest commits on `main` (newest `57594c0`, pushed 11:51:19Z; oldest sampled `9aac580`, 04:47:46Z). The builds have not changed, and the check list is larger than the two runs the earlier readings counted: every one of those commits carries four `Workers Builds` check runs, two per Worker.

- Two are `completed` with conclusion `failure`, and in all twenty-four of them `started_at` equals `completed_at` to the second. On `57594c0`, `cloudflarediagnostictool-v1` reads 11:53:25Z to 11:53:25Z and `cloudflare-network-diagnostic-tool-v1-0` reads 11:53:18Z to 11:53:18Z; on `9aac580` they read 04:48:57Z and 04:48:59Z, each start equal to its own completion.
- Two are `in_progress` with `completed_at: null`, one per Worker per commit, and they do not finish. The pair on `9aac580` started at 04:48:32Z and was still `in_progress` seven hours later; the same pair is `in_progress` on `57594c0` too. **[unconfirmed: why each push opens a second, never-completing pair, and whether those runs ever end — the check rows show no completion time and no reason, and nothing in this repository can cancel or explain them]** These stranded runs are not among the eight checks ruleset `27486599` requires, so they do not block a merge.

A commit's status list therefore reads twenty-four check runs on most of these commits rather than the twenty a 2026-12-04 commit carried, and twenty of them are not Workers Builds, so Part C's before count taken on one of these commits reads twenty. The pass condition is unchanged: no row at all that starts with `Workers Builds:`, finished or stranded.

The deployments are also where they were. Checked at 11:56Z on 2026-12-07:

- `GET https://cloudflarediagnostictool-v1.hyrated117.workers.dev/api/health` returns `200` with `{"status":"ok","timestamp":"2026-12-07T11:56:17.974Z"}`.
- `POST https://cloudflarediagnostictool-v1.hyrated117.workers.dev/api/dns` with `{"domain":"example.com"}` returns `200` with two real A records for `example.com` (`104.20.23.154`, `172.66.147.243`), so the Worker is resolving DNS, not replaying a fixed answer.
- `POST /api/ssl` on the same Worker returns `200` with `cloudflare_proxied: true`.
- `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` still returns `404` with `error code: 1042`.

The error text behind the failures is still unconfirmed: this read adds no build log either, and the same two access limits apply (the dashboard page needs a signed-in session, the API needs a token scoped to Workers Builds). The checklist at the end still lists it as unanswered.

## Step 0: record the baseline first

Do this before changing anything, in each account, so the "untouched" check at the end is a comparison rather than a memory.

No check count is needed here: Part C reads the commit from before the disconnect itself, so the comparison comes from GitHub rather than from a number a reader wrote down. For the record, the newest commit on `main` on 2026-12-04 carried twenty check runs, two of them Workers Builds, so eighteen were not; today's tips carry more, which is why a fixed count goes stale.

1. Open the Worker in that account (steps 1 to 4 of Part A below get you there).
2. Select the **Deployments** tab.
3. In the **Active deployment** card, note the version ID and the created timestamp. Write both down verbatim. **[unconfirmed: that it is a card, and where on the tab it sits]**
4. Note how many entries are in **Version History** below it. **[unconfirmed: that Version History sits below the active deployment]**
5. Note whether the Worker has any routes or custom domains: open **Settings**, then **Domains & Routes**. Record the hostnames.
6. If the Worker serves a URL you can reach, save one response for comparison: `curl -sS -o /dev/null -w '%{http_code}\n' https://<hostname>/` and note the code.

Repeat for the second account. You now have five facts per Worker: active version ID, active deployment timestamp, version count, route list, HTTP status.

## Part A: account 28812e930e353da2e817e82da88582f1, Worker `cloudflarediagnostictool-v1`

1. Open <https://dash.cloudflare.com> and sign in.
2. Open the **account switcher** and select the account whose id ends in `582f1`. **[unconfirmed: that the switcher is at the top of the left sidebar, and that the account is listed there by name]** The dependable check is the account id in the address bar, which is the first element of the path: `https://dash.cloudflare.com/28812e930e353da2e817e82da88582f1/workers-and-pages`. **Workers & Pages** also shows the same id under **Account Details**.
3. In the left sidebar, select **Workers & Pages**.
4. In the **Workers** tab, find `cloudflarediagnostictool-v1` and select the name to open it. Confirm the page heading is that same name; if it is not, you are in the wrong account, so go back to step 2.
5. Select **Settings**.
6. In Settings, select **Builds**. **[unconfirmed: whether Builds is a tab or a list item]** Some dashboards label it **Build**; it is the same page. **[unconfirmed: which of the two labels your account shows]**
7. Find the **Git Repository** card. It should name `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0` and a production branch. That card is the cause of the failing check.
8. Select **Disconnect**. **[unconfirmed: that the button is inside the Git Repository card, beside Manage, rather than elsewhere on the page]** If a confirmation dialog appears, accept it. **[unconfirmed: that any dialog appears]**
9. Wait for the page to re-render. It should now show **Connect** and no repository name. **[unconfirmed: the card's exact appearance after disconnecting]** There is no separate save step. **[unconfirmed: that no Save button appears]**
10. Do not select anything else on that page. In particular, do not select **Delete** for the Worker.

If the page already shows **Connect** with no repository, this account has already been disconnected: skip steps 7 to 10.

## Part B: account 3ba49383db688b0be60074c7c47f473b, Worker `cloudflare-network-diagnostic-tool-v1-0`

1. Go back to <https://dash.cloudflare.com> and open the **account switcher** again. **[unconfirmed: location, as in Part A step 2]**
2. Select the other account: the one whose id ends in `f473b`. As in Part A, confirm the address bar's first path element is the account id: `https://dash.cloudflare.com/3ba49383db688b0be60074c7c47f473b/workers-and-pages`.
3. Select **Workers & Pages** in the left sidebar.
4. In the **Workers** tab, open `cloudflare-network-diagnostic-tool-v1-0`. Confirm the page heading matches before touching anything.
5. Select **Settings**, then **Builds**. **[unconfirmed: tab or list item, as in Part A step 6]**
6. Find the **Git Repository** card and confirm it names the same repository, `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0`.
7. Select **Disconnect**. **[unconfirmed: exact position on the page]** If prompted, confirm. **[unconfirmed: that any prompt appears]**
8. The page should now show **Connect** with no repository. **[unconfirmed: card state after disconnecting]**

Both connections should now be gone. The checks already posted are not retracted: a check run is attached to the commit it ran for, so `165dbff` keeps its two red entries and older commits keep whatever they already had. Only commits pushed after this point should be clean — Part C is what confirms it.

## Part C: prove the checks stop firing

These checks come from the GitHub App, not from a workflow file, so the next commit is enough evidence: no throwaway empty commit is needed. They do not always arrive at once: `d7390f8` was pushed at 03:51:34Z and its two checks appeared at 03:53:23Z and 03:53:48Z, and `e559760` waited twenty-four minutes (pushed 21:47:07Z, checks at 22:11:35Z). A commit can therefore read zero for its first half hour and still gain both checks afterwards, so treat every clean reading as provisional: re-read the same commit at least thirty minutes after its push, and judge at least two commits pushed after the disconnect before calling it done.

**In the GitHub UI**

1. Push a normal commit to `main`, or push to any branch with an open pull request.
2. Open that commit's page in the repository and select the status summary above the file list (it reads something like "17 checks passed" or "2 failing checks").
3. Confirm that no row starts with `Workers Builds:`, and that the list holds at least as many rows as a commit from before the disconnect. Zero such rows is the pass condition; two was the problem. Every remaining row should come from GitHub Actions or Supabase. An empty list is not a pass: it means GitHub has not posted the checks yet, so look again later.
4. Repeat on the pull request's checks panel, where the pass condition is the same: no `Workers Builds:` rows. The pre-disconnect baseline was different, so compare against it rather than expecting a repeat: all twelve recent PR heads carried at least one, ten carried both, and #70 and #69 carried only `cloudflarediagnostictool-v1`. The last twenty `main` commits split eighteen with both and two with one — `5fd35a8` without the network Worker, `8f6924c` without the diagnostics Worker — and in every single-check case GitHub holds exactly one Cloudflare check suite, so the second build was never posted at all. Every details link points at `/production/builds/…`, on `main` as well as on the branches, so the production build settings are what run, not preview builds. **[unconfirmed: why one Worker occasionally posts nothing — nothing in the GitHub data says, and the missing Worker varies]**

**With one command** (verified against this repository; needs `curl` and `python3`). Pass the commit to judge — a SHA, or a branch whose newest commit was pushed after the disconnect — and a commit pushed before it, whose count of checks that are not Workers Builds is what the judged commit must still reach:

```bash
REPO=hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0
AFTER=${1:?pass a commit SHA or branch pushed after you disconnected}
BEFORE=${2:?pass a commit SHA or branch pushed before you disconnected}
dir=$(mktemp -d) || exit 1
trap 'rm -rf "$dir"' EXIT
for side in after before; do
  if [ "$side" = after ]; then ref=$AFTER; else ref=$BEFORE; fi
  curl -sS -H 'Accept: application/vnd.github+json' \
    "https://api.github.com/repos/$REPO/commits/$ref/check-runs?per_page=100" \
    > "$dir/$side.json"
done
AFTER="$dir/after.json" BEFORE="$dir/before.json" python3 -c '
import json, os, sys

def read(side):
    path = os.environ[side.upper()]
    try:
        with open(path) as handle:
            raw = handle.read()
    except OSError:
        sys.exit("could not read the %s ref: the curl call wrote no answer" % side)
    try:
        answer = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit("no check runs for the %s ref: GitHub returned an error, so the SHA or branch is wrong or deleted" % side)
    if not isinstance(answer, dict) or "check_runs" not in answer:
        message = answer.get("message") if isinstance(answer, dict) else None
        sys.exit("no check runs for the %s ref: GitHub answered with %r instead of a check list" % (side, message or "no check_runs key"))
    runs = answer["check_runs"]
    total = answer.get("total_count", len(runs))
    hits = [c for c in runs if str(c.get("name", "")).startswith("Workers Builds")]
    return runs, total, hits

after_runs, after_total, after_hits = read("after")
before_runs, before_total, before_hits = read("before")
after = after_total - len(after_hits)
before = before_total - len(before_hits)
print("after: ", (after_runs[0]["head_sha"] if after_runs else "none"), "| not Workers Builds:", after)
print("before:", (before_runs[0]["head_sha"] if before_runs else "none"), "| not Workers Builds:", before)
print("workers build checks after:", len(after_hits))
for run in after_hits:
    print(" -", run["name"], run.get("conclusion"))
if after_hits:
    sys.exit("still firing: %d Workers Builds check run(s) are listed above; this is not done until they are gone" % len(after_hits))
if after_total > len(after_runs):
    sys.exit("inconclusive, not a pass: GitHub reports %d check runs and this read only the first %d, so a Workers Builds row could be on a later page." % (after_total, len(after_runs)))
if before_total > len(before_runs):
    sys.exit("inconclusive, not a pass: the before ref reports %d check runs and this read only the first %d, so the count it sets is not complete; pass a commit whose list is shorter, or read it again." % (before_total, len(before_runs)))
if before < 1:
    sys.exit("inconclusive, not a pass: the before ref lists %d check(s) that are not Workers Builds, so it sets no bar; pass a commit from before the disconnect whose checks had finished posting." % before)
if after < before:
    sys.exit("inconclusive, not a pass: only %d checks are listed that are not Workers Builds, below the %d on the before ref, so this list is not complete or a check was removed. Read this commit again later, or pass an older before ref." % (after, before))
print("pass: no Workers Builds check runs, and %d other checks are listed" % after)
'
```

GitHub resolves both refs itself: the check-runs endpoint accepts a SHA, branch or tag, and a branch resolves to its current commit. Save the block above as `part-c.sh`, and `bash part-c.sh 8824140 02d4c7c` works, as does any pair whose second ref is older than the first. On 2026-12-04 a read of the newest `main` commits, `165dbff` and `5e856cc`, printed `workers build checks: 2` before anything was disconnected.

Only the last line decides: `pass: no Workers Builds check runs, and N other checks are listed` is the one pass, and every other ending exits 1 and says why. The `before:` line above it is the count the judged commit had to reach: the before ref is what stops an empty list reading as a pass, because a commit with no check runs at all also has zero `Workers Builds:` rows, so the count alone cannot tell a check that stopped from a list GitHub has not posted yet. `inconclusive, not a pass: only … checks are listed that are not Workers Builds, below the … on the before ref` means the list is short or empty: read the same commit again later instead of treating it as clean. That message also appears when the before ref carried a check the judged commit no longer reports, so pass a before ref whose check set you expect to still be there. `inconclusive, not a pass: GitHub reports … and this read only the first …` means more than 100 check runs, so a Workers Builds row could be on a later page. `still firing: …` means at least one Workers Builds check is listed above, and the before count is not consulted. If `workers build checks` reads `1`, wait for a later commit before concluding anything: two of the last twenty `main` commits carried only one check before any change, and it was a different Worker each time. A `1` that repeats for the same Worker is the signal that its account still has a connection. The check name in the row tells you which account to revisit: `cloudflarediagnostictool-v1` is Part A, `cloudflare-network-diagnostic-tool-v1-0` is Part B. A ref that is wrong or deleted, or a before ref whose own list is incomplete, prints a one-line message and exits 1.

**The removal is not done until a new commit is clean.** After the app was removed on 2026-12-04, both checks still posted: `2d2eab0`, the push to `freebuff/actionlint-retry-window`, received both at 04:37:51Z, and `main`'s newest commit `04f0d7d` received both at 04:27:25Z and 04:27:27Z. Both still linked to `/production/builds/…` in the two accounts, so the app was still building from this repository at that point. Continue with Part D, and do not count the removal as complete until a commit pushed after it, read at least thirty minutes after its push, prints `pass: no Workers Builds check runs, and N other checks are listed`.

Two caveats so you do not misread the result:

- **Old commits keep their red checks.** `165dbff` keeps both failures, and no step here retracts them. Judge only the newest commit.
- **The disconnect does not need to be simultaneous with a push.** Run the command against whatever the newest commit is, as long as it was pushed after Part B.
- **A zero is provisional until thirty minutes have passed.** `e559760`'s checks arrived twenty-four minutes after its push, so re-read the same commit later rather than trusting the first reading.

## Part D: if the checks keep firing

Disconnecting the Git connection is normally sufficient, and it should leave the app with no build configuration for this repository. **[unconfirmed: that a disconnected Worker really has none, since the docs never describe the state it is left in]** If a check still appears, the broader fallback is to withdraw the repository from the app's installation:

1. In GitHub, select your avatar, then **Settings**.
2. In the left sidebar, select **Applications**, then **Cloudflare Workers and Pages**, then **Configure**.
3. Under **Repository access**, choose **Only select repositories**, remove `Cloudflare-Network-Diagnostic-Tool-v1.0`, then select **Save**.
4. Re-run the Part C command on the next commit.

Read this before doing it: the app is shared by Workers and Pages, and in practice by every Cloudflare account signed in through this GitHub account. **[unconfirmed: that the installation is shared across all of them]** Withdrawing the repository here affects all of them, which is why it is the fallback rather than the first move. Uninstalling the app is broader still and breaks every Cloudflare project that builds from GitHub.

## Alternative to disconnecting: build watch paths

Instead of removing the connection, you can leave it and make pushes skip the build. Workers Builds compares the files in each push against an include list and an exclude list, and if nothing matches, no build runs. Cloudflare defines that filter in terms of push events and never mentions preview builds, so read the pull request caveat below before relying on it.

1. **Workers & Pages**, select the Worker, then **Settings > Build > Build watch paths**. Cloudflare documents this path as `Settings > Build`, the same page the rest of this runbook calls **Builds**.
2. Set **Include paths** to a pattern that can never match this repository, for example `DOES-NOT-EXIST/*`, and leave **Exclude paths** empty. The default include is everything (`*`).
3. Save, then repeat in the second account, because watch paths are set per Worker. **[unconfirmed: that the dashboard accepts a pattern matching nothing, and that the button is called Save]**

**Does it stop the checks?** Mostly, and the mechanism is documented rather than inferred: Cloudflare states that when using build watch paths, only projects that trigger a build generate a check run. A skipped build posts no `Workers Builds:` check at all, so a push that matches nothing leaves the commit clean.

**It is not a guarantee, for three documented reasons.** Workers Builds bypasses path matching and builds anyway when a push carries 0 file changes, when it carries 3000 or more file changes, or when it carries 20 or more commits. Each of those builds the project anyway, so the failing check can appear again, and because this repository has no Worker configuration it should fail in the same sub-second way as today. A pattern edited later, or a path added under the include list, re-enables builds just as quietly.

**On pull requests it probably does apply.** The docs never say watch paths gate preview builds, but every check we sampled on a PR head links to `/production/builds/…`, which suggests the production build settings — the ones that carry the path filter — are what run there. **[unconfirmed: whether a filtered push to a PR branch really skips the check — untested]**

**Why disconnecting is still the better fix.** A never-matching pattern is a filter in front of a configuration that cannot build, not a removal of it. It holds only while the patterns stay wrong, the bypass rules do not fire, and both accounts are edited identically. Disconnecting removes the link, so there is nothing left to mis-trigger.

## Part E: prove the deployments are untouched

For each Worker, in its own account:

1. Go to **Workers & Pages**, open the Worker, select **Deployments**.
2. The **Active deployment** card must show the exact version ID and created timestamp you recorded in Step 0. **[unconfirmed: that the active deployment is presented as a card on this tab; the docs name "Active Deployment" but never say where it sits]** A moved timestamp would suggest a build deployed something.
3. **Version History** must have the same number of entries as Step 0. **[unconfirmed: that Version History is on this tab, and where]** Disconnecting should create no version. **[unconfirmed: that the disconnect action creates no version — the docs do not say either way]**
4. Scan the list for any deployment created after your disconnect that cites a commit SHA. There should be none.
5. Open **Settings**, then **Domains & Routes**, and confirm the same hostnames as Step 0.
6. If the Worker serves a URL, repeat the Step 0 `curl`. The status code should match.
7. Optionally, select **View build history** at the bottom of the Deployments tab. The old builds and their logs are still listed; Cloudflare keeps builds and logs for 90 days after they finish.

What the disconnect leaves alone: versions, deployments, the active deployment, routes, custom domains, environment variables, secrets, bindings (KV, D1, R2, Durable Objects), cron triggers and queue consumers. **[unconfirmed: that this list is complete and untouched — the docs only state that previous deployments stay hosted]** Cloudflare states directly that removing GitHub access disables new builds while previous deployments continue to be hosted, and nothing in the disconnect flow deletes a Worker. The docs do not say whether the stored build settings survive a disconnect, so do not assume they are cleared: check the Builds page before reconnecting.

## Part F: reconnecting later

If a Worker ever needs Git builds again: **Settings** then **Builds** then **Connect**, choose the GitHub account and repository, pick the production branch, supply a build command and deploy command, and save. The next push builds; earlier commits are not built retroactively. Because this repository has no Wrangler configuration and no Worker source to build, reconnecting as things stand should reproduce the same failing check. A real Worker project would have to exist first.

## Short version

In account `28812e93…582f1`, open `cloudflarediagnostictool-v1`, then **Settings**, then **Builds**, then **Disconnect**. In account `3ba49383…f473b`, do the same on `cloudflare-network-diagnostic-tool-v1-0`. Then run the Part C command against the next commit and a commit from before the disconnect: `pass: no Workers Builds check runs, and N other checks are listed`. Finally confirm each Worker's Deployments tab still shows the version ID and timestamp you recorded before you started.

## Appendix: clear the [unconfirmed] tags in one pass

Every tag in this runbook, grouped by the page that answers it, so one signed-in session settles all of them. Tick a box when the dashboard matches the text; where it does not, follow the documented label and leave the tick off.

**The account switcher, in both accounts**

- [ ] It sits at the top of the left sidebar and lists accounts by name. *Part A step 2, Part B step 1*

**Worker, then Settings, then Builds or Build**

- [ ] Whether **Builds** is a tab or a list item, and whether your account labels it **Builds** or **Build**. *Part A step 6, Part B step 5*
- [ ] That **Disconnect** sits inside the **Git Repository** card, near **Manage**. *Part A step 8, Part B step 7*
- [ ] Whether a confirmation dialog appears when you select it. *Part A step 8, Part B step 7*
- [ ] That the card then shows **Connect** with no repository, and no Save button appears. *Part A step 9, Part B step 8*

**Worker, then Deployments**

- [ ] That **Active deployment** is a card on this tab, and where it sits. *Step 0 item 3, Part E step 2*
- [ ] That **Version History** is on this tab, below it. *Step 0 item 4, Part E step 3*
- [ ] Whether disconnecting creates a version. *Part E step 3*
- [ ] Whether the leave-alone list is complete and untouched: versions, deployments, routes, custom domains, environment variables, secrets, bindings, cron triggers, queue consumers. *Part E paragraph*

**Worker, then Settings, then Build, then Build watch paths** (only if you take that route)

- [ ] That a pattern matching nothing is accepted, and that the button is **Save**. *Watch-paths step 3*
- [ ] Whether a filtered push to a PR branch really skips the check. *Watch-paths pull request caveat*

**GitHub, then Settings, then Applications, then Cloudflare Workers and Pages**

- [ ] Whether the installation is shared by every Cloudflare account signed in through this GitHub account. *Part D*

**Not answerable from the dashboard pages above**

- [x] The actual build error behind the sub-second failure, for `cloudflarediagnostictool-v1`: the deploy command `npx wrangler preview` stops with `Your Wrangler configuration is missing a previews block to run this command`, from the Builds API log of build `345eb07a…`; the 2026-12-09 read of build `8581a469…` had `npx wrangler deploy` stop on missing static files. *What you are turning off, Reading, 2026-12-14*
- [ ] The actual build error behind the sub-second failure, for `cloudflare-network-diagnostic-tool-v1-0`: only its account's build log holds it, and the token here answers `403` there, as it did for build `5c8ae96d…` on 2026-12-14. *What you are turning off*
- [ ] Whether reconnecting later reproduces the same failure. *Part F*

## Part G: delete the two triggers with the Builds API

The dashboard is one route to the two triggers; the Builds API is the other, and it is the one a session without a browser can take. Each build trigger *is* the repository connection: it is the thing **Disconnect** removes, and it belongs to the account that owns the Worker, so this is two calls with two different credentials at most — one token with **Workers CI Write** on both accounts is enough, and a token made for one account does nothing in the other.

Nothing in this repository holds such a token, and the `GET` this runbook already quotes proves the absence: `/builds/builds/<build id>` answers `400` with error `9106`, `Missing X-Auth-Key, X-Auth-Email or Authorization headers`. Every call below is `https://api.cloudflare.com/client/v4` with `Authorization: Bearer <API_TOKEN>`, and every one of them changes an account — read each answer before the next call.

1. **Find the trigger UUID.** The dependable way is a build this repository already ran: `GET /accounts/<account id>/builds/builds/<build id>` returns the build with its `trigger`, and that trigger's `trigger_uuid` is the one to delete. The build id is the `external_id` on a `Workers Builds:` check run, which `GET /repos/hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0/commits/<sha>/check-runs` lists beside the name that says which account to ask. The listing route is `GET /accounts/<account id>/builds/workers/<external_script_id>/triggers`; the path takes the `external_script_id`, not the Worker's display name — taking it from the build's `trigger` is what keeps those two from being confused. **[unconfirmed: that a trigger can be listed by the Worker's display name, and whether a Worker with no trigger answers `404` or an empty list]**
2. **Read it before deleting it.** The build's `trigger.repo_connection` carries `provider_account_name` and `repo_name`; the listing route's triggers carry the same `repo_connection.repo_name`, with their `trigger_name` and `external_script_id`. If the repository named is not `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0`, stop: that trigger builds something else, and deleting it takes that project's build away.
3. **Delete it.** `DELETE /accounts/<account id>/builds/triggers/<trigger_uuid>` — "Delete a trigger and cancel its unfinished builds". Cloudflare documents this as the API's own route to the state Disconnect leaves: the repository link is gone, so the app has nothing to build from this repository and posts no `Workers Builds:` check on the next push. It does not delete the Worker, its versions or its deployments, and Part E is what confirms that they are where they were. **[unconfirmed: that deleting a trigger leaves the builds and their 90-day logs in place — the endpoint's page describes the trigger, not the builds it produced]**
4. **Repeat in the second account**, with its own account id and a token for that account, then run Part C against the next commit. The pass condition is unchanged: no row at all that starts with `Workers Builds:`.

The two routes are not quite the same state. A dashboard **Disconnect** leaves the Worker's other build settings on the page, so Part F's reconnect can reuse them; a deleted trigger is gone, and reconnecting creates a different trigger with a new UUID. **[unconfirmed: that Disconnect keeps the build settings — the docs say a reconnect picks a repository again, and never say what the deleted trigger leaves behind]** Neither route retracts a check already posted, so judge a commit pushed after it, thirty minutes after its push.

### Commands

Use a Cloudflare API token with the **Workers CI Write** permission for both account IDs. Keep the token in an environment variable.

```bash
read -r -s CLOUDFLARE_API_TOKEN
export CLOUDFLARE_API_TOKEN
BASE=https://api.cloudflare.com/client/v4
```

The list route takes the Worker tag (`external_script_id`), not the Worker name.

#### Account 1: `cloudflarediagnostictool-v1`

Known Worker tag: `940901e74eab4d348a2d604e90ae86c5`

```bash
curl -sS \
  "$BASE/accounts/28812e930e353da2e817e82da88582f1/builds/workers/940901e74eab4d348a2d604e90ae86c5/triggers" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" |
  jq '.result[] | {
    trigger_uuid,
    trigger_name,
    external_script_id,
    repo_name: .repo_connection.repo_name
  }'
```

Check that `repo_name` is `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0` before you delete. Stop if it is not. The known trigger is `f7d06bd0-b523-4d65-a012-161ea34b750d`. Delete that trigger only after the repository name matches:

```bash
curl -sS -X DELETE \
  "$BASE/accounts/28812e930e353da2e817e82da88582f1/builds/triggers/f7d06bd0-b523-4d65-a012-161ea34b750d" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN"
```

#### Account 2: `cloudflare-network-diagnostic-tool-v1-0`

The Worker tag is not known. Get it from the old build `d9a578d9-07f8-4639-8d6d-1c931547a130`, save the tag, and list its triggers:

```bash
TAG2=$(curl -sS \
  "$BASE/accounts/3ba49383db688b0be60074c7c47f473b/builds/builds/d9a578d9-07f8-4639-8d6d-1c931547a130" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" |
  jq -r '.result.trigger.external_script_id')

curl -sS \
  "$BASE/accounts/3ba49383db688b0be60074c7c47f473b/builds/workers/$TAG2/triggers" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" |
  jq '.result[] | {
    trigger_uuid,
    trigger_name,
    external_script_id,
    repo_name: .repo_connection.repo_name
  }'
```

Check that `repo_name` is `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0` before you delete. Stop if it is not. Then delete the UUID shown in that list:

```bash
curl -sS -X DELETE \
  "$BASE/accounts/3ba49383db688b0be60074c7c47f473b/builds/triggers/<TRIGGER_UUID_FROM_LIST>" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN"
```

#### Verify both triggers are gone

Run both list calls again. Each should return an empty `result` array:

```bash
curl -sS \
  "$BASE/accounts/28812e930e353da2e817e82da88582f1/builds/workers/940901e74eab4d348a2d604e90ae86c5/triggers" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" |
  jq '.result'

curl -sS \
  "$BASE/accounts/3ba49383db688b0be60074c7c47f473b/builds/workers/$TAG2/triggers" \
  -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" |
  jq '.result'
```

The delete endpoint removes only the trigger and cancels unfinished builds. It does not delete either Worker. Do not call the delete-Worker endpoint.

## Reading, 2026-12-07 (after the cron merge): `02d4c7c`

Read again on the newest commit on `main`, `02d4c7c` — the squash merge of PR #249, pushed at 14:02Z — after the cron change landed. Neither connection has moved, and this commit's Workers Builds list is the two runs and nothing else:

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `c1397485-2d01-4a5d-bc16-c46f869ebc11`, 14:03:18Z to 14:03:18Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `af0ac5e7-7f64-452e-8559-78b32902fb0d`, 14:04:06Z to 14:04:06Z | `failure` |

Both start and finish in the same second, both carry `output.text: null` with `annotations_count: 0`, and each answers to the check suite of the app `85455`, so neither check says why it failed. The commit carries twenty check runs in all: these two and eighteen that are not Workers Builds — the before count Part C reads from this commit — and the check suite behind each of the two is the Cloudflare app's. The stranded `in_progress` pair the second read saw is not on this commit, which is why the count is twenty here and twenty-four there. **[unconfirmed: whether the app stop posting the second, never-completing pair or those runs were cleaned up — nothing in the check rows says which]**

The deployments were not re-read for this entry; the last read of them is the 11:56Z one under **Second read, 2026-12-07**.

## Reading, 2026-12-08: neither check has ever succeeded

Read on 2026-12-08 against `1066517`, the tip of `main` at the time — the squash merge of PR #272, pushed at 15:42Z — to answer two questions the earlier readings left open: when each connection began, and whether either check has ever passed. Both are five days old, and neither has passed once. `main` has since moved to `5fea12a`, the squash merge of PR #274 pushed at 16:53Z after this reading, so the commit read here is no longer the tip; the builds below are its own.

| Check run | First commit carrying it | Committed | That commit's build, started to completed | Conclusion |
| --- | --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `196d9cd` | 2026-12-03 11:51:09Z | `7fa1d3e7-851e-42ee-8c13-ee91c670dd99`, 11:53:07Z to 11:53:07Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `e1fe8a0` | 2026-12-03 12:59:33Z | `2182b96a-6ef3-4e52-bf50-f01a6af3c988`, 13:00:21Z to 13:00:21Z | `failure` |

The two connections were made about an hour apart on 2026-12-03: the first check sits on a commit pushed at 11:51Z, with its build at 11:53Z, and the second on a commit pushed at 12:59Z, with its build at 13:00Z. Nothing earlier carries either check — the first commit, ten more sampled across the five months before, and `99ea9d0`, the last commit that carries neither, are all clean of it — so both connections were created that day rather than inherited.

**Neither check has ever succeeded.** Every run on every commit examined is `failure`: the 27 consecutive commits from `196d9cd` to `716b1b1`, seven more spread across the four days that follow, and this reading's commit, whose two builds are in the table below. The checks are five days old and every commit they exist on is red, so this is not a regression in the code: it predates #267, #270, #271 and #272, and the commits it fails on include documentation-only ones.

| Check run | Build on `1066517` | Started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `793abd85-06a9-4411-bcab-d0951d6719dc` | 15:44:43Z to 15:44:43Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `2b9c699b-d507-4871-b9bc-f66b18d98ea6` | 15:44:25Z to 15:44:25Z | `failure` |

**No commit on any ref holds a Wrangler configuration.** `git grep -Il wrangler` over all 909 commits reachable from every ref at this reading returns nothing, and `git log --all --diff-filter=A` finds no `.toml`, `.jsonc` or `wrangler.json` file ever added, so no branch has ever carried one. Nor is there an entry point a configuration could name: `server/index.js` is a JSON-RPC server on stdio that exports a `DiagnosticServer` class, `installers/cli.js` writes installer files, and both `package.json` files are private, with no deploy script and no Wrangler dependency. The default deploy command, `npx wrangler deploy`, has nothing to resolve in this tree, so no build of it can succeed whatever the commit changes.

Which step refuses it — a missing configuration, a stale build token or a repository fetch — is still only in each account's build log. An unauthenticated `GET https://api.cloudflare.com/client/v4/accounts/<account id>/builds/builds/<build id>` on today's two builds answers `400` with error `9106`, the same refusal the earlier readings recorded, so nothing new reaches this repository. **[unconfirmed: the actual build error — unchanged, because GitHub carries no log text for either check]** Worker A still answers `200` with `application/json` and the same endpoint index at `https://cloudflarediagnostictool-v1.hyrated117.workers.dev/`, and Worker B still answers `404` with `error code: 1042`, so neither of those builds is shown to have deployed anything; their logs were not read.

## Reading, 2026-12-08 (late): `b4409bc`

Read on the last push of 2026-12-08 — `b4409bc`, the squash merge of PR #288, committed at 23:51:11Z — to date the two builds the state section above still describes from 2026-12-04, and to check the live hostnames again. Nothing moved: both connections still fire, both builds still finish in the second they start, and the two deployments answer as they did on 2026-12-07.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `0de3255e-6362-43ca-8373-865b58ff62ba`, 23:51:48Z to 23:51:48Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `26eca465-39e6-497d-9262-12bdffdf062a`, 23:51:50Z to 23:51:50Z | `failure` |

Both rows come from app `85455` and share one check suite, `130276588922`, and each details link still points at that account's `/production/builds/…` page. Both carry `output.text: null` with `annotations_count: 0`, and the annotations route for each build ID answers `404`, so GitHub holds no annotation to read either. The stranded pair is here as well: one `in_progress` run per Worker, `completed_at: null`, started at 23:51:23Z for `cloudflarediagnostictool-v1` and 23:51:26Z for the network Worker, both still `in_progress` when the check list was read at 02:37Z, two hours and forty-five minutes later.

**The stranded pairs are not only Cloudflare's.** The same commit carries three `Supabase Preview` rows — one `success`, 23:51:43Z to 23:51:51Z, and two `in_progress` with `completed_at: null`, started at 23:51:15Z and 23:51:43Z. The commit's list is therefore twenty-six check runs: four Workers Builds and twenty-two that are not, of which nineteen are green and three are Supabase's. Twenty-two is not the twenty-four of the 2026-12-07 commits, which is why Part C reads a commit from before the disconnect instead of a floor someone counted: the judged commit must reach the before commit's count of checks that are not Workers Builds, whatever that count is on the day.

The live hostnames were read at 02:37Z, about two hours and forty-five minutes after this push, in the same session as this reading:

- `GET https://cloudflarediagnostictool-v1.hyrated117.workers.dev/` returns `200` with `content-type: application/json` and the same endpoint index under the name `Cloudflare Diagnostic Tool v1`: `GET /api/health`, `POST /api/dns`, `POST /api/ssl`, `POST /api/http`, `POST /api/ai`, `GET /api/r2`, `GET /api/history`, `GET /api/kv/:key`, `POST /api/kv`, `POST /api/full`.
- `GET /api/health` on the same Worker returns `200` with `{"status":"ok","timestamp":"2026-12-09T02:37:22.648Z"}`.
- `POST /api/dns` with `{"domain":"example.com"}` returns `200` with the same two A records (`104.20.23.154`, `172.66.147.243`) and `time_ms: 2`.
- `POST /api/ssl` with the same body returns `200` with `status_code: 200`, `cloudflare_proxied: true`, `tls_version: "unknown"` and `time_ms: 10`.
- `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` still returns `404` in `text/plain` with `error code: 1042`.

The build times above are 2026-12-08 UTC; the check list and the endpoint reads were taken after midnight, at 02:37Z on 2026-12-09 UTC. The error behind the sub-second failures is still unconfirmed, because this reading adds no log text: the same two access limits hold, and the checklist still lists it as unanswered.

## Reading, 2026-12-09: `4795345`

Read on the push run of `4795345` — the squash merge of PR #293, the commit that landed the 2026-12-08 (late) reading above, pushed at 03:04:35Z — to see whether either connection moved when that change merged. Neither did: each build still fails in the second it starts, and a second row per Worker is still stranded `in_progress`.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `5931ea6b-51d0-4a45-a9e1-5f2a3b94b27f`, 03:05:14Z to 03:05:14Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `f0f22384-bf19-404f-8f76-877357ae5759`, 03:05:09Z to 03:05:09Z | `failure` |

Both rows come from app `85455` and share one check suite, `130348008152`, and both carry `output.text: null` with `annotations_count: 0`, so neither check says why it failed. The two builds do not begin in the same second as each other here — 03:05:09Z for the network Worker and 03:05:14Z for `cloudflarediagnostictool-v1` — so the rule the earlier readings hold is each row's own start equal to its own finish, and this pair starts five seconds apart.

The stranded pair is here too: one `in_progress` run per Worker, `completed_at: null`, both started at 03:04:47Z — before either finished row began — and both still `in_progress` when the check list was read at 03:07Z, about two and a half minutes later.

**The stranded rows are not only Cloudflare's either.** This commit carries three `Supabase Preview` rows — one `success`, 03:05:03Z to 03:05:11Z, and two `in_progress` with `completed_at: null`, started at 03:04:35Z and 03:05:03Z. The commit's list is therefore twenty-five check runs: four Workers Builds and twenty-one that are not, of which nineteen are green and two are Supabase's stranded rows. Twenty-one is one fewer than the twenty-two `b4409bc` carried a few hours earlier, which is the count moving again: Part C reads the commit from before the disconnect rather than any number written here.

**Everything else on the commit is green.** All eight workflow runs on `4795345` completed with conclusion `success` — CI, CodeQL Advanced, Security Scan, Pin audit, Pin review, Ruleset audit, Verify release audit and Main health — and CI was the last to finish, still `in_progress` at 03:04:54Z and done before 03:07Z. The eight checks ruleset `27486599` requires are among the green rows, as is **Required checks on the tip of main are not red**, so the two red Workers Builds rows block nothing and did not block this merge.

The live hostnames were not re-read for this entry; the last read of them is the 02:37Z one under **Reading, 2026-12-08 (late): `b4409bc`** above. The error behind the sub-second failures is still unconfirmed, since this reading adds no log text either, and the checklist still lists it as unanswered.

## Reading, 2026-12-09 (later): `4795345`, read at 12:44Z

Read again at 12:43Z and 12:44Z on 2026-12-09, about nine hours and forty minutes after the push above, to see whether the stranded rows had ended and whether either deployment had moved. Neither had: the two builds on the tip are the same two, and the rows left `in_progress` at 03:07Z are still `in_progress`.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `5931ea6b-51d0-4a45-a9e1-5f2a3b94b27f`, 03:05:14Z to 03:05:14Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `f0f22384-bf19-404f-8f76-877357ae5759`, 03:05:09Z to 03:05:09Z | `failure` |

**The stranded rows do not end.** The two `in_progress` rows on `4795345` — both started at 03:04:47Z, one per Worker — still read `completed_at: null` at 12:44Z, nine hours and thirty-nine minutes later, so the second row of each push is not a build that finishes late: nothing has finished it yet. The `Supabase Preview` row that started at 03:05:03Z reads the same way at that hour.

**The next push fired both connections as well.** `1a01cf7`, the commit that carries the reading above, was pushed to its branch at 03:33Z, and both checks appear on it with a build of their own:

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `7ef58b3e-7938-423b-a888-bc9c50a6f16e`, 03:34:19Z to 03:34:19Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `24db0f58-d6bc-4001-a912-8e9b31dd9899`, 03:34:05Z to 03:34:05Z | `failure` |

Both come from app `85455`, share check suite `130357673599`, and carry `output.text: null` with `annotations_count: 0`. Each also has a second row that started before its finished row — 03:33:45Z for `cloudflarediagnostictool-v1` and 03:33:41Z for the network Worker — and both of those read `in_progress` with `completed_at: null` at 12:44Z, about nine hours after they began. The commit therefore carries the four-row shape the earlier readings found: the finished pair, then the stranded pair.

The live hostnames were read at 12:43Z:

- `https://cloudflarediagnostictool-v1.hyrated117.workers.dev/` returns `200` with `content-type: application/json` and the same endpoint index under the name `Cloudflare Diagnostic Tool v1`.
- `GET /api/health` on the same Worker returns `200` with `{"status":"ok","timestamp":"2026-12-09T12:43:22.971Z"}`.
- `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` still returns `404` in `text/plain` with `error code: 1042`.

The error behind the sub-second failures stays unconfirmed: a dashboard build page still needs a signed-in session, and the Builds API route still answers `400` with error `9106` for a build, so this reading adds no log text either and the checklist still lists it as unanswered.

## Reading, 2026-12-09 (after #299): `5dfd260`, read at 14:33Z

Read at 14:32Z and 14:33Z on 2026-12-09, on `5dfd260` — the squash merge of PR #299, the
commit that landed the 12:44Z reading above, pushed at 14:28Z — to see what the two
connections do when that merge lands. Both fired again, and both failed in the second they
started.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `35caf521-e34f-4f09-b04e-d5ea127ca0c9`, 14:29:30Z to 14:29:30Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `a340ae88-1037-43a5-add1-f9accfae8e60`, 14:29:35Z to 14:29:35Z | `failure` |

Both rows come from app `85455` and share one check suite, `130634478136`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts five seconds apart, as the 03:05Z
pair did, so the rule stays each row's own start equal to its own finish.

The stranded pair is here too: one `in_progress` row per Worker, `completed_at: null`, both
started at 14:29:08Z — before either finished row began — and both still `in_progress` when
the list was read at 14:33Z, four minutes later. Each stranded row names the same build ID as
its finished row.

**Everything else required is green.** All eight checks ruleset `27486599` requires completed
with conclusion `success` between 14:29:03Z and 14:31:13Z, so the two red rows blocked
nothing and did not block this merge. This reading queried the two Workers Builds names and
those eight checks, not the commit's whole list, so it does not count the rows that are
neither.

The live hostnames were read at 14:32Z, about three minutes after the push:

- `https://cloudflarediagnostictool-v1.hyrated117.workers.dev/` returns `200` with
  `content-type: application/json` and the same endpoint index under the name
  `Cloudflare Diagnostic Tool v1`.
- `GET /api/health` on the same Worker returns `200` with
  `{"status":"ok","timestamp":"2026-12-09T14:32:57.626Z"}`.
- `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` still returns
  `404` in `text/plain` with `error code: 1042`.

The error behind the sub-second failures stays unconfirmed: a dashboard build page still
needs a signed-in session, and the Builds API route still answers `400` with error `9106` for
this reading's first build, so this reading adds no log text either and the checklist still
lists it as unanswered.

## Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z

Read at 15:26Z on 2026-12-09, on `83cf9a8` — the squash merge of PR #308, the commit that
landed the 14:33Z reading above — to see what the two connections do when that merge lands.
Both fired again, and both failed in the second they started.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `9b2a620b-4214-4797-a660-63bcaac1271b`, 15:03:33Z to 15:03:33Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `c669c915-c362-4741-bdb5-d19d8cab17cc`, 15:03:36Z to 15:03:36Z | `failure` |

Both rows come from app `85455` and share one check suite, and both carry `output.text: null`
with `annotations_count: 0`, so neither check says why it failed. Their `output.summary` names
the build and its `/production/builds/…` page, and that summary is where the two build IDs
above come from. This commit carries no second, stranded row: the list holds exactly these two
`Workers Builds` rows, and both are `completed`, not the four-row shape the earlier readings
found.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 15:03:03Z to 15:04:38Z |
| `Validate (Node 18, Python 3.8)` | 15:03:02Z to 15:04:56Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 15:03:03Z to 15:03:43Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 15:03:02Z to 15:03:42Z |
| `Validate release package` | 15:03:03Z to 15:03:21Z |
| `Validate Windows installers` | 15:03:23Z to 15:04:35Z |
| `Lint workflows and shell` | 15:03:03Z to 15:03:12Z |
| `Audit the pins a pull request changes` | 15:03:02Z to 15:03:07Z |

The commit's other checks were green too: the three CodeQL `Analyze` jobs, both dependency
audits, the alert register, the pin audit, the release audit, the main-health check and the
ruleset check, and `Supabase Preview` passed as well. This reading queried the commit's whole
check list — `statusCheckRollup` returned 21 rows and none was `in_progress` — so it covers
every row, not only the two Workers Builds names and the eight required checks.

The live hostnames were read at 15:26Z, about twenty minutes after the push:

- `https://cloudflarediagnostictool-v1.hyrated117.workers.dev/` returns `200` with
  `content-type: application/json` and the same endpoint index under the name
  `Cloudflare Diagnostic Tool v1`.
- `GET /api/health` on the same Worker returns `200` with
  `{"status":"ok","timestamp":"2026-12-09T14:32:57.626Z"}` — the timestamp the 14:32Z read
  got, so this read added no new time to that body.
- `https://cloudflare-network-diagnostic-tool-v1-0.hyrated117.workers.dev/` still returns
  `404` in `text/plain` with `error code: 1042`.

The error behind the sub-second failures stays unconfirmed: a dashboard build page still
needs a signed-in session, and the Builds API route still answers `400` with error `9106` for
this reading's first build, so this reading adds no log text either and the checklist still
lists it as unanswered.

## Reading, 2026-12-09 (after #309): `18b1189`, read at 15:53Z

Read at 15:53Z on 2026-12-09, on `18b1189` — the squash merge of PR #309, the commit that
landed the 14:33Z reading above — to see what the two connections do when that merge lands.
Both fired again, and both failed in the second they started.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `1efd062e-8eb3-43e5-9c79-e1d3cb1f247f`, 15:48:15Z to 15:48:15Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `99470945-9d59-487c-95c2-6d65653e3c13`, 15:48:17Z to 15:48:17Z | `failure` |

Both rows come from app `85455` and share one check suite, `130679802936`, and both carry
`output.text: null`, so neither check says why it failed. Their `output.summary` names the
build and its `/production/builds/…` page, and that summary is where the two build IDs above
come from. The pair starts two seconds apart, so the rule stays each row's own start equal to
its own finish.

The stranded pair is here too: one `in_progress` row per Worker, `completed_at: null`, both
started at 15:47:49Z — before either finished row began — and both still `in_progress` when
the list was read at 15:53Z, five minutes later. Each stranded row names the same build ID as
its finished row.

**Everything else is green.** All eight checks ruleset `27486599` requires completed with
conclusion `success` between 15:47:27Z and 15:49:34Z, and the commit's whole list holds
twenty-one rows, of which only these two are not `success`. The two red rows therefore blocked
nothing.

The error behind the sub-second failures stays unconfirmed: a dashboard build page still
needs a signed-in session, and the Builds API route still answers `400` with error `9106` for
a build, so this reading adds no log text either and the checklist still lists it as
unanswered.

## Reading, 2026-12-09 (cause confirmed): `642f91b`

Read at 16:10Z on 2026-12-09, on `642f91b` — the squash merge of PR #278, pushed at
14:35Z — when the Builds API returned a build log for the first time in these readings.
Every earlier entry ends by calling the build error unconfirmed. It is confirmed now for
`cloudflarediagnostictool-v1`, and the log shows as well that the zero-second check row is
not a build that never ran.

| Check run | Build, started to completed | Conclusion |
| --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `8581a469-366b-4ec8-9630-b3a730435a56`, 14:35:52Z to 14:35:52Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `872c7088-b197-4b3a-9e88-83c34ce7c3d1`, 14:35:53Z to 14:35:53Z | `failure` |

Both rows come from app `85455`, share one check suite, `130637977066`, and each carries
`output.text: null` with `annotations_count: 0`. Their `output.summary` names the build and
its `/production/builds/…` page, and that summary is where the two build IDs above come from.

**The build ran for forty-five seconds.** The log of `8581a469…` records four phases, and
each one ends where the next begins:

| Phase | Started | Ended |
| --- | --- | --- |
| `initializing` | 14:35:07.292Z | 14:35:26.550Z |
| `cloning` | 14:35:26.550Z | 14:35:28.031Z |
| `installing_tools_and_deps` | 14:35:28.031Z | 14:35:28.265Z |
| `deploying` | 14:35:28.265Z | 14:35:51.806Z |

**The check's start equals its finish because the check is posted when the build ends.** The
build begins at 14:35:07Z. Its deploy phase ends at 14:35:51Z, and the row's `started_at` and
`completed_at` both read 14:35:52Z — the next second, and forty-five seconds after the build
began. GitHub therefore stores one moment at both ends and reports no duration, while the
account's log holds the whole run. A reader who judges the row alone sees a failure inside a
second and no reason for it, which is the shape every earlier entry describes. **[unconfirmed:
whether the app holds the row unposted until the build ends or posts it then with both stamps
set alike — the row and the log together show what is stored, not which of the two it does]**

**The deploy command stops on a tree with no static files.** The log reads, in order:

```
Executing user deploy command: npx wrangler deploy
npm warn exec The following package was not found and will be installed: wrangler@4.172.1
 ⛅️ wrangler 4.172.1
✘ [ERROR] Could not detect a directory containing static files (e.g. html, css and js) for the project
Failed: error occurred while running deploy command
```

`npx wrangler deploy` is the trigger's own deploy command — the log calls it the user deploy
command, and this tree sets none — and it runs for about twenty-two seconds inside the
deploy phase before it refuses the tree. Wrangler 4.172.1 looks for a directory of static
files to upload, finds none, and the build fails. That is the whole cause. The 2026-12-08
reading reached the same place from the tree alone — no Wrangler configuration on any ref,
both `package.json` files private, no deploy script — and could not name the step; the log
names it now. Build `8581a469…` deployed nothing, because the deploy stops before an upload.

**The second account's log is still unread.** Build `872c7088…` belongs to
`3ba49383db688b0be60074c7c47f473b`, and the only token available here answers `403`
`Authentication error` (code `10000`) for that account, so its log was not read. That Worker
builds the same repository with the same default deploy command, so the same error is
likely, but it stays unverified. **[unconfirmed: the `cloudflare-network-diagnostic-tool-v1-0`
build's own error text]**

**This does not change the fix.** Disconnecting the repository in both accounts, Part A and
Part B, or deleting the two triggers, Part G, is still what stops the checks. No build
configuration belongs in this tree: one added to satisfy the deploy would let the next push
publish whatever it found over the Worker that answers today. The error also answers one
item in the Appendix's open list, which now records it for this Worker and leaves the other
account's open.

## Reading, 2026-12-10 (after #322): `73209eb`, read at 01:47Z

Read at 01:47Z on 2026-12-10, on `73209eb` — the squash merge of PR #322, the commit that
landed the pin tool, pushed at 01:41Z — to see what the two connections do when that merge
lands. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `148825374477` | `54a0f8d5-b2f7-4c43-8f0a-7a9870b17432`, 01:42:14Z to 01:42:14Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `148825414277` | `d9a578d9-07f8-4639-8d6d-1c931547a130`, 01:42:19Z to 01:42:19Z | `failure` |

Both rows come from app `85455` and share one check suite, `130977089492`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts five seconds apart, so the rule
stays each row's own start equal to its own finish. This commit carries no second, stranded
row: the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 01:41:43Z to 01:43:07Z |
| `Validate (Node 18, Python 3.8)` | 01:41:43Z to 01:43:48Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 01:41:43Z to 01:42:21Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 01:41:43Z to 01:42:29Z |
| `Validate release package` | 01:41:43Z to 01:41:53Z |
| `Validate Windows installers` | 01:41:56Z to 01:42:56Z |
| `Lint workflows and shell` | 01:41:43Z to 01:41:48Z |
| `Audit the pins a pull request changes` | 01:41:43Z to 01:41:48Z |

The commit's whole list holds twenty-one rows, and only the two Workers Builds rows are not
`success`. **Required checks on the tip of main are not red** and **Required checks match the
ruleset** passed too, so the two red rows blocked nothing and did not block this merge. This
reading queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #324): `fa15fc7`, read at 06:34Z

Read at 06:34Z on 2026-12-10, on `fa15fc7` — the squash merge of PR #324, the commit that
recorded the 01:47Z reading and pinned revision 51, pushed at 05:50Z — to see what the two
connections do when that merge lands. Both fired again, and both failed in the second they
started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `148934355542` | `ca47bddd-ec50-4e94-8196-f215fd929c4f`, 05:52:10Z to 05:52:10Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `148934439669` | `bea078bc-57b0-4ce4-ba49-0ca071681712`, 05:52:22Z to 05:52:22Z | `failure` |

Both rows come from app `85455` and share one check suite, `131062598888`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts twelve seconds apart, so the rule
stays each row's own start equal to its own finish.

The stranded pair is here too: one `in_progress` row per Worker, `completed_at: null`, the
first started at 05:51:47Z and the second at 05:51:51Z — before either finished row began —
and both still `in_progress` when the list was read, some thirty minutes later. Each
stranded row names the same build ID as its finished row. Unlike the 01:47Z reading, whose
list held exactly two rows, this commit carries both pairs.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 05:51:05Z to 05:52:18Z |
| `Validate (Node 18, Python 3.8)` | 05:51:03Z to 05:53:19Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 05:51:05Z to 05:51:42Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 05:51:09Z to 05:52:11Z |
| `Validate release package` | 05:50:57Z to 05:51:09Z |
| `Validate Windows installers` | 05:51:11Z to 05:52:05Z |
| `Lint workflows and shell` | 05:50:57Z to 05:51:02Z |
| `Audit the pins a pull request changes` | 05:50:57Z to 05:51:04Z |

The commit's whole list holds twenty-eight rows. Apart from the four Workers Builds rows, it
holds the eight required checks above, five Supabase Preview rows (two `success` and three
stranded `in_progress`), three CodeQL `Analyze` jobs, five audits — of the alert register,
of both Node.js dependency trees, of the pinned actions and images, and of the published
releases — and **Required checks match the ruleset**, all `success`. It also holds two runs
of **Required checks on the tip of main are not red**: the push's own, 05:50:57Z to
05:51:29Z, and the fifteen-minute audit's, 05:55:53Z to 05:56:19Z. Only the two finished
Workers Builds rows are `failure`; the other two rows are the stranded ones.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. This reading
queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #330): `22c0c1b`, read at 06:40Z

Read at 06:40Z on 2026-12-10, on `22c0c1b` — the squash merge of PR #330, the commit that
put the audit's timer in a Cloudflare Worker, pushed at 06:35:47Z — to see what the two
connections do when that merge lands. Both fired again, and both failed in the second they
started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `148954039410` | `4ebfa1c5-29c8-4e03-b395-31c82bc097cf`, 06:36:32Z to 06:36:32Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `148954029299` | `ab0a8879-3535-4349-afd7-53ad9882cf86`, 06:36:31Z to 06:36:31Z | `failure` |

Both rows come from app `85455` and share one check suite, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts one second apart, so the rule stays
each row's own start equal to its own finish.

This commit carries no second, stranded row: the list holds exactly these two `Workers
Builds` rows, and both are `completed`, not the four-row shape most earlier readings found.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 06:35:53Z to 06:37:21Z |
| `Validate (Node 18, Python 3.8)` | 06:35:53Z to 06:38:03Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 06:35:54Z to 06:36:39Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 06:35:53Z to 06:36:38Z |
| `Validate release package` | 06:35:53Z to 06:36:05Z |
| `Validate Windows installers` | 06:36:07Z to 06:37:04Z |
| `Lint workflows and shell` | 06:35:53Z to 06:36:05Z |
| `Audit the pins a pull request changes` | 06:35:53Z to 06:36:01Z |

The commit's whole list holds twenty-one rows: the two Workers Builds rows, the eight
required checks above, three CodeQL `Analyze` jobs, four audits — of the alert register, of
both Node.js dependency trees, of the pinned actions and images, and of the published
releases — **Supabase Preview**, **Required checks match the ruleset** and **Required checks
on the tip of main are not red**, all `success`. Only the two Workers Builds rows are
`failure`, and they are not required.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. This reading
queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #333): `6846054`, read at 09:05Z

Read at 09:05Z on 2026-12-10, on `6846054` — the squash merge of PR #333, the commit that
landed the 06:34Z reading, pushed at 08:57Z — to see what the two connections do when that
merge lands. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149024839800` | `4247fca2-0218-4fff-a9f8-0c9366253360`, 08:58:39Z to 08:58:39Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149024823532` | `84837f47-aa27-459f-b8db-b109140b0d27`, 08:58:37Z to 08:58:37Z | `failure` |

Both rows come from app `85455` and share one check suite, `131134564669`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts two seconds apart, so the rule stays
each row's own start equal to its own finish. This commit carries no second, stranded row:
the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 08:57:48Z to 08:59:06Z |
| `Validate (Node 18, Python 3.8)` | 08:57:48Z to 08:59:46Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 08:57:48Z to 08:58:24Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 08:57:48Z to 08:58:33Z |
| `Validate release package` | 08:57:48Z to 08:58:04Z |
| `Validate Windows installers` | 08:58:06Z to 08:59:08Z |
| `Lint workflows and shell` | 08:57:48Z to 08:57:53Z |
| `Audit the pins a pull request changes` | 08:57:49Z to 08:57:56Z |

The commit's whole list holds twenty-one rows: the two Workers Builds rows, the eight required
checks above, three CodeQL `Analyze` jobs, five audits — of the alert register, of both
Node.js dependency trees, of the pinned actions and images, and of the published releases —
**Required checks match the ruleset**, **Required checks on the tip of main are not red**, and
`Supabase Preview`, all `success`. Only the two Workers Builds rows are `failure`.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. This reading
queried the commit's whole check list — `statusCheckRollup` returned twenty-one rows and none
was `in_progress` — so it covers every row, not only the two Workers Builds names and the
eight required checks.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #334): `ad629db`, read at 09:08Z

Read at 09:08Z on 2026-12-10, on `ad629db` — the squash merge of PR #334, the commit that
recorded the 06:40Z reading and pinned revision 53, pushed at 09:06Z — to see what the two
connections do when that merge lands. Both fired again, and both failed in the second they
started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149029863071` | `b0267165-fe44-4857-95b5-60ac2898591e`, 09:07:20Z to 09:07:20Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149029844494` | `7663b07f-efb9-43a2-9fc8-560f39790bff`, 09:07:18Z to 09:07:18Z | `failure` |

Both rows come from app `85455` and share one check suite, `131138507744`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts two seconds apart, so the rule stays
each row's own start equal to its own finish. This commit carries no second, stranded row:
the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 09:06:27Z to 09:07:53Z |
| `Validate (Node 18, Python 3.8)` | 09:06:27Z to 09:07:43Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 09:06:27Z to 09:07:05Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 09:06:26Z to 09:07:13Z |
| `Validate release package` | 09:06:26Z to 09:06:39Z |
| `Validate Windows installers` | 09:06:41Z to 09:07:43Z |
| `Lint workflows and shell` | 09:06:26Z to 09:06:36Z |
| `Audit the pins a pull request changes` | 09:06:26Z to 09:06:30Z |

This reading queried the two Workers Builds names and those eight checks, not the commit's
whole list, so it does not count the rows that are neither. The two red rows are not among
the eight, so they blocked nothing and did not block this merge.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #335): `4b7c800`, read at 09:17Z

Read at 09:17Z on 2026-12-10, on `4b7c800` — the squash merge of PR #335, the commit that
made the streak walk pass a commit that ran no check at all, pushed at 09:14Z — to see what
the two connections do when that merge lands. Both fired again, and both failed in the second
they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149034496915` | `a688aa17-383b-4ed5-8a07-c06371f245ef`, 09:15:17Z to 09:15:17Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149034500030` | `fcf63f67-ca08-4be0-b60b-6c3d95d4e8a9`, 09:15:17Z to 09:15:17Z | `failure` |

Both rows come from app `85455` and share one check suite, `131142236442`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts in the same second, so each row's
own start equals its own finish.

The stranded pair is here too: one `in_progress` row per Worker, `completed_at: null`, the
first started at 09:14:52Z and the second at 09:14:53Z — before either finished row began —
and both still `in_progress` when the list was read, about an hour and a half later. Each
stranded row names the same build ID as its finished row.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 09:14:35Z to 09:16:16Z |
| `Validate (Node 18, Python 3.8)` | 09:14:35Z to 09:16:34Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 09:14:35Z to 09:15:12Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 09:14:35Z to 09:15:21Z |
| `Validate release package` | 09:14:35Z to 09:14:46Z |
| `Validate Windows installers` | 09:14:48Z to 09:15:35Z |
| `Lint workflows and shell` | 09:14:35Z to 09:14:41Z |
| `Audit the pins a pull request changes` | 09:14:35Z to 09:14:39Z |

This reading queried the two Workers Builds names and those eight checks, not the commit's
whole list, so it does not count the rows that are neither. The two red rows are not among
the eight, so they blocked nothing and did not block this merge.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #337): `de382a1`, read at 09:30Z

Read at 09:30Z on 2026-12-10, on `de382a1` — the squash merge of PR #337, the 1.0.2 release,
pushed at 09:25:58Z — to see whether either connection moved when the release merge landed.
Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149041171669` | `fa404160-6def-4760-87a0-fdc6197c71b9`, 09:26:37Z to 09:26:37Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149041151806` | `7643f1fb-adfc-4134-8c50-c557a91162be`, 09:26:35Z to 09:26:35Z | `failure` |

Both rows come from app `85455` and share one check suite, `131147515632`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts two seconds apart, so the rule
stays each row's own start equal to its own finish. This commit carries no second, stranded
row: the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 09:26:05Z to 09:27:26Z |
| `Validate (Node 18, Python 3.8)` | 09:26:04Z to 09:28:01Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 09:26:04Z to 09:26:42Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 09:26:05Z to 09:26:54Z |
| `Validate release package` | 09:26:05Z to 09:26:19Z |
| `Validate Windows installers` | 09:26:22Z to 09:27:22Z |
| `Lint workflows and shell` | 09:26:05Z to 09:26:18Z |
| `Audit the pins a pull request changes` | 09:26:04Z to 09:26:13Z |

The commit's whole list holds twenty-one rows, and only the two Workers Builds rows are not
`success`. **Required checks on the tip of main are not red** and **Required checks match the
ruleset** passed too, so the two red rows blocked nothing and did not block this merge. This
reading queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #331): `85207a5`, read at 09:40Z

Read at 09:40Z on 2026-12-10, on `85207a5` — the squash merge of PR #331, the commit that
printed the walk line for a streak the listing cannot date, pushed at 06:49:00Z — to see what
the two connections do when that merge lands. Both fired again, and both failed in the second
they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `148959940095` | `328e43ec-d097-40cf-8769-444c70aae038`, 06:49:38Z to 06:49:38Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `148959943400` | `51fcab1e-ec81-4f94-ab4a-95d3ae71ceff`, 06:49:38Z to 06:49:38Z | `failure` |

Both rows come from app `85455` and share one check suite, `131083383399`, and both carry
`output.text: null`, so neither check says why it failed. Their `output.summary` names the
build and its `/production/builds/…` page, and that summary is where the two build IDs above
come from. The pair starts in the same second, so each row's own start equals its own finish.
This commit carries no second, stranded row: the list holds exactly these two `Workers
Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 06:49:06Z to 06:50:33Z |
| `Validate (Node 18, Python 3.8)` | 06:49:07Z to 06:51:25Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 06:49:07Z to 06:49:44Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 06:49:06Z to 06:49:50Z |
| `Validate release package` | 06:49:06Z to 06:49:18Z |
| `Validate Windows installers` | 06:49:20Z to 06:50:15Z |
| `Lint workflows and shell` | 06:49:06Z to 06:49:11Z |
| `Audit the pins a pull request changes` | 06:49:06Z to 06:49:10Z |

The commit's whole list holds twenty-one rows: the two Workers Builds rows, the eight required
checks above, three CodeQL `Analyze` jobs, five audits — of the alert register, of both
Node.js dependency trees, of the pinned actions and images, and of the published releases —
**Required checks match the ruleset** and **Required checks on the tip of main are not red**,
all `success`. `Supabase Preview` is the one other row: `in_progress` with
`completed_at: null`, started at 06:49:03Z and still unfinished when the list was read two
hours and fifty-one minutes later, and not one of the eight.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. This reading
queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #320): `b4a540b`, read at 09:41Z

Read at 09:41Z on 2026-12-10, on `b4a540b` — the squash merge of PR #320, the commit that
puts a daily entry in the audit's cron beside the quarter-hour one, pushed at 09:37Z — to
see what the two connections do when that merge lands. Both fired again, and both failed in
the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149048233631` | `70abcf54-0428-49f5-9ccb-a106ebdd982c`, 09:38:26Z to 09:38:26Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149048269276` | `d58d099e-9ec8-4dd3-be7f-1dfa38e0c42b`, 09:38:30Z to 09:38:30Z | `failure` |

Both rows come from app `85455` and share one check suite, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts four seconds apart, so the rule
stays each row's own start equal to its own finish.

This commit carries no second, stranded row: the list holds exactly these two `Workers
Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 09:37:20Z to 09:39:01Z |
| `Validate (Node 18, Python 3.8)` | 09:37:20Z to 09:39:19Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 09:37:20Z to 09:38:06Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 09:37:20Z to 09:38:10Z |
| `Validate release package` | 09:37:20Z to 09:37:32Z |
| `Validate Windows installers` | 09:37:34Z to 09:38:23Z |
| `Lint workflows and shell` | 09:37:20Z to 09:37:32Z |
| `Audit the pins a pull request changes` | 09:37:20Z to 09:37:31Z |

The commit's whole list holds twenty-one rows: the two Workers Builds rows, the eight
required checks above, three CodeQL `Analyze` jobs, five audits — of the alert register, of
both Node.js dependency trees, of the pinned actions and images, and of the published
releases — **Required checks match the ruleset**, **Required checks on the tip of main are
not red**, and `Supabase Preview`, all `success`. Only the two Workers Builds rows are
`failure`.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. This reading
queried the commit's whole check list — `statusCheckRollup` returned twenty-one rows and
none was `in_progress` — so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #336): `1c41627`, read at 10:40Z

Read at 10:40Z on 2026-12-10, on `1c41627` — the squash merge of PR #336, the commit that
recorded the 09:05Z reading and pinned revision 54, pushed at 10:37Z — to see what the two
connections do when that merge lands. Both fired again, and both failed in the second they
started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149084732670` | `48fc3864-5f76-471d-997a-ae50c0d73792`, 10:38:42Z to 10:38:42Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149084731142` | `77946bc5-d776-4045-ad0f-c6e99b08e26e`, 10:38:42Z to 10:38:42Z | `failure` |

Both rows come from app `85455` and share one check suite, `131181360380`, and their
`output.summary` names the build and its `/production/builds/…` page, which is where the two
build IDs above come from. Both rows start in the same second, and each row's own start
equals its own finish. This commit carries no second, stranded row: the list holds exactly
these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 10:38:03Z to 10:39:28Z |
| `Validate (Node 18, Python 3.8)` | 10:38:03Z to 10:40:08Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 10:38:03Z to 10:38:41Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 10:38:03Z to 10:38:50Z |
| `Validate release package` | 10:38:03Z to 10:38:15Z |
| `Validate Windows installers` | 10:38:17Z to 10:39:13Z |
| `Lint workflows and shell` | 10:38:03Z to 10:38:11Z |
| `Audit the pins a pull request changes` | 10:38:02Z to 10:38:12Z |

The commit's whole list holds twenty-one rows: the two Workers Builds rows, the eight
required checks above, three CodeQL `Analyze` jobs, five audits — of the alert register, of
both Node.js dependency trees, of the pinned actions and images, and of the published
releases — **Required checks match the ruleset**, **Required checks on the tip of main are
not red**, and `Supabase Preview`, all `success`. Only the two Workers Builds rows are
`failure`, and neither is one of the eight.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. GitHub marks
the commit's whole rollup `failure` for those two rows alone. This reading queried the
commit's whole check list — `statusCheckRollup` returned twenty-one rows and none was
`in_progress` — so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #340): `57c323b`, read at 10:47Z

Read at 10:47Z on 2026-12-10, on `57c323b` — the squash merge of PR #340, the commit
that recorded the `de382a1` reading, pushed at 10:43:32Z — to see whether either connection
moved when that merge landed. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149088140753` | `6ebdd804-e60f-4c01-8bb0-09897fbd969f`, 10:44:21Z to 10:44:21Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149088144139` | `cec417fe-9850-40f7-88b1-3b2e0f6a2863`, 10:44:21Z to 10:44:21Z | `failure` |

Both rows come from app `85455` and share one check suite, `131183967288`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts in the same second, so the rule
stays each row's own start equal to its own finish. This commit carries no second, stranded
row: the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 10:43:39Z to 10:45:22Z |
| `Validate (Node 18, Python 3.8)` | 10:43:39Z to 10:45:53Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 10:43:39Z to 10:44:16Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 10:43:39Z to 10:44:21Z |
| `Validate release package` | 10:43:39Z to 10:43:51Z |
| `Validate Windows installers` | 10:43:53Z to 10:44:52Z |
| `Lint workflows and shell` | 10:43:39Z to 10:43:44Z |
| `Audit the pins a pull request changes` | 10:43:39Z to 10:43:46Z |

The commit's whole list holds twenty-one rows, and only the two Workers Builds rows are not
`success`. **Required checks on the tip of main are not red** and **Required checks match the
ruleset** passed too, so the two red rows blocked nothing and did not block this merge. This
reading queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
these same-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #343): `91be125`, read at 11:19Z

Read at 11:19Z on 2026-12-10, on `91be125` — the squash merge of PR #343, the commit
that recorded the `57c323b` reading, pushed at 11:16:33Z — to see whether either connection
moved when that merge landed. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149107885606` | `af08b31f-ee7f-4522-b780-96c954b50e2d`, 11:17:14Z to 11:17:14Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149107900613` | `e11313bf-4388-4115-b1c0-389effdb039b`, 11:17:15Z to 11:17:15Z | `failure` |

Both rows come from app `85455` and share one check suite, `131199454614`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts one second apart, and each row's own
start equals its own finish. This commit carries no second, stranded row: the list holds
exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 11:16:42Z to 11:18:14Z |
| `Validate (Node 18, Python 3.8)` | 11:16:42Z to 11:18:45Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 11:16:42Z to 11:17:23Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 11:16:42Z to 11:17:32Z |
| `Validate release package` | 11:16:42Z to 11:16:53Z |
| `Validate Windows installers` | 11:16:56Z to 11:18:01Z |
| `Lint workflows and shell` | 11:16:42Z to 11:16:47Z |
| `Audit the pins a pull request changes` | 11:16:42Z to 11:16:47Z |

The commit's whole list holds twenty-one rows, and only the two Workers Builds rows are not
`success`. **Required checks on the tip of main are not red** and **Required checks match the
ruleset** passed too, so the two red rows blocked nothing and did not block this merge. This
reading queried the commit's whole check list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
these same-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #341): `fedfa9e`, read at 11:20Z

Read at 11:20Z on 2026-12-10, on `fedfa9e` — the squash merge of PR #341, the commit that
wrapped the last prose line past 93 columns, pushed at 11:05Z — to see what the two
connections do when that merge lands. Both fired again, and both failed in the second they
started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149102030311` | `7c5926cd-1be5-4a95-b5c4-31fceb67f48c`, 11:07:31Z to 11:07:31Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149101949299` | `fb746ba6-5d11-4204-9b0c-a13c36b59079`, 11:07:23Z to 11:07:23Z | `failure` |

Both rows come from app `85455` and share one check suite, `131194243308`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts eight seconds apart, so the rule
stays each row's own start equal to its own finish. This commit carries no second, stranded
row: the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 11:05:43Z to 11:07:17Z |
| `Validate (Node 18, Python 3.8)` | 11:05:41Z to 11:07:45Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 11:05:33Z to 11:06:10Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 11:05:38Z to 11:06:26Z |
| `Validate release package` | 11:05:34Z to 11:05:50Z |
| `Validate Windows installers` | 11:05:56Z to 11:06:54Z |
| `Lint workflows and shell` | 11:05:40Z to 11:05:47Z |
| `Audit the pins a pull request changes` | 11:05:33Z to 11:05:38Z |

The commit's whole list holds twenty-one rows: the two Workers Builds rows, the eight
required checks above, three CodeQL `Analyze` jobs, five audits — of the alert register, of
both Node.js dependency trees, of the pinned actions and images, and of the published
releases — **Required checks match the ruleset**, **Required checks on the tip of main are
not red**, and `Supabase Preview`, all `success`. Only the two Workers Builds rows are
`failure`, and neither is one of the eight.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge. This reading
queried the commit's whole check list — `statusCheckRollup` returned twenty-one rows and
none was `in_progress` — so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #353): `0198291`, read at 15:21Z

Read at 15:21Z on 2026-12-10, on `0198291` — the squash merge of PR #353, the commit that
recorded the revision 65 pin, pushed at 15:14Z — to see what the two connections do when
that merge lands. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149264311606` | `b60251f2-a5a3-497b-9d82-c5d3a014f7d7`, 15:16:27Z to 15:16:27Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149264286127` | `8824763f-ec8d-48a0-8f59-219e5756110a`, 15:16:25Z to 15:16:25Z | `failure` |

Both rows come from app `85455` and share one check suite, `131321112309`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts two seconds apart, so the rule
stays each row's own start equal to its own finish. This commit carries no second, stranded
row: the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 15:14:47Z to 15:16:10Z |
| `Validate (Node 18, Python 3.8)` | 15:14:46Z to 15:17:08Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 15:14:47Z to 15:15:28Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 15:14:47Z to 15:15:38Z |
| `Validate release package` | 15:14:46Z to 15:14:59Z |
| `Validate Windows installers` | 15:15:01Z to 15:15:59Z |
| `Lint workflows and shell` | 15:14:46Z to 15:14:53Z |
| `Audit the pins a pull request changes` | 15:14:46Z to 15:14:54Z |

This reading queried the two Workers Builds names and those eight checks, not the commit's
whole list, so it does not count the rows that are neither. The two red rows are not among
the eight, so they blocked nothing and did not block this merge.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #348): `7807c66`, read at 21:34Z

Read at 21:34Z on 2026-12-10, on `7807c66` — the squash merge of PR #348, the commit that
recorded the revision 62 pin, pushed at 12:26Z — to see what the two connections do when
that merge lands. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149149228403` | `6f73768f-acec-43fa-bbea-c488def35bff`, 12:27:16Z to 12:27:16Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149149126712` | `f50049d9-8e74-49bf-a013-01b9a68066ba`, 12:27:06Z to 12:27:06Z | `failure` |

Both rows come from app `85455` and share one check suite, `131231659575`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts ten seconds apart, so the rule
stays each row's own start equal to its own finish. This commit carries no second, stranded
row: the list holds exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 12:26:23Z to 12:28:06Z |
| `Validate (Node 18, Python 3.8)` | 12:26:23Z to 12:27:46Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 12:26:23Z to 12:27:05Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 12:26:23Z to 12:27:09Z |
| `Validate release package` | 12:26:23Z to 12:26:37Z |
| `Validate Windows installers` | 12:26:39Z to 12:27:38Z |
| `Lint workflows and shell` | 12:26:23Z to 12:26:30Z |
| `Audit the pins a pull request changes` | 12:26:23Z to 12:26:31Z |

The commit's whole list holds twenty-two rows, and only the two Workers Builds rows are not
`success`. The twenty-second row is a second **Required checks on the tip of main are not
red**, `149262277256`, run at 15:13:49Z to 15:16:25Z, which re-ran the 12:26:23Z to
12:29:34Z row, `149148666645`, and passed the same way. **Required checks on the tip of main
are not red** and **Required checks match the ruleset** passed too, so the two red rows
blocked nothing and did not block this merge. This reading queried the commit's whole check
list, so it covers every row.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
these same-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (trigger config and build log): `0198291`

Read at 23:00Z on 2026-12-10 on the tip of `main`, `0198291`, with the Cloudflare
Builds API. This entry records the trigger that posts the red check, and the log of
build `b60251f2…`, so the cause is quoted from today's build and not inferred from
the tree.

The trigger behind `Workers Builds: cloudflarediagnostictool-v1` reads as follows:

| Field | Value |
| --- | --- |
| Worker tag | `940901e74eab4d348a2d604e90ae86c5` |
| Trigger | `f7d06bd0-b523-4d65-a012-161ea34b750d` |
| Repository | `hyrated117/Cloudflare-Network-Diagnostic-Tool-v1.0` |
| Repository connection | `bc734c03-3945-4e18-8426-c335838dc92a` |
| Branches | `main` only, with no exclusion |
| Paths | `*`, with no exclusion |
| Root directory | `/`, the repository root |
| Build command | empty |
| Deploy command | `npx wrangler deploy` |
| Build token | `Workers Builds - 2026-06-13 18:59` |
| Created | 2026-12-03T11:46:58.361Z |
| Modified | 2026-12-03T11:58:03.539Z |

Every value is the trigger's own, read through the Builds API. The empty build
command means the trigger adds no build step, and the deploy command is Wrangler's
default for a project of static assets. The root directory is the repository root,
where no `wrangler.toml` exists: the only one in this tree is
`infra/main-health-dispatch/wrangler.toml`.

The log of `b60251f2-a5a3-497b-9d82-c5d3a014f7d7` — the build behind `0198291` —
holds these lines, in order:

```
Executing user deploy command: npx wrangler deploy
npm warn exec The following package was not found and will be installed: wrangler@4.173.0
 ⛅️ wrangler 4.173.0
────────────────────
✘ [ERROR] Could not detect a directory containing static files (e.g. html, css and js) for the project
🪵  Logs were written to "/opt/buildhome/.config/.wrangler/logs/wrangler-2026-12-10_15-16-24_223.log"
Failed: error occurred while running deploy command
```

The build's four phases end where the next one begins, and the deploy phase ends
just before the check row's own timestamp:

| Phase | Started | Ended |
| --- | --- | --- |
| `initializing` | 15:14:44.166Z | 15:16:06.421Z |
| `cloning` | 15:16:06.421Z | 15:16:07.507Z |
| `installing_tools_and_deps` | 15:16:07.507Z | 15:16:07.648Z |
| `deploying` | 15:16:07.648Z | 15:16:26.230Z |

The check run on `0198291` is stamped 15:16:27Z to 15:16:27Z, one second after the
deploy phase ends, so the zero-second row is the build's last moment and not a run
that never started. Wrangler 4.173.0 searches the root for a directory of static
files, finds none, and the deploy fails. Build `b60251f2…` therefore uploaded
nothing.

This confirms for `cloudflarediagnostictool-v1` on today's commit what the 2026-12-09
reading found on `8581a469…`: the failure is the default deploy command against a
tree with no static assets, not a setting in this repository. The second Worker's
log is still unread, because the token here answers `403` `Authentication error`
(code `10000`) for its account.

The fix is unchanged: disconnect the repository in both accounts, Part A and Part B,
or delete the two triggers, Part G. A build configuration added to satisfy this
deploy would publish whatever it found over the Worker that answers today.

## Reading, 2026-12-10 (after #358): `489a647`, read at 23:03Z

Read at 23:03Z on 2026-12-10, on `489a647` — the squash merge of PR #358, the commit that
recorded the revision 66 pin, merged at 23:00Z — to see what the two connections do when
that merge lands. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149587229786` | `a8672169-00c3-42a6-9e7a-c10fb4963d1a`, 23:01:34Z to 23:01:34Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149586960065` | `441b3fd0-acc6-4f3d-a44c-bc33704c48cf`, 23:01:07Z to 23:01:07Z | `failure` |

Both rows come from app `85455` and share one check suite, `131569115215`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. Each row's own start equals its own finish, so the
rule holds.

**The stranded pair is here too.** The same two names carry a second row each —
`149586738836` and `149586729819`, started at 23:00:44Z and 23:00:43Z — still `in_progress`
at 23:03Z, and each names the same build ID as its completed row. The list therefore holds
four `Workers Builds` rows for two builds.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 23:00:32Z to 23:02:02Z |
| `Validate (Node 18, Python 3.8)` | 23:00:32Z to 23:02:36Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 23:00:32Z to 23:01:10Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 23:00:32Z to 23:01:22Z |
| `Validate release package` | 23:00:32Z to 23:00:43Z |
| `Validate Windows installers` | 23:00:46Z to 23:01:42Z |
| `Lint workflows and shell` | 23:00:32Z to 23:00:39Z |
| `Audit the pins a pull request changes` | 23:00:32Z to 23:00:38Z |

The commit's whole list holds twenty-three rows: the four `Workers Builds` rows, the eight
required checks above, three CodeQL `Analyze` jobs, five audits — of the alert register, of
both Node.js dependency trees, of the pinned actions and images, and of the published
releases — **Required checks match the ruleset**, **Required checks on the tip of main are
not red**, and `Supabase Preview`, all `success`. Only the two completed `Workers Builds`
rows are `failure`, and neither is one of the eight. The query behind this count read
`statusCheckRollup`, which holds twenty-one rows because it keeps one row per check name;
the two names that carry a stranded row returned two rows each on their own call.

**Required checks on the tip of main are not red** and **Required checks match the ruleset**
passed too, so the two red rows blocked nothing and did not block this merge.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
the sub-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-10 (after #357): `a63750b`, read at 23:19Z

Read at 23:19Z on 2026-12-10, on `a63750b` — the squash merge of PR #357, the commit that
recorded the revision 67 pin, pushed at 23:14:33Z — to see what the two connections do when
that merge lands. Both fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `149595165717` | `577ae73f-8aed-45a4-992f-6302b8b5a910`, 23:15:20Z to 23:15:20Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `149595166576` | `25fe555d-3908-4486-a250-5fa76fc73684`, 23:15:20Z to 23:15:20Z | `failure` |

Both rows come from app `85455` and share one check suite, `131575323419`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The pair starts in the same second, and each row's
own start equals its own finish. This commit carries no second, stranded row: the list holds
exactly these two `Workers Builds` rows, and both are `completed`.

**Everything else required is green.** The eight checks ruleset `27486599` requires all
completed with conclusion `success`:

| Required check | Started to completed |
| --- | --- |
| `Validate (Node 20, Python 3.12)` | 23:14:39Z to 23:15:57Z |
| `Validate (Node 18, Python 3.8)` | 23:14:39Z to 23:16:41Z |
| `Core checks (Node 20, Python 3.12) / Core checks (ubuntu-latest)` | 23:14:39Z to 23:15:17Z |
| `Core checks (Node 18, Python 3.8) / Core checks (ubuntu-22.04)` | 23:14:39Z to 23:15:28Z |
| `Validate release package` | 23:14:39Z to 23:14:51Z |
| `Validate Windows installers` | 23:14:53Z to 23:15:46Z |
| `Lint workflows and shell` | 23:14:39Z to 23:14:47Z |
| `Audit the pins a pull request changes` | 23:14:39Z to 23:14:46Z |

This reading queried the two Workers Builds names and those eight checks, not the commit's
whole list, so it does not count the rows that are neither. The two red rows are not among
the eight, so they blocked nothing and did not block this merge. `main` ran both ruleset
checks on the tip as well: **Required checks match the ruleset** passed at 23:14:46Z, and
**Required checks on the tip of main are not red** passed at 23:17:09Z.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above. The error behind
these same-second failures stays unconfirmed for the second Worker, whose build log the token
here cannot read.

## Reading, 2026-12-12: `51a705f`, read at 03:45Z

Read at 03:45Z on 2026-12-12, on `51a705f` — the squash merge of PR #374, the commit that
recorded the dashboard secret path and Workers Logs in the dispatch README, pushed at
03:07Z — to see what the two connections do when that merge lands and whether the dispatch
cron had changed. Both connections fired again, and both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `150467354903` | `e7b24d89-b430-49fd-a0eb-671f7e82412e`, 03:07:32Z to 03:07:32Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `150467369281` | `ea633327-044b-47f2-82dd-7f0b86868d09`, 03:07:35Z to 03:07:35Z | `failure` |

Both rows come from app `85455` and share one check suite, `132259300323`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Each
row's own start equals its own finish, and its `output.summary` names the build, which is
where the two build IDs above come from.

**The stranded pair is here too.** The same two names carry a second row each —
`150467244186`, started at 03:07:12Z, and `150467262189`, started at 03:07:15Z — still
`in_progress` when the list was read, and each names the same build ID as its completed row.
The list therefore holds four `Workers Builds` rows for two builds. The eight checks ruleset
`27486599` requires are `success`, and so are **Required checks on the tip of main are not
red** and **Required checks match the ruleset**, so the two red rows blocked nothing.

**The dispatch cron still throws the token error every quarter hour.**
`main-health-dispatch` has no `GITHUB_DISPATCH_TOKEN` secret, so every `*/15 * * * *` run ends
in the same exception. Workers Logs holds one event for each quarter hour on 2026-12-12,
from 00:00:42Z to 03:45:42Z — sixteen runs — and every one carries the message
`GITHUB_DISPATCH_TOKEN is not set` and the stack
`at dispatch (file:///bundle/worker.js:42:11)` above
`at Object.scheduled (file:///bundle/worker.js:25:11)`. Every event names script version
`cbe97792-3eda-432b-866d-7f73d33cff70`. A run that dispatched would log
`dispatched main-health-audit.yml on main at …`; no event for 2026-12-12 carries that line.

The error behind the sub-second build failures stays unconfirmed for the second Worker, whose
build log the token here cannot read.

## Reading, 2026-12-12: `e22b18f`, read at 04:43Z

Read at 04:43Z on 2026-12-12, on `e22b18f` — the squash merge of PR #379, committed at
04:05Z — to see what the two connections do when that merge lands. Both fired again, and
both failed in the second they started.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `150485932347` | `67f70c50-0f45-4be8-84ec-4723bfd9b50e`, 04:06:38Z to 04:06:38Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `150485898390` | `61593545-ce1b-4b6d-a740-aa4fe6bcffe0`, 04:06:31Z to 04:06:31Z | `failure` |

Both rows come from app `85455` and share one check suite, `132274765226`, and both carry
`output.text: null` with `annotations_count: 0`, so neither check says why it failed. Their
`output.summary` names the build and its `/production/builds/…` page, and that summary is
where the two build IDs above come from. The two builds do not begin in the same second as
each other — 04:06:31Z for the network Worker and 04:06:38Z for
`cloudflarediagnostictool-v1` — and each row's own start equals its own finish.

**The cause is the same missing static files.** Both triggers run this tree's default deploy
command, `npx wrangler deploy`, and this tree holds no static files and no Wrangler
configuration to publish, so the deploy step stops before it does anything. The 2026-12-09
reading read that stop in the log of `cloudflarediagnostictool-v1`, which reported
`Could not detect a directory containing static files (e.g. html, css and js) for the project`.
Today's two logs were not read, because the Builds API answers `400` with error `9106`,
`Missing X-Auth-Key, X-Auth-Email or Authorization headers`, as it did on every earlier
attempt, and the second Worker's log has no read at all. The fix is unchanged: disconnect
the repository in both accounts, Part A and Part B, or delete the two triggers, Part G.

**Everything else is green.** The commit carries twenty-one check runs: these two and
nineteen that are not Workers Builds, all `success`. The eight checks ruleset `27486599`
requires are among them, so the two red rows blocked nothing and did not block this merge.
The list holds exactly these two `Workers Builds` rows, both `completed`: the second,
stranded `in_progress` row per Worker that some earlier commits carried is not here.

The live hostnames were not re-read for this entry; the last read of them is the 15:26Z one
under **Reading, 2026-12-09 (after #308): `83cf9a8`, read at 15:26Z** above.

## Reading, 2026-12-14: `a8f3923`, read at 01:05Z

Read at 01:05Z on 2026-12-14, on `a8f3923` — the head of PR #407, on branch
`fix/doh-tls-rebinding-nonfinite-json`, pushed at 15:37Z on 2026-12-13 — to see what the two
connections do on a pull request head. Both fired again, and both failed.

| Check run | Check run id | Build, started to completed | Conclusion |
| --- | --- | --- | --- |
| `Workers Builds: cloudflarediagnostictool-v1` | `151127217225` | `345eb07a-ca3e-4eae-981d-14bc5bd8e295`, 15:38:28Z to 15:38:28Z | `failure` |
| `Workers Builds: cloudflare-network-diagnostic-tool-v1-0` | `151127194696` | `5c8ae96d-6403-4be1-8220-66eba6260840`, 15:38:24Z to 15:38:24Z | `failure` |

Both rows come from app `85455`, and both carry `output.text: null` with
`annotations_count: 0`, so neither check says why it failed. Each row's own start equals its
own finish, as on every earlier commit.

**The first Worker's log gives the build 49 seconds, not zero.** Build `345eb07a…` ran from
15:37:37.842Z to 15:38:26.990Z: `initializing` to 15:38:04.609Z, `cloning` to
15:38:07.489Z, `installing_tools_and_deps` to 15:38:07.707Z, and `deploying` to
15:38:26.990Z. The check row's zero-second span is GitHub's own timestamps for the check,
not the build's duration.

**The log came through the connected app this time, and the deploy command has moved.** The
log reads `Executing user deploy command: npx wrangler preview`, then `npm warn exec The
following package was not found and will be installed: wrangler@4.173.1`, and stops:

```text
✘ [ERROR] Your Wrangler configuration is missing a `previews` block to run this command. Add the following to your configuration file:

  {
    "previews": {}
  }
  To create or update a Preview with `npx wrangler preview`, your Wrangler configuration must include a `previews` block. The block can be empty. Assets, compatibility settings, migrations, and placement stay at the top level and do not need to be added to `previews`.
  Learn more: https://developers.cloudflare.com/workers/previews/configuration/#wrangler-configuration-file
Failed: error occurred while running deploy command
```

No commit can make this build pass. The tree still carries no Wrangler configuration at its
root: the only Wrangler file is `infra/main-health-dispatch/wrangler.toml`, a different
Worker deployed from its own directory. The command belongs to the account's build trigger,
so the fix is there, not here. The 2026-12-09 reading quoted `npx wrangler deploy` stopping
on missing static files; the command changed since then, and the error changed with it.

**The second account's log is refused by a token that reads the first.** A request for build
`5c8ae96d…` under account `3ba49383db688b0be60074c7c47f473b` answers `403` with error code
`10000`, `Authentication error`. The credential behind this reading reaches
`28812e930e353da2e817e82da88582f1` and not the second account, so that Worker's error stays
unread, and a token made for one account does not finish this runbook's checklist item for
the other.

**Everything else required.** The eight checks ruleset `27486599` requires do not include
either Workers Builds name, so the two red rows block nothing on this head. Both required
`Validate` legs were red for a reason outside this runbook: at 01:05Z `Validate` failed
because `codeql.yml`'s weekly `schedule` had not fired within its bound, and the check then
counted only a `schedule` run. The check changed later on 2026-12-14: it now ages the
workflow's newest successful run of any trigger, so the dispatch run `49188694780` on
`main`, which completed `success` at 01:01:23Z, clears both legs on the next `Validate`
run. A successful `schedule` run still counts. No `Workers Builds` row is part of that
question.

## Reading, 2026-12-14: the last commit with both rows and the first with none

Read at 13:42Z and 13:52Z on 2026-12-14, on the ten newest commits of `main`, to
find where the two rows stop. The stop is a clean cut, not a fade: four commits carry
neither row and six carry both, and no commit in the sample carries only one.

| Commit | Committed | Check runs | `Workers Builds` rows |
| --- | --- | --- | --- |
| `3f59ddcf`, merge of #419 | 14 Dec 12:16:03Z | 23 | none |
| `25887bd1`, the branch update that let #419 merge | 14 Dec 12:12:30Z | 19 | none |
| `ec457cd1`, merge of #407 | 14 Dec 11:46:09Z | 20 | none |
| `dc044bc4`, **first with none** | 14 Dec 10:19:19Z | 18 | none |
| `181f9f1a`, **last with both** | 12 Dec 16:05:22Z | 77 | both |
| `31263f1a` | 12 Dec 14:55:55Z | 21 | both |
| `1e4b552e`, merge of #401 | 12 Dec 14:15:35Z | 21 | both |
| `be90f53e`, merge of #393 | 12 Dec 13:26:10Z | 21 | both |
| `1255323c`, merge of #398 | 12 Dec 12:21:52Z | 22 | both |
| `d54371bb`, merge of #399 | 12 Dec 11:50:01Z | 21 | both |

**`181f9f1a` is the last `main` commit that carries both rows, and `dc044bc4` is the
first that carries neither.** No commit falls between them: a read with
`since=2026-12-12T15:00:00Z` and `until=2026-12-14T10:19:20Z` against `main` returns
exactly these two, so the gap of one day and eighteen hours holds no commit to test.
The change therefore lies between the observed commits, `181f9f1a` and `dc044bc4`. The
table gives each commit's committer time, so the gap is the span between those two
commits, not the time the change happened.

The two rows on `181f9f1a` started at 16:06:16Z, fifty-four seconds after the commit,
and both are `completed` with conclusion `failure`, so neither is a late arrival. That
commit holds 77 check runs, far more than the 18 to 23 the 14 December commits hold,
which is what a commit looks like after its workflows have been re-run many times; the
extra rows do not change what the two `Workers Builds` rows say.

`dc044bc4` was the head of PR #419 when the pull request opened, so the first clean
commit read clean on the pull request as well as on `main`. The merge commit
`3f59ddcf` was read five times between 12:27Z and 13:52Z on 14 December: it held 19
rows at 12:27Z and 23 at 13:51Z, the four extra being the three `Analyze` rows and
`Dispatch the audits that are stale`, and none of the five reads found a
`Workers Builds` row. At 13:52Z all 23 rows on it were `completed` with no failure.

Every read in this entry was taken before 19:00Z on 14 December, about seven hours
after the merge. Part C says why that is not yet the final word: a check can arrive
long after its push. Read once more after 19:00Z before calling this proof closed.

[//]: # "fb-suggestion: eyJpZCI6ImItMW50cDN3NCIsImtpbmQiOiJpZCIsImhhc2giOiIwaGEzY2MyIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMG9jeTRkYSIsImtpbmQiOiJpZCIsImhhc2giOiIwaXJjMzNwIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGdrOGo3diIsImtpbmQiOiJpZCIsImhhc2giOiIxZ3FvODlmIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDYzbmRyNiIsImtpbmQiOiJpZCIsImhhc2giOiIwMzQwZ296In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWp4YXR6ciIsImtpbmQiOiJpZCIsImhhc2giOiIwcGx1dWtrIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMTlwYTF1dCIsImtpbmQiOiJpZCIsImhhc2giOiIwZnJ1MzV0In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWw0dGQ2MyIsImtpbmQiOiJpZCIsImhhc2giOiIxbG9uaHZuIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWRqOGR1biIsImtpbmQiOiJpZCIsImhhc2giOiIwNmEydnpyIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMHMwYXNocSIsImtpbmQiOiJpZCIsImhhc2giOiIxMXg2cWFmIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWw5amgweiIsImtpbmQiOiJpZCIsImhhc2giOiIxZnY2aDVpIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMG1iaGFydSIsImtpbmQiOiJpZCIsImhhc2giOiIxdGw3cnJqIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXZ0Y3FiYiIsImtpbmQiOiJpZCIsImhhc2giOiIwYWR6YXJ4In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMTJoNnF4bSIsImtpbmQiOiJpZCIsImhhc2giOiIwb2Rnd3pvIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXVxdnUzdSIsImtpbmQiOiJpZCIsImhhc2giOiIwOGk3b3MzIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDA4aWRoaSIsImtpbmQiOiJpZCIsImhhc2giOiIxY2tvc3FpIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGZuMmtnOCIsImtpbmQiOiJpZCIsImhhc2giOiIwMXE4ZDYwIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGNtbHJ4eiIsImtpbmQiOiJpZCIsImhhc2giOiIwbnUzMzl0In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWs1cXJ2OCIsImtpbmQiOiJpZCIsImhhc2giOiIxZ2VvNjVjIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDdvdWRoOSIsImtpbmQiOiJpZCIsImhhc2giOiIxZWlrMWRpIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGlhMmcyYSIsImtpbmQiOiJpZCIsImhhc2giOiIwdWFkYXVqIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXRhbDQ3bSIsImtpbmQiOiJpZCIsImhhc2giOiIxNGh2eG5hIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMThnc3lxOCIsImtpbmQiOiJpZCIsImhhc2giOiIxMzN1eXV4In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXk0djlxNyIsImtpbmQiOiJpZCIsImhhc2giOiIwM3dwOGcyIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGxoM3NrNyIsImtpbmQiOiJpZCIsImhhc2giOiIxaW5jdXV1In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXMwd3RhNCIsImtpbmQiOiJpZCIsImhhc2giOiIxaDRhYXlxIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDN1ZGtobiIsImtpbmQiOiJpZCIsImhhc2giOiIwNnR1ZTFwIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMHN0OTZxZiIsImtpbmQiOiJpZCIsImhhc2giOiIweGprZTJoIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMHIwejkxaiIsImtpbmQiOiJpZCIsImhhc2giOiIwbXVsNnkyIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMTZieDg4eCIsImtpbmQiOiJpZCIsImhhc2giOiIxcnE5eXo4In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGY5ZjAzaSIsImtpbmQiOiJpZCIsImhhc2giOiIxZTJvMGhjIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWVnYWZqbyIsImtpbmQiOiJpZCIsImhhc2giOiIwOWwwazR1In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGJsZDQxZSIsImtpbmQiOiJpZCIsImhhc2giOiIxN2hybG9tIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMG4weGlhaiIsImtpbmQiOiJpZCIsImhhc2giOiIxMnFnYW5zIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDQxMWF0MiIsImtpbmQiOiJpZCIsImhhc2giOiIxYjc5b20yIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWloenV2ZyIsImtpbmQiOiJpZCIsImhhc2giOiIxcnk5czVvIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWR0cHd0YyIsImtpbmQiOiJpZCIsImhhc2giOiIxcHRub3NhIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDVkdHgzdSIsImtpbmQiOiJpZCIsImhhc2giOiIxMncwYjdrIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMWdrNTBsZSIsImtpbmQiOiJpZCIsImhhc2giOiIwZ2FsYmFxIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMHZidXAwbCIsImtpbmQiOiJpZCIsImhhc2giOiIwN2pxbzNuIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy45Iiwia2luZCI6ImlkIiwiaGFzaCI6IjA0ZXJ3aGMiLCJvY2N1cnJlbmNlIjo2fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMGExNDhmOS44Iiwia2luZCI6ImlkIiwiaGFzaCI6IjBhMTQ4ZjkiLCJvY2N1cnJlbmNlIjo1fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy4xMSIsImtpbmQiOiJpZCIsImhhc2giOiIwNGVyd2hjIiwib2NjdXJyZW5jZSI6N30"
[//]: # "fb-suggestion: eyJpZCI6ImItMGExNDhmOS4xMCIsImtpbmQiOiJpZCIsImhhc2giOiIwYTE0OGY5Iiwib2NjdXJyZW5jZSI6Nn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy42Iiwia2luZCI6ImlkIiwiaGFzaCI6IjA0ZXJ3aGMiLCJvY2N1cnJlbmNlIjo4fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMGExNDhmOS41Iiwia2luZCI6ImlkIiwiaGFzaCI6IjBhMTQ4ZjkiLCJvY2N1cnJlbmNlIjo3fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy43Iiwia2luZCI6ImlkIiwiaGFzaCI6IjA0ZXJ3aGMiLCJvY2N1cnJlbmNlIjo5fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMGExNDhmOS42Iiwia2luZCI6ImlkIiwiaGFzaCI6IjBhMTQ4ZjkiLCJvY2N1cnJlbmNlIjo4fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy44Iiwia2luZCI6ImlkIiwiaGFzaCI6IjA0ZXJ3aGMiLCJvY2N1cnJlbmNlIjoxMH0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGExNDhmOS43Iiwia2luZCI6ImlkIiwiaGFzaCI6IjBhMTQ4ZjkiLCJvY2N1cnJlbmNlIjo5fQ"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy4xMiIsImtpbmQiOiJpZCIsImhhc2giOiIwNGVyd2hjIiwib2NjdXJyZW5jZSI6MTF9"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy4xMyIsImtpbmQiOiJpZCIsImhhc2giOiIwNGVyd2hjIiwib2NjdXJyZW5jZSI6MTJ9"
[//]: # "fb-suggestion: eyJpZCI6ImItMDRlcndoYy4xMCIsImtpbmQiOiJpZCIsImhhc2giOiIwNGVyd2hjIiwib2NjdXJyZW5jZSI6MTN9"
[//]: # "fb-suggestion: eyJpZCI6ImItMGExNDhmOS45Iiwia2luZCI6ImlkIiwiaGFzaCI6IjBhMTQ4ZjkiLCJvY2N1cnJlbmNlIjoxMH0"
[//]: # "fb-suggestion: eyJpZCI6ImItMHBqZHZwcyIsImtpbmQiOiJpZCIsImhhc2giOiIwZjgycXlwIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMGt5cDYxMCIsImtpbmQiOiJpZCIsImhhc2giOiIxY2l1cjZlIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXJkeW14OSIsImtpbmQiOiJpZCIsImhhc2giOiIxd3VlZmsxIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMTI1cHNwNiIsImtpbmQiOiJpZCIsImhhc2giOiIwengybGFpIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMTZoMXF4MyIsImtpbmQiOiJpZCIsImhhc2giOiIxMTNmYzY5In0"
[//]: # "fb-suggestion: eyJpZCI6ImItMXJnOGxqMSIsImtpbmQiOiJpZCIsImhhc2giOiIxYmlsdm9qIn0"
[//]: # "fb-suggestion: eyJpZCI6ImItMHUyNHJ1dyIsImtpbmQiOiJpZCIsImhhc2giOiIwczBzaGNnIn0"
