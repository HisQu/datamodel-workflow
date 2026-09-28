import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import CorpusImportPanel from "./CorpusImportPanel";
import { ImportPreview } from "../../api/corpusImports";
import { ApiError } from "../../utils/apiError";

const mockFetchJSON = jest.fn();
let mockOwnerId = "u";
const mockApi = {
  capabilities: jest.fn(), recent: jest.fn(), upload: jest.fn(), mongo: jest.fn(),
  import: jest.fn(), rows: jest.fn(), record: jest.fn(), activate: jest.fn(),
  decideAbsence: jest.fn(),
  scans: jest.fn(), startScan: jest.fn(), scanStatus: jest.fn(), resumeScan: jest.fn(),
  stopScan: jest.fn(), sealScan: jest.fn(),
};
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON, userId: mockOwnerId }) }));
jest.mock("../../api/corpusImports", () => ({ corpusImportApi: () => mockApi }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const staged: ImportPreview = {
  import_id: "import-1", project_id: "p", corpus_id: "c", owner_id: "u",
  activation_ready: true,
  source: { kind: "upload", locator: "data.csv" }, source_sha256: "source", recipe_sha256: "recipe",
  created_at: "2026-09-24T00:00:00Z", state: "staged", preview_sha256: "preview",
  counts: { added: 2, changed: 0, unchanged: 0, conflict: 0 }, conflicts: [],
  rows: ["a/b", "x_y"].map(document_id => ({ document_id, row_locator: document_id,
    text_sha256: "text", revision: "r1", base_revision: null, current_revision: null,
    status: "added" as const, metadata: {} })),
};

const missingRow = { document_id: "missing", row_locator: "prior:missing", revision: "r0",
  current_revision: "r0", status: "unresolved_removal" as const };
const missingPreview: ImportPreview = { ...staged, import_id: "scan-import", preview_sha256: "before-decision",
  source: { kind: "installed_mongo", connection_id: "mongo-1", locator: "installed" },
  counts: { ...staged.counts, unresolved_removal: 1, kept_absent: 0, excluded_absent: 0 },
  rows: [missingRow],
};
const missingRecord = { document_id: "missing", row_locator: "prior:missing", metadata: {}, proposed: null,
  base: { document: { project_id: "p", corpus_id: "c", document_id: "missing", revision: "r0",
    text_sha256: "base" }, sections: ["Prior captured text"] },
  current: { document: { project_id: "p", corpus_id: "c", document_id: "missing", revision: "edit-r1",
    text_sha256: "current" }, sections: ["Current local correction"] }, absence_decision: null,
};

async function openMissingReview() {
  mockApi.recent.mockResolvedValue({ items: [{ import_id: "scan-import", source: missingPreview.source,
    source_sha256: "source", created_at: missingPreview.created_at, state: "staged" }] });
  mockApi.import.mockResolvedValue(missingPreview);
  mockApi.record.mockResolvedValue(missingRecord);
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click(await screen.findByText(/installed/));
  fireEvent.click(await screen.findByRole("button", { name: /missing/ }));
  await screen.findByText("Prior captured text");
}

beforeEach(() => {
  jest.clearAllMocks();
  mockOwnerId = "u";
  mockApi.capabilities.mockResolvedValue({ can_import: true, formats: ["csv", "json", "text"],
    max_bytes: 4194304, max_records: 500, connections: [] });
  mockApi.recent.mockResolvedValue({ items: [] });
  mockApi.upload.mockResolvedValue(staged);
  mockApi.scans.mockResolvedValue({ items: [], next_after: null });
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "operation-1" } });
});

test("a completed source scan opens the existing review and clears on source change", async () => {
  mockApi.capabilities.mockResolvedValue({ can_import: true, can_scan: true, formats: ["csv"],
    max_bytes: 4194304, max_records: 500, connections: [
      { id: "mongo-1", label: "First source" }, { id: "mongo-2", label: "Second source" }] });
  mockApi.scans.mockResolvedValueOnce({ items: [{ scan_id: "scan-1", operation_id: "op-1", owner_id: "u",
    created_at: "2026-09-25T12:00:00Z", connection_id: "mongo-1", status: "terminal", page_count: 3 }], next_after: null })
    .mockResolvedValue({ items: [], next_after: null });
  mockApi.sealScan.mockResolvedValue({ ...staged, import_id: "scan-1", owner_id: "u",
    source: { kind: "installed_mongo", connection_id: "mongo-1", locator: "installed" } });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click(await screen.findByText("corpus.scanOpenReview"));
  expect(await screen.findByText("corpus.reviewTitle")).toBeInTheDocument();
  expect(mockApi.sealScan).toHaveBeenCalledWith("scan-1");
  expect(mockApi.activate).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText("corpus.connection"), { target: { value: "mongo-2" } });
  expect(screen.queryByText("corpus.reviewTitle")).not.toBeInTheDocument();
  expect(screen.queryByText("corpus.scanOpenReview")).not.toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("button", { name: "corpus.scanStart" })).toBeEnabled());
});

