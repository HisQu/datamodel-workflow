import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import type { components } from "../api/schema.generated";
import { documentView, json, layer, mockHttp, reference, renderWithQueries } from "../sources/testFixtures";
import { recording, target, thread } from "./threadFixtures.testSupport";
import ThreadModelComparison from "./ThreadModelComparison";
import { currentAcceptedModels } from "./threadModelComparisonEvidence";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
const accepted: components["schemas"]["AcceptedDocumentResult"] = { ...layer, result_type: "model", branch: thread.branch,
  receipt: { actor_id: "owner", operation_id: "actual-accepted-operation", target: { ...target.reference, origin: { ...target.reference.origin!, item_id: "accepted-item", attempt_id: "older-model-run" } } },
  result: { ...target, reference: { ...target.reference, origin: { ...target.reference.origin!, item_id: "accepted-item", attempt_id: "older-model-run" } }, payload: { ...target.payload, summary: "Previously accepted model" } } };
const withDocument = { ...recording, prepared: { ...recording.prepared, documents: [{ document: reference, text: "Exact source", source_id: "source", segments: [] }] } };

test("explicit accepted comparison uses neutral source discovery and exact receipt-backed reference including origin", async () => {
  const queries: URL[] = []; const comparisonBodies: unknown[] = [];
  mockHttp(async request => {
    const url = new URL(request.url); queries.push(url);
    if (url.pathname === "/api/corpus/documents") return json(documentView());
    if (url.pathname.endsWith("/opaque-key/results")) return json({ ...documentView().results, items: [accepted] });
    if (url.pathname === "/api/results/model-review") {
      comparisonBodies.push(await request.json());
      return json({ status: "unavailable", reason: "private_context", reference: target.reference, proposal: target.payload, report: target.report, check_evidence: null,
        comparison: { reference: accepted.result.reference, proposal: accepted.result.payload, authority: "accepted_result", acceptance: accepted.receipt } });
    }
    throw new Error(`Unexpected request ${request.url}`);
  });
  const onOpen = vi.fn();
  renderWithQueries(<ThreadModelComparison thread={thread} recording={withDocument} accountId="owner" onOpenReference={onOpen} />);
  expect(queries).toHaveLength(0);
  const details = screen.getByText("Compare with a current accepted model").closest("details")!;
  details.open = true; fireEvent(details, new Event("toggle"));
  fireEvent.change(await screen.findByLabelText("Recorded model to compare"), { target: { value: JSON.stringify(target.reference) } });
  await screen.findByRole("option", { name: /Previously accepted model/ });
  expect(comparisonBodies).toHaveLength(0);
  fireEvent.change(screen.getByLabelText("Current accepted model"), { target: { value: JSON.stringify(accepted.result.reference) } });
  await waitFor(() => expect(comparisonBodies).toEqual([{ reference: target.reference, comparison: accepted.result.reference }]));
  expect(accepted.result.reference.sha256).toBe(target.reference.sha256);
  expect(await screen.findByText("Comparison with a recorded accepted result")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Open exact version" }));
  expect(onOpen).toHaveBeenCalledWith(accepted.result.reference);
  const discovery = queries.find(url => url.pathname === "/api/corpus/documents")!;
  expect(discovery.searchParams.get("document_id")).toBe(reference.document_id);
  expect(discovery.searchParams.has("revision")).toBe(false);
  const results = queries.find(url => url.pathname.endsWith("/results"))!;
  expect(results.searchParams.get("type")).toBe("model");
  expect(results.searchParams.get("branch")).toBe(thread.branch);
});

test("paginates actual current accepted slots and omits historical rows", async () => {
  const cursors: (string | null)[] = [];
  mockHttp(request => {
    const url = new URL(request.url);
    if (url.pathname === "/api/corpus/documents") return json(documentView());
    cursors.push(url.searchParams.get("after"));
    return json({ ...documentView().results, items: url.searchParams.has("after") ? [accepted] : [{ ...accepted, current_acceptance: false }], next_after: url.searchParams.has("after") ? null : "opaque-cursor" });
  });
  expect(await currentAcceptedModels([reference], thread.branch, "owner", new AbortController().signal)).toEqual([accepted]);
  expect(cursors).toEqual([null, "opaque-cursor"]);
});

test("rejects mismatched receipt origins and source discovery without opening a comparison", async () => {
  mockHttp(request => new URL(request.url).pathname === "/api/corpus/documents" ? json(documentView()) : json({ ...documentView().results,
    items: [{ ...accepted, receipt: { ...accepted.receipt, target: target.reference } }] }));
  await expect(currentAcceptedModels([reference], thread.branch, "owner", new AbortController().signal)).rejects.toThrow("exact acceptance receipt");
  const calls = mockHttp(() => json({ ...documentView(), source: { ...documentView().source, revision: { ...documentView().source.revision, document: { ...reference, document_id: "another-document" } } } }));
  await expect(currentAcceptedModels([reference], thread.branch, "owner", new AbortController().signal)).rejects.toThrow("requested document");
  expect(calls).toHaveLength(1);
});

test("a technical pass with no current acceptance offers no comparison", async () => {
  mockHttp(request => new URL(request.url).pathname === "/api/corpus/documents" ? json(documentView()) : json({ ...documentView().results, items: [] }));
  renderWithQueries(<ThreadModelComparison thread={thread} recording={withDocument} accountId="owner" onOpenReference={vi.fn()} />);
  const details = screen.getByText("Compare with a current accepted model").closest("details")!;
  details.open = true; fireEvent(details, new Event("toggle"));
  fireEvent.change(await screen.findByLabelText("Recorded model to compare"), { target: { value: JSON.stringify(target.reference) } });
  expect(await screen.findByText("No current accepted model is available for these documents on this branch.")).toBeInTheDocument();
  expect(screen.queryByLabelText("Current accepted model")).not.toBeInTheDocument();
});
