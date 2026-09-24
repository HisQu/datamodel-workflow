import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import ModelGenerationPanel from "./ModelGenerationPanel";
import { ApiClient } from "../../api/client";
import { Thread, ThreadItem } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../hooks/useModelCatalog", () => {
  const reload = jest.fn(async () => {});
  return { useModelCatalog: () => ({ models: [{ provider: "test", provider_model_id: "test", display_name: "Test" }],
    selectedModel: "test:test", selectedEntry: { provider: "test", provider_model_id: "test" },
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

test("revision uses the saved correction and selected linked source records", () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={{} as ApiClient} thread={thread} items={items} ready reasons={[]}
    busy={false} onRun={onRun} />);
  expect(screen.getByText(/Correct the source reading/)).toBeTruthy();
  fireEvent.click(screen.getByLabelText("RG-2"));
  fireEvent.click(screen.getByRole("button", { name: "threads.reviseModel" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test" }, ["RG-1"], "correction", "draft-1");
});

test("both linked records are selected for the first proposal", () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={{} as ApiClient} thread={{ ...thread, status: "needs_input", current_draft: null }}
    items={items.slice(0, 1)} ready reasons={[]} busy={false} onRun={onRun} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.generateModel" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test" }, ["RG-1", "RG-2"], "request", undefined);
});

test("a previous draft requires a newly saved correction before another provider call", () => {
  const onRun = jest.fn(async () => {});
  render(<ModelGenerationPanel api={{} as ApiClient} thread={thread} items={items.slice(0, 2)} ready reasons={[]}
    busy={false} onRun={onRun} />);
  expect(screen.getByText("threads.saveCorrectionFirst")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.reviseModel" }) as HTMLButtonElement).disabled).toBe(true);
});

test("a failed attempt without a current draft does not reuse an older draft as its prior", () => {
  const onRun = jest.fn(async () => {});
  const failedItems: ThreadItem[] = [...items, { item_id: "attempt-2", sequence: 4, type: "attempt", created_at: "", body: {} },
    { item_id: "new-message", sequence: 5, type: "user_message", created_at: "", body: { text: "Try the revised reading" } }];
  render(<ModelGenerationPanel api={{} as ApiClient} thread={{ ...thread, current_draft: null, status: "failed" }}
    items={failedItems} ready reasons={[]} busy={false} onRun={onRun} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.generateModel" }));
  expect(onRun).toHaveBeenCalledWith({ provider: "test", model: "test" }, ["RG-1", "RG-2"], "new-message", undefined);
});
