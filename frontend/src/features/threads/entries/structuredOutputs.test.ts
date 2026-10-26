// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import type { AnnotationSet, HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ItemNameCache } from "../../items/itemNameCache";
import { ItemNameContext } from "../../items/itemNameContext";
import { HumanStepRequestedBody } from "./HumanStepEntries";
import { StepOutputBody } from "./TurnEntries";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: vi.fn() }));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ openHumanStepEntry: null, mayWrite: false }) }));

const documentRef = "0d0c0000-0000-4000-8000-000000000001@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2";
const labelListRef = "1abe1000-0000-4000-8000-000000000002@b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3";
const head = "Ada Curator";
const petition = "cler. Valdorien. dioc.";
const output: AnnotationSet = {
  output_kind: "annotations",
  document: documentRef,
  label_list: labelListRef,
  annotations: [
    { segment: `${documentRef}#head`, start: 0, end: 11, quote: "Ada Curator", label: "person", note: "Fictional petitioner" },
    { segment: `${documentRef}#petition.1`, start: 18, end: 28, quote: "Valdorien.", label: "diocese", note: "" },
  ],
};
let host: HTMLDivElement;
let root: Root;

async function render(element: ReactElement) {
  await act(async () => {
    root.render(createElement(ItemNameContext.Provider, { value: new ItemNameCache(null, null) }, createElement(MemoryRouter, null, element)));
    await Promise.resolve();
  });
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)); });
}

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.clearAllMocks();
  vi.mocked(readSourceDocument).mockResolvedValue({
    ref: { documentId: "0d0c0000-0000-4000-8000-000000000001", version: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2" },
    key: "V12/0003",
    metadata: {},
    fullText: `${head}\n${petition}`,
    segments: [
      { segmentPath: "head", segmentType: "head", text: head, start: 0, end: 11 },
      { segmentPath: "petition.1", segmentType: "petition", text: petition, start: 12, end: 34 },
    ],
  });
  vi.mocked(readAuthoredItem).mockResolvedValue({
    reference: labelListRef, itemId: "1abe1000-0000-4000-8000-000000000002", kind: "label_list", name: "Fictional labels", madeBy: null,
    content: { kind: "label_list", definition: { kind: "label_list", name: "Fictional labels", description: "", labels: [
      { key: "person", name: "Person", description: "", guidelines: "", examples: [], ontology_terms: [] },
      { key: "diocese", name: "Diözese", description: "", guidelines: "", examples: [], ontology_terms: [] },
    ] } },
  });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Thread annotation entries", () => {
  const payload: HumanStepRequestedPayload = {
    kind: "human_step_requested", step_key: "review", step: "step@blob", instructions: "Review the annotations",
    inputs: [{ slot: "annotations", part: "result", from_entry: 4, text: "Annotations of document", value: output }],
    response: { kind: "review_output", input: "annotations", comment: "optional" },
  };
  it.each([
    ["a step output", createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output } })],
    ["a review step input", createElement(HumanStepRequestedBody, { entry: { number: 5 } as ThreadEntry, payload })],
  ])("shows %s on the text of the exact document version, by names", async (_kind, element) => {
    await render(element);
    expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "0d0c0000-0000-4000-8000-000000000001", version: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2" }, expect.anything());
    const heading = host.querySelector("section > p")?.textContent;
    expect(heading).toBe("2 annotations of V12/0003 with labels from Fictional labels @b2c3d4");
    expect([...host.querySelectorAll("h4")].map((name) => name.textContent)).toEqual(["head", "petition 1"]);
    // Each span reads as "label: quote", with its note; the bars and tags are hidden from screen readers.
    expect([...host.querySelectorAll("ul[aria-label^='Annotations in'] li")].map((item) => item.textContent)).toEqual(["Person: Ada Curator Fictional petitioner", "Diözese: Valdorien."]);
    expect(host.querySelectorAll("button[data-annotation-control], select")).toHaveLength(0);
    // Full references only behind Details.
    const visible = [...host.querySelectorAll("section > :not(details)")].map((node) => node.textContent).join(" ");
    expect(visible).not.toContain(documentRef);
    expect(visible).not.toContain(labelListRef);
    expect(host.querySelector("details")?.textContent).toContain(documentRef);
  });

  it("names the document, model version and evidence segments of instance data", async () => {
    const modelRef = "c0de0000-0000-4000-8000-000000000003@d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5";
    await render(createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output: {
      output_kind: "instance_data", document: documentRef, model: modelRef,
      statements: [{ triples: ["<urn:dmw:entity:ada> <http://www.w3.org/2000/01/rdf-schema#label> \"Ada\" ."], note: "", evidence: [{ segment: `${documentRef}#petition.1`, start: 18, end: 28, quote: "Valdorien." }] }],
    } } }));
    expect(host.querySelector("p")?.textContent).toBe("1 statement of instance data about V12/0003 against the model @d4e5f6");
    expect(host.textContent).toContain("Valdorien. petition 1");
    expect(host.textContent).not.toContain("0d0c0000");
    expect(host.textContent).not.toContain("c0de0000");
  });

  it("lists the annotations of a document it cannot read, and shows the text of the others", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const otherRef = "0d0c0000-0000-4000-8000-000000000009@f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1";
    const loaded = await readSourceDocument({ documentId: "", version: "" });
    vi.mocked(readSourceDocument).mockImplementation((version) =>
      version.documentId.endsWith("9") ? Promise.reject(new Error("fictional failure")) : Promise.resolve(loaded));
    const twoDocuments: AnnotationSet = {
      ...output,
      annotations: [...output.annotations, { segment: `${otherRef}#head`, start: 0, end: 3, quote: "Eve", label: "person", note: "" }],
    };
    await render(createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output: twoDocuments } }));
    expect([...host.querySelectorAll("ul[aria-label^='Annotations in'] li")].map((item) => item.textContent)).toEqual(["Person: Ada Curator Fictional petitioner", "Diözese: Valdorien."]);
    expect(host.textContent).toContain("Not shown in the text:Person: Eve (head)");
  });
});
