import { userMessageItem as mockUserMessageItem } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import ThreadsInbox from "./ThreadsInbox";
import { Thread } from "../../threads/types";

const mockRouterContext = React.createContext<[URLSearchParams, React.Dispatch<React.SetStateAction<URLSearchParams>>] | null>(null);
const document = { project_id: "p", corpus_id: "c", document_id: "RG-1", revision: "1", text_sha256: "a".repeat(64) };
const model: Thread = { current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "model-1", task: "datamodel", branch: "main", status: "needs_review", revision: 4,
  documents: [document], current_draft: { item_id: "draft-1", revision: 2 },
  created_at: "", updated_at: "" };
const model_draft = { model_thread_id: "model-1", draft_item_id: "draft-1", draft_revision: 2 };
const extraction: Thread = { ...model, _id: "extraction-1", task: "extraction", status: "needs_input",
  current_draft: null, revision: 1, model_draft };
let mockRows = [model];
let mockUserId = "owner-1";
const mockPost = jest.fn(async (_path: string, body: unknown) => ({ ...extraction, documents: (body as { document_ids: string[] })
  .document_ids.map(document_id => ({ ...document, document_id })) }));
const mockApi = { get: jest.fn(async () => ({ annotation_ready: false })), post: mockPost, put: jest.fn() };

jest.mock("react-router-dom", () => ({ useSearchParams: () => require("react").useContext(mockRouterContext) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: jest.fn(), userId: mockUserId }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({ useOntologyBranch: () => ({ activeBranch: "main" }) }));
jest.mock("../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../threads/useThreadList", () => ({ useThreadList: () => ({
  threads: mockRows, loading: false, loadingMore: false, hasMore: false, error: null,
  queryInput: "", setQueryInput: jest.fn(), upsert: (thread: Thread) => { mockRows = [...mockRows.filter(row => row._id !== thread._id), thread]; },
  reload: jest.fn(async () => {}), loadMore: jest.fn(async () => {}),
}) }));
jest.mock("../../threads/useThreadEvents", () => ({ useThreadEvents: (_api: unknown, selectedId: string | null) => ({
  thread: mockRows.find(row => row._id === selectedId) ?? null,
  items: selectedId === "extraction-1" ? [mockUserMessageItem({ item_id: "intent-1", sequence: 1, type: "user_message",
    created_at: "", body: { text: "Source intent" } })] : [],
  loading: false, error: null, refresh: jest.fn(async () => {}), adopt: jest.fn(),
}) }));
jest.mock("../../threads/workspaceMemory", () => ({ setThreadWorkspaceOwner: jest.fn() }));
jest.mock("./ThreadList", () => ({ __esModule: true, default: () => null }));
jest.mock("./LinkedRecordsPanel", () => ({ __esModule: true, default: () => null }));
jest.mock("./ThreadBatchPanel", () => ({ __esModule: true, default: ({ extractionSource }: {
  extractionSource: { modelDraft: typeof model_draft; documentIds: string[]; intent: string } | null;
}) => extractionSource ? <output data-testid="batch-source">{JSON.stringify(extractionSource)}</output> : null }));
jest.mock("./ThreadDetail", () => ({ __esModule: true, default: ({ thread, onTryExtraction, onOpenExtractionBatch, onDiscussExtractionModel, onShareExample }: {
  thread: Thread; onTryExtraction: (ids: string[], intent: string) => void; onOpenExtractionBatch?: () => void;
  onDiscussExtractionModel?: (index: number, reason: string, stillCurrent: () => boolean) => Promise<void>;
  onShareExample?: (revision: number) => Promise<boolean>;
}) => <div>{thread.task === "datamodel" ? thread.status === "accepted" ?
  <button onClick={() => void onShareExample?.(2)}>share example</button> :
  <button onClick={() => onTryExtraction(["RG-1", "RG-2"], "Source intent")}>try draft</button> :
  <><output data-testid="selected-ref">{JSON.stringify(thread.model_draft)}</output>
    {onDiscussExtractionModel && <button onClick={() => void onDiscussExtractionModel(1, "Missing relationship", () => true)}>discuss model</button>}
    {onOpenExtractionBatch && <button onClick={onOpenExtractionBatch}>open draft batch</button>}</>}</div> }));
jest.mock("./ThreadComposer", () => ({ __esModule: true, default: ({ initial, onSave }: {
  initial: { documentIds: string[]; intent: string; task: "extraction"; modelDraft: typeof model_draft };
  onSave: (ids: string[], intent: string, task: "extraction", ref: typeof model_draft) => Promise<void>;
}) => <button onClick={() => onSave(initial.documentIds, initial.intent, initial.task, initial.modelDraft)}>save handoff</button> }));

test("the existing create flow freezes model draft identity on the new extraction thread", async () => {
  mockRows = [model]; mockUserId = "owner-1"; mockPost.mockClear();
  mockApi.get.mockImplementation(async () => ({ annotation_ready: false }));
  mockPost.mockImplementation(async (_path, body) => ({ ...extraction, documents: (body as { document_ids: string[] })
    .document_ids.map(document_id => ({ ...document, document_id })) }));
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "extraction-1" } });
  function Router() {
    const state = React.useState(() => new URLSearchParams("thread=model-1"));
    return <mockRouterContext.Provider value={state}><ThreadsInbox selectedDocumentId={null} onOpenDocument={jest.fn()} /></mockRouterContext.Provider>;
  }
  const view = render(<Router />);
  fireEvent.click(screen.getByRole("button", { name: "try draft" }));
  fireEvent.click(screen.getByRole("button", { name: "save handoff" }));
  await waitFor(() => expect(mockPost).toHaveBeenCalledTimes(1));
  expect(mockPost.mock.calls[0][0]).toBe("/api/threads/intents");
  expect(mockPost.mock.calls[0][1]).toMatchObject({ task: "extraction", branch: "main", document_ids: ["RG-1", "RG-2"],
    intent: "Source intent", model_draft });
  expect((await screen.findByTestId("selected-ref")).textContent).toBe(JSON.stringify(model_draft));
  fireEvent.click(screen.getByRole("button", { name: "open draft batch" }));
  expect((await screen.findByTestId("batch-source")).textContent).toBe(JSON.stringify({
    documentIds: ["RG-1", "RG-2"], intent: "Source intent", modelDraft: model_draft, ownerId: "owner-1",
  }));
  mockUserId = "owner-2";
  view.rerender(<Router />);
  await waitFor(() => expect(screen.queryByTestId("batch-source")).toBeNull());
});

