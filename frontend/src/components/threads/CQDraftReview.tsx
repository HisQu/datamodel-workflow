import React from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft, DraftReviewDecision } from "../../threads/types";
import CQProposalDetails from "./CQProposalDetails";
import { DraftCheckStatus } from "./DraftReviewDetails";

interface Props { content: DatamodelDraft; revision?: number; reviewDecision?: DraftReviewDecision }

export default function CQDraftReview({ content, revision, reviewDecision }: Props) {
  const { t } = useTranslation();
  const stage = content.stages?.find(item => item.stage_id === content.selected_cq_stage_id && item.proposal_kind === "cq");
  const proposal = stage?.proposal && "questions" in stage.proposal ? stage.proposal : undefined;
  return <section className="threads-review threads-cq-review" aria-label={t("threads.cqDraftReview")}>
    <div className="threads-section-heading"><h3>{t("threads.cqDraftReview")}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}</div>
    <p className="threads-hint">{t("threads.cqUnassessedNotice")}</p>
    <CQProposalDetails questions={proposal?.questions} unresolved={proposal?.unresolved}
      changes={content.cq_changes} />
    <DraftCheckStatus report={content.report} reviewDecision={reviewDecision}
      passedText={t("threads.cqChecksPassed")} needsWorkText={t("threads.cqChecksNeedWork")} />
  </section>;
}
