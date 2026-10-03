import { afterEach, expect, test, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { components } from "../api/schema.generated";
import type { AnnotationTextEditorProps } from "../annotation/AnnotationTextEditor";
import { documentView, json, layer, mockHttp, reference, renderWithQueries, sourceReads } from "../sources/testFixtures";
import DocumentPane from "./DocumentPane";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../annotation/AnnotationTextEditor", () => ({ default: ({ text, entities }: AnnotationTextEditorProps) =>
  <div aria-label="Annotated text">{text}{entities.map(entity => <span key={entity.id}
    data-start={entity.start} data-end={entity.end}>{entity.type}: {entity.value}</span>)}</div> }));
afterEach(() => vi.unstubAllGlobals());

test("reads exact literal identity, renders accepted annotation offsets and filters by result type", async () => {
  const user = userEvent.setup();
  const requests = mockHttp(request => {
    const url = new URL(request.url);
    const read = sourceReads(url);
    if (read) return read;
    if (url.pathname === "/api/corpus/documents") return json(documentView());
    if (url.pathname.endsWith("/results")) return json({ ...documentView().results,
      items: url.searchParams.get("type") === "model" ? [] : [layer] });
    return json({ detail: "Unexpected test request" }, 404);
  });
  const open = vi.fn();
  renderWithQueries(<DocumentPane reference={reference} branch="branch:example" onOpenReference={open} />);
  const annotation = await screen.findByText("Person: Alice");
  expect(annotation).toHaveAttribute("data-start", "3");
  expect(annotation).toHaveAttribute("data-end", "8");
  const sourceRequest = requests.find(request => new URL(request.url).pathname === "/api/corpus/documents");
  expect(new URL(sourceRequest!.url).searchParams.get("document_id")).toBe(reference.document_id);
  expect(new URL(sourceRequest!.url).searchParams.get("corpus_id")).toBe(reference.corpus_id);
  expect(new URL(sourceRequest!.url).searchParams.get("revision")).toBe(reference.revision);
  expect(new URL(sourceRequest!.url).searchParams.get("branch")).toBe("branch:example");
  await user.click(screen.getByRole("button", { name: `Open source ${reference.document_id} · ${reference.revision}` }));
  expect(open).toHaveBeenCalledWith(reference);
  await user.selectOptions(screen.getByLabelText("Result type"), "model");
  await screen.findByText("No accepted results for this selection.");
  expect(requests.some(request => new URL(request.url).searchParams.get("type") === "model")).toBe(true);
  expect(screen.queryByLabelText("Accepted annotations")).not.toBeInTheDocument();
});

test("a document with no accepted rows shows no implied accepted annotation", async () => {
  mockHttp(request => {
    const url = new URL(request.url);
    return sourceReads(url) ?? json(url.pathname.endsWith("/results")
      ? documentView([]).results : documentView([]));
  });
  renderWithQueries(<DocumentPane reference={reference} onOpenReference={vi.fn()} />);
  await screen.findByText("No accepted results for this selection.");
  expect(screen.queryByLabelText("Annotated text")).not.toBeInTheDocument();
});

test("unplaceable accepted entities are listed visibly without guessed highlights", async () => {
  const unplaced = { ...layer, result: { ...layer.result, payload: {
    header: [{ type: "Person", value: "Alice", start: null, end: null }], subentries: [],
  } } };
  mockHttp(request => {
    const url = new URL(request.url);
    return sourceReads(url) ?? json(url.pathname.endsWith("/results")
      ? { ...documentView().results, items: [unplaced] } : documentView());
  });
  renderWithQueries(<DocumentPane reference={reference} onOpenReference={vi.fn()} />);
  await screen.findByText("Annotations without an exact displayable span:");
  expect(screen.getByText("Person: Alice")).not.toHaveAttribute("data-start");
});

test("a foreign project response cannot reveal accepted results", async () => {
  const requests = mockHttp(() => json(documentView()));
  renderWithQueries(<DocumentPane reference={{ ...reference, project_id: "foreign" }} onOpenReference={vi.fn()} />);
  await screen.findByRole("alert");
  await waitFor(() => expect(requests).toHaveLength(1));
  expect(screen.queryByLabelText("Accepted document results")).not.toBeInTheDocument();
});

test("accepted model and its older source open the exact server references", async () => {
  const user = userEvent.setup();
  const original = { ...reference, revision: "source:0", text_sha256: "d".repeat(64) };
  const artifact: components["schemas"]["ArtifactRef"] = {
    ...layer.result.reference, kind: "model", producer_id: "turtle",
  };
  const model: components["schemas"]["AcceptedDocumentResult"] = {
    ...layer, result_type: "model", documents: [original], matches_selected_revision: false,
    result: { ...layer.result, reference: artifact, payload: { turtle: "@prefix ex: <urn:example:> ." } },
    receipt: { ...layer.receipt, target: artifact },
  };
  mockHttp(request => {
    const url = new URL(request.url);
    return sourceReads(url) ?? json(url.pathname.endsWith("/results")
      ? { ...documentView().results, items: [model] } : documentView([model]));
  });
  const openSource = vi.fn();
  const openResult = vi.fn();
  renderWithQueries(<DocumentPane reference={{ corpus_id: reference.corpus_id, document_id: reference.document_id }}
    onOpenReference={openSource} onOpenResult={openResult} />);
  await screen.findByText("This result uses another source revision.");
  await user.click(screen.getByRole("button", { name: `Open source ${original.document_id} · ${original.revision}` }));
  expect(openSource).toHaveBeenCalledWith(original);
  await user.click(screen.getByRole("button", { name: "Open recorded result" }));
  expect(openResult).toHaveBeenCalledWith(artifact);
  expect(screen.queryByLabelText("Annotated text")).not.toBeInTheDocument();
});
