import http from "node:http";
import type { AddressInfo } from "node:net";

import type { ToolConsentConfiguration } from "../config/generated/connectorConfiguration.js";
import type { Logger } from "../logging/logger.js";
import type { WebAppAnswers } from "../protocol/messages.js";
import type { ToolConsentStore } from "../tools/consent/consentStore.js";
import { agentPageActionOf, applyAgentPageAction, type AgentControl, type AgentPageEntry, type AgentsAtOnce } from "./agentControl.js";
import { apiKeyActionOf, type ApiKeyControl, type ApiKeyPageEntry } from "./apiKeyControl.js";
import { PageAccess, requestProblem, Throttle } from "./pageAccess.js";
import { pageAssetOf } from "./pageAssets.js";
import { pageLanguageOf, type PageLanguage } from "./pageTexts.js";
import { applyPageAction, approvalPageView, pageActionOf, type ApprovalPageView } from "./pageView.js";
import { refusalPageHtml } from "./refusalPage.js";
import { toolRuntimeActionOf, type ToolRuntimeControl, type ToolRuntimePageEntry } from "./toolRuntimeControl.js";

const maximumBodyBytes = 16 * 1024;
const signInLinkIntervalMilliseconds = 10 * 1000;

/** No inline script, no framing, nothing loaded from elsewhere; the token never leaves in a Referer. */
const securityHeaders: Readonly<Record<string, string>> = {
  "Content-Security-Policy":
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  "X-Frame-Options": "DENY",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Cross-Origin-Opener-Policy": "same-origin",
  "Cross-Origin-Resource-Policy": "same-origin",
  "Cache-Control": "no-store",
};

export interface ApprovalPageOptions {
  readonly store: ToolConsentStore;
  readonly settings: ToolConsentConfiguration;
  /** The DMW web app the connector is paired with: its **Approve on this PC** link may open the page (TA-4). */
  readonly webAppOrigin: string;
  readonly logger: Logger;
  /**
   * Someone asked for a sign-in link (the locked page, or `tools page`); show it to the
   * owner. Whether it opened the owner's browser too, so the asker is told what happened.
   */
  /** Resolves whether a browser started with the link. */
  readonly onSignInLinkRequested: (link: string) => Promise<boolean>;
  /** The PC's agents (F49); without it the page shows tool approvals only. */
  readonly agents?: AgentControl;
  /** The PC's tool runtimes (plan CI-4.6); without it the page shows none. */
  readonly toolRuntimes?: ToolRuntimeControl;
  /** The PC's API keys (DR-C-08); without it the page shows none. */
  readonly apiKeys?: ApiKeyControl;
  readonly now?: () => Date;
  readonly access?: PageAccess;
}

/**
 * The PC owner's tool approval page (connector.md TA-1), served by `run` on 127.0.0.1 and
 * never through the server. Every request must pass `requestProblem`; everything but the
 * page's own files and the sign-in steps needs a session from a one-time link.
 */
export class ApprovalPageServer {
  private readonly access: PageAccess;
  private readonly signInThrottle = new Throttle(signInLinkIntervalMilliseconds);
  private readonly now: () => Date;

  private constructor(
    private readonly server: http.Server,
    private readonly options: ApprovalPageOptions,
    readonly origin: string,
  ) {
    this.access = options.access ?? new PageAccess();
    this.now = options.now ?? (() => new Date());
  }

  /** Listens on 127.0.0.1 at `port` (0: a free one). */
  static async start(port: number, options: ApprovalPageOptions): Promise<ApprovalPageServer> {
    const server = http.createServer();
    await new Promise<void>((resolve, reject) => {
      server.once("error", reject);
      server.listen(port, "127.0.0.1", () => { server.off("error", reject); resolve(); });
    });
    const address = server.address() as AddressInfo;
    const page = new ApprovalPageServer(server, options, `http://127.0.0.1:${String(address.port)}`);
    server.on("request", (request, response) => {
      // A failed request (an aborted upload, an unreadable answers file) must never stop `run`,
      // nor may a failing log or answer on the way out.
      page.handle(request, response).catch((error: unknown) => {
        try {
          options.logger.log("error", "approval_page_request_failed", { problem: error instanceof Error ? error.message : "unknown" });
        } catch {
          // The log is unwritable; the answer below still goes out.
        }
        try {
          if (!response.headersSent) page.refuse(request, response, 500, "The page could not do that; see the connector log.");
          else response.destroy();
        } catch {
          // Answering failed as well: drop the connection rather than stop `run`.
          response.destroy();
        }
      });
    });
    return page;
  }

