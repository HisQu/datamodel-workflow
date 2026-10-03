import { act, cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, test, vi } from "vitest";
import type { components } from "../api/schema.generated";
import { json, mockHttp } from "../sources/testFixtures";
import { setUiLanguage } from "../i18n";
import { reference, projection } from "./modelReview.testSupport";
import ModelReview from "./ModelReview";
import type { ModelReviewProps } from "./ModelReview";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));

type Ref = components["schemas"]["ArtifactRef"];

function mount(ref = reference, accountId = "owner", comparison?: Ref, onOpenOntology?: ModelReviewProps["onOpenOntology"]) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const ui = (selected: Ref, account = accountId) => <QueryClientProvider client={queries}><ModelReview reference={selected} accountId={account} comparison={comparison} onOpenOntology={onOpenOntology} /></QueryClientProvider>;
  return { ...render(ui(ref)), ui, queries };
}

afterEach(async () => { cleanup(); vi.unstubAllGlobals(); await setUiLanguage("en"); });

test("canonical review shows frozen files, questions, patches and read-only matcher facts", async () => {
  const requests = mockHttp(request => {
    expect(new URL(request.url).pathname).toBe("/api/results/model-review");
    return json(projection());
  });
  mount();
  expect(await screen.findByText("Exact frozen model")).toBeVisible();
  expect(screen.getByText("Who is named?")).toBeVisible();
  expect(screen.getByText("Actual additions")).toBeInTheDocument();
  expect(screen.getByText(/imports\/foundation.ttl — Read-only context/)).toBeVisible();
  const matches = screen.getByRole("region", { name: "Matching suggestions" });
  expect(within(matches).getByText("Reviewer choice required")).toBeVisible();
  expect(within(matches).queryByRole("combobox")).not.toBeInTheDocument();
  expect(within(matches).queryByRole("button")).not.toBeInTheDocument();
  expect(screen.queryByText("Accepted by owner")).not.toBeInTheDocument();
  expect(requests).toHaveLength(1);
  expect(await requests[0].json()).toEqual({ reference });
});

test("private enrichment remains a readable model without history or invented context", async () => {
  const data: components["schemas"]["ModelReviewUnavailable"] = {
    status: "unavailable", reason: "private_context", reference,
    proposal: projection().proposal, report: { valid: true, issues: [] }, check_evidence: null, comparison: null,
  };
  const requests = mockHttp(() => json(data));
  const open = vi.fn();
  mount(reference, "owner", undefined, open);
  expect(await screen.findByRole("status")).toHaveTextContent("frozen producer context is private");
  expect(screen.getByText("Recorded snippet")).toBeInTheDocument();
  expect(screen.queryByRole("region", { name: "Frozen source files" })).not.toBeInTheDocument();
  expect(requests).toHaveLength(1);
  expect(screen.queryByText("Candidate ontology")).not.toBeInTheDocument();
  expect(open).not.toHaveBeenCalled();
});

test("a returned origin mismatch cannot display another recorded candidate", async () => {
  const other = { ...reference, origin: { ...reference.origin!, item_id: "other-item" } };
  mockHttp(() => json(projection(other)));
  mount();
  expect(await screen.findByRole("alert")).toHaveTextContent("does not match the selected exact result");
  expect(screen.queryByText("Exact frozen model")).not.toBeInTheDocument();
});

test("an explicit comparison uses the exact selected result and the server's receipt authority", async () => {
  const before: Ref = { ...reference, sha256: "e".repeat(64), origin: { ...reference.origin!, item_id: "before", sha256: "e".repeat(64) } };
  const data = projection();
  data.comparison = { reference: before, proposal: { ...data.proposal, summary: "Recorded prior model" }, authority: "accepted_result", acceptance: { target: before, actor_id: "historian", operation_id: "actual-operation" } };
  const requests = mockHttp(() => json(data));
  mount(reference, "owner", before);
  expect(await screen.findByText("Comparison with a recorded accepted result")).toBeVisible();
  expect(screen.getByText("Accepted by historian")).toBeVisible();
  expect(await requests[0].json()).toEqual({ reference, comparison: before });
});

test("late old replies stay outside the selected exact result and account cache", async () => {
  let finish: ((response: Response) => void) | undefined;
  const next: Ref = { ...reference, origin: { ...reference.origin!, item_id: "later" } };
  mockHttp(async request => {
    const body = await request.json() as components["schemas"]["ModelReviewRequest"];
    if (body.reference.origin?.item_id === "item") return new Promise<Response>(resolve => { finish = resolve; });
    const data = projection(next);
    data.proposal.summary = "Later exact model";
    return json(data);
  });
  const view = mount();
  await act(async () => { await Promise.resolve(); });
  view.rerender(view.ui(next, "another-account"));
  expect(await screen.findByText("Later exact model")).toBeVisible();
  await act(async () => { finish?.(json(projection())); await Promise.resolve(); });
  expect(screen.queryByText("Exact frozen model")).not.toBeInTheDocument();
  expect(screen.getByText("Later exact model")).toBeVisible();
});

test("translated canonical viewer controls update without refetching frozen facts", async () => {
  const requests = mockHttp(() => json(projection()));
  mount();
  await screen.findByText("Exact frozen model");
  await act(async () => { await setUiLanguage("de"); });
  expect(screen.getByRole("region", { name: "Modellprüfung" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Strukturiert" })).toBeVisible();
  expect(requests).toHaveLength(1);
});
