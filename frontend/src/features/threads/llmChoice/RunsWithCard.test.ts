// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listConnectors, type ListedConnector } from "../../../api/connectorsApi";
import type { RouteUnavailability } from "../../../api/connectorStatus";
import { listRouteOptions, listStartRouteOptions, type RouteOptionListing } from "../../../api/threads/routeOptions";
import { changeSettings, type ThreadStepPlan } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import ChooseAgent from "../hosting/ChooseAgent";
import RunDefaultRouteProvider from "./RunDefaultRouteProvider";
import RunsWithCard, { ThreadDefaultRunsWith } from "./RunsWithCard";
import { StartStepRoute } from "./StartRoutes";
import { StartRoutesContext } from "./startRoutesContext";
import type { StepPlan } from "../../../api/content/stepPlans";

/**
 * W-07 (DR-C-02): "Runs on" says where; "Runs with" says with what, in one component. The
 * Thread's default is said once, with Choose while nothing is chosen; a step only where it has
 * its own LLM, and its host may give it one. Fictional PCs and LLMs only.
 */

const thread = vi.hoisted(() => ({
  /** Module C lets the viewer change the Run's settings (W-22 slice 4): its host, here. */
  mayChoose: true,
  overview: {
    threadId: "thread-1",
    state: "live",
    attachedConnector: "pc-b",
    needs: { connector: true, llm: true },
    lastEntryNumber: 4,
    bindings: {},
    settings: { route: null, step_routes: {}, permission_profile: "reviewed-b", fallback_routes: [], reply_tools: { dmw: [], skill_servers: [], agent_skills: [] } },
  },
}));
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    threadId: "thread-1",
    overview: { ...thread.overview, viewer: { actions: [{ action: "change_settings", target: null, refusal: thread.mayChoose ? null : "not_host", concern: thread.mayChoose ? null : "viewer" }] } },
  }),
}));
vi.mock("../../../api/connectorsApi", () => ({ listConnectors: vi.fn() }));
vi.mock("../../../api/threads/routeOptions", () => ({ listRouteOptions: vi.fn(), listStartRouteOptions: vi.fn() }));
vi.mock("../../../api/threads/threadHostingApi", () => ({ readStartAutomaticHost: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", async (original) => ({ ...(await original<object>()), changeSettings: vi.fn(() => Promise.resolve()), readThread: vi.fn() }));
vi.mock("../../connectors/setup/ConnectorSetupButton", () => ({ default: () => null }));
vi.mock("../../profile/preferences/userPreferences", () => ({ useUserPreferences: () => ({ preferences: { starredLlms: [] } }), changePreferences: vi.fn() }));

let container: HTMLDivElement;
let root: Root;

/** The server's options, which answer the chosen LLM too (CP-11): it runs there, or why not. */
function served(unavailableReason: RouteUnavailability | null): RouteOptionListing {
  const route = { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const;
  const option = { route, available: unavailableReason === null, unavailableReason, routeIdentity: null, capabilities: [], fits: [], runsEveryTurn: unavailableReason === null, dropsDefaultReplyTools: false };
  return { reportReceivedAt: null, overridesUsed: [], options: [option], workspaceFileSteps: [], suggestedPermissionProfile: "reviewed-b", needsRoute: true };
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const pcB = { connectorId: "pc-b", state: "active", name: "Fictional PC B", device: { label: "Fictional PC B" }, status: { online: true, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [{ modelId: "model-a", displayName: "Model A" }], reasoningEfforts: [] }], apiRoutes: [], permissionProfiles: [] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([pcB]);
  vi.mocked(listRouteOptions).mockResolvedValue(served(null));
  vi.mocked(listStartRouteOptions).mockResolvedValue(served(null));
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});

async function render(element: ReturnType<typeof createElement>): Promise<void> {
  await act(async () => { root.render(element); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); });
}

const button = (text: string) => [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === text);
/** As the Run view renders them: under its one owner of the default's Runs with (#234). */
const inRun = (...children: ReturnType<typeof createElement>[]) => createElement(RunDefaultRouteProvider, null, ...children);

it("says the Thread's default once, with Choose while none is chosen, and writes the one chosen", async () => {
  await render(inRun(createElement(ThreadDefaultRunsWith)));

  expect(container.textContent).toContain("No LLM chosen yet");
  await act(async () => { button("Choose")?.click(); await Promise.resolve(); });
  const modelA = [...container.querySelectorAll('[role="option"]')].find((option) => option.textContent.includes("Model A"));
  await act(async () => { modelA?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); await Promise.resolve(); });

  expect(changeSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 4, expect.objectContaining({ route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } }) as unknown, {});
});

