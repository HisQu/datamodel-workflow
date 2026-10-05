import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { DocumentPaneProps } from "../documents/DocumentPane";
import type { PipelinePaneProps } from "../pipeline/PipelinePane";
import type ThreadBar from "./ThreadBar";
import type { OntologyPin } from "../threads/threadTypes";
import type { WorkspaceSearch } from "./navigation";
import { thread } from "../threads/threadFixtures.testSupport";
import { projection, reference } from "../ontology/modelReview.testSupport";
import Workspace from "./Workspace";

const router = vi.hoisted(() => ({
  search: {} as WorkspaceSearch,
  listeners: new Set<() => void>(),
  navigate: vi.fn(),
}));
const preferences = vi.hoisted(() => ({ save: vi.fn() }));
const pipelineCallbacks = vi.hoisted(() => ({ created: undefined as PipelinePaneProps['onOpenThread'] }));
vi.hoisted(() => {
  vi.stubEnv("VITE_API_BASE", "http://localhost");
  vi.stubEnv("VITE_PROJECT_ID", "project");
});
vi.mock("@tanstack/react-router", async () => {
  const { useSyncExternalStore } = await import("react");
  return {
    useSearch: () => useSyncExternalStore(listener => {
      router.listeners.add(listener);
      return () => { router.listeners.delete(listener); };
    }, () => router.search),
    useNavigate: () => router.navigate,
  };
});
vi.mock("../auth", async () => {
  const { account } = await import("../threads/threadFixtures.testSupport");
  return { useAuth: () => ({ account, logout: vi.fn(async () => {}) }) };
});
vi.mock("../theme/useTheme", () => ({ useTheme: () => ({ theme: "light", setTheme: vi.fn() }) }));
vi.mock("../i18n", () => ({ setUiLanguage: vi.fn(async () => {}) }));
vi.mock("../branches/ProjectBranchPicker", () => ({ default: () => <p>Project branches</p> }));
vi.mock("./usePreferences", () => ({ usePreferences: () => ({
  current: { data: { preferences: { left_fraction: 0.5, thread_bar_fraction: 0.25 } } },
  save: { mutate: preferences.save, isPending: false },
}) }));
vi.mock("../documents/DocumentPane", () => ({ default: ({ reference }: DocumentPaneProps) =>
  <p>Document {reference.document_id} at {reference.revision}</p>,
}));
vi.mock("../sources/DocumentSelection", () => ({ default: () => <p>Choose source</p> }));
vi.mock("../pipeline/PipelinePane", async () => {
  const { useState } = await import("react");
  function PipelineCapability({ threadId, runId, resultSeed, onOpenThread }: PipelinePaneProps) {
    const [draft, setDraft] = useState("");
    return <><p>Pipeline for {threadId ?? "new"}, run {runId ?? "new"}</p>
      {resultSeed && <output aria-label="Selected input reference">{JSON.stringify(resultSeed)}</output>}
      <button onClick={() => { pipelineCallbacks.created = onOpenThread; }}>Capture journal creation</button>
      <label>Unsubmitted pipeline input<input value={draft} onChange={event => setDraft(event.target.value)} /></label></>;
  }
  return { default: PipelineCapability };
});
vi.mock("./OntologyPane", () => ({ default: (props: {
  reference?: OntologyPin["result_reference"]; closure?: string; term?: string;
}) => <output aria-label="Opened ontology authority">{JSON.stringify(props)}</output> }));
vi.mock("./ThreadBar", async () => {
  const { internalLinkProps } = await import('../ui/internalLink');
  return { default: ({ active, onOpenOntology, onSelect, onReuseResult, onOpenReference, onOpenPipeline }: Parameters<typeof ThreadBar>[0]) => <aside aria-label="Thread capability">
  <p>Active thread {active}</p>
  <button {...internalLinkProps(onOpenOntology ?? (() => {}), candidate)}>Open candidate class</button>
  <button {...internalLinkProps(onOpenReference, exactDocument)}>Open exact source</button>
  <button {...internalLinkProps(onOpenReference, reference)}>Open exact artifact</button>
  <button {...internalLinkProps(onOpenPipeline, 'producer', 'attempt')}>Open exact pipeline</button>
  <button onClick={() => onSelect("next-thread")}>Select next thread</button>
  <button onClick={() => onReuseResult?.(reference)}>Use recorded result</button>
</aside> };
});

