import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen } from "@testing-library/react";
import CorpusWorkspace from "./CorpusWorkspace";
import { ApiError } from "../../utils/apiError";

const mockFetchJSON = jest.fn();
const mockRecords = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/corpusImports", () => ({ corpusImportApi: () => ({ records: mockRecords }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("./CorpusImportPanel", () => ({ __esModule: true, default: ({ onActivated }: { onActivated: () => void }) =>
  <button onClick={onActivated}>Finish import</button> }));
jest.mock("./SourceRevisionPanel", () => ({ __esModule: true, default: () => <div>Source text</div> }));
jest.mock("../threads/RecordThreadsPanel", () => ({ __esModule: true, default: () => <div>Record threads</div> }));

beforeEach(() => jest.clearAllMocks());

test("a late older listing cannot replace records refreshed after activation", async () => {
  const pending: Array<(value: unknown) => void> = [];
  mockRecords.mockImplementation(() => new Promise(resolve => pending.push(resolve)));
  render(<CorpusWorkspace selectedDocumentId={null} onSelectDocument={jest.fn()} onOpenThread={jest.fn()} />);
  fireEvent.click(screen.getByText("Finish import"));
  await act(async () => { pending[1]({ items: [{ document_id: "new/a_b", preview: "New source", current: {
    project_id: "p", corpus_id: "c", document_id: "new/a_b", revision: "r2", text_sha256: "hash" } }], next_after: null }); });
  expect(screen.getByText("new/a_b")).toBeInTheDocument();
  await act(async () => { pending[0]({ items: [{ document_id: "old", preview: "Old source", current: {
    project_id: "p", corpus_id: "c", document_id: "old", revision: "r1", text_sha256: "hash" } }], next_after: null }); });
  expect(screen.getByText("new/a_b")).toBeInTheDocument();
  expect(screen.queryByText("old")).not.toBeInTheDocument();
});

test("the selected opaque record is visibly marked in the list", async () => {
  mockRecords.mockResolvedValue({ items: [{ document_id: "new/a_b", preview: "Source text", current: {
    project_id: "p", corpus_id: "c", document_id: "new/a_b", revision: "r1", text_sha256: "hash" } }], next_after: null });
  render(<CorpusWorkspace selectedDocumentId="new/a_b" onSelectDocument={jest.fn()} onOpenThread={jest.fn()} />);
  const selected = await screen.findByRole("button", { name: /new\/a_b/ });
  expect(selected).toHaveAttribute("aria-pressed", "true");
  expect(selected).toHaveClass("app-nav-item-active");
});

test("a stale next page clears the old listing and refresh preserves the open record", async () => {
  const record = { document_id: "selected", preview: "Old preview", current: {
    project_id: "p", corpus_id: "c", document_id: "selected", revision: "r1", text_sha256: "hash" } };
  mockRecords.mockResolvedValueOnce({ items: [record], next_after: "old-cursor" })
    .mockRejectedValueOnce(new ApiError("stale cursor", 409, "", "application/json"))
    .mockResolvedValueOnce({ items: [{ ...record, preview: "New preview" }], next_after: null });
  const onSelect = jest.fn();
  render(<CorpusWorkspace selectedDocumentId="selected" onSelectDocument={onSelect} onOpenThread={jest.fn()} />);
  fireEvent.click(await screen.findByRole("button", { name: "corpus.loadMore" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("corpus.listChanged");
  expect(mockRecords).toHaveBeenLastCalledWith(expect.objectContaining({ after: "old-cursor", q: "" }));
  expect(screen.queryByText("Old preview")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "corpus.loadMore" })).not.toBeInTheDocument();
  expect(screen.getByText("Source text")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "corpus.refreshList" }));
  expect(await screen.findByText("New preview")).toBeInTheDocument();
  expect(mockRecords).toHaveBeenLastCalledWith(expect.objectContaining({ q: "" }));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(onSelect).not.toHaveBeenCalled();
});

test("a temporary listing failure offers a refresh without discarding loaded records", async () => {
  mockRecords.mockResolvedValueOnce({ items: [{ document_id: "kept", preview: "Loaded source" }], next_after: "cursor" })
    .mockRejectedValueOnce(new ApiError("Temporarily unavailable", 503, "", "application/json"));
  render(<CorpusWorkspace selectedDocumentId={null} onSelectDocument={jest.fn()} onOpenThread={jest.fn()} />);
  fireEvent.click(await screen.findByRole("button", { name: "corpus.loadMore" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Temporarily unavailable");
  expect(screen.getByText("Loaded source")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "corpus.refreshList" })).toBeEnabled();
});
