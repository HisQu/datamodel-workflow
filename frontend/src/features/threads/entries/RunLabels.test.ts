// @vitest-environment happy-dom
// Spec: IM-RULES P-F, "Internal names, IDs and test labels never reach the screen", found on a Run's page by four
// reviews on 25 Nov: its settings entry read "runs with agent fake, fictional-llm-b, profile dmw_tools_only", and an
// edit Run's "Item to edit" showed the raw "<item id>@<version>". A Run's log names the agent and the LLM as the
// "Runs with" row does, from the PC that reports them, and an item by its name, linked to its page.
import { createInstance } from "i18next";
import { act, createElement, type ReactElement } from "react";
import { createRoot } from "react-dom/client";
import { I18nextProvider } from "react-i18next";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { ENGLISH, GERMAN } from "../../../i18n/localeResources";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { ItemNameContext, type ItemNameCache } from "../../items";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepInputs } from "./HumanStepEntries";
import { entry } from "./logFixtures";
import ThreadEntryView from "./ThreadEntryView";

vi.mock("../../../api/connectorsApi", async (original) => ({
  ...(await original<Record<string, unknown>>()),
  listConnectors: vi.fn(),
}));
vi.mock("../../../ui/avatars/avatarVersions", () => ({ useAvatarVersion: () => null }));

const PERSON = "0192f0c6-0000-7000-8000-0000000000a1";
const ITEM = "01a17af9-081d-72ed-bd7f-bcf87be71537@64040cdf06e27bda46d83c9ea45abb6388df7599";

const connector: ListedConnector = {
  connectorId: "fictional-pc",
  userId: PERSON,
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
    online: true,
    lastSeenAt: "2026-11-25T08:00:00.000Z",
    reportReceivedAt: "2026-11-25T07:59:00.000Z",
    runningVersion: "0.1.7",
    agents: [
      {
        agentId: "fake",
        title: "Fictional agent",
        status: "ready",
        unavailableBecause: null,
        models: [{ modelId: "fictional-llm-b", displayName: "Fictional LLM B" }],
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
    permissionProfiles: [{ name: "dmw_tools_only", hasWorkspace: false, itemToolsWorkspace: "none" }],
    factSources: {},
    gta: null,
    approvalPageUrl: null,
    agentsAtOnce: 5,
  },
};

const context = {
  threadId: "fictional-thread",
  highlightedEntry: null,
  onForkAt: null,
  currentUserId: PERSON,
  nameOf: () => "Hanna Fiktiv",
  overview: {
    projectId: "fictional-project",
    viewer: { actions: [] },
    projection: {},
    workflow: null,
    bindings: { content_version: "c@1" },
  },
  workflowName: null,
} as unknown as ThreadContextValue;

const names = {
  nameOf: (reference: string) => Promise.resolve(reference === ITEM ? "Ingest text documents" : null),
  clear: () => undefined,
} as unknown as ItemNameCache;

async function rendered(
  element: ReactElement,
  language: string,
): Promise<{ text: string; container: HTMLElement; unmount: () => Promise<void> }> {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const i18n = createInstance();
  await i18n.init({
    lng: language,
    resources: { en: { translation: ENGLISH }, de: { translation: GERMAN } },
    interpolation: { escapeValue: false },
  });
  const container = document.createElement("div");
  const root = createRoot(container);
  const tree = withWorkspace(
    createElement(
      I18nextProvider,
      { i18n },
      createElement(
        MemoryRouter,
        null,
        createElement(
          ItemNameContext.Provider,
          { value: names },
          createElement(
            SourceDocumentContext.Provider,
            { value: READ_THROUGH },
            createElement(ThreadContext.Provider, { value: context }, element),
          ),
        ),
      ),
    ),
  );
  await act(async () => {
    root.render(tree);
    await Promise.resolve();
    await Promise.resolve();
  });
  return {
    text: container.textContent,
    container,
    unmount: () =>
      act(async () => {
        root.unmount();
        await Promise.resolve();
      }),
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

it.each([
  ["en", "You changed the settings: runs with Fictional agent · Fictional LLM B."],
  ["de", "Sie haben die Einstellungen geändert: läuft mit Fictional agent · Fictional LLM B."],
])(
  "names what a Run runs with after the viewer's settings change by the agent's and the LLM's own names (%s)",
  async (language, line) => {
    vi.mocked(listConnectors).mockResolvedValue([connector]);
    const changed = {
      ...entry(6, {
        kind: "settings_changed",
        previous_entry: 5,
        settings: {
          route: { kind: "agent", agent_id: "fake", model_id: "fictional-llm-b" },
          permission_profile: "dmw_tools_only",
        },
        bindings: { content_version: "c@1", corpus_version: null, subject: null },
      } as unknown as ThreadEntry["payload"]),
      author: { kind: "user", user_id: PERSON },
    } as ThreadEntry;
    const shown = await rendered(createElement(ThreadEntryView, { entry: changed, turnStep: null }), language);
    try {
      const summaryLine = shown.container.querySelector("li > div")?.childNodes[0]?.textContent ?? "";
      expect(summaryLine).toBe(line);
      // The PC's own profile name stays folded under Details, never in the line.
      expect(shown.container.querySelector("details")?.textContent).toContain("dmw_tools_only");
      expect(summaryLine).not.toContain("dmw_tools_only");
    } finally {
      await shown.unmount();
    }
  },
);

it("shows a person step's input that holds an exact item version as the item's name, linked to its page", async () => {
  const payload = {
    kind: "human_step_requested",
    step_key: "edit",
    step: "fictional-edit@1",
    instructions: "Edit the form below and save.",
    translations: {},
    inputs: [
      {
        slot: "item",
        from_entry: null,
        part: null,
        text: ITEM,
        value: { output_kind: "value", value_kind: "text", value: ITEM },
        label: "Item to edit",
      },
    ],
    response: { kind: "text" },
  } as unknown as HumanStepRequestedPayload;
  const shown = await rendered(createElement(HumanStepInputs, { payload }), "en");
  try {
    expect(shown.text).toContain("Ingest text documents");
    expect(shown.text).not.toContain("01a17af9");
    expect(shown.text).not.toContain("64040cdf");
    expect(shown.container.querySelector("a")?.getAttribute("title")).toBe(ITEM);
  } finally {
    await shown.unmount();
  }
});

it('names an item whose name can\'t be read as "an item", never by its ID', async () => {
  const unread = "01a17af9-0000-72ed-bd7f-bcf87be71538@0000000006e27bda46d83c9ea45abb6388df7599";
  const payload = {
    kind: "human_step_requested",
    step_key: "edit",
    step: "fictional-edit@1",
    instructions: "Edit the form below and save.",
    translations: {},
    inputs: [
      {
        slot: "item",
        from_entry: null,
        part: null,
        text: unread,
        value: { output_kind: "value", value_kind: "text", value: unread },
        label: "Item to edit",
      },
    ],
    response: { kind: "text" },
  } as unknown as HumanStepRequestedPayload;
  const shown = await rendered(createElement(HumanStepInputs, { payload }), "en");
  try {
    expect(shown.text).toContain("an item");
    expect(shown.text).not.toContain("01a17af9");
  } finally {
    await shown.unmount();
  }
});
