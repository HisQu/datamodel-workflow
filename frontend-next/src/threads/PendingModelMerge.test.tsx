import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import { json, mockHttp, renderWithQueries } from "../sources/testFixtures";
import { projection } from "../ontology/modelReview.testSupport";
import { deferredResponse, mergeReady } from "../ontology/modelMerge.testSupport";
import { pendingNode, reviewStep, target, thread } from "./threadFixtures.testSupport";
import PendingHumanInput from "./PendingHumanInput";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const editNode = { ...pendingNode, id: "edit-model", kind: "edit", output_type: "edit" };
const editStep = { ...reviewStep, kind: "edit", output: "edit" };

test.each(['ctrl', 'middle'])('human model edit forwards %s entity navigation with its frozen authority and preserves authored input', async mode => {
  HTMLElement.prototype.scrollIntoView = vi.fn();
  const data = projection(target.reference);
  const iri = data.rows[0].source.iri;
  data.snippet.entities.classes = [{ iri, type: 'classes', label: [{ value: 'Exact candidate class' }], definition: [], children: [], parents: [], domain: [], range: [] }];
  const requests = mockHttp(request => { expect(new URL(request.url).pathname).toBe('/api/results/model-review'); return json(data); });
  const open = vi.fn();
  renderWithQueries(<PendingHumanInput thread={thread} node={editNode} step={editStep} accountId='owner' target={target}
    onSaved={vi.fn(async () => {})} onRefresh={vi.fn(async () => {})} onOpenOntology={open} />);
  const link = await screen.findByRole('button', { name: 'Exact candidate class' });
  const authored = (screen.getByLabelText('Authored result') as HTMLTextAreaElement).value;
  if (mode === 'middle') fireEvent(link, new MouseEvent('auxclick', { button: 1, bubbles: true }));
  else fireEvent.click(link, { ctrlKey: true });
  expect(open).toHaveBeenCalledWith({ view: 'ontology', result_reference: target.reference, release_sha256: data.snapshot.closure_sha256, term_iri: iri },
    expect.objectContaining(mode === 'middle' ? { button: 1 } : { ctrlKey: true }));
  expect(screen.getByLabelText('Authored result')).toHaveValue(authored);
  expect(requests).toHaveLength(1);
});

test("using a merge proposal only fills the edit draft; explicit reason and ordinary submission produce the sole write", async () => {
  const ready = mergeReady(target.reference);
  const writes: unknown[] = [];
  mockHttp(async request => {
    const path = new URL(request.url).pathname;
    if (path === "/api/results/model-review") return json(projection(target.reference));
    if (path === "/api/results/model-review/preview") return json(ready);
    expect(path).toBe("/api/runs/thread/human-input");
    writes.push(await request.json());
    return json({ ...thread, revision: 8 });
  });
  const saved = vi.fn(async () => {});
  renderWithQueries(<PendingHumanInput thread={thread} node={editNode} step={editStep} accountId="owner"
    target={target} onSaved={saved} onRefresh={vi.fn(async () => {})} />);
  fireEvent.change(await screen.findByRole("combobox", { name: "Decision" }), { target: { value: "merge" } });
  fireEvent.click(screen.getByRole("button", { name: "Preview decisions" }));
  fireEvent.click(await screen.findByRole("button", { name: "Use proposal" }));
  expect(JSON.parse((screen.getByLabelText("Authored result") as HTMLTextAreaElement).value)).toEqual(ready.proposal);
  expect(writes).toEqual([]);
  expect(screen.getByRole("button", { name: "Submit edit for checking" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Reviewed this mapping against the original source" } });
  fireEvent.click(screen.getByRole("button", { name: "Submit edit for checking" }));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  expect(writes).toEqual([{ expected_revision: 7, input: { actor_id: "owner", step_id: "edit-model",
    reason: "Reviewed this mapping against the original source", payload: ready.proposal } }]);
});

test("a review step with a model target never mounts merge controls or requests a preview", () => {
  const requests = mockHttp(() => { throw new Error("Review decisions do not read or merge a model"); });
  renderWithQueries(<PendingHumanInput thread={thread} node={pendingNode} step={reviewStep} accountId="owner"
    target={target} onSaved={vi.fn(async () => {})} onRefresh={vi.fn(async () => {})} />);
  expect(screen.queryByRole("region", { name: "Prepare a model merge draft" })).not.toBeInTheDocument();
  expect(requests).toHaveLength(0);
});

test("an edit target change resets its authored draft and suppresses a late old human submission callback", async () => {
  const pending = deferredResponse();
  let submitted = false;
  mockHttp(async request => {
    if (new URL(request.url).pathname === "/api/results/model-review") {
      const body = await request.json() as { reference: typeof target.reference };
      return json(projection(body.reference));
    }
    submitted = true; return pending.promise;
  });
  const saved = vi.fn(async () => {});
  const refresh = vi.fn(async () => {});
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const ui = (selected = target) => <QueryClientProvider client={queries}><PendingHumanInput thread={thread} node={editNode} step={editStep}
    accountId="owner" target={selected} onSaved={saved} onRefresh={refresh} /></QueryClientProvider>;
  const view = render(ui());
  fireEvent.change(screen.getByLabelText("Authored result"), { target: { value: JSON.stringify({ ...target.payload, summary: "Old private unsaved draft" }) } });
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Original edit" } });
  fireEvent.click(screen.getByRole("button", { name: "Submit edit for checking" }));
  await waitFor(() => expect(submitted).toBe(true));
  const next = { ...target, reference: { ...target.reference, origin: { ...target.reference.origin!, item_id: "next" } },
    payload: { ...target.payload, summary: "Next exact draft" } };
  // Keep the same query provider while replacing the exact pending target.
  view.rerender(ui(next));
  expect(screen.getByLabelText("Authored result")).toHaveValue(JSON.stringify(next.payload, null, 2));
  expect(screen.getByLabelText("Reason")).toHaveValue("");
  await act(async () => { pending.resolve(json({ ...thread, revision: 8 })); await pending.promise; });
  expect(saved).not.toHaveBeenCalled();
  expect(refresh).not.toHaveBeenCalled();
});
