// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { getRoleItem } from "../../../api/content/itemsApi";
import { getReview } from "../../../api/content/reviewsApi";
import { readSourceDocument, type SourceDocument } from "../../../api/content/sourcesApi";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import { getRegest } from "../../../api/knowledgeData/regestApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { answerHumanStep } from "../../../api/threads/threadsApi";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { LABEL, servedRegest, text } from "../../../vendor/regest-view/testing/servedRegest";
import { ItemNameContext, type ItemNameCache } from "../../items";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/knowledgeData/knowledgeDataApi", async (original) => ({
  ...(await original()),
  getExtraction: vi.fn(),
}));
vi.mock("../../../api/knowledgeData/regestApi", () => ({ getRegest: vi.fn() }));
vi.mock("../../../api/content/reviewsApi", async (original) => ({ ...(await original()), getReview: vi.fn() }));
vi.mock("../../../api/content/sourcesApi", async (original) => ({
  ...(await original()),
  readSourceDocument: vi.fn(),
}));
vi.mock("../../../api/content/ontologyApi", async (original) => ({
  ...(await original()),
  listOntologyTerms: () => Promise.resolve({ terms: [] }),
}));
vi.mock("../../../api/threads/threadsApi", async (original) => ({
  ...(await original()),
  answerHumanStep: vi.fn(() => Promise.resolve()),
}));
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  getRoleItem: vi.fn().mockRejectedValue(new Error("no role bound")),
}));
vi.mock("../../chatReferences", async (original) => ({
  ...(await original()),
  SelectionToChat: ({ children }: { children: ReactNode }) => children,
  AskInChatButton: () => null,
}));
vi.mock("../../../shell/workspace", () => ({
  WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children),
  useWorkspace: () => ({ open: vi.fn() }),
}));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ members: [], currentUserId: "user-you", nameOf: () => "Ada Fiktiva" }),
}));
vi.mock("../../items", async (original) => ({
  ...(await original()),
  ItemReferenceName: ({ reference }: { reference: string }) => createElement("span", null, reference),
}));
vi.mock("../../sources", async (original) => ({
  ...(await original()),
  DocumentVersionName: ({ reference }: { reference: string }) => createElement("span", null, `Document ${reference}`),
}));
vi.mock("../../versions", async (original) => ({
  ...(await original()),
  ContentVersionName: ({ reference }: { reference: string }) => createElement("span", null, reference),
}));

/** One accepted fictional result, as `GET …/extractions/{source}` decodes it. */
const RESULT = {
  source: "run-7#4",
  threadId: "run-7",
  document: "fictional@v1",
  model: "content@c1",
  recordedAt: "2026-11-12T09:00:00Z",
  statements: [],
  instanceStatements: [{}, {}],
  decisions: [],
  generation: { kind: "agent_turn", requestedBy: "user-ada", host: "user-ada", workflow: "fictional-extract@2" },
} as unknown as Extraction;

/** A person step that reviews `value` under `slot`. */
function reviewStep(value: unknown): HumanStepRequestedPayload {
  return {
    kind: "human_step_requested",
    step: "fictional-review@1",
    instructions: "",
    inputs: [{ slot: "release", from_entry: 3, part: null, text: "release request", value }],
    response: { kind: "review_output", input: "release" },
  } as unknown as HumanStepRequestedPayload;
}
const RELEASE = reviewStep({
  output_kind: "value",
  value_kind: "release_request",
  digest: "d",
  value: {
    model_version: "c1",
    members: ["run-7#4"],
    expected_latest_version: 0,
    metadata: { title: "Fictional register", licence: "CC-BY-4.0", description: "", keywords: [] },
    publish_to_researchspace: false,
  },
});

const pending = <T>() => new Promise<T>(() => undefined);

/** The shell's item names, as a view of annotations reads its label list's name; fictional: none known. */
const NAMES = { nameOf: () => Promise.resolve(null), clear: () => undefined } as unknown as ItemNameCache;

async function render(
  payload: HumanStepRequestedPayload,
): Promise<{ host: HTMLElement; confirm: () => HTMLButtonElement | undefined; unmount: () => Promise<void> }> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const context = {
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
    nameOf: () => "Ada",
  } as unknown as ThreadContextValue;
  const host = document.createElement("div");
  const root = createRoot(host);
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          ItemNameContext.Provider,
          { value: NAMES },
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
      ),
    );
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  const confirm = () =>
    [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("threads.humanStep.confirm"));
  return {
    host,
    confirm,
    unmount: async () => {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
    },
  };
}

/** Whether Confirm is there and can't be pressed; a missing Confirm fails, so it can't pass by vanishing. */
function unavailable(button: HTMLButtonElement | undefined): boolean {
  expect(button).toBeDefined();
  return button?.disabled === true || button?.getAttribute("aria-disabled") === "true";
}

it("lets no one confirm a release while its results are still loading, and says why it waits", async () => {
  // Spec: the orchestrator, 17 Nov (Sol r7/r8 P1): what a step shows as the thing confirmed must
  // be fully shown before the answer can be sent; while loading the button says why it waits.
  vi.mocked(getExtraction).mockReturnValue(new Promise<Extraction>(() => undefined));
  const { host, confirm, unmount } = await render(RELEASE);
  try {
    expect(unavailable(confirm())).toBe(true);
    expect(host.textContent).toContain(i18n.t("common.shownToConfirm.loading"));
  } finally {
    await unmount();
  }
});