const plan = (own: boolean) => ({ stepKey: "annotate", llmRequirements: { routeType: "https://w3id.org/hisqu/dmw/process#LlmRoute", requirements: [] }, runsWith: { route: { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" }, own } }) as unknown as ThreadStepPlan;

it("says nothing on a step that runs with the Thread's default; its host may give it its own", async () => {
  await render(createElement(RunsWithCard, { plan: plan(false) }));
  expect(container.textContent).not.toContain("Model A");
  expect(button("Own LLM for this step")).toBeDefined();

  thread.mayChoose = false;
  await render(createElement(RunsWithCard, { plan: plan(false) }));
  thread.mayChoose = true;
  expect(container.textContent).toBe("");
});

it("says a step's own LLM where it has one", async () => {
  await render(createElement(RunsWithCard, { plan: plan(true) }));

  expect(container.textContent).toContain("Model A");
  expect(button("Own LLM for this step")).toBeUndefined();
});

const modelA = { kind: "agent", agent_id: "fictional-agent", model_id: "model-a" } as const;

/** The Thread as the test needs it: its state, PC and default LLM; the next test gets it back. */
function threadAs(state: string, attachedConnector: string | null, route: unknown): void {
  Object.assign(thread.overview, { state, attachedConnector });
  Object.assign(thread.overview.settings, { route });
}
afterEach(() => { threadAs("live", "pc-b", null); });

// Spec: Sol R1 S2: only the host's PCs answer route options; anyone else isn't told the LLM is gone.
it("tells a viewer who isn't the host nothing about whether the PC offers the LLM", async () => {
  thread.mayChoose = false;
  threadAs("live", "pc-b", modelA);
  await render(inRun(createElement(ThreadDefaultRunsWith)));
  thread.mayChoose = true;

  expect(container.textContent).toContain("model-a");
  expect(container.textContent).not.toContain("Choose another");
});

// Spec: SOT-06a follow-up (the orchestrator's UI wording brief, item 11): module C serves why the PC can't run the
// LLM (CP-11); the row says that reason, worded as the LLM choice words it, not a generic "no longer offers".
it("says why the host's PC can't run the Run's LLM, in module C's served reason", async () => {
  threadAs("live", "pc-b", modelA);
  vi.mocked(listRouteOptions).mockResolvedValue(served("not_logged_in"));
  await render(inRun(createElement(ThreadDefaultRunsWith)));

  expect(container.textContent).toContain("Fictional PC B: not logged in. Choose another.");
  expect(container.textContent).not.toContain("no longer offers");
});

// Spec: Sol R1 S3: a saved Thread's LLM is judged on a PC that offers it, not on whichever PC is listed first.
it("judges a saved Thread's LLM on the PC that offers it", async () => {
  const pc = (connectorId: string, models: readonly string[]) => ({ connectorId, state: "active", name: connectorId, device: { label: connectorId }, status: { online: true, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: models.map((modelId) => ({ modelId, displayName: modelId === "model-a" ? "Model A" : modelId })), reasoningEfforts: [] }], apiRoutes: [], permissionProfiles: [] } }) as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([pc("pc-a", ["model-z"]), pc("pc-b", ["model-a"])]);
  vi.mocked(listRouteOptions).mockImplementation((_thread, connectorId) => Promise.resolve(served(connectorId === "pc-b" ? null : "model_unavailable")));
  threadAs("saved", null, modelA);
  await render(inRun(createElement(ThreadDefaultRunsWith)));

  expect(container.textContent).toContain("Model A");
  expect(container.textContent).not.toContain("Choose another");
});

const startStep = { stepKey: "annotate", llmRequirements: { routeType: "https://w3id.org/hisqu/dmw/process#LlmRoute", requirements: [] } } as unknown as StepPlan;

// Spec: Sol R1 S1 with W-07: the start form says the default once; a step only where it has its own LLM.
it("says nothing on a start step that runs with the start's default but its host's button", async () => {
  const value = { projectId: "p", workflow: "w@1", contentVersion: "c@1", draft: { connectorId: "pc-b", route: modelA, stepRoutes: {} }, onDraftChange: () => undefined, disabled: false };
  await render(createElement(StartRoutesContext.Provider, { value }, createElement(StartStepRoute, { plan: startStep })));

  expect(container.textContent).toBe("Own LLM for this step");
});

// Spec: R2-01 (SOT-06a) with CP-11: a step's own LLM picked while listed stays chosen once its ready agent lists no LLMs, since the server still runs it.
it("keeps a start step's own LLM its agent no longer lists, as the server answers it", async () => {
  const listsNone = { connectorId: "pc-b", state: "active", name: "Fictional PC B", device: { label: "Fictional PC B" }, status: { online: true, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: [], reasoningEfforts: [] }], apiRoutes: [], permissionProfiles: [] } } as unknown as ListedConnector;
  vi.mocked(listConnectors).mockResolvedValue([listsNone]);
  // As the server: it answers the step's route the question names, offered or not; an unnamed one it can't.
  vi.mocked(listStartRouteOptions).mockImplementation((question) => Promise.resolve("annotate" in (question.routes?.step_routes ?? {}) ? served(null) : { ...served(null), options: [] }));
  const draft = { connectorId: "pc-b", route: { kind: "agent", agent_id: "fictional-agent", model_id: null }, stepRoutes: { annotate: modelA } } as const;
  await render(createElement(StartRoutesContext.Provider, { value: { projectId: "p", workflow: "w@1", contentVersion: "c@1", draft, onDraftChange: () => undefined, disabled: false } }, createElement(StartStepRoute, { plan: startStep })));

  expect(container.textContent).toContain("model-a");
  expect(container.textContent).not.toContain("Choose another");
  expect(container.querySelector('[role="listbox"]')).toBeNull();
});

