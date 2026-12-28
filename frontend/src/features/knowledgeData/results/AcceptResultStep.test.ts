// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getExtraction } from "../../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { answerHumanStep } from "../../../api/threads/threadsApi";
import { UiErrorException } from "../../../errors/uiError";
import AcceptResultStep from "./AcceptResultStep";

/**
 * Spec (E4; workflow-design-proposal.md 0.4, review_vita: one accept decision; the server's
 * `decided_assembly`): "Accept the knowledge data" over an assembled vita shows the vita from
 * its parts' results and decides them all with one answer, the same answer a single result
 * takes. Found by loop L-B: the step read the manifest as a result key and showed nothing to
 * decide. Fictional data only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({ getExtraction: vi.fn() }));
vi.mock("../../../api/threads/threadsApi", () => ({ answerHumanStep: vi.fn(), readEntries: vi.fn() }));
vi.mock("../abox/ABoxView", () => ({
  default: ({ subject }: { subject: { document: string; sources: readonly string[]; assembled?: boolean } }) =>
    createElement(
      "p",
      { "data-testid": "abox" },
      `${subject.assembled === true ? "assembled" : "single"}:${subject.document}:${subject.sources.join(",")}`,
    ),
}));

const RUN = "01a00000-0000-7000-8000-0000000000aa";
const UNIT = "01a00000-0000-7000-8000-0000000000bb";
const VITA = `01a00000-0000-7000-8000-0000000000cc@${"c".repeat(40)}`;
const PART = `${UNIT}#9`;
const SECOND = `${UNIT}#12`;
const TRIPLE = '<urn:dmw:entity:ortwin> <http://www.w3.org/2000/01/rdf-schema#label> "Ortwin" .';

const manifest = (complete: boolean) => ({
  format: "dmw-abox-batch/1",
  vita: VITA,
  plan_digest: `sha256-jcs:${"a".repeat(64)}`,
  required_units: complete ? ["u1"] : ["u1", "u2"],
  part_outputs: [PART],
  complete,
  missing_units: complete ? [] : ["u2"],
  membership: [[PART]],
  digest: `sha256-jcs:${"b".repeat(64)}`,
  assembly_tool: "assemble_vita_abox@1",
});

const request = (complete: boolean): HumanStepRequestedPayload => requestOf(manifest(complete));

/** A vita in two parts, both current: one statement both parts make. */
const TWO_PARTS = {
  ...manifest(true),
  required_units: ["u1", "u2"],
  part_outputs: [PART, SECOND],
  membership: [[PART, SECOND].sort()],
};

const requestOf = (content: object): HumanStepRequestedPayload => ({
  kind: "human_step_requested",
  step_key: "review_vita",
  step: `fictional-accept@${"d".repeat(40)}`,
  instructions: "Accept or reject the vita.",
  response: { kind: "decide_results", input: "vita" },
  inputs: [
    {
      slot: "vita",
      from_entry: 17,
      part: "assembly",
      text: "Assembled vita",
      value: {
        output_kind: "value",
        value_kind: "item",
        digest: `sha256-jcs:${"e".repeat(64)}`,
        value: {
          ref: null,
          kind: "artifact",
          content: {
            kind: "artifact",
            name: "Assembled vita",
            media_type: "application/json",
            schema: "dmw-abox-batch/1",
            derived_from: [],
            content,
          },
        },
      },
    },
  ],
});

const entry = {
  number: 22,
  thread_id: RUN,
  at: "2026-11-03T09:00:00Z",
  author: { kind: "system" },
  payload: request(true),
} as unknown as ThreadEntry;

const part = (canDecide: boolean, changes: Partial<Extraction> = {}): Extraction => ({
  lineage: { acceptedHead: null, pending: [] },
  workingStateOf: null,
  superseded: [],
  skipped: [],
  source: PART,
  iri: "urn:fictional:result",
  provenanceGraph: "urn:fictional:provenance",
  state: "proposed",
  recordedAt: "2026-11-03T08:59:00Z",
  projectId: "fictional-project",
  threadId: UNIT,
  outputEntry: 9,
  document: VITA,
  labelList: null,
  generation: {
    kind: "human_review",
    reviewer: "ada",
    requestEntry: 8,
    resultEntry: 9,
  } as unknown as Extraction["generation"],
  statements: [],
  instanceStatements: [
    {
      number: 1,
      iri: "urn:fictional:statement",
      note: "",
      triples: [TRIPLE],
      evidence: [{ segment: `${VITA}#head.1`, segmentIri: "urn:fictional:segment", start: 0, end: 6, quote: "Ortwin" }],
    },
  ],
  model: `fictional-model@${"f".repeat(40)}`,
  decisions: [],
  mappingVersion: "1",
  assertionDigest: "sha256:a",
  provenanceDigest: "sha256:b",
  canDecide,
  review: null,
  ...changes,
});

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

