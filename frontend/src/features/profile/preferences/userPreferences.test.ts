// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../../../api/access/decisionFixtures";
import type { BrowserSession } from "../../../api/accountsApi";
import { listenForEndedSession, rememberSession } from "../../../api/http/sessionCredentials";
import type { SessionState } from "../../../session/sessionMachine";
import { changePreferences, useUserPreferences, type PreferencesSnapshot } from "./userPreferences";

/**
 * The settings store against a fictional server behind `fetch`, through the real HTTP client
 * and session credentials. Each request waits until the test answers it, so answers can
 * arrive in any order, or after their session.
 */

const tab = vi.hoisted((): { session: SessionState } => ({ session: { status: "signedOut" } }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: tab.session }) }));

const ERIKA = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a";
const MAX = "0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9b";
const CODEX = { routeKind: "agent", route: "codex", modelId: "fictional-model" } as const;
const CODEX_BODY = { route_kind: "agent", route: "codex", model_id: "fictional-model" };

interface SentRequest {
  readonly method: string;
  readonly body: unknown;
  readonly answer: (status: number, body: unknown) => void;
}

const sent: SentRequest[] = [];
const fetchMock = vi.fn<typeof fetch>((_input, init) => new Promise<Response>((resolve) => {
  sent.push({
    method: init?.method ?? "GET",
    body: typeof init?.body === "string" ? JSON.parse(init.body) : null,
    answer: (status, body) => {
      resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": status < 400 ? "application/json" : "application/problem+json" } }));
    },
  });
}));
const sessionEnded = vi.fn();
let container: HTMLDivElement;
let root: Root;
let shown: PreferencesSnapshot;

function Probe({ seen }: { seen: (snapshot: PreferencesSnapshot) => void }) {
  seen(useUserPreferences());
  return null;
}

function browserSession(userId: string): BrowserSession {
  return {
    account: { userId, email: "person@example.org", displayName: "Fictional Person", accountRole: "member" },
    csrfToken: `fictional-csrf-token-${String(Math.random())}`,
    expiresAt: "2026-12-01T10:00:00Z",
    decisions: allowing([]),
  };
}

/** What the session provider does: the credentials first, then the views see the new session. */
async function enter(session: BrowserSession | null) {
  rememberSession(session);
  tab.session = session === null ? { status: "signedOut" } : { status: "signedIn", session };
  await act(async () => {
    root.render(createElement(Probe, { seen: (snapshot) => { shown = snapshot; } }));
    await Promise.resolve();
  });
}

function settingsOf(userId: string, overrides: Record<string, unknown> = {}) {
  return {
    user_id: userId,
    workflow_graph_density: "standard",
    workflow_graph_layout: "horizontal",
    personal_memory_policy: "off",
    open_help_in_new_tab: true,
    open_content_in_new_tab: true,
    auto_settle_after: "off",
    favourite_workflows: [],
    starred_llms: [],
    reasoning_levels: [],
    installation_reasoning_levels: [],
    ...overrides,
  };
}

/** Lets every waiting step of the store run: a change goes to the server after the ones before it. */
async function settle() {
  await act(async () => {
    for (let turn = 0; turn < 20; turn += 1) await Promise.resolve();
  });
}

/** Answers the `index`-th request sent, and lets every waiting step run. */
async function answer(index: number, status: number, body: unknown) {
  const request = sent[index];
  if (request === undefined) throw new Error(`Request ${String(index)} was never sent.`);
  request.answer(status, body);
  await settle();
}

/** Presses each change at once, as fast clicks would, then lets the store send what it may. */
async function press(...changes: Parameters<typeof changePreferences>[0][]) {
  await act(async () => {
    for (const change of changes) void changePreferences(change);
    await Promise.resolve();
  });
  await settle();
}

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  listenForEndedSession(sessionEnded);
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  rememberSession(null);
  listenForEndedSession(null);
  sent.length = 0;
  fetchMock.mockClear();
  sessionEnded.mockReset();
  vi.unstubAllGlobals();
});

// Spec: review P1 (composer collapse, 30 Nov): two tabs share one session cookie. This tab knows Erika; another tab signs
// in as Max and replaces the cookie, so the server answers with Max's settings. They never show as Erika's, and this tab's
// session has ended.
it("refuses another account's settings after another tab replaced the session cookie", async () => {
  await enter(browserSession(ERIKA));
  expect(sent.map((request) => request.method)).toEqual(["GET"]);
  await answer(0, 200, settingsOf(MAX, { workflow_graph_layout: "vertical", starred_llms: [CODEX_BODY] }));
  expect(shown.preferences.workflowGraphLayout).toBe("horizontal");
  expect(shown.preferences.starredLlms).toEqual([]);
  expect(shown.status).not.toBe("loaded");
  expect(sessionEnded).toHaveBeenCalledOnce();
});