// Spec: Sol R2 S1: the row alone owns whether the picker is open; Cancel brings the step's button back.
it("brings a step's button back when its host cancels the picker", async () => {
  await render(createElement(RunsWithCard, { plan: plan(false) }));
  await act(async () => { button("Own LLM for this step")?.click(); await Promise.resolve(); });
  expect(container.querySelector('[role="listbox"]')).not.toBeNull();

  await act(async () => { button("Cancel")?.click(); await Promise.resolve(); });

  expect(container.querySelector('[role="listbox"]')).toBeNull();
  expect(container.textContent).toBe("Own LLM for this step");
});

// Spec: Sol R3 S9: a step's own LLM, seen by someone who isn't the host, is named, never judged.
it("tells a viewer who isn't the host nothing about whether the PC offers a step's own LLM", async () => {
  thread.mayChoose = false;
  await render(createElement(RunsWithCard, { plan: plan(true) }));
  thread.mayChoose = true;

  expect(container.textContent).toContain("model-a");
  expect(container.textContent).not.toContain("Choose another");
});

// Spec: Sol surface S13: a failed read of the LLMs is said with Retry, never turned into "nothing to choose".
it("says a failed read of the LLMs with Retry", async () => {
  vi.mocked(listRouteOptions).mockRejectedValue(new Error("fictional lost answer"));
  await render(inRun(createElement(ThreadDefaultRunsWith)));

  expect(container.querySelector("button")).not.toBeNull();
  expect(container.textContent).not.toContain("No LLM chosen yet");
});

