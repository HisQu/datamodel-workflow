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
    {kind === "plan" && <CQProposalDetails questions={proposal?.questions} unresolved={proposal?.unresolved} />}
    {kind === "tbox" && <>
      <CodeDetails title={t("threads.proposedTbox")} content={proposal?.tbox} />
      <CodeDetails title={t("threads.ontologyRemovals")} content={proposal?.tbox_removals_nt} />
    </>}
    {kind === "abox" && <>
      <CodeDetails title={t("threads.exampleAbox")} content={proposal?.abox} />
      {Boolean(proposal?.evidence?.length) && <><h4>{t("threads.sourceEvidence")}</h4>
        <SourceEvidenceList evidence={proposal!.evidence!} sourceDocuments={sourceDocuments}
          onOpenDocument={onOpenDocument} /></>}
    </>}
    {kind === "shacl" && <>
      <CodeDetails title={t("threads.proposedShapes")} content={proposal?.shapes} />
      <CodeDetails title={t("threads.shapeRemovals")} content={proposal?.shape_removals_nt} />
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
    {proposal?.summary && <p>{proposal.summary}</p>}
    <DraftCheckStatus report={content.report} reviewDecision={reviewDecision}
      passedText={t("threads.artifactChecksPassed")} needsWorkText={t("threads.artifactChecksNeedWork")} />
    <ArtifactProposalDetails kind={content.kind} proposal={proposal} sourceDocuments={sourceDocuments}
      onOpenDocument={onOpenDocument} />
  </section>;
}
