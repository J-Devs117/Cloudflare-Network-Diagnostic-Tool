// Starts `main-health-audit.yml` every fifteen minutes with `workflow_dispatch`.
//
// GitHub's `schedule` trigger is best effort: it delays and drops runs under load. The
// audit's quarter-hourly cron produced fifteen runs in five days, 5.1 to 13 hours apart,
// none of them on one of its minutes. A dispatch starts in seconds, so this Worker holds
// the timer instead. The workflow keeps its own cron as the fallback, and the audit judges
// a run from either trigger the same way.
//
// One request per cron, with no retry: the next cron is fifteen minutes away, so a second
// attempt would spend the time the schedule already gives back. A failed dispatch throws,
// and the throw is the line `wrangler tail` shows.
//
// The token is a fine-grained personal access token with `Actions: write` on the one
// repository, read from the secret `GITHUB_DISPATCH_TOKEN`. Nothing here writes to the
// repository itself.

const OWNER = "hyrated117";
const REPO = "Cloudflare-Network-Diagnostic-Tool";
const WORKFLOW = "main-health-audit.yml";
const REF = "main";
const DISPATCH_URL = `https://api.github.com/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/dispatches`;

export default {
  async scheduled(controller, env) {
    await dispatch(env, new Date(controller.scheduledTime));
  },

  // The cron is the only way this Worker starts a run, so a request to its public name
  // cannot start runs nobody asked for. It answers instead of acting.
  async fetch() {
    return new Response(
      "This Worker starts the main health audit on its cron, every fifteen minutes. " +
        "A request does not start a run.\n",
      { headers: { "content-type": "text/plain; charset=utf-8" } }
    );
  },
};

async function dispatch(env, at) {
  const token = env.GITHUB_DISPATCH_TOKEN;
  if (!token) {
    throw new Error(
      "GITHUB_DISPATCH_TOKEN is not set: add it with `npx wrangler secret put GITHUB_DISPATCH_TOKEN`"
    );
  }
  const response = await fetch(DISPATCH_URL, {
    method: "POST",
    headers: {
      accept: "application/vnd.github+json",
      authorization: `Bearer ${token}`,
      "content-type": "application/json",
      "user-agent": "main-health-dispatch",
      "x-github-api-version": "2022-11-28",
    },
    body: JSON.stringify({ ref: REF }),
  });
  if (response.status === 204) {
    console.log(`dispatched ${WORKFLOW} on ${REF} at ${at.toISOString()}`);
    return;
  }
  const text = (await response.text()).slice(0, 300);
  // A 401 or 403 is usually GitHub refusing the token itself, though a 403 can also be
  // a rate limit. The common causes are an expired token or a fine-grained token made
  // without `Actions: write`; GitHub's body may name the cause, so the likely causes are
  // stated as possibilities here, where the reader of the log can act on them.
  if (response.status === 401 || response.status === 403) {
    throw new Error(
      `could not dispatch ${WORKFLOW} on ${REF}: GitHub answered ${response.status}, ` +
        `the token may be expired or lack Actions: write${text ? `: ${text}` : ""}`
    );
  }
  throw new Error(
    `could not dispatch ${WORKFLOW} on ${REF}: GitHub answered ${response.status}${text ? `: ${text}` : ""}`
  );
}
