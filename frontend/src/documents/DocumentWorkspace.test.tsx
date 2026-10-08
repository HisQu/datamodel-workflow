import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import useBackendClient from "../api/useBackendClient";
import type { components } from "../threads/api.generated";
import DocumentWorkspace from "./DocumentWorkspace";
import type { DocumentWorkspaceProps } from "./DocumentWorkspace";

jest.mock("../auth/AuthContext", () => ({ useAuth: jest.fn() }));
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(),
  requireData: jest.requireActual("../api/useBackendClient").requireData }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../components/ontology/TtlMonacoEditor", () => ({ __esModule: true, default: () => null }));
jest.mock("../components/ner/AnnotationTextEditor", () => ({ __esModule: true,
  default: ({ title, text, entities, editable, onAnnotationLabelClick }: { title: string; text: string; entities: { type: string }[]; editable: boolean;
    onAnnotationLabelClick?: (label: string) => void }) =>
    <section aria-label={`Annotations ${title}`} data-editable={editable}>{text}<pre>{JSON.stringify(entities)}</pre>
      {onAnnotationLabelClick && entities.map((entity, index) => <button key={index} type="button"
        onClick={() => onAnnotationLabelClick(entity.type)}>Open frozen label {entity.type}</button>)}
    </section> }));
jest.mock("../components/source/SourceRevisionPanel", () => ({ __esModule: true,
  default: function MockSourceRevisionPanel({ documentId, onRevisionSaved }: { documentId: string; onRevisionSaved: (reference: Schema["DocumentRef"]) => void }) {
    const React = jest.requireActual<typeof import("react")>("react");
    const [draft, setDraft] = React.useState("");
    return <section aria-label="Source editor"><span>{documentId}</span><input aria-label="Fixture editor draft" value={draft}
      onChange={event => setDraft(event.target.value)} /><button type="button" onClick={() => {
        mockSaveApplied(); onRevisionSaved(mockSavedReference);
      }}>Complete successful source save</button></section>;
  } }));

type Schema = components["schemas"];
const owner = "fictional-owner";
const branch = "fictional-branch";
const current: Schema["DocumentRef"] = { project_id: "fictional-project", corpus_id: "fictional-corpus", document_id: "fictional-document",
  revision: "current-revision", text_sha256: "current-text-hash" };
const historical = { ...current, revision: "historical-revision", text_sha256: "historical-text-hash" };
const newer = { ...current, revision: "saved-revision", text_sha256: "saved-text-hash" };
const artifact: Schema["ArtifactRef"] = { kind: "annotations", producer_id: "fictional-annotation-step", sha256: "fictional-annotation-hash" };
let mockSavedReference: Schema["DocumentRef"];
let mockSaveApplied: () => void;
let active: Schema["DocumentRef"];
let rows: Schema["AcceptedDocumentResult"][];
let get: jest.Mock;
let queries: QueryClient;
function sections(reference: Schema["DocumentRef"]) {
  return reference.revision === historical.revision ? ["😀Ada", "Z😀Bo"] : reference.revision === newer.revision ? ["Saved fictional text."] : ["Current fictional text."];
}
function revision(reference: Schema["DocumentRef"]): Schema["SourceRevision"] {
  return { document: reference, sections: sections(reference), parent: null, author_id: owner, reason: "Fictional fixture", created_at: "2026-01-01T00:00:00Z" };
}
function resultPage(reference = active): Schema["DocumentResults"] {
  return { document_key: "fictional-document-key", selected: reference, items: rows, next_after: null };
}
function documentView(reference = active): Schema["DocumentView"] {
  return { source: { document_key: "fictional-document-key", revision: revision(reference), current: active, original: historical }, results: resultPage(reference) };
}
function legacyView(reference = active): Schema["SourceView"] {
  return { revision: revision(reference), current: reference, original: historical, activated: true, can_edit: true };
}
function response<T>(data: T) { return { data, response: { ok: true, status: 200 } }; }
function selectedRevision(id?: string) { return id === historical.revision ? historical : id === current.revision ? current : active; }
function acceptedAnnotations(payload: Schema["StepResult"]["payload"] = {
  header: [{ type: "Person", value: "Ada", start: 1, end: 4 }],
  subentries: [[{ type: "Person", value: "Bo", start: 2, end: 4 }, { type: "Person", value: "Unplaced fixture" }]],
}): Schema["AcceptedDocumentResult"] {
  return { accepted_revision: 1, branch, current_acceptance: true, documents: [historical], matches_selected_revision: false,
    provenance: { acceptance_run_id: "fictional-run", acceptance_thread_id: "fictional-thread", lineage_path: null, producer: null },
    receipt: { operation_id: "fictional-acceptance", actor_id: owner, target: artifact }, snapshot_sha256: "fictional-snapshot",
    result_type: "annotations", result: { reference: artifact, payload, report: { valid: true } } };
}
beforeEach(() => {
  (useAuth as jest.Mock).mockReturnValue({ userId: owner });
  active = current; rows = []; mockSavedReference = newer; mockSaveApplied = () => { active = newer; };
  get = jest.fn(async (path: string, options: { params: { query: { revision?: string } } }) => {
    const reference = selectedRevision(options.params.query.revision);
    if (path === "/api/corpus/documents") return response(documentView(reference));
    if (path === "/api/corpus/source") return response(legacyView());
    if (path === "/api/corpus/documents/{document_key}/results") return response(resultPage(reference));
    throw new Error(`Unexpected fixture endpoint ${path}`);
  });
  (useBackendClient as jest.Mock).mockReturnValue({ GET: get });
  queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
});
afterEach(() => queries.clear());
function workspace(extra: Partial<DocumentWorkspaceProps> = {}) {
  const props: DocumentWorkspaceProps = { reference: { corpus_id: current.corpus_id, document_id: current.document_id }, branch,
    onOpenResult: jest.fn(), onNewThread: jest.fn(), onOpenDocument: jest.fn(), ...extra };
  const element = (next: DocumentWorkspaceProps) => <QueryClientProvider client={queries}><DocumentWorkspace {...next} /></QueryClientProvider>;
  const utils = render(element(props));
  return { ...utils, props, change: (next: Partial<DocumentWorkspaceProps>) => utils.rerender(element({ ...props, ...next })) };
}