const candidate: OntologyPin = {
  view: "ontology", branch: "main", release_sha256: projection().snapshot.closure_sha256,
  term_iri: "urn:Person", result_reference: reference,
};
const exactDocument = { project_id: 'project', corpus_id: 'corpus', document_id: 'doc', revision: 'source-r1', text_sha256: 'exact-text' };
const document = {
  view: "document" as const,
  document: { corpus_id: "corpus", document_id: "doc", revision: "source-r1" },
  target: { view: "document" as const, corpus_id: "corpus", document_id: "doc", source_revision: "source-r1" },
};
const clients = new Set<QueryClient>();
function mount(search: WorkspaceSearch) {
  router.search = search;
  router.navigate.mockImplementation(({ search: next }: { search: WorkspaceSearch }) => {
    router.search = next;
    router.listeners.forEach(listener => listener());
  });
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const request = new Request(input, init);
    const url = new URL(request.url);
    if (url.pathname === "/api/projects/project/settings") return Response.json({ config: { corpus_id: "corpus" } });
    if (url.pathname.startsWith("/api/runs/")) return Response.json({
      ...thread, thread_id: url.pathname.split("/").at(-1), status: "draft", prepared: null,
    });
    throw new Error(`Unexpected workspace request ${request.url}`);
  });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  clients.add(client);
  render(<QueryClientProvider client={client}><Workspace /></QueryClientProvider>);
}
afterEach(() => {
  cleanup();
  clients.forEach(client => client.clear());
  clients.clear();
  router.listeners.clear();
  vi.restoreAllMocks();
  router.navigate.mockReset();
  preferences.save.mockClear();
  pipelineCallbacks.created = undefined;
});

test.each(['ordinary', 'ctrl', 'middle'] as const)('workspace resolves %s internal reference activation once at its boundary', async activation => {
  mount({ branch: 'main', left: document, right: { view: 'pipeline' } });
  const link = screen.getByRole('button', { name: 'Open exact source' });
  if (activation === 'middle') fireEvent(link, new MouseEvent('auxclick', { button: 1, bubbles: true }));
  else fireEvent.click(link, { ctrlKey: activation === 'ctrl' });
  const side = activation === 'ordinary' ? 'left' : 'right';
  expect(router.search[side]).toMatchObject({ view: 'document', document: exactDocument, target: { source_revision: 'source-r1' } });
});

test.each(['Open candidate class', 'Open exact artifact', 'Open exact pipeline'])('Ctrl activation keeps %s on its source side', async name => {
  mount({ branch: 'main', left: document, right: { view: 'pipeline' } });
  fireEvent.click(screen.getByRole('button', { name }), { ctrlKey: true });
  expect(router.search.left).toEqual(document);
  expect(router.search.right?.view).toBe(name === 'Open candidate class' ? 'ontology' : name === 'Open exact artifact' ? 'thread' : 'pipeline');
});

test('result reuse opens an empty pinned pipeline opposite the bar and retains the exact seed and draft through journal creation', async () => {
  mount({ branch: 'main', thread: 'thread', left: document, right: null });
  fireEvent.click(screen.getByRole('button', { name: 'Use recorded result' }));
  const left = screen.getByRole('region', { name: 'left workspace' });
  expect(await within(left).findByText('Pipeline for new, run new')).toBeVisible();
  expect(JSON.parse(within(left).getByLabelText('Selected input reference').textContent!)).toEqual(reference);
  const draft = within(left).getByLabelText('Unsubmitted pipeline input');
  fireEvent.change(draft, { target: { value: 'New correction request' } });
  fireEvent.click(within(left).getByRole('button', { name: 'Capture journal creation' }));
  act(() => pipelineCallbacks.created?.('new-journal'));
  expect(await within(left).findByText('Pipeline for new-journal, run new')).toBeVisible();
  expect(within(left).getByLabelText('Unsubmitted pipeline input')).toBe(draft);
  expect(draft).toHaveValue('New correction request');
  expect(router.search.left).toMatchObject({ pinned: true, artifact: reference, target: { thread_id: 'new-journal' } });
});