test("changing installed source discards an in-flight page preview", async () => {
  let finish!: (value: ImportPreview) => void;
  mockApi.capabilities.mockResolvedValue({ can_import: true, formats: ["csv"],
    max_bytes: 4194304, max_records: 500, connections: [
      { id: "mongo-1", label: "First source" }, { id: "mongo-2", label: "Second source" }] });
  mockApi.mongo.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click((await screen.findAllByText("corpus.reviewImport"))[1]);
  await waitFor(() => expect(mockApi.mongo).toHaveBeenCalledTimes(1));
  fireEvent.change(screen.getByLabelText("corpus.connection"), { target: { value: "mongo-2" } });
  await act(async () => { finish(staged); });
  expect(screen.queryByText("corpus.reviewTitle")).not.toBeInTheDocument();
  expect((screen.getAllByText("corpus.reviewImport")[1] as HTMLButtonElement)).toBeEnabled();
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

test("an incomplete Mongo page cannot be activated even after inspecting a record", async () => {
  mockApi.capabilities.mockResolvedValue({ can_import: true, formats: ["csv", "json", "text"],
    max_bytes: 4194304, max_records: 500, connections: [{ id: "mongo-1", label: "Installed source" }] });
  mockApi.mongo.mockResolvedValue({ ...staged, import_id: "page-1", activation_ready: false,
    next_after: "cursor", source: { kind: "installed_mongo", locator: "installed" } });
  mockApi.record.mockResolvedValue({ document_id: "a/b", row_locator: "1", metadata: {},
    proposed: { document: { project_id: "p", corpus_id: "c", document_id: "a/b", revision: "r1", text_sha256: "text" },
      sections: ["Source A"] }, current: null, base: null });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click((await screen.findAllByText("corpus.reviewImport"))[1]);
  fireEvent.click(await screen.findByText("a/b"));
  await screen.findByText("Source A");
  expect(screen.getByText("corpus.incompleteSourcePage")).toBeInTheDocument();
  expect(screen.queryByText("corpus.activate")).not.toBeInTheDocument();
  expect(mockApi.activate).not.toHaveBeenCalled();
});

test("a sealed generation resumed from recent imports uses the existing review and activation path", async () => {
  mockApi.recent.mockResolvedValue({ items: [{ import_id: "generation-1",
    source: { kind: "installed_mongo", locator: "installed" }, source_sha256: "source",
    created_at: "2026-09-24T00:00:00Z", state: "staged" }] });
  mockApi.import.mockResolvedValue({ ...staged, import_id: "generation-1", activation_ready: true,
    rows_truncated: true, source: { kind: "installed_mongo", locator: "installed" } });
  mockApi.record.mockResolvedValue({ document_id: "a/b", row_locator: "1", metadata: {},
    proposed: { document: { project_id: "p", corpus_id: "c", document_id: "a/b", revision: "r1", text_sha256: "text" },
      sections: ["Source A"] }, current: null, base: null });
  mockApi.activate.mockResolvedValue({ ...staged, import_id: "generation-1", state: "activated" });
  const onActivated = jest.fn();
  render(<CorpusImportPanel onActivated={onActivated} />);
  fireEvent.click(await screen.findByText(/installed/));
  expect(await screen.findByText("corpus.rowsTruncated")).toBeInTheDocument();
  fireEvent.click(screen.getByText("a/b"));
  await screen.findByText("Source A");
  fireEvent.click(screen.getByText("corpus.activate"));
  await waitFor(() => expect(mockApi.activate).toHaveBeenCalledWith("generation-1", "preview"));
  expect(onActivated).toHaveBeenCalledTimes(1);
});

test("absent rows show prior/current text and explicit reversible decisions", async () => {
  Object.defineProperty(global, "crypto", { configurable: true, value: {
    randomUUID: jest.fn().mockReturnValueOnce("keep-operation").mockReturnValueOnce("exclude-operation"),
  } });
  const keepDecision = { document_id: "missing", action: "keep", actor_id: "u", reason: "Retain correction",
    decided_at: "2026-09-28T00:00:00Z", operation_id: "keep-operation", decision_revision: 1,
    reviewed_document: missingRecord.current.document };
  const excludeDecision = { ...keepDecision, action: "exclude", reason: "Verified absent",
    operation_id: "exclude-operation", decision_revision: 2 };
  mockApi.decideAbsence.mockResolvedValueOnce({ decision: keepDecision, preview_sha256: "after-keep",
    counts: { unresolved_removal: 0, kept_absent: 1, excluded_absent: 0 },
    conflict_delta: 0,
    row: { ...missingRow, status: "kept_absent", absence_decision: keepDecision } })
    .mockResolvedValueOnce({ decision: excludeDecision, preview_sha256: "after-exclude",
      counts: { unresolved_removal: 0, kept_absent: 0, excluded_absent: 1 },
      conflict_delta: 0,
      row: { ...missingRow, status: "excluded_absent", absence_decision: excludeDecision } });
  await openMissingReview();
  expect(screen.getByText("Current local correction")).toBeInTheDocument();
  expect(screen.getByText("corpus.absentSource")).toBeInTheDocument();
  expect(screen.queryByText("corpus.proposed")).not.toBeInTheDocument();
  expect(screen.getByText("corpus.activate")).toBeDisabled();
  fireEvent.change(screen.getByLabelText("corpus.absenceReason"), { target: { value: "Retain correction" } });
  fireEvent.click(screen.getByText("corpus.keepAbsent"));
  expect(await screen.findByText("corpus.absenceSaved")).toBeInTheDocument();
  expect(screen.getByText("corpus.activate")).toBeEnabled();
  expect(mockApi.decideAbsence).toHaveBeenNthCalledWith(1, "scan-import", {
    operation_id: "keep-operation", document_id: "missing", action: "keep", reason: "Retain correction",
    expected_preview_sha256: "before-decision",
  });
  fireEvent.change(screen.getByLabelText("corpus.absenceReason"), { target: { value: "Verified absent" } });
  fireEvent.click(screen.getByText("corpus.excludeAbsent"));
  await waitFor(() => expect(mockApi.decideAbsence).toHaveBeenCalledTimes(2));
  expect(mockApi.decideAbsence).toHaveBeenNthCalledWith(2, "scan-import", expect.objectContaining({
    operation_id: "exclude-operation", action: "exclude", expected_preview_sha256: "after-keep", reason: "Verified absent",
  }));
  expect(screen.getByText("Prior captured text")).toBeInTheDocument();
  expect(screen.getByText("Current local correction")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("button", { name: /missing/ })).toHaveTextContent("corpus.excluded_absent"));
  mockApi.activate.mockResolvedValue({ ...missingPreview, state: "activated", preview_sha256: "after-exclude" });
  fireEvent.click(screen.getByText("corpus.activate"));
  await waitFor(() => expect(mockApi.activate).toHaveBeenCalledWith("scan-import", "after-exclude"));
});

test("an uncertain absence decision retries with the same operation identity", async () => {
  const decision = { document_id: "missing", action: "keep", actor_id: "u", reason: "Still present",
    decided_at: "2026-09-28T00:00:00Z", operation_id: "operation-1", decision_revision: 1,
    reviewed_document: missingRecord.current.document };
  mockApi.decideAbsence.mockRejectedValueOnce(new Error("response lost"))
    .mockResolvedValueOnce({ decision, preview_sha256: "after-keep",
      counts: { unresolved_removal: 0, kept_absent: 1, excluded_absent: 0 },
      conflict_delta: 0,
      row: { ...missingRow, status: "kept_absent", absence_decision: decision } });
  await openMissingReview();
  fireEvent.change(screen.getByLabelText("corpus.absenceReason"), { target: { value: "Still present" } });
  fireEvent.click(screen.getByText("corpus.keepAbsent"));
  expect(await screen.findByRole("alert")).toHaveTextContent("response lost");
  fireEvent.click(screen.getByText("corpus.keepAbsent"));
  await screen.findByText("corpus.absenceSaved");
  expect(mockApi.decideAbsence.mock.calls).toHaveLength(2);
  expect(mockApi.decideAbsence.mock.calls[0][1]).toEqual(mockApi.decideAbsence.mock.calls[1][1]);
});

test("a changed review hash reloads rows and clears the pending choice", async () => {
  mockApi.decideAbsence.mockRejectedValue(new ApiError("stale", 409, "{}", "application/json"));
  await openMissingReview();
  mockApi.import.mockResolvedValue({ ...missingPreview, preview_sha256: "latest",
    rows: [{ ...missingRow, document_id: "other" }] });
  fireEvent.change(screen.getByLabelText("corpus.absenceReason"), { target: { value: "Keep it" } });
  fireEvent.click(screen.getByText("corpus.keepAbsent"));
  expect(await screen.findByRole("alert")).toHaveTextContent("corpus.absenceStale");
  expect(screen.queryByText("Prior captured text")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: /other/ })).toBeInTheDocument();
  expect(screen.getByText("corpus.activate")).toBeDisabled();
  expect(mockApi.decideAbsence).toHaveBeenCalledWith("scan-import", expect.objectContaining({
    expected_preview_sha256: "before-decision",
  }));
});

