// @vitest-environment happy-dom
import { withWorkspace } from "../../../../shell/workspace/workspaceTestFixture";
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ALLOWED, allowing, refused } from "../../../../api/access/decisionFixtures";
import { searchCorpora } from "../../../../api/content/searchApi";
import type { SegmentNode } from "../../../../api/content/documentSegments";
import { OPEN_DOMAIN, type ExposedInput, type PreparedWorkflow } from "../../../../api/content/stepPlans";
import { listConnectors } from "../../../../api/connectorsApi";
import { readStartAutomaticHost, type AutomaticHost } from "../../../../api/threads/threadHostingApi";
import { readStartDecision } from "../../../../api/threads/startDecisionApi";
import { readStartHold } from "../../../../api/threads/startHoldApi";
import { listStartWorkflows, prepareStart, startThread } from "../../../../api/threads/threadsApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../../shared/loading/afterTypingPause";
import type { ProjectContextValue } from "../../../../projects/projectContext";
import { chosenProject, inProjects } from "../../../../projects/projectContextFixture";
import type { Decision } from "../../../../api/access/decisions";
import { RefusalRemedyContext } from "../../../../ui/feedback/refusalRemedy";
import { AccessRemedy } from "../../../access";
import { controlBatch, planBatch, previewScope } from "../../../../api/threads/batchesApi";
import { SourceDocumentContext } from "../../../../shared/loading/sourceDocumentReader";
import RunPreparation from "./RunPreparation";

/**
 * Starting a Workflow from New Thread, as historians will (F98, F99, F101, F102): choosing it
 * closes the list and puts the focus on its inputs; the entry it reads is asked where it is
 * needed and Start waits for it; the entry is found with the search Documents uses, in any
 * corpus Documents shows, and the Thread binds that entry's corpus. Fictional data only.
 */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
