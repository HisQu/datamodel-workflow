import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import PipelinesWorkspace, { type Props } from "./PipelinesWorkspace";
import { graph, node, prepared, result, source, thread } from "../../pipeline/fixtures.testSupport";
import type { Schema } from "../../pipeline/types";

const mockGET = jest.fn();
const mockPOST = jest.fn();
const mockPUT = jest.fn();
let mockOwner = "demo-owner";
let mockBranch = "main";
const mockBackend = { GET: mockGET, POST: mockPOST, PUT: mockPUT };
jest.mock("../../api/useBackendClient", () => ({ __esModule: true, default: () => mockBackend,
  requireData: (value: { data: unknown }) => value.data }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ userId: mockOwner }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({ useOntologyBranch: () => ({ activeBranch: mockBranch }) }));
jest.mock("../ontology/TtlMonacoEditor", () => ({ __esModule: true, default: ({ rawTtl }: { rawTtl: string }) => <pre>{rawTtl}</pre> }));
jest.mock("@xyflow/react", () => ({
  Background: () => null, Controls: () => null, Handle: () => null, Position: { Left: "left", Right: "right" },
  ReactFlow: ({ nodes, edges, onNodeClick, onNodesChange, nodesDraggable }: any) => <nav aria-label="Graph">
    {nodes.map((value: any) => <button key={value.id} aria-pressed={value.selected}
      onClick={() => onNodeClick(null, value)} onKeyDown={event => {
        if (event.key === "Enter") onNodesChange([{ type: "select", id: value.id, selected: true }]);
      }}>{value.id}: {value.data.status}</button>)}
    <output>{edges.map((value: any) => `${value.source}->${value.target}`).join(",")}</output>
    <span>{nodesDraggable ? "Editable graph" : "Frozen graph"}</span>
  </nav>,
}));

const personalSource: Schema["PromptSource"] = { ...source, scope: "personal", owner_id: "demo-owner", path: "personal/demo-owner/personal_check.yaml", commit_sha: "1".repeat(40) };
const response = <T,>(data: T) => Promise.resolve({ data });
let storedRecipe = graph.recipe;

beforeAll(() => {
  Object.assign(globalThis, { structuredClone: (value: unknown) => JSON.parse(JSON.stringify(value)) });
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: require("crypto").randomUUID } });
});

beforeEach(() => {
  mockOwner = "demo-owner"; mockBranch = "main"; storedRecipe = graph.recipe;
  mockGET.mockReset(); mockPOST.mockReset(); mockPUT.mockReset();
  mockGET.mockImplementation((path: string) => {
    if (path === "/api/pipelines/starters") return response({ items: [{ id: "check", recipe_id: "check", source, display_name: "Fictional review", prompt_set: graph.recipe }], omitted: [] });
    if (path === "/api/recipes/{recipe_id}/graph") return response({ ...graph, recipe: storedRecipe, semantic_sha256: storedRecipe.source.scope === "personal" ? "2".repeat(64) : graph.semantic_sha256 });
    if (path === "/api/recipes/{recipe_id}/layout") return response({ revision: 0, layout: { positions: {} } });
    if (path === "/api/steps") return response([{ kind: "review", mode: "human", inputs: { target: { types: ["model"], required: true } }, needs: [], output: "decision" }]);
    if (path === "/api/models/catalog") return response({ models: [] });
    if (path === "/api/threads/capabilities") return response({ max_batch_documents: 20 });
    if (path === "/api/runs/{thread_id}") return response(thread);
    if (path === "/api/runs/{thread_id}/nodes") return response({ run_id: "demo-attempt", input_sha256: "e".repeat(64), recipe_sha256: "d".repeat(64),
      status: "paused", reason: null, pending_step_id: "review", selection: null, nodes: [node], inputs: [], edges: [] });
    if (path === "/api/runs/{thread_id}/recording") return response({ prepared, checkpoints: [] });
    throw new Error(`Unexpected GET ${path}`);
  });
  mockPOST.mockImplementation((path: string, options: any) => {
    if (path === "/api/recipes/{recipe_id}/validate") return response({ ...graph,
      recipe: { ...JSON.parse(options.body.content), source }, semantic_sha256: "2".repeat(64) });
    if (path === "/api/threads") return response({ _id: "demo-thread" });
    if (path === "/api/runs/preview") return response({ ...prepared, recipe: options.body.recipe });
    if (path === "/api/runs") return response({ ...thread, status: "queued", prepared: { type: "prepared", run_id: "demo-attempt", payload_sha256: "a".repeat(64), input_sha256: prepared.input_sha256, closure_sha256: "f".repeat(64) } });
    throw new Error(`Unexpected POST ${path}`);
  });
  mockPUT.mockImplementation((path: string, options: any) => {
    if (path === "/api/pipelines/personal/{set_id}") {
      storedRecipe = { ...JSON.parse(options.body.content), source: personalSource };
      return response({ saved: true, set_id: "personal_check", source: personalSource, blob_sha: "3".repeat(40) });
    }
    throw new Error(`Unexpected PUT ${path}`);
  });
});

