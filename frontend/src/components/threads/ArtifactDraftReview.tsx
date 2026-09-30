import React from "react";
import { useTranslation } from "react-i18next";
import { DatamodelDraft, DraftReviewDecision, isArtifactKind, selectedArtifactStage } from "../../threads/types";
import { CodeDetails, DraftCheckStatus, SourceEvidenceList } from "./DraftReviewDetails";
import CQProposalDetails from "./CQProposalDetails";

interface Props {
  content: DatamodelDraft;
  revision?: number;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
  reviewDecision?: DraftReviewDecision;
}

type ArtifactProposal = NonNullable<NonNullable<DatamodelDraft["stages"]>[number]["proposal"]>;

export function ArtifactProposalDetails({ kind, proposal, sourceDocuments = {}, onOpenDocument }: {
  kind: "plan" | "tbox" | "abox" | "shacl";
  proposal?: ArtifactProposal | null;
  sourceDocuments?: Record<string, string>;
  onOpenDocument?: (documentId: string) => void;
}) {
  const { t } = useTranslation();
  return <>
    {kind === "plan" && proposal && "questions" in proposal && <CQProposalDetails questions={proposal?.questions} unresolved={proposal?.unresolved} />}
    {kind === "tbox" && proposal && "tbox" in proposal && typeof proposal.tbox === "string" && <>
      <CodeDetails title={t("threads.proposedTbox")} content={proposal?.tbox} />
      <CodeDetails title={t("threads.ontologyRemovals")} content={"tbox_removals_nt" in proposal ? proposal.tbox_removals_nt : undefined} />
    </>}
    {kind === "abox" && proposal && "abox" in proposal && typeof proposal.abox === "string" && <>
      <CodeDetails title={t("threads.exampleAbox")} content={proposal?.abox} />
      {"evidence" in proposal && Boolean(proposal.evidence?.length) && <><h4>{t("threads.sourceEvidence")}</h4>
        <SourceEvidenceList evidence={proposal.evidence ?? []} sourceDocuments={sourceDocuments}
          onOpenDocument={onOpenDocument} /></>}
    </>}
    {kind === "shacl" && proposal && "shapes" in proposal && <>
      <CodeDetails title={t("threads.proposedShapes")} content={proposal?.shapes} />
      <CodeDetails title={t("threads.shapeRemovals")} content={"shape_removals_nt" in proposal ? proposal.shape_removals_nt : undefined} />
    </>}
  </>;
}

export default function ArtifactDraftReview({ content, revision, sourceDocuments, onOpenDocument, reviewDecision }: Props) {
  const { t } = useTranslation();
  if (!isArtifactKind(content.kind)) return null;
  const stage = selectedArtifactStage(content);
  const proposal = stage?.proposal;
  return <section className="threads-review threads-model-review"
    aria-label={t("threads.artifactDraftReview", { kind: t(`threads.artifactKind.${content.kind}`) })}>
    <div className="threads-section-heading">
      <h3>{t("threads.artifactDraftReview", { kind: t(`threads.artifactKind.${content.kind}`) })}</h3>
      {revision !== undefined && <span>{t("threads.revision", { revision })}</span>}
    </div>
    <p className="threads-hint">{t("threads.artifactProposalNotice")}</p>
    {proposal && "summary" in proposal && proposal.summary && <p>{proposal.summary}</p>}
    <DraftCheckStatus report={content.report} reviewDecision={reviewDecision}
      passedText={t("threads.artifactChecksPassed")} needsWorkText={t("threads.artifactChecksNeedWork")} />
    <ArtifactProposalDetails kind={content.kind} proposal={proposal} sourceDocuments={sourceDocuments}
      onOpenDocument={onOpenDocument} />
  </section>;
}