// Spec: review P2: sign-out forgets the settings although no view is left to forget them, and signing in again to the same
// account reads them afresh; the previous session's late answer is not taken.
it("forgets the settings with the session, and drops a late answer of the previous session of the same account", async () => {
  await enter(browserSession(ERIKA));
  await answer(0, 200, settingsOf(ERIKA, { workflow_graph_layout: "vertical" }));
  expect(shown.preferences.workflowGraphLayout).toBe("vertical");
  await press({ workflowGraphDensity: "compact" });
  expect(sent[1]?.method).toBe("PATCH");

  act(() => {
    root.unmount();
  });
  rememberSession(null);
  root = createRoot(container);
  await enter(browserSession(ERIKA));
  expect(shown.preferences).toMatchObject({ workflowGraphLayout: "horizontal", workflowGraphDensity: "standard" });
  expect(sent[2]?.method).toBe("GET");

  await answer(1, 200, settingsOf(ERIKA, { workflow_graph_layout: "vertical", workflow_graph_density: "compact" }));
  expect(shown.status).toBe("loading");
  expect(shown.preferences.workflowGraphDensity).toBe("standard");
  await answer(2, 200, settingsOf(ERIKA, { workflow_graph_layout: "vertical", workflow_graph_density: "detailed" }));
  expect(shown.status).toBe("loaded");
  expect(shown.preferences.workflowGraphDensity).toBe("detailed");
  expect(sessionEnded).not.toHaveBeenCalled();
});

// Spec: review P3: a Workflow star and an LLM star pressed one after the other. The second goes to the server once the first
// is answered, so the last answer is the newest state, and the LLM star is never dropped from the display.
it("sends changes one at a time, in their order, and keeps every acknowledged star shown", async () => {
  await enter(browserSession(ERIKA));
  await answer(0, 200, settingsOf(ERIKA));
  await press({ favouriteWorkflow: { workflow: "fictional-workflow", favourite: true } }, { starredLlm: { llm: CODEX, starred: true } });
  expect(sent).toHaveLength(2);
  expect(shown.preferences.favouriteWorkflows.has("fictional-workflow")).toBe(true);
  expect(shown.preferences.starredLlms).toEqual([CODEX]);

  await answer(1, 200, settingsOf(ERIKA, { favourite_workflows: ["fictional-workflow"] }));
  expect(sent[2]?.body).toEqual({ starred_llm: { llm: CODEX_BODY, starred: true } });
  expect(shown.preferences.starredLlms).toEqual([CODEX]);
  await answer(2, 200, settingsOf(ERIKA, { favourite_workflows: ["fictional-workflow"], starred_llms: [CODEX_BODY] }));
  expect(shown.saving).toBe(false);
  expect(shown.preferences.starredLlms).toEqual([CODEX]);
  expect(shown.preferences.favouriteWorkflows.has("fictional-workflow")).toBe(true);
});

// Spec: review P3: a second press on the same LLM star while the first saves is sent after it, so storage ends as pressed last.
it("sends opposite presses on one LLM star in the order pressed", async () => {
  await enter(browserSession(ERIKA));
  await answer(0, 200, settingsOf(ERIKA));
  await press({ starredLlm: { llm: CODEX, starred: true } }, { starredLlm: { llm: CODEX, starred: false } });
  // The unstar waits: sent together, the server could keep them in either order.
  expect(sent).toHaveLength(2);
  expect(shown.preferences.starredLlms).toEqual([]);
  await answer(1, 200, settingsOf(ERIKA, { starred_llms: [CODEX_BODY] }));
  expect(shown.preferences.starredLlms).toEqual([]);
  await answer(2, 200, settingsOf(ERIKA));
  expect(sent.slice(1).map((request) => request.body)).toEqual([
    { starred_llm: { llm: CODEX_BODY, starred: true } },
    { starred_llm: { llm: CODEX_BODY, starred: false } },
  ]);
  expect(shown.preferences.starredLlms).toEqual([]);
});

// Spec: a refused change goes back by itself; the change made after it stays.
it("takes back only the refused change", async () => {
  await enter(browserSession(ERIKA));
  await answer(0, 200, settingsOf(ERIKA));
  await press({ workflowGraphLayout: "vertical" }, { workflowGraphDensity: "compact" });
  await answer(1, 503, { type: "about:blank", title: "Unavailable", status: 503, code: "service_unavailable", detail: "Fictional.", instance: "/", request_id: "fictional", details: {} });
  expect(shown.preferences).toMatchObject({ workflowGraphLayout: "horizontal", workflowGraphDensity: "compact" });
  expect(shown.error).not.toBeNull();
  await answer(2, 200, settingsOf(ERIKA, { workflow_graph_density: "compact" }));
  expect(shown.preferences).toMatchObject({ workflowGraphLayout: "horizontal", workflowGraphDensity: "compact" });
  expect(shown.error).toBeNull();
});
