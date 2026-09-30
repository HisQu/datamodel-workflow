import type { components, operations } from "./api.generated";
import { discoveredSourceDocuments } from "./search";
export type { DocumentRef } from "../types/documentRef";

type Wire = components["schemas"];

export type ThreadStatus = Thread["status"];
export type ThreadTask = Thread["task"];
export type ModelDraftRef = Wire["ModellingDraftRef"];

export type Thread = Wire["PublicThreadView"];

export type StageReviewGate = Wire["StageReviewGateView"];

export type StageCheckpoint = Wire["CheckpointView"];

export type StageReviewDetail = Wire["StageReviewDetail"];

export type StageReviewRequest = Wire["ReviewStage"];

export type AnnotationEntity = Wire["AnnotationEntity"];

export type AnnotationDraft = Wire["AnnotationDraft"];

export type ArtifactKind = "plan" | "tbox" | "abox" | "shacl";
export type ReportKind = "verification" | "assessment";
export type ReviewArtifactKind = ArtifactKind | ReportKind;
export type SavedArtifactKind = NonNullable<NonNullable<
  operations["saved_artifacts_api_threads__thread_id__saved_artifacts_get"]["parameters"]["query"]
>["kind"]>;

export type DatamodelDraft = Wire["ModellingOutputView"];

export type ModelRdfCorrection = Pick<Wire["ReviseTerminalModel"], "tbox" | "abox" | "shapes">;
export type HumanModelEdit = Wire["HumanModelEdit"];

export type CQQuestion = Wire["ProposedQuestion"];
export type CQProposal = Wire["CQQuestionCollection"];
export type SelectedCQBinding = Wire["SelectedCQs"];
export type SelectedCQPreview = Wire["SelectedCQPreview"];
export type SelectedAnnotationRef = Wire["SelectedAnnotationPreview"];
export type SavedArtifactSelector = Wire["SavedArtifactSelector"];
export type SavedArtifactCandidate = Wire["SavedArtifactCandidateView"];
export type SelectedArtifactInput = Wire["SelectedArtifactPreview"];
export type CQDecisionAction = CQDecisionRequest["action"];
export type CQDecisionSource = CQSourceSelection["source"];
export type CQCatalogueQuestion = Wire["CompetencyQuestion"];
export type CQCatalogueMenu = Wire["CQCatalogueView"];
export type CQSourceSelection = Wire["CQSourceSelection"];
export type CQDecisionRequest = Wire["SaveCQDecision"];
export type SavedCQDecisionRequest = Wire["CQDecisionRequest"];
export type CQResolvedSource = Wire["ResolvedDraftCQSource"] | Wire["ResolvedArtifactCQSource"] |
  Wire["ResolvedIntentCQSource"] | Wire["ResolvedCatalogueCQSource"] | Wire["ResolvedDecisionCQSource"] |
  Wire["ResolvedThreadDecisionCQSource"];
export type CQDecisionLink = Wire["CQDecisionLink"];
export type CQDecisionBody = Wire["CQDecisionView"];

export type DraftReport = Wire["datamodel_workflow__generation__context__ValidationReport"];

export type ArtifactRef = Wire["ArtifactRef"];
export type VerificationStatus = "passed" | "failed" | "unassessed";
export type CheckSectionStatus = "passed" | "failed" | "skipped" | "unavailable";
export type CheckSection = VerificationReport["syntax"];
export type VerificationReport = Wire["ValidationReportView"];
export type VerificationArtifact = Wire["VerificationArtifact"];
export type AssessmentCitation = Wire["AssessmentCitation"];
export type AssessmentFinding = Wire["AssessmentFinding"];
export type AssessedArtifact = Wire["AssessedArtifact"];

export type SourceEvidence = NonNullable<Wire["ModelProposal"]["evidence"]>[number];

export type ExtractionDraft = Wire["ExtractionOutputView"];

export type ExtractionCandidate = Wire["ExtractionCandidateView"];

export type ExtractionPilot = Wire["ExtractionPilotView"];

export type ExtractionPilotSummary = Wire["ExtractionPilotSummary"];
export type ExtractionPilotPage = Wire["ExtractionPilotPage"];

export type AnnotationDraftContent = Wire["AnnotationOutputView"];

export type ThreadDraftContent = AnnotationDraftContent | DatamodelDraft | ExtractionDraft;

export function isArtifactKind(kind: unknown): kind is ArtifactKind {
  return kind === "plan" || kind === "tbox" || kind === "abox" || kind === "shacl";
}

export function isReviewArtifactKind(kind: unknown): kind is ReviewArtifactKind {
  return isArtifactKind(kind) || kind === "verification" || kind === "assessment";
}

export function isArtifactDraft(content: ThreadDraftContent | undefined): content is DatamodelDraft & { kind: ArtifactKind } {
  return content !== undefined && "kind" in content && isArtifactKind(content.kind);
}

export function selectedArtifactStage(content: DatamodelDraft) {
  return isArtifactKind(content.kind) ? content.stages?.find(item =>
    item.stage_id === content.selected_artifact_stage_id && item.proposal_kind === content.kind) : undefined;
}

export type ModelProposal = Wire["ModelProposal"];
export type PlanProposal = Wire["PlanProposal"];
export type TBoxProposal = Wire["TBoxProposal"];
export type ABoxProposal = Wire["ABoxProposal"];
export type SHACLProposal = Wire["SHACLProposal"];
export type DraftStage = DatamodelDraft["stages"][number];