test("current reads remain unpinned and editing waits for matching installed-corpus authority", async () => {
  workspace();
  await screen.findByLabelText("Source editor");
  const reads = get.mock.calls.filter(([path]) => path !== "/api/corpus/source");
  expect(reads).toHaveLength(2);
  reads.forEach(([, options]) => {
    expect(options.params.query.revision).toBeUndefined();
    expect(options.params.query.branch).toBe(branch);
  });
  expect(get).toHaveBeenCalledWith("/api/corpus/source", { params: { query: { document_id: current.document_id } }, signal: expect.any(AbortSignal) });
});

test("an exact current revision can edit, while a historical revision stays read-only and pins result reads", async () => {
  const view = workspace({ reference: current });
  await screen.findByLabelText("Source editor");
  view.change({ reference: historical });
  await screen.findByText("😀Ada Z😀Bo");
  await waitFor(() => expect(get.mock.calls.some(([path, options]) => path.endsWith("/results") && options.params.query.revision === historical.revision)).toBe(true));
  expect(screen.queryByLabelText("Source editor")).not.toBeInTheDocument();
  expect(get.mock.calls.filter(([path]) => path === "/api/corpus/source")).toHaveLength(1);
});

test.each([
  { ...current, revision: "wrong-revision" }, { ...current, text_sha256: "wrong-hash" },
  { ...current, corpus_id: "foreign-corpus" }, { ...current, project_id: "foreign-project" },
])("refuses mismatched source identity before loading results or mounting an editor", async returned => {
  get.mockResolvedValue(response(documentView(returned)));
  workspace({ reference: current });
  expect(await screen.findByRole("alert")).toHaveTextContent("source differs");
  expect(screen.queryByLabelText("Source editor")).not.toBeInTheDocument();
  expect(screen.queryByText("Current fictional text.")).not.toBeInTheDocument();
  expect(get).toHaveBeenCalledTimes(1);
});

test("a foreign-corpus read cannot mount the ID-only editor for an installed document with the same ID", async () => {
  const foreign = { ...current, corpus_id: "foreign-corpus" };
  get.mockImplementation(async (path: string) => {
    if (path === "/api/corpus/source") return response(legacyView(current));
    if (path === "/api/corpus/documents") return response({ ...documentView(foreign), source: {
      ...documentView(foreign).source, current: foreign,
    } });
    return response(resultPage(foreign));
  });
  workspace({ reference: foreign });
  expect(await screen.findByRole("alert")).toHaveTextContent("editing is unavailable for this document identity");
  expect(screen.queryByLabelText("Source editor")).not.toBeInTheDocument();
});

