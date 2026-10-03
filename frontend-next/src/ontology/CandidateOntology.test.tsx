import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import CandidateOntology from "./CandidateOntology";
import ModelReview from "./ModelReview";
import { useModelReview } from "./useModelReview";
import { reference, projection } from "./modelReview.testSupport";
import { json, mockHttp } from "../sources/testFixtures";
import type { components } from "../api/schema.generated";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
beforeEach(() => { HTMLElement.prototype.scrollIntoView = vi.fn(); });

const entity: components["schemas"]["OntologyViewerEntity"] = {
  iri: "urn:Person", type: "classes", label: [{ value: "Person", language: "en" }],
  definition: [], children: [], parents: [], domain: [], range: [],
};

test("candidate term links carry the exact recorded origin and snapshot closure", () => {
  const data = projection();
  data.graph.entities.classes = [entity];
  const open = vi.fn();
  const selected = vi.fn();
  render(<CandidateOntology graph={data.graph} reference={reference} snapshot={data.snapshot} onSelect={selected} onOpenOntology={open} />);
  fireEvent.click(screen.getByRole("button", { name: "Person" }));
  expect(selected).toHaveBeenCalledWith(entity.iri, "classes");
  expect(open).toHaveBeenCalledWith({ view: "ontology", result_reference: reference, release_sha256: data.snapshot.closure_sha256, term_iri: entity.iri });
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
});

test("a supplied property term selects its actual entity pane", async () => {
  const data = projection();
  data.graph.entities.objectProperties = [{ ...entity, iri: "urn:employedBy", type: "objectProperties", label: [{ value: "Employer", language: "en" }] }];
  render(<CandidateOntology graph={data.graph} reference={reference} snapshot={data.snapshot} selectedIri="urn:employedBy" />);
  expect(await screen.findByRole("button", { name: "Employer" })).toBeInTheDocument();
});

function CandidatePane() {
  const data = useModelReview(reference, "owner");
  return data.data?.status === "ready" ? <CandidateOntology graph={data.data.graph} reference={data.data.reference} snapshot={data.data.snapshot} /> : null;
}

test("inline review and a candidate pane share one exact projection query", async () => {
  const requests = mockHttp(() => json(projection()));
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={queries}><ModelReview reference={reference} accountId="owner" /><CandidatePane /></QueryClientProvider>);
  await screen.findByText("Exact frozen model");
  await waitFor(() => expect(screen.getAllByText("Candidate ontology")).toHaveLength(2));
  expect(requests).toHaveLength(1);
  expect(await requests[0].json()).toEqual({ reference });
});
