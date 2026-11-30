import http from "node:http";
import net from "node:net";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import type { AgentControl, AgentPageEntry } from "../../src/approvalPage/agentControl.js";
import type { ToolRuntimeControl, ToolRuntimePageEntry } from "../../src/approvalPage/toolRuntimeControl.js";
import type { ApiKeyControl, ApiKeyPageEntry } from "../../src/approvalPage/apiKeyControl.js";
import { ApprovalPageServer } from "../../src/approvalPage/approvalPageServer.js";
import { PageAccess, requestProblem, sessionLifetimeMilliseconds, unlockTokenLifetimeMilliseconds } from "../../src/approvalPage/pageAccess.js";
import { openInBrowser, writePageAddress } from "../../src/approvalPage/pageAddress.js";
import { startApprovalPage } from "../../src/approvalPage/runningApprovalPage.js";
import { openPage } from "../../src/cli/commands/toolsCommand.js";
import { silentLogger, StructuredLogger } from "../../src/logging/logger.js";
import { ToolConsentStore } from "../../src/tools/consent/consentStore.js";
import { consentRequestOf } from "../../src/tools/consent/toolConsent.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { consentSettings, toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const origin = "http://127.0.0.1:40123";
const webApp = "http://127.0.0.1:5173";
const origins = { page: origin, webApp };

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
    expect(requestProblem("POST", "/api/answer", { host: "127.0.0.1:40123", origin, "content-type": json }, origins)).toBeNull();
    expect(requestProblem("GET", "/", { host: "127.0.0.1:40123", "sec-fetch-site": "none" }, origins)).toBeNull();
    expect(requestProblem("GET", "/", { host: "attacker.example:40123" }, origins)).toMatch(/Host/);
    expect(requestProblem("GET", "/", { host: "localhost:40123" }, origins)).toMatch(/Host/);
    expect(requestProblem("POST", "/api/answer", { host: "127.0.0.1:40123", origin: webApp, "content-type": json }, origins)).toMatch(/another origin/);
    expect(requestProblem("POST", "/api/answer", { host: "127.0.0.1:40123", "sec-fetch-site": "cross-site", "content-type": json }, origins)).toMatch(/another site/);
    expect(requestProblem("POST", "/api/answer", { host: "127.0.0.1:40123", origin, "content-type": "text/plain" }, origins)).toMatch(/JSON/);
  });

  it("opens from the paired web app's link only: a top-level navigation to the page, named by the browser", () => {
    const navigation = { host: "127.0.0.1:40123", "sec-fetch-mode": "navigate", "sec-fetch-dest": "document" };
    // A local web app is same-site with the page (ports do not count); a deployed one is cross-site.
    expect(requestProblem("GET", "/", { ...navigation, "sec-fetch-site": "same-site", referer: `${webApp}/` }, origins)).toBeNull();
    const deployed = { page: origin, webApp: "https://dmw.example.org" };
    expect(requestProblem("GET", "/", { ...navigation, "sec-fetch-site": "cross-site", referer: "https://dmw.example.org/" }, deployed)).toBeNull();

    const otherSite = { ...navigation, "sec-fetch-site": "cross-site", referer: "https://attacker.example/" };
    expect(requestProblem("GET", "/", otherSite, origins)).toMatch(/another site/);
    expect(requestProblem("GET", "/", { ...navigation, "sec-fetch-site": "same-site", referer: "http://127.0.0.1:3000/" }, origins)).toMatch(/another site/);
    expect(requestProblem("GET", "/", { ...navigation, "sec-fetch-site": "same-site" }, origins)).toMatch(/another site/);
    const fromWebApp = { "sec-fetch-site": "same-site", referer: `${webApp}/` };
    expect(requestProblem("GET", "/", { host: "127.0.0.1:40123", ...fromWebApp, "sec-fetch-mode": "navigate", "sec-fetch-dest": "iframe" }, origins)).toMatch(/another site/);
    expect(requestProblem("GET", "/api/view", { host: "127.0.0.1:40123", ...fromWebApp, "sec-fetch-mode": "cors", "sec-fetch-dest": "empty" }, origins)).toMatch(/another site/);
    expect(requestProblem("GET", "/page.js", { ...navigation, ...fromWebApp }, origins)).toMatch(/another site/);
  });
});

