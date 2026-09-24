import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft } from "../../threads/types";

interface Props {
  content: DatamodelDraft;
  revision?: number;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
}

function CodeDetails({ title, content }: { title: string; content?: string | null }) {
  const [open, setOpen] = useState(false);
  return content?.trim() ? <details className="threads-model-detail" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{title}</summary>{open && <pre>{content}</pre>}</details> : null;
}

function ReportDetails({ report, title }: { report: unknown; title: string }) {
  const [open, setOpen] = useState(false);
  return <details className="threads-model-detail" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{title}</summary>{open && <pre>{JSON.stringify(report, null, 2)}</pre>}</details>;
}

function countTriples(content?: string): number {
  return content?.split("\n").filter(line => line.trim()).length ?? 0;
}

export default function ModelDraftReview({ content, revision, sourceDocuments = {}, onOpenDocument }: Props) {
  const { t } = useTranslation();
  const plan = [...(content.stages ?? [])].reverse().find(stage => stage.proposal_kind === "plan")?.proposal;
  const modelStage = [...(content.stages ?? [])].reverse().find(stage => stage.proposal_kind === "model");
  const model = modelStage?.proposal;
  const candidate = modelStage?.candidate;
  const questions = plan?.questions ?? [];
  const issues = content.report?.issues ?? [];
  return <section className="threads-review threads-model-review" aria-label={t("threads.modelDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.modelDraftReview")}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className="threads-hint">{t("threads.modelProposalNotice")}</p>
    <h4>{t("threads.proposedQuestions")}</h4>
    {questions.length ? <ol>{questions.map(question => <li key={question.id}>
      <strong>{question.question}</strong>{question.rationale && <p className="threads-hint">{question.rationale}</p>}
    </li>)}</ol> : <p className="threads-hint">{t("threads.noProposedQuestions")}</p>}
    {Boolean(plan?.unresolved?.length) && <><h4>{t("threads.unresolved")}</h4>
      <ul>{plan!.unresolved!.map((issue, index) => <li key={index}>{issue}</li>)}</ul></>}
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
      <ul className="threads-evidence">{model!.evidence!.map((evidence, index) => <li key={index}>
        <span>{sourceDocuments[evidence.source_id] && onOpenDocument ?
          <button type="button" className="threads-evidence-link" onClick={() => onOpenDocument(sourceDocuments[evidence.source_id])}>
            {evidence.source_id} ({sourceDocuments[evidence.source_id]})</button> : evidence.source_id} · {evidence.segment_id} · {t(`threads.evidenceBasis.${evidence.basis}`)}</span>
        <blockquote>{evidence.quote}</blockquote>
        {evidence.rationale && <p className="threads-hint">{evidence.rationale}</p>}
      </li>)}</ul></>}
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
