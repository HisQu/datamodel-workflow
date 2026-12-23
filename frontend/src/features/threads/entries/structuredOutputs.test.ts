// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import { getRegest } from "../../../api/knowledgeData/regestApi";
import type { AnnotationSet, HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { LABEL, servedRegest, text } from "../../../vendor/regest-view/testing/servedRegest";
import { ItemNameCache } from "../../items/itemNameCache";
import { ItemNameContext } from "../../items/itemNameContext";
import { SourceDocumentCache } from "../../sources/document/sourceDocumentCache";
import { SourceDocumentContext } from "../../sources/document/useSourceDocument";
import { HumanStepInputs, HumanStepRequestedBody } from "./HumanStepEntries";
import { StepOutputBody } from "./TurnEntries";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
// The Run's project binds no view profile and its terms read empty (AB-5): every row shows, by local names.
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getRoleItem: vi.fn().mockRejectedValue(new Error("no role bound")),
}));
vi.mock("../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: null }) }));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: vi.fn() }));
vi.mock("../../../api/content/versionsApi", async (original) => ({
  ...(await original()),
  getVersionLabels: vi.fn().mockResolvedValue([]),
}));
vi.mock("../../../api/content/workflowsApi", async (original) => ({
  ...(await original()),
  listContentVersions: vi.fn().mockResolvedValue([
    {
      reference: "c0de0000-0000-4000-8000-000000000003@d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5",
      commit: "d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5",
      committedAt: "2026-10-19T12:00:00Z",
      message: "Fictional version",
    },
  ]),
}));
const threadContext = vi.hoisted(() => ({
  overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
  nameOf: () => "Hanna",
  openHumanStepEntry: null as number | null,
  requestInStep: null as number | null,
  outputsInStep: new Set<number>(),
  currentStep: { current: null },
  supersededRequests: new Set<number>(),
}));
vi.mock("../page/threadPageContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useThreadContext: () => threadContext,
}));

const documentRef = "0d0c0000-0000-4000-8000-000000000001@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2";
const labelListRef = "1abe1000-0000-4000-8000-000000000002@b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3";
const head = "Ada Curator";
const petition = "cler. Valdorien. dioc.";
const output: AnnotationSet = {
  output_kind: "annotations",
  document: documentRef,
  label_list: labelListRef,
  annotations: [
    {
      segment: `${documentRef}#head`,
      start: 0,
      end: 11,
      quote: "Ada Curator",
      label: "person",
      note: "Fictional petitioner",
    },
    { segment: `${documentRef}#petition.1`, start: 18, end: 28, quote: "Valdorien.", label: "diocese", note: "" },
  ],
};
let host: HTMLDivElement;
let root: Root;