function setup(props: Partial<Props> = {}) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const onOpenThread = jest.fn();
  const view = render(<QueryClientProvider client={queries}><PipelinesWorkspace onOpenThread={onOpenThread} {...props} /></QueryClientProvider>);
  return { ...view, queries, onOpenThread };
}

test("configured schema3 graph uses one surface and keyboard-selected prompts", async () => {
  setup();
  expect(await screen.findByText("external.prior->review,context.sources->review")).toBeVisible();
  expect(screen.queryByLabelText("pipelines.task")).toBeNull();
  fireEvent.keyDown(screen.getByRole("button", { name: "review: authored" }), { key: "Enter" });
  expect(screen.getByLabelText("Initial prompts template 1")).toHaveValue("Review {input.target}");
  expect(screen.getByLabelText("Bind target")).toHaveValue("external.prior");
  expect(mockGET.mock.calls.map(([path]) => path).some(path => path.includes("stage-types") || path.includes("regest"))).toBe(false);
});

test("edited templates and shared blocks validate as schema3 and save at a returned immutable revision", async () => {
  setup();
  fireEvent.click(await screen.findByRole("button", { name: "review: authored" }));
  fireEvent.change(screen.getByLabelText("Initial prompts template 1"), { target: { value: "Changed {block.guide}" } });
  fireEvent.change(screen.getByLabelText("{block.guide}"), { target: { value: "Fictional checking rule" } });
  fireEvent.change(screen.getByLabelText("Personal recipe ID"), { target: { value: "personal_check" } });
  expect(screen.getByRole("button", { name: "Save personal copy" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Validate" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save personal copy" })).toBeEnabled());
  const validation = mockPOST.mock.calls.find(([path]) => path.includes("validate"));
  expect(JSON.parse(validation![1].body.content)).toMatchObject({ schema_version: 3, blocks: { guide: "Fictional checking rule" }, steps: [{ messages: [{ template: "Changed {block.guide}" }] }] });
  expect(JSON.parse(validation![1].body.content)).not.toHaveProperty("stages");
  fireEvent.click(screen.getByRole("button", { name: "Save personal copy" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save recipe" })).toBeVisible());
  expect(mockPUT.mock.calls[0][1].body.expected_blob_sha).toBeNull();
  expect(await screen.findByText(personalSource.commit_sha)).toBeInTheDocument();
});

test("document props seed a frozen preview and start sends its unchanged command and hash", async () => {
  setup({ documentIds: ["letter-7"] });
  await screen.findByRole("button", { name: "review: authored" });
  expect(screen.getByLabelText("Document IDs")).toHaveValue("letter-7");
  fireEvent.change(screen.getByLabelText("Instruction"), { target: { value: "Check a fictional letter" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview frozen inputs" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Start exact preview" })).toBeEnabled());
  const previewCall = mockPOST.mock.calls.find(([path]) => path === "/api/runs/preview");
  expect(previewCall![1].body).toMatchObject({ document_ids: ["letter-7"], expected_revision: 2, recipe_source: source });
  expect(mockPOST.mock.calls.some(([path]) => path === "/api/runs")).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Start exact preview" }));
  await waitFor(() => expect(mockPOST.mock.calls.some(([path]) => path === "/api/runs")).toBe(true));
  expect(mockPOST.mock.calls.find(([path]) => path === "/api/runs")![1].body).toEqual({ ...previewCall![1].body, expected_prepared_sha256: prepared.input_sha256 });
});

test("an input change back to its original text still rejects a late preview", async () => {
  let resolvePreview!: (value: { data: Schema["RunPreview"] }) => void;
  const previous = mockPOST.getMockImplementation()!;
  mockPOST.mockImplementation((path: string, options: any) => path === "/api/runs/preview" ? new Promise(resolve => { resolvePreview = resolve; }) : previous(path, options));
  setup({ threadId: "demo-thread" });
  await waitFor(() => expect(screen.getByRole("button", { name: "Design" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Design" }));
  await screen.findByRole("button", { name: "review: authored" });
  fireEvent.click(screen.getByRole("button", { name: "Preview frozen inputs" }));
  await waitFor(() => expect(resolvePreview).toBeDefined());
  const input = screen.getByLabelText("Instruction");
  const original = (input as HTMLTextAreaElement).value;
  fireEvent.change(input, { target: { value: "Another fictional instruction" } });
  fireEvent.change(input, { target: { value: original } });
  await act(async () => { resolvePreview({ data: prepared }); });
  expect(screen.getByRole("button", { name: "Start exact preview" })).toBeDisabled();
});

test("requested thread shows frozen backend status and returns to its original discussion", async () => {
  mockGET.mockImplementation((path: string) => {
    if (path === "/api/runs/{thread_id}") return response({ ...thread, status: "paused", prepared: { type: "prepared", run_id: "demo-attempt" } });
    if (path === "/api/runs/{thread_id}/nodes") return response({ run_id: "demo-attempt", input_sha256: "e".repeat(64), recipe_sha256: "d".repeat(64), status: "paused",
      reason: "Awaiting review", pending_step_id: "review", selection: null, nodes: [node], inputs: [], edges: [] });
    if (path === "/api/runs/{thread_id}/recording") return response({ prepared, checkpoints: [] });
    if (path === "/api/pipelines/starters") return response({ items: [] });
    if (path === "/api/steps") return response([]);
    if (path === "/api/models/catalog") return response({ models: [] });
    throw new Error(`Unexpected GET ${path}`);
  });
  const view = setup({ threadId: "demo-thread" });
  expect(await screen.findByRole("button", { name: "review: needs_input" })).toBeVisible();
  expect(screen.getByText("Frozen graph")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Open thread" }));
  expect(view.onOpenThread).toHaveBeenCalledWith("demo-thread");
});

test("an exact intermediate seed remains the explicit binding and recorded context", async () => {
  const onOpenResult = jest.fn();
  setup({ resultSeed: result, onOpenResult, documentIds: ["current-letter"] });
  await screen.findByRole("button", { name: "review: authored" });
  expect(screen.getByLabelText("Document IDs")).toBeDisabled();
  expect(screen.getByRole("button", { name: "Preview frozen inputs" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Saved-result input"), { target: { value: "external.prior" } });
  fireEvent.click(screen.getByRole("button", { name: "Open exact result" }));
  expect(onOpenResult).toHaveBeenCalledWith(result);
  fireEvent.click(screen.getByRole("button", { name: "Preview frozen inputs" }));
  await waitFor(() => expect(mockPOST.mock.calls.some(([path]) => path === "/api/runs/preview")).toBe(true));
  const command = mockPOST.mock.calls.find(([path]) => path === "/api/runs/preview")![1].body;
  expect(command.input_references["external.prior"]).toEqual(result);
  expect(command.context_reference).toEqual(result);
  expect(command.document_ids).toEqual([]);
  expect(command).not.toHaveProperty("context_choice");
});

test("ordinary batch preview and start use the same selected recipe and automatic acceptance", async () => {
  const original = mockPOST.getMockImplementation()!;
  mockPOST.mockImplementation((path: string, options: any) => {
    if (path === "/api/batches/preview") return response({ prepared_input_sha256: "8".repeat(64),
      items: options.body.document_ids.map((id: string) => ({ document_id: id, preview: { prompt: { source, set_id: "check" } } })) });
    if (path === "/api/batches") return response({ batch_id: options.body.batch_id, finished: 2, total: 2, items: [] });
    return original(path, options);
  });
  const originalGet = mockGET.getMockImplementation()!;
  mockGET.mockImplementation((path: string, options: any) => path === "/api/batches/{batch_id}" ? response({ batch_id: options.params.path.batch_id, finished: 2, total: 2, items: [] }) : originalGet(path, options));
  setup({ documentIds: ["letter-7", "letter-8"] });
  await screen.findByRole("button", { name: "review: authored" });
  fireEvent.change(screen.getByLabelText("Instruction"), { target: { value: "Check fictional letters" } });
  fireEvent.click(screen.getByLabelText("Automatically accept fully valid results"));
  await waitFor(() => expect(screen.getByRole("button", { name: "Preview batch", hidden: true })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Preview batch", hidden: true }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Start exact batch", hidden: true })).toBeEnabled());
  const command = mockPOST.mock.calls.find(([path]) => path === "/api/batches/preview")![1].body;
  expect(command).toMatchObject({ recipe_id: "check", automation: { automatic_acceptance: true }, document_ids: ["letter-7", "letter-8"] });
  expect(command).not.toHaveProperty("task");
  fireEvent.click(screen.getByRole("button", { name: "Start exact batch", hidden: true }));
  await waitFor(() => expect(mockPOST.mock.calls.some(([path]) => path === "/api/batches")).toBe(true));
  expect(mockPOST.mock.calls.find(([path]) => path === "/api/batches")![1].body).toMatchObject({ ...command, expected_prepared_sha256: "8".repeat(64) });
});

test("a batch resolving the latest recipe instead of the exact selected revision cannot start", async () => {
  const original = mockPOST.getMockImplementation()!;
  mockPOST.mockImplementation((path: string, options: any) => {
    if (path === "/api/batches/preview") return response({ prepared_input_sha256: "8".repeat(64),
      items: options.body.document_ids.map((id: string) => ({ document_id: id,
        preview: { prompt: { source: { ...source, commit_sha: "9".repeat(40) }, set_id: "check" } } })) });
    return original(path, options);
  });
  setup({ documentIds: ["letter-7", "letter-8"] });
  await screen.findByRole("button", { name: "review: authored" });
  fireEvent.change(screen.getByLabelText("Instruction"), { target: { value: "Check fictional letters" } });
  await waitFor(() => expect(screen.getByRole("button", { name: "Preview batch", hidden: true })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "Preview batch", hidden: true }));
  expect(await screen.findByText("The batch resolved a different recipe revision. Reselect the saved recipe before previewing.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Start exact batch", hidden: true })).toBeDisabled();
  expect(mockPOST.mock.calls.some(([path]) => path === "/api/batches")).toBe(false);
});
