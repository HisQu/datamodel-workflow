import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import SourceDerivativePanel from "./SourceDerivativePanel";
import { DocumentRef, SourceView } from "../../api/sourceRevisions";
import { SegmentationProposal, StoredDerivative, StoredDerivativeSummary } from "../../api/corpusDerivatives";
import { ApiError } from "../../utils/apiError";

let mockFetchJSON = jest.fn();
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const ref = (revision: string): DocumentRef => ({ project_id: "p", corpus_id: "c", document_id: "a/b",
  revision, text_sha256: revision.padEnd(64, "0") });
const view = (revision: string, text: string, canEdit = true): SourceView => ({
  revision: { document: ref(revision), parent: null, author_id: "editor", reason: "source", created_at: "2026-09-28",
    origin: "manual", sections: [text] },
  current: ref(revision), original: ref("r1"), can_edit: canEdit, activated: true,
  derivative_recipes: [{ kind: "lines", version: "1", label: "Lines", description: "Split lines" }],
});
const proposal: SegmentationProposal = {
  name: "rows", revision: "d1", source: ref("r1"), recipe_kind: "lines", recipe_version: "1",
  segments: [
    { reference: { document: ref("r1"), segment_id: "line-1", start: 0, end: 7 },
      text: "😀 Alpha", text_sha256: "a".repeat(64) },
    { reference: { document: ref("r1"), segment_id: "line-2", start: 9, end: 13 },
      text: "Beta", text_sha256: "b".repeat(64) },
  ],
};
const stored: StoredDerivative = { derivative: { ...proposal, reviewed_by: "editor", review_reason: "Checked lines",
  reviewed_at: "2026-09-28" }, current_source: true };
const { segments: fullSegments, ...summaryFields } = stored.derivative;
const summary: StoredDerivativeSummary = { derivative: { ...summaryFields, segment_count: fullSegments.length },
  current_source: true };

function open() { fireEvent.click(screen.getByText("sourceDerivatives.title")); }

test("previews server-advertised segments, reviews and saves exact parent spans", async () => {
  let saved = false;
  mockFetchJSON = jest.fn(async (url: string, init?: RequestInit) => {
    if (url.includes("/api/corpus/derivatives/preview")) return { proposal, current: ref("r1") };
    if (url.includes("/api/corpus/derivatives?") && init?.method !== "POST")
      return { items: saved ? [summary] : [] };
    if (url.endsWith("/api/corpus/derivatives") && init?.method === "POST") { saved = true; return stored; }
    if (url.includes("/api/corpus/derivative?")) return stored;
    throw new Error(url);
  });
  render(<SourceDerivativePanel documentId="a/b" currentView={view("r1", "😀 Alpha\r\nBeta")}
    onRefreshSource={jest.fn()} />);
  open();
  await screen.findByText("sourceDerivatives.none");
  fireEvent.change(screen.getByLabelText("sourceDerivatives.name"), { target: { value: "rows" } });
  fireEvent.click(screen.getByText("sourceDerivatives.preview"));
  expect(await screen.findByText("😀 Alpha")).toBeInTheDocument();
  expect(screen.getByText("Beta")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("sourceDerivatives.reason"), { target: { value: "Checked lines" } });
  fireEvent.click(screen.getByText("sourceDerivatives.save"));
  expect(await screen.findByText("sourceDerivatives.saved")).toBeInTheDocument();
  const previewBody = JSON.parse(mockFetchJSON.mock.calls.find(([url]) =>
    String(url).includes("/api/corpus/derivatives/preview"))[1].body);
  const saveBody = JSON.parse(mockFetchJSON.mock.calls.find(([url, init]) =>
    String(url).endsWith("/api/corpus/derivatives") && init.method === "POST")[1].body);
  expect(previewBody).toMatchObject({ document_id: "a/b", expected_revision: "r1", name: "rows",
    recipe_kind: "lines", recipe_version: "1" });
  expect(saveBody).toMatchObject({ ...previewBody, reason: "Checked lines" });
  await waitFor(() => expect(screen.getByText(/rows.*sourceDerivatives.current/)).toBeInTheDocument());
});

test("a correction makes saved segments stale while detail keeps its pinned text", async () => {
  mockFetchJSON = jest.fn(async (url: string) => {
    if (url.includes("/api/corpus/derivatives?")) return { items: [summary] };
    if (url.includes("/api/corpus/derivative?")) return stored;
    throw new Error(url);
  });
  render(<SourceDerivativePanel documentId="a/b" currentView={view("r2", "Corrected\r\nBeta")}
    onRefreshSource={jest.fn()} />);
  open();
  fireEvent.click(await screen.findByText(/rows.*sourceDerivatives.stale/));
  expect(await screen.findByText("😀 Alpha")).toBeInTheDocument();
  expect(mockFetchJSON.mock.calls.some(([url]) => String(url).includes("/api/corpus/source?"))).toBe(false);
});