// Spec: S12, decided (a) by the lead: the Thread's default row lives once; the composer's action opens that row's own picker.
it("shows the default row once and opens its own picker from the composer's action", async () => {
  await render(inRun(createElement(ThreadDefaultRunsWith), createElement(ChooseAgent)));

  expect(container.textContent.split("No LLM chosen yet").length - 1).toBe(1);
  expect(container.querySelector('[role="listbox"]')).toBeNull();
  await act(async () => { button("Choose under Runs with")?.click(); await Promise.resolve(); });

  expect(container.querySelectorAll('[role="listbox"]')).toHaveLength(1);
});

const modelB = { kind: "agent", agent_id: "fictional-agent", model_id: "model-b" } as const;

/** Fictional PC B, online, whose agent reports these LLMs now. */
function pcBReporting(models: readonly string[]): ListedConnector {
  return { connectorId: "pc-b", state: "active", name: "Fictional PC B", device: { label: "Fictional PC B" }, status: { online: true, agents: [{ agentId: "fictional-agent", title: null, status: "ready", unavailableBecause: null, models: models.map((modelId) => ({ modelId, displayName: modelId === "model-a" ? "Model A" : "Model B" })), reasoningEfforts: [] }], apiRoutes: [], permissionProfiles: [] } } as unknown as ListedConnector;
}

/** The server's options on PC B: model A as `modelA` says (it runs, or why not), model B runs. */
function servedWithModelB(modelA: RouteUnavailability | null): RouteOptionListing {
  const listing = served(modelA);
  const [optionA] = listing.options;
  return optionA === undefined ? listing : { ...listing, options: [optionA, { ...optionA, route: modelB, available: true, unavailableReason: null, runsEveryTurn: true }] };
}

async function pick(name: string): Promise<void> {
  const option = [...container.querySelectorAll('[role="option"]')].find((candidate) => candidate.textContent.includes(name));
  await act(async () => { option?.dispatchEvent(new MouseEvent("mousedown", { bubbles: true })); await Promise.resolve(); });
}

// Spec: #234 (disappeared LLM): a failed step whose own LLM no PC offers any more offers the replacement right at the
// step, also on a Run saved when its PC went away, which runs on no PC now; the replacement is the step's own, stored in
// the Run's settings, and nothing else of the Run changes, so Try again runs the same step of the same pinned schema.
it("offers a replacement right at a failed step whose own LLM is gone, and stores only that step's new LLM", async () => {
  threadAs("saved", null, modelA);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(servedWithModelB("model_unavailable"));
  const before = structuredClone(thread.overview.settings);
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true }));

  expect(container.textContent).toContain("Fictional PC B: this LLM is not offered. Choose another.");
  await pick("Model B");

  expect(changeSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 4, { ...before, step_routes: { annotate: modelB } }, {});
});

// Spec: #234 with F106 ("the LLM is chosen per Run"): a failed step that ran with the Run's default says so and replaces
// the default there, so the agent steps after it run with the new LLM too; the steps' own LLMs stay as they are.
it("replaces the Run's default at a failed step that ran with it", async () => {
  threadAs("live", "pc-b", modelA);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(servedWithModelB("model_unavailable"));
  await render(inRun(createElement(RunsWithCard, { plan: plan(false), failed: true })));

  expect(container.textContent).toContain("Run default");
  expect(button("Own LLM for this step")).toBeUndefined();
  await pick("Model B");

  expect(changeSettings).toHaveBeenCalledExactlyOnceWith("thread-1", 4, expect.objectContaining({ route: modelB, step_routes: {} }) as unknown, {});
});

