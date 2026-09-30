import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ExtractionDraft } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";
import { CodeDetails, ReportDetails, SourceEvidenceList } from "./DraftReviewDetails";

interface Props {
  content: ExtractionDraft;
  revision?: number;
  reviewed: boolean;
  busy: boolean;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
  onReview?: (decision: "reviewed" | "changes_requested") => Promise<void>;
  onDiscussModel?: (evidenceIndex: number, reason: string, stillCurrent: () => boolean) => Promise<void>;
}

export default function ExtractionDraftReview({ content, revision, reviewed, busy, sourceDocuments, onOpenDocument, onReview, onDiscussModel }: Props) {
  const { t } = useTranslation();
  const [evidenceIndex, setEvidenceIndex] = useState<number | "">("");
  const [reason, setReason] = useState("");
  const choiceVersion = useRef(0);
  useEffect(() => () => { choiceVersion.current += 1; }, []);
  const issues = content.report.issues ?? [];
  const unassessedCqs = content.unassessed_cqs ?? [];
  return <section className="threads-review" aria-label={t("threads.extractionDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.extractionDraftReview")}</h3>
      {revision != null && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className={content.report.valid ? "threads-notice" : "threads-error"}>
      {content.report.valid ? t("threads.extractionChecksPassed") : t("threads.extractionChecksNeedWork")}</p>
    {issues.length > 0 && <ul>{issues.map((issue, index) =>
      <li key={`${issue.code}-${index}`}>{issue.location}: {issue.message}</li>)}</ul>}
    {content.proposal ? <>
      <p>{content.proposal.summary}</p>
      <h4>{t("threads.sourceEvidence")}</h4>
      {content.proposal.evidence.length ? <SourceEvidenceList evidence={content.proposal.evidence}
        sourceDocuments={sourceDocuments} onOpenDocument={onOpenDocument} /> :
        <p className="threads-hint">{t("threads.extractionNoEvidence")}</p>}
    </> : <p className="threads-notice">{t("threads.extractionNoProposal")}</p>}
    {unassessedCqs.length > 0 && <><h4>{t("threads.extractionGaps")}</h4>
      <ul>{unassessedCqs.map(id => <li key={id}>{id}</li>)}</ul></>}
    {content.interpretation_present && <p className="threads-notice">{t("threads.extractionInterpretation")}</p>}
    <CodeDetails title={t("threads.extractionAbox")} content={content.proposal?.abox} />
    {content.checker_report && <ReportDetails title={t("threads.extractionTechnicalChecks")}
      report={content.checker_report} />}
    <ReportDetails title={t("threads.extractionProvenance")} report={{
      candidate_sha256: content.candidate_sha256, run_input_sha256: content.run_input_sha256,
      evidence: content.proposal?.evidence ?? [],
    }} />
    {onDiscussModel && content.proposal?.evidence.length ? <details className="threads-model-detail">
      <summary>{t("threads.discussModel")}</summary>
      <p className="threads-hint">{t("threads.discussModelHint")}</p>
      <label htmlFor="threads-exception-evidence">{t("threads.discussModelEvidence")}</label>
      <select id="threads-exception-evidence" className={FORM_SELECT_CLASS} value={evidenceIndex}
        disabled={busy} onChange={event => { choiceVersion.current += 1; setEvidenceIndex(Number(event.target.value)); }}>
        <option value="" disabled>{t("threads.discussModelChooseEvidence")}</option>
        {content.proposal.evidence.map((item, index) => <option key={index} value={index}>
          {index + 1}. {item.source_id} · {item.segment_id} · {item.quote.slice(0, 100)}
        </option>)}
      </select>
      <label htmlFor="threads-exception-reason">{t("threads.discussModelReason")}</label>
      <textarea id="threads-exception-reason" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000}
        value={reason} disabled={busy} onChange={event => { choiceVersion.current += 1; setReason(event.target.value); }} />
      <div className="threads-actions"><AppButton onClick={() => {
        if (evidenceIndex === "") return;
        const version = choiceVersion.current;
        void onDiscussModel(evidenceIndex, reason.trim(), () => version === choiceVersion.current);
      }} disabled={busy || evidenceIndex === "" || !reason.trim()}>{t("threads.discussModelAction")}</AppButton></div>
    </details> : null}
    {reviewed ? <p className="threads-notice">{t("threads.extractionReviewRecorded")}</p> : onReview && <div className="threads-actions">
      <AppButton variant="primary" onClick={() => onReview("reviewed")} disabled={busy || !content.report.valid}>
        {t("threads.markReviewed")}</AppButton>
      <AppButton onClick={() => onReview("changes_requested")} disabled={busy}>{t("threads.requestChanges")}</AppButton>
      <span className="threads-hint">{t("threads.extractionReviewOnly")}</span>
    </div>}
  </section>;
}