describe("the approval page server", () => {
  let page: ApprovalPageServer | null = null;
  afterEach(async () => { await page?.stop(); page = null; });

  async function started(agents?: AgentControl, toolRuntimes?: ToolRuntimeControl, apiKeys?: ApiKeyControl) {
    const store = new ToolConsentStore(temporaryDirectory("approval-page"));
    const start = toolTurnStartMessage().payload;
    store.recordRequest(consentRequestOf({ ...start, provenance: { author: "Fictional author", reviewers: ["Fictional curator"] } }, null, new Date()));
    const links: string[] = [];
    page = await ApprovalPageServer.start(0, { store, settings: consentSettings(), webAppOrigin: webApp, logger: silentLogger, onSignInLinkRequested: (link) => { links.push(link); return Promise.resolve(false); }, ...(agents === undefined ? {} : { agents }), ...(toolRuntimes === undefined ? {} : { toolRuntimes }), ...(apiKeys === undefined ? {} : { apiKeys }) });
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
    expect(shell.body).toContain("DMW on this PC");
    expect(shell.body).not.toContain("fake_tool");
    expect(shell.headers["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(shell.headers["referrer-policy"]).toBe("no-referrer");
    expect(shell.headers["access-control-allow-origin"]).toBeUndefined();
    expect((await request(target, "GET", "/", { host: "rebound.example.invalid" })).status).toBe(403);
    expect((await request(target, "OPTIONS", "/api/answer", { origin: "http://127.0.0.1:5173" })).headers["access-control-allow-origin"]).toBeUndefined();
  });

  it("serves the shell in the browser's language, which the script reads from <html lang>", async () => {
    const { page: target } = await started();
    const english = await request(target, "GET", "/", { "accept-language": "en-GB,de;q=0.9" });
    expect(english.body).toContain('<html lang="en">');
    expect(english.body).toContain("<title>DMW on this PC</title>");
    const german = await request(target, "GET", "/", { "accept-language": "de-DE,de;q=0.9" });
    expect(german.body).toContain('<html lang="de">');
    expect(german.body).toContain("<title>DMW auf diesem PC</title>");
    expect(german.body).toContain("Diese Seite braucht JavaScript.");
  });

  it("opens from the web app's Approve on this PC, and shows a readable page to any other site", async () => {
    const { page: target } = await started();
    const navigation = { "sec-fetch-mode": "navigate", "sec-fetch-dest": "document" };
    const opened = await request(target, "GET", "/", { ...navigation, "sec-fetch-site": "same-site", referer: `${webApp}/` });
    expect(opened.status).toBe(200);
    expect(opened.body).toContain('<script src="/page.js"');

    const refused = await request(target, "GET", "/", { ...navigation, "sec-fetch-site": "cross-site", referer: "https://attacker.example/" });
    expect(refused.status).toBe(403);
    expect(refused.headers["content-type"]).toMatch(/^text\/html/);
    expect(refused.headers["content-security-policy"]).toContain("frame-ancestors 'none'");
    expect(refused.body).toContain("This page did not open.");
    expect(refused.body).toContain("dmw-connector tools page");
    expect(refused.body).not.toContain("<script");
    const missing = await request(target, "GET", "/nowhere", { ...navigation, "sec-fetch-site": "none" });
    expect([missing.status, missing.headers["content-type"]]).toEqual([404, "text/html; charset=utf-8"]);
    const fetched = await request(target, "GET", "/api/view", { "sec-fetch-site": "cross-site", "sec-fetch-dest": "empty" });
    expect([fetched.status, JSON.parse(fetched.body)]).toEqual([403, { problem: expect.stringMatching(/another site/) as unknown }]);
  });

  /** A request written byte for byte, so its target can be one no URL parser accepts. */
  function rawRequest(target: ApprovalPageServer, requestLine: string, headers: readonly string[] = []) {
    const { port, host } = new URL(target.origin);
    return new Promise<string>((resolve, reject) => {
      const socket = net.connect(Number(port), "127.0.0.1", () => {
        socket.end([requestLine, `Host: ${host}`, "Connection: close", ...headers, "", ""].join("\r\n"));
      });
      const chunks: Buffer[] = [];
      socket.on("data", (chunk: Buffer) => chunks.push(chunk));
      socket.on("end", () => { resolve(Buffer.concat(chunks).toString("utf8")); });
      socket.on("error", reject);
    });
  }

  it("answers a malformed request target with a JSON error and keeps serving", async () => {
    const { page: target } = await started();
    for (const [requestLine, headers] of [
      ["GET //[ HTTP/1.1", []],
      ["GET //[ HTTP/1.1", ["Sec-Fetch-Dest: document", "Accept: text/html"]],
      ["GET //[ HTTP/1.1", ["Accept: text/html"]],
      ["POST //[ HTTP/1.1", ["Content-Type: application/json", "Content-Length: 2"]],
    ] as const) {
      const answer = await rawRequest(target, requestLine, headers);
      expect(answer).toMatch(/^HTTP\/1\.1 400 /);
      expect(answer).toContain("application/json");
      expect(answer).toContain("not valid");
    }
    expect((await request(target, "GET", "/", {})).status).toBe(200);
  });

  it("keeps serving when its log cannot be written", async () => {
    const store = new ToolConsentStore(temporaryDirectory("approval-page-log"));
    const unwritable = new StructuredLogger({ write: () => { throw new Error("EIO: the log disk failed"); } });
    page = await ApprovalPageServer.start(0, { store, settings: consentSettings(), webAppOrigin: webApp, logger: unwritable, onSignInLinkRequested: () => Promise.resolve(false) });
    // A refusal is logged first, so the log failure is what fails the request.
    const refused = await request(page, "GET", "/", { "sec-fetch-site": "cross-site", "sec-fetch-dest": "empty" });
    expect([refused.status, JSON.parse(refused.body)]).toEqual([500, { problem: expect.stringMatching(/could not do that/) as unknown }]);
    expect((await request(page, "GET", "/", {})).status).toBe(200);
  });

  it("shows waiting tools and takes answers only with a session from a one-time link", async () => {
    const { page: target, store, start } = await started();
    const json = { "content-type": "application/json", origin: target.origin };
    expect((await request(target, "GET", "/api/view", {})).status).toBe(401);
    // What a waiting card sends: the request asks about the tool version and the SDK it brings (design T-1 (a)).
    const sdkDigest = sdkDigestOf(start.run.sdk.files);
    const answer = { tool_ref: start.run.tool.ref, target: { tool_ref: start.run.tool.ref, sdk_digest: sdkDigest }, answer: "approved", waiting_only: true };
    expect((await request(target, "POST", "/api/answer", json, answer)).status).toBe(401);

    const token = new URL(target.signInLink()).hash.replace("#unlock=", "");
    const signedIn = await request(target, "POST", "/api/session", json, { token });
    const { session } = JSON.parse(signedIn.body) as { session: string };
    expect((await request(target, "POST", "/api/session", json, { token })).status).toBe(401);
    const bearer = { ...json, authorization: `Bearer ${session}` };

    const view = await request(target, "GET", "/api/view", { authorization: `Bearer ${session}` });
    expect(JSON.parse(view.body)).toMatchObject({
      waiting: [{ tool_name: "fake_tool", author: "Fictional author", vouch: { text: expect.stringMatching(/^Written by/) as unknown }, rows: expect.arrayContaining([["Tool helpers", expect.stringContaining(sdkDigest)]]) as unknown }],
    });
    const german = await request(target, "GET", "/api/view", { authorization: `Bearer ${session}`, "accept-language": "de-DE,de;q=0.9,en;q=0.8" });
    expect(JSON.parse(german.body)).toMatchObject({ waiting: [{ vouch: { text: expect.stringMatching(/^Geschrieben von/) as unknown }, rows: expect.arrayContaining([["Laufzeit", expect.any(String)]]) as unknown }] });
    expect((await request(target, "POST", "/api/answer", { ...bearer, origin: "http://127.0.0.1:5173" }, answer)).status).toBe(403);
    expect((await request(target, "POST", "/api/answer", { ...bearer, "content-type": "text/plain" }, answer)).status).toBe(403);
    expect(store.answerFor(start.run.tool.ref)).toBeNull();

    const answered = await request(target, "POST", "/api/answer", bearer, answer);
    expect(answered.status).toBe(200);
    expect(store.answers()).toEqual([expect.objectContaining({ tool_ref: start.run.tool.ref, answer: "approved", via: "page" })]);
    expect(store.sdkAnswerFor(sdkDigest)).toBe("approved");
    expect(JSON.parse(answered.body)).toMatchObject({ waiting: [] });
  });

  it("connects the PC's agents only for the owner signed in to the page (F49)", async () => {
    const calls: string[] = [];
    const entries: AgentPageEntry[] = [{ agent_id: "claude-code", title: "Claude Agent", state: "not_logged_in", detail: "The agent asks for a login.", signing_in: false, hint: null, version: "2.1.311", program_missing: null, install_url: null, compatibility: "compatible", compatibility_detail: null, program_path: null, ownership: "user", adapter: null, program: null, permission: { chosen: null, modes: [{ value: "default", name: "Manual", description: null }], never_asks: "bypassPermissions" } }];
    const agents: AgentControl = {
      entries: () => entries,
      signIn: (agentId) => { calls.push(`sign-in ${agentId}`); return agentId === "claude-code" ? "started" : "not_available"; },
      signOut: (request) => { calls.push(`sign-out ${request.agent_id}`); return "started"; },
      setEnabled: (agentId, enabled) => { calls.push(`${agentId} ${String(enabled)}`); return true; },
      checkAgain: () => { calls.push("check again"); },
      setProgram: (agentId, program) => { calls.push(`${agentId} ${program}`); return agentId === "claude-code"; },
      setProgramPath: (agentId, programPath) => { calls.push(`${agentId} path ${programPath ?? "found"}`); return programPath !== "not a program"; },
      downloadProgram: (agentId) => { calls.push(`download ${agentId}`); return agentId === "claude-code"; },
      setPermissionMode: (agentId, mode) => { calls.push(`${agentId} mode ${mode}`); return mode === "default"; },
      agentsAtOnce: () => 5,
      setAgentsAtOnce: (value) => { calls.push(`at once ${String(value)}`); return true; },
    };
    const { page: target } = await started(agents);
    const json = { "content-type": "application/json", origin: target.origin };
    expect((await request(target, "POST", "/api/agents/sign-in", json, { agent_id: "claude-code" })).status).toBe(401);
    expect(calls).toEqual([]);

    const token = new URL(target.signInLink()).hash.replace("#unlock=", "");
    const { session } = JSON.parse((await request(target, "POST", "/api/session", json, { token })).body) as { session: string };
    const bearer = { ...json, authorization: `Bearer ${session}` };
    expect((await request(target, "POST", "/api/agents/sign-in", { ...bearer, origin: webApp }, { agent_id: "claude-code" })).status).toBe(403);
    const signedIn = await request(target, "POST", "/api/agents/sign-in", bearer, { agent_id: "claude-code" });
    expect(signedIn.status).toBe(200);
    expect(JSON.parse(signedIn.body)).toMatchObject({ agents: entries });
    expect((await request(target, "POST", "/api/agents/sign-in", bearer, { agent_id: "nobody" })).status).toBe(400);
    expect((await request(target, "POST", "/api/agents/enabled", bearer, { agent_id: "opencode", enabled: false })).status).toBe(200);
    expect((await request(target, "POST", "/api/agents/enabled", bearer, { agent_id: "../x", enabled: false })).status).toBe(400);
    expect((await request(target, "POST", "/api/agents/check", bearer, {})).status).toBe(200);
    expect((await request(target, "POST", "/api/agents/program", bearer, { agent_id: "claude-code", program: "own" })).status).toBe(200);
    expect((await request(target, "POST", "/api/agents/program", bearer, { agent_id: "claude-code", program: "latest" })).status).toBe(400);
    // "Choose the program…" (4 Nov): a path the owner points at; an empty one lets the connector find it again.
    expect((await request(target, "POST", "/api/agents/program-path", bearer, { agent_id: "claude-code", path: "C:\\Fictional\\claude.exe" })).status).toBe(200);
    expect((await request(target, "POST", "/api/agents/program-path", bearer, { agent_id: "claude-code", path: "not a program" })).status).toBe(400);
    expect((await request(target, "POST", "/api/agents/program-path", bearer, { agent_id: "claude-code", path: "  " })).status).toBe(200);
    for (const refused of [5, null, "x".repeat(4097)]) expect((await request(target, "POST", "/api/agents/program-path", bearer, { agent_id: "claude-code", path: refused })).status).toBe(400);
    expect((await request(target, "POST", "/api/agents/download", bearer, { agent_id: "claude-code" })).status).toBe(200);
    expect((await request(target, "POST", "/api/agents/permission-mode", bearer, { agent_id: "claude-code", mode: "default" })).status).toBe(200);
    expect((await request(target, "POST", "/api/agents/permission-mode", bearer, { agent_id: "claude-code", mode: "not-offered" })).status).toBe(400);
    expect((await request(target, "POST", "/api/agents/permission-mode", bearer, { agent_id: "claude-code", mode: "" })).status).toBe(400);
    // Agents at once (CN-14): a number from 1, or no limit; nothing else is written.
    const atOnce = await request(target, "POST", "/api/agents/at-once", bearer, { agents_at_once: 8 });
    expect([atOnce.status, JSON.parse(atOnce.body)]).toMatchObject([200, { agents_at_once: 5 }]);
    expect((await request(target, "POST", "/api/agents/at-once", bearer, { agents_at_once: "unlimited" })).status).toBe(200);
    for (const refused of [0, 2.5, "8", null]) expect((await request(target, "POST", "/api/agents/at-once", bearer, { agents_at_once: refused })).status).toBe(400);
    expect(calls).toEqual(["sign-in claude-code", "sign-in nobody", "opencode false", "check again", "claude-code own", "claude-code path C:\\Fictional\\claude.exe", "claude-code path not a program", "claude-code path found", "download claude-code", "claude-code mode default", "claude-code mode not-offered", "at once 8", "at once unlimited"]);
  });

  it("shows whether Python tools can run here, and sets them up only for the owner signed in (plan CI-4.6)", async () => {
    const downloads: string[] = [];
    const entry: ToolRuntimePageEntry = { runtime: "python", state: "not_downloaded", version: "uv 0.9.17", size_bytes: 20_000_000, received_bytes: 0, problem: null };
    const toolRuntimes: ToolRuntimeControl = { entries: () => [entry], download: (runtime) => { downloads.push(runtime); return true; } };
    const { page: target } = await started(undefined, toolRuntimes);
    const json = { "content-type": "application/json", origin: target.origin };
    expect((await request(target, "POST", "/api/tool-runtimes/download", json, { runtime: "python" })).status).toBe(401);
    const token = new URL(target.signInLink()).hash.replace("#unlock=", "");
    const { session } = JSON.parse((await request(target, "POST", "/api/session", json, { token })).body) as { session: string };
    const bearer = { ...json, authorization: `Bearer ${session}` };
    expect(JSON.parse((await request(target, "GET", "/api/view", bearer)).body)).toMatchObject({ tool_runtimes: [entry] });
    expect((await request(target, "POST", "/api/tool-runtimes/download", bearer, { runtime: "node" })).status).toBe(400);
    expect((await request(target, "POST", "/api/tool-runtimes/download", bearer, { runtime: "python" })).status).toBe(200);
    expect(downloads).toEqual(["python"]);
  });

  it("takes an API key on this PC only for the owner signed in, stores only what the provider accepts, and never echoes it (DR-C-08)", async () => {
    const saved: string[] = [];
    const entry: ApiKeyPageEntry = { key_name: "fictional_key", providers: [{ api: "anthropic", host: "api.anthropic.example" }], stored: false };
    const apiKeys: ApiKeyControl = {
      entries: () => [entry],
      save: (keyName, key) => {
        saved.push(keyName);
        if (keyName !== "fictional_key") return Promise.resolve(null);
        return Promise.resolve(key === "sk-fictional-good" ? { outcome: "stored" as const } : { outcome: "refused" as const, detail: "The provider refused the key." });
      },
    };
    const { page: target } = await started(undefined, undefined, apiKeys);
    const json = { "content-type": "application/json", origin: target.origin };
    expect((await request(target, "POST", "/api/keys/save", json, { key_name: "fictional_key", key: "sk-fictional-good" })).status).toBe(401);
    const token = new URL(target.signInLink()).hash.replace("#unlock=", "");
    const { session } = JSON.parse((await request(target, "POST", "/api/session", json, { token })).body) as { session: string };
    const bearer = { ...json, authorization: `Bearer ${session}` };
    expect(JSON.parse((await request(target, "GET", "/api/view", bearer)).body)).toMatchObject({ api_keys: [entry] });
    expect((await request(target, "POST", "/api/keys/save", bearer, { key_name: "fictional_key", key: "" })).status).toBe(400);
    expect((await request(target, "POST", "/api/keys/save", bearer, { key_name: "other_key", key: "sk-fictional-good" })).status).toBe(400);
    const refused = await request(target, "POST", "/api/keys/save", bearer, { key_name: "fictional_key", key: "sk-fictional-bad" });
    expect(refused.status).toBe(422);
    expect(refused.body).not.toContain("sk-fictional-bad");
    expect((await request(target, "POST", "/api/keys/save", bearer, { key_name: "fictional_key", key: "sk-fictional-good" })).status).toBe(200);
    expect(saved).toEqual(["other_key", "fictional_key", "fictional_key"]);
  });

  it("sends a sign-in link to the owner, never to the asker, at most every few seconds", async () => {
    const { page: target, links } = await started();
    const json = { "content-type": "application/json" };
    const first = await request(target, "POST", "/api/sign-in-link", json, {});
    expect(first.status).toBe(202);
    expect(JSON.parse(first.body)).toEqual({ sent: true, browser_opened: false });
    expect(first.body).not.toContain("unlock");
    expect(links).toHaveLength(1);
    expect(links[0]).toMatch(new RegExp(`^${target.origin}/#unlock=[A-Za-z0-9_-]{43}$`));
    expect((await request(target, "POST", "/api/sign-in-link", json, {})).status).toBe(429);
  });
});

describe("opening the owner's browser (open_browser)", () => {
  it.each([["never", 0], ["on_request", 1]] as const)("with %s, a requested sign-in link opens the browser %i times; it is always printed", async (openBrowser, opened) => {
    const folder = temporaryDirectory("approval-page-open");
    const lines: string[] = [];
    const openedLinks: string[] = [];
    const settings = consentSettings({ page: { enabled: true, port: 0, open_browser: openBrowser } });
    const running = await startApprovalPage(settings, new ToolConsentStore(folder), folder, "http://127.0.0.1:5173", silentLogger, (line) => lines.push(line), (link) => { openedLinks.push(link); return Promise.resolve(true); });
    try {
      const response = await fetch(new URL("/api/sign-in-link", running.url ?? ""), { method: "POST", headers: { "content-type": "application/json" }, body: "{}" });
      expect(response.status).toBe(202);
      expect(await response.json()).toEqual({ sent: true, browser_opened: opened === 1 });
      expect(openedLinks).toHaveLength(opened);
      expect(lines.some((line) => /#unlock=/.test(line))).toBe(true);
      // The command it advertises names its server, which may not be the one paired last (F118).
      expect(lines.some((line) => line.includes("dmw-connector tools page --server http://127.0.0.1:5173"))).toBe(true);
    } finally {
      await running.stop();
    }
  });
});

describe("opening the page when the person asks for it (tray, web app through the server: F85)", () => {
  it.each([
    ["on_request", true, "opened", 1, "too_soon"],
    ["on_request", false, "no_browser", 0, "too_soon"],
    // Nothing opens with `never`, so asking again soon gets the same truthful answer.
    ["never", true, "browser_never", 0, "browser_never"],
  ] as const)("with %s and a browser that can open: %s, it answers %s, and the link is printed", async (openBrowser, canOpen, outcome, opened, again) => {
    const folder = temporaryDirectory("approval-page-asked");
    const lines: string[] = [];
    const openedLinks: string[] = [];
    const settings = consentSettings({ page: { enabled: true, port: 0, open_browser: openBrowser } });
    const running = await startApprovalPage(settings, new ToolConsentStore(folder), folder, "http://127.0.0.1:5173", silentLogger, (line) => lines.push(line), (link) => {
      if (canOpen) openedLinks.push(link);
      return Promise.resolve(canOpen);
    });
    try {
      expect(await running.openSignedIn("agents")).toBe(outcome);
      expect(openedLinks).toHaveLength(opened);
      const signInLink = /#unlock=[A-Za-z0-9_-]{43}&section=agents$/;
      expect(lines.some((line) => signInLink.test(line))).toBe(true);
      expect(await running.openSignedIn("agents")).toBe(again);
    } finally {
      await running.stop();
    }
  });

  it("can't open a browser on a PC without a desktop, or with a browser program or script that isn't there", async () => {
    const nowhere = temporaryDirectory("no-browser");
    expect(await openInBrowser("http://127.0.0.1:1/", { browser: undefined, display: false }, "linux")).toBe(false);
    expect(await openInBrowser("http://127.0.0.1:1/", { browser: path.join(nowhere, "no-such-browser.exe"), display: true })).toBe(false);
    // The script's launcher (Node) starts, then fails at once.
    expect(await openInBrowser("http://127.0.0.1:1/", { browser: path.join(nowhere, "no-such-browser.mjs"), display: true })).toBe(false);
  });
});

describe("what the owner is told about a requested sign-in link", () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it("does not claim the browser opened when an older connector does not say", async () => {
    // A connector from before `browser_opened`, as fa2c1bec built it: with open_browser =
    // "never" it opened nothing, and its answer has no field telling.
    const older = http.createServer((_, response) => {
      response.writeHead(202, { "Content-Type": "application/json" });
      response.end(JSON.stringify({ sent: true }));
    });
    await new Promise<void>((resolve) => { older.listen(0, "127.0.0.1", resolve); });
    const folder = temporaryDirectory("approval-page-older");
    writePageAddress(folder, `http://127.0.0.1:${String((older.address() as net.AddressInfo).port)}/`);
    const printed: string[] = [];
    vi.spyOn(console, "log").mockImplementation((line: string) => { printed.push(line); });
    try {
      expect(await openPage(folder, "http://127.0.0.1:5173")).toBe(0);
      expect(printed.join("\n")).toMatch(/printed a one-time sign-in link in its window, and may have opened it/);
      expect(printed.join("\n")).not.toMatch(/The connector opened/);
    } finally {
      await new Promise<void>((resolve) => { older.close(() => { resolve(); }); });
    }
  });

  it.each([
    ["never", /printed a one-time sign-in link in its window/, /print a one-time sign-in link in its window/],
    ["on_request", /opened http:\/\/127\.0\.0\.1:\d+\/ in your browser/, /opens a signed-in page in your browser/],
  ] as const)("with %s, tools page and the refusal page say what happens", async (openBrowser, toolsPageLine, refusalLine) => {
    const folder = temporaryDirectory("approval-page-words");
    const settings = consentSettings({ page: { enabled: true, port: 0, open_browser: openBrowser } });
    const running = await startApprovalPage(settings, new ToolConsentStore(folder), folder, "http://127.0.0.1:5173", silentLogger, () => undefined, () => Promise.resolve(true));
    const printed: string[] = [];
    vi.spyOn(console, "log").mockImplementation((line: string) => { printed.push(line); });
    try {
      expect(await openPage(folder, "http://127.0.0.1:5173")).toBe(0);
      expect(printed.join("\n")).toMatch(toolsPageLine);
      const refused = await fetch(new URL("/nowhere", running.url ?? ""), { headers: { "sec-fetch-dest": "document", "sec-fetch-site": "none" } });
      expect(await refused.text()).toMatch(refusalLine);
    } finally {
      await running.stop();
    }
  });
});