test("a source change invalidates a preview before save", async () => {
  mockFetchJSON = jest.fn(async (url: string) => {
    if (url.includes("/api/corpus/derivatives/preview")) return { proposal, current: ref("r1") };
    if (url.includes("/api/corpus/derivatives?")) return { items: [] };
    throw new Error(url);
  });
  const renderPanel = (revision: string, text: string) => <SourceDerivativePanel documentId="a/b"
    currentView={view(revision, text)} onRefreshSource={jest.fn()} />;
  const rendered = render(renderPanel("r1", "😀 Alpha\r\nBeta"));
  open();
  await screen.findByText("sourceDerivatives.none");
  fireEvent.change(screen.getByLabelText("sourceDerivatives.name"), { target: { value: "rows" } });
  fireEvent.click(screen.getByText("sourceDerivatives.preview"));
  await screen.findByText("😀 Alpha");
  rendered.rerender(renderPanel("r2", "Corrected\r\nBeta"));
  expect(screen.getByText("sourceDerivatives.previewStale")).toBeInTheDocument();
  expect(screen.queryByText("sourceDerivatives.save")).not.toBeInTheDocument();
});

test("read-only source can inspect saved segments but cannot prepare new ones", async () => {
  mockFetchJSON = jest.fn(async (url: string) => {
    if (url.includes("/api/corpus/derivatives?")) return { items: [summary] };
    if (url.includes("/api/corpus/derivative?")) return stored;
    throw new Error(url);
  });
  render(<SourceDerivativePanel documentId="a/b" currentView={view("r1", "😀 Alpha\r\nBeta", false)}
    onRefreshSource={jest.fn()} />);
  open();
  fireEvent.click(await screen.findByText(/rows.*sourceDerivatives.current/));
  expect(await screen.findByText("😀 Alpha")).toBeInTheDocument();
  expect(screen.queryByLabelText("sourceDerivatives.name")).not.toBeInTheDocument();
});

test("a stale source preview keeps the name and refreshes the source status", async () => {
  const refresh = jest.fn();
  mockFetchJSON = jest.fn(async (url: string) => {
    if (url.includes("/api/corpus/derivatives?")) return { items: [] };
    if (url.includes("/api/corpus/derivatives/preview"))
      throw new ApiError("source moved", 409, "", "application/json");
    throw new Error(url);
  });
  render(<SourceDerivativePanel documentId="a/b" currentView={view("r1", "😀 Alpha\r\nBeta")}
    onRefreshSource={refresh} />);
  open();
  await screen.findByText("sourceDerivatives.none");
  fireEvent.change(screen.getByLabelText("sourceDerivatives.name"), { target: { value: "rows" } });
  fireEvent.click(screen.getByText("sourceDerivatives.preview"));
  expect(await screen.findByRole("alert")).toHaveTextContent("source moved");
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(screen.getByLabelText("sourceDerivatives.name")).toHaveValue("rows");
  expect(screen.queryByText("sourceDerivatives.save")).not.toBeInTheDocument();
});

test("saved history remains readable when the current source is unavailable", async () => {
  mockFetchJSON = jest.fn(async (url: string) => {
    if (url.includes("/api/corpus/derivatives?")) return { items: [{ ...summary, current_source: false }] };
    if (url.includes("/api/corpus/derivative?")) return { ...stored, current_source: false };
    throw new Error(url);
  });
  render(<SourceDerivativePanel documentId="a/b" currentView={null}
    onRefreshSource={jest.fn()} />);
  open();
  fireEvent.click(await screen.findByText(/rows.*sourceDerivatives.sourceUnavailable/));
  expect(await screen.findByText("😀 Alpha")).toBeInTheDocument();
  expect(screen.queryByLabelText("sourceDerivatives.name")).not.toBeInTheDocument();
});

test("older saved summaries remain reachable through the server cursor", async () => {
  const older: StoredDerivativeSummary = { derivative: { ...summary.derivative, name: "earlier", revision: "d0",
    source: ref("r0") }, current_source: false };
  mockFetchJSON = jest.fn(async (url: string) => {
    if (url.includes("/api/corpus/derivatives?")) return url.includes("before=cursor%2Fone")
      ? { items: [older], next_before: null }
      : { items: [summary], next_before: "cursor/one" };
    throw new Error(url);
  });
  render(<SourceDerivativePanel documentId="a/b" currentView={view("r1", "😀 Alpha\r\nBeta")}
    onRefreshSource={jest.fn()} />);
  open();
  expect(await screen.findByText("sourceDerivatives.loadOlder")).toBeInTheDocument();
  fireEvent.click(screen.getByText("sourceDerivatives.loadOlder"));
  expect(await screen.findByText(/earlier.*sourceDerivatives.stale/)).toBeInTheDocument();
  expect(screen.getByText(/rows.*sourceDerivatives.current/)).toBeInTheDocument();
  expect(mockFetchJSON.mock.calls.some(([url]) => String(url).includes("before=cursor%2Fone"))).toBe(true);
});
