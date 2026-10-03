import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import type { components } from "../api/schema.generated";
import { json, mockHttp } from "../sources/testFixtures";
import { projection, reference } from "./modelReview.testSupport";
import { deferredResponse, mergeReady } from "./modelMerge.testSupport";
import ModelMergeEditor from "./ModelMergeEditor";
import type { ModelMergeEditorProps } from "./ModelMergeEditor";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

function mount(overrides: Partial<ModelMergeEditorProps> = {}) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } } });
  const props: ModelMergeEditorProps = { reference, accountId: "owner", scopeKey: "run:edit", onUseProposal: vi.fn(), ...overrides };
  const ui = (next = props) => <QueryClientProvider client={queries}><ModelMergeEditor {...next} /></QueryClientProvider>;
  return { ...render(ui()), props, ui };
}

async function choose(operation = "add") {
  fireEvent.change(await screen.findByRole("combobox", { name: "Decision" }), { target: { value: operation } });
}

test("exact package decisions preview an unchecked draft and only explicitly copy local authored input", async () => {
  const ready = mergeReady();
  const requests = mockHttp(async request => {
    const path = new URL(request.url).pathname;
    if (path === "/api/results/model-review") return json(projection());
    expect(path).toBe("/api/results/model-review/preview");
    expect(await request.json()).toEqual({ reference, expected_review_sha256: projection().review_sha256,
      decisions: [{ source_iri: projection().rows[0].source.iri, operation: "add", target_document: "core.ttl" }] });
    return json(ready);
  });
  const view = mount();
  await choose();
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  expect(await screen.findByText("Draft prepared for editing; it has not been checked or accepted.")).toBeVisible();
  expect(screen.getByText("ABox transformation removed 2 triples and 1 subjects.")).toBeVisible();
  expect(screen.getByText("urn:dropped")).toBeVisible();
  expect(screen.getByText(/ABox transformation was skipped/)).toBeVisible();
  expect(within(screen.getByRole("region", { name: "Original saved result checks" })).getByText("Recorded technical checks passed.")).toBeVisible();
  expect(view.props.onUseProposal).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Use proposal" }));
  expect(view.props.onUseProposal).toHaveBeenCalledExactlyOnceWith(ready.proposal);
  expect(requests).toHaveLength(2);
});

test("conflicts remain visible and cannot supply an authored proposal", async () => {
  const ready = mergeReady();
  const response: components["schemas"]["ModelMergeConflicts"] = {
    status: "conflicts", reference, review_sha256: ready.review_sha256, patch: ready.patch,
    conflicts: [{ conflict_id: "conflict", kind: "retained_reference", blocking: true,
      message: "Retained statement still uses the rejected term", unresolved_iri: "urn:old",
      affected_triples: [{ subject: "urn:s", predicate: "urn:p", object: "urn:old" }], resolution_options: ["Revise this decision"] }],
  };
  mockHttp(request => json(new URL(request.url).pathname.endsWith("/preview") ? response : projection()));
  const view = mount();
  await choose("reject");
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  expect(await screen.findByText(/Retained statement still uses/)).toBeVisible();
  expect(screen.getByText("urn:s urn:p urn:old")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Use proposal" })).not.toBeInTheDocument();
  expect(view.props.onUseProposal).not.toHaveBeenCalled();
});

test("changing decisions invalidates a ready preview and rejects a late reply even after returning to the same choice", async () => {
  const pending = deferredResponse();
  let previews = 0;
  mockHttp(request => {
    if (!new URL(request.url).pathname.endsWith("/preview")) return json(projection());
    previews += 1;
    return previews === 1 ? json(mergeReady()) : pending.promise;
  });
  const view = mount();
  await choose();
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  await screen.findByRole("button", { name: "Use proposal" });
  await choose("reject");
  expect(screen.queryByRole("button", { name: "Use proposal" })).not.toBeInTheDocument();
  await choose();
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  await waitFor(() => expect(previews).toBe(2));
  await choose("reject");
  await choose();
  await act(async () => { pending.resolve(json(mergeReady())); await pending.promise; });
  expect(screen.queryByRole("button", { name: "Use proposal" })).not.toBeInTheDocument();
  expect(view.props.onUseProposal).not.toHaveBeenCalled();
});

test.each(["account", "scope", "reference", "disabled"])("late preview cannot cross a changed %s", async change => {
  const pending = deferredResponse();
  let started = false;
  mockHttp(async request => {
    if (new URL(request.url).pathname.endsWith("/preview")) { started = true; return pending.promise; }
    const body = await request.json() as components["schemas"]["ModelReviewRequest"];
    return json(projection(body.reference));
  });
  const view = mount();
  await choose();
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  await waitFor(() => expect(started).toBe(true));
  const next = { ...view.props,
    ...(change === "account" ? { accountId: "other" } : change === "scope" ? { scopeKey: "another-run:edit" }
      : change === "disabled" ? { disabled: true } : { reference: { ...reference, origin: { ...reference.origin!, item_id: "other" } } }) };
  view.rerender(view.ui(next));
  await act(async () => { pending.resolve(json(mergeReady())); await pending.promise; });
  expect(screen.queryByRole("button", { name: "Use proposal" })).not.toBeInTheDocument();
  expect(view.props.onUseProposal).not.toHaveBeenCalled();
});

test.each(["origin", "digest"])("a preview with a mismatched %s cannot be copied", async mismatch => {
  mockHttp(request => json(new URL(request.url).pathname.endsWith("/preview")
    ? { ...mergeReady(), ...(mismatch === "digest" ? { review_sha256: "9".repeat(64) }
      : { reference: { ...reference, origin: { ...reference.origin!, item_id: "another-item" } } }) } : projection()));
  const view = mount();
  await choose();
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("does not match the selected exact result");
  expect(screen.queryByRole("button", { name: "Use proposal" })).not.toBeInTheDocument();
  expect(view.props.onUseProposal).not.toHaveBeenCalled();
});
