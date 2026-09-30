import React from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft, DraftReviewDecision, ModelProposal, selectedModelStage } from "../../threads/types";
import { CodeDetails, DraftCheckStatus, ReportDetails, SourceEvidenceList } from "./DraftReviewDetails";
import CQProposalDetails from "./CQProposalDetails";

interface Props {
  content: DatamodelDraft;
  revision?: number;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
  reviewDecision?: DraftReviewDecision;
}

function countTriples(content?: string): number {
  return content?.split("\n").filter(line => line.trim()).length ?? 0;
}

type ModelStage = NonNullable<DatamodelDraft["stages"]>[number];

export function ModelProposalDetails({ model, candidate, sourceDocuments = {}, onOpenDocument }: {
  model?: ModelProposal | null;
  candidate?: ModelStage["candidate"];
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
}) {
  const { t } = useTranslation();
  const evidence = model?.evidence ?? [];
  return <>
    {Boolean(evidence.length) && <><h4>{t("threads.sourceEvidence")}</h4>
      <SourceEvidenceList evidence={evidence} sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} /></>}
    <CodeDetails title={t("threads.proposedTbox")} content={model?.tbox} />
    <CodeDetails title={t("threads.exampleAbox")} content={model?.abox} />
    <CodeDetails title={t("threads.proposedShapes")} content={model?.shapes} />
    <CodeDetails title={t("threads.ontologyAdditions")} content={candidate?.tbox_patch?.additions_nt} />
    <CodeDetails title={t("threads.ontologyRemovals")} content={candidate?.tbox_patch?.removals_nt} />
    <CodeDetails title={t("threads.shapeAdditions")} content={candidate?.shape_patch?.additions_nt} />
    <CodeDetails title={t("threads.shapeRemovals")} content={candidate?.shape_patch?.removals_nt} />
    {model?.queries?.map(query => <CodeDetails key={query.question_id}
      title={`${t("threads.proposedQuery")} ${query.question_id}`} content={query.query} />)}
    {candidate?.modules?.map(file => <CodeDetails key={file.path} title={file.path} content={file.content} />)}
    {candidate?.shape_modules?.map(file => <CodeDetails key={file.path} title={file.path} content={file.content} />)}
    {candidate?.contract_report && <ReportDetails title={t("threads.contractReport")}
      report={candidate.contract_report} />}
  </>;
}

export default function ModelDraftReview({ content, revision, sourceDocuments = {}, onOpenDocument, reviewDecision }: Props) {
  const { t } = useTranslation();
  const planProposal = (content.selected_plan_stage_id
    ? content.stages?.find(stage => stage.stage_id === content.selected_plan_stage_id &&
      stage.proposal_kind === "plan" && stage.report?.valid !== false)
    : [...(content.stages ?? [])].reverse().find(stage => stage.proposal_kind === "plan"))?.proposal;
  const plan = planProposal && "questions" in planProposal ? planProposal : undefined;
  const modelStage = selectedModelStage(content);
  const cqStage = !plan ? [...(content.stages ?? [])].reverse().find(stage =>
    stage.proposal_kind === "cq" && stage.report?.valid && stage.proposal &&
    "questions" in stage.proposal && stage.proposal.questions.length) : null;
  const model = modelStage?.proposal;
  const candidate = modelStage?.candidate;
  const cqProposal = cqStage?.proposal;
  const questionProposal = plan ?? (cqProposal && "questions" in cqProposal ? cqProposal : undefined);
  const questions = questionProposal?.questions ?? [];
  return <section className="threads-review threads-model-review" aria-label={t("threads.modelDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.modelDraftReview")}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className="threads-hint">{t("threads.modelProposalNotice")}</p>
    {cqStage && <p className="threads-hint">{t("threads.cqProposalPendingPlan")}</p>}
    <CQProposalDetails questions={questions} unresolved={questionProposal?.unresolved} changes={content.cq_changes} />
    {candidate && <><h4>{t("threads.modelChanges")}</h4>
      <ul>
        <li>{t("threads.ontologyChanges", { added: countTriples(candidate.tbox_patch?.additions_nt),
          removed: countTriples(candidate.tbox_patch?.removals_nt) })}</li>
        <li>{t("threads.shapeChanges", { added: countTriples(candidate.shape_patch?.additions_nt),
          removed: countTriples(candidate.shape_patch?.removals_nt) })}</li>
      </ul></>}
    <DraftCheckStatus report={content.report} reviewDecision={reviewDecision}
      passedText={t("threads.modelChecksPassed")} needsWorkText={t("threads.modelChecksNeedWork")}
      warnings={candidate?.warnings} />
    <ModelProposalDetails model={model} candidate={candidate} sourceDocuments={sourceDocuments}
      onOpenDocument={onOpenDocument} />
  </section>;
}