// Spec: #234 (reconnect to the same PC): while the PC doesn't offer a step's own LLM, its LLMs are read again without a
// reload; once it is back the step says nothing more about it, and the reading stops.
it("reads the PC's LLMs again while a step's own LLM is gone, and stops once it is back", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  try {
    threadAs("live", "pc-b", modelA);
    vi.mocked(listRouteOptions).mockResolvedValue(served("not_logged_in"));
    await render(createElement(RunsWithCard, { plan: plan(true) }));
    expect(container.textContent).toContain("Choose another");

    vi.mocked(listRouteOptions).mockResolvedValue(served(null));
    await act(async () => { vi.advanceTimersByTime(15_000); await Promise.resolve(); });
    await act(async () => { await Promise.resolve(); });
    expect(container.textContent).not.toContain("Choose another");
    expect(container.querySelector('[role="listbox"]')).toBeNull();

    const reads = vi.mocked(listRouteOptions).mock.calls.length;
    await act(async () => { vi.advanceTimersByTime(45_000); await Promise.resolve(); });
    expect(listRouteOptions).toHaveBeenCalledTimes(reads);
  } finally {
    vi.useRealTimers();
  }
});

// Spec: #234 with W-22 slice 4: only the host chooses the Run's LLM; another viewer of a failed step sees what it ran
// with, is offered no choice, and nothing of the host's PCs is read for them.
it("names a failed step's LLM to a viewer who isn't the host, without a choice or a read of the host's PCs", async () => {
  thread.mayChoose = false;
  threadAs("live", "pc-b", modelA);
  await render(inRun(createElement(RunsWithCard, { plan: plan(false), failed: true })));
  thread.mayChoose = true;

  expect(container.textContent).toContain("model-a");
  expect(button("Change")).toBeUndefined();
  expect(container.querySelector('[role="listbox"]')).toBeNull();
  expect(listRouteOptions).not.toHaveBeenCalled();
});

// Spec: #234 (the issue's screenshot): a Run saved when its PC went away, with no PC of the host's online, judges its
// LLM against nothing: it says no "not offered" it can't know and opens no empty picker; the hosting line says the PC.
it("says nothing of a failed step's LLM being offered while no PC of the host's is online", async () => {
  threadAs("saved", null, modelA);
  vi.mocked(listConnectors).mockResolvedValue([{ ...pcBReporting(["model-a"]), status: { ...pcBReporting(["model-a"]).status, online: false } }]);
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true }));

  expect(container.textContent).toContain("model-a");
  expect(container.textContent).not.toContain("Choose another");
  expect(container.querySelector('[role="listbox"]')).toBeNull();
});

// Spec: Sol r1 S1: a replacement for the Run's default is judged as the default is, for every turn that runs with it,
// not for the failed step alone; a step's own is judged for the step.
it("judges a failed step's replacement for the Run's default as the default", async () => {
  threadAs("live", "pc-b", modelA);
  await render(inRun(createElement(RunsWithCard, { plan: plan(false), failed: true })));
  expect(listRouteOptions).toHaveBeenCalledWith("thread-1", "pc-b", expect.anything(), null);

  vi.mocked(listRouteOptions).mockClear();
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true }));
  expect(listRouteOptions).toHaveBeenCalledWith("thread-1", "pc-b", expect.anything(), "annotate");
});

// Spec: the review of 0ebaf7030 (item 3): the reading has a settled state: once the failed step's LLM is offered it
// stops, though the step is still failed; one read serves the header and the step.
it("stops reading once a failed step's LLM is offered, with one read of the default for the header and the step", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  // The default's options serve the header and the step's picker; the step's own judge its retry (the last round on #234).
  const reads = (scope: string | null) => vi.mocked(listRouteOptions).mock.calls.filter((call) => (call[3] ?? null) === scope).length;
  try {
    threadAs("live", "pc-b", modelA);
    vi.mocked(listRouteOptions).mockResolvedValue(served("not_logged_in"));
    await render(inRun(createElement(ThreadDefaultRunsWith), createElement(RunsWithCard, { plan: plan(false), failed: true })));
    expect([reads(null), reads("annotate")]).toEqual([1, 1]);

    vi.mocked(listRouteOptions).mockResolvedValue(served(null));
    await act(async () => { vi.advanceTimersByTime(15_000); await Promise.resolve(); });
    await act(async () => { await Promise.resolve(); });
    expect([reads(null), reads("annotate")]).toEqual([2, 2]);
    expect(container.textContent).not.toContain("Choose another");

    await act(async () => { vi.advanceTimersByTime(60_000); await Promise.resolve(); });
    expect([reads(null), reads("annotate")]).toEqual([2, 2]);
  } finally {
    vi.useRealTimers();
  }
});