const COMMIT = "c".repeat(40);
const corpus = (corpusId: string, name: string) => ({ corpusId, name, latestVersion: { collectionId: corpusId, commit: COMMIT }, segmentation: {}, unitTypes: [], segmentLabels: {} });
const LETTERS = corpus("letters", "Fictional letters");
const CHARTERS = corpus("charters", "Fictional charters");
/** A corpus whose vitae hold regests, each led by its vita's head: its units (#104). */
const VITAE = { ...corpus("vitae", "Fictional vitae"), unitTypes: ["subentry"] };
// The corpus worked in, which another tab may change while a preparation stays open.
const workedIn = vi.hoisted(() => ({ corpusId: "letters" }));
vi.mock("../../../sources/corpus/corpusSelectionContext", () => ({
  useCorpusSelection: () => ({ corpora: { status: "loaded", value: [LETTERS, CHARTERS, VITAE] }, selectedCorpus: workedIn.corpusId === "letters" ? LETTERS : CHARTERS, hiddenCorpusIds: new Set() }),
}));
vi.mock("../../../../api/threads/batchesApi", async (original) => ({ ...await original(), planBatch: vi.fn().mockResolvedValue({ batchId: "batch-1", state: "planned" }), controlBatch: vi.fn(), previewScope: vi.fn() }));
vi.mock("../../../../api/content/workflowsApi", () => ({
  listContentVersions: vi.fn().mockResolvedValue([{ reference: "project@model", commit: "model", committedAt: "2026-10-21T12:00:00Z", message: "Model" }]),
  listWorkflows: vi.fn().mockResolvedValue({
    version: "project@model",
    workflows: [
      { reference: "annotate@1", name: "Fictional annotation", description: "", stepCount: 2, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [{ label: "Subject", accepts: [{ type: "https://w3id.org/hisqu/dmw/process#Document", many: false, segmentType: null, holds: [] }], required: true }], purpose: null, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "active", reason: null, replacedBy: null }, startsNewWork: true },
      { reference: "guideline@1", name: "Fictional guideline", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: null, library: null, fromBasis: true, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "active", reason: null, replacedBy: null }, startsNewWork: true },
      { reference: "expand@1", name: "Fictional expansion", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: null, library: null, fromBasis: true, partOf: [{ reference: "annotate@1", name: "Fictional annotation" }], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "active", reason: null, replacedBy: null }, startsNewWork: true },
      { reference: "accept@1", name: "Fictional acceptance", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: "accept_results", library: null, fromBasis: true, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "active", reason: null, replacedBy: null }, startsNewWork: true },
      { reference: "edit@1", name: "Fictional item edit", description: "", stepCount: 3, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: "edit_item", library: null, fromBasis: true, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "active", reason: null, replacedBy: null }, startsNewWork: true },
      { reference: "old@1", name: "Fictional retired reading", description: "", stepCount: 1, readsSourceVersion: false, runsInProject: true, abstract: false, inputs: [], purpose: null, library: null, fromBasis: false, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "retired", reason: "Fictional: merged.", replacedBy: "guideline" }, startsNewWork: false },
      { reference: "develop@1", name: "Fictional skeleton", description: "", stepCount: 3, readsSourceVersion: false, runsInProject: true, abstract: true, inputs: [], purpose: null, library: null, fromBasis: true, partOf: [], kindClass: "https://w3id.org/hisqu/dmw/process#Workflow", generalWorkflows: [], theme: null, searchText: "", lifecycle: { state: "active", reason: null, replacedBy: null }, startsNewWork: true },
    ],
  }),
  openProjectContent: vi.fn(),
}));
vi.mock("../../../../api/content/searchApi", async (original) => ({ ...await original(), readSearchEngine: vi.fn().mockResolvedValue({ engine: "sqlite_fts5", features: [] }), searchCorpora: vi.fn() }));
vi.mock("../../../../api/content/versionsApi", () => ({ getVersionLabels: vi.fn().mockResolvedValue([]) }));
vi.mock("../../../../api/threads/threadsApi", () => ({
  newClientKey: () => "fresh-key",
  fitThreadTitle: (title: string) => title,
  listThreads: vi.fn().mockResolvedValue([]),
  listRecentWorkflows: vi.fn().mockResolvedValue([]),
  readThread: vi.fn(),
  startThread: vi.fn().mockResolvedValue({ threadId: "thread-1" }),
  prepareStart: vi.fn(),
  listStartWorkflows: vi.fn(),
}));
vi.mock("../../../../api/threads/startDecisionApi", () => ({ readStartDecision: vi.fn() }));
vi.mock("../../../../api/threads/startHoldApi", () => ({ readStartHold: vi.fn() }));
vi.mock("../../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn(), onThreadListChanged: () => () => undefined }));
vi.mock("../../../../api/connectorsApi", () => ({ listConnectors: vi.fn().mockResolvedValue([]) }));
vi.mock("../../../../api/threads/threadHostingApi", () => ({ readStartAutomaticHost: vi.fn() }));
// "Connect this PC", as a marker: its own rule of when to show is the connectors feature's.
vi.mock("../../../connectors/setup/ConnectorSetupButton", async () => {
  const { createElement: element } = await import("react");
  return { default: () => element("a", { "data-testid": "connect-this-pc" }, "Connect this PC") };
});
/** Whether the annotation Workflow's agent step runs with an LLM (F106), as the server plans an agent step and answers whether the start needs one. */
const agentStep = vi.hoisted(() => ({ llmRequirements: false }));
vi.mock("../../../../api/threads/routeOptions", async (original) => ({
  ...await original(),
  listStartRouteOptions: vi.fn(() => Promise.resolve({ reportReceivedAt: null, overridesUsed: [], options: [], workspaceFileSteps: [], suggestedPermissionProfile: "fictional-profile", needsRoute: agentStep.llmRequirements })),
}));
const starred = vi.hoisted(() => new Set<string>());
const stars = vi.hoisted(() => ({ status: "loaded", saving: false }));
vi.mock("../../../profile/preferences/userPreferences", async () => {
  const { DEFAULT_USER_PREFERENCES } = await import("../../../../api/userPreferencesApi");
  return { useUserPreferences: () => ({ ...stars, preferences: { ...DEFAULT_USER_PREFERENCES, favouriteWorkflows: starred } }), changePreferences: vi.fn() };
});

const SUBJECT_INPUT: Omit<ExposedInput, "source" | "binding"> = { name: "subject", label: "Subject", description: "", accepts: [{ type: "https://w3id.org/hisqu/dmw/process#Document", many: false, segmentType: null, holds: [] }], required: true, value: null, default: null, wiredFrom: null, made: null, takesValue: true, takesItem: false, takesAnnotationSet: false, presentations: [], itemKinds: [], asksPerson: false, asksEntry: false, domain: OPEN_DOMAIN, destination: "expand.subject" };
/** The prepared annotation Workflow: it reads the entry; without one the server names it missing. */
function annotation(subject: string | null): PreparedWorkflow {
  return {
    reference: "annotate@1",
    ready: subject !== null,
    reasons: subject === null ? [{ code: "missing_context", input: "subject", accepts: SUBJECT_INPUT.accepts }] : [],
    inputs: [{ ...SUBJECT_INPUT, source: subject === null ? "missing" : "context", binding: "subject" }],
    steps: [
      { stepKey: "expand", name: "Fictional expansion", stepKind: "tool", ready: subject !== null, waitsFor: [], reasons: [], inputs: [], asked: [], prompt: null, llmRequirements: null, needsPerson: false, usesLlm: false },
      { stepKey: "annotate", name: "Fictional annotating", stepKind: "agent", ready: false, waitsFor: ["expand"], reasons: [], inputs: [], asked: [], prompt: "Annotate the fictional entry with {guideline}.", llmRequirements: agentStep.llmRequirements ? { requirements: [], routePick: { view: "llm_route", target: "https://w3id.org/hisqu/dmw/process#LlmRoute", via: "own", tied: [] } } : null, needsPerson: false, usesLlm: true },
    ],
    asked: [],
  };
}
/** The prepared guideline Workflow: it reads no entry. */
const GUIDELINE: PreparedWorkflow = { reference: "guideline@1", ready: true, reasons: [], inputs: [], steps: [], asked: [] };
/** A charter the one search finds by its text, in a corpus other than the one worked in. */
const HIT = { corpusVersion: { collectionId: "charters", commit: COMMIT }, document: { documentId: "charter-7", version: "b".repeat(40) }, segmentPath: "body.1", documentKey: "Charter 7", shortKey: null, snippet: { text: "the toll of the harbour", matches: [[16, 23] as const] }, unitPath: null, context: null, contextPath: null, attached: [], byKey: false };

let container: HTMLDivElement;
let root: Root;
/** Lets the clock run on, by default for the typing pause after which a start is prepared again. */
const settle = (milliseconds = TYPING_PAUSE_MILLISECONDS) => vi.advanceTimersByTimeAsync(milliseconds);

beforeEach(async () => {
  vi.useFakeTimers();
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  // Spec: this preparation test uses fictional API answers only; it must never contact a server.
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("Unmocked preparation request")));
  vi.clearAllMocks();
  starred.clear();
  starred.add("guideline");
  agentStep.llmRequirements = false;
  workedIn.corpusId = "letters";
  // The server's decision on each start: allowed, unless a test says otherwise.
  vi.mocked(readStartDecision).mockResolvedValue(ALLOWED);
  // Nothing holds the project's Runs, unless a test says otherwise.
  vi.mocked(readStartHold).mockResolvedValue(null);
  vi.mocked(prepareStart).mockImplementation(({ workflow, bindings }) => Promise.resolve(workflow === "guideline@1" ? GUIDELINE : annotation(bindings.subject ?? null)));
  vi.mocked(searchCorpora).mockResolvedValue({ corpusVersions: [HIT.corpusVersion], engine: { engine: "sqlite_fts5", features: [] }, cleared: false, total: 0, nextOffset: null, index: "ready", hits: [HIT] });
  // Module B's answer for a start from documents: only the annotation takes one.
  vi.mocked(listStartWorkflows).mockResolvedValue(new Set(["annotate@1"]));
  vi.mocked(previewScope).mockResolvedValue({ unitCount: 1, units: [], workflowTakesUnits: true });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await renderPreparation();
});

