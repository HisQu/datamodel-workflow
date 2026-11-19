// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import { ProblemBody } from "./LogEventEntries";

vi.mock("../../../api/connectorsApi", async (original) => ({ ...await original<Record<string, unknown>>(), listConnectors: vi.fn() }));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));

// Spec: PK2-T-fixes-brief T2: offline refusal keeps its stored PC and agent names,
// has no generic LLM-inability title, and offers no live sign-in action.
it.each([
  ["en", "Fictional Agent isn't signed in on Fictional laptop. Sign in there."],
  ["de", "Fictional Agent ist auf Fictional laptop nicht angemeldet. Melden Sie sich dort an."],
])("names the offline sign-in refusal from the stored connector in %s", async (language, expected) => {
  const connector: ListedConnector = {
    connectorId: "fictional-pc", userId: "fictional-owner", state: "active",
    name: "Fictional laptop", givenName: "Fictional laptop", toolApproval: "automatic",
    device: { label: "fictional-device", platformOs: "linux", platformArch: "x64", connectorVersion: "0.1.0", keyFingerprint: "00:11" },
    pairedAt: "2026-10-21T08:00:00.000Z", revokedAt: null, hostedByServer: false,
    status: {
      online: false, lastSeenAt: "2026-10-31T08:00:00.000Z", reportReceivedAt: "2026-10-31T07:59:00.000Z", runningVersion: "0.1.7",
      agents: [{ agentId: "fake", title: "Fictional Agent", status: "not_logged_in", unavailableBecause: "not_logged_in", models: [], modelsObservedAt: null, defaultModelId: null, reasoningEfforts: [], catalogue: null, problem: null, omittedFacts: 0, program: null }],
      apiRoutes: [], permissionProfiles: [], factSources: {}, gta: null, approvalPageUrl: "http://127.0.0.1:52817/", agentsAtOnce: 5,
    },
  };
  vi.mocked(listConnectors).mockResolvedValue([connector]);
  const i18n = createInstance();
  await i18n.init({ lng: language, resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(createElement(I18nextProvider, { i18n }, createElement(ProblemBody, { payload: { kind: "problem", concerns: { candidate: null, step_key: null, thread_id: null }, problem: {
        code: "capability_mismatch", title: "Cannot run", status: 409, detail: "",
        details: { missing: ["not_logged_in"], agent_id: "fake", connector_id: "fictional-pc" },
      } } })));
      await Promise.resolve();
    });
    expect(container.textContent).toBe(expected);
    expect(container.querySelector("button, a")).toBeNull();
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    vi.unstubAllGlobals();
  }
});
