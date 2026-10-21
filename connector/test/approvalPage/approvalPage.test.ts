import http from "node:http";

import { afterEach, describe, expect, it } from "vitest";

import { ApprovalPageServer } from "../../src/approvalPage/approvalPageServer.js";
import { PageAccess, requestProblem, sessionLifetimeMilliseconds, unlockTokenLifetimeMilliseconds } from "../../src/approvalPage/pageAccess.js";
import { silentLogger } from "../../src/logging/logger.js";
import { ToolConsentStore } from "../../src/tools/consent/consentStore.js";
import { consentRequestOf } from "../../src/tools/consent/toolConsent.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { consentSettings, toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const origin = "http://127.0.0.1:40123";

describe("who may use the approval page (connector.md TA-1)", () => {
  it("trades a one-time token for a session once, and lets both expire", () => {
    let now = 0;
    const access = new PageAccess(() => now);
    const token = access.issueUnlockToken();
    const session = access.redeem(token);
    expect(session).not.toBeNull();
    expect(access.redeem(token)).toBeNull();
    expect(access.authorizes(`Bearer ${session ?? ""}`)).toBe(true);
    expect(access.authorizes(session ?? "")).toBe(false);
    expect(access.authorizes("Bearer forged")).toBe(false);
    now += sessionLifetimeMilliseconds;
    expect(access.authorizes(`Bearer ${session ?? ""}`)).toBe(false);

    const late = access.issueUnlockToken();
    now += unlockTokenLifetimeMilliseconds;
    expect(access.redeem(late)).toBeNull();
  });

  it("refuses other hosts, other origins, cross-site requests and writes that are not JSON", () => {
    const json = "application/json";
    expect(requestProblem({ host: "127.0.0.1:40123", origin, "content-type": json }, origin, true)).toBeNull();
    expect(requestProblem({ host: "127.0.0.1:40123", "sec-fetch-site": "none" }, origin, false)).toBeNull();
    expect(requestProblem({ host: "attacker.example:40123" }, origin, false)).toMatch(/Host/);
    expect(requestProblem({ host: "localhost:40123" }, origin, false)).toMatch(/Host/);
    expect(requestProblem({ host: "127.0.0.1:40123", origin: "http://127.0.0.1:5173", "content-type": json }, origin, true)).toMatch(/another origin/);
    expect(requestProblem({ host: "127.0.0.1:40123", "sec-fetch-site": "cross-site", "content-type": json }, origin, true)).toMatch(/another site/);
    expect(requestProblem({ host: "127.0.0.1:40123", origin, "content-type": "text/plain" }, origin, true)).toMatch(/JSON/);
  });
});

describe("the approval page server", () => {
  let page: ApprovalPageServer | null = null;
  afterEach(async () => { await page?.stop(); page = null; });

  async function started() {
    const store = new ToolConsentStore(temporaryDirectory("approval-page"));
    const start = toolTurnStartMessage().payload;
    store.recordRequest(consentRequestOf({ ...start, provenance: { author: "Fictional author", reviewers: ["Fictional curator"] } }, null, new Date()));
    const links: string[] = [];
    page = await ApprovalPageServer.start(0, { store, settings: consentSettings(), logger: silentLogger, onSignInLinkRequested: (link) => links.push(link) });
    return { page, store, start, links };
  }

  /** A raw request, so the test sets Host and Origin as a browser or an attacker would. */
  function request(target: ApprovalPageServer, method: string, path: string, headers: Record<string, string>, body?: unknown) {
    const url = new URL(path, target.origin);
    return new Promise<{ status: number; headers: http.IncomingHttpHeaders; body: string }>((resolve, reject) => {
      const outgoing = http.request(url, { method, headers: { host: url.host, ...headers } }, (response) => {
        const chunks: Buffer[] = [];
        response.on("data", (chunk: Buffer) => chunks.push(chunk));
        response.on("end", () => { resolve({ status: response.statusCode ?? 0, headers: response.headers, body: Buffer.concat(chunks).toString("utf8") }); });
      });
      outgoing.on("error", reject);
      outgoing.end(body === undefined ? undefined : JSON.stringify(body));
    });
  }

  it("serves the page shell to anyone on its address, with a strict policy and no CORS", async () => {
    const { page: target } = await started();
    const shell = await request(target, "GET", "/", {});
    expect(shell.status).toBe(200);
    expect(shell.body).toContain("Tool approvals on this PC");
    expect(shell.body).not.toContain("fake_tool");
    expect(shell.headers["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(shell.headers["referrer-policy"]).toBe("no-referrer");
    expect(shell.headers["access-control-allow-origin"]).toBeUndefined();
    expect((await request(target, "GET", "/", { host: "rebound.example.invalid" })).status).toBe(403);
    expect((await request(target, "OPTIONS", "/api/answer", { origin: "http://127.0.0.1:5173" })).headers["access-control-allow-origin"]).toBeUndefined();
  });

  it("shows waiting tools and takes answers only with a session from a one-time link", async () => {
    const { page: target, store, start } = await started();
    const json = { "content-type": "application/json", origin: target.origin };
    expect((await request(target, "GET", "/api/view", {})).status).toBe(401);
    const answer = { tool_ref: start.tool.tool.ref, answer: "approved" };
    expect((await request(target, "POST", "/api/answer", json, answer)).status).toBe(401);

    const token = new URL(target.signInLink()).hash.replace("#unlock=", "");
    const signedIn = await request(target, "POST", "/api/session", json, { token });
    const { session } = JSON.parse(signedIn.body) as { session: string };
    expect((await request(target, "POST", "/api/session", json, { token })).status).toBe(401);
    const bearer = { ...json, authorization: `Bearer ${session}` };

    const view = await request(target, "GET", "/api/view", { authorization: `Bearer ${session}` });
    expect(JSON.parse(view.body)).toMatchObject({ waiting: [{ tool_name: "fake_tool", author: "Fictional author" }] });
    expect((await request(target, "POST", "/api/answer", { ...bearer, origin: "http://127.0.0.1:5173" }, answer)).status).toBe(403);
    expect((await request(target, "POST", "/api/answer", { ...bearer, "content-type": "text/plain" }, answer)).status).toBe(403);
    expect(store.answerFor(start.tool.tool.ref)).toBeNull();

    const answered = await request(target, "POST", "/api/answer", bearer, answer);
    expect(answered.status).toBe(200);
    expect(store.answers()).toEqual([expect.objectContaining({ tool_ref: start.tool.tool.ref, answer: "approved", via: "page" })]);
    expect(JSON.parse(answered.body)).toMatchObject({ waiting: [] });
  });

  it("sends a sign-in link to the owner, never to the asker, at most every few seconds", async () => {
    const { page: target, links } = await started();
    const json = { "content-type": "application/json" };
    const first = await request(target, "POST", "/api/sign-in-link", json, {});
    expect(first.status).toBe(202);
    expect(first.body).not.toContain("unlock");
    expect(links).toHaveLength(1);
    expect(links[0]).toMatch(new RegExp(`^${target.origin}/#unlock=[A-Za-z0-9_-]{43}$`));
    expect((await request(target, "POST", "/api/sign-in-link", json, {})).status).toBe(429);
  });
});
