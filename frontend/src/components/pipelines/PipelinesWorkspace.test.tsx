import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import yaml from "js-yaml";
import PipelinesWorkspace from "./PipelinesWorkspace";
import { RecipeSet, RecipeStageType } from "../../threads/recipes";
import { Thread } from "../../threads/types";

let mockOwner = "owner";
let mockBranch = "main";
const mockFetch = jest.fn();
jest.mock("react-router-dom", () => {
  Object.assign(globalThis, { TextEncoder: require("util").TextEncoder });
  return jest.requireActual("react-router");
});
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ userId: mockOwner, fetchJSON: mockFetch }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({ useOntologyBranch: () => ({ activeBranch: mockBranch }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../source/SourceSuggestions", () => ({ __esModule: true, default: ({ children }: any) =>
  children({ comboboxProps: {}, handleKeyDown: () => {} }) }));
jest.mock("@xyflow/react", () => ({
  Background: () => null, Position: { Right: "right", Left: "left" }, MarkerType: { ArrowClosed: "arrow" },
  ReactFlow: ({ nodes, edges, onNodeClick, onNodesChange }: any) => <nav aria-label="flow">
    {nodes.map((node: any) => <button key={node.id} type="button" aria-pressed={node.selected}
      onClick={() => onNodeClick(null, node)} onKeyDown={event => {
        if (event.key === "Enter") onNodesChange([{ type: "select", id: node.id, selected: true }]);
      }}>{node.id}</button>)}
    <output>{edges.map((edge: any) => `${edge.source}->${edge.target}`).join(",")}</output>
  </nav>,
}));

const recipe: RecipeSet = { schema_version: 2, id: "opa", stages: [
  { id: "plan", parser: "plan", validator: "plan", messages: [{ role: "user", template: "Plan {intent}" }] },
  { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" },
    messages: [{ role: "user", template: "Model {input.plan}" }] },
] };
const annotation: RecipeSet = { schema_version: 2, id: "ner", stages: [
  { id: "annotate", parser: "annotation", validator: "annotation", messages: [{ role: "user", template: "Annotate {intent}" }] },
] };
const types: RecipeStageType[] = [
  { type: "plan", output: "plan", tools: [], inputs: [] },
  { type: "model", output: "model", tools: [], inputs: [{ name: "plan", accepts: "plan", required: true }] },
];
const personalSource = { scope: "personal", owner_id: "owner", repository: "prompts", path: "personal/owner/saved.yaml", commit_sha: "a".repeat(40) };
const run = (id: string, owner = "owner", branch = "main"): Thread => ({
  _id: id, owner_id: owner, project_id: "project", branch, task: "datamodel", lane: "interactive", revision: 3,
  status: "needs_review", documents: [{ corpus_id: "collection", project_id: "project", document_id: "collection/record",
    revision: "b".repeat(64), text_sha256: "e".repeat(64) }],
  current_attempt_id: `attempt-${id}`, current_draft: null, created_at: "2026-09-01T12:00:00Z",
  updated_at: "2026-09-02T12:00:00Z", intent_preview: `Intent ${id}`,
});

function setup(onOpenThread = jest.fn()) {
  function Location() { return <output data-testid="url">{useLocation().search}</output>; }
  return { onOpenThread, ...render(<MemoryRouter initialEntries={["/app?view=pipelines"]}>
    <PipelinesWorkspace onOpenThread={onOpenThread} /><Location />
  </MemoryRouter>) };
}

beforeEach(() => {
  mockOwner = "owner"; mockBranch = "main"; mockFetch.mockReset();
  mockFetch.mockImplementation((input: string, init?: RequestInit) => {
    const url = new URL(input, "http://localhost");
    const path = url.pathname;
    if (path === "/api/threads") return Promise.resolve([]);
    if (path.endsWith("/stage-types")) return Promise.resolve({ items: types });
    if (path.endsWith("/starters")) return Promise.resolve({ items: [{ id: "modern", display_name: "Modern OPA",
      description: "Installed composition", modified_status: "verified", prompt_set: { ...recipe, id: "modern" }, components: [] }] });
    if (path.endsWith("/default")) return Promise.resolve({ can_write: true,
      prompt_set: url.searchParams.get("task") === "annotation" ? annotation : recipe });
    if (path.endsWith("/preview")) return Promise.resolve({ prompt_sha256: "c".repeat(64),
      prompt_set: yaml.load(JSON.parse(String(init?.body)).content) });
    if (init?.method === "PUT") return Promise.resolve({ source: personalSource, blob_sha: "d".repeat(40) });
    if (path === "/api/prompt-sets/personal") return Promise.resolve({ items: [{ set_id: "saved", source: personalSource }], next_cursor: null });
    if (path === "/api/prompt-sets/personal/owner/saved") return Promise.resolve({ source: personalSource,
      prompt_set: { ...recipe, id: "saved" }, blob_sha: "d".repeat(40) });
    return Promise.reject(new Error(`Unexpected API ${path}`));
  });
});

