import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import CorpusImportPanel from "./CorpusImportPanel";
import { ImportPreview } from "../../api/corpusImports";

const mockFetchJSON = jest.fn();
const mockApi = {
  capabilities: jest.fn(), recent: jest.fn(), upload: jest.fn(), mongo: jest.fn(),
  import: jest.fn(), record: jest.fn(), activate: jest.fn(),
};
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/corpusImports", () => ({ corpusImportApi: () => mockApi }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const staged: ImportPreview = {
  import_id: "import-1", project_id: "p", corpus_id: "c", owner_id: "u",
  source: { kind: "upload", locator: "data.csv" }, source_sha256: "source", recipe_sha256: "recipe",
  created_at: "2026-09-24T00:00:00Z", state: "staged", preview_sha256: "preview",
  counts: { added: 2, changed: 0, unchanged: 0, conflict: 0 }, conflicts: [],
  rows: ["a/b", "x_y"].map(document_id => ({ document_id, row_locator: document_id,
    text_sha256: "text", revision: "r1", base_revision: null, current_revision: null,
    status: "added" as const, metadata: {} })),
};

beforeEach(() => {
  jest.clearAllMocks();
  mockApi.capabilities.mockResolvedValue({ can_import: true, formats: ["csv", "json", "text"],
    max_bytes: 4194304, max_records: 500, connections: [] });
  mockApi.recent.mockResolvedValue({ items: [] });
  mockApi.upload.mockResolvedValue(staged);
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "operation-1" } });
});

test("stale record preview cannot replace the newly selected source text", async () => {
  const pending: Record<string, (value: unknown) => void> = {};
  mockApi.record.mockImplementation((_importId: string, id: string) => new Promise(resolve => { pending[id] = resolve; }));
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  await screen.findByText("corpus.fileUpload");
  fireEvent.change(screen.getByLabelText("corpus.file"), { target: { files: [new File(["id,text\na/b,A\nx_y,B"], "data.csv", { type: "text/csv" })] } });
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  await screen.findByText("a/b");
  fireEvent.click(screen.getByText("a/b"));
  fireEvent.click(screen.getByText("x_y"));
  const ref = { project_id: "p", corpus_id: "c", document_id: "x_y", revision: "r1", text_sha256: "text" };
  await act(async () => { pending["x_y"]({ document_id: "x_y", row_locator: "2", metadata: {},
    proposed: { document: ref, sections: ["New selected text"] }, current: null, base: null }); });
  await screen.findByText("New selected text");
  await act(async () => { pending["a/b"]({ document_id: "a/b", row_locator: "1", metadata: {},
    proposed: { document: { ...ref, document_id: "a/b" }, sections: ["Old stale text"] }, current: null, base: null }); });
  expect(screen.queryByText("Old stale text")).not.toBeInTheDocument();
  expect(screen.getByText("New selected text")).toBeInTheDocument();
  expect(screen.getByText("corpus.activate")).toBeEnabled();
  await waitFor(() => expect(mockApi.record).toHaveBeenCalledWith("import-1", "x_y"));
});

test("failed recent-import switch clears the previous activation choice", async () => {
  mockApi.recent.mockResolvedValue({ items: [{ import_id: "import-2", source: { kind: "upload", locator: "other.csv" },
    source_sha256: "other", created_at: "2026-09-24T00:00:00Z", state: "staged" }] });
  mockApi.import.mockRejectedValue(new Error("Unavailable"));
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  await screen.findByText("corpus.fileUpload");
  fireEvent.change(screen.getByLabelText("corpus.file"), { target: { files: [new File(["id,text\na/b,A"], "data.csv")] } });
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  await screen.findByText("a/b");
  fireEvent.click(screen.getByText(/other.csv/));
  await screen.findByRole("alert");
  expect(screen.queryByText("corpus.activate")).not.toBeInTheDocument();
  expect(mockApi.activate).not.toHaveBeenCalled();
});

test("failed recent-import read can be retried to recover a staged import", async () => {
  const recent = { import_id: "import-2", source: { kind: "upload", locator: "other.csv" },
    source_sha256: "other", created_at: "2026-09-24T00:00:00Z", state: "staged" };
  mockApi.recent.mockRejectedValueOnce(new Error("recent offline"))
    .mockResolvedValueOnce({ items: [recent] });
  mockApi.import.mockResolvedValue({ ...staged, import_id: "import-2" });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("recent offline");
  fireEvent.click(screen.getByText("corpus.retry"));
  fireEvent.click(await screen.findByText(/other.csv/));
  expect(await screen.findByText("corpus.reviewTitle")).toBeInTheDocument();
  expect(screen.queryByText("recent offline")).not.toBeInTheDocument();
});

test("a completed import permits a fresh operation for the same file", async () => {
  const operation = jest.fn().mockReturnValueOnce("operation-1").mockReturnValueOnce("operation-2");
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: operation } });
  mockApi.record.mockResolvedValue({ document_id: "a/b", row_locator: "1", metadata: {},
    proposed: { document: { project_id: "p", corpus_id: "c", document_id: "a/b", revision: "r1", text_sha256: "text" },
      sections: ["Source A"] }, current: null, base: null });
  mockApi.activate.mockResolvedValue({ ...staged, state: "activated" });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  await screen.findByText("corpus.fileUpload");
  fireEvent.change(screen.getByLabelText("corpus.file"), { target: { files: [new File(["id,text\na/b,A"], "data.csv")] } });
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  fireEvent.click(await screen.findByText("a/b"));
  await screen.findByText("Source A");
  fireEvent.click(screen.getByText("corpus.activate"));
  await screen.findByText("corpus.activated");
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  await waitFor(() => expect(mockApi.upload).toHaveBeenCalledTimes(2));
  expect(mockApi.upload.mock.calls.map(call => call[2])).toEqual(["operation-1", "operation-2"]);
});

test("a successful stage can be refreshed as a new reviewed operation", async () => {
  const operation = jest.fn().mockReturnValueOnce("operation-1").mockReturnValueOnce("operation-2");
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: operation } });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  await screen.findByText("corpus.fileUpload");
  fireEvent.change(screen.getByLabelText("corpus.file"), { target: { files: [new File(["id,text\na/b,A"], "data.csv")] } });
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  await screen.findByText("a/b");
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  await waitFor(() => expect(mockApi.upload).toHaveBeenCalledTimes(2));
  expect(mockApi.upload.mock.calls.map(call => call[2])).toEqual(["operation-1", "operation-2"]);
});
