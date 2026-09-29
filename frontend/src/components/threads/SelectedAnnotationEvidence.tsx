import React from "react";
import { useTranslation } from "react-i18next";
import { SelectedAnnotationRef } from "../../threads/types";
import { briefDocumentRevision } from "../../types/documentRef";

export default function SelectedAnnotationEvidence({ annotations }: { annotations: SelectedAnnotationRef[] }) {
  const { t } = useTranslation();
  return <div className="threads-cq-evidence">
    <p><strong>{t("threads.selectedAnnotations")}</strong></p>
    <ol>{annotations.map(item => <li key={item.source_id}>
      {item.document.document_id} · {briefDocumentRevision(item.document.revision)} ·
      {" "}{t("threads.workflowAcceptedRevision", { revision: item.accepted_revision })}
      <details><summary>{t("threads.workflowExactReference")}</summary>
        <p>{t("threads.workflowExamplePrimary")}: <code className="break-all">{JSON.stringify(item.document)}</code></p>
        <p>{t("threads.selectedAnnotationSource")}: <code className="break-all">{item.source_id}</code></p>
        <p>{t("threads.selectedAnnotationSnapshot")}: <code className="break-all">{item.snapshot_sha256}</code></p>
        <p>{t("threads.selectedAnnotationContent")}: <code className="break-all">{item.content_sha256}</code></p>
      </details>
    </li>)}</ol>
  </div>;
}
