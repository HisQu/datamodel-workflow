import type { InternalLinkEvent } from "../ui/internalLink";
import type { components } from "../api/schema.generated";
import { useUiTranslation } from "../i18n/useUiTranslation";
import { OntologyMatchReview } from "./review/OntologyReviewPanel";
import { useModelReview } from "./useModelReview";
import CandidateOntology from "./CandidateOntology";

type ArtifactRef = components["schemas"]["ArtifactRef"];
type Ready = components["schemas"]["ModelReviewReady"];

export interface ModelReviewProps {
  reference: ArtifactRef;
  accountId: string;
  comparison?: ArtifactRef;
  onOpenOntology?: (pin: components["schemas"]["OntologyPin"], event?: InternalLinkEvent) => void;
}

/** Exact read projection; human edits and decisions stay with the run controls. */
export default function ModelReview({ reference, accountId, comparison, onOpenOntology }: ModelReviewProps) {
  const { t } = useUiTranslation();
  const review = useModelReview(reference, accountId, comparison);
  if (reference.kind !== "model") return null;
  const data = review.data;
  return <section aria-label={t("modelReview.title")} className="space-y-4">
    <h3>{t("modelReview.title")}</h3>
    {review.isPending && <p>{t("common.loading")}</p>}
    {review.error && <p role="alert">{review.error.message}</p>}
    {data && <>
      <p>{data.proposal.summary}</p>
      <p>{t(data.report.valid ? "modelReview.checksPassed" : "modelReview.checksNeedAttention")}</p>
      {data.report.issues?.map((issue, index) => <p key={index}>{issue.location}: {issue.message}</p>)}
      {data.check_evidence && <Code title={t("modelReview.checkEvidence")} value={JSON.stringify(data.check_evidence, null, 2)} />}
      {data.status === "unavailable"
        ? <><p role="status">{t(`modelReview.unavailable.${data.reason}`)}</p><Proposal proposal={data.proposal} /></>
        : <ReadyReview key={JSON.stringify(data.reference)} data={data} onOpenOntology={onOpenOntology} />}
      {data.comparison && <section aria-label={t("modelReview.comparison")}>
        <h4>{t(data.comparison.authority === "accepted_result" ? "modelReview.acceptedComparison" : "modelReview.draftComparison")}</h4>
        <p className="break-all">{data.comparison.reference.sha256}</p>
        {data.comparison.acceptance && <p>{t("modelReview.acceptedBy", { actor: data.comparison.acceptance.actor_id })}</p>}
        <p>{data.comparison.proposal.summary}</p>
        <Proposal proposal={data.comparison.proposal} />
      </section>}
    </>}
  </section>;
}

function ReadyReview({ data, onOpenOntology }: { data: Ready; onOpenOntology?: ModelReviewProps["onOpenOntology"] }) {
  const { t } = useUiTranslation();
  return <>
    <p className="break-all">{t("modelReview.snapshot", { hash: data.snapshot.closure_sha256 })}</p>
    <p>{t("modelReview.target", { path: data.target_module_path })}</p>
    <CandidateOntology graph={data.graph} reference={data.reference} snapshot={data.snapshot} onOpenOntology={onOpenOntology} />
    <section aria-label={t("modelReview.files")}>
      <h4>{t("modelReview.files")}</h4>
      {data.files.map(file => <details key={`${file.kind}:${file.path}`}>
        <summary>{file.path} — {t(file.editable ? "modelReview.writableSource" : "modelReview.readOnlySource")}</summary>
        <p className="break-all">{file.before_sha256 ?? t("modelReview.newFile")} → {file.after_sha256}</p>
        {file.before_content !== null && <Code title={t("modelReview.before")} value={file.before_content} />}
        <Code title={t("modelReview.after")} value={file.after_content} />
      </details>)}
    </section>
    <section aria-label={t("modelReview.patch")}>
      <h4>{t("modelReview.patch")}</h4>
      <Code title={t("modelReview.tboxAdditions")} value={data.tbox_additions_nt} />
      <Code title={t("modelReview.tboxRemovals")} value={data.tbox_removals_nt} />
      <Code title={t("modelReview.shapeAdditions")} value={data.shape_additions_nt} />
      <Code title={t("modelReview.shapeRemovals")} value={data.shape_removals_nt} />
    </section>
    <section aria-label={t("modelReview.questions")}>
      <h4>{t("modelReview.questions")}</h4>
      {data.plan ? <ol>{data.plan.proposal.questions.map(question => <li key={question.id}>
        <strong>{question.question}</strong><p>{question.rationale}</p>
        <small>{question.id}</small>
      </li>)}</ol> : <p>{t("modelReview.planUnavailable")}</p>}
      {data.proposal.queries?.map(query => <Code key={query.question_id} title={`${t("modelReview.query")} ${query.question_id}`} value={query.query} />)}
      <Code title={t("modelReview.baseQuestions")} value={JSON.stringify(data.base_cqs, null, 2)} />
    </section>
    <OntologyMatchReview rows={data.rows} t={t} />
    <Proposal proposal={data.proposal} />
  </>;
}

function Proposal({ proposal }: { proposal: components["schemas"]["ModelProposal"] }) {
  const { t } = useUiTranslation();
  return <details><summary>{t("modelReview.proposal")}</summary>
    <Code title="TBox" value={proposal.tbox} /><Code title="ABox" value={proposal.abox} />
    <Code title="SHACL" value={proposal.shapes} />
  </details>;
}

function Code({ title, value }: { title: string; value: string }) {
  return <details><summary>{title}</summary><pre className="overflow-auto whitespace-pre-wrap">{value}</pre></details>;
}