test("direct workspace shows executable relationships without fetching records and keeps keyboard selection synchronized with prompt edits", async () => {
  setup();
  expect(await screen.findByDisplayValue("Plan {intent}")).toBeDisabled();
  expect(screen.getByText("plan->model")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.recipeTitle" })).toBeNull();
  fireEvent.keyDown(screen.getByRole("button", { name: "model" }), { key: "Enter" });
  expect(screen.getByDisplayValue("Model {input.plan}")).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  fireEvent.keyDown(screen.getByRole("button", { name: "model" }), { key: "Enter" });
  fireEvent.change(screen.getByDisplayValue("Model {input.plan}"), { target: { value: "Edited model {input.plan}" } });
  expect(screen.getByRole("button", { name: "model" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.queryByDisplayValue("Plan {intent}")).toBeNull();
  expect(screen.getByRole("button", { name: "threads.recipeSave" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeValidate" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "threads.recipeSave" })).toBeEnabled());
  const preview = mockFetch.mock.calls.find(([input]) => new URL(input).pathname.endsWith("/preview"));
  const edited = yaml.load(JSON.parse(preview?.[1].body).content) as RecipeSet;
  expect(edited.stages[0].messages[0].template).toBe("Plan {intent}");
  expect(edited.stages[1].messages[0].template).toBe("Edited model {input.plan}");
  expect(edited.stages[1].inputs).toEqual({ plan: "plan" });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeSave" }));
  await screen.findByText("threads.recipeSelected");
  const save = mockFetch.mock.calls.find(([, init]) => init?.method === "PUT");
  expect(JSON.parse(save?.[1].body).content).toBe(JSON.parse(preview?.[1].body).content);
  expect(JSON.parse(save?.[1].body).expected_blob_sha).toBeNull();
  expect(mockFetch.mock.calls.map(([input]) => new URL(input).pathname).every(path =>
    path.startsWith("/api/prompt-sets/") || path === "/api/threads")).toBe(true);
});

test("installed starters and saved personal recipes use the existing revision editor, and NER retains its fixed stage", async () => {
  setup();
  const saved = await screen.findByRole("combobox", { name: "threads.recipeSavedBrowse" });
  fireEvent.change(saved, { target: { value: "saved" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeLoad" }));
  await screen.findByDisplayValue("saved");
  expect(screen.getByText(/personal\/owner\/saved.yaml/)).toBeTruthy();
  fireEvent.change(screen.getByRole("combobox", { name: "threads.recipeStarterBrowse" }), { target: { value: "modern" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeUseStarter" }));
  expect(screen.getByDisplayValue("modern_custom")).toBeTruthy();
  expect(screen.getByText("plan->model")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("pipelines.task"), { target: { value: "annotation" } });
  expect(screen.getByTestId("url").textContent).toContain("pipeline_task=annotation");
  const installedAnnotation = await screen.findByDisplayValue("Annotate {intent}");
  expect(installedAnnotation).toBeDisabled();
  expect(installedAnnotation).toBeVisible();
  fireEvent.keyDown(screen.getByRole("button", { name: "annotate" }), { key: "Enter" });
  expect(installedAnnotation).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeCustomize" }));
  expect(screen.getByDisplayValue("Annotate {intent}")).toBeEnabled();
  expect(screen.getByDisplayValue("Annotate {intent}")).toBeVisible();
  expect(screen.queryByLabelText("threads.recipeStageId")).toBeNull();
  expect(screen.queryByLabelText("threads.recipeAddPalette")).toBeNull();
});

test("history keeps private branch ownership, searches the server and opens the exact originating thread", async () => {
  const original = mockFetch.getMockImplementation()!;
  mockFetch.mockImplementation((input: string, init?: RequestInit) => {
    const url = new URL(input);
    if (url.pathname === "/api/threads") return Promise.resolve(url.searchParams.has("q") ? [run("older")] :
      [run("older"), run("foreign", "someone-else"), run("other-branch", "owner", "other")]);
    return original(input, init);
  });
  const { onOpenThread } = setup();
  const older = await screen.findByRole("button", { name: /Intent older/ });
  expect(screen.queryByText("Intent foreign")).toBeNull();
  expect(screen.queryByText("Intent other-branch")).toBeNull();
  fireEvent.click(older);
  expect(onOpenThread).toHaveBeenCalledWith("older");
  fireEvent.change(screen.getByLabelText("threads.find"), { target: { value: "old question" } });
  await waitFor(() => expect(mockFetch.mock.calls.some(([input]) => {
    const url = new URL(input);
    return url.pathname === "/api/threads" && url.searchParams.get("q") === "old question" &&
      url.searchParams.get("branch") === "main" && url.searchParams.get("task") === "datamodel";
  })).toBe(true));
});

test("an owner change removes old history immediately and ignores the old owner's pending response", async () => {
  const original = mockFetch.getMockImplementation()!;
  let finishOld!: (rows: Thread[]) => void;
  mockFetch.mockImplementation((input: string, init?: RequestInit) => new URL(input).pathname === "/api/threads" ?
    mockOwner === "owner" ? new Promise(resolve => { finishOld = resolve; }) : Promise.resolve([run("new", "next-owner")]) :
    original(input, init));
  const view = setup();
  await screen.findByDisplayValue("Plan {intent}");
  mockOwner = "next-owner";
  view.rerender(<MemoryRouter><PipelinesWorkspace onOpenThread={view.onOpenThread} /></MemoryRouter>);
  await screen.findByText("Intent new");
  await act(async () => { finishOld([run("private")]); });
  expect(screen.queryByText("Intent private")).toBeNull();
  expect(screen.getByText("Intent new")).toBeTruthy();
});