export function isModelProposal(proposal: DraftStage["proposal"]): proposal is ModelProposal {
  return proposal !== null && "tbox" in proposal && "abox" in proposal && "shapes" in proposal;
}

export function isModellingDraft(content: ThreadDraftContent | undefined): content is DatamodelDraft {
  return content !== undefined && "kind" in content && content.kind !== "extraction";
}

export function selectedModelStage(content: DatamodelDraft) {
  const stage = content.selected_model_stage_id
    ? content.stages.find(stage => stage.stage_id === content.selected_model_stage_id && stage.proposal_kind === "model")
    : [...content.stages].reverse().find(stage => stage.proposal_kind === "model");
  return stage && isModelProposal(stage.proposal) ? { ...stage, proposal: stage.proposal } : undefined;
}

export function isDraftItem(item: ThreadItem): item is Extract<ThreadItem, { type: "draft" }> {
  return item.type === "draft";
}

export function isAttemptItem(item: ThreadItem): item is Extract<ThreadItem, { type: "attempt" }> {
  return item.type === "attempt";
}

export function isReportDraft(content: ThreadDraftContent | undefined): content is DatamodelDraft & { kind: ReportKind } {
  return content !== undefined && "kind" in content && (content.kind === "verification" || content.kind === "assessment");
}

export function selectedReportStage(content: DatamodelDraft) {
  return isReportDraft(content) ? content.stages?.find(item =>
    item.stage_id === content.selected_artifact_stage_id && item.proposal_kind === content.kind) : undefined;
}

export type ThreadItemWire = Wire["PublicThreadItemView"];

export type ThreadItem = ThreadItemWire;

export type DraftReviewKind = "model_review" | "cq_review" | "artifact_review" | "extraction_review";
export type DraftReviewDecision = "reviewed" | "changes_requested";

export function currentDraftReview(thread: Thread, items: readonly ThreadItem[],
  reviewKind: DraftReviewKind, artifactKind?: ReviewArtifactKind, artifactStageId?: string | null): ThreadItem | undefined {
  const task = reviewKind === "extraction_review" ? "extraction" : "datamodel";
  if (thread.task !== task || !thread.current_draft ||
      (reviewKind === "artifact_review" && (!artifactKind || !artifactStageId))) return undefined;
  return items.find(item =>
    item.type === reviewKind && item.body.draft_item_id === thread.current_draft?.item_id &&
    item.body.draft_revision === thread.current_draft?.revision &&
    (item.type !== "artifact_review" || (item.body.artifact_kind === artifactKind &&
      item.body.artifact_stage_id === artifactStageId)));
}

export function hasCurrentDraftReview(thread: Thread, items: readonly ThreadItem[],
  reviewKind: DraftReviewKind, artifactKind?: ReviewArtifactKind, artifactStageId?: string | null): boolean {
  return Boolean(currentDraftReview(thread, items, reviewKind, artifactKind, artifactStageId));
}

export function draftReviewDecision(item: ThreadItem | undefined): DraftReviewDecision | undefined {
  return item && "decision" in item.body ? item.body.decision : undefined;
}

export function preparedSourceDocumentsForDraft(draft: ThreadItem,
  attemptsById: ReadonlyMap<string, ThreadItem>): Record<string, string> {
  const attempt = draft.type === "draft" ? attemptsById.get(draft.body.attempt_id) : undefined;
  const prepared = attempt?.type === "attempt" ? attempt.body.prepared : undefined;
  const sources = prepared?.source ? [prepared.source] : prepared?.inputs?.sources ?? [];
  return Object.fromEntries(sources
    .map(source => [source.source_id, source.document.document_id]));
}

export function sourceDocumentsForDraft(draft: ThreadItem, attemptsById: ReadonlyMap<string, ThreadItem>): Record<string, string> {
  const content = draft.type === "draft" ? draft.body.content : undefined;
  const stages = content && "stages" in content ? content.stages ?? [] : [];
  return { ...discoveredSourceDocuments(stages.map(stage => stage.transcript)),
    ...preparedSourceDocumentsForDraft(draft, attemptsById) };
}

export type ThreadEvents = Wire["ThreadEventsView"];

export type ThreadCapabilities = Wire["ThreadCapabilities"];

export type WorkflowContextChoice = Wire["WorkflowContextChoice"];

export type WorkflowExampleSource = Wire["PreparedExampleSource"];

export type WorkflowPreview = Wire["WorkflowPreview"];

export type AcceptanceReceipt = Wire["AcceptanceReceipt"];

export type ThreadBatch = Wire["ThreadBatchView"];

export type DatamodelBatchPreview = Wire["DatamodelBatchPreview"];

export type ContinuationPreview = Wire["ContinuationPreview"];

export type PublicationReadiness = Wire["PublicationReadiness"];

export type ReviewedAsk = Wire["ReviewedCQ"];

export type RdfTerm = Wire["RdfTerm"];

export type ReviewedSelect = Wire["ReviewedCQ"];
export type ReviewedFixtureCQ = Wire["ReviewedFixtureCQ"];

export type PreparePublicationRequest = Wire["PreparePublication"];

export type PublicationPreparation = Wire["PublicationPreparation"];
