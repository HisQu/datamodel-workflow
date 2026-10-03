import { createElement, type ReactElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { vi } from "vitest";
import type { components } from "../api/schema.generated";

export const reference: components["schemas"]["DocumentRef"] = {
  project_id: "project", corpus_id: "notebooks", document_id: "Notebook/ä: page 7",
  revision: "source:1", text_sha256: "a".repeat(64),
};
export const sourceView: components["schemas"]["SourceView"] = {
  revision: { document: reference, sections: ["😀 Alice\r\nsecond"], parent: null,
    author_id: "curator", reason: "Fictional import", created_at: "2026-10-03T00:00:00Z", origin: "import" },
  current: reference, original: reference, can_edit: true, activated: true,
  derivative_recipes: [{ kind: "lines", version: "1", label: "Lines", description: "Exact line segments" }],
};
const artifact: components["schemas"]["ArtifactRef"] = {
  kind: "annotations", producer_id: "annotate", sha256: "c".repeat(64),
  origin: { attempt_id: "producer-run", item_id: "annotation-item", stage_id: "annotate",
    sha256: "c".repeat(64), thread_id: "producer-thread" },
};
export const layer: components["schemas"]["AcceptedDocumentResult"] = {
  accepted_revision: 1, branch: "branch:example", current_acceptance: true, documents: [reference],
  matches_selected_revision: true, snapshot_sha256: "b".repeat(64), result_type: "annotations",
  provenance: { acceptance_run_id: "accept-run", acceptance_thread_id: "accept-thread",
    producer: artifact.origin ?? null, lineage_path: "/api/results/lineage" },
  receipt: { actor_id: "owner", operation_id: "accept-operation", target: artifact },
  result: { reference: artifact,
    report: { valid: true, issues: [] }, payload: {
      header: [{ type: "Person", value: "Alice", start: 2, end: 7 }], subentries: [],
    } },
};

export function documentView(items = [layer]): components["schemas"]["DocumentView"] {
  return { source: { document_key: "opaque-key", revision: sourceView.revision,
    current: reference, original: reference }, results: {
      document_key: "opaque-key", selected: reference, items, next_after: null,
    } };
}

export function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

export function mockHttp(handler: (request: Request) => Promise<Response> | Response) {
  const requests: Request[] = [];
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(input, init);
    requests.push(request.clone());
    return handler(request);
  }));
  return requests;
}

export function renderWithQueries(ui: ReactElement) {
  const client = new QueryClient({ defaultOptions: {
    queries: { retry: false, gcTime: 0 }, mutations: { retry: false },
  } });
  return render(createElement(QueryClientProvider, { client }, ui));
}

export function sourceReads(url: URL): Response | undefined {
  if (url.pathname === "/api/corpus/source") return json(sourceView);
  if (url.pathname === "/api/corpus/history") return json({ items: [{
    ...sourceView.revision, sequence: 1,
  }], next_before: null } satisfies components["schemas"]["SourceHistory"]);
  if (url.pathname === "/api/corpus/derivatives")
    return json({ items: [], next_before: null } satisfies components["schemas"]["DerivativePage"]);
  return undefined;
}