it("shows a failed load with Try again and no Confirm, and allows Confirm once the retry shows the results", async () => {
  // Spec: as above; after a failure the person sees it with Try again and still cannot confirm;
  // after a successful retry they can.
  vi.mocked(getExtraction)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockResolvedValue(RESULT);
  const { host, confirm, unmount } = await render(RELEASE);
  try {
    expect(unavailable(confirm())).toBe(true);
    expect(host.textContent).toContain(i18n.t("common.shownToConfirm.failed"));
    const retry = [...host.querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"));
    expect(retry).toBeDefined();
    await act(async () => {
      retry?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(host.textContent).toContain("Document fictional@v1");
    expect(unavailable(confirm())).toBe(false);
  } finally {
    await unmount();
  }
});

it("sends no answer for a press on Confirm while the results load or after they failed to, and one once they are shown", async () => {
  // Spec: the orchestrator, 17 Nov (Sol r7/r8 P1, and the walk on 710adf694, which could not catch the moment): a press
  // while the summary loads or failed does nothing; the answer goes only once the person saw what they confirm.
  vi.mocked(answerHumanStep).mockClear();
  vi.mocked(getExtraction)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockReturnValueOnce(pending())
    .mockResolvedValue(RESULT);
  const failed = await render(RELEASE);
  try {
    await act(async () => {
      failed.confirm()?.click();
      await Promise.resolve();
    });
    expect(failed.host.textContent).toContain(i18n.t("common.shownToConfirm.failed"));
    const retry = [...failed.host.querySelectorAll("button")].find(
      (button) => button.textContent === i18n.t("errors.retry"),
    );
    await act(async () => {
      retry?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(failed.host.textContent).toContain(i18n.t("common.shownToConfirm.loading"));
    await act(async () => {
      failed.confirm()?.click();
      await Promise.resolve();
    });
    expect(answerHumanStep).not.toHaveBeenCalled();
  } finally {
    await failed.unmount();
  }

  const shown = await render(RELEASE);
  try {
    await act(async () => {
      shown.confirm()?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(answerHumanStep).toHaveBeenCalledTimes(1);
  } finally {
    await shown.unmount();
  }
});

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

const INSTANCE_DATA = {
  output_kind: "instance_data",
  document: "fictional@v1",
  documents: [],
  model: `content@${"c".repeat(40)}`,
  statements: [
    {
      claim: "explicit",
      note: "",
      triples: ['<urn:dmw:entity:ortwin> <http://www.w3.org/2000/01/rdf-schema#label> "Ortwin Fabelmann" .'],
      evidence: [{ segment: "fictional@v1#head", start: 0, end: 16, quote: "Ortwin Fabelmann" }],
    },
  ],
};

// What D serves for the entry that holds INSTANCE_DATA, beside the document's text.
vi.mocked(getRegest).mockResolvedValue(
  servedRegest(
    [
      {
        source: "fictional-thread#3",
        statements: [
          {
            number: 1,
            says: [["urn:dmw:entity:ortwin", LABEL, text("Ortwin Fabelmann")]],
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
  ),
);

it.each([
  [
    "a change set",
    { output_kind: "change_set", change_set_id: "change-1", head: "head-1", collection: "project_content" },
    true,
  ],
  [
    "annotations",
    {
      output_kind: "annotations",
      document: "fictional@v1",
      label_list: "labels@v1",
      annotations: [
        { segment: "fictional@v1#head", start: 0, end: 16, quote: "Ortwin Fabelmann", label: "person", note: "" },
      ],
    },
    true,
  ],
  ["instance data", INSTANCE_DATA, true],
  // The rule binds only what reports itself, so a plain text review is confirmed at once.
  ["plain text", { output_kind: "value", value_kind: "text", value: "A fictional note." }, false],
])(
  "holds Confirm while the %s it confirms is still loading, and lets it go once shown",
  async (_kind, value, loads) => {
    // Spec: as above, for every view a step embeds that loads (Sol r9 P1): the change set's review,
    // the annotations' and the statements' document text.
    let showDocument: (document: SourceDocument) => void = () => undefined;
    vi.mocked(getReview).mockReturnValue(pending());
    vi.mocked(readSourceDocument).mockReturnValue(
      new Promise<SourceDocument>((resolve) => {
        showDocument = resolve;
      }),
    );
    const { confirm, unmount } = await render(reviewStep(value));
    try {
      expect(confirm()).toBeDefined();
      expect(unavailable(confirm())).toBe(loads);
      if (value.output_kind !== "change_set") {
        await act(async () => {
          showDocument(DOCUMENT);
          await new Promise((resolve) => setTimeout(resolve, 0));
        });
        expect(unavailable(confirm())).toBe(false);
      }
    } finally {
      await unmount();
    }
  },
);

it("holds Confirm while the statements wait for the project's view profile, though their text is shown", async () => {
  // Spec: Sol r10 P1: the statements are laid out only once the view profile and the data
  // model's terms are read (AB-5); until then the text shows without them, so Confirm waits.
  let settleProfile: () => void = () => undefined;
  vi.mocked(readSourceDocument).mockResolvedValue(DOCUMENT);
  vi.mocked(getRoleItem).mockReturnValueOnce(
    new Promise((_resolve, reject) => {
      settleProfile = () => {
        reject(new Error("no role bound"));
      };
    }),
  );
  const { confirm, unmount } = await render(reviewStep(INSTANCE_DATA));
  try {
    expect(unavailable(confirm())).toBe(true);
    await act(async () => {
      settleProfile();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(unavailable(confirm())).toBe(false);
  } finally {
    await unmount();
  }
});
