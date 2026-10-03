import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { projection, reference } from "../ontology/modelReview.testSupport";
import { json, mockHttp } from "../sources/testFixtures";
import OntologyPane from "./OntologyPane";
import type { components } from "../api/schema.generated";
import { setUiLanguage } from "../i18n";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../auth", () => ({ useAuth: () => ({ account: { id: "owner" } }) }));
const mocks = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return { ...actual, api: { ...actual.api, GET: mocks.get } };
});
afterEach(async () => { cleanup(); vi.unstubAllGlobals(); mocks.get.mockClear(); await setUiLanguage("en"); });

test("OntologyPane uses shared translated viewer controls for its exact loaded snapshot", async () => {
  const preview: components["schemas"]["CorePreviewEnabled"] = {
    success: true, enabled: true, closure_sha256: "f".repeat(64), freshness: "historical", modules: [],
    selected: {
      module_id: "combined", raw_ttl: "", model: {
        source: { branch: "fixture", version: "1", ttlSha256: "fixture", classification: "explicit_normalized", warnings: [] },
        entitiesByType: { classes: [], objectProperties: [], dataProperties: [], annotationProperties: [] },
      },
    },
  };
  mocks.get.mockResolvedValue({ data: preview, response: new Response(null, { status: 200 }) });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={client}><OntologyPane projectId="fixture" closure={preview.closure_sha256} onTerm={vi.fn()} /></QueryClientProvider>);
  expect(await screen.findByRole("button", { name: "Structured" })).toBeVisible();
  expect(screen.getByRole("combobox", { name: "Module" })).toBeVisible();
  await act(async () => { await setUiLanguage("de"); });
  expect(screen.getByRole("button", { name: "Strukturiert" })).toBeVisible();
  expect(screen.getByRole("combobox", { name: "Modul" })).toBeVisible();
  expect(mocks.get).toHaveBeenCalledOnce();
  client.clear();
});

function mount(closure = projection().snapshot.closure_sha256) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={queries}><OntologyPane projectId="project" reference={reference}
    closure={closure} term="urn:Person" onTerm={vi.fn()} /></QueryClientProvider>);
}

test("a candidate pane resolves the exact result, never the current project preview", async () => {
  HTMLElement.prototype.scrollIntoView = vi.fn();
  const data = projection();
  data.graph.entities.classes = [{ iri: "urn:Person", type: "classes", label: [{ value: "Person" }], definition: [], children: [], parents: [], domain: [], range: [] }];
  const requests = mockHttp(request => {
    expect(new URL(request.url).pathname).toBe("/api/results/model-review");
    return json(data);
  });
  mount();
  expect(await screen.findByRole("button", { name: "Person" })).toBeInTheDocument();
  expect(await requests[0].json()).toEqual({ reference });
});

test("a closure mismatch cannot silently show a different historical baseline", async () => {
  mockHttp(() => json(projection()));
  mount("wrong-closure");
  expect(await screen.findByRole("alert")).toHaveTextContent("does not match the selected exact result");
  expect(screen.queryByText("Candidate ontology")).not.toBeInTheDocument();
});

test("private producer context is unavailable rather than replaced with current sources", async () => {
  const data = projection();
  const requests = mockHttp(() => json({ reference, status: "unavailable", reason: "private_context", proposal: data.proposal,
    report: data.report, check_evidence: null, comparison: null }));
  mount();
  expect(await screen.findByRole("alert")).toHaveTextContent("frozen producer context is private");
  expect(requests).toHaveLength(1);
  expect(screen.queryByText("Candidate ontology")).not.toBeInTheDocument();
});
