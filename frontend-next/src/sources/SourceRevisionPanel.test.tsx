import { afterEach, expect, test, vi } from "vitest";
import { fireEvent, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { components } from "../api/schema.generated";
import DocumentSelection from "./DocumentSelection";
import SourceRevisionPanel from "./SourceRevisionPanel";
import { json, mockHttp, reference, renderWithQueries, sourceReads, sourceView } from "./testFixtures";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
afterEach(() => vi.unstubAllGlobals());

test("correction requires reason and preview; retries use the same operation and exact CAS revision", async () => {
  const user = userEvent.setup();
  const writes: components["schemas"]["SourceSave"][] = [];
  const previews: components["schemas"]["SourceEdit"][] = [];
  const changed = { ...reference, revision: "source:2", text_sha256: "b".repeat(64) };
  mockHttp(async request => {
    const url = new URL(request.url);
    if (request.method === "GET") return sourceReads(url) ?? json({ detail: "Not found" }, 404);
    if (url.pathname === "/api/corpus/preview") {
      previews.push(await request.json());
      return json({ current: reference, diff: "-Alice\n+Alicia" });
    }
    if (url.pathname === "/api/corpus/revisions") {
      writes.push(await request.json());
      return writes.length === 1 ? json({ detail: "Temporary save failure" }, 503)
        : json({ ...sourceView, current: changed, revision: { ...sourceView.revision, document: changed } });
    }
    return json({ detail: "Unexpected test request" }, 404);
  });
  const open = vi.fn();
  renderWithQueries(<SourceRevisionPanel reference={reference} onOpenReference={open} />);
  const text = await screen.findByRole("textbox", { name: "Segment 1" });
  fireEvent.change(text, { target: { value: "😀 Alicia\nsecond" } });
  expect(screen.getByRole("button", { name: "Preview correction" })).toBeDisabled();
  await user.type(screen.getByLabelText("Reason for correction"), "Correct the fictional name");
  expect(screen.getByRole("button", { name: "Save source revision" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Preview correction" }));
  await screen.findByLabelText("Correction preview");
  expect(previews[0]).toEqual({ document_id: reference.document_id, expected_revision: reference.revision,
    sections: ["😀 Alicia\r\nsecond"], reason: "Correct the fictional name" });
  await user.click(screen.getByRole("button", { name: "Save source revision" }));
  await screen.findByText("Temporary save failure");
  await user.click(screen.getByRole("button", { name: "Save source revision" }));
  await waitFor(() => expect(open).toHaveBeenCalledWith(changed));
  expect(writes).toHaveLength(2);
  expect(writes[0].operation_id).toBeTruthy();
  expect(writes[1]).toEqual(writes[0]);
});

test("a CAS conflict keeps the correction visible and opens the actual current reference", async () => {
  const user = userEvent.setup();
  const latest = { ...reference, revision: "concurrent:2", text_sha256: "b".repeat(64) };
  let conflict = false;
  mockHttp(request => {
    const url = new URL(request.url);
    if (url.pathname === "/api/corpus/source") return json({ ...sourceView,
      current: conflict ? latest : reference });
    if (url.pathname === "/api/corpus/preview") {
      conflict = true;
      return json({ detail: { message: "Source changed", current: latest } }, 409);
    }
    return sourceReads(url) ?? json({ detail: "Not found" }, 404);
  });
  const open = vi.fn();
  renderWithQueries(<SourceRevisionPanel reference={reference} onOpenReference={open} />);
  const text = await screen.findByRole("textbox", { name: "Segment 1" });
  await user.clear(text); await user.type(text, "Changed draft");
  await user.type(screen.getByLabelText("Reason for correction"), "Check source");
  await user.click(screen.getByRole("button", { name: "Preview correction" }));
  await screen.findByText(/Your unsaved correction is kept against this revision/);
  expect(text).toHaveValue("Changed draft");
  expect(screen.getByRole("button", { name: "Save source revision" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Current source" }));
  expect(open).toHaveBeenCalledWith(latest);
});

test("source history links use the literal exact document reference", async () => {
  const user = userEvent.setup();
  mockHttp(request => sourceReads(new URL(request.url)) ?? json({ detail: "Not found" }, 404));
  const open = vi.fn();
  renderWithQueries(<SourceRevisionPanel reference={reference} onOpenReference={open} />);
  await user.click(await screen.findByRole("button", { name: reference.revision }));
  expect(open).toHaveBeenCalledWith(reference);
});

test("document search returns neutral exact references and manual selection stays controlled", async () => {
  const user = userEvent.setup();
  const requests = mockHttp(() => json({ items: [{ current: reference,
    document_id: reference.document_id, preview: "Fictional notebook" }], next_after: null } satisfies components["schemas"]["CorpusRecordPage"]));
  const select = vi.fn();
  renderWithQueries(<DocumentSelection corpusId="notebooks" onSelect={select} />);
  await user.click(await screen.findByRole("button", { name: reference.document_id }));
  expect(select).toHaveBeenCalledWith(reference);
  await user.type(screen.getByLabelText("Search documents"), "Notebook/ä");
  await user.click(screen.getByRole("button", { name: "Search" }));
  await waitFor(() => expect(requests.some(request => new URL(request.url).searchParams.get("q") === "Notebook/ä")).toBe(true));
  await user.type(screen.getByLabelText("Document ID"), "Letters/non-RG: A");
  await user.click(screen.getByRole("button", { name: "Open document" }));
  expect(select).toHaveBeenCalledWith({ corpus_id: "notebooks", document_id: "Letters/non-RG: A" });
});

test("a foreign exact source reference cannot trigger history or derivative reads", async () => {
  const requests = mockHttp(() => json(sourceView));
  renderWithQueries(<SourceRevisionPanel reference={{ ...reference, project_id: "foreign" }} onOpenReference={vi.fn()} />);
  await screen.findByRole("alert");
  expect(requests).toHaveLength(1);
  expect(screen.queryByText("Revision history")).not.toBeInTheDocument();
});

test("derivatives preview the installed recipe and inspect the actual saved revision", async () => {
  const user = userEvent.setup();
  const proposal: components["schemas"]["SegmentationProposal"] = {
    name: "Study lines", revision: "derivative:1", source: reference, recipe_kind: "lines", recipe_version: "1",
    segments: [{ reference: { document: reference, segment_id: "line:1", start: 0, end: 7 },
      text: "😀 Alice", text_sha256: "d".repeat(64) }],
  };
  const reviewed: components["schemas"]["DerivativeView"] = { current_source: true,
    derivative: { ...proposal, reviewed_at: "2026-10-03T00:00:00Z", reviewed_by: "owner", review_reason: "Checked lines" } };
  const previews: components["schemas"]["DerivativeRequest"][] = [];
  const saves: components["schemas"]["DerivativeSave"][] = [];
  mockHttp(async request => {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname.endsWith("/preview")) {
      previews.push(await request.json());
      return json({ current: reference, proposal } satisfies components["schemas"]["DerivativePreview"]);
    }
    if (request.method === "POST" && url.pathname === "/api/corpus/derivatives") {
      saves.push(await request.json()); return json(reviewed, 201);
    }
    if (url.pathname === "/api/corpus/derivative") {
      expect(url.searchParams.get("revision")).toBe(proposal.revision);
      return json(reviewed);
    }
    return sourceReads(url) ?? json({ detail: "Not found" }, 404);
  });
  const open = vi.fn();
  renderWithQueries(<SourceRevisionPanel reference={reference} onOpenReference={open} />);
  await user.type(await screen.findByLabelText("Derivative name"), "Study lines");
  await user.type(screen.getByLabelText("Review reason"), "Checked lines");
  expect(screen.getByRole("button", { name: "Save reviewed derivative" })).toBeDisabled();
  await user.click(screen.getByRole("button", { name: "Preview derivative" }));
  await waitFor(() => expect(screen.getByRole("button", { name: "Save reviewed derivative" })).toBeEnabled());
  await user.click(screen.getByRole("button", { name: "Save reviewed derivative" }));
  await user.click(await screen.findByRole("button", { name: "Open exact derivative source" }));
  expect(open).toHaveBeenCalledWith(reference);
  expect(previews[0]).toEqual({ document_id: reference.document_id, expected_revision: reference.revision,
    name: "Study lines", recipe_kind: "lines", recipe_version: "1" });
  expect(saves[0]).toEqual({ ...previews[0], reason: "Checked lines" });
});
