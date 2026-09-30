import { assertionEvidence, modelProposal, modellingStage, planProposal, stageCheckpoint, stageCheckpointItem, tboxProposal } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { StageCheckpoint, StageReviewDetail, StageReviewGate } from "../../threads/types";
import { checkpointSourceDocumentsByRun } from "../../threads/search";
import StageReviewPanel from "./StageReviewPanel";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("./ThreadDraftEditor", () => ({ __esModule: true, default: ({ text, editable }: {
  text: string; editable: boolean;
}) => <div data-testid="frozen-annotation">{text}:{String(editable)}</div> }));

const gate: StageReviewGate = { attempt_id: "attempt-1", stage_id: "ontology",
  checkpoint_item_id: "checkpoint-1", checkpoint_sha256: "a".repeat(64) };
const leaf: StageCheckpoint = { schema_version: 1, run_id: "run-1", input_sha256: "b".repeat(64),
  prompt_sha256: "c".repeat(64), prompt_source_sha256: "1".repeat(64),
  ordinal: 1, previous_checkpoint_sha256: null,
  stage: modellingStage({ stage_id: "ontology", proposal_kind: "tbox", source_id: null,
    proposal: tboxProposal({ summary: "Ontology gate output", tbox: "<urn:x> <urn:p> <urn:y> ." }),
    report: { valid: true, issues: [] } }), bound_inputs_sha256: "d".repeat(64),
  rendered_messages_sha256: "e".repeat(64), calls_used: 1, estimated_tokens_used: 50,
  checkpoint_sha256: gate.checkpoint_sha256 };
const detail: StageReviewDetail = { gate, stage_leaves: [leaf],
  source_refs: [{ source_id: "source-a", document: { project_id: "rg", corpus_id: "rg",
    document_id: "RG-1", revision: `r${"1".repeat(64)}`, text_sha256: "8".repeat(64) } }], annotation_sources: [],
  bound_inputs: [{ port: "plan", producer_id: "plan", kind: "plan", sha256: "f".repeat(64),
    proposal: planProposal({ summary: "Frozen plan" }) }] };
const client = (response: StageReviewDetail): ApiClient => ({ get: jest.fn().mockResolvedValue(response),
  post: jest.fn(), put: jest.fn() });

test("frozen stage and bound input are shown; changes need a reason and continue carries a note", async () => {
  const onDecision = jest.fn(async () => true);
  render(<StageReviewPanel api={client(detail)} threadId="thread-1" gate={gate} busy={false}
    onDecision={onDecision} />);
  expect(await screen.findByText("Ontology gate output")).toBeTruthy();
  expect(screen.getByText("plan")).toBeTruthy();
  const sourceRow = screen.getAllByRole("listitem").find(row => within(row).queryByText("RG-1"));
  expect(sourceRow).toBeTruthy();
  expect(within(sourceRow!).getByText(/11111111/)).toBeTruthy();
  expect(within(sourceRow!).queryByText("source-a")).toBeNull();
  expect(within(sourceRow!).queryByText("8".repeat(64))).toBeNull();
  expect(screen.getByTitle(`r${"1".repeat(64)}`)).toBeTruthy();
  const changes = screen.getByRole("button", { name: "threads.stageReviewChanges" }) as HTMLButtonElement;
  expect(changes.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("threads.stageReviewReason"), { target: { value: "  Fix term  " } });
  fireEvent.click(changes);
  await waitFor(() => expect(onDecision).toHaveBeenCalledWith("changes_requested", "Fix term"));
  fireEvent.click(screen.getByRole("button", { name: "threads.stageReviewContinue" }));
  await waitFor(() => expect(onDecision).toHaveBeenCalledWith("continue", "Fix term"));
});

test("stale checkpoint response cannot be reviewed", async () => {
  const onDecision = jest.fn(async () => true);
  render(<StageReviewPanel api={client({ ...detail, stage_leaves: [{ ...leaf,
    checkpoint_sha256: "9".repeat(64) }] })} threadId="thread-1" gate={gate} busy={false}
    onDecision={onDecision} />);
  expect((await screen.findByRole("alert")).textContent).toContain("threads.stageReviewStale");
  expect(screen.queryByRole("button", { name: "threads.stageReviewContinue" })).toBeNull();
  expect(onDecision).not.toHaveBeenCalled();
});

