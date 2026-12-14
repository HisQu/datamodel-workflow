// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import type { ThreadSettings } from "../../../api/threads/liveMessages";
import { listRouteOptions, type RouteOptionListing } from "../../../api/threads/routeOptions";
import i18n from "../../../i18n";
import { changePreferences } from "../../profile/preferences/userPreferences";
import type { ConnectorOptions } from "../llmChoice/llmOptions";
import LlmPicker from "../llmChoice/LlmPicker";
import FallbackRoutesField from "./FallbackRoutesField";
import HostingChoiceForm from "./HostingChoiceForm";
import { settingsWithChoice, type HostingChoice } from "./routeChoices";

// The pairing command names this server's fictional address.
vi.mock("../../../api/connectorsApi", () => ({ listConnectors: vi.fn(), readConnectorServerAddress: vi.fn(() => Promise.resolve("https://dmw.example")) }));
vi.mock("../../../api/threads/routeOptions", () => ({ listRouteOptions: vi.fn() }));
vi.mock("../../connectors/setup/ConnectorSetupButton", () => ({ default: () => "connect-this-pc" }));
vi.mock("../../profile/preferences/userPreferences", () => ({ useUserPreferences: () => ({ preferences: { starredLlms: [] } }), changePreferences: vi.fn() }));

/** A Run whose agent steps run on a DMW Connector. */
const AGENT_RUN = { connector: true, llm: true };

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});

const pcB = {
  connectorId: "pc-b",
  state: "active",
  device: { label: "Fictional PC B" },
  status: {
    online: true,
    agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [] }],
    apiRoutes: [],
    permissionProfiles: [{ name: "reviewed-b", hasWorkspace: true, itemToolsWorkspace: "read" }],
  },
} as unknown as ListedConnector;

const listing: RouteOptionListing = { reportReceivedAt: null, overridesUsed: [], options: [], workspaceFileSteps: [], suggestedPermissionProfile: "reviewed-b", needsRoute: true };
/** The server's answer that the fictional agent runs these LLMs: only what it confirms is chosen in the picker (#234). */
function running(...models: readonly string[]): RouteOptionListing {
  return { ...listing, options: models.map((modelId) => ({ route: { kind: "agent", agent_id: "fictional-agent", model_id: modelId }, available: true, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: true, dropsDefaultReplyTools: false })) };
}

// Spec: Q-81 with BA12-02 (Sol round 1, S2): the profile the form sets for the host is the server's suggestion for this PC, or one the host picks; never the Thread's own unchecked.
it("submits no profile before the server suggests one, then the suggested one", async () => {
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  let answer: (value: RouteOptionListing) => void = () => undefined;
  vi.mocked(listRouteOptions).mockReturnValue(new Promise((resolve) => { answer = resolve; }));
  const submitted: HostingChoice[] = [];
  const current = { route: null, fallbackRoutes: [], permissionProfile: "custom-a", connectorId: null };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Go live", submitting: false, onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  const goLive = () => [...container.querySelectorAll("button")].find((button) => button.textContent === "Go live");

  expect(goLive()?.disabled).toBe(true);

  await act(async () => { answer(listing); await Promise.resolve(); });
  await act(async () => { goLive()?.click(); await Promise.resolve(); });
  expect(submitted.map((choice) => choice.permissionProfile)).toEqual(["reviewed-b"]);
});