// Spec: the review of 0ebaf7030 (item 2): the picker offers only LLMs the server's route options confirm: one the PC
// still reports but the server no longer lists, or lists as not running, isn't chosen.
it("offers only LLMs the server confirms runs", async () => {
  threadAs("live", "pc-b", modelA);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-a", "model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(served("model_unavailable"));
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true }));
  await pick("Model B");

  expect(changeSettings).not.toHaveBeenCalled();
});

// Spec: the review of 0ebaf7030 (item 2): a step's own LLM goes back to the Run's default only where the step's PC runs
// that default for the step; else the way back says why it can't.
it("keeps a failed step's own LLM where the Run's default isn't offered for it", async () => {
  threadAs("live", "pc-b", modelB);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-a"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(served("not_logged_in"));
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true }));

  expect(button("Use the Run's default")?.getAttribute("aria-disabled")).toBe("true");
  await act(async () => { button("Use the Run's default")?.click(); await Promise.resolve(); });
  expect(changeSettings).not.toHaveBeenCalled();
});

// Spec: #234 with IM-THREAD ("A Run says a thing once") and the review of 0ebaf7030 (item 1): where a failed step ran with
// the Run's default, its one picker and its one warning are at the step; the header says what it runs with, and its
// Change leads to that picker.
it("shows the Run default's one picker and warning at the failed step; the header's Change leads there", async () => {
  threadAs("live", "pc-b", modelA);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(servedWithModelB("model_unavailable"));
  await render(inRun(createElement(ThreadDefaultRunsWith), createElement(RunsWithCard, { plan: plan(false), failed: true })));

  expect(container.querySelectorAll('[role="listbox"]')).toHaveLength(1);
  expect(container.textContent.split("Choose another").length - 1).toBe(1);
  await act(async () => { button("Change")?.click(); await Promise.resolve(); });
  expect(container.querySelectorAll('[role="listbox"]')).toHaveLength(1);
});

// Spec: the review of 0ebaf7030 (item 1): a picker the host opened in the header stays open when a failed step takes
// the default over: it moves to the step, never closes, never doubles.
it("keeps the default's open picker through the handoff to a failed step", async () => {
  threadAs("live", "pc-b", modelA);
  await render(inRun(createElement(ThreadDefaultRunsWith)));
  await act(async () => { button("Change")?.click(); await Promise.resolve(); });
  expect(container.querySelectorAll('[role="listbox"]')).toHaveLength(1);

  await render(inRun(createElement(ThreadDefaultRunsWith), createElement("div", { id: "step" }, createElement(RunsWithCard, { plan: plan(false), failed: true }))));

  expect(container.querySelectorAll('[role="listbox"]')).toHaveLength(1);
  expect(container.querySelector('#step [role="listbox"]')).not.toBeNull();
});

// Spec: review R2-04: the default's read, once settled, is read again when a step fails on the default, so a turn that
// failed because its PC no longer runs the LLM says so at the step without a reload.
it("reads the Run's LLMs again when a step fails on the default after the read settled", async () => {
  threadAs("live", "pc-b", modelA);
  await render(inRun(createElement(ThreadDefaultRunsWith)));
  expect(container.textContent).not.toContain("Choose another");
  const defaultReads = () => vi.mocked(listRouteOptions).mock.calls.filter((call) => (call[3] ?? null) === null).length;
  const reads = defaultReads();

  vi.mocked(listRouteOptions).mockResolvedValue(served("model_unavailable"));
  await render(inRun(createElement(ThreadDefaultRunsWith), createElement(RunsWithCard, { plan: plan(false), failed: true })));
  await act(async () => { await Promise.resolve(); });

  expect(defaultReads()).toBe(reads + 1);
  expect(container.textContent).toContain("Choose another");
});