async function render(element: ReactElement) {
  await act(async () => {
    // As in the app: one document cache for the session.
    root.render(
      withWorkspace(
        createElement(
          ItemNameContext.Provider,
          { value: new ItemNameCache(null, null) },
          createElement(
            SourceDocumentContext.Provider,
            { value: new SourceDocumentCache() },
            createElement(MemoryRouter, null, element),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.clearAllMocks();
  vi.mocked(readSourceDocument).mockResolvedValue({
    ref: { documentId: "0d0c0000-0000-4000-8000-000000000001", version: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2" },
    corpusId: "fictional-corpus",
    key: "V12/0003",
    metadata: {},
    fullText: `${head}\n${petition}`,
    unitContexts: new Map(),
    tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
    segments: [
      { segmentPath: "head", segmentType: "head", text: head, start: 0, end: 11 },
      { segmentPath: "petition.1", segmentType: "petition", text: petition, start: 12, end: 34 },
    ],
  });
  vi.mocked(readAuthoredItem).mockResolvedValue({
    reference: labelListRef,
    itemId: "1abe1000-0000-4000-8000-000000000002",
    kind: "label_list",
    name: "Fictional labels",
    madeBy: null,
    labelTexts: null,
    content: {
      kind: "label_list",
      definition: {
        kind: "label_list",
        name: "Fictional labels",
        description: "",
        labels: [
          { key: "person", name: "Person", description: "", guidelines: "", examples: [], ontology_terms: [] },
          { key: "diocese", name: "Diözese", description: "", guidelines: "", examples: [], ontology_terms: [] },
        ],
      },
    },
  });
  threadContext.openHumanStepEntry = null;
  threadContext.requestInStep = null;
  threadContext.outputsInStep = new Set();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

// Spec: PK-8: a curator sees the release summary; exact model and result references stay behind Details.
it("keeps a sole release input's raw request in a closed disclosure", async () => {
  const model = "d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5";
  const member = "fictional-thread@9";
  const request = {
    model_version: model,
    members: [member],
    expected_latest_version: 0,
    metadata: null,
    publish_to_researchspace: null,
  };
  const payload: HumanStepRequestedPayload = {
    kind: "human_step_requested",
    step_key: "release",
    step: "step@blob",
    instructions: "Review the release",
    inputs: [
      {
        slot: "release",
        part: "result",
        from_entry: 4,
        text: JSON.stringify(request),
        value: { output_kind: "value", value_kind: "release_request", digest: "fictional", value: request },
      },
    ],
    response: { kind: "review_output", input: "release", comment: "optional" },
  };
  await render(createElement(HumanStepRequestedBody, { entry: { number: 5 } as ThreadEntry, payload }));
  const visible = host.cloneNode(true) as HTMLElement;
  visible.querySelectorAll("details:not([open])").forEach((details) => {
    details.remove();
  });
  expect(visible.textContent).toContain("Oct 19, 2026");
  expect(visible.textContent).not.toContain(model);
  expect(visible.textContent).not.toContain(member);
  expect(host.querySelector("details:not([open])")?.textContent).toContain(model);
});

describe("Thread annotation entries", () => {
  const payload: HumanStepRequestedPayload = {
    kind: "human_step_requested",
    step_key: "review",
    step: "step@blob",
    instructions: "Review the annotations",
    inputs: [{ slot: "annotations", part: "result", from_entry: 4, text: "Annotations of document", value: output }],
    response: { kind: "review_output", input: "annotations", comment: "optional" },
  };
  it("shows a step output on the text of the exact document version, by names", async () => {
    await render(
      createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output } }),
    );
    expect(vi.mocked(readSourceDocument).mock.calls.map(([version]) => version)).toEqual([
      { documentId: "0d0c0000-0000-4000-8000-000000000001", version: "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2" },
    ]);
    const heading = host.querySelector("section p")?.textContent;
    // By names, the label list's without a hash (usability round 4, P1; IM-RULES: "labels and useful names replace hashes").
    expect(heading).toBe("2 annotations of V12/0003 with labels from Fictional labels");
    expect([...host.querySelectorAll("h4")].map((name) => name.textContent)).toEqual(["Head", "Petition 1"]);
    // Each span reads as "label: quote", with its note; the bars and tags are hidden from screen readers.
    expect([...host.querySelectorAll("ul[aria-label^='Annotations in'] li")].map((item) => item.textContent)).toEqual([
      "Person: Ada Curator Fictional petitioner",
      "Diözese: Valdorien.",
    ]);
    expect(host.querySelectorAll("button[data-annotation-control], select")).toHaveLength(0);
    // #239: the line names the document and label list once; their exact references are copied, never shown (P-F).
    const visible = host.cloneNode(true) as HTMLElement;
    visible.querySelectorAll("[data-copy-value]").forEach((value) => {
      value.remove();
    });
    expect(visible.textContent).not.toContain(documentRef);
    expect(visible.textContent).not.toContain(labelListRef);
    expect([...host.querySelectorAll("[data-copy-value]")].map((value) => value.textContent)).toEqual([
      documentRef,
      labelListRef,
    ]);
  });

  // Spec: F104 (the same annotations twice) and IM-THREAD "A Run says a thing once": the settled review request names
  // the set the agent's result above drew and links there.
  it("names a review step's annotation input and links to the result that drew it", async () => {
    await render(createElement(HumanStepRequestedBody, { entry: { number: 5 } as ThreadEntry, payload }));
    expect(host.querySelector("section")).toBeNull();
    expect(host.textContent).toContain(i18n.t("threads.humanStep.inputFrom", { entry: 4 }));
  });

  it("leaves the open review's annotations to the current step that shows them, and points there (F104)", async () => {
    threadContext.openHumanStepEntry = 5;
    threadContext.requestInStep = 5;
    await render(createElement(HumanStepRequestedBody, { entry: { number: 5 } as ThreadEntry, payload }));
    expect(host.querySelectorAll("ul[aria-label^='Annotations in']")).toHaveLength(0);
    expect(readSourceDocument).not.toHaveBeenCalled();
    expect(host.querySelector("button")?.textContent).toBe(i18n.t("threads.current.goTo"));
  });

  it("leaves a step's result to the current step that shows it, and points there (F104)", async () => {
    // Spec: F104, "nothing twice between the log and the step card": on Demo 2's accept step (4 Nov) the log drew the
    // result in full above the step that shows it to be accepted, the same statements twice. The log points there.
    threadContext.outputsInStep = new Set([4]);
    await render(
      createElement(StepOutputBody, {
        payload: { kind: "step_output", turn_id: "turn-1", part: "result", output },
        entry: 4,
      }),
    );
    expect(host.querySelectorAll("ul[aria-label^='Annotations in']")).toHaveLength(0);
    expect(readSourceDocument).not.toHaveBeenCalled();
    expect(host.querySelector("button")?.textContent).toBe(i18n.t("threads.current.goTo"));
  });

  it("reads a document version once for a result and the review step that shows it again", async () => {
    await render(
      createElement(
        "div",
        null,
        createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output } }),
        createElement(HumanStepInputs, { payload }),
      ),
    );
    // Each view heads its set with one line naming the document and label list.
    expect(host.querySelectorAll("section > div > p")).toHaveLength(2);
    expect(readSourceDocument).toHaveBeenCalledTimes(1);
  });

  it("shows each document's text as it arrives, with label keys until the names do", async () => {
    const otherRef = "0d0c0000-0000-4000-8000-000000000009@f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1";
    const loaded = await readSourceDocument({ documentId: "", version: "" });
    const labels = await readAuthoredItem(labelListRef);
    let nameLabels: (value: typeof labels) => void = () => undefined;
    vi.mocked(readAuthoredItem).mockReturnValue(
      new Promise((resolve) => {
        nameLabels = resolve;
      }),
    );
    // The other document's read stalls.
    vi.mocked(readSourceDocument).mockImplementation((version) =>
      version.documentId.endsWith("9") ? new Promise(() => undefined) : Promise.resolve(loaded),
    );
    const twoDocuments: AnnotationSet = {
      ...output,
      annotations: [
        ...output.annotations,
        { segment: `${otherRef}#head`, start: 0, end: 3, quote: "Eve", label: "person", note: "" },
      ],
    };
    await render(
      createElement(StepOutputBody, {
        payload: { kind: "step_output", turn_id: "turn-1", part: "result", output: twoDocuments },
      }),
    );
    const spans = () =>
      [...host.querySelectorAll("ul[aria-label^='Annotations in'] li")].map((item) => item.textContent);
    expect(spans()).toEqual(["person: Ada Curator Fictional petitioner", "diocese: Valdorien."]);
    expect(host.textContent).toContain("Loading the annotated text");
    await act(async () => {
      nameLabels(labels);
      await Promise.resolve();
    });
    expect(spans()).toEqual(["Person: Ada Curator Fictional petitioner", "Diözese: Valdorien."]);
  });

  it("names the document in the heading too once the text is read again after a failure", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const loaded = await readSourceDocument({ documentId: "", version: "" });
    vi.mocked(readSourceDocument)
      .mockReset()
      .mockRejectedValueOnce(new Error("fictional failure"))
      .mockResolvedValue(loaded);
    await render(
      createElement(StepOutputBody, { payload: { kind: "step_output", turn_id: "turn-1", part: "result", output } }),
    );
    // Spec: 29 Oct label sweep: an unread document uses a neutral name, never a sliced ID.
    expect(host.querySelector("section p")?.textContent).toContain("annotations of Document");
    const retry = [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"));
    if (retry === undefined) throw new Error("Missing retry");
    await act(async () => {
      retry.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(host.querySelector("section p")?.textContent).toContain("annotations of V12/0003");
    expect(host.querySelectorAll("ul[aria-label^='Annotations in']")).toHaveLength(2);
  });

  it("draws a step's instance data in the regest, under its document and data model version, with the Turtle one click away", async () => {
    // Spec: F154 oversight (orchestrator, 3 Nov 16:46): the Run's agent-output entry shows instance data in the one
    // instance-data view, the regest, with the Turtle under Technical details, not as readable triples.
    const modelRef = "c0de0000-0000-4000-8000-000000000003@d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5";
    const triple = '<urn:dmw:entity:ada> <http://www.w3.org/2000/01/rdf-schema#label> "Ada" .';
    // D serves the entry's statements by the Run that stores it: a fork's inherited entry, by its parent's.
    const served = servedRegest(
      [
        {
          source: "fictional-parent-run#5",
          statements: [
            {
              number: 1,
              says: [["urn:dmw:entity:ada", LABEL, text("Ada")]],
              words: [{ start: 18, end: 28, quote: "Valdorien.", source: "urn:source:petition.1" }],
            },
          ],
        },
      ],
      {
        parts: [
          {
            key: "urn:source:whole",
            text: `${head}
${petition}`,
            start: null,
            end: null,
            parents: [],
          },
          { key: "urn:source:head", text: head, start: 0, end: 11, parents: ["urn:source:whole"], kind: "head" },
          {
            key: "urn:source:petition.1",
            text: petition,
            start: 12,
            end: 34,
            parents: ["urn:source:whole"],
            kind: "petition",
            ordinal: 1,
          },
        ],
      },
    );
    vi.mocked(getRegest).mockResolvedValue(served);
    await render(
      createElement(StepOutputBody, {
        entry: 5,
        entryThread: "fictional-parent-run",
        payload: {
          kind: "step_output",
          turn_id: "turn-1",
          part: "result",
          output: {
            output_kind: "instance_data",
            document: documentRef,
            model: modelRef,
            statements: [
              {
                triples: [triple],
                note: "",
                evidence: [{ segment: `${documentRef}#petition.1`, start: 18, end: 28, quote: "Valdorien." }],
              },
            ],
          },
        },
      }),
    );
    expect(getRegest).toHaveBeenCalledWith(
      "fictional-project",
      documentRef,
      ["fictional-parent-run#5"],
      false,
      expect.any(AbortSignal),
    );
    // Spec: F77 / PK-8: the document by its key and an unreleased model version by its date, never a hash; the view counts the statements.
    expect(host.querySelector("p")?.textContent).toMatch(/^About V12\/0003 against the data model Oct 19, 2026\b/);
    expect(host.querySelector("p")?.textContent).not.toContain("@d4e5f6");
    const part = host.querySelector('section[aria-label="Petition 1"]');
    // The text itself, without the labels of the bars drawn under it (Johannes, 4 Nov 10:46: statements' spans as bars).
    expect(
      [...(part?.querySelectorAll("[data-annotation-source]") ?? [])].map((piece) => piece.textContent).join(""),
    ).toContain(petition);
    expect(part?.querySelector("li[data-statements]")?.textContent).toContain("Ada");
    const technical = [...host.querySelectorAll("details")].find(
      (element) => element.querySelector(":scope > summary")?.textContent === i18n.t("data.abox.technical"),
    );
    expect(technical?.open).toBe(false);
    expect(technical?.querySelector("pre")?.textContent).toBe(served.results[0]?.statements[0]?.triples[0]);
    expect(host.textContent.replace(technical?.textContent ?? "", "")).not.toContain("urn:dmw:entity");
    expect(host.textContent).not.toContain("0d0c0000");
    expect(host.textContent).not.toContain("c0de0000");
  });

  it("lists the annotations of a document it cannot read, and shows the text of the others", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const otherRef = "0d0c0000-0000-4000-8000-000000000009@f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1";
    const loaded = await readSourceDocument({ documentId: "", version: "" });
    vi.mocked(readSourceDocument).mockImplementation((version) =>
      version.documentId.endsWith("9") ? Promise.reject(new Error("fictional failure")) : Promise.resolve(loaded),
    );
    const twoDocuments: AnnotationSet = {
      ...output,
      annotations: [
        ...output.annotations,
        { segment: `${otherRef}#head`, start: 0, end: 3, quote: "Eve", label: "person", note: "" },
      ],
    };
    await render(
      createElement(StepOutputBody, {
        payload: { kind: "step_output", turn_id: "turn-1", part: "result", output: twoDocuments },
      }),
    );
    expect([...host.querySelectorAll("ul[aria-label^='Annotations in'] li")].map((item) => item.textContent)).toEqual([
      "Person: Ada Curator Fictional petitioner",
      "Diözese: Valdorien.",
    ]);
    expect(host.textContent).toContain("Not shown in the text:Person: Eve (Head)");
  });
});
