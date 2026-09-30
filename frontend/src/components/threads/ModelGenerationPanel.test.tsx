import { attemptItem, cqDecisionItem, cqQuestion, cqRequest, draftItem, fixtureDocument, threadFixture, userMessageItem } from "../../threads/testFixtures";
import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import ModelGenerationPanel from "./ModelGenerationPanel";
import { RecipeSet } from "../../threads/recipes";
import { ApiClient } from "../../api/client";
import { SavedArtifactCandidate, ThreadItem } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));
jest.mock("../../hooks/useModelCatalog", () => {
  const reload = jest.fn(async () => {});
  return { useModelCatalog: () => ({ models: [{ provider: "test", provider_model_id: "test", display_name: "Test" }],
    selectedModel: "test:test", selectedEntry: { provider: "test", provider_model_id: "test", connection_id: "installation" },
    setSelectedModel: jest.fn(), loading: false, error: null, unavailableProviders: [], reload }) };
});

const thread = threadFixture({
  _id: "thread-1", task: "datamodel", status: "needs_review", branch: "main", revision: 5,
  current_draft: { item_id: "draft-1", revision: 1 },
  documents: [{ ...fixtureDocument, document_id: "RG-1" }, { ...fixtureDocument, document_id: "RG-2" }],
});
const items: ThreadItem[] = [
  userMessageItem({ item_id: "request", sequence: 1, type: "user_message", created_at: "", body: { text: "Original" } }),
  draftItem({ item_id: "draft-1", sequence: 2, type: "draft", created_at: "", body: {} }),
  userMessageItem({ item_id: "correction", sequence: 3, type: "user_message", created_at: "", body: { text: "Correct the source reading" } }),
];
const activeRecipe: RecipeSet = { schema_version: 2, id: "default", stages: [] };
const preparedHash = "h".repeat(64);
const previewResult = { task: "datamodel", prepared_input_sha256: preparedHash,
  prompt: { source: { commit_sha: "c".repeat(40) }, sha256: "p".repeat(64), set_id: "default" },
  selection: {}, sources: [], examples: [], example_selection_reason: "none",
  context: { identity_sha256: null, knowledge_mode: "full", interpretation_allowed: false }, stages: [] };
const previewApi = { post: jest.fn(async () => previewResult) } as unknown as ApiClient;
beforeEach(() => { (previewApi.post as jest.Mock).mockResolvedValue(previewResult); });
const previewThenRun = async (button: string) => {
  fireEvent.click(screen.getByRole("button", { name: "threads.previewWorkflow" }));
  await waitFor(() => expect((screen.getByRole("button", { name: button }) as HTMLButtonElement).disabled).toBe(false));
  fireEvent.click(screen.getByRole("button", { name: button }));
};

test("revision previews the saved correction and selected linked source records", async () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={previewApi} thread={thread} items={items} ready reasons={[]}
    workflow={{ recipe: null, pending: false, activeRecipe }}
    busy={false} onRun={onRun} />);
  expect(screen.getByText(/Correct the source reading/)).toBeTruthy();
  fireEvent.click(screen.getByLabelText("RG-2"));
  await previewThenRun("threads.runRevisedWorkflow");
  expect(onRun).toHaveBeenCalledWith({ expected_revision: 5,
    selection: { provider: "test", model: "test", connection_id: "installation" },
    document_ids: ["RG-1"], intent_item_id: "correction", prior_draft_item_id: "draft-1",
    expected_prepared_sha256: preparedHash });
});

test("both linked records are selected for the first proposal", async () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={previewApi} thread={{ ...thread, status: "needs_input", current_draft: null }}
    items={items.slice(0, 1)} ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false, activeRecipe }} onRun={onRun} />);
  await previewThenRun("threads.runWorkflow");
  expect(onRun).toHaveBeenCalledWith({ expected_revision: 5,
    selection: { provider: "test", model: "test", connection_id: "installation" },
    document_ids: ["RG-1", "RG-2"], intent_item_id: "request", expected_prepared_sha256: preparedHash });
});

