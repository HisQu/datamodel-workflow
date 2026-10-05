import { useLayoutEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import type { components } from "../api/schema.generated";
import { api, requireData } from "../api/client";
import { useUiTranslation } from "../i18n/useUiTranslation";
import { sameResultReference } from "../threads/exactResult";
import AppButton from "../ui/AppButton";
import { useModelReview } from "./useModelReview";
import OntologyReviewPanel from "./review/OntologyReviewPanel";
import type { OntologyMergeDecisionState } from "./review/types";
import { buildDecisionPayloads, buildInitialDecisionMap } from "./review/ontologyMergeDecisionState";
import type { InternalLinkEvent } from '../ui/internalLink';

type Schema = components["schemas"];
type Preview = Schema["ModelMergeReady"] | Schema["ModelMergeConflicts"];

export interface ModelMergeEditorProps {
  reference: Schema["ArtifactRef"];
  accountId: string;
  scopeKey: string;
  disabled?: boolean;
  onUseProposal: (proposal: Schema["ModelProposal"]) => void;
  onOpenOntology?: (pin: Schema['OntologyPin'], event?: InternalLinkEvent) => void;
}

/** A package preview authors local input for the ordinary checked human edit. */
export default function ModelMergeEditor(props: ModelMergeEditorProps) {
  return <ScopedModelMergeEditor key={JSON.stringify([props.accountId, props.scopeKey, props.reference])} {...props} />;
}

function ScopedModelMergeEditor({ reference, accountId, disabled, onUseProposal, onOpenOntology }: ModelMergeEditorProps) {
  const { t } = useUiTranslation();
  const review = useModelReview(reference, accountId);
  const data = review.data;
  return <section aria-label={t("modelMerge.title")} className="space-y-4">
    <h3>{t("modelMerge.title")}</h3>
    {review.isPending && <p>{t("common.loading")}</p>}
    {review.error && <p role="alert">{review.error.message}</p>}
    {data && <>
      <section aria-label={t("modelMerge.originalReport")}>
        <h4>{t("modelMerge.originalReport")}</h4>
        <p>{t(data.report.valid ? "modelReview.checksPassed" : "modelReview.checksNeedAttention")}</p>
        {data.report.issues?.map((issue, index) => <p key={index}>{issue.location}: {issue.message}</p>)}
        {data.check_evidence && <details><summary>{t("modelReview.checkEvidence")}</summary>
          <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(data.check_evidence, null, 2)}</pre>
        </details>}
      </section>
      {data.status === "unavailable" ? <p role="status">{t(`modelReview.unavailable.${data.reason}`)}</p>
        : <MergeDecisions key={data.review_sha256} data={data} disabled={disabled} onUseProposal={onUseProposal} onOpenOntology={onOpenOntology} />}
    </>}
  </section>;
}

function MergeDecisions({ data, disabled = false, onUseProposal, onOpenOntology }: {
  data: Schema["ModelReviewReady"];
  disabled?: boolean;
  onUseProposal: ModelMergeEditorProps["onUseProposal"];
  onOpenOntology?: ModelMergeEditorProps['onOpenOntology'];
}) {
  const { t } = useUiTranslation();
  const [decisions, setDecisions] = useState<Record<string, OntologyMergeDecisionState>>(
    () => buildInitialDecisionMap(data.rows, data.target_documents));
  const [result, setResult] = useState<{ preview: Preview; generation: number } | null>(null);
  const generation = useRef(0);
  const blocked = useRef(disabled);
  useLayoutEffect(() => {
    blocked.current = disabled;
    generation.current += 1;
    setResult(null);
    return () => { generation.current += 1; blocked.current = true; };
  }, [disabled]);
  const prepare = useMutation({
    mutationFn: async (command: { body: Schema["ModelMergePreviewRequest"]; generation: number }) => {
      if (blocked.current || command.generation !== generation.current) throw new Error(t("modelMerge.stale"));
      const preview = requireData(await api.POST("/api/results/model-review/preview", { body: command.body }));
      if (!sameResultReference(preview.reference, command.body.reference)
        || preview.review_sha256 !== command.body.expected_review_sha256) throw new Error(t("modelReview.identityError"));
      return preview;
    },
    onSuccess: (preview, command) => {
      if (!blocked.current && command.generation === generation.current) setResult({ preview, generation: command.generation });
    },
  });
  function change(iri: string, decision: OntologyMergeDecisionState) {
    if (blocked.current) return;
    generation.current += 1;
    setResult(null);
    setDecisions(current => ({ ...current, [iri]: decision }));
  }
  const preview = result?.generation === generation.current && !disabled ? result.preview : undefined;
  const currentRequest = prepare.variables?.generation === generation.current;
  function requestPreview() {
    if (blocked.current) return;
    generation.current += 1;
    setResult(null);
    prepare.mutate({ generation: generation.current, body: {
      reference: data.reference, expected_review_sha256: data.review_sha256,
      decisions: buildDecisionPayloads(data.rows, decisions),
    } });
  }
  return <>
    <p>{t("modelMerge.unchecked")}</p>
    <OntologyReviewPanel data={data} t={t} decisions={decisions} disabled={disabled}
      submitting={prepare.isPending && currentRequest} conflicts={preview?.conflicts ?? []}
      onDecisionChange={change} onPrepareMerge={requestPreview} onOpenEntity={(iri, event) => {
        const pin: Schema['OntologyPin'] = { view: 'ontology', result_reference: data.reference, release_sha256: data.snapshot.closure_sha256, term_iri: iri };
        if (event) onOpenOntology?.(pin, event); else onOpenOntology?.(pin);
      }} />
    {prepare.error && currentRequest && <p role="alert">{prepare.error.message}</p>}
    {preview && <section aria-label={t("modelMerge.previewResult")} className="space-y-3">
      <p role="status">{t(preview.status === "ready" ? "modelMerge.draftReady" : "modelMerge.conflicts")}</p>
      <details><summary>{t("modelMerge.decisionPatch")}</summary>
        <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(preview.patch, null, 2)}</pre>
      </details>
      {preview.status === "ready" && <>
        <p>{t("modelMerge.aboxChanges", { triples: preview.abox_dropped_triples, subjects: preview.abox_dropped_subjects.length })}</p>
        {preview.abox_dropped_subjects.length > 0 && <ul>{preview.abox_dropped_subjects.map(iri => <li key={iri}>{iri}</li>)}</ul>}
        {preview.abox_transform_skipped && <p>{t("modelMerge.aboxSkipped")}</p>}
        <p className="break-all">{preview.proposal_sha256}</p>
        <details><summary>{t("modelMerge.authoredProposal")}</summary>
          <pre className="overflow-auto whitespace-pre-wrap">{JSON.stringify(preview.proposal, null, 2)}</pre>
        </details>
        <p>{t("modelMerge.useHint")}</p>
        <AppButton variant="primary" disabled={disabled} onClick={() => {
          if (!blocked.current && result?.generation === generation.current) onUseProposal(structuredClone(preview.proposal));
        }}>{t("modelMerge.useProposal")}</AppButton>
      </>}
    </section>}
  </>;
}
