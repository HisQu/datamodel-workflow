import React from "react";
import { useTranslation } from "react-i18next";
import { ExtractionDraft } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { CodeDetails, ReportDetails, SourceEvidenceList } from "./DraftReviewDetails";

interface Props {
  content: ExtractionDraft;
  revision?: number;
  reviewed: boolean;
  busy: boolean;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
  onReview?: (decision: "reviewed" | "changes_requested") => Promise<void>;
}

export default function ExtractionDraftReview({ content, revision, reviewed, busy, sourceDocuments, onOpenDocument, onReview }: Props) {
  const { t } = useTranslation();
  return <section className="threads-review" aria-label={t("threads.extractionDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.extractionDraftReview")}</h3>
      {revision != null && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className={content.report.valid ? "threads-notice" : "threads-error"}>
      {content.report.valid ? t("threads.extractionChecksPassed") : t("threads.extractionChecksNeedWork")}</p>
    {content.report.issues.length > 0 && <ul>{content.report.issues.map((issue, index) =>
      <li key={`${issue.code}-${index}`}>{issue.location}: {issue.message}</li>)}</ul>}
    {content.proposal ? <>
      <p>{content.proposal.summary}</p>
      <h4>{t("threads.sourceEvidence")}</h4>
      {content.proposal.evidence.length ? <SourceEvidenceList evidence={content.proposal.evidence}
        sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} /> :
        <p className="threads-hint">{t("threads.extractionNoEvidence")}</p>}
    </> : <p className="threads-notice">{t("threads.extractionNoProposal")}</p>}
    {content.unassessed_cqs.length > 0 && <><h4>{t("threads.extractionGaps")}</h4>
      <ul>{content.unassessed_cqs.map(id => <li key={id}>{id}</li>)}</ul></>}
    {content.interpretation_present && <p className="threads-notice">{t("threads.extractionInterpretation")}</p>}
    <CodeDetails title={t("threads.extractionAbox")} content={content.proposal?.abox} />
    {content.checker_report && <ReportDetails title={t("threads.extractionTechnicalChecks")}
      report={content.checker_report} />}
    <ReportDetails title={t("threads.extractionProvenance")} report={{
      candidate_sha256: content.candidate_sha256, run_input_sha256: content.run_input_sha256,
      evidence: content.proposal?.evidence ?? [],
    }} />
    {reviewed ? <p className="threads-notice">{t("threads.extractionReviewRecorded")}</p> : onReview && <div className="threads-actions">
      <AppButton variant="primary" onClick={() => onReview("reviewed")} disabled={busy || !content.report.valid}>
        {t("threads.markReviewed")}</AppButton>
      <AppButton onClick={() => onReview("changes_requested")} disabled={busy}>{t("threads.requestChanges")}</AppButton>
      <span className="threads-hint">{t("threads.extractionReviewOnly")}</span>
    </div>}
  </section>;
}
