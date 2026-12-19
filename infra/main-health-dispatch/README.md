# main-health-dispatch

A Cloudflare Worker on a fifteen-minute cron that starts
`.github/workflows/main-health-audit.yml` on `main` with `workflow_dispatch`, the input
`dispatched_by: main-health-dispatch` and a signed `worker_proof`. The workflow puts that
marker and proof in its `run-name`, so the dispatcher watch can tell the Worker's runs
from a hand dispatch that leaves the inputs empty.
GitHub's `schedule` delivery is best effort and produced fifteen runs in five days, 5.1
to 13 hours apart; a dispatch starts in seconds. The workflow keeps its own cron as the
fallback.

## Deploy

```sh
cd infra/main-health-dispatch
npx wrangler deploy
```

Deploy this Worker only after the workflow change that adds the `dispatched_by` and
`worker_proof` inputs is on `main`, and after both secrets below are in place. The Worker
dispatches the workflow on `main`, and GitHub can reject an input that `main` does not
declare with HTTP 422, so a Worker deployed first starts no run for that cron slot. An
older Worker sends no signed proof. Before the first valid proof appears, a recent
unverified dispatch leaves the timer unknown because it could be the older Worker, a hand
press, or a run whose heartbeat does not verify, and while it is unknown the next audit
does not file a stopped-timer issue. That unknown state has a limit: signed dispatches
that do not verify report a stop once the oldest one is more than three hours old. Deploy
promptly after the merge, so a valid signed run establishes the new history.

## Token

The Worker needs a GitHub token with `Actions: write` on this repository, stored as the
secret `GITHUB_DISPATCH_TOKEN`. Make a fine-grained personal access token:

1. Open <https://github.com/settings/tokens?type=beta> and select **Generate new token**.
2. Set **Repository access** to **Only select repositories** and choose
   `hyrated117/Cloudflare-Network-Diagnostic-Tool`.
3. Set **Permissions** → **Actions** to **Read and write**. GitHub adds **Metadata: Read**.
4. Copy the token and store it in the Worker:

```sh
npx wrangler secret put GITHUB_DISPATCH_TOKEN
```

The token is not in this repository and is not written to it. GitHub shows it once; give
it an expiry you will renew, because an expired token makes every dispatch fail.

## Heartbeat secret

The Worker must also prove its identity to `Tools/check-dispatcher.py`. Each dispatch
carries a `worker_proof` signed with HMAC-SHA256 using a random secret shared with the
workflow. The workflow declares the `worker_proof` input, puts the proof in the run's
`run-name`, and the checker verifies the signature against the repository's Actions secret
`WORKER_HEARTBEAT_SECRET`. It also checks that the signed timestamp is within five minutes
of the run's creation, so a hand dispatch cannot forge the proof or replay an old one.

Generate a random value and store it as the Worker secret `WORKER_HEARTBEAT_SECRET`:

```sh
openssl rand -hex 32
npx wrangler secret put WORKER_HEARTBEAT_SECRET
```

Store the same value as the GitHub Actions repository secret
`WORKER_HEARTBEAT_SECRET` in **Settings** -> **Secrets and variables** -> **Actions**.
The workflow reads it into the checker step, so a missing or different value means no run
verifies. A missing Actions secret prints a `::warning` at the start of the audit log and
step summary, and signed dispatches that do not verify report a stop once they are older
than the bound. When a proof does not verify, the log and step summary name the cause:
`stale timestamp`, `wrong signature`, or `missing secret`, without printing the secret
value. A missing Worker secret throws a line naming `WORKER_HEARTBEAT_SECRET`
once per cron; the dashboard steps below apply to both secret names.

### Confirm the live binding first

The commands here and the stalled-dispatch report read the secret name from `src/index.js`
in this checkout. After a rename or a Worker-only rollback, the running Worker can read a
different binding. Before you write the secret, check the failing cron line in Workers Logs,
or run `npx wrangler tail main-health-dispatch`, and confirm the binding name the live
Worker reports. Write the secret under that name. `npx wrangler secret list` can show a
saved name that the live Worker does not read.

### Set the secret in the dashboard

The dashboard is the second way to set the same secret. It does not need the CLI or an
account API token on your machine. The Worker is in the Cloudflare account with id
`28812e930e353da2e817e82da88582f1`. A read of the Workers API on 2026-12-13 named that
account and this script, and no other account this login can see holds a script with this
name. This link opens the Worker's settings page with that account selected:

<https://dash.cloudflare.com/28812e930e353da2e817e82da88582f1/workers/services/view/main-health-dispatch/production/settings>

1. Open the Cloudflare dashboard and select the account whose id is
   `28812e930e353da2e817e82da88582f1`. A login with more than one account picks the
   account in the address bar, so check the id there is
   `28812e930e353da2e817e82da88582f1` before the next step.
2. Go to **Workers & Pages**.
3. Open the Worker **main-health-dispatch**.
4. Open **Settings**.
5. Find **Variables and Secrets**. Some dashboard versions call this section **Variables**
   or **Environment Variables**.