// Spec: threads.md T-3c (built provisionally, awaiting acceptance): the one permission choice of a Run, at Start, names
// what each profile opens: a profile without a workspace is the Run's box only, one with a workspace adds a folder.
it("names each profile by what it opens: the box only, or the box and a folder", async () => {
  const boxed = { ...pcB, status: { ...pcB.status, permissionProfiles: [{ name: "dmw_tools_only", hasWorkspace: false, itemToolsWorkspace: "none" }, ...pcB.status.permissionProfiles] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([boxed]);
  vi.mocked(listRouteOptions).mockResolvedValue(listing);
  const current = { route: null, fallbackRoutes: [], permissionProfile: "dmw_tools_only", connectorId: null };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Go live", submitting: false, onSubmit: () => undefined, onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });

  const options = [...container.querySelectorAll("option")].map((option) => [option.value, option.textContent]);
  expect(options).toEqual(expect.arrayContaining([["dmw_tools_only", "Box only · dmw_tools_only"], ["reviewed-b", "Box and a folder of yours · reviewed-b"]]));
});

// Spec: W-07 with F106 question 3: Change picks where. The Thread's LLM goes along only where the PC's newest report offers it; else the form says so and goes live without it, nothing falls back, and the "Runs with" row asks.
it("goes live without the Thread's LLM where the PC's newest report no longer lists it", async () => {
  const withModels = (modelIds: readonly string[]) =>
    ({ ...pcB, status: { ...pcB.status, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: modelIds.map((modelId) => ({ modelId, displayName: modelId })), reasoningEfforts: [] }] } }) as unknown as ListedConnector;
  // The dialog opened on a report listing model A; the picker's read (and its Refresh) finds only model B.
  vi.mocked(listConnectors).mockResolvedValueOnce([withModels(["model-a"])]).mockResolvedValue([withModels(["model-b"])]);
  const submitted: HostingChoice[] = [];
  const current = { route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const, fallbackRoutes: [], permissionProfile: "reviewed-b", connectorId: "pc-b" };
  // The server answers the Thread's own LLM too (CP-11): that PC doesn't run it now.
  const notRun = { route: current.route, available: false, unavailableReason: "model_unavailable" as const, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: false, dropsDefaultReplyTools: false };
  vi.mocked(listRouteOptions).mockResolvedValue({ ...listing, options: [notRun] });
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Go live", submitting: false, onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  const goLive = [...container.querySelectorAll("button")].find((button) => button.textContent === "Go live");

  expect(container.textContent).toContain("this LLM is not offered. Choose another.");
  expect(container.querySelector('[role="listbox"]')).toBeNull();
  expect(goLive?.disabled).toBe(false);
  await act(async () => { goLive?.click(); await Promise.resolve(); });
  expect(submitted.map((choice) => [choice.connectorId, choice.route])).toEqual([["pc-b", null]]);
});

