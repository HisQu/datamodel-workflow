import { aboxProposal, annotationOutput, artifactReviewItem, assertionEvidence, assistantSummary, attemptItem, carryForwardItem, checkerReport, continuationPreview, cqReviewItem, draftItem, durableCandidate, extractionException, extractionOutput, extractionReviewItem, modelProposal, modelReviewItem, modellingOutput, modellingStage, planProposal, preparedInputs, shaclProposal, stageCheckpointItem, stageReviewItem, statusItem, tboxProposal, userMessageItem, verificationArtifact } from "../../threads/testFixtures";
import React from "react";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ThreadDetail from "./ThreadDetail";
import { ArtifactRef, sourceDocumentsForDraft, StageCheckpoint, Thread, ThreadItem } from "../../threads/types";
import { ApiClient } from "../../api/client";
import { clearThreadWorkspaceMemory } from "../../threads/workspaceMemory";

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }),
}));
jest.mock("./RecipeControl", () => ({ __esModule: true, default: ({ onChoiceChange }: {
  onChoiceChange: (choice: { owner_id: string; set_id: string; commit_sha: string }) => void;
}) => <button onClick={() => onChoiceChange({ owner_id: "owner", set_id: "saved", commit_sha: "c".repeat(40) })}>
  select saved recipe</button> }));

beforeEach(() => {
  clearThreadWorkspaceMemory();
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});
afterEach(() => jest.restoreAllMocks());

const thread = (id: string, itemId: string): Thread => ({
  current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: id,
  task: "annotation",
  branch: "main",
  documents: [{ project_id: "rg", corpus_id: "rg", document_id: id, revision: "v1", text_sha256: "a".repeat(64) }],
  status: "needs_review",
  revision: 3,
  current_draft: { item_id: itemId, revision: 1 },
  created_at: "2026-09-23T00:00:00Z",
  updated_at: "2026-09-23T00:00:00Z",
});

const items = (itemId: string, value: string): Array<ReturnType<typeof draftItem>> => [draftItem({
  item_id: itemId,
  sequence: 2,
  type: "draft",
  created_at: "2026-09-23T00:00:00Z",
  body: { content: annotationOutput({ draft: { header: [{ type: "Person", value }], subentries: [] }, report: { valid: true, issues: [] } }) },
})];

const actions = {
  loading: false,
  busy: false,
  error: null,
  conflict: false,
  ownerId: "owner",
  onRetryLoad: jest.fn(),
  onEdit: jest.fn(async () => true),
  onAccept: jest.fn(async () => {}),
  onRetry: jest.fn(async () => {}),
  onStatus: jest.fn(async () => {}),
  onGenerateSaved: jest.fn(),
  onAddMessage: jest.fn(async () => true),
};

test("a failed modelling run can retry its frozen inputs without opening a new attempt form", () => {
  const onRetry = jest.fn(async () => {});
  const onGenerateSaved = jest.fn();
  const failed: Thread = { ...thread("model", "none"), task: "datamodel", status: "failed", current_draft: null };
  const props = { ...actions, thread: failed, items: [], onRetry, onGenerateSaved };
  const view = render(<ThreadDetail {...props} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.retryGeneration" }));
  expect(onRetry).toHaveBeenCalledTimes(1);
  expect(onGenerateSaved).not.toHaveBeenCalled();
  view.rerender(<ThreadDetail {...props} busy />);
  expect((screen.getByRole("button", { name: "threads.retryGeneration" }) as HTMLButtonElement).disabled).toBe(true);
  view.rerender(<ThreadDetail {...props} thread={{ ...failed, pending_stage_review: {
    attempt_id: "attempt", stage_id: "plan", checkpoint_item_id: "checkpoint", checkpoint_sha256: "a".repeat(64),
  } }} />);
  expect(screen.queryByRole("button", { name: "threads.retryGeneration" })).toBeNull();
});

test("annotation editing stays bound to the producing attempt when a later attempt exists", () => {
  const draft = items("draft-A", "Alice")[0];
  draft.body.attempt_id = "attempt-A";
  const annotation = draft.body.content;
  if (!annotation || !("draft" in annotation) || !annotation.draft) throw new Error("expected annotation draft");
  annotation.draft.header[0] = { type: "Person", value: "Alice", start: 0, end: 5 };
  const attempt = attemptItem({ item_id: "attempt-A", sequence: 1, type: "attempt", created_at: "",
    body: { prepared: { header: { start: 0, end: "Alice petitions.".length, text: "Alice petitions." }, subentries: [], allowed_labels: ["Person"] } } });
  const later = { ...attempt, item_id: "attempt-B", sequence: 3,
    body: { ...attempt.body, prepared: { header: { start: 0, end: "Unrelated replacement text.".length, text: "Unrelated replacement text." }, subentries: [], allowed_labels: ["Place"] } } };
  const view = render(<ThreadDetail {...actions} thread={thread("A", "draft-A")} items={[attempt, draft, later]} />);
  // The data attribute identifies rendered annotation source spans and has no accessible role.
  // eslint-disable-next-line testing-library/no-container, testing-library/no-node-access -- Verify only the source-marked spans contribute the rendered annotation text.
  expect(Array.from(view.container.querySelectorAll("[data-annotation-source]"))
    .map(node => node.textContent).join("")).toBe("Alice petitions.");
  expect(screen.queryByText("Unrelated replacement text.")).toBeNull();
  fireEvent.click(screen.getByText("Alice"));
  expect(screen.getByRole("option", { name: "Person" })).toBeTruthy();
  expect(screen.queryByRole("option", { name: "Place" })).toBeNull();
});

test("a modelling question links back to the exact extraction draft", () => {
  const onOpenThread = jest.fn();
  const question = { ...thread("question", "none"), task: "datamodel" as const, current_draft: null,
    continuation_source: { thread_id: "extract-source", revision: 7 } };
  const history: ThreadItem[] = [carryForwardItem({ item_id: "carry", sequence: 1, type: "carry_forward", created_at: "",
    body: { source_thread_id: "extract-source", context: continuationPreview({ extraction_exception: extractionException({
      source_thread_id: "extract-source", draft_item_id: "saved-extraction", draft_revision: 3,
    }) }) } })];
  render(<ThreadDetail {...actions} thread={question} items={history} onOpenThread={onOpenThread} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.openSourceExtractionDraft" }));
  expect(onOpenThread).toHaveBeenCalledWith("extract-source");
});

test("requested changes and explicit continuation allow a human correction but closed models do not", () => {
  const model: Thread = { ...thread("model", "draft"), task: "datamodel", status: "needs_input" };
  const draft: ThreadItem = draftItem({ item_id: "draft", sequence: 2, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "datamodel", schema_version: 1,
      selected_model_stage_id: "model", stages: [modellingStage({ stage_id: "model", proposal_kind: "model",
        report: { valid: true, issues: [] }, proposal: modelProposal({ tbox: "saved TBox", abox: "saved ABox", shapes: "" }) })] }) } });
  const review: ThreadItem = modelReviewItem({ item_id: "review", sequence: 3, type: "model_review", created_at: "",
    body: { draft_item_id: "draft", draft_revision: 1, decision: "changes_requested" } });
  const props = { ...actions, thread: model, items: [draft, review], onEditModel: jest.fn(async () => true) };
  const view = render(<ThreadDetail {...props} />);
  expect(screen.getByRole("button", { name: "threads.editModelRdf" })).toBeTruthy();
  view.rerender(<ThreadDetail {...props} thread={{ ...model, status: "accepted" }} />);
  expect(screen.queryByRole("button", { name: "threads.editModelRdf" })).toBeNull();
  view.rerender(<ThreadDetail {...props} items={[draft, { ...review, body: { ...review.body, decision: "reviewed" } }]} />);
  expect(screen.getByRole("button", { name: "threads.editModelRdf" })).toBeTruthy();
});