test("another account can inspect an absence but cannot submit its decision", async () => {
  mockOwnerId = "other";
  await openMissingReview();
  expect(screen.getByText("Prior captured text")).toBeInTheDocument();
  expect(screen.queryByLabelText("corpus.absenceReason")).not.toBeInTheDocument();
  expect(screen.queryByText("corpus.keepAbsent")).not.toBeInTheDocument();
  expect(mockApi.decideAbsence).not.toHaveBeenCalled();
});

test("a paged absent row can be opened through the existing review list", async () => {
  const firstPage = { ...missingPreview, rows: [staged.rows[0]],
    rows_next_after: "a/b", rows_truncated: true };
  mockApi.recent.mockResolvedValue({ items: [{ import_id: "scan-import", source: firstPage.source,
    source_sha256: "source", created_at: firstPage.created_at, state: "staged" }] });
  mockApi.import.mockResolvedValue(firstPage);
  mockApi.rows.mockResolvedValue({ items: [missingRow], preview_sha256: "before-decision", next_after: null });
  mockApi.record.mockResolvedValue(missingRecord);
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click(await screen.findByText(/installed/));
  fireEvent.click(await screen.findByText("corpus.loadMoreReviewRows"));
  fireEvent.click(await screen.findByRole("button", { name: /missing/ }));
  expect(await screen.findByText("Prior captured text")).toBeInTheDocument();
  expect(screen.getByText("corpus.keepAbsent")).toBeInTheDocument();
  expect(mockApi.rows).toHaveBeenCalledWith("scan-import", "before-decision", "a/b");
});