test('late journal creation cannot replace a workspace after the user chooses another view', async () => {
  mount({ branch: 'main', thread: 'thread', left: document, right: null });
  fireEvent.click(screen.getByRole('button', { name: 'Use recorded result' }));
  const left = screen.getByRole('region', { name: 'left workspace' });
  fireEvent.click(await within(left).findByRole('button', { name: 'Capture journal creation' }));
  fireEvent.click(within(left).getByRole('tab', { name: 'Ontology' }));
  const selected = router.search;
  act(() => pipelineCallbacks.created?.('late-journal'));
  expect(router.search).toBe(selected);
  expect(router.search.thread).toBe('thread');
  expect(router.search.left?.view).toBe('ontology');
});

test.each([true, false])('a restored exact input seed remains an empty pipeline instead of adopting the active producer thread (target: %s)', async hasTarget => {
  mount({ branch: 'main', thread: 'thread', left: { view: 'pipeline', artifact: reference, pinned: true,
    ...(hasTarget ? { target: { view: 'pipeline', result_reference: reference } } : {}) }, right: null });
  const left = screen.getByRole('region', { name: 'left workspace' });
  expect(await within(left).findByText('Pipeline for new, run new')).toBeVisible();
  expect(JSON.parse(within(left).getByLabelText('Selected input reference').textContent!)).toEqual(reference);
});

test('journal creation retains its pinned seed while preserving unrelated navigation in the other pane', async () => {
  mount({ branch: 'main', thread: 'thread', left: document, right: { view: 'document' } });
  fireEvent.click(screen.getByRole('button', { name: 'Use recorded result' }));
  const left = screen.getByRole('region', { name: 'left workspace' });
  fireEvent.click(await within(left).findByRole('button', { name: 'Capture journal creation' }));
  const right = screen.getByRole('region', { name: 'right workspace' });
  fireEvent.click(within(right).getByRole('tab', { name: 'Ontology' }));
  const other = router.search.right;
  act(() => pipelineCallbacks.created?.('new-journal'));
  expect(await within(left).findByText('Pipeline for new-journal, run new')).toBeVisible();
  expect(router.search.right).toEqual(other);
  expect(router.search.left?.artifact).toEqual(reference);
});

test('a journal receipt from another branch cannot replace the current workspace', async () => {
  mount({ branch: 'main', thread: 'thread', left: document, right: null });
  fireEvent.click(screen.getByRole('button', { name: 'Use recorded result' }));
  const left = screen.getByRole('region', { name: 'left workspace' });
  fireEvent.click(await within(left).findByRole('button', { name: 'Capture journal creation' }));
  const oldCallback = pipelineCallbacks.created;
  act(() => router.navigate({ search: { ...router.search, branch: 'another' } }));
  const selected = router.search;
  act(() => oldCallback?.('old-branch-journal'));
  expect(router.search).toBe(selected);
});

test("real workspace hides visited tabs and adding a second pane preserves the same unsubmitted form", async () => {
  mount({ branch: "main", left: document, right: null });
  const left = screen.getByRole("region", { name: "left workspace" });
  expect(await within(left).findByText("Document doc at source-r1")).toBeVisible();
  fireEvent.click(within(left).getByRole("tab", { name: "Pipeline" }));
  const input = await within(left).findByLabelText("Unsubmitted pipeline input");
  fireEvent.change(input, { target: { value: "Unsaved source-bound request" } });
  fireEvent.click(within(left).getByRole("tab", { name: "Document" }));
  expect(input).not.toBeVisible();
  expect(input).toHaveValue("Unsaved source-bound request");
  fireEvent.click(within(left).getByRole("tab", { name: "Pipeline" }));
  expect(within(left).getByLabelText("Unsubmitted pipeline input")).toBe(input);
  expect(input).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Two sides" }));
  expect(screen.getByRole("region", { name: "right workspace" })).toBeVisible();
  expect(screen.getByRole("separator", { name: "Workspace divider" })).toBeInTheDocument();
  expect(within(left).getByLabelText("Unsubmitted pipeline input")).toBe(input);
  expect(input).toHaveValue("Unsaved source-bound request");
});