test("saved-thread recipe selection remains when the run panel closes", () => {
  const model = { ...thread("model", "none"), task: "datamodel" as const, current_draft: null, status: "needs_input" as const };
  const props = { ...actions, api: {} as import("../../api/client").ApiClient, thread: model, items: [] };
  const panel = (open: boolean) => <ThreadDetail {...props} generationPanel={recipe => open ?
    <output data-testid="pinned-recipe">{recipe?.set_id ?? "installed"}</output> : null} />;
  const view = render(panel(true));
  fireEvent.click(screen.getByRole("button", { name: "select saved recipe" }));
  expect(screen.getByTestId("pinned-recipe").textContent).toBe("saved");
  view.rerender(panel(false));
  view.rerender(panel(true));
  expect(screen.getByTestId("pinned-recipe").textContent).toBe("saved");
});

test("a CQ decision being edited survives a running thread receiving a new draft", () => {
  const model = { ...thread("model", "none"), task: "datamodel" as const, status: "running" as const,
    current_draft: null };
  const oldDraft: ThreadItem = draftItem({ item_id: "draft-old", sequence: 2, type: "draft", created_at: "2026-09-28T09:00:00Z",
    body: { revision: 1, content: modellingOutput({ kind: "datamodel", schema_version: 1, stages: [
      modellingStage({ stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
        proposal: { questions: [{ id: "q1", question: "Who petitioned?", rationale: "Text names them.",
          scope: "document" }], unresolved: [] } }),
    ] }) } });
  const props = { ...actions, thread: model, items: [oldDraft], onSaveCQ: jest.fn(async () => true) };
  const view = render(<ThreadDetail {...props} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-old:1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.change(screen.getByLabelText("threads.cqResult"), { target: { value: "Which person petitioned?" } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Clarify person." } });
  const nextDraft: ThreadItem = { ...oldDraft, item_id: "draft-new", sequence: 4,
    body: { ...oldDraft.body, revision: 1 } };
  view.rerender(<ThreadDetail {...props} thread={{ ...model, status: "needs_review", revision: 6,
    current_draft: { item_id: "draft-new", revision: 1 } }} items={[oldDraft, nextDraft]} />);
  expect((screen.getByLabelText("threads.cqBaseSource") as HTMLSelectElement).value).toBe("draft:draft-old:1:cq-1");
  expect(screen.getByDisplayValue("Which person petitioned?")).toBeTruthy();
  expect(screen.getByDisplayValue("Clarify person.")).toBeTruthy();
});

test("a saved CQ-only draft shows its selected questions and distinct review without model actions", () => {
  const onReviewModel = jest.fn(async () => {});
  const model = { ...thread("model", "cq-new"), task: "datamodel" as const, status: "needs_review" as const };
  const old: ThreadItem = draftItem({ item_id: "cq-old", sequence: 2, type: "draft", created_at: "2026-09-28T09:00:00Z",
    body: { revision: 1, content: modellingOutput({ kind: "cqs", schema_version: 1, selected_cq_stage_id: "cq-final",
      report: { valid: true, issues: [] }, stages: [modellingStage({ stage_id: "cq-final", proposal_kind: "cq",
        report: { valid: true, issues: [] }, proposal: { questions: [{ id: "old", question: "Old question?", rationale: "Question supported by the fixture source." }], unresolved: [] } })] }) } });
  const current: ThreadItem = draftItem({ item_id: "cq-new", sequence: 3, type: "draft", created_at: "2026-09-28T10:00:00Z",
    body: { revision: 1, content: modellingOutput({ kind: "cqs", schema_version: 1, selected_cq_stage_id: "cq-final",
      report: { valid: true, issues: [] }, stages: [
        modellingStage({ stage_id: "cq-early", proposal_kind: "cq", report: { valid: true, issues: [] },
          proposal: { questions: [{ id: "wrong", question: "Unselected question?", rationale: "Question supported by the fixture source." }], unresolved: [] } }),
        modellingStage({ stage_id: "cq-final", proposal_kind: "cq", report: { valid: true, issues: [] },
          proposal: { questions: [{ id: "new", question: "Selected question?", rationale: "Question supported by the fixture source." }], unresolved: ["Uncertain source"] } }),
      ] }) } });
  const props = { ...actions, thread: model, items: [old, current], onReviewModel };
  const view = render(<ThreadDetail {...props} />);
  expect(screen.getByText("Selected question?")).toBeTruthy();
  expect(screen.queryByText("Unselected question?")).toBeNull();
  expect(screen.queryByText("threads.proposedTbox")).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
  expect(screen.getByText("threads.cqReviewNotice")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.markQuestionsReviewed" }));
  expect(onReviewModel).toHaveBeenCalledWith("reviewed");
  fireEvent.click(screen.getAllByText(/threads.draftActivity/)[0]);
  expect(screen.getByText("Old question?")).toBeTruthy();
  view.rerender(<ThreadDetail {...props} items={[old, current, cqReviewItem({ item_id: "cq-review", sequence: 4,
    type: "cq_review", created_at: "2026-09-28T11:00:00Z",
    body: { draft_item_id: "cq-new", draft_revision: 1, decision: "reviewed" } })]} />);
  expect(screen.queryByRole("button", { name: "threads.markQuestionsReviewed" })).toBeNull();
  expect(screen.getByText("threads.item.cq_review")).toBeTruthy();
  expect(within(screen.getAllByRole("region", { name: "threads.cqDraftReview" }).at(-1)!)
    .getByText("threads.reviewDecision.reviewed")).toBeTruthy();
});

test("a reloaded extraction draft shows evidence and gaps, records review only once, and never offers release", async () => {
  const onReviewExtraction = jest.fn(async () => {});
  const onOpenDocument = jest.fn();
  const extractionThread: Thread = { ...thread("RG-1", "draft-extract"), task: "extraction", status: "needs_review" };
  const extractionItems: ThreadItem[] = [attemptItem({ item_id: "attempt-extract", sequence: 1, type: "attempt", created_at: "",
    body: { prepared: { source: { source_id: "source-1", document: extractionThread.documents[0] } } } }),
    draftItem({ item_id: "draft-extract", sequence: 2, type: "draft", created_at: "",
    body: { attempt_id: "attempt-extract", revision: 1, content: extractionOutput({ kind: "extraction", schema_version: 1, status: "proposed",
      candidate_sha256: "a".repeat(64), run_input_sha256: "b".repeat(64),
      proposal: { summary: "One person named", abox: "<s> <p> <o> .", evidence: [assertionEvidence({ source_id: "source-1", segment_id: "header",
        start: 0, end: 5, quote: "Alice", subject_iri: "s", predicate_iri: "p", object: { kind: "uri", value: "o" },
        basis: "explicit" })] }, report: { valid: true, issues: [] }, checker_report: null,
      unassessed_cqs: ["cq_missing"], interpretation_present: false }) } })];
  const view = render(<ThreadDetail {...actions} thread={extractionThread} items={extractionItems}
    onReviewExtraction={onReviewExtraction} onOpenDocument={onOpenDocument} />);
  expect(screen.getAllByText("One person named")).toHaveLength(2);
  expect(screen.queryByText("<s> <p> <o> .")).toBeNull();
  fireEvent.click(screen.getByText("threads.extractionAbox"));
  expect(await screen.findByText("<s> <p> <o> .")).toBeTruthy();
  expect(screen.getByText("Alice")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "RG-1" }));
  expect(onOpenDocument).toHaveBeenCalledWith("RG-1");
  expect(screen.getByText("cq_missing")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.markReviewed" }));
  expect(onReviewExtraction).toHaveBeenCalledWith("reviewed");
  expect(screen.queryByRole("button", { name: "threads.accept" })).toBeNull();
  expect(screen.queryByRole("button", { name: /publish/i })).toBeNull();
  view.rerender(<ThreadDetail {...actions} thread={{ ...extractionThread, status: "accepted" }}
    items={[...extractionItems, extractionReviewItem({ item_id: "review-1", sequence: 3, type: "extraction_review", created_at: "",
      body: { draft_item_id: "draft-extract", draft_revision: 1, decision: "reviewed", authority: "draft" } })]}
    onReviewExtraction={onReviewExtraction} onOpenDocument={onOpenDocument} />);
  expect(screen.getByText("threads.extractionReviewRecorded")).toBeTruthy();
  expect(screen.getByText("threads.status.reviewed")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.markReviewed" })).toBeNull();
});

test("a failed extraction offers retry of its frozen attempt, without a new run form", () => {
  const failed: Thread = { ...thread("RG-1", "old-draft"), task: "extraction", status: "failed", current_draft: null };
  render(<ThreadDetail {...actions} thread={failed} items={[]} />);
  expect(screen.getByRole("button", { name: "threads.retryGeneration" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.extractionRun" })).toBeNull();
});

test("revoked connection returns to new-attempt selection instead of frozen retry", () => {
  const unavailable: Thread = { ...thread("RG-1", "old"), task: "extraction", status: "needs_input",
    current_draft: null, last_error: "connection_unavailable" };
  render(<ThreadDetail {...actions} thread={unavailable} items={[]} />);
  expect(screen.getByText("threads.connectionUnavailable")).toBeTruthy();
  expect(screen.getByRole("button", { name: "threads.extractionRun" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.retryGeneration" })).toBeNull();
});

test("switching threads preserves each unsent message without mixing drafts", () => {
  const view = render(<ThreadDetail key="A" {...actions} thread={thread("A", "draft-A")} items={items("draft-A", "Alice")} />);
  fireEvent.change(screen.getByLabelText("threads.addMessage"), { target: { value: "Unsaved A" } });
  expect(screen.getByDisplayValue("Unsaved A")).toBeTruthy();

  view.rerender(<ThreadDetail key="B" {...actions} thread={thread("B", "draft-B")} items={items("draft-B", "Bob")} />);
  expect(screen.getByText("Bob (Person)")).toBeTruthy();
  expect(screen.queryByDisplayValue("Unsaved A")).toBeNull();
  view.rerender(<ThreadDetail key="A" {...actions} thread={thread("A", "draft-A")} items={items("draft-A", "Alice")} />);
  expect(screen.getByDisplayValue("Unsaved A")).toBeTruthy();
});

test("the conversation keeps the original request and later messages in order", () => {
  const messages: ThreadItem[] = [
    userMessageItem({ item_id: "later", sequence: 3, type: "user_message", created_at: "2026-09-24T10:00:00Z", body: { text: "Follow-up question" } }),
    userMessageItem({ item_id: "initial", sequence: 1, type: "user_message", created_at: "2026-09-23T10:00:00Z", body: { text: "Full original request, including its details." } }),
    statusItem({ item_id: "status", sequence: 2, type: "status", created_at: "2026-09-23T10:01:00Z", body: { to: "needs_input" } }),
    userMessageItem({ item_id: "latest", sequence: 4, type: "user_message", created_at: "2026-09-24T11:00:00Z", body: { text: "Second follow-up" } }),
  ];
  render(<ThreadDetail {...actions} thread={{ ...thread("A", "draft-A"), current_draft: null }} items={messages} />);
  const original = screen.getByText("Full original request, including its details.");
  const followUp = screen.getByText("Follow-up question");
  const latest = screen.getByText("Second follow-up");
  expect(original.compareDocumentPosition(followUp) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(followUp.compareDocumentPosition(latest) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getAllByText("threads.you")).toHaveLength(3);
  // The native <time datetime> attribute carries the exact timestamp independently of localized text.
  // eslint-disable-next-line testing-library/no-node-access -- Verify the native timestamp metadata on the original message.
  expect(original.closest("li")?.querySelector("time")?.getAttribute("datetime")).toBe("2026-09-23T10:00:00Z");
  // Native <details> state is the contract: this verifies its disclosure starts collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Native <details>.open is the disclosure state under test.
  expect(screen.getByText("threads.item.status").closest("details")?.open).toBe(false);
});

test("an accepted annotation remains visible without draft editing actions", () => {
  const accepted = { ...thread("A", "draft-A"), status: "accepted" as const };
  const draft = items("draft-A", "Bob");
  draft[0].body.attempt_id = "attempt-A";
  const content = draft[0].body.content;
  if (!content || !("draft" in content) || !content.draft) throw new Error("expected annotation draft");
  content.draft.header[0] = { type: "Person", value: "Bob", start: 0, end: 3 };
  const history: ThreadItem[] = [attemptItem({
    item_id: "attempt-A", sequence: 1, type: "attempt", created_at: "2026-09-23T00:00:00Z",
    body: { prepared: { header: { start: 0, end: "Bob".length, text: "Bob" }, subentries: [], allowed_labels: ["Person"] } },
  }), ...draft];
  render(<ThreadDetail {...actions} thread={accepted} items={history} />);
  expect(screen.getByText("threads.draftReview")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.saveDraft" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.accept" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.addEntity" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.remove" })).toBeNull();
});

test("a persisted modelling draft shows real assistant summaries and a compact source-backed review", () => {
  const modelThread = { ...thread("A", "model-draft"), task: "datamodel" as const };
  const history: ThreadItem[] = [attemptItem({ item_id: "attempt-1", sequence: 1, type: "attempt", created_at: "2026-09-24T11:00:00Z",
    body: { prepared: { inputs: preparedInputs({ sources: [{ source_id: "source-1", document: modelThread.documents[0] }] }) } } }), draftItem({
    item_id: "model-draft", sequence: 2, type: "draft", created_at: "2026-09-24T12:00:00Z",
    body: { attempt_id: "attempt-1", revision: 1, content: modellingOutput({
      kind: "datamodel", schema_version: 1,
      report: { valid: true, issues: [] },
      assistant_messages: [assistantSummary({ stage_id: "plan", text: "I read both sources as separate requests.", text_origin: "proposal_summary" })],
      stages: [
        modellingStage({ stage_id: "plan", proposal_kind: "plan", proposal: planProposal({ summary: "Two source interpretation", questions: [
          { id: "who", question: "Who requested the indulgence?", rationale: "The request asks for people." },
        ] }) }),
        modellingStage({ stage_id: "model", proposal_kind: "model", candidate: durableCandidate({ tbox_patch: { additions_nt: "<urn:a> <urn:b> <urn:c> .\n", removals_nt: "" },
          shape_patch: { additions_nt: "", removals_nt: "" } }),
          proposal: modelProposal({ summary: "Candidate model", tbox: "@prefix : <urn:test:> .", abox: ":x :y :z .", shapes: "", evidence: [
          assertionEvidence({ source_id: "source-1", segment_id: "s1", quote: "Johannes asks", basis: "explicit" }),
        ] }) }),
      ],
    }) },
  })];
  const onOpenDocument = jest.fn();
  render(<ThreadDetail {...actions} thread={modelThread} items={history} onOpenDocument={onOpenDocument}
    onReviewModel={jest.fn(async () => {})} />);
  expect(screen.getByText("I read both sources as separate requests.")).toBeTruthy();
  expect(screen.getByText("Who requested the indulgence?")).toBeTruthy();
  expect(screen.getByText("Johannes asks")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "A" }));
  expect(onOpenDocument).toHaveBeenCalledWith("A");
  expect(screen.getByText("threads.ontologyChanges")).toBeTruthy();
  // Native <details> state is the contract: this verifies its disclosure starts collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Native <details>.open is the disclosure state under test.
  expect(screen.getByText("threads.proposedTbox").closest("details")?.open).toBe(false);
  expect(screen.getByRole("button", { name: "threads.markReviewed" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.saveDraft" })).toBeNull();
});

test("a saved modelling draft starts extraction with its frozen intent and sources after later edits", () => {
  const modelThread = { ...thread("A", "model-draft"), task: "datamodel" as const, status: "needs_review" as const,
    documents: [{ ...thread("A", "model-draft").documents[0], document_id: "RG-3" }] };
  const onTryExtraction = jest.fn();
  const history: ThreadItem[] = [
    userMessageItem({ item_id: "original", sequence: 1, type: "user_message", created_at: "", body: { text: "Original intent" } }),
    attemptItem({ item_id: "attempt", sequence: 2, type: "attempt", created_at: "", body: { prepared: { inputs: preparedInputs({ sources: [
      { source_id: "s1", document: { ...modelThread.documents[0], document_id: "RG-1" } },
      { source_id: "s2", document: { ...modelThread.documents[0], document_id: "RG-2" } },
    ], intent: "Frozen model intent" }) } } }),
    draftItem({ item_id: "model-draft", sequence: 3, type: "draft", created_at: "", body: { attempt_id: "attempt",
      content: modellingOutput({ kind: "datamodel", schema_version: 1, report: { valid: true, issues: [] },
        stages: [modellingStage({ stage_id: "model", transcript: [
          { role: "assistant", tool_calls: [{ id: "search-1", name: "corpus_search" }] },
          { role: "tool", tool_call_id: "search-1", content: JSON.stringify({
            project_id: "rg", corpus_id: "rg", query: "other", normalized_query: "other",
            query_mode: "terms_any", ranking: "text_score_desc", limit: 1, visibility_version: 1,
            candidate_count: 1, candidate_cap: 20, incomplete: false, omission_reasons: [],
            hits: [{ score: 1, source: { source_id: "found-1",
              document: { ...modelThread.documents[0], document_id: "RG-99" },
              text: "Other record", segments: [] } }],
          }) },
        ] })] }) } }),
    userMessageItem({ item_id: "later-correction", sequence: 4, type: "user_message", created_at: "", body: { text: "Unapplied correction" } }),
  ];
  render(<ThreadDetail {...actions} thread={modelThread} items={history} onTryExtraction={onTryExtraction} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.tryExtractionDraft" }));
  expect(onTryExtraction).toHaveBeenCalledWith(["RG-1", "RG-2"], "Frozen model intent");
  expect(screen.getByRole("button", { name: "threads.markReviewed" })).toBeTruthy();
});

test("a modelling draft cannot seed extraction without its exact frozen attempt", async () => {
  const modelThread = { ...thread("A", "model-draft"), task: "datamodel" as const,
    status: "needs_review" as const };
  const onTryExtraction = jest.fn();
  const history: ThreadItem[] = [
    userMessageItem({ item_id: "original", sequence: 1, type: "user_message", created_at: "", body: { text: "Current note" } }),
    draftItem({ item_id: "model-draft", sequence: 2, type: "draft", created_at: "", body: { attempt_id: "missing-attempt",
      content: modellingOutput({ kind: "datamodel", schema_version: 1, report: { valid: true, issues: [] } }) } }),
  ];
  render(<ThreadDetail {...actions} thread={modelThread} items={history}
    onTryExtraction={onTryExtraction} />);
  const button = screen.getByRole("button", { name: "threads.tryExtractionDraft" }) as HTMLButtonElement;
  expect(button.disabled).toBe(true);
  await userEvent.click(button);
  expect(onTryExtraction).not.toHaveBeenCalled();
});

test("source links require the draft's exact attempt identity", () => {
  const attempt = attemptItem({ item_id: "attempt-old", sequence: 1, type: "attempt", created_at: "",
    body: { prepared: { inputs: preparedInputs({ sources: [{ source_id: "s1", document: thread("A", "draft").documents[0] }] }) } } });
  const draft: ThreadItem = draftItem({ item_id: "draft", sequence: 2, type: "draft", created_at: "",
    body: { attempt_id: "attempt-missing" } });
  expect(sourceDocumentsForDraft(draft, new Map([[attempt.item_id, attempt]]))).toEqual({});
});

test("source labels combine the frozen primary attempt and discovered search hits", () => {
  const primary = thread("A", "draft").documents[0];
  const attempt = attemptItem({ item_id: "attempt-1", sequence: 1, type: "attempt", created_at: "",
    body: { prepared: { inputs: preparedInputs({ sources: [{ source_id: "prepared-1", document: primary }] }) } } });
  const receipt = { project_id: "p", corpus_id: "c", query: "court", normalized_query: "court",
    query_mode: "terms_any", ranking: "text_score_desc", limit: 1, visibility_version: 1,
    candidate_count: 1, candidate_cap: 20, incomplete: false, omission_reasons: [],
    hits: [{ score: 1, source: { source_id: "found-1",
      document: { project_id: "p", corpus_id: "c", document_id: "RG-17",
        revision: "frozen-revision", text_sha256: "a".repeat(64) }, text: "Frozen text", segments: [] } }] };
  const draft: ThreadItem = draftItem({ item_id: "draft-1", sequence: 2, type: "draft", created_at: "",
    body: { attempt_id: "attempt-1", content: modellingOutput({ kind: "datamodel", schema_version: 1, stages: [modellingStage({
      stage_id: "model", transcript: [
        { role: "assistant", tool_calls: [{ id: "search-1", name: "corpus_search" }] },
        { role: "tool", tool_call_id: "search-1", content: JSON.stringify(receipt) },
      ],
    })] }) } });
  expect(sourceDocumentsForDraft(draft, new Map([[attempt.item_id, attempt]]))).toEqual({
    "prepared-1": primary.document_id, "found-1": "RG-17",
  });
});

test("an invalid model can request changes without approval or duplicate review", () => {
  const modelThread = { ...thread("A", "invalid-draft"), task: "datamodel" as const,
    status: "needs_input" as const };
  const history: ThreadItem[] = [draftItem({ item_id: "invalid-draft", sequence: 2,
    type: "draft", created_at: "", body: { content: modellingOutput({ kind: "datamodel", schema_version: 1,
      status: "needs_review", input_sha256: "a", prompt_sha256: "b",
      report: { valid: false, issues: [] }, stages: [] }) } })];
  const onReviewModel = jest.fn(async () => {});
  const view = render(<ThreadDetail {...actions} thread={modelThread} items={history}
    onReviewModel={onReviewModel} />);
  expect(screen.queryByRole("button", { name: "threads.markReviewed" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.requestChanges" }));
  expect(onReviewModel).toHaveBeenCalledWith("changes_requested");
  const receipt: ThreadItem = modelReviewItem({ item_id: "review", sequence: 3, type: "model_review", created_at: "",
    body: { draft_item_id: "invalid-draft", draft_revision: 1, decision: "changes_requested" } });
  view.rerender(<ThreadDetail {...actions} thread={modelThread} items={[...history, receipt]}
    onReviewModel={onReviewModel} />);
  expect(screen.queryByRole("button", { name: "threads.requestChanges" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.markReviewed" })).toBeNull();
  expect(within(screen.getByRole("region", { name: "threads.modelDraftReview" }))
    .getByText("threads.reviewDecision.changes_requested")).toBeTruthy();
});

test("an accepted modelling thread offers an explicit continuation before another message", () => {
  const accepted = { ...thread("A", "model-draft"), task: "datamodel" as const, status: "accepted" as const };
  const onContinueModel = jest.fn(async () => {});
  render(<ThreadDetail {...actions} thread={accepted} items={[]} onContinueModel={onContinueModel} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.continueModel" }));
  expect(onContinueModel).toHaveBeenCalledTimes(1);
  expect(screen.queryByLabelText("threads.addMessage")).toBeNull();
});

function reviewedModelForSharing() {
  const accepted: Thread = { ...thread("A", "model-draft"), task: "datamodel", status: "accepted" };
  const history: ThreadItem[] = [
    attemptItem({ item_id: "attempt-1", sequence: 1, type: "attempt", created_at: "", body: {
      prepared: { inputs: preparedInputs({ sources: [{ source_id: "source-1", document: accepted.documents[0] }] }) },
    } }),
    draftItem({ item_id: "model-draft", sequence: 2, type: "draft", created_at: "", body: {
      attempt_id: "attempt-1", revision: 1, content: modellingOutput({ kind: "datamodel", schema_version: 1,
        selected_model_stage_id: "model", report: { valid: true, issues: [] }, stages: [
          modellingStage({ stage_id: "model", proposal_kind: "model", report: { valid: true, issues: [] },
            proposal: modelProposal({ summary: "Reviewed model", tbox: "", abox: "" }) }),
        ] }),
    } }),
    modelReviewItem({ item_id: "review-1", sequence: 3, type: "model_review", created_at: "", body: {
      draft_item_id: "model-draft", draft_revision: 1, decision: "reviewed",
    } }),
  ];
  return { accepted, history };
}

test("a reviewed single-source full model can be shared once and remains shared after history reload", async () => {
  const { accepted, history } = reviewedModelForSharing();
  const get = jest.fn().mockResolvedValueOnce({ eligible: true, shared: false, accepted_revision: 0 })
    .mockResolvedValue({ eligible: true, shared: true, accepted_revision: 1 });
  const api = { get } as unknown as ApiClient;
  const onShareExample = jest.fn(async () => true);
  const view = render(<ThreadDetail {...actions} api={api} thread={accepted} items={history} onShareExample={onShareExample} />);
  const button = await screen.findByRole("button", { name: "threads.shareModelExample" });
  await userEvent.click(button);
  await act(async () => { await onShareExample.mock.results[0].value; });
  expect(onShareExample).toHaveBeenCalledWith(0);
  expect(await screen.findByText("threads.modelSharedExample")).toBeTruthy();
  view.unmount();
  render(<ThreadDetail {...actions} api={api} thread={accepted} items={history}
    onShareExample={onShareExample} />);
  expect(await screen.findByText("threads.modelSharedExample")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.shareModelExample" })).toBeNull();
});

test("a replacement uses the current accepted slot revision", async () => {
  const { accepted, history } = reviewedModelForSharing();
  const api = { get: jest.fn(async () => ({ eligible: true, shared: false, accepted_revision: 2 })) } as unknown as ApiClient;
  const onShareExample = jest.fn(async () => true);
  render(<ThreadDetail {...actions} api={api} thread={accepted} items={history} onShareExample={onShareExample} />);
  const button = await screen.findByRole("button", { name: "threads.replaceModelExample" });
  fireEvent.click(button);
  await act(async () => { await onShareExample.mock.results[0].value; });
  expect(onShareExample).toHaveBeenCalledWith(2);
});

test("Share relies on durable eligibility when review history is absent", async () => {
  const { accepted, history } = reviewedModelForSharing();
  const get = jest.fn().mockResolvedValueOnce({ eligible: true, shared: false, accepted_revision: 0 })
    .mockResolvedValue({ eligible: false, shared: false, accepted_revision: 0 });
  const api = { get } as unknown as ApiClient;
  const view = render(<ThreadDetail {...actions} api={api} thread={accepted}
    items={[]} onShareExample={jest.fn(async () => true)} />);
  expect(await screen.findByRole("button", { name: "threads.shareModelExample" })).toBeTruthy();
  view.unmount();
  const secondSource = attemptItem({ ...history[0], type: "attempt", body: { prepared: { inputs: preparedInputs({ sources: [
    { source_id: "source-1", document: accepted.documents[0] },
    { source_id: "source-2", document: { ...accepted.documents[0], document_id: "B" } },
  ] }) } } });
  const utils = render(<ThreadDetail {...actions} api={api} thread={accepted}
    items={[secondSource, ...history.slice(1)]} onShareExample={jest.fn(async () => true)} />);
  await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
  expect(screen.queryByRole("button", { name: "threads.shareModelExample" })).toBeNull();
  utils.unmount();
});

test("a continued thread links to its previous conversation without copying its timeline", () => {
  const continued = { ...thread("new", "draft-new"), task: "datamodel" as const,
    status: "needs_input" as const, continuation_source: { thread_id: "prior", revision: 8 } };
  const onOpenThread = jest.fn();
  const history: ThreadItem[] = [carryForwardItem({ item_id: "new:carry", sequence: 2, type: "carry_forward", created_at: "",
    body: { source_thread_id: "prior", source_revision: 8 } })];
  render(<ThreadDetail {...actions} thread={continued} items={history} onOpenThread={onOpenThread} />);
  expect(screen.getByText("threads.item.carry_forward")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.openPreviousConversation" }));
  expect(onOpenThread).toHaveBeenCalledWith("prior");
  expect(screen.queryByText("Original prior message")).toBeNull();
});

test.each([
  ["tbox", "tbox", "@prefix : <urn:t:> .", "threads.proposedTbox", "tbox_removals_nt", "<urn:a> <urn:b> <urn:c> .", "threads.ontologyRemovals"],
  ["abox", "abox", ":a :b :c .", "threads.exampleAbox", "evidence", "Evidence quote", "threads.sourceEvidence"],
  ["shacl", "shapes", "@prefix sh: <urn:sh:> .", "threads.proposedShapes", "shape_removals_nt", "<urn:s> <urn:p> <urn:o> .", "threads.shapeRemovals"],
] as const)("a saved %s proposal reviews only its selected stage and has no model authority", (
  kind, field, value, codeLabel, secondaryField, secondaryValue, secondaryLabel,
) => {
  const modelThread: Thread = { ...thread("A", "artifact-draft"), task: "datamodel", status: "needs_review" };
  const proposal = kind === "tbox" ? tboxProposal({ summary: `Selected ${kind}`, tbox: value,
    tbox_removals_nt: secondaryValue }) : kind === "shacl" ? shaclProposal({ summary: `Selected ${kind}`,
    shapes: value, shape_removals_nt: secondaryValue }) : aboxProposal({ summary: `Selected ${kind}`, abox: value,
    evidence: [assertionEvidence({ source_id: "source-1", segment_id: "s1", quote: secondaryValue })] });
  const history: ThreadItem[] = [attemptItem({ item_id: "attempt-1", sequence: 1, type: "attempt", created_at: "",
    body: { prepared: { inputs: preparedInputs({ sources: [{ source_id: "source-1", document: modelThread.documents[0] }] }) } } }),
  draftItem({ item_id: "artifact-draft", sequence: 2, type: "draft", created_at: "", body: {
    revision: 1, attempt_id: "attempt-1", content: modellingOutput({ kind, schema_version: 1,
      selected_artifact_stage_id: "selected", report: { valid: true, issues: [] }, stages: [
        modellingStage({ stage_id: "earlier", proposal_kind: kind, proposal: kind === "tbox" ? tboxProposal({ summary: "Wrong stage", tbox: "wrong data" }) :
          kind === "shacl" ? shaclProposal({ summary: "Wrong stage", shapes: "wrong data" }) :
          aboxProposal({ summary: "Wrong stage", abox: "wrong data" }) }),
        modellingStage({ stage_id: "selected", proposal_kind: kind, report: { valid: true, issues: [] }, proposal }),
      ] }) } })];
  const onReviewModel = jest.fn(async () => {});
  const onOpenDocument = jest.fn();
  const view = render(<ThreadDetail {...actions} thread={modelThread} items={history}
    onReviewModel={onReviewModel} onOpenDocument={onOpenDocument} onTryExtraction={jest.fn()}
    publicationReady />);
  expect(screen.getAllByText(`Selected ${kind}`).length).toBeGreaterThan(0);
  expect(screen.queryByText("Wrong stage")).toBeNull();
  expect(screen.getByText(codeLabel)).toBeTruthy();
  expect(screen.getByText(secondaryLabel)).toBeTruthy();
  expect(screen.queryByText("Evidence quote") !== null).toBe(kind === "abox");
  if (kind === "abox") fireEvent.click(screen.getByRole("button", { name: "A" }));
  expect(onOpenDocument.mock.calls).toEqual(kind === "abox" ? [["A"]] : []);
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.markReviewed" }));
  expect(onReviewModel).toHaveBeenCalledWith("reviewed");
  const wrongKind = kind === "tbox" ? "abox" : "tbox";
  const review = (artifact_kind: "tbox" | "abox" | "shacl", draft_item_id = "artifact-draft"): ReturnType<typeof artifactReviewItem> => (artifactReviewItem({
    item_id: `review-${artifact_kind}-${draft_item_id}`, sequence: 3, type: "artifact_review", created_at: "",
    body: { draft_item_id, draft_revision: 1, artifact_kind, artifact_stage_id: "selected", decision: "reviewed" },
  }));
  view.rerender(<ThreadDetail {...actions} thread={modelThread} items={[...history, review(wrongKind), review(kind, "old-draft")]}
    onReviewModel={onReviewModel} publicationReady />);
  expect(screen.getByRole("button", { name: "threads.markReviewed" })).toBeTruthy();
  view.rerender(<ThreadDetail {...actions} thread={modelThread} items={[...history, {
    ...review(kind), body: { ...review(kind).body, artifact_stage_id: "earlier" },
  }]} onReviewModel={onReviewModel} publicationReady />);
  expect(screen.getByRole("button", { name: "threads.markReviewed" })).toBeTruthy();
  view.rerender(<ThreadDetail {...actions} thread={modelThread} items={[...history, review(kind)]}
    onReviewModel={onReviewModel} publicationReady />);
  expect(screen.queryByRole("button", { name: "threads.markReviewed" })).toBeNull();
  view.rerender(<ThreadDetail {...actions} thread={{ ...modelThread, status: "accepted" }}
    items={[...history, review(kind)]} onReviewModel={onReviewModel} publicationReady />);
  expect(within(screen.getByRole("region", { name: "threads.artifactDraftReview" }))
    .getByText("threads.reviewDecision.reviewed")).toBeTruthy();
  expect(screen.queryByText("threads.publicationUnavailable")).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
});

test("a standalone plan uses artifact review controls and displays its questions", () => {
  const planThread: Thread = { ...thread("A", "plan-draft"), task: "datamodel", status: "needs_review" };
  const history: ThreadItem[] = [draftItem({ item_id: "plan-draft", sequence: 1, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "plan", schema_version: 1, selected_artifact_stage_id: "plan-final",
      report: { valid: true, issues: [] }, stages: [modellingStage({ stage_id: "plan-final", proposal_kind: "plan",
        report: { valid: true, issues: [] }, proposal: planProposal({ questions: [{ id: "q1", question: "What happened?", rationale: "Identify the event expressed in the source." }],
          unresolved: ["Date needs review"] }) })] }) } })];
  const onReviewModel = jest.fn(async () => {});
  render(<ThreadDetail {...actions} thread={planThread} items={history} onReviewModel={onReviewModel} />);
  expect(screen.getByRole("region", { name: "threads.artifactDraftReview" })).toBeTruthy();
  expect(screen.getByText("What happened?")).toBeTruthy();
  expect(screen.getByText("Date needs review")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.markReviewed" }));
  expect(onReviewModel).toHaveBeenCalledWith("reviewed");
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
});

test("an invalid artifact offers changes but cannot be marked reviewed", () => {
  const modelThread: Thread = { ...thread("A", "invalid-artifact"), task: "datamodel", status: "needs_input" };
  const history: ThreadItem[] = [draftItem({ item_id: "invalid-artifact", sequence: 1, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "shacl", schema_version: 1, selected_artifact_stage_id: "shacl-final",
      report: { valid: false, issues: [{ code: "proposal.invalid", location: "shapes", message: "Invalid shape" }] }, stages: [] }) } })];
  const onReviewModel = jest.fn(async () => {});
  render(<ThreadDetail {...actions} thread={modelThread} items={history} onReviewModel={onReviewModel} />);
  expect(screen.getByText(/Invalid shape/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.markReviewed" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.requestChanges" }));
  expect(onReviewModel).toHaveBeenCalledWith("changes_requested");
});

test("a computed failing verification shows scope, skipped checks and exact report-only review", () => {
  const modelThread: Thread = { ...thread("A", "verify-draft"), task: "datamodel", status: "needs_review" };
  const ref = (producer_id: string, kind: ArtifactRef["kind"]) => ({ producer_id, kind, sha256: "a".repeat(64) });
  const section = (status: "passed" | "failed" | "skipped" | "unavailable", detail: string) => ({ status, detail });
  const verification = verificationArtifact({ scope: "abox_against_selected_tbox_shacl", status: "failed",
    current_cq_comparison_status: "unassessed", tbox: ref("ontology", "tbox"), abox: ref("data", "abox"),
    shacl: ref("shapes", "shacl"), candidate_tree_sha256: "b".repeat(64), contract_report: checkerReport({
      syntax: section("passed", "RDF parsed"), vocabulary: section("skipped", "No owned term inventory"),
      shape_syntax: section("passed", "SHACL parsed"), shacl: section("failed", "Missing required date"),
      catalogue: section("skipped", "Current expectations not reviewed"),
      robot: section("unavailable", "Reasoner offline"),
      cqs: [{ cq_id: "q1", execution: section("passed", "Query ran"),
        comparison: section("skipped", "No current expectation") }],
      regressions: [{ fixture_id: "reviewed-example", shacl: section("passed", "Known sample conforms"),
        cqs: [{ cq_id: "q1", execution: section("passed", "Regression query ran"),
          comparison: section("failed", "Expected answer changed") }] }],
    }) });
  const history: ThreadItem[] = [draftItem({ item_id: "verify-draft", sequence: 1, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "verification", schema_version: 1,
      selected_artifact_stage_id: "verify-final", report: { valid: true, issues: [] }, stages: [
        modellingStage({ stage_id: "verify-old", proposal_kind: "verification", report: { valid: true, issues: [] },
          proposal: verificationArtifact({ status: "passed" }) }),
        modellingStage({ stage_id: "verify-final", proposal_kind: "verification", report: { valid: true, issues: [] },
          proposal: verification }),
      ] }) } })];
  const onReviewModel = jest.fn(async () => {});
  const view = render(<ThreadDetail {...actions} thread={modelThread} items={history} onReviewModel={onReviewModel}
    onTryExtraction={jest.fn()} publicationReady />);
  const card = within(screen.getByRole("region", { name: "threads.reportDraftReview.verification" }));
  expect(card.getByText("threads.reportComputed.verification")).toBeTruthy();
  expect(card.getByText(/Missing required date/)).toBeTruthy();
  expect(card.getByText(/No owned term inventory/)).toBeTruthy();
  expect(card.getByText("reviewed-example")).toBeTruthy();
  expect(card.getByText(/Expected answer changed/)).toBeTruthy();
  expect(card.getByText("threads.verificationCQComparison")).toBeTruthy();
  expect(card.getByText("ontology")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.markReviewed" }));
  expect(onReviewModel).toHaveBeenCalledWith("reviewed");
  view.rerender(<ThreadDetail {...actions} thread={{ ...modelThread, status: "accepted" }} items={[...history,
    artifactReviewItem({ item_id: "verify-review", sequence: 2, type: "artifact_review", created_at: "", body: {
      draft_item_id: "verify-draft", draft_revision: 1, artifact_kind: "verification",
      artifact_stage_id: "verify-final", decision: "reviewed",
    } })]} onReviewModel={onReviewModel} publicationReady />);
  expect(within(screen.getByRole("region", { name: "threads.reportDraftReview.verification" }))
    .getByText("threads.reviewDecision.reviewed")).toBeTruthy();
  expect(screen.queryByText("threads.publicationUnavailable")).toBeNull();
});

test("AI assessment renders bound artifact/report references and findings without model authority", () => {
  const modelThread: Thread = { ...thread("A", "assessment-draft"), task: "datamodel", status: "needs_review" };
  const history: ThreadItem[] = [draftItem({ item_id: "assessment-draft", sequence: 1, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "assessment", schema_version: 1,
      selected_artifact_stage_id: "review-final", report: { valid: true, issues: [] }, stages: [
        modellingStage({ stage_id: "review-final", proposal_kind: "assessment", report: { valid: true, issues: [] }, proposal: {
          target: { producer_id: "data", kind: "abox", sha256: "a".repeat(64) },
          verification: { producer_id: "verify", kind: "verification", sha256: "b".repeat(64) },
          assessment: { summary: "Two issues need review", findings: [{ severity: "concern",
            observation: "Date missing", rationale: "The verified data lacks a date.",
            recommendation: "Check the source passage.", citations: [
              { input: "artifact", pointer: "/abox", quote: "example triples" },
              { input: "verification", pointer: "/contract_report/shacl/detail", quote: "Missing date" },
            ] }] },
        } }),
      ] }) } })];
  render(<ThreadDetail {...actions} thread={modelThread} items={history} onReviewModel={jest.fn(async () => {})}
    onTryExtraction={jest.fn()} publicationReady />);
  const card = within(screen.getByRole("region", { name: "threads.reportDraftReview.assessment" }));
  expect(card.getByText(/Date missing/)).toBeTruthy();
  expect(card.getByText("/abox")).toBeTruthy();
  expect(card.getByText("example triples")).toBeTruthy();
  expect(card.getByText("/contract_report/shacl/detail")).toBeTruthy();
  expect(card.getByText("Missing date")).toBeTruthy();
  expect(card.getByText("threads.assessmentReferences")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
  expect(screen.queryByText("threads.publicationUnavailable")).toBeNull();
});

test("a pending stage gate outranks an old draft, then a terminal draft still needs normal review", async () => {
  const gate = { attempt_id: "attempt-1", stage_id: "model", checkpoint_item_id: "checkpoint-1",
    checkpoint_sha256: "a".repeat(64) };
  const checkpoint: StageCheckpoint = { schema_version: 1, run_id: "run-1", input_sha256: "b".repeat(64),
    prompt_sha256: "c".repeat(64), prompt_source_sha256: "1".repeat(64),
    ordinal: 1, previous_checkpoint_sha256: null,
    stage: modellingStage({ stage_id: "model", source_id: null, proposal_kind: "model",
      proposal: modelProposal({ summary: "Frozen checkpoint proposal" }), report: { valid: true, issues: [] } }),
    bound_inputs_sha256: "d".repeat(64), rendered_messages_sha256: "e".repeat(64),
    calls_used: 1, estimated_tokens_used: 50, checkpoint_sha256: gate.checkpoint_sha256 };
  const api = { get: jest.fn().mockResolvedValue({ gate, stage_leaves: [checkpoint],
    bound_inputs: [], source_refs: [], annotation_sources: [] }), post: jest.fn(), put: jest.fn() } as ApiClient;
  const modelThread: Thread = { ...thread("gate-thread", "old-draft"), task: "datamodel",
    pending_stage_review: gate };
  const old: ThreadItem = draftItem({ item_id: "old-draft", sequence: 1, type: "draft", created_at: "",
    body: { revision: 1, content: modellingOutput({ kind: "datamodel", schema_version: 1, report: { valid: true, issues: [] },
      stages: [modellingStage({ stage_id: "old-model", proposal_kind: "model", proposal: modelProposal({ summary: "Old proposal" }),
        report: { valid: true, issues: [] } })] }) } });
  const onStageReview = jest.fn(async () => true);
  const onReviewModel = jest.fn(async () => {});
  const view = render(<ThreadDetail {...actions} api={api} thread={modelThread} items={[old]}
    onStageReview={onStageReview} onReviewModel={onReviewModel} onTryExtraction={jest.fn()}
    onPreviewContinuation={jest.fn()} onCompact={jest.fn()} onContinueNew={jest.fn()} />);
  expect(await screen.findByText("Frozen checkpoint proposal")).toBeTruthy();
  expect(screen.queryByRole("region", { name: "threads.modelDraftReview" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.markReviewed" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.runWorkflow" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.tryExtractionDraft" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "threads.stageReviewContinue" }));
  await waitFor(() => expect(onStageReview).toHaveBeenCalledWith("continue", undefined));
  expect(onReviewModel).not.toHaveBeenCalled();
  const terminal: ThreadItem = { ...old, item_id: "final-draft", sequence: 4,
    body: { ...old.body, revision: 1, content: modellingOutput({ kind: "datamodel", schema_version: 1, report: { valid: true, issues: [] },
      stages: [modellingStage({ stage_id: "model", proposal_kind: "model", proposal: modelProposal({ summary: "Final proposal" }),
        report: { valid: true, issues: [] } })] }) } };
  const checkpointItem: ThreadItem = stageCheckpointItem({ item_id: "checkpoint-1", sequence: 2, type: "stage_checkpoint",
    created_at: "", body: checkpoint });
  const receipt: ThreadItem = stageReviewItem({ item_id: "stage-review", sequence: 3, type: "stage_review", created_at: "",
    body: { request: { attempt_id: gate.attempt_id, stage_id: gate.stage_id,
      checkpoint_item_id: gate.checkpoint_item_id, checkpoint_sha256: gate.checkpoint_sha256,
      decision: "continue", expected_revision: modelThread.revision, reason: null } } });
  view.rerender(<ThreadDetail {...actions} api={api} thread={{ ...modelThread, pending_stage_review: null,
    current_draft: { item_id: "final-draft", revision: 1 } }} items={[old, checkpointItem, receipt, terminal]}
    onStageReview={onStageReview} onReviewModel={onReviewModel} />);
  expect(screen.getAllByRole("region", { name: "threads.modelDraftReview" })).toHaveLength(2);
  expect(screen.getByRole("button", { name: "threads.markReviewed" })).toBeTruthy();
  expect(screen.getByText(/threads.stageReviewDecision.continue/)).toBeTruthy();
  expect(screen.getByText("threads.stageReviewCheckpoint")).toBeTruthy();
});