test("a previous draft requires a newly saved correction before another provider call", () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={{} as ApiClient} thread={thread} items={items.slice(0, 2)} ready reasons={[]}
    busy={false} workflow={{ recipe: null, pending: false, activeRecipe }} onRun={onRun} />);
  expect(screen.getByText("threads.saveCorrectionFirst")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.runRevisedWorkflow" }) as HTMLButtonElement).disabled).toBe(true);
});

test("a failed attempt without a current draft does not reuse an older draft as its prior", async () => {
  const onRun = jest.fn(async () => {});
  const failedItems: ThreadItem[] = [...items, attemptItem({ item_id: "attempt-2", sequence: 4, type: "attempt", created_at: "", body: {} }),
    userMessageItem({ item_id: "new-message", sequence: 5, type: "user_message", created_at: "", body: { text: "Try the revised reading" } })];
  render(<ModelGenerationPanel api={previewApi} thread={{ ...thread, current_draft: null, status: "failed" }}
    items={failedItems} ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false, activeRecipe }} onRun={onRun} />);
  await previewThenRun("threads.runWorkflow");
  expect(onRun).toHaveBeenCalledWith({ expected_revision: 5,
    selection: { provider: "test", model: "test", connection_id: "installation" },
    document_ids: ["RG-1", "RG-2"], intent_item_id: "new-message", expected_prepared_sha256: preparedHash });
});

test("the persistent saved recipe passes its exact revision to a new model attempt", async () => {
  const onRun = jest.fn(async () => {});
  const choice = { owner_id: "owner", set_id: "my_recipe", commit_sha: "c".repeat(40) };
  render(<ModelGenerationPanel api={previewApi} ownerId="owner" thread={{ ...thread, status: "needs_input", current_draft: null }}
    items={items.slice(0, 1)} ready reasons={[]} busy={false} workflow={{ recipe: choice, pending: false, activeRecipe }} onRun={onRun} />);
  await previewThenRun("threads.runWorkflow");
  expect(onRun).toHaveBeenCalledWith({ expected_revision: 5,
    selection: { provider: "test", model: "test", connection_id: "installation" }, document_ids: ["RG-1", "RG-2"],
    intent_item_id: "request", personal_prompt: choice, expected_prepared_sha256: preparedHash });
  expect((previewApi.post as jest.Mock).mock.calls.at(-1)[1].personal_prompt).toEqual(choice);
});

test("a saved decision affects a new attempt only after explicit selection", async () => {
  const onRun = jest.fn(async () => {});
  const decision: ThreadItem = cqDecisionItem({ item_id: "decision-1", sequence: 3, type: "cq_decision",
    created_at: "2026-09-28T10:00:00Z", body: { request: cqRequest({ reason: "Consolidated sources" }),
      result: { questions: [cqQuestion({ id: "q1", question: "Who petitioned?" })], unresolved: [] } } });
  render(<ModelGenerationPanel api={previewApi} thread={thread} items={[items[0], items[1], decision]}
    ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false, activeRecipe }} onRun={onRun} />);
  expect(screen.getByText("threads.saveCorrectionFirst")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.runRevisedWorkflow" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("threads.cqRunSelection"), { target: { value: "decision-1" } });
  expect(screen.queryByText("threads.saveCorrectionFirst")).toBeNull();
  await previewThenRun("threads.runRevisedWorkflow");
  expect((previewApi.post as jest.Mock).mock.calls.at(-1)[1].cq_decision_item_id).toBe("decision-1");
  expect((onRun as jest.Mock).mock.calls[0][0].cq_decision_item_id).toBe("decision-1");
});

const savedRecipe: RecipeSet = { schema_version: 2, id: "saved-plan",
  external_inputs: { research: "plan", unused: "cqs" },
  stages: [{ id: "model", parser: "model", validator: "model", inputs: { plan: "external.research" },
    messages: [{ role: "user", template: "{input.plan}" }] }] };
const candidate: SavedArtifactCandidate = { kind: "plan", source_type: "stage_checkpoint", summary: "Saved research plan",
  selector: { thread_id: "source-thread", item_id: "saved-item", stage_id: "research-plan", sha256: "s".repeat(64) } };
function openSavedChoices() {
  fireEvent.click(screen.getByText("threads.savedInputChoose"));
}
function savedApi(post = jest.fn(async () => previewResult)) {
  return { get: jest.fn((path: string) => Promise.resolve(path.includes("/saved-artifacts?") ?
    { items: [candidate], next_after_sequence: null } : path.startsWith("/api/threads?") ? [] :
    { items: [], next_cursor: null })), post } as unknown as ApiClient;
}