/** As the working app supplies them (app/WorkingAppRemedies.tsx): Access's ways on from a refusal. */
const accessRemedy = (decision: Decision) => createElement(AccessRemedy, { decision });

/** `preparation` where the projects are `projects`: by default the start's own, chosen, where the user may propose changes and release. */
function inProject(preparation: ReactElement, projects: ProjectContextValue = chosenProject("fictional-project", allowing(["propose_change", "make_release"], "fictional-project"))): ReactElement {
  return withWorkspace(createElement(MemoryRouter, null, createElement(RefusalRemedyContext.Provider, { value: accessRemedy }, inProjects(preparation, projects))));
}

/** The preparation of a start from nothing in the fictional project, where the projects are `projects`. */
async function renderPreparation(projects?: ProjectContextValue): Promise<void> {
  await act(async () => {
    root.render(inProject(createElement(RunPreparation, {
      intent: { kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [], corpusVersion: null },
      requestKey: "request-1",
      onStarted: vi.fn(),
    }), projects));
    await settle(0);
  });
}

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
  expect(fetch).not.toHaveBeenCalled();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function choose(name: string): Promise<void> {
  await act(async () => {
    [...container.querySelectorAll("label")].find((label) => label.textContent.includes(name))?.querySelector("input")?.click();
    await settle();
  });
}

