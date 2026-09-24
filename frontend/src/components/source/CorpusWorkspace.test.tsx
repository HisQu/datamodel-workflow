import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen } from "@testing-library/react";
import CorpusWorkspace from "./CorpusWorkspace";

const mockFetchJSON = jest.fn();
const mockRecords = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../api/corpusImports", () => ({ corpusImportApi: () => ({ records: mockRecords }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("./CorpusImportPanel", () => ({ __esModule: true, default: ({ onActivated }: { onActivated: () => void }) =>
  <button onClick={onActivated}>Finish import</button> }));
jest.mock("./SourceRevisionPanel", () => ({ __esModule: true, default: () => <div>Source text</div> }));
jest.mock("../threads/RecordThreadsPanel", () => ({ __esModule: true, default: () => <div>Record threads</div> }));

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