test("a pending decision cannot be sent twice", async () => {
  let finish!: (value: boolean) => void;
  const onDecision = jest.fn(() => new Promise<boolean>(resolve => { finish = resolve; }));
  render(<StageReviewPanel api={client(detail)} threadId="thread-1" gate={gate} busy={false}
    onDecision={onDecision} />);
  await screen.findByText("Ontology gate output");
  const button = screen.getByRole("button", { name: "threads.stageReviewContinue" });
  fireEvent.click(button);
  fireEvent.click(button);
  expect(onDecision).toHaveBeenCalledTimes(1);
  finish(true);
  await waitFor(() => expect((button as HTMLButtonElement).disabled).toBe(false));
});

test("annotation gate renders spans against frozen prepared source text", async () => {
  const annotationGate = { ...gate, stage_id: "annotate" };
  const annotationLeaf: StageCheckpoint = { ...leaf, stage: modellingStage({ stage_id: "annotate", source_id: "source-a",
    proposal_kind: "annotation", report: { valid: true, issues: [] },
    proposal: { header: [{ type: "PERSON", value: "Ada", start: 0, end: 3 }], subentries: [] } }) };
  const annotationDetail: StageReviewDetail = { ...detail, gate: annotationGate,
    stage_leaves: [annotationLeaf], bound_inputs: [], annotation_sources: [{ source_id: "source-a",
      header: { text: "Ada frozen source", start: 0, end: 17 }, subentries: [], allowed_labels: ["PERSON"] }] };
  render(<StageReviewPanel api={client(annotationDetail)} threadId="thread-1" gate={annotationGate}
    busy={false} onDecision={jest.fn(async () => true)} />);
  expect(await screen.findByText("Ada frozen source:false")).toBeTruthy();
});

test("paused stage resolves discovered evidence alias from an earlier frozen search checkpoint", async () => {
  const onOpenDocument = jest.fn();
  const receipt = { project_id: "rg", corpus_id: "rg", query: "petition", normalized_query: "petition",
    query_mode: "terms_any", ranking: "text_score_desc", limit: 1, visibility_version: 1,
    candidate_count: 1, candidate_cap: 20, incomplete: false, omission_reasons: [],
    hits: [{ score: 2, source: { source_id: "source-discovered",
      document: { project_id: "rg", corpus_id: "rg", document_id: "RG-17",
        revision: "rev-17", text_sha256: "7".repeat(64) }, text: "Frozen petition", segments: [] } }] };
  const searchLeaf: StageCheckpoint = { ...leaf, stage: modellingStage({ stage_id: "ontology", proposal_kind: "model",
    proposal: modelProposal({ evidence: [assertionEvidence({ source_id: "source-discovered", segment_id: "part-1",
      quote: "Frozen petition", basis: "explicit" })] }), report: { valid: true, issues: [] } }) };
  const priorSourceDocuments = checkpointSourceDocumentsByRun([stageCheckpointItem({
    item_id: "previous-checkpoint", type: "stage_checkpoint", sequence: 1, created_at: "",
    body: stageCheckpoint({ ...leaf, run_id: "attempt-1", stage: modellingStage({ stage_id: "search", transcript: [
      { role: "assistant", tool_calls: [{ id: "search-1", name: "corpus_search" }] },
      { role: "tool", tool_call_id: "search-1", content: JSON.stringify(receipt) },
    ] }) }),
  })]).get("attempt-1");
  render(<StageReviewPanel api={client({ ...detail, stage_leaves: [searchLeaf] })}
    threadId="thread-1" gate={gate} busy={false} onOpenDocument={onOpenDocument}
    priorSourceDocuments={priorSourceDocuments}
    onDecision={jest.fn(async () => true)} />);
  const evidenceLink = await screen.findByRole("button", { name: "RG-17" });
  expect(evidenceLink.title).toContain("threads.searchReceiptOpenCurrent");
  expect(evidenceLink.title).toContain("source-discovered");
  fireEvent.click(evidenceLink);
  expect(onOpenDocument).toHaveBeenCalledWith("RG-17");
});
