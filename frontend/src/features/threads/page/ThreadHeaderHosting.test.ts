// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { approveHostRequest } from "../../../api/threads/threadHostingApi";
import type * as IncomingHostOffers from "../hosting/incomingHostOffers";
import ThreadHeader from "./ThreadHeader";
import { ThreadContext, type ThreadContextValue } from "./threadPageContext";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../shell/workspace", () => ({ useTabTitle: () => undefined, WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children) }));
vi.mock("../status/ThreadStatusBadge", () => ({ default: () => null }));
vi.mock("../runGraph/RunGraphButton", () => ({ default: () => null }));
vi.mock("../llmChoice/RunsWithCard", () => ({ ThreadDefaultRunsWith: () => null }));
vi.mock("../../../api/access/accessRequestsApi", () => ({ listOwnRequests: vi.fn(() => Promise.resolve([])) }));
vi.mock("../../../api/connectorsApi", () => ({ listConnectors: vi.fn(() => Promise.resolve([])) }));
vi.mock("../../connectors/setup/ConnectorSetupButton", () => ({ default: () => "set up my PC" }));
vi.mock("../../../api/threads/threadHostingApi", () => ({
  listThreadHostOffers: vi.fn(() => Promise.resolve([])),
  readAutomaticHost: vi.fn(() => Promise.resolve(null)),
  approveHostRequest: vi.fn(() => Promise.resolve({})),
  declineHostOffer: vi.fn(() => Promise.resolve({})),
}));
/** What waits in the viewer's inbox for this Run. */
const INBOX = vi.hoisted(() => {
  const inbox: { offers: unknown[] } = { offers: [] };
  return inbox;
});
vi.mock("../hosting/incomingHostOffers", async (importOriginal) => ({
  ...(await importOriginal<typeof IncomingHostOffers>()),
  useHostOfferInbox: () => ({ offers: INBOX.offers, checkedAt: 0, error: null }),
  useShownHostOffer: () => null,
}));

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  INBOX.offers = [];
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

const REMEDY = { needs: "release", holders: ["Administrators"], deciders: ["Bruno Beispiel"], can_request: false };
const ALLOWED = { refusal: null, concern: null, remedy: null };

/** The header of Bruno's saved release Run, whose process schema needs no DMW Connector, as `viewer` reads it. */
async function show(viewer: string, actions: readonly Record<string, unknown>[]): Promise<void> {
  const overview = {
    threadId: "thread-1", projectId: "fictional-project", title: "Release the fictional register", host: "bruno", state: "saved",
    attachedConnector: null, workflow: null, parent: null, importedExample: null, bindings: { subject: null },
    projection: { open_human_step: null }, needs: { connector: false, llm: false }, viewer: { actions },
    settings: { route: null, fallback_routes: [], permission_profile: "default" },
  };
  const context = {
    threadId: "thread-1", overview, currentUserId: viewer, viewerIsHost: viewer === "bruno", nameOf: () => "Bruno Beispiel",
    workflowName: null, onForkAt: vi.fn(), addressedHostOffer: null, forks: [],
  } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(ThreadHeader, { status: "input", lastEntryNumber: 4, actions: null }))));
    await Promise.resolve();
  });
}

function button(label: string): HTMLButtonElement | undefined {
  return [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
}

// Spec: the orchestrator, 17 Nov 23:15: on a Run whose process schema needs no DMW Connector nobody could ask for its host
// role, and its host couldn't answer a request for it; the header showed the hosting line only where a step runs on a
// connector. Where it runs stays unsaid there (package run-needs-honest); the host role's controls show wherever module
// C's decisions offer them. The offer's own card is the header's too (ThreadHeader.test.ts, TakeOver.test.ts).
it("lets the host of a Run that needs no PC hand it over or decline a request for its host role, saying no PC", async () => {
  INBOX.offers = [{ offerId: "request-1", threadId: "thread-1", state: "requested", toDisplayName: "Konrad Kontributor", expiresAt: "2999-01-01T00:00:00Z" }];
  await show("bruno", [{ action: "attach", target: null, ...ALLOWED }, { action: "approve_hosting", target: null, ...ALLOWED }]);
  expect(container.textContent).toContain("threads.header.requestFrom");
  expect(button("threads.header.decline")).toBeDefined();
  await act(async () => { button("threads.header.handOver")?.click(); await Promise.resolve(); });
  expect(approveHostRequest).toHaveBeenCalledWith("request-1", 4);
  expect(container.textContent).not.toContain("threads.header.notRunning");
  expect(container.textContent).not.toContain("set up my PC");
});

it("offers someone else the host role of a Run that needs no PC, locked with the remedy where its process schema refuses them", async () => {
  await show("konrad", [{ action: "request_hosting", target: null, refusal: "missing_permission", concern: "viewer", remedy: REMEDY, permission_source: "process_schema" }]);
  const locked = button("threads.header.takeOver");
  expect(locked?.getAttribute("aria-disabled")).toBe("true");
  await act(async () => { locked?.click(); await Promise.resolve(); });
  expect(container.textContent).toContain("refusals.blocked.haveIt");

  await show("ada", [{ action: "request_hosting", target: null, ...ALLOWED }]);
  expect(button("threads.header.takeOver")?.hasAttribute("aria-disabled")).toBe(false);
  expect(container.textContent).not.toContain("threads.header.notRunningTheirs");
  expect(container.textContent).not.toContain("threads.header.forkAndRun");
});
