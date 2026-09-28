import React from "react";
import { useTranslation } from "react-i18next";
import { searchReceipts } from "../../threads/search";
import { briefDocumentRevision } from "../../types/documentRef";
import { ReportDetails } from "./DraftReviewDetails";

export default function SearchReceiptList({ transcript, onOpenDocument }: {
  transcript: unknown;
  onOpenDocument?: (documentId: string) => void;
}) {
  const { t } = useTranslation();
  const receipts = searchReceipts(transcript);
  if (!receipts.length) return null;
  return <div className="threads-search-receipts">
    {receipts.map((receipt, index) => <section key={index} className="threads-batch-result">
      <h4>{t("threads.searchReceiptTitle", { query: receipt.query })}</h4>
      {receipt.incomplete && <p className="threads-notice">{
        receipt.omission_reasons.length > 0 ?
          receipt.omission_reasons.map(reason => t(`threads.searchOmission.${reason}`, {
            defaultValue: t("threads.searchOmission.other"),
          })).join("; ") :
          t("threads.searchReceiptIncomplete")
      }</p>}
      {receipt.hits.length === 0 ? <p>{t("threads.searchReceiptEmpty")}</p> :
        <ol className="threads-evidence">{receipt.hits.map(({ source }, hitIndex) =>
          <li key={`${source.source_id}-${hitIndex}`}>
            <strong>{source.document.document_id}</strong> <span title={source.document.revision}>
              {t("threads.searchReceiptRevision", { revision: briefDocumentRevision(source.document.revision) })}</span>
            {onOpenDocument && <>{" "}
              <button type="button" className="threads-evidence-link"
                onClick={() => onOpenDocument(source.document.document_id)}>
                {t("threads.searchReceiptOpenCurrent")}</button></>}
          </li>)}</ol>}
      <ReportDetails title={t("threads.searchReceiptExact")} report={receipt} />
    </section>)}
  </div>;
}
