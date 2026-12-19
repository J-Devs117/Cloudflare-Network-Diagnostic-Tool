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
// repository. The heartbeat secret is a random value shared with the workflow's
// `WORKER_HEARTBEAT_SECRET` Actions secret; it signs each dispatch so the dispatcher watch
// can verify that a marked run came from this Worker. `dispatch` reads both secrets from
// `env`. Nothing here writes to the repository itself.

const OWNER = "hyrated117";
const REPO = "Cloudflare-Network-Diagnostic-Tool";
const WORKFLOW = "main-health-audit.yml";
const REF = "main";
const DISPATCH_URL = `https://api.github.com/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/dispatches`;
const PROOF_VERSION = "v1";
const PROOF_SCOPE = `main-health-dispatch:${OWNER}/${REPO}:${WORKFLOW}:${REF}`;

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
  const heartbeat = env.WORKER_HEARTBEAT_SECRET;
  if (!heartbeat) {
    throw new Error(
      "WORKER_HEARTBEAT_SECRET is not set: add it with `npx wrangler secret put WORKER_HEARTBEAT_SECRET`"
    );
  }
  const issued = Math.floor(Date.now() / 1000);
  const proof = await signProof(heartbeat, `${PROOF_SCOPE}:${issued}`, issued);
  const response = await fetch(DISPATCH_URL, {
    method: "POST",
    headers: {
      accept: "application/vnd.github+json",
      authorization: `Bearer ${token}`,
      "content-type": "application/json",
      "user-agent": "main-health-dispatch",
      "x-github-api-version": "2022-11-28",
    },
    body: JSON.stringify({
      ref: REF,
      inputs: { dispatched_by: "main-health-dispatch", worker_proof: proof },
    }),
  });
  if (response.status === 204) {
    console.log(
      `dispatched ${OWNER}/${REPO} ${WORKFLOW} on ${REF} at ${at.toISOString()}`
    );
    return;
  }
  const text = (await response.text()).slice(0, 300);
  throw new Error(
    `could not dispatch ${OWNER}/${REPO} ${WORKFLOW} on ${REF}: GitHub answered ${response.status}${text ? `: ${text}` : ""}`
  );
}

async function signProof(secret, message, issued) {
  const encoder = new TextEncoder();
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const signature = await crypto.subtle.sign("HMAC", key, encoder.encode(message));
  const hex = Array.from(new Uint8Array(signature), (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("");
  return `${PROOF_VERSION}.${issued}.${hex}`;
}