  /** The address the web app may link to: no token, so it opens the locked page or a signed-in one. */
  get url(): string {
    return `${this.origin}/`;
  }

  /** A fresh one-time sign-in link; the token is in the fragment, so no server or log sees it. */
  signInLink(): string {
    return `${this.origin}/#unlock=${this.access.issueUnlockToken()}`;
  }

  async stop(): Promise<void> {
    this.server.closeAllConnections();
    await new Promise<void>((resolve) => { this.server.close(() => { resolve(); }); });
  }

  async handle(request: http.IncomingMessage, response: http.ServerResponse): Promise<void> {
    const method = request.method ?? "GET";
    const path = pathOf(request);
    if (path === null) {
      this.send(response, 400, { problem: "The request's address is not valid." });
      return;
    }
    const isWrite = method === "POST";
    const language = pageLanguageOf(request.headers["accept-language"]);
    const problem = requestProblem(method, path, request.headers, { page: this.origin, webApp: this.options.webAppOrigin });
    if (problem !== null) {
      this.options.logger.log("warn", "approval_page_request_refused", { path, problem });
      this.refuse(request, response, 403, problem);
      return;
    }
    if (method === "GET") {
      const asset = pageAssetOf(path, language, this.options.webAppOrigin);
      if (asset !== undefined) {
        this.sendText(response, asset.contentType, asset.body);
        return;
      }
      if (path === "/api/view" && this.access.authorizes(request.headers.authorization)) {
        this.send(response, 200, this.view(language));
        return;
      }
    }
    if (!isWrite) {
      this.refuse(request, response, path.startsWith("/api/") ? 401 : 404, "Not found, or not signed in.");
      return;
    }
    const body = await readJsonBody(request);
    if (body === undefined) {
      this.send(response, 400, { problem: "The body is not JSON of at most 16 KB." });
      return;
    }
    await this.write(path, body, request.headers.authorization, language, response);
  }

  private async write(path: string, body: unknown, authorization: string | undefined, language: PageLanguage, response: http.ServerResponse): Promise<void> {
    if (path === "/api/session") {
      const token = (body as { token?: unknown } | null)?.token;
      const session = typeof token === "string" ? this.access.redeem(token) : null;
      if (session === null) this.send(response, 401, { problem: "The sign-in link was used or has expired. Ask for a new one." });
      else this.send(response, 200, { session });
      return;
    }
    if (path === "/api/sign-in-link") {
      if (!this.signInThrottle.tryNow()) {
        this.send(response, 429, { problem: "A link was just sent. Wait a few seconds." });
        return;
      }
      const browserOpened = await this.options.onSignInLinkRequested(this.signInLink());
      this.send(response, 202, { sent: true, browser_opened: browserOpened });
      return;
    }
    if (!this.access.authorizes(authorization)) {
      this.send(response, 401, { problem: "Not signed in." });
      return;
    }
    const agentAction = this.options.agents === undefined ? null : agentPageActionOf(path, body);
    if (agentAction !== null && this.options.agents !== undefined) {
      if (!applyAgentPageAction(this.options.agents, agentAction)) {
        this.send(response, 400, { problem: "That agent is not on this PC, or that is already under way." });
        return;
      }
      this.options.logger.log("info", "approval_page_agent_action", { action: agentAction.kind, agent_id: "agent_id" in agentAction ? agentAction.agent_id : null });
      this.send(response, 200, this.view(language));
      return;
    }
    const keyAction = this.options.apiKeys === undefined ? null : apiKeyActionOf(path, body);
    if (keyAction !== null && this.options.apiKeys !== undefined) {
      // The key is checked with the provider first and never logged; only its name is.
      const saving = await this.options.apiKeys.save(keyAction.key_name, keyAction.key);
      if (saving === null) this.send(response, 400, { problem: "No API route on this PC uses that key." });
      else if (saving.outcome === "refused") this.send(response, 422, { problem: "The provider did not accept this key. Nothing was stored. " + saving.detail });
      else this.send(response, 200, this.view(language));
      return;
    }
    const runtimeAction = this.options.toolRuntimes === undefined ? null : toolRuntimeActionOf(path, body);
    if (runtimeAction !== null && this.options.toolRuntimes !== undefined) {
      if (!this.options.toolRuntimes.download(runtimeAction.runtime)) {
        this.send(response, 400, { problem: "That is ready already, or under way." });
        return;
      }
      this.options.logger.log("info", "approval_page_tool_runtime_download", { runtime: runtimeAction.runtime });
      this.send(response, 200, this.view(language));
      return;
    }
    const action = pageActionOf(path, body);
    const result = action === null ? "not_offered" : applyPageAction(this.options.store, action, this.now());
    if (result === "answered_meanwhile") {
      this.send(response, 409, { problem: "It was answered meanwhile, in the terminal or in the web app." });
      return;
    }
    if (action === null || result === "not_offered") {
      this.send(response, 400, { problem: "Nothing on this page matches that answer." });
      return;
    }
    this.options.logger.log("info", "approval_page_answer", { action: action.kind, tool_ref: "tool_ref" in action ? action.tool_ref : null });
    this.send(response, 200, this.view(language));
  }