test("ThreadBar's exact candidate pin opens the opposite pane without changing the right-hand draft", async () => {
  const right = { view: "pipeline" as const, target: {
    view: "pipeline" as const, recipe_id: "pilot", thread_id: "thread", run_id: "historic-run",
  } };
  mount({ branch: "main", left: document, right });
  const rightPane = screen.getByRole("region", { name: "right workspace" });
  const input = await within(rightPane).findByLabelText("Unsubmitted pipeline input");
  fireEvent.change(input, { target: { value: "Keep this draft" } });
  fireEvent.click(screen.getByRole("button", { name: "Open candidate class" }));
  const left = screen.getByRole("region", { name: "left workspace" });
  expect(JSON.parse((await within(left).findByLabelText("Opened ontology authority")).textContent!)).toEqual({
    projectId: "project", closure: candidate.release_sha256, term: candidate.term_iri, reference: candidate.result_reference,
  });
  expect(router.search.left).toEqual({ view: "ontology", target: candidate });
  expect(router.search.right).toEqual(right);
  expect(within(rightPane).getByLabelText("Unsubmitted pipeline input")).toBe(input);
  expect(input).toHaveValue("Keep this draft");
});

test("pinning an open form retains its unsaved work through the next thread", async () => {
  mount({ branch: "main", thread: "thread", left: { view: "pipeline" }, right: null });
  const left = screen.getByRole("region", { name: "left workspace" });
  const input = await within(left).findByLabelText("Unsubmitted pipeline input");
  fireEvent.change(input, { target: { value: "Keep this source-bound draft" } });
  fireEvent.click(within(left).getByRole("button", { name: "left pin" }));
  expect(within(left).getByLabelText("Unsubmitted pipeline input")).toBe(input);
  expect(input).toHaveValue("Keep this source-bound draft");
  fireEvent.click(screen.getByRole("button", { name: "Select next thread" }));
  expect(within(left).getByLabelText("Unsubmitted pipeline input")).toBe(input);
  expect(input).toHaveValue("Keep this source-bound draft");
  expect(within(left).getByText("Pipeline for thread, run new")).toBeVisible();
  expect(router.search.left?.pinned).toBe(true);
});

test("a thread change resets followed view state while preserving the pinned historical form", async () => {
  mount({ branch: "main", thread: "thread", left: { view: "pipeline" }, right: {
    view: "pipeline", pinned: true, target: { view: "pipeline", thread_id: "thread", recipe_id: "pilot", run_id: "historic-run" },
  } });
  const left = screen.getByRole("region", { name: "left workspace" });
  const right = screen.getByRole("region", { name: "right workspace" });
  const followed = await within(left).findByLabelText("Unsubmitted pipeline input");
  const pinned = await within(right).findByLabelText("Unsubmitted pipeline input");
  fireEvent.change(followed, { target: { value: "Old thread request" } });
  fireEvent.change(pinned, { target: { value: "Historical request" } });
  fireEvent.click(within(left).getByRole("tab", { name: "Document" }));
  expect(followed).not.toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Select next thread" }));
  fireEvent.click(within(left).getByRole("tab", { name: "Pipeline" }));
  const next = await within(left).findByLabelText("Unsubmitted pipeline input");
  expect(next).not.toBe(followed);
  expect(next).toHaveValue("");
  expect(within(left).getByText("Pipeline for next-thread, run new")).toBeVisible();
  expect(within(right).getByLabelText("Unsubmitted pipeline input")).toBe(pinned);
  expect(pinned).toHaveValue("Historical request");
  expect(within(right).getByText("Pipeline for thread, run historic-run")).toBeVisible();
  expect(router.search.right?.pinned).toBe(true);
});