function startButton(): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === "threads.prepare.run.start");
  if (found === undefined) throw new Error("no Start");
  return found;
}

it("closes the list on a choice, focuses the entry it reads, and holds Start until the entry is chosen", async () => {
  await choose("Fictional annotation");
  // F98: the list is closed to the chosen card, and the focus is on its first input.
  expect(container.querySelectorAll('input[type="radio"]')).toHaveLength(0);
  expect(container.textContent).toContain("threads.prepare.run.backToSelection");
  const search = container.querySelector<HTMLInputElement>('input[type="search"]');
  expect(search).not.toBeNull();
  expect(document.activeElement).toBe(search);
  // F101: the entry is asked where it is given, and Start says what it needs.
  expect(container.textContent).toContain("threads.prepare.run.chooseEntry");
  // TR-A2-05: the steps fold into one line; no prompt or wiring on the start form.
  const plan = [...container.querySelectorAll("details")].find((details) => details.querySelector("summary")?.textContent === "threads.plan.stepCount");
  expect(plan?.open).toBe(false);
  expect(plan?.querySelectorAll("li")).toHaveLength(2);
  expect(container.textContent).not.toContain("Annotate the fictional entry");
  expect(container.textContent).not.toContain("threads.plan.waitsFor");
  expect(container.textContent).toContain("threads.prepare.run.missing");
  expect(startButton().disabled).toBe(true);
});

it("finds the entry with the search Documents uses, in another corpus too, and starts on that entry's corpus", async () => {
  await choose("Fictional annotation");
  const search = container.querySelector<HTMLInputElement>('input[type="search"]');
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(search, "harbour");
    search?.dispatchEvent(new Event("input", { bubbles: true }));
    await settle();
  });
  // F102: the shown corpora, as Documents searches them, not only the corpus worked in.
  expect(vi.mocked(searchCorpora).mock.lastCall?.[1]).toMatchObject({ query: "harbour", scope: { corpusIds: [], versions: [] } });
  const scrolled = vi.spyOn(Element.prototype, "scrollIntoView");
  const box = [...container.querySelectorAll<HTMLInputElement>('li input[type="checkbox"]')].find((each) => each.closest("li")?.textContent.includes("Charter 7"));
  act(() => { box?.click(); });
  // Commit the selected bindings (and start their pause) before advancing the wait.
  await act(async () => { await settle(); });
  expect(container.textContent).not.toContain("threads.prepare.run.chooseEntry");
  expect(startButton().disabled).toBe(false);
  // TR-A2-07 with PRV-176: one tick; the query and the ticked hit stay, the chosen card keeps its passage, Start comes into view.
  expect([container.querySelector<HTMLInputElement>('input[type="search"]')?.value, box?.checked]).toEqual(["harbour", true]);
  expect(scrolled.mock.contexts).toContain(startButton().parentElement);
  const chosen = container.querySelector('ul[aria-label="threads.prepare.documents.chosen"]');
  expect(chosen?.textContent).toContain("Charter 7");
  expect(chosen?.querySelector("mark")?.textContent).toBe("harbour");
  await act(async () => { startButton().click(); await settle(0); });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    workflow: "annotate@1",
    bindings: expect.objectContaining({ subject: `charter-7@${"b".repeat(40)}`, corpus_version: `charters@${COMMIT}` }) as unknown,
  }));
});

