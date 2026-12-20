// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readSourceDocument, type SourceDocument } from "../../../api/content/sourcesApi";
import { getRegest } from "../../../api/knowledgeData/regestApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { LABEL, servedRegest, text, TYPE } from "../../../vendor/regest-view/testing/servedRegest";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn() }));
vi.mock("../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
  useWorkspace: () => ({ open: vi.fn() }),
}));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
// The model's terms list none: they are named by their local names.
vi.mock("../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
// The project binds no view profile (AB-5): every row shows.
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getRoleItem: vi.fn().mockRejectedValue(new Error("no role bound")),
}));
vi.mock("../../chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }: { children: ReactNode }) => children,
  AskInChatButton: () => null,
}));

// A fictional register entry; no real person or source.
const TEXT = "Ortwin Fabelmann, cleric of Sonstwo.";
const DOCUMENT: SourceDocument = {
  ref: { documentId: "fictional", version: "v1" },
  corpusId: "fictional-corpus",
  key: "1/1",
  metadata: {},
  fullText: TEXT,
  unitContexts: new Map(),
  tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
  segments: [{ segmentPath: "head", segmentType: "head", text: TEXT, start: 0, end: TEXT.length }],
};
// What D serves for the entry that holds the set: its statements beside the document's text.
const SERVED = servedRegest(
  [
    {
      source: "fictional-thread#3",
      statements: [
        {
          number: 1,
          says: [
            ["urn:dmw:entity:ortwin", TYPE, "https://example.invalid/Cleric"],
            ["urn:dmw:entity:ortwin", LABEL, text("Ortwin Fabelmann")],
          ],
          words: [{ start: 0, end: 16, quote: "Ortwin Fabelmann", source: "urn:source:head" }],
        },
      ],
    },
  ],
  {
    document: { id: "fictional", version: "v1" },
    parts: [
      { key: "urn:source:whole", text: TEXT, start: null, end: null, parents: [] },
      { key: "urn:source:head", text: TEXT, start: 0, end: TEXT.length, parents: ["urn:source:whole"], kind: "head" },
    ],
  },
);
const AGENT_TEXT = "Instance data about document fictional@v1 against model content@c:";

it("shows a review's proposed statements beside their document's text, not the text an agent reads", async () => {
  // Spec: F154 (3 Nov, decided 10:54): the instance-data review step shows the proposed statements in the regest
  // component the Documents page uses, not the prompt text (`rendering.py`), with the Turtle one click away.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.mocked(readSourceDocument).mockResolvedValue(DOCUMENT);
  vi.mocked(getRegest).mockResolvedValue(SERVED);
  const payload = {
    kind: "human_step_requested",
    step: "fictional-review@1",
    instructions: "",
    inputs: [
      {
        slot: "instance_data",
        from_entry: 3,
        part: null,
        text: AGENT_TEXT,
        value: {
          output_kind: "instance_data",
          document: "fictional@v1",
          documents: [],
          model: `content@${"c".repeat(40)}`,
          statements: [
            {
              claim: "explicit",
              note: "",
              triples: [
                "<urn:dmw:entity:ortwin> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://example.invalid/Cleric> .",
                '<urn:dmw:entity:ortwin> <http://www.w3.org/2000/01/rdf-schema#label> "Ortwin Fabelmann" .',
              ],
              evidence: [{ segment: "fictional@v1#head", start: 0, end: 16, quote: "Ortwin Fabelmann" }],
            },
          ],
        },
      },
    ],
    response: { kind: "review_output", input: "instance_data" },
  } as unknown as HumanStepRequestedPayload;
  const context = {
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
  } as unknown as ThreadContextValue;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage("en");
    await act(async () => {
      root.render(
        createElement(
          MemoryRouter,
          null,
          createElement(
            SourceDocumentContext.Provider,
            { value: READ_THROUGH },
            createElement(
              ThreadContext.Provider,
              { value: context },
              createElement(HumanStepAnswer, { entry: { number: 4 } as ThreadEntry, payload }),
            ),
          ),
        ),
      );
      await Promise.resolve();
    });
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });
    expect(container.textContent).not.toContain(AGENT_TEXT);
    expect(getRegest).toHaveBeenCalledWith(
      "fictional-project",
      "fictional@v1",
      ["fictional-thread#3"],
      false,
      expect.any(AbortSignal),
    );
    const part = container.querySelector('section[aria-label="Head"]');
    // The text itself, without the labels of the bars drawn under it (Johannes, 4 Nov 10:46: statements' spans as bars).
    expect(
      [...(part?.querySelectorAll("[data-annotation-source]") ?? [])].map((piece) => piece.textContent).join(""),
    ).toContain(TEXT);
    expect(part?.querySelector("li[data-statements]")?.textContent).toContain("Ortwin Fabelmann");
    const turtle = [...container.querySelectorAll("details")].find(
      (element) => element.querySelector(":scope > summary")?.textContent === i18n.t("data.abox.technical"),
    );
    expect(turtle?.querySelector("pre")?.textContent).toContain(SERVED.results[0]?.statements[0]?.triples[0]);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
