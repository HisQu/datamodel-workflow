import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import useBackendClient from "../api/useBackendClient";
import type { components } from "../threads/api.generated";
import RecordedResultView from "./RecordedResultView";
import type { ArtifactRef, DocumentRef, RecordedResultViewProps } from "./RecordedResultView";

jest.mock("../auth/AuthContext", () => ({ useAuth: jest.fn() }));
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(),
  requireData: jest.requireActual("../api/useBackendClient").requireData }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../components/ontology/TtlMonacoEditor", () => ({ __esModule: true,
  default: ({ rawTtl, rawEditable }: { rawTtl: string; rawEditable?: boolean }) => <pre aria-label="Turtle" data-editable={!!rawEditable}>{rawTtl}</pre> }));
jest.mock("../components/ner/AnnotationTextEditor", () => ({ __esModule: true,
  default: ({ text, entities, editable, onAnnotationLabelClick }: { text: string; entities: { type: string }[]; editable: boolean;
    onAnnotationLabelClick?: (label: string) => void }) =>
    <div aria-label="Frozen annotations" data-editable={editable}>{text}<pre>{JSON.stringify(entities)}</pre>
      {onAnnotationLabelClick && entities.map((entity, index) => <button key={index} type="button"
        onClick={() => onAnnotationLabelClick(entity.type)}>Open frozen label {entity.type}</button>)}
    </div> }));

type Schema = components["schemas"];
const owner = "fictional-recipient";
const reference: ArtifactRef = { kind: "model", producer_id: "draft", sha256: "fictional-result-hash", origin: {
  thread_id: "fictional-private-producer", attempt_id: "historical-attempt", item_id: "recorded-item", stage_id: "draft",
  sha256: "fictional-result-hash", draft_revision: 2, created_at: "2026-01-01T00:00:00Z",
} };
const document: DocumentRef = { project_id: "fictional-project", corpus_id: "fictional-corpus", document_id: "fictional-document",
  revision: "recorded-revision", text_sha256: "fictional-text-hash" };
function selected(ref = reference, payload: Schema["StepResult"]["payload"] = { tbox: "@prefix fixture: <https://example.test/> ." }): Schema["StepResult"] {
  return { reference: ref, payload, report: { valid: true, issues: [] } };
}
function response<T>(data: T) { return { data, response: { ok: true, status: 200 } }; }
function forbidden() { return { error: { detail: "Fictional producer history is private." }, response: { ok: false, status: 403 } }; }
let post: jest.Mock;
let queries: QueryClient;
beforeEach(() => {
  (useAuth as jest.Mock).mockReturnValue({ userId: owner, isAuthenticated: true });
  post = jest.fn(async (path: string, options: { body: { reference: ArtifactRef } }) => {
    if (path === "/api/results/read") return response(selected(options.body.reference));
    return forbidden();
  });
  (useBackendClient as jest.Mock).mockReturnValue({ POST: post });
  queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});
afterEach(() => queries.clear());
function view(overrides: Partial<RecordedResultViewProps> = {}) {
  const props = { reference, branch: "fictional-branch", onReuse: jest.fn(), onOpenDocument: jest.fn(), ...overrides };
  const element = (next: RecordedResultViewProps) => <QueryClientProvider client={queries}><RecordedResultView {...next} /></QueryClientProvider>;
  const utils = render(element(props));
  return { ...utils, props, change: (next: Partial<RecordedResultViewProps>) => utils.rerender(element({ ...props, ...next })) };
}

test("a granted historical result reads and reuses its exact producing context without any producer history request", async () => {
  const rendered = view();
  await screen.findByLabelText("Turtle");
  expect(screen.getByText("historical-attempt")).toBeInTheDocument();
  expect(screen.getByLabelText("Turtle")).toHaveAttribute("data-editable", "false");
  expect(post).toHaveBeenCalledTimes(1);
  expect(post).toHaveBeenCalledWith("/api/results/read", { body: { reference }, signal: expect.any(AbortSignal) });
  fireEvent.click(screen.getByRole("button", { name: "Reuse in pipeline" }));
  expect(rendered.props.onReuse).toHaveBeenCalledWith(reference);
  fireEvent.click(screen.getByRole("button", { name: "Load recorded context" }));
  await screen.findByRole("alert");
  expect(screen.getByLabelText("Turtle")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Reuse in pipeline" }));
  expect(rendered.props.onReuse).toHaveBeenLastCalledWith(reference);
  expect(post.mock.calls.every(([path]) => ["/api/results/read", "/api/results/lineage"].includes(path))).toBe(true);
});

test("provenance is click-only and private-context errors leave granted payload and reuse available", async () => {
  const rendered = view();
  await screen.findByLabelText("Turtle");
  expect(post).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByText("Provenance"));
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadProvenance" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 403");
  expect(screen.getByLabelText("Turtle")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Reuse in pipeline" }));
  expect(rendered.props.onReuse).toHaveBeenCalledWith(reference);
  expect(post).toHaveBeenLastCalledWith("/api/results/history", { body: reference, signal: expect.any(AbortSignal) });
});

test.each([
  { ...reference, sha256: "different-hash" },
  { ...reference, origin: { ...reference.origin!, attempt_id: "latest-attempt" } },
  { ...reference, origin: { ...reference.origin!, item_id: "different-item" } },
])("rejects mismatched artifact identity without a latest fallback", async returned => {
  post.mockResolvedValue(response(selected(returned)));
  view();
  expect(await screen.findByRole("alert")).toHaveTextContent("different recorded result");
  expect(screen.queryByRole("button", { name: "Reuse in pipeline" })).not.toBeInTheDocument();
  expect(screen.queryByLabelText("Turtle")).not.toBeInTheDocument();
  expect(post).toHaveBeenCalledTimes(1);
});