// Spec: F106 with TR-A2-04 (Sol S1): a Workflow with an agent step starts only once its LLMs are read, so its first agent step never runs on one nobody saw.
it("holds Start until the start's PCs are read when a step runs with an LLM", async () => {
  agentStep.llmRequirements = true;
  // Automatic hosting's choice for this start, the first LLM the form shows (Sol round 3 R1).
  let answer: (host: AutomaticHost) => void = () => undefined;
  vi.mocked(readStartAutomaticHost).mockReturnValue(new Promise((resolve) => { answer = resolve; }));
  // The server finds the start ready: only the LLM choice can hold it.
  vi.mocked(prepareStart).mockResolvedValue(annotation("charter-7"));
  await choose("Fictional annotation");

  expect(startButton().disabled).toBe(true);
  await act(async () => { answer({ connectorId: "pc-a", route: { kind: "agent", agent_id: "fictional-agent", model_id: null }, settings: null, lastEntryNumber: null }); await settle(); });
  expect(startButton().disabled).toBe(false);
});

// Spec: TR-B5-01 with F101: a start that needs an LLM, with none chosen and no PC to choose one on, doesn't offer Start; it names what is missing and the next action beside it.
it("offers no Start without an LLM where one is needed, and names connecting a PC beside it", async () => {
  agentStep.llmRequirements = true;
  vi.mocked(readStartAutomaticHost).mockResolvedValue(null);
  vi.mocked(prepareStart).mockResolvedValue(annotation("charter-7"));
  await choose("Fictional annotation");
  await act(async () => { await settle(); });

  expect(startButton().disabled).toBe(true);
  expect(container.textContent).toContain("threads.prepare.run.missingLlm");
  expect(container.querySelector('[data-testid="connect-this-pc"]')).not.toBeNull();
});

// Spec: the orchestrator's finding on start-route-choice: tool and person steps run without an LLM, so their start asks for none.
it("asks for no LLM and sends no routes where no step runs with one", async () => {
  await choose("Fictional guideline");
  await act(async () => { startButton().click(); await settle(0); });

  expect(listConnectors).not.toHaveBeenCalled();
  expect(readStartAutomaticHost).not.toHaveBeenCalled();
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ workflow: "guideline@1", routes: null }));
});

const MAY_NOT_RELEASE = refused({ needs: "release", holders: [], deciders: [], canRequest: false }, "fictional-project");

// Spec: Johannes, 12 Nov 10:38 and 17 Nov 09:07: only people who may release start a release Run; the
// start says so before it starts, by the server's decision on the start's own project and bindings.
it("holds Start and names the refusal and the Access page where the server refuses the start", async () => {
  vi.mocked(readStartDecision).mockResolvedValue(MAY_NOT_RELEASE);
  await choose("Fictional guideline");
  expect(readStartDecision).toHaveBeenCalledWith("fictional-project", "guideline@1", expect.objectContaining({ content_version: "project@model" }), expect.anything());
  expect(startButton().disabled).toBe(true);
  expect(container.textContent).toContain("refusals.blocked.need");
  expect(container.querySelector('a[href="/p/fictional-project/settings/access"]')?.textContent).toBe("refusals.blocked.accessPage");
});

// Spec: audit C4, IM-PROJECTS 24 Nov: a free Run needs `propose_change`; where the project refuses it, Start stays shut
// and says what is missing before anything is typed, rather than failing late.
it("holds a free Run's Start and names what it needs where the project refuses proposing changes", async () => {
  const mayNotPropose = refused({ needs: "propose", holders: [], deciders: [], canRequest: false }, "fictional-project");
  await renderPreparation(chosenProject("fictional-project", new Map([["propose_change", mayNotPropose]])));
  expect(startButton().disabled).toBe(true);
  expect(container.textContent).toContain("refusals.blocked.need");
  expect(readStartDecision).not.toHaveBeenCalled();
});

