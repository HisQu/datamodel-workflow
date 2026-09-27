import React from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft } from "../../threads/types";
import { CodeDetails, ReportDetails, SourceEvidenceList } from "./DraftReviewDetails";

interface Props {
  content: DatamodelDraft;
  revision?: number;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
}

function countTriples(content?: string): number {
  return content?.split("\n").filter(line => line.trim()).length ?? 0;
}

export default function ModelDraftReview({ content, revision, sourceDocuments = {}, onOpenDocument }: Props) {
  const { t } = useTranslation();
  const plan = (content.selected_plan_stage_id
    ? content.stages?.find(stage => stage.stage_id === content.selected_plan_stage_id &&
      stage.proposal_kind === "plan" && stage.report?.valid !== false)
    : [...(content.stages ?? [])].reverse().find(stage => stage.proposal_kind === "plan"))?.proposal;
  const modelStage = content.selected_model_stage_id
    ? content.stages?.find(stage => stage.stage_id === content.selected_model_stage_id && stage.proposal_kind === "model")
    : [...(content.stages ?? [])].reverse().find(stage => stage.proposal_kind === "model");
  const cqStage = !plan ? [...(content.stages ?? [])].reverse().find(stage =>
    stage.proposal_kind === "cq" && stage.report?.valid && stage.proposal?.questions?.length) : null;
  const model = modelStage?.proposal;
  const candidate = modelStage?.candidate;
  const questionProposal = plan ?? cqStage?.proposal;
  const questions = questionProposal?.questions ?? [];
  const issues = content.report?.issues ?? [];
  return <section className="threads-review threads-model-review" aria-label={t("threads.modelDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.modelDraftReview")}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className="threads-hint">{t("threads.modelProposalNotice")}</p>
    {cqStage && <p className="threads-hint">{t("threads.cqProposalPendingPlan")}</p>}
    <h4>{t("threads.proposedQuestions")}</h4>
    {questions.length ? <ol>{questions.map(question => <li key={question.id}>
      <strong>{question.question}</strong>{question.rationale && <p className="threads-hint">{question.rationale}</p>}
    </li>)}</ol> : <p className="threads-hint">{t("threads.noProposedQuestions")}</p>}
    {Boolean(questionProposal?.unresolved?.length) && <><h4>{t("threads.unresolved")}</h4>
      <ul>{questionProposal!.unresolved!.map((issue, index) => <li key={index}>{issue}</li>)}</ul></>}
    {Boolean(content.cq_changes?.length) && <><h4>{t("threads.questionChanges")}</h4>
      <ul>{content.cq_changes!.map((change, index) => <li key={`${change.question_id}-${index}`}>
        <strong>{t(`threads.cqChange.${change.kind}`)}</strong> {change.current?.question || change.previous?.question || change.question_id}
        {change.rationale && <span className="threads-hint"> — {change.rationale}</span>}
      </li>)}</ul></>}
    {candidate && <><h4>{t("threads.modelChanges")}</h4>
      <ul>
        <li>{t("threads.ontologyChanges", { added: countTriples(candidate.tbox_patch?.additions_nt),
          removed: countTriples(candidate.tbox_patch?.removals_nt) })}</li>
        <li>{t("threads.shapeChanges", { added: countTriples(candidate.shape_patch?.additions_nt),
          removed: countTriples(candidate.shape_patch?.removals_nt) })}</li>
      </ul></>}
    {Boolean(model?.evidence?.length) && <><h4>{t("threads.sourceEvidence")}</h4>
      <SourceEvidenceList evidence={model!.evidence!} sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} /></>}
    <div className={content.report?.valid ? "threads-notice" : "threads-error"}>
      {content.report?.valid ? t("threads.modelChecksPassed") : t("threads.modelChecksNeedWork")}
      {issues.length > 0 && <ul>{issues.map((issue, index) => <li key={index}>
        {issue.location ? `${issue.location}: ` : ""}{issue.message}</li>)}</ul>}
      {candidate?.warnings?.map((warning, index) => <p key={index}>{warning}</p>)}
    </div>
    <>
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
    </>
  </section>;
}
