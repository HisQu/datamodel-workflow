// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import type { ListedConnector } from "../../../api/connectorsApi";
import type { ReportedAgent } from "../../../api/connectorStatus";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import ConnectorsPage from "./ConnectorsPage";

const api = vi.hoisted(() => ({
  listConnectors: vi.fn<() => Promise<ListedConnector[]>>(),
  startAgentSignIn: vi.fn<() => Promise<"started">>(),
}));
vi.mock("../../../api/connectorsApi", () => ({
  listConnectors: api.listConnectors,
  startAgentSignIn: api.startAgentSignIn,
  startAgentSignOut: vi.fn(),
  openConnectorPage: vi.fn(),
  readPairingTicket: vi.fn(() => new Promise(() => undefined)),
  revokeConnector: vi.fn(),
  renameConnector: vi.fn(),
  readConnectorServerAddress: vi.fn(() => new Promise(() => undefined)),
  refreshConnectorCapabilities: vi.fn(),
}));
// The server's offered release (F159) is not what this test is about: it never answers.
vi.mock("../../../api/connectorReleasesApi", () => ({
  readConnectorDownloads: vi.fn(() => new Promise(() => undefined)),
}));
vi.mock("../../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "fictional-owner" } } } }),
}));

const AT = "2026-11-03T12:48:00.000Z";

function claude(status: ReportedAgent["status"]): ReportedAgent {
  return {
    agentId: "claude-code",
    status,
    unavailableBecause: status === "ready" ? null : status,
    title: "Claude Code",
    models: [],
    modelsObservedAt: null,
    defaultModelId: null,
    reasoningEfforts: [],
    catalogue: null,
    problem: null,
    omittedFacts: 0,
    program: null,
    accountChangeFailed: null,
  };
}

function pcWith(agent: ReportedAgent): ListedConnector {
  return {
    connectorId: "fictional-pc",
    userId: "fictional-owner",
    state: "active",
    name: "Fictional laptop",
    givenName: null,
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-device",
      platformOs: "win32",
      platformArch: "x64",
      connectorVersion: "0.1.6",
      keyFingerprint: "00:11",
    },
    pairedAt: AT,
    revokedAt: null,
    hostedByServer: false,
    status: {
      online: true,
      lastSeenAt: AT,
      reportReceivedAt: AT,
      runningVersion: "0.1.6",
      agents: [agent],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: "http://127.0.0.1:40123/",
      agentsAtOnce: 5,
    },
  };
}

async function settle() {
  for (let round = 0; round < 5; round += 1) await Promise.resolve();
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  api.listConnectors.mockReset();
  api.startAgentSignIn.mockReset();
});

// Spec: F161 (decisions-frontend.md, 3 Nov 12:49): after "Sign in on <PC>", the page follows the
// open sign-in by itself and shows the agent's new state as soon as the connector reports it,
// with no reload.
it.each([
  ["en", "Sign in on Fictional laptop", "Sign-in needed", "Ready"],
  ["de", "Auf Fictional laptop anmelden", "Anmeldung nötig", "Bereit"],
])("shows the agent's new state after its sign-in, with no reload, in %s", async (language, signIn, before, after) => {
  vi.useFakeTimers();
  api.listConnectors
    .mockResolvedValueOnce([pcWith(claude("not_logged_in"))])
    .mockResolvedValue([pcWith(claude("ready"))]);
  api.startAgentSignIn.mockResolvedValue("started");
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(I18nextProvider, { i18n }, createElement(MemoryRouter, {}, createElement(ConnectorsPage))),
      );
      await settle();
    });
    const card = () =>
      [...container.querySelectorAll("li")].find(
        (item) => item.querySelector("h3")?.textContent.includes("Claude") === true,
      );
    expect(card()?.textContent).toContain(before);
    const button = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === signIn);
    expect(button, signIn).toBeDefined();
    await act(async () => {
      button?.click();
      await settle();
    });
    expect(api.startAgentSignIn).toHaveBeenCalled();
    // The connector finishes the sign-in and reports; the page asks again by itself.
    await act(async () => {
      vi.advanceTimersByTime(3_500);
      await settle();
    });
    expect(card()?.textContent).toContain(after);
  } finally {
    await act(async () => {
      root.unmount();
      await settle();
    });
  }
});