6. Select **Add**, then choose type **Secret**.
7. Set the name to `GITHUB_DISPATCH_TOKEN` (exact spelling, all caps) and paste the token.
8. Select **Save** or **Deploy**. The secret is live only after this step.
9. Repeat with type **Secret** and name `WORKER_HEARTBEAT_SECRET` for the heartbeat value.
10. Select **Save** or **Deploy** again. The secret is live only after this step.

Reload the page after the save and confirm both names are listed as type **Secret**. A
secret that is not in that list is not on the Worker, and each cron throws the error
`GITHUB_DISPATCH_TOKEN is not set` when the token is missing, or a line naming
`WORKER_HEARTBEAT_SECRET` when the heartbeat is missing. `npx wrangler secret list` shows
the same list from the command line.

### Set the secret from your machine

If the dashboard save does not stick, run these from this directory:

```sh
npx wrangler login
npx wrangler whoami
npx wrangler secret put GITHUB_DISPATCH_TOKEN
npx wrangler secret list
```

`wrangler.toml` pins `account_id` to `28812e930e353da2e817e82da88582f1`, the account the
Worker is in, so a deploy or a secret write lands there whatever account `wrangler login`
picked. `npx wrangler whoami` then checks only that the login is the one you meant, and a
login with no access to that account fails on the next command rather than writing to
another one. No `CLOUDFLARE_ACCOUNT_ID` export is needed.

`npx wrangler secret put` asks for the value on stdin, so the secret does not enter your
shell history, and it uploads a new version of the Worker, so the secret is live at once.
`npx wrangler secret list` must show `GITHUB_DISPATCH_TOKEN` and
`WORKER_HEARTBEAT_SECRET`. Run `npx wrangler deploy` only if you also changed code or
settings: a secret survives a deploy, and a deploy from an older checkout puts that
checkout's code back on the Worker.

## Logs

Workers Logs is on, so a cron that throws leaves a row you can read after the fact. Two
settings hold it, and both must stay:

- `wrangler.toml` has `[observability]` with `enabled = true` after `workers_dev = false`.
  A deploy takes this from the file, so an edit in the dashboard alone is lost on the next
  `npx wrangler deploy`.
- The Worker's settings show `observability.enabled: true` and `logpush: false`.

Each run writes a `scheduled` row with the cron and its outcome. A successful run follows
it with this line and writes no error row:

```text
dispatched hyrated117/Cloudflare-Network-Diagnostic-Tool main-health-audit.yml on main at …
```

A failed token check shows `outcome: exception` with `GITHUB_DISPATCH_TOKEN is not set`.
A failed heartbeat check shows `outcome: exception` with a line naming
`WORKER_HEARTBEAT_SECRET`.

## Watch

Nothing in this repository sees a cron that stops: the Worker is outside GitHub, and the
audit it starts keeps its own `schedule` as the fallback, so that audit's last success
stays fresh whether the dispatch arrives or not. A token that is missing or refused shows
only here, once per cron, in the log above.

`.github/workflows/main-health-audit.yml` reads it from the other side. On every run a
dispatch did not start — a push to `main`, or its own cron — one of its steps asks the
Actions API for the newest `workflow_dispatch` runs of itself on `main`, keeps only runs
whose `display_title` starts with `Main health [main-health-dispatch]` and carries a valid
heartbeat signature, and files one issue when the newest valid run is older than three
hours; a valid run inside the bound closes it. Three hours is twelve slots of the cron
below. A hand dispatch of the audit creates the same event as the Worker's, but it cannot
sign a fresh proof with `WORKER_HEARTBEAT_SECRET`, so it never counts: after a valid run
appears, no number of presses can clear a stop or hide it. A maintainer who types the
`dispatched_by` marker and copies an old proof gets a stale timestamp, which the checker
rejects. Before a valid signed run appears in the listing, a recent unverified dispatch
leaves the timer state unknown, so the next audit does not file a stopped-timer issue even
if it would otherwise file one. That unknown state is limited: when signed dispatches that
do not verify have been in the listing for longer than the three-hour bound, the checker
files a stop that names `WORKER_HEARTBEAT_SECRET`, because the Worker and repository secret
do not match or one is missing. A missing `WORKER_HEARTBEAT_SECRET` in the workflow prints
a `::warning` on every run, because no dispatch can verify without it. A failed audit
still files a stopped timer, but it never
closes the dispatcher issue; only a passing audit whose run id is not older than the run
named in the issue body can close it.

## Check

```sh
npx wrangler dev --test-scheduled
curl "http://localhost:8787/__scheduled?cron=*/15+*+*+*+*"
npx wrangler tail
```

The log line
`dispatched hyrated117/Cloudflare-Network-Diagnostic-Tool main-health-audit.yml on main at …`
is one run started. The Actions tab shows it with the `workflow_dispatch` event.