// Spec: review R2-07: a Run that needs no LLM (tool steps only) reads nothing of the host's PCs, not even the list, and
// reads nothing again later.
it("reads nothing of the host's PCs for a Run that needs no LLM", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
  Object.assign(thread.overview, { needs: { connector: true, llm: false } });
  try {
    await render(inRun(createElement(ThreadDefaultRunsWith)));
    await act(async () => { vi.advanceTimersByTime(60_000); await Promise.resolve(); });

    expect(listConnectors).not.toHaveBeenCalled();
    expect(listRouteOptions).not.toHaveBeenCalled();
  } finally {
    Object.assign(thread.overview, { needs: { connector: true, llm: true } });
    vi.useRealTimers();
  }
});

/** The server's options read for the step: both LLMs run on PC B, and `lacking` lacks the tools the step requires. */
function servedForStep(lacking: typeof modelA | typeof modelB): RouteOptionListing {
  const listing = servedWithModelB(null);
  const gaps = [{ capability: "tools", known: "no" as const }];
  return { ...listing, options: listing.options.map((option) => (option.route.model_id === lacking.model_id ? { ...option, runsEveryTurn: false, fits: [{ stepKey: "annotate", requirements: [], gaps }] } : option)) };
}

// Spec: review R2-05: whether a step's own LLM may go back to the Run's default, and whether its retry may run, is the
// server's answer for that step (`runsEveryTurn` of the step's options), not only whether the PC runs the LLM.
it("keeps a step's own LLM where the Run's default runs on its PC but lacks what the step requires", async () => {
  threadAs("live", "pc-b", modelA);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-a", "model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(servedForStep(modelA));
  const ownB = { ...plan(true), runsWith: { route: modelB, own: true } } as unknown as ThreadStepPlan;
  await render(createElement(RunsWithCard, { plan: ownB, failed: true }));
  await act(async () => { button("Change")?.click(); await Promise.resolve(); });

  expect(button("Use the Run's default")?.getAttribute("aria-disabled")).toBe("true");
  await act(async () => { button("Use the Run's default")?.click(); await Promise.resolve(); });
  expect(changeSettings).not.toHaveBeenCalled();
});

it("holds a failed step's retry while its own LLM runs on the PC but lacks what the step requires", async () => {
  threadAs("live", "pc-b", modelB);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-a", "model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(servedForStep(modelA));
  const onRetryBlock = vi.fn();
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true, onRetryBlock }));

  expect(onRetryBlock).toHaveBeenLastCalledWith({ reason: "Fictional PC B: lacks tools. Choose another.", choosePc: false });
});

// Spec: review R2-06: the picker that opens by itself when the LLM is gone can be closed; the warning stays, and Change
// opens it again.
it("closes the picker a gone LLM opened, keeps the warning, and opens it again from Change", async () => {
  threadAs("live", "pc-b", modelB);
  vi.mocked(listConnectors).mockResolvedValue([pcBReporting(["model-b"])]);
  vi.mocked(listRouteOptions).mockResolvedValue(servedWithModelB("not_logged_in"));
  await render(createElement(RunsWithCard, { plan: plan(true), failed: true }));
  expect(container.querySelector('[role="listbox"]')).not.toBeNull();

  await act(async () => { button("Cancel")?.click(); await Promise.resolve(); });
  expect(container.querySelector('[role="listbox"]')).toBeNull();
  expect(container.textContent).toContain("Fictional PC B: not logged in. Choose another.");

  await act(async () => { button("Change")?.click(); await Promise.resolve(); });
  expect(container.querySelector('[role="listbox"]')).not.toBeNull();
});