test("modelling exception retries with the same target and selects the created thread", async () => {
  const source = { ...extraction, revision: 6, current_draft: { item_id: "extract-draft", revision: 2 } };
  mockRows = [source]; mockUserId = "owner-1"; mockPost.mockClear();
  mockApi.get.mockImplementation(async () => ({ annotation_ready: false }));
  const created: Thread = { ...model, _id: "question-1", continuation_source: { thread_id: source._id, revision: 6 } };
  mockPost.mockRejectedValueOnce(new Error("network interrupted")).mockResolvedValueOnce(created);
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "question-1" } });
  function Router() {
    const state = React.useState(() => new URLSearchParams("thread=extraction-1"));
    return <mockRouterContext.Provider value={state}><ThreadsInbox selectedDocumentId={null} onOpenDocument={jest.fn()} /></mockRouterContext.Provider>;
  }
  render(<Router />);
  fireEvent.click(screen.getByRole("button", { name: "discuss model" }));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "discuss model" }));
  expect(await screen.findByRole("button", { name: "try draft" })).toBeTruthy();
  expect(mockPost).toHaveBeenCalledTimes(2);
  expect(mockPost.mock.calls[0]).toEqual(mockPost.mock.calls[1]);
  expect(mockPost.mock.calls[0][0]).toBe("/api/threads/extraction-1/modelling-exception");
  expect(mockPost.mock.calls[0][1]).toEqual({ expected_revision: 6, new_thread_id: "thread_question1",
    draft_item_id: "extract-draft", draft_revision: 2, evidence_index: 1, reason: "Missing relationship" });
});

test("Share posts a stable reviewed draft with the current example slot revision", async () => {
  mockRows = [{ ...model, status: "accepted" }]; mockUserId = "owner-1"; mockPost.mockClear();
  mockApi.get.mockImplementation(async () => ({ annotation_ready: false }));
  mockPost.mockResolvedValue(extraction);
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "share-1" } });
  function Router() {
    const state = React.useState(() => new URLSearchParams("thread=model-1"));
    return <mockRouterContext.Provider value={state}><ThreadsInbox selectedDocumentId={null} onOpenDocument={jest.fn()} /></mockRouterContext.Provider>;
  }
  render(<Router />);
  fireEvent.click(screen.getByRole("button", { name: "share example" }));
  await waitFor(() => expect(mockPost).toHaveBeenCalledWith("/api/threads/model-1/share-example", {
    operation_id: "share1", draft_item_id: "draft-1", draft_revision: 2, expected_accepted_revision: 2,
  }));
  expect(mockApi.get).not.toHaveBeenCalledWith("/api/threads/model-1");
});
