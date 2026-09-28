import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { DraftReport, DraftReviewDecision, SourceEvidence } from "../../threads/types";

export function DraftCheckStatus({ report, reviewDecision, passedText, needsWorkText, warnings = [] }: {
  report?: DraftReport;
  reviewDecision?: DraftReviewDecision;
  passedText: string;
  needsWorkText: string;
  warnings?: readonly string[];
}) {
  const { t } = useTranslation();
  const issues = report?.issues ?? [];
  return <div className={reviewDecision === "changes_requested" || !report?.valid ? "threads-error" : "threads-notice"}>
    {reviewDecision ? t(`threads.reviewDecision.${reviewDecision}`) : report?.valid ? passedText : needsWorkText}
    {issues.length > 0 && <ul>{issues.map((issue, index) => <li key={index}>
      {issue.location ? `${issue.location}: ` : ""}{issue.message}</li>)}</ul>}
    {warnings.map((warning, index) => <p key={index}>{warning}</p>)}
  </div>;
}

export function CodeDetails({ title, content }: { title: string; content?: string | null }) {
  const [open, setOpen] = useState(false);
  return content?.trim() ? <details className="threads-model-detail" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{title}</summary>{open && <pre>{content}</pre>}</details> : null;
}

export function ReportDetails({ report, title }: { report: unknown; title: string }) {
  const [open, setOpen] = useState(false);
  return <details className="threads-model-detail" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{title}</summary>{open && <pre>{JSON.stringify(report, null, 2)}</pre>}</details>;
}

export function SourceEvidenceList({ evidence, sourceDocuments = {}, onOpenDocument }: {
  evidence: readonly SourceEvidence[];
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
}) {
  const { t } = useTranslation();
  return <ul className="threads-evidence">{evidence.map((item, index) => <li key={`${item.source_id}-${item.segment_id}-${index}`}>
    <span>{sourceDocuments[item.source_id] && onOpenDocument ?
      <button type="button" className="threads-evidence-link"
        title={`${t("threads.searchReceiptOpenCurrent")} · ${item.source_id}`}
        onClick={() => onOpenDocument(sourceDocuments[item.source_id])}>
        {sourceDocuments[item.source_id]}</button> : sourceDocuments[item.source_id] ?? item.source_id}
      {item.segment_id && <> · {item.segment_id}</>} · {t(`threads.evidenceBasis.${item.basis}`)}</span>
    <blockquote>{item.quote}</blockquote>
    {item.rationale && <p className="threads-hint">{item.rationale}</p>}
  </li>)}</ul>;
}