test("re-deciding a changed source clears only that absence conflict", async () => {
  const oldDecision = { document_id: "missing", action: "keep", actor_id: "u", reason: "Earlier review",
    decided_at: "2026-09-28T00:00:00Z", operation_id: "old-operation", decision_revision: 1,
    reviewed_document: missingRecord.base.document };
  const revisedDecision = { ...oldDecision, reason: "Checked correction", operation_id: "operation-1",
    decision_revision: 2, reviewed_document: missingRecord.current.document };
  const conflictPreview = { ...missingPreview, counts: { ...missingPreview.counts, unresolved_removal: 0,
    kept_absent: 1, conflict: 2 }, rows: [
    { ...missingRow, status: "conflict", absence_decision: oldDecision },
    { ...staged.rows[0], status: "conflict" },
  ] };
  mockApi.recent.mockResolvedValue({ items: [{ import_id: "scan-import", source: conflictPreview.source,
    source_sha256: "source", created_at: conflictPreview.created_at, state: "staged" }] });
  mockApi.import.mockResolvedValue(conflictPreview);
  mockApi.record.mockResolvedValue({ ...missingRecord, absence_decision: oldDecision });
  mockApi.decideAbsence.mockResolvedValue({ decision: revisedDecision, preview_sha256: "after-review",
    counts: { unresolved_removal: 0, kept_absent: 1, excluded_absent: 0 }, conflict_delta: -1,
    row: { ...missingRow, status: "kept_absent", absence_decision: revisedDecision } });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click(await screen.findByText(/installed/));
  fireEvent.click(await screen.findByRole("button", { name: /missing/ }));
  expect(await screen.findByText("corpus.absenceReviewChanged")).toBeInTheDocument();
  expect(screen.getByText("Prior captured text")).toBeInTheDocument();
  expect(screen.getByText("Current local correction")).toBeInTheDocument();
  expect(screen.getByText("corpus.reviewedSource")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("corpus.absenceReason"), { target: { value: "Checked correction" } });
  fireEvent.click(screen.getByText("corpus.keepAbsent"));
  await waitFor(() => expect(screen.queryByText("corpus.absenceReviewChanged")).not.toBeInTheDocument());
  expect(screen.getByRole("button", { name: /missing/ })).toHaveTextContent("corpus.kept_absent");
  expect(screen.getByText("corpus.activate")).toBeDisabled();
  expect(mockApi.decideAbsence).toHaveBeenCalledWith("scan-import", expect.objectContaining({
    expected_preview_sha256: "before-decision", action: "keep",
  }));
});