async function render(payload: HumanStepRequestedPayload): Promise<void> {
  await act(async () => {
    root.render(createElement(AcceptResultStep, { threadId: RUN, entry: { ...entry, payload }, payload }));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

const button = (label: string) =>
  [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);

it("shows an assembled vita from its parts and accepts it with one answer", async () => {
  vi.mocked(getExtraction).mockResolvedValue(part(true));
  vi.mocked(answerHumanStep).mockResolvedValue(entry);
  await render(request(true));

  expect(getExtraction).toHaveBeenCalledExactlyOnceWith(PART, expect.anything());
  // The vita is D's to assemble and serve, from the parts the manifest names (M4 P2).
  expect(container.querySelector('[data-testid="abox"]')?.textContent).toBe(`assembled:${VITA}:${PART}`);
  // Its parts are instance data: accepting merges them, as for one result; with no newer proposal, at once.
  await act(async () => {
    button("data.lineage.merge")?.click();
    await Promise.resolve();
  });

  expect(answerHumanStep).toHaveBeenCalledExactlyOnceWith(
    RUN,
    expect.objectContaining({ answersEntry: 22, choice: "accept", result: null }),
  );
});

it("puts the decision above the statements, where the person sees it without reading to the end", async () => {
  // Spec: usability round 1 (4 Nov), P1 on Demo 2's accept step: Merge, Reject and Talk sat only at the end of an
  // 11,898 px card; a review's action bar comes first (Demo 1's review, O1).
  vi.mocked(getExtraction).mockResolvedValue(part(true));
  await render(request(true));
  const statements = container.querySelector('[data-testid="abox"]');
  const merge = button("data.lineage.merge");
  expect(statements).not.toBeNull();
  expect(merge?.compareDocumentPosition(statements as Node) ?? 0).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
});

it("offers no accept for a vita assembled from only some of its parts", async () => {
  vi.mocked(getExtraction).mockResolvedValue(part(true));
  await render(request(false));

  // Counted, never named by its key: P-F, no internal name on the screen.
  expect(container.textContent).toContain("batches.partsMissing");
  expect(container.textContent).not.toContain("u2");
  expect(button("data.lineage.merge")?.disabled).toBe(true);
  expect(button("data.curation.reject")).toBeDefined();
});

it("names each statement the checks block on, by its words in the text, with the reason", async () => {
  // Spec: REV-05 (review of 10 Nov); `acceptance_checks.py` puts the blocked statements in `details.problems`, each
  // with its result, its index (counting from 0) and the checker's reason; the error text promises they are named.
  vi.mocked(getExtraction).mockResolvedValue(part(true));
  const reason = "Shapes violation at <urn:dmw:entity:ortwin>: A person needs a birth date.";
  vi.mocked(answerHumanStep).mockRejectedValue(
    new UiErrorException({
      kind: "problem",
      problem: {
        type: "urn:dmw:error:acceptance_blocked_by_checks",
        title: "",
        status: 409,
        detail: "",
        instance: "/",
        requestId: "",
        code: "acceptance_blocked_by_checks",
        details: {
          status: "fail",
          extractions: [PART],
          problems: [
            { extraction: PART, index: 0, reason },
            { extraction: null, index: null, reason: "The reasoning did not run on this result." },
          ],
        },
      },
    }),
  );
  await render(request(true));
  await act(async () => {
    button("data.lineage.merge")?.click();
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });

  const items = [...container.querySelectorAll('ul[aria-label="data.curation.blockedStatements"] li')].map(
    (item) => item.textContent,
  );
  expect(items).toEqual([`Ortwin — ${reason}`, "The reasoning did not run on this result."]);
  // The decision stays: the person may still reject.
  expect(button("data.curation.reject")).toBeDefined();
});

it.each([
  ["accept", ""],
  ["reject", "Wrong."],
] as const)("finishes a %s a stop cut off between the vita's parts", async (kind, comment) => {
  // Spec: Sol r1 W1. The server decides the parts one by one and finds a decision made with
  // the same answer again; the decided part may no longer be decided, the other still waits.
  const decided = part(false, {
    state: kind === "accept" ? "accepted" : "rejected",
    decisions: [
      { supersededBy: null, decisionId: "decision-1", kind, curator: "ada", comment, at: "2026-11-03T09:01:00Z" },
    ],
  });
  const waiting = part(true, { source: SECOND, outputEntry: 12 });
  vi.mocked(getExtraction).mockImplementation((source) => Promise.resolve(source === PART ? decided : waiting));
  vi.mocked(answerHumanStep).mockResolvedValue(entry);
  await render(requestOf(TWO_PARTS));

  const record = button("data.review.record");
  expect(record).toBeDefined();
  await act(async () => {
    record?.click();
    await Promise.resolve();
  });

  expect(answerHumanStep).toHaveBeenCalledExactlyOnceWith(
    RUN,
    expect.objectContaining({
      answersEntry: 22,
      choice: kind,
      comment: comment === "" ? null : comment,
      clientRequestId: `result-22-${kind}`,
    }),
  );
});
