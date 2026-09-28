import React from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft } from "../../threads/types";
import CQProposalDetails from "./CQProposalDetails";

interface Props { content: DatamodelDraft; revision?: number }

export default function CQDraftReview({ content, revision }: Props) {
  const { t } = useTranslation();
  const stage = content.stages?.find(item => item.stage_id === content.selected_cq_stage_id && item.proposal_kind === "cq");
  const issues = content.report?.issues ?? [];
  return <section className="threads-review threads-cq-review" aria-label={t("threads.cqDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.cqDraftReview")}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className="threads-hint">{t("threads.cqUnassessedNotice")}</p>
    <CQProposalDetails questions={stage?.proposal?.questions} unresolved={stage?.proposal?.unresolved}
      changes={content.cq_changes} />
    <div className={content.report?.valid ? "threads-notice" : "threads-error"}>
      {content.report?.valid ? t("threads.cqChecksPassed") : t("threads.cqChecksNeedWork")}
      {issues.length > 0 && <ul>{issues.map((issue, index) => <li key={index}>
        {issue.location ? `${issue.location}: ` : ""}{issue.message}</li>)}</ul>}
    </div>
  </section>;
}