test("lineage document links retain the exact document revision and hash", async () => {
  post.mockImplementation(async (path: string) => path === "/api/results/read" ? response(selected()) : response({
    result: reference, run_id: reference.origin!.attempt_id, documents: [document],
  }));
  const rendered = view();
  fireEvent.click(await screen.findByRole("button", { name: "Load recorded context" }));
  fireEvent.click(await screen.findByRole("button", { name: /Open fictional-document/ }));
  expect(rendered.props.onOpenDocument).toHaveBeenCalledWith(document);
  expect(post).toHaveBeenLastCalledWith("/api/results/lineage", { body: reference, signal: expect.any(AbortSignal) });
});

test("mismatched optional lineage exposes no document links and does not change reuse identity", async () => {
  post.mockImplementation(async (path: string) => path === "/api/results/read" ? response(selected()) : response({
    result: reference, run_id: "different-attempt", documents: [document],
  }));
  const rendered = view();
  fireEvent.click(await screen.findByRole("button", { name: "Load recorded context" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("lineage does not match");
  expect(screen.queryByRole("button", { name: /Open fictional-document/ })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Reuse in pipeline" }));
  expect(rendered.props.onReuse).toHaveBeenCalledWith(reference);
});

test("a revoked read hides previously loaded payload and disables reuse", async () => {
  view();
  await screen.findByLabelText("Turtle");
  post.mockResolvedValue(forbidden());
  await act(async () => { await queries.invalidateQueries({ queryKey: ["recorded-result"] }); });
  expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 403");
  expect(screen.queryByLabelText("Turtle")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Reuse in pipeline" })).not.toBeInTheDocument();
  expect(post.mock.calls.every(([path]) => path === "/api/results/read")).toBe(true);
});

test("annotations use the exact frozen history source and codepoint spans, without fetching current corpus text", async () => {
  const annotations = { ...reference, kind: "annotations" };
  const result = selected(annotations, { header: [{ type: "Person", value: "Ada", start: 1, end: 4 }], subentries: [] });
  post.mockImplementation(async (path: string) => path === "/api/results/read" ? response(result) : response({
    prepared: { run_id: annotations.origin!.attempt_id, documents: [{ document, source_id: "fixture-source", text: "😀Ada",
      segments: [{ segment_id: "header", start: 0, end: 4 }] }] },
    checkpoints: [{ run_id: annotations.origin!.attempt_id, step_id: annotations.origin!.stage_id, result }],
  }));
  const onOpenOntologyLabel = jest.fn();
  view({ reference: annotations, onOpenOntologyLabel });
  await screen.findByRole("button", { name: "Person" });
  expect(post).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "Load recorded context" }));
  const editor = await screen.findByLabelText("Frozen annotations");
  expect(editor).toHaveTextContent("😀Ada");
  expect(editor).toHaveTextContent('"start":2,"end":5');
  expect(editor).toHaveAttribute("data-editable", "false");
  fireEvent.click(screen.getByRole("button", { name: "Open frozen label Person" }));
  expect(onOpenOntologyLabel).toHaveBeenCalledWith("Person");
  expect(post).toHaveBeenLastCalledWith("/api/results/history", { body: annotations, signal: expect.any(AbortSignal) });
});

test("granted annotation labels navigate without requiring private source context or guessing a version", async () => {
  const annotations = { ...reference, kind: "annotations" };
  const label = "https://example.test/ontology#RecordedPerson";
  post.mockResolvedValue(response(selected(annotations, { header: [{ type: label, value: "Ada" }], subentries: [] })));
  const onOpenOntologyLabel = jest.fn();
  view({ reference: annotations, onOpenOntologyLabel });
  fireEvent.click(await screen.findByRole("button", { name: label }));
  expect(onOpenOntologyLabel).toHaveBeenCalledWith(label);
  expect(post).toHaveBeenCalledTimes(1);
  expect(post.mock.calls[0][0]).toBe("/api/results/read");
});

test("reference and account changes discard delayed payloads and loaded context", async () => {
  let complete!: (value: ReturnType<typeof response<Schema["StepResult"]>>) => void;
  post.mockImplementationOnce(() => new Promise(resolve => { complete = resolve; }));
  const rendered = view();
  const other = { ...reference, origin: { ...reference.origin!, item_id: "another-recorded-item" } };
  rendered.change({ reference: other });
  await screen.findByLabelText("Turtle");
  await act(async () => { complete(response(selected(reference, { tbox: "Stale fictional result" }))); });
  expect(screen.queryByText("Stale fictional result")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Reuse in pipeline" }));
  expect(rendered.props.onReuse).toHaveBeenCalledWith(other);
  (useAuth as jest.Mock).mockReturnValue({ userId: "another-fictional-account", isAuthenticated: true });
  post.mockResolvedValueOnce(forbidden());
  rendered.change({ reference: other });
  await screen.findByRole("alert");
  expect(screen.queryByLabelText("Turtle")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Reuse in pipeline" })).not.toBeInTheDocument();
  await waitFor(() => expect(post.mock.calls.filter(([path]) => path === "/api/results/read")).toHaveLength(3));
});

test("CQ payloads use Patrick's question view and signed-out accounts issue no requests", async () => {
  const cqs = { ...reference, kind: "cqs" };
  post.mockResolvedValue(response(selected(cqs, { questions: [{ question: "Which fictional person is described?" }] })));
  const rendered = view({ reference: cqs });
  await screen.findByText("Which fictional person is described?");
  (useAuth as jest.Mock).mockReturnValue({ userId: null, isAuthenticated: false });
  rendered.change({ reference: cqs });
  expect(screen.getByRole("status")).toHaveTextContent("Sign in");
  expect(post).toHaveBeenCalledTimes(1);
});
