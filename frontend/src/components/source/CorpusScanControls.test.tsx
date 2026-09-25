import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import CorpusScanControls from "./CorpusScanControls";
import { corpusImportApi, ImportPreview, ImportScan } from "../../api/corpusImports";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const scan: ImportScan = {
  scan_id: "scan-1", operation_id: "operation-1", created_at: "2026-09-25T12:00:00Z",
  project_id: "p", corpus_id: "c", owner_id: "owner-a",
  connection_id: "source-a", status: "running", page_count: 1, next_after: "cursor", terminal: false,
  failure_kind: null, first_retrieved_at: null, last_retrieved_at: null, observed_scan: true,
  generation_import_id: null,
};
const preview = { import_id: "scan-1", owner_id: "owner-a", activation_ready: true,
  source: { kind: "installed_mongo", connection_id: "source-a", locator: "db.collection" } } as ImportPreview;
const mockApi = {
  scans: jest.fn(), startScan: jest.fn(), scanStatus: jest.fn(), stopScan: jest.fn(), resumeScan: jest.fn(),
  sealScan: jest.fn(), import: jest.fn(),
};
const api = mockApi as unknown as ReturnType<typeof corpusImportApi>;

beforeEach(() => {
  jest.clearAllMocks();
  sessionStorage.clear();
  mockApi.scans.mockResolvedValue({ items: [], next_after: null });
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "operation-1" } });
});

test("lost start response retries the same operation and requires review after capture", async () => {
  mockApi.startScan.mockRejectedValueOnce(new Error("connection lost")).mockResolvedValueOnce(scan);
  mockApi.stopScan.mockResolvedValue({ ...scan, status: "stopped" });
  mockApi.resumeScan.mockResolvedValue(scan);
  mockApi.scanStatus.mockResolvedValue({ ...scan, status: "terminal", terminal: true, page_count: 3 });
  mockApi.sealScan.mockResolvedValue(preview);
  const onReview = jest.fn();
  render(<CorpusScanControls api={api} ownerId="owner-a" connectionId="source-a" onReview={onReview} />);
  await waitFor(() => expect(screen.getByRole("button", { name: "corpus.scanStart" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "corpus.scanStart" }));
  expect(await screen.findByText("connection lost")).toBeInTheDocument();
  expect(sessionStorage.getItem("corpus-scan-pending:owner-a:source-a")).toBe("operation-1");
  await waitFor(() => expect(screen.getByRole("button", { name: "corpus.scanRetryStart" })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: "corpus.scanRetryStart" }));
  await screen.findByRole("button", { name: "corpus.scanStop" });
  expect(mockApi.startScan.mock.calls.map(call => call[1])).toEqual(["operation-1", "operation-1"]);
  expect(sessionStorage.getItem("corpus-scan-pending:owner-a:source-a")).toBeNull();
  expect(onReview).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "corpus.scanStop" }));
  await screen.findByRole("button", { name: "corpus.scanResume" });
  fireEvent.click(screen.getByRole("button", { name: "corpus.scanResume" }));
  await screen.findByRole("button", { name: "corpus.scanStop" });
  fireEvent.click(screen.getByRole("button", { name: "corpus.scanRefreshStatus" }));
  fireEvent.click(await screen.findByRole("button", { name: "corpus.scanOpenReview" }));
  await waitFor(() => expect(onReview).toHaveBeenCalledWith(preview));
  expect(mockApi.sealScan).toHaveBeenCalledWith("scan-1");
});

test("server list recovers a pending operation after reload and opens sealed review", async () => {
  sessionStorage.setItem("corpus-scan-pending:owner-a:source-a", "operation-1");
  mockApi.scans.mockResolvedValue({ items: [{ ...scan, status: "sealed", generation_import_id: "scan-1" }], next_after: null });
  mockApi.import.mockResolvedValue(preview);
  const onReview = jest.fn();
  render(<CorpusScanControls api={api} ownerId="owner-a" connectionId="source-a" onReview={onReview} />);
  fireEvent.click(await screen.findByRole("button", { name: "corpus.scanOpenReview" }));
  await waitFor(() => expect(onReview).toHaveBeenCalledWith(preview));
  expect(sessionStorage.getItem("corpus-scan-pending:owner-a:source-a")).toBeNull();
  expect(mockApi.import).toHaveBeenCalledWith("scan-1");
  expect(mockApi.startScan).not.toHaveBeenCalled();
  expect(screen.getByTitle("scan-1")).toHaveTextContent(new Date(scan.created_at).toLocaleString());
});

test("a pending request ID survives reload when the scan is absent from the first list page", async () => {
  sessionStorage.setItem("corpus-scan-pending:owner-a:source-a", "operation-1");
  mockApi.scans.mockResolvedValue({ items: [{ ...scan, scan_id: "other", operation_id: "other" }],
    next_after: "next-page" });
  mockApi.startScan.mockResolvedValue(scan);
  render(<CorpusScanControls api={api} ownerId="owner-a" connectionId="source-a" onReview={jest.fn()} />);
  const retry = await screen.findByRole("button", { name: "corpus.scanRetryStart" });
  await waitFor(() => expect(retry).toBeEnabled());
  fireEvent.click(retry);
  await waitFor(() => expect(mockApi.startScan).toHaveBeenCalledWith("source-a", "operation-1"));
  expect(sessionStorage.getItem("corpus-scan-pending:owner-a:source-a")).toBeNull();
});

test("switching owner and source hides prior scan while an old request completes", async () => {
  let finish!: (value: { items: ImportScan[]; next_after: null }) => void;
  mockApi.scans.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce({ items: [], next_after: null });
  const onReview = jest.fn();
  const view = render(<CorpusScanControls key="owner-a:source-a" api={api} ownerId="owner-a"
    connectionId="source-a" onReview={onReview} />);
  await waitFor(() => expect(mockApi.scans).toHaveBeenCalledTimes(1));
  view.rerender(<CorpusScanControls key="owner-b:source-b" api={api} ownerId="owner-b"
    connectionId="source-b" onReview={onReview} />);
  await act(async () => { finish({ items: [scan], next_after: null }); });
  expect(screen.queryByText(/scan-1/)).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "corpus.scanOpenReview" })).not.toBeInTheDocument();
});