  /** Everything the signed-in page shows, in its language: tool approvals and whether the web app may answer them (TA-6), the PC's agents (F49) and its tool runtimes. */
  private view(language: PageLanguage): ApprovalPageView & { readonly web_app_answers: WebAppAnswers; readonly agents: readonly AgentPageEntry[]; readonly agents_at_once: AgentsAtOnce | null; readonly tool_runtimes: readonly ToolRuntimePageEntry[]; readonly api_keys: readonly ApiKeyPageEntry[] } {
    return {
      ...approvalPageView(this.options.store, this.options.webAppOrigin, language),
      web_app_answers: this.options.settings.web_app_answers,
      agents: this.options.agents?.entries() ?? [],
      agents_at_once: this.options.agents?.agentsAtOnce() ?? null,
      tool_runtimes: this.options.toolRuntimes?.entries() ?? [],
      api_keys: this.options.apiKeys?.entries() ?? [],
    };
  }

  /** A refusal: a readable page for a browser opening an address, JSON for the page's script. */
  refuse(request: http.IncomingMessage, response: http.ServerResponse, status: number, problem: string): void {
    if (!isDocumentNavigation(request)) {
      this.send(response, status, { problem });
      return;
    }
    response.writeHead(status, { ...securityHeaders, "Content-Type": "text/html; charset=utf-8" });
    response.end(refusalPageHtml(problem, this.options.webAppOrigin, this.options.settings.page.open_browser));
  }

  send(response: http.ServerResponse, status: number, body: unknown): void {
    response.writeHead(status, { ...securityHeaders, "Content-Type": "application/json; charset=utf-8" });
    response.end(JSON.stringify(body));
  }

  private sendText(response: http.ServerResponse, contentType: string, body: string): void {
    response.writeHead(200, { ...securityHeaders, "Content-Type": contentType });
    response.end(body);
  }
}

/** The request target's path; `null` for a target no URL parser accepts, such as `//[`. */
function pathOf(request: http.IncomingMessage): string | null {
  const target = request.url ?? "/";
  return URL.canParse(target, "http://page") ? new URL(target, "http://page").pathname : null;
}

/**
 * Whether the browser is opening an address to show it: `Sec-Fetch-Dest: document`, or for
 * a browser that sends no fetch metadata, a GET outside the API that accepts HTML. An
 * invalid target is no page: its refusal is JSON.
 */
function isDocumentNavigation(request: http.IncomingMessage): boolean {
  const destination = request.headers["sec-fetch-dest"];
  if (destination !== undefined) return destination === "document";
  const path = pathOf(request);
  return request.method === "GET" && path !== null && !path.startsWith("/api/") && (request.headers.accept?.includes("text/html") ?? false);
}

async function readJsonBody(request: http.IncomingMessage): Promise<unknown> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of request as AsyncIterable<Buffer>) {
    size += chunk.length;
    if (size > maximumBodyBytes) return undefined;
    chunks.push(chunk);
  }
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf8")) as unknown;
  } catch {
    return undefined;
  }
}
