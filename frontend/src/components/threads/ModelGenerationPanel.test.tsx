import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import ModelGenerationPanel from "./ModelGenerationPanel";
import { ApiClient } from "../../api/client";
import { Thread, ThreadItem } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../hooks/useModelCatalog", () => {
  const reload = jest.fn(async () => {});
  return { useModelCatalog: () => ({ models: [{ provider: "test", provider_model_id: "test", display_name: "Test" }],
    selectedModel: "test:test", selectedEntry: { provider: "test", provider_model_id: "test", connection_id: "installation" },
    setSelectedModel: jest.fn(), loading: false, error: null, unavailableProviders: [], reload }) };
});

const thread = {
  _id: "thread-1", task: "datamodel", status: "needs_review", branch: "main", revision: 5,
  current_draft: { item_id: "draft-1", revision: 1 },
  documents: [{ document_id: "RG-1" }, { document_id: "RG-2" }],
} as Thread;
const items: ThreadItem[] = [
  { item_id: "request", sequence: 1, type: "user_message", created_at: "", body: { text: "Original" } },
  { item_id: "draft-1", sequence: 2, type: "draft", created_at: "", body: {} },
  { item_id: "correction", sequence: 3, type: "user_message", created_at: "", body: { text: "Correct the source reading" } },
];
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
    workflow={{ recipe: null, pending: false }}
    busy={false} onRun={onRun} />);
  expect(screen.getByText(/Correct the source reading/)).toBeTruthy();
  fireEvent.click(screen.getByLabelText("RG-2"));
  await previewThenRun("threads.runRevisedWorkflow");
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test", connection_id: "installation" },
    ["RG-1"], "correction", "draft-1", null, undefined, preparedHash);
});

test("both linked records are selected for the first proposal", async () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={previewApi} thread={{ ...thread, status: "needs_input", current_draft: null }}
    items={items.slice(0, 1)} ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false }} onRun={onRun} />);
  await previewThenRun("threads.runWorkflow");
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test", connection_id: "installation" },
    ["RG-1", "RG-2"], "request", undefined, null, undefined, preparedHash);
});

test("a previous draft requires a newly saved correction before another provider call", () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={{} as ApiClient} thread={thread} items={items.slice(0, 2)} ready reasons={[]}
    busy={false} workflow={{ recipe: null, pending: false }} onRun={onRun} />);
  expect(screen.getByText("threads.saveCorrectionFirst")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.runRevisedWorkflow" }) as HTMLButtonElement).disabled).toBe(true);
});

test("a failed attempt without a current draft does not reuse an older draft as its prior", async () => {
  const onRun = jest.fn(async () => {});
  const failedItems: ThreadItem[] = [...items, { item_id: "attempt-2", sequence: 4, type: "attempt", created_at: "", body: {} },
    { item_id: "new-message", sequence: 5, type: "user_message", created_at: "", body: { text: "Try the revised reading" } }];
  render(<ModelGenerationPanel api={previewApi} thread={{ ...thread, current_draft: null, status: "failed" }}
    items={failedItems} ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false }} onRun={onRun} />);
  await previewThenRun("threads.runWorkflow");
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test", connection_id: "installation" },
    ["RG-1", "RG-2"], "new-message", undefined, null, undefined, preparedHash);
});

test("the persistent saved recipe passes its exact revision to a new model attempt", async () => {
  const onRun = jest.fn(async () => {});
  const choice = { owner_id: "owner", set_id: "my_recipe", commit_sha: "c".repeat(40) };
  render(<ModelGenerationPanel api={previewApi} ownerId="owner" thread={{ ...thread, status: "needs_input", current_draft: null }}
    items={items.slice(0, 1)} ready reasons={[]} busy={false} workflow={{ recipe: choice, pending: false }} onRun={onRun} />);
  await previewThenRun("threads.runWorkflow");
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test", connection_id: "installation" }, ["RG-1", "RG-2"], "request", undefined,
    choice, undefined, preparedHash);
  expect((previewApi.post as jest.Mock).mock.calls.at(-1)[1].personal_prompt).toEqual(choice);
});

test("a saved decision affects a new attempt only after explicit selection", async () => {
  const onRun = jest.fn(async () => {});
  const decision: ThreadItem = { item_id: "decision-1", sequence: 3, type: "cq_decision",
    created_at: "2026-09-28T10:00:00Z", body: { request: { reason: "Consolidated sources" },
      result: { questions: [{ id: "q1", question: "Who petitioned?" }], unresolved: [] } } };
  render(<ModelGenerationPanel api={previewApi} thread={thread} items={[items[0], items[1], decision]}
    ready reasons={[]} busy={false} workflow={{ recipe: null, pending: false }} onRun={onRun} />);
  expect(screen.getByText("threads.saveCorrectionFirst")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.runRevisedWorkflow" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("threads.cqRunSelection"), { target: { value: "decision-1" } });
  expect(screen.queryByText("threads.saveCorrectionFirst")).toBeNull();
  await previewThenRun("threads.runRevisedWorkflow");
  expect((previewApi.post as jest.Mock).mock.calls.at(-1)[1].cq_decision_item_id).toBe("decision-1");
  expect(onRun.mock.calls[0].at(-1)).toBe("decision-1");
});
