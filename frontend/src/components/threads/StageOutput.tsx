import React from "react";
import { useTranslation } from "react-i18next";
import { discoveredSourceDocuments } from "../../threads/search";
import { isModelProposal, StageCheckpoint } from "../../threads/types";
import { ArtifactProposalDetails } from "./ArtifactDraftReview";
import CQProposalDetails from "./CQProposalDetails";
import { DraftCheckStatus, ReportDetails } from "./DraftReviewDetails";
import { ModelProposalDetails } from "./ModelDraftReview";
import { AssessmentDetails, VerificationDetails } from "./ReportDraftReview";
import SearchReceiptList from "./SearchReceiptList";

export default function StageOutput({ checkpoint, sourceDocuments = {}, onOpenDocument }: {
  checkpoint: StageCheckpoint;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void }) {
  const { t } = useTranslation();
  const stage = checkpoint.stage;
  const proposal = stage.proposal;
  const summary = proposal && "summary" in proposal ? proposal.summary : "";
  const kind = stage.proposal_kind;
  const evidenceDocuments = { ...discoveredSourceDocuments([stage.transcript]), ...sourceDocuments };
  return <div>
    {stage.source_id && <p className="threads-hint">{t("threads.stageReviewSource", { id: stage.source_id })}</p>}
    {summary && kind !== "assessment" && <p>{summary}</p>}
    <DraftCheckStatus report={stage.report} passedText={t("threads.stageReviewChecksPassed")}
      needsWorkText={t("threads.stageReviewChecksNeedWork")} />
    {(kind === "tbox" || kind === "abox" || kind === "shacl") &&
      <ArtifactProposalDetails kind={kind} proposal={proposal}
        sourceDocuments={evidenceDocuments} onOpenDocument={onOpenDocument} />}
    {kind === "verification" && proposal && "contract_report" in proposal && <VerificationDetails value={proposal} />}
    {kind === "assessment" && proposal && "assessment" in proposal && <AssessmentDetails value={proposal} />}
    {(kind === "cq" || kind === "plan") && proposal && "questions" in proposal && <CQProposalDetails
      questions={proposal.questions} unresolved={proposal.unresolved} />}
    {kind === "model" && isModelProposal(proposal) && <ModelProposalDetails model={proposal}
      candidate={stage.candidate}
      sourceDocuments={evidenceDocuments} onOpenDocument={onOpenDocument} />}
    <SearchReceiptList transcript={stage.transcript} onOpenDocument={onOpenDocument} />
    <ReportDetails title={t("threads.stageReviewExactOutput")} report={proposal} />
    <ReportDetails title={t("threads.stageReviewCheckpointDetails")} report={checkpoint} />
  </div>;
}