// Spec: V21 and the image review of 25 Nov (E2-V2): a project held for the process ontology update says so where its
// Run is prepared, above the choice and before any Start, with the way to the change set it waits for; Start stays
// unavailable while it holds.
it("says what holds the project's Runs before Start, with the change set it waits for, and keeps Start unavailable", async () => {
  vi.mocked(readStartHold).mockResolvedValue({ waitsForCurators: false, items: "Fictional step", changeSetId: "fictional-update" });
  // A preparation opened now, which reads the hold afresh.
  await act(async () => { root.unmount(); await Promise.resolve(); });
  root = createRoot(container);
  await renderPreparation();
  await choose("Fictional guideline");
  const text = container.textContent;
  expect(text).toContain("threads.prepare.hold.moveForCurators");
  expect(text.indexOf("threads.prepare.hold.title")).toBeLessThan(text.indexOf("Fictional guideline"));
  expect(container.querySelector('a[href*="reviews/fictional-update"]')?.textContent).toBe("threads.prepare.hold.changeSet");
  expect(startButton().getAttribute("aria-disabled")).toBe("true");
  await act(async () => { startButton().click(); await settle(); });
  expect(startThread).not.toHaveBeenCalled();
});

// Sol r1 R1 of 12 Nov: Start stays shut until the decision is known.
it("holds Start while the server's decision on the start is unknown", async () => {
  vi.mocked(readStartDecision).mockReturnValueOnce(new Promise(() => undefined));
  await choose("Fictional guideline");
  expect(startButton().disabled).toBe(true);
  expect(container.textContent).not.toContain("refusals.blocked.need");
});

// Sol r1 R1 of 12 Nov: and where it couldn't be read, it stays shut and offers to read it again.
it("holds Start and offers a retry where the decision couldn't be read", async () => {
  vi.mocked(readStartDecision).mockRejectedValueOnce(new Error("Fictional outage.")).mockResolvedValue(MAY_NOT_RELEASE);
  await choose("Fictional guideline");
  expect(startButton().disabled).toBe(true);
  const retry = [...container.querySelectorAll("button")].find((button) => button.textContent === "errors.retry");
  expect(retry).toBeDefined();
  await act(async () => { retry?.click(); await settle(); });
  expect(startButton().disabled).toBe(true);
  expect(container.textContent).toContain("refusals.blocked.need");
});

it("asks for no documents where the Workflow reads none", async () => {
  // F99: a Workflow that binds no subject has no documents field.
  await choose("Fictional guideline");
  expect(container.textContent).not.toContain("threads.prepare.run.worksOn");
  expect(container.querySelector('input[type="search"]')).toBeNull();
  expect(startButton().disabled).toBe(false);
});

// Spec: A8 (VF0-J1-15): "Accept the knowledge data" starts here, its result picked at the start; a shipped Workflow that starts from its own action, as editing an item, is not offered.
it("offers the acceptance Workflow, whose result is picked here, and not one that starts from its own action", () => {
  const offered = container.querySelector("fieldset")?.textContent ?? "";
  expect(offered).toContain("Fictional acceptance");
  expect(offered).not.toContain("Fictional item edit");
});

// Spec: ADR-0043 D1, an abstract Workflow never starts a Run; entry points leave it out.
it("does not offer an abstract Workflow", () => {
  expect(container.querySelector("fieldset")?.textContent ?? "").not.toContain("Fictional skeleton");
  // Spec: #251, PG-6: a retired Workflow starts no new Run, so the chooser leaves it out, as module B's listing says.
  // does not offer a retired Workflow.
  expect(container.querySelector("fieldset")?.textContent ?? "").not.toContain("Fictional retired reading");
});

// Spec: F97: the chooser is every Workflow list (`WorkflowGroupList`, its own test); each Workflow's card carries its marks.
it("groups the Workflows as every Workflow list, each card with its marks (F97)", () => {
  // The parts are folded until opened, as in every Workflow list (#251).
  const parts = [...container.querySelectorAll<HTMLButtonElement>("fieldset button[aria-expanded]")].find((toggle) => toggle.textContent.includes("workflows.list.groups.parts"));
  act(() => { parts?.click(); });
  const card = [...container.querySelectorAll("fieldset section label")].find((label) => label.textContent.includes("Fictional expansion"));
  expect(card?.textContent).toContain("workflows.list.partOf");
  expect(card?.textContent).toContain("workflows.list.groups.basis");
  // The star's click itself is checked in a browser (the capture): happy-dom activates a label's radio for a button inside it.
});

