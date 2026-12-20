// @vitest-environment happy-dom
import { createInstance } from "i18next";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import { ProblemBody } from "./LogEventEntries";
import RecordedProblemNotice from "./RecordedProblemNotice";

vi.mock("../../../api/connectorsApi", async (original) => ({
  ...(await original<Record<string, unknown>>()),
  listConnectors: vi.fn(),
}));
vi.mock("../../../session/sessionContext", () => ({ useSession: () => ({ session: { status: "signedOut" } }) }));

/** The viewer's own fictional PC, with its stored report of the agent. */
function fictionalPc(online: boolean): ListedConnector {
  return {
    connectorId: "fictional-pc",
    userId: "fictional-owner",
    state: "active",
    name: "Fictional laptop",
    givenName: "Fictional laptop",
    toolApproval: "automatic",
    switchedOffTools: [],
    device: {
      label: "fictional-device",
      platformOs: "linux",
      platformArch: "x64",
      connectorVersion: "0.1.0",
      keyFingerprint: "00:11",
    },
    pairedAt: "2026-10-21T08:00:00.000Z",
    revokedAt: null,
    hostedByServer: false,
    status: {
      online,
      lastSeenAt: "2026-10-31T08:00:00.000Z",
      reportReceivedAt: "2026-10-31T07:59:00.000Z",
      runningVersion: "0.1.7",
      agents: [
        {
          agentId: "fake",
          title: "Fictional Agent",
          status: "not_logged_in",
          unavailableBecause: "not_logged_in",
          models: [],
          modelsObservedAt: null,
          defaultModelId: null,
          reasoningEfforts: [],
          catalogue: null,
          problem: null,
          omittedFacts: 0,
          program: null,
          accountChangeFailed: null,
        },
      ],
      apiRoutes: [],
      permissionProfiles: [],
      factSources: {},
      gta: null,
      approvalPageUrl: "http://127.0.0.1:52817/",
      agentsAtOnce: 5,
    },
  };
}

// Spec: PK2-T-fixes-brief T2: offline refusal keeps its stored PC and agent names,
// has no generic LLM-inability title, and offers no live sign-in action.
it.each([
  ["en", "Fictional Agent isn't signed in on Fictional laptop. Sign in there."],
  ["de", "Fictional Agent ist auf Fictional laptop nicht angemeldet. Melden Sie sich dort an."],
])("names the offline sign-in refusal from the stored connector in %s", async (language, expected) => {
  const connector = fictionalPc(false);
  vi.mocked(listConnectors).mockResolvedValue([connector]);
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
        createElement(
          I18nextProvider,
          { i18n },
          createElement(ProblemBody, {
            payload: {
              kind: "problem",
              concerns: { candidate: null, step_key: null, thread_id: null },
              problem: {
                code: "capability_mismatch",
                title: "Cannot run",
                status: 409,
                detail: "",
                details: { missing: ["not_logged_in"], agent_id: "fake", connector_id: "fictional-pc" },
              },
            },
          }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toBe(expected);
    expect(container.querySelector("button, a")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});

// Spec: F122, F133 (Johannes, 25 Nov 14:16): a turn that found its agent's sign-in expired on the viewer's own PC names
// the agent and PC and offers the fix there, as before a turn; it never ends on the generic "agent not available".
// Permissions the agent doesn't offer are the Run's own choice (TA-3; Johannes, 2 Dec 17:22): chosen again in the Run,
// with nothing to do on the PC. A 0.1.14 or 0.1.15 connector names no Run's choice: it ran its owner's own mode, which its
// owner chooses again on its page (Sol round 1, F7).
it.each([
  [
    "not_logged_in",
    {},
    "Fictional Agent isn't signed in on Fictional laptop. Sign in there.",
    ["Sign in on Fictional laptop"],
  ],
  [
    "permission_mode_unavailable",
    { permission_mode: "full_access" },
    "Fictional Agent on Fictional laptop doesn't offer the permissions this Run chose, so it doesn't run. Choose others for this Run under Runs with.",
    [],
  ],
  [
    "permission_mode_unavailable",
    {},
    "Fictional Agent no longer offers the permission mode chosen for it on Fictional laptop, so it doesn't run. Choose one of its current modes there.",
    ["Choose a permission mode on Fictional laptop"],
  ],
])("offers the fix for a turn that failed as %s %j", async (reason, named, sentence, actions) => {
  const online = fictionalPc(true);
  vi.mocked(listConnectors).mockResolvedValue([online]);
  const i18n = createInstance();
  await i18n.init({ lng: "en", resources: { en: { translation: ENGLISH } }, interpolation: { escapeValue: false } });
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(
          I18nextProvider,
          { i18n },
          createElement(RecordedProblemNotice, {
            connectorId: "fictional-pc",
            problem: {
              code: "agent_unavailable",
              title: "Agent unavailable",
              status: 503,
              detail: "The agent is not logged in on the host's PC.",
              details: { reason, agent_id: "fake", ...named },
            },
          }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toContain(sentence);
    expect([...container.querySelectorAll("button")].map((button) => button.textContent)).toEqual(actions);
    expect(container.textContent).not.toContain("Agent not available");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
  }
});