test("only used recipe aliases require a saved choice and preview/run send the same exact selector", async () => {
  const onRun = jest.fn(async () => {});
  const api = savedApi();
  render(<ModelGenerationPanel api={api} thread={thread} items={items} ready reasons={[]} busy={false}
    workflow={{ recipe: null, pending: false, activeRecipe: savedRecipe }} onRun={onRun} />);
  expect(screen.getAllByText("threads.savedInputRequired")).toHaveLength(1);
  expect(screen.getAllByText("threads.savedInputChoose")).toHaveLength(1);
  expect((screen.getByRole("button", { name: "threads.previewWorkflow" }) as HTMLButtonElement).disabled).toBe(true);
  openSavedChoices();
  fireEvent.click(await screen.findByRole("button", { name: /research-plan/ }));
  await previewThenRun("threads.runRevisedWorkflow");
  expect((api.post as jest.Mock).mock.calls[0][1].artifact_inputs).toEqual({ research: candidate.selector });
  expect((onRun as jest.Mock).mock.calls[0][0].artifact_inputs).toEqual({ research: candidate.selector });
  expect((api.get as jest.Mock).mock.calls.some(([path]) =>
    path === "/api/threads/thread-1/saved-artifacts?kind=plan&after_sequence=0&limit=50")).toBe(true);
});

test("clearing a chosen input rejects a late preview and recipe/scope changes require another choice", async () => {
  let resolvePreview!: (result: typeof previewResult) => void;
  const pendingPreview = new Promise<typeof previewResult>(resolve => { resolvePreview = resolve; });
  const post = jest.fn(() => pendingPreview);
  const api = savedApi(post);
  const onRun = jest.fn(async () => {});
  const props = { api, thread, items, ready: true, reasons: [], busy: false, onRun,
    workflow: { recipe: null, pending: false, activeRecipe: savedRecipe } };
  const view = render(<ModelGenerationPanel {...props} />);
  openSavedChoices();
  fireEvent.click(await screen.findByRole("button", { name: /research-plan/ }));
  fireEvent.click(screen.getByRole("button", { name: "threads.previewWorkflow" }));
  await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
  fireEvent.click(screen.getByRole("button", { name: "threads.savedInputClear" }));
  await act(async () => resolvePreview(previewResult));
  expect(screen.queryByText("threads.workflowPreviewTitle")).toBeNull();
  expect((screen.getByRole("button", { name: "threads.runRevisedWorkflow" }) as HTMLButtonElement).disabled).toBe(true);
  openSavedChoices();
  fireEvent.click(await screen.findByRole("button", { name: /research-plan/ }));
  view.rerender(<ModelGenerationPanel {...props} ownerId="other-owner" />);
  expect(await screen.findByText("threads.savedInputRequired")).toBeTruthy();
  openSavedChoices();
  fireEvent.click(await screen.findByRole("button", { name: /research-plan/ }));
  view.rerender(<ModelGenerationPanel {...props} ownerId="other-owner"
    workflow={{ ...props.workflow, activeRecipe: { ...savedRecipe, id: "other-recipe" } }} />);
  expect(await screen.findByText("threads.savedInputRequired")).toBeTruthy();
  expect(onRun).not.toHaveBeenCalled();
});


test.each([undefined, null])("saved CQ selection omits unknown timestamp %s", created_at => {
  const decision: ThreadItem = cqDecisionItem({ item_id: "undated-decision", sequence: 3, type: "cq_decision", created_at,
    body: { request: cqRequest({ reason: "Historical question" }),
      result: { questions: [cqQuestion({ id: "q1", question: "Who petitioned?" })], unresolved: [] } } });
  render(<ModelGenerationPanel api={previewApi} thread={thread} items={[...items, decision]}
    ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false, activeRecipe }}
    onRun={jest.fn(async () => {})} />);
  expect(screen.getByRole("option", { name: "threads.cqRunOptionUndated" })).toBeInTheDocument();
  expect(screen.queryByRole("option", { name: "threads.cqRunOption" })).not.toBeInTheDocument();
});