test("successful saves forward the exact new reference and invalidate only this owner's affected document reads", async () => {
  const relevant = ["document", "document-results", "annotation-source", "document-editor-source"].map(kind => [kind, owner, current, "other-branch"]);
  const unrelated = [["document", "another-fictional-owner", current, branch], ["document", owner, { ...current, corpus_id: "other-corpus" }, branch]];
  [...relevant, ...unrelated].forEach(key => queries.setQueryData(key, {}));
  const view = workspace({ reference: current });
  fireEvent.click(await screen.findByRole("button", { name: "Complete successful source save" }));
  expect(view.props.onOpenDocument).toHaveBeenCalledWith(newer);
  relevant.forEach(key => expect(queries.getQueryState(key)?.isInvalidated).toBe(true));
  unrelated.forEach(key => expect(queries.getQueryState(key)?.isInvalidated).toBe(false));
  view.change({ reference: newer });
  await screen.findByText("Saved fictional text.");
  await screen.findByLabelText("Source editor");
  expect(get.mock.calls.some(([path, options]) => path === "/api/corpus/documents" && options.params.query.revision === newer.revision)).toBe(true);
});

test("without a navigation callback successful save refreshes the unpinned current view", async () => {
  workspace({ onOpenDocument: undefined });
  fireEvent.click(await screen.findByRole("button", { name: "Complete successful source save" }));
  await screen.findByText("Saved fictional text.");
  expect(get.mock.calls.filter(([path]) => path === "/api/corpus/documents").length).toBeGreaterThan(1);
});

test("a successful-save callback for another corpus cannot change selection", async () => {
  mockSavedReference = { ...newer, corpus_id: "foreign-corpus" }; mockSaveApplied = () => {};
  const view = workspace();
  fireEvent.click(await screen.findByRole("button", { name: "Complete successful source save" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("saved source belongs to a different document");
  expect(view.props.onOpenDocument).not.toHaveBeenCalled();
});

test("editor drafts survive background identity revalidation", async () => {
  workspace();
  const editor = await screen.findByLabelText("Fixture editor draft");
  fireEvent.change(editor, { target: { value: "Unsaved fictional edit" } });
  await act(async () => { await queries.invalidateQueries({ queryKey: ["document-editor-source"] }); });
  expect(screen.getByLabelText("Fixture editor draft")).toHaveValue("Unsaved fictional edit");
});

test("accepted Unicode annotations use their exact historical source and shared read-only span rendering", async () => {
  rows = [acceptedAnnotations()];
  const onOpenOntologyLabel = jest.fn();
  const view = workspace({ onOpenOntologyLabel });
  const header = await screen.findByLabelText("Annotations header");
  const following = await screen.findByLabelText("Annotations subentry-1");
  expect(header).toHaveTextContent("😀Ada");
  expect(header).toHaveTextContent('"start":2,"end":5');
  expect(following).toHaveTextContent("Z😀Bo");
  expect(following).toHaveTextContent('"start":3,"end":5');
  expect(header).toHaveAttribute("data-editable", "false");
  expect(screen.getByText(/Unplaced fixture/)).toHaveTextContent("Unplaced: Person · Unplaced fixture");
  fireEvent.click(screen.getAllByRole("button", { name: "Open frozen label Person" })[0]);
  expect(onOpenOntologyLabel).toHaveBeenLastCalledWith("Person");
  fireEvent.click(screen.getByRole("button", { name: "Person" }));
  expect(onOpenOntologyLabel).toHaveBeenLastCalledWith("Person");
  expect(get.mock.calls.some(([path, options]) => path === "/api/corpus/documents" && options.params.query.revision === historical.revision)).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "threads.view" }));
  expect(view.props.onOpenResult).toHaveBeenCalledWith(artifact);
});

test.each(["revision", "text_sha256"] as const)("refuses accepted annotation source with a mismatched %s", async field => {
  rows = [acceptedAnnotations()];
  const normal = get.getMockImplementation()!;
  get.mockImplementation(async (path: string, options: any) => path === "/api/corpus/documents" && options.params.query.revision === historical.revision
    ? response(documentView({ ...historical, [field]: "wrong-fixture-identity" })) : normal(path, options));
  workspace();
  expect(await screen.findByRole("alert")).toHaveTextContent("Annotation source identity differs");
  expect(screen.queryByLabelText("Annotations header")).not.toBeInTheDocument();
});

test("result pages from a different source revision are refused", async () => {
  const normal = get.getMockImplementation()!;
  get.mockImplementation(async (path: string, options: any) => path.endsWith("/results")
    ? response({ ...resultPage(historical), items: [acceptedAnnotations()] }) : normal(path, options));
  workspace();
  expect(await screen.findByRole("alert")).toHaveTextContent("Results belong to a different source revision");
  expect(screen.queryByLabelText("Annotations header")).not.toBeInTheDocument();
});