it("starts a document's entry on the corpus it came with, whatever corpus is chosen later (BA16-07)", async () => {
  workedIn.corpusId = "charters";
  const prepareFromDocument = async () => {
    await act(async () => {
      root.render(inProject(createElement(RunPreparation, {
        key: "request-3",
        intent: { kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [{ document: HIT.document, label: "Charter 7" }], corpusVersion: `charters@${COMMIT}` },
        requestKey: "request-3",
        onStarted: vi.fn(),
      })));
      await settle();
    });
  };
  await prepareFromDocument();
  // Another tab chooses another corpus to work in; this preparation renders again with it.
  workedIn.corpusId = "letters";
  await prepareFromDocument();
  await act(async () => { startButton().click(); await settle(0); });
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({
    bindings: expect.objectContaining({ subject: `charter-7@${"b".repeat(40)}`, corpus_version: `charters@${COMMIT}` }) as unknown,
  }));
});

// Spec: F123 with F28: started from a document, the chooser offers only the Workflows module B finds take it, before any pick, and each card says what its Workflow takes.
it("offers only the Workflows that take the document started from, each saying what it takes", async () => {
  // Started from nothing, every Workflow is offered and module B is not asked.
  expect(listStartWorkflows).not.toHaveBeenCalled();
  expect(container.querySelector("fieldset")?.textContent).toContain("Fictional guideline");
  await act(async () => {
    root.render(inProject(createElement(RunPreparation, {
      key: "request-4",
      intent: { kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [{ document: HIT.document, label: "Charter 7" }], corpusVersion: `charters@${COMMIT}` },
      requestKey: "request-4",
      onStarted: vi.fn(),
    })));
    await settle();
  });
  expect(listStartWorkflows).toHaveBeenCalledWith("fictional-project", expect.objectContaining({ subject: `charter-7@${"b".repeat(40)}` }), expect.anything());
  const offered = [...(container.querySelector("fieldset")?.querySelectorAll("label") ?? [])];
  const annotationCard = offered.find((label) => label.textContent.includes("Fictional annotation"));
  // The starred guideline takes no document, so it isn't offered even among the favourites.
  expect(offered.some((label) => label.textContent.includes("Fictional guideline"))).toBe(false);
  expect(annotationCard?.textContent).toContain("threads.prepare.run.takes");
});

it("moves the focus to the inputs again when the chosen Workflow is chosen again (TR-B5-06)", async () => {
  await choose("Fictional annotation");
  const search = () => container.querySelector<HTMLInputElement>('main input[type="search"], input[type="search"]');
  // The person reopens the list, then keeps the same Workflow.
  await act(async () => {
    [...container.querySelectorAll("button")].find((button) => button.textContent === "threads.prepare.run.backToSelection")?.click();
    await settle();
  });
  (document.activeElement as HTMLElement | null)?.blur();
  expect(document.activeElement).toBe(document.body);
  await choose("Fictional annotation");
  expect(container.querySelectorAll('input[type="radio"]')).toHaveLength(0);
  expect(document.activeElement).toBe(search());
});

it("narrows the one vita started from to one of its regests, which the Run reads with its head (#258, #104)", async () => {
  const vita = { documentId: "vita-12", version: "d".repeat(40) };
  const segment = (segmentPath: string, segmentType: string, text: string, start: number) => ({ segmentPath, segmentType, text, start, end: start + text.length });
  // The regest's sentences cover it wholly, so the shown segments leave it out; the tree holds it (Sol r1).
  const node = (path: string, segmentType: string, start: number, end: number, children: readonly SegmentNode[] = []): SegmentNode => ({ path, segmentType, start, end, context: null, children });
  const tree = node("", "entry", 0, 35, [node("head", "head", 0, 15), { ...node("subentry.2", "subentry", 16, 35, [node("subentry.2/sentence.1", "sentence", 16, 35)]), context: "head" }]);
  const read = { ref: vita, corpusId: "vitae", key: "Vita 12", metadata: {}, fullText: "Fictional head. A fictional regest.", segments: [segment("head", "head", "Fictional head.", 0), segment("subentry.2/sentence.1", "sentence", "A fictional regest.", 16)], unitContexts: new Map([["subentry.2", "head"]]), tree };
  const reader = { read: () => Promise.resolve(read), name: () => Promise.resolve("Vita 12"), watch: () => () => undefined };
  await act(async () => {
    root.render(inProject(createElement(SourceDocumentContext.Provider, { value: reader }, createElement(RunPreparation, {
      intent: { kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [{ document: vita, label: "Vita 12" }], corpusVersion: `vitae@${COMMIT}` },
      key: "request-2",
      requestKey: "request-2",
      onStarted: vi.fn(),
    }))));
    await settle();
  });
  await choose("Fictional annotation");
  // The start is prepared after the typing pause, then the vita is read.
  await act(async () => { await settle(); });
  const part = container.querySelector('option[value="subentry.2"]')?.parentElement as HTMLSelectElement;
  expect(part.textContent).toContain("Subentry 2: A fictional regest.");
  await act(async () => {
    part.value = "subentry.2";
    part.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
  });
  await act(async () => { startButton().click(); await settle(0); });
  const regest = `vita-12@${"d".repeat(40)}#subentry.2`;
  expect(startThread).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ bindings: expect.objectContaining({ subject: regest, selection: [regest, `vita-12@${"d".repeat(40)}#head`] }) as unknown }));
});