// Spec: the orchestrator, 19 Nov 19:57: the page also asks again for a bounded while after it opens,
// as long as one of the person's PCs is offline or has not reported, so a PC that connects and
// reports then shows its agents with no reload, even where another PC reported long ago.
function codexOn(pc: ListedConnector): ListedConnector {
  const codex: ReportedAgent = { ...claude("ready"), agentId: "codex", title: "Codex" };
  return { ...pc, connectorId: "fictional-ada-pc", name: "ada-pc", status: { ...pc.status, agents: [codex] } };
}

async function rendered(): Promise<{ readonly text: () => string; readonly unmount: () => Promise<void> }> {
  const i18n = createInstance();
  await i18n.init({ lng: "en", resources: { en: { translation: ENGLISH } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(I18nextProvider, { i18n }, createElement(MemoryRouter, {}, createElement(ConnectorsPage))),
    );
    await settle();
  });
  return {
    text: () => container.textContent,
    unmount: () =>
      act(async () => {
        root.unmount();
        await settle();
      }),
  };
}

it("shows a PC's agents once it reports after the page opened, with no reload, while another PC reported long ago", async () => {
  vi.useFakeTimers();
  const laptop = pcWith(claude("ready"));
  const ada = codexOn(laptop);
  const unreported = { ...ada, status: { ...ada.status, reportReceivedAt: null, agents: [] } };
  api.listConnectors.mockResolvedValueOnce([laptop, unreported]).mockResolvedValue([laptop, ada]);
  const page = await rendered();
  try {
    expect(page.text()).not.toContain("Codex");
    await act(async () => {
      vi.advanceTimersByTime(3_500);
      await settle();
    });
    expect(page.text()).toContain("Codex");
  } finally {
    await page.unmount();
  }
});

it("stops asking once the bound has passed, though a PC is still offline", async () => {
  vi.useFakeTimers();
  const laptop = pcWith(claude("ready"));
  const offline = { ...codexOn(laptop), status: { ...laptop.status, online: false } };
  api.listConnectors.mockResolvedValue([laptop, offline]);
  const page = await rendered();
  try {
    await act(async () => {
      vi.advanceTimersByTime(121_000);
      await settle();
    });
    const asked = api.listConnectors.mock.calls.length;
    expect(asked).toBeGreaterThan(1);
    await act(async () => {
      vi.advanceTimersByTime(30_000);
      await settle();
    });
    expect(api.listConnectors.mock.calls.length).toBe(asked);
  } finally {
    await page.unmount();
  }
});

// Spec: the orchestrator, 30 Nov (Sol r1 S3; Johannes 13:37 "can we pls do thigns properly the first time?"): a sign-out
// that failed on a PC says so on the agent's card, in our words, instead of leaving it silently Ready.
it.each([
  ["en", "Signing Claude Code out on Fictional laptop didn't work, so it is still signed in."],
  ["de", "Die Abmeldung von Claude Code auf Fictional laptop hat nicht geklappt; es ist noch angemeldet."],
])("says on the card that a sign-out on a PC failed, in %s", async (language, said) => {
  api.listConnectors.mockResolvedValue([pcWith({ ...claude("ready"), accountChangeFailed: "sign_out_failed" })]);
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(I18nextProvider, { i18n }, createElement(MemoryRouter, {}, createElement(ConnectorsPage))),
      );
      await settle();
    });
    expect(container.textContent).toContain(said);
  } finally {
    await act(async () => {
      root.unmount();
      await settle();
    });
  }
});