test("activated exclusion keeps prior text readable without a current or proposed source", async () => {
  const decision = { document_id: "missing", action: "exclude", actor_id: "u", reason: "Confirmed absent",
    decided_at: "2026-09-28T00:00:00Z", operation_id: "operation-1", decision_revision: 1,
    reviewed_document: missingRecord.current.document };
  mockApi.recent.mockResolvedValue({ items: [{ import_id: "scan-import", source: missingPreview.source,
    source_sha256: "source", created_at: missingPreview.created_at, state: "activated" }] });
  mockApi.import.mockResolvedValue({ ...missingPreview, state: "activated", counts: {
    ...missingPreview.counts, unresolved_removal: 0, excluded_absent: 1 },
    rows: [{ ...missingRow, status: "excluded_absent", current_revision: null, absence_decision: decision }],
  });
  mockApi.record.mockResolvedValue({ ...missingRecord, current: null, absence_decision: decision });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  fireEvent.click(await screen.findByText(/installed/));
  fireEvent.click(await screen.findByRole("button", { name: /missing/ }));
  expect(await screen.findByText("Prior captured text")).toBeInTheDocument();
  expect(screen.getByText("corpus.noCurrentSource")).toBeInTheDocument();
  expect(screen.queryByText("corpus.proposed")).not.toBeInTheDocument();
  expect(screen.queryByLabelText("corpus.absenceReason")).not.toBeInTheDocument();
});

test("load more reaches a conflict after the first review summaries", async () => {
  mockApi.upload.mockResolvedValue({ ...staged, rows: [{ ...staged.rows[0], document_id: "d099" }],
    rows_next_after: "d099", rows_truncated: true,
    counts: { ...staged.counts, conflict: 1 } });
  mockApi.rows.mockResolvedValue({ preview_sha256: "preview", next_after: null,
    items: [{ ...staged.rows[0], document_id: "d100", status: "conflict" }] });
  mockApi.record.mockResolvedValue({ document_id: "d100", row_locator: "101", metadata: {},
    proposed: { document: { project_id: "p", corpus_id: "c", document_id: "d100",
      revision: "r1", text_sha256: "text" }, sections: ["conflicting source"] },
    current: null, base: null });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  await screen.findByText("corpus.fileUpload");
  fireEvent.change(screen.getByLabelText("corpus.file"), { target: { files: [new File(["data"], "data.csv")] } });
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  fireEvent.click(await screen.findByText("corpus.loadMoreReviewRows"));
  expect(await screen.findByText("d100")).toBeInTheDocument();
  expect(mockApi.rows).toHaveBeenCalledWith("import-1", "preview", "d099");
  fireEvent.click(screen.getByText("d100"));
  expect(await screen.findByText("conflicting source")).toBeInTheDocument();
  expect(screen.queryByText("corpus.loadMoreReviewRows")).not.toBeInTheDocument();
  expect(screen.getByText("corpus.activate")).toBeDisabled();
});

test("stale review rows refresh the preview and clear the selected record", async () => {
  mockApi.upload.mockResolvedValue({ ...staged, rows_next_after: "x_y", rows_truncated: true });
  mockApi.rows.mockRejectedValue(new ApiError("stale", 409, "{}", "application/json"));
  mockApi.import.mockResolvedValue({ ...staged, preview_sha256: "new-preview",
    rows: [{ ...staged.rows[0], document_id: "new-row" }], rows_next_after: null });
  render(<CorpusImportPanel onActivated={jest.fn()} />);
  await screen.findByText("corpus.fileUpload");
  fireEvent.change(screen.getByLabelText("corpus.file"), { target: { files: [new File(["data"], "data.csv")] } });
  fireEvent.click(screen.getByText("corpus.reviewImport"));
  fireEvent.click(await screen.findByText("corpus.loadMoreReviewRows"));
  expect(await screen.findByText("corpus.reviewRowsStale")).toBeInTheDocument();
  expect(screen.getByText("new-row")).toBeInTheDocument();
  expect(screen.queryByText("a/b")).not.toBeInTheDocument();
});