/** The annotation Workflow chosen as a batch over one charter on a PC's LLM, in its own preparation (key), prepared again after the typing pause. */
async function prepareBatch(): Promise<void> {
  vi.mocked(readStartAutomaticHost).mockResolvedValue({ connectorId: "pc-1", route: { kind: "agent", agent_id: "fictional-agent", model_id: null }, settings: null, lastEntryNumber: null });
  await act(async () => {
    root.render(inProject(createElement(RunPreparation, { key: "request-3", intent: { kind: "run", projectId: "fictional-project", returnTo: null, workflow: null, entries: [{ document: { documentId: "charter-7", version: "b".repeat(40) }, label: "Charter 8" }], corpusVersion: `letters@${COMMIT}` }, requestKey: "request-3", onStarted: vi.fn() })));
    await settle();
  });
  await choose("Fictional annotation");
  await choose("batches.start.asBatch");
  await act(async () => { await settle(); });
}

// Spec: SB-21 with F31: many documents start from the same preparation, as a batch on the LLM it suggests (workflows.md);
// the documents are named by their versions, never by a title another document's key may equal (Sol r1, P1-1).
it("starts the chosen Workflow on the chosen documents as a batch from the same preparation", async () => {
  await prepareBatch();
  // Start is offered once the batch is prepared.
  expect(startButton().disabled).toBe(false);
  // The batch's request key carries a SHA-256 digest, which runs off the faked clock: wait until the batch is started.
  await act(async () => { startButton().click(); await vi.waitFor(() => { expect(controlBatch).toHaveBeenCalled(); }); });
  const route = { kind: "agent", agent_id: "fictional-agent", model_id: null };
  expect(planBatch).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ workflow: "annotate@1", corpusVersion: `letters@${COMMIT}`, scope: { documents: [`charter-7@${"b".repeat(40)}`] }, threadSettings: null, routes: { route, step_routes: {}, permission_mode: "auto_review" }, connectorId: "pc-1" }));
  expect(controlBatch).toHaveBeenCalledWith("batch-1", "start");
  expect(startThread).not.toHaveBeenCalled();
});

// Spec: SB-21 with F101: each child Run is bound to a unit, so Start waits for batch planning's answer on the Workflow and the units, and says why it's no.
it.each([
  ["whose Workflow can't take the units it binds each Run to", { unitCount: 1, workflowTakesUnits: false }, "batches.start.problem.notTaken"],
  ["whose choices name no unit", { unitCount: 0, workflowTakesUnits: true }, "batches.start.problem.noUnits"],
])("doesn't offer Start for a batch %s", async (_case, answer, why) => {
  vi.mocked(previewScope).mockResolvedValue({ units: [], ...answer });
  await prepareBatch();
  expect(previewScope).toHaveBeenLastCalledWith("fictional-project", `letters@${COMMIT}`, { documents: [`charter-7@${"b".repeat(40)}`] }, expect.any(AbortSignal), { workflow: "annotate@1", contentVersion: "project@model" });
  expect(startButton().disabled).toBe(true);
  expect(container.textContent).toContain(why);
});