// Spec: the orchestrator's finding on start-route-choice: with no agent step left to run, the server says no route is needed; the Thread goes live without an LLM.
it("goes live with no route where the server says no agent step needs one", async () => {
  const noAgents = { ...pcB, status: { ...pcB.status, agents: [] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([noAgents]);
  vi.mocked(listRouteOptions).mockResolvedValue({ ...listing, needsRoute: false });
  const submitted: HostingChoice[] = [];
  const current = { route: null, fallbackRoutes: [], permissionProfile: "reviewed-b", connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Go live", submitting: false, onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  const goLive = [...container.querySelectorAll("button")].find((button) => button.textContent === "Go live");

  expect(goLive?.disabled).toBe(false);
  await act(async () => { goLive?.click(); await Promise.resolve(); });
  expect(submitted.map((choice) => [choice.connectorId, choice.route])).toEqual([["pc-b", null]]);
});

// Spec: Sol R1 S2: an LLM the form preselects but that lacks what replies need doesn't block a Thread that needs no route; it goes live without one.
it("goes live with no route rather than a lacking LLM where no agent step needs one", async () => {
  const agent = { kind: "agent", agent_id: "fictional-agent", model_id: null } as const;
  const lacking = { route: agent, available: true, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [{ stepKey: null, requirements: [], gaps: [{ capability: "tools", known: "no" }] }], runsEveryTurn: false, dropsDefaultReplyTools: false } as const;
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue({ ...listing, options: [lacking], needsRoute: false });
  const submitted: HostingChoice[] = [];
  const current = { route: agent, fallbackRoutes: [], permissionProfile: "reviewed-b", connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Go live", submitting: false, onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  const goLive = [...container.querySelectorAll("button")].find((button) => button.textContent === "Go live");

  expect(goLive?.disabled).toBe(false);
  await act(async () => { goLive?.click(); await Promise.resolve(); });
  expect(submitted.map((choice) => [choice.connectorId, choice.route])).toEqual([["pc-b", null]]);
});

// Spec: BA16-04: a star is one membership action, never the whole list rebuilt from this browser, so another device's stars stay.
it("stars an LLM with one star action", async () => {
  const withModel = { ...pcB, status: { ...pcB.status, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-a", displayName: "Model A" }], reasoningEfforts: [] }] } } as unknown as ListedConnector;
  await act(async () => {
    root.render(createElement(LlmPicker, { choices: [{ connector: withModel, listing }], onRefresh: () => undefined, value: null, onChoose: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  const star = [...container.querySelectorAll("button")].find((button) => button.getAttribute("aria-label") === "Star Model A");

  await act(async () => { star?.click(); await Promise.resolve(); });
  expect(changePreferences).toHaveBeenCalledExactlyOnceWith({ starredLlm: { llm: { routeKind: "agent", route: "fictional-agent", modelId: "model-a" }, starred: true } });
});

// Spec: image check of 14 Dec: the picker opens on the chosen LLM's row, not on the list's first one.
it("opens with the chosen LLM's row as the active one", async () => {
  const withModels = { ...pcB, status: { ...pcB.status, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-a", displayName: "Model A" }, { modelId: "model-b", displayName: "Model B" }], reasoningEfforts: [] }] } } as unknown as ListedConnector;
  const value = { connectorId: "pc-b", route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const };
  await act(async () => {
    root.render(createElement(LlmPicker, { choices: [{ connector: withModels, listing: running("model-a", "model-b") }], onRefresh: () => undefined, value, onChoose: () => undefined }));
    await Promise.resolve();
  });
  const active = container.querySelector('[role="combobox"]')?.getAttribute("aria-activedescendant") ?? "";
  expect(active).not.toBe("");
  expect(document.getElementById(active)?.textContent).toContain("Model B");
});

// Spec: BA16-08 with Sol R1 S2: a fallback is chosen in the one LLM picker, its effort too; the fallback field keeps only the order.
it("adds a fallback chosen in the LLM picker, with its effort, to the ordered list", async () => {
  const withModels = { ...pcB, status: { ...pcB.status, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-a", displayName: "Model A" }, { modelId: "model-b", displayName: "Model B" }], reasoningEfforts: [{ effortId: "high", displayName: "High" }] }] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([withModels]);
  vi.mocked(listRouteOptions).mockResolvedValue(running("model-a", "model-b"));
  const submitted: HostingChoice[] = [];
  const current = { route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const, fallbackRoutes: [], permissionProfile: "reviewed-b", connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Go live", submitting: false, onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  const button = (text: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === text);

  await act(async () => { button("Add a fallback route…")?.click(); await Promise.resolve(); });
  const lists = container.querySelectorAll('[role="listbox"]');
  const modelB = [...(lists[lists.length - 1]?.querySelectorAll('[role="option"]') ?? [])].find((option) => option.textContent.includes("Model B"));
  await act(async () => { modelB?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); await Promise.resolve(); });
  expect(container.querySelector("ol")?.textContent ?? "").not.toContain("Model B");
  const high = [...container.querySelectorAll("button")].filter((candidate) => candidate.textContent === "High");
  await act(async () => { high[high.length - 1]?.click(); await Promise.resolve(); });
  await act(async () => { button("Add")?.click(); await Promise.resolve(); });

  expect(container.querySelector("ol")?.textContent).toContain("fictional-agent · Model B · High");
  await act(async () => { button("Go live")?.click(); await Promise.resolve(); });
  expect(submitted[0]?.fallbackRoutes).toEqual([{ kind: "agent", agent_id: "fictional-agent", model_id: "model-b", reasoning_effort: "high" }]);
});

// Spec: Sol R2 S3 on BA16-08: a fallback picked before the LLMs are read again is not added from the old read; the picker's newest read decides.
it("retires a picked fallback when the LLMs are read again", async () => {
  const withModels = { ...pcB, status: { ...pcB.status, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-b", displayName: "Model B" }], reasoningEfforts: [] }] } } as unknown as ListedConnector;
  const read = (): readonly ConnectorOptions[] => [{ connector: withModels, listing: running("model-b") }];
  const render = async (llmChoices: readonly ConnectorOptions[]) => {
    await act(async () => {
      root.render(createElement(FallbackRoutesField, { llmChoices, onRefresh: () => undefined, connector: withModels, own: null, value: [], onChange: () => undefined }));
      await Promise.resolve();
    });
  };
  const button = (text: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === text);
  const first = read();
  await render(first);
  await act(async () => { button("Add a fallback route…")?.click(); await Promise.resolve(); });
  const modelB = [...container.querySelectorAll('[role="option"]')].find((option) => option.textContent.includes("Model B"));
  await act(async () => { modelB?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); await Promise.resolve(); });
  expect(button("Add")?.disabled).toBe(false);

  await render(read());

  expect(button("Add")?.disabled).toBe(true);
});

// Spec: W-22 slice 4 (Sol r1 S1): a live Run moves to another PC only with no turn open (module C's `move_hosting`); its
// settings on the PC it runs on still change.
it("offers only the PC a busy Run runs on, and says why it can't move", async () => {
  const pcA = { ...pcB, connectorId: "pc-a", device: { label: "Fictional PC A" } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([pcA, pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(listing);
  const current = { route: null, fallbackRoutes: [], permissionProfile: "reviewed-b", connectorId: "pc-a" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Change", submitting: false, moveRefused: "The agent is working.", onSubmit: () => undefined, onCancel: () => undefined }));
    await Promise.resolve();
  });
  const pcs = container.querySelector("select");
  const choices = [...(pcs?.querySelectorAll("option") ?? [])].map((option) => option.value);
  expect(choices).toEqual(["pc-a"]);
  expect(container.textContent).toContain("The agent is working.");
});

// Spec: W-22 slice 4 (Sol r2 S3): the form's Accept says why while module C refuses accepting, as the offer's Accept does.
it("keeps the choice's button, unavailable, while what it sends is refused", async () => {
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(listing);
  const submitted: HostingChoice[] = [];
  const current = { route: null, fallbackRoutes: [], permissionProfile: "reviewed-b", connectorId: null };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Accept", submitting: false, submitRefused: "The agent is working.", onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  const accept = [...container.querySelectorAll("button")].find((button) => button.textContent === "Accept");
  expect(accept?.getAttribute("aria-disabled")).toBe("true");
  await act(async () => { accept?.click(); await Promise.resolve(); });
  expect(submitted).toEqual([]);
});

it("asks only for an online DMW Connector where a Run that needs none and uses no LLM is taken over", async () => {
  // Spec: walk 6 on a4086e0a7, fault 1: taking over a release Run without a connector showed a notice about cloud LLMs and
  // API keys, beside the point on a Run that uses no LLM, and said a Run runs its agent on your PC.
  const releaseRun = { connector: false, llm: false };
  const current = { route: null, fallbackRoutes: [], permissionProfile: "default", connectorId: null };
  const show = async () => {
    await act(async () => {
      // The pairing links route within the app.
      root.render(createElement(MemoryRouter, null, createElement(HostingChoiceForm, { threadId: "thread-1", needs: releaseRun, current, submitLabel: "Take over", submitting: false, onSubmit: () => undefined, onCancel: () => undefined })));
      await Promise.resolve();
    });
  };
  vi.mocked(listConnectors).mockResolvedValue([]);
  await show();
  expect(container.textContent).toContain(i18n.t("threads.hostRole.nonePaired"));
  expect(container.textContent).not.toContain(i18n.t("threads.hosting.nonePairedBody"));
  expect(container.textContent).not.toContain("connect-this-pc");

  await act(async () => { root.unmount(); await Promise.resolve(); });
  root = createRoot(container);
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(listing);
  await show();
  await act(async () => { await Promise.resolve(); });
  expect(container.textContent).toContain(i18n.t("threads.hosting.profile"));
  expect(container.textContent).not.toContain(i18n.t("threads.hosting.fallback.title"));
});

// Spec: Sol on a7efba949, P2 1: a Run switched to a process schema of person and server-tool steps keeps its earlier LLM
// route; where no LLM is needed, taking it on a PC that runs that route only without the reply tools changes no LLM setting.
it("leaves the LLM settings and reply tools of a Run that needs no LLM as they are", async () => {
  const toolRun = { connector: true, llm: false };
  const agent = { kind: "agent", agent_id: "fictional-agent", model_id: null } as const;
  const fallback = { kind: "agent", agent_id: "fictional-agent-2", model_id: null } as const;
  const withoutTools = { route: agent, available: true, unavailableReason: null, routeIdentity: null, capabilities: [], fits: [{ stepKey: null, requirements: [], gaps: [] }], runsEveryTurn: true, dropsDefaultReplyTools: true } as const;
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue({ ...listing, options: [withoutTools] });
  const settings = { route: agent, permission_profile: "reviewed-b", fallback_routes: [fallback], reply_tools: { dmw: ["search_memories"], skill_servers: [], agent_skills: [] } } as unknown as ThreadSettings;
  const submitted: HostingChoice[] = [];
  const current = { route: agent, fallbackRoutes: [fallback], permissionProfile: "reviewed-b", connectorId: null };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: toolRun, current, submitLabel: "Take over", submitting: false, onSubmit: (choice) => submitted.push(choice), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  const takeOver = [...container.querySelectorAll("button")].find((button) => button.textContent === "Take over");
  await act(async () => { takeOver?.click(); await Promise.resolve(); });

  expect(submitted.map((choice) => settingsWithChoice(settings, choice) ?? settings)).toEqual([settings]);
});

// Spec: Sol r4 S9, S10 on the Run settings writer: on the Run's own PC, a profile the host didn't pick and fallbacks the
// host didn't touch are no edit: the choice is made from them as shown, so a save changes neither.
it("hands over an untouched profile and fallback list as what the choice was made from", async () => {
  const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;
  // The PC offers the Run's profile and another, which the server suggests.
  const bothProfiles = { ...pcB, status: { ...pcB.status, permissionProfiles: [...pcB.status.permissionProfiles, { name: "custom-a", hasWorkspace: true, itemToolsWorkspace: "read" }] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([bothProfiles]);
  vi.mocked(listRouteOptions).mockResolvedValue(running("model-b"));
  const made: { choice: HostingChoice; from: unknown }[] = [];
  const current = { route: modelB, fallbackRoutes: [modelB], permissionProfile: "custom-a", connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Save", submitting: false, onSubmit: (choice, from) => made.push({ choice, from }), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "Save")?.click(); await Promise.resolve(); });

  const [first] = made;
  expect(first?.from).toEqual({ route: modelB, permissionProfile: first?.choice.permissionProfile, fallbackRoutes: first?.choice.fallbackRoutes });
});

// Spec: Sol r5 S12: where the Run's PC no longer offers the Run's profile, the one it suggests is a change, not
// what the choice was made from.
it("hands over the Run's own profile as the start where its PC no longer offers it", async () => {
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(listing);
  const made: { choice: HostingChoice; from: unknown }[] = [];
  const current = { route: null, fallbackRoutes: [], permissionProfile: "custom-a", connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Save", submitting: false, onSubmit: (choice, from) => made.push({ choice, from }), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "Save")?.click(); await Promise.resolve(); });

  expect(made[0]?.choice.permissionProfile).toBe("reviewed-b");
  expect(made[0]?.from).toMatchObject({ permissionProfile: "custom-a" });
});

// Spec: Sol r5 S11: a fallback the host removes is an edit, even one that is also the Run's LLM (and so not sent on).
it("hands over a removed fallback as a change from the list shown", async () => {
  const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(running("model-b"));
  const made: { choice: HostingChoice; from: unknown }[] = [];
  const current = { route: modelB, fallbackRoutes: [modelB], permissionProfile: "reviewed-b", connectorId: "pc-b" };
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Save", submitting: false, onSubmit: (choice, from) => made.push({ choice, from }), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  await act(async () => { container.querySelector<HTMLButtonElement>('button[aria-label^="Remove"]')?.click(); await Promise.resolve(); });
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "Save")?.click(); await Promise.resolve(); });

  expect(made[0]?.choice.fallbackRoutes).toEqual([]);
  expect(made[0]?.from).toMatchObject({ fallbackRoutes: [modelB] });
});

/** Renders the form on the Run's own PC B and saves it after `edit`. */
async function savedOnOwnPc(current: Parameters<typeof HostingChoiceForm>[0]["current"], edit: () => Promise<void> = () => Promise.resolve()) {
  const made: { choice: HostingChoice; from: unknown }[] = [];
  await act(async () => {
    root.render(createElement(HostingChoiceForm, { threadId: "thread-1", needs: AGENT_RUN, current, submitLabel: "Save", submitting: false, onSubmit: (choice, from) => made.push({ choice, from }), onCancel: () => undefined }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  await edit();
  await act(async () => { [...container.querySelectorAll("button")].find((button) => button.textContent === "Save")?.click(); await Promise.resolve(); });
  return made[0];
}

// Spec: Q-81 with Sol on 44488c0f0, item 5: on the Run's own PC, a profile it still lists but that can't open the workspace a
// step reads a file from is no baseline; the server's suggested repair is the change a save makes, untouched.
it("saves the server's workspace repair over the Run's profile that can't open the workspace", async () => {
  const locked = { ...pcB, status: { ...pcB.status, permissionProfiles: [{ name: "locked", hasWorkspace: false, itemToolsWorkspace: "none" }, ...pcB.status.permissionProfiles] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([locked]);
  vi.mocked(listRouteOptions).mockResolvedValue({ ...listing, workspaceFileSteps: ["choose-file"], suggestedPermissionProfile: "reviewed-b" });

  const saved = await savedOnOwnPc({ route: null, fallbackRoutes: [], permissionProfile: "locked", connectorId: "pc-b" });

  expect(saved?.choice.permissionProfile).toBe("reviewed-b");
  expect(saved?.from).toMatchObject({ permissionProfile: "locked" });
});

// Spec: Q-93 with Sol on 44488c0f0, item 7: the fallbacks are saved in the order shown; moving the Run's own LLM below
// another keeps both.
it("saves a reordered fallback list as shown, the Run's own LLM included", async () => {
  const modelA = { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const;
  const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(running("model-a", "model-b"));

  const saved = await savedOnOwnPc({ route: modelA, fallbackRoutes: [modelA, modelB], permissionProfile: "reviewed-b", connectorId: "pc-b" }, async () => {
    await act(async () => { container.querySelector<HTMLButtonElement>('button[aria-label="Move fallback 1 down"]')?.click(); await Promise.resolve(); });
  });

  expect(saved?.choice.fallbackRoutes).toEqual([modelB, modelA]);
});
