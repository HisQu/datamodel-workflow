import React, { useLayoutEffect, useRef, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import useBackendClient from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import OntologyMergeEntityCard from "../components/ontology/review/OntologyMergeEntityCard";
import { areAllDecisionsComplete, buildDecisionPayloads, buildInitialDecisionMap } from "../components/ontology/review/ontologyMergeDecisionState";
import type { OntologyMergeDecisionState } from "../types/ontologyMergeReview";
import { requireData, sameReference } from "./contracts";
import type { Reference, Schema } from "./contracts";

export default function ModelMergeEditor({ ownerId, reference, disabled, onUseProposal }: {
  ownerId: string; reference: Reference; disabled: boolean; onUseProposal: (proposal: Schema["ModelProposal"]) => void;
}) {
  const client = useBackendClient();
  const review = useQuery({ queryKey: ["discussions", ownerId, "model-review", reference],
    queryFn: async ({ signal }) => {
      const value = requireData(await client.POST("/api/results/model-review", { body: { reference }, signal }));
      if (!sameReference(value.reference, reference) || value.comparison != null) throw new Error("The review does not match this result.");
      return value;
    },
  });
  if (review.isPending) return <p role="status">Loading merge review…</p>;
  if (review.error) return <p role="alert">{review.error.message}</p>;
  const data = review.data;
  if (!data || data.status === "unavailable") return <p className="app-text-muted">Merge review unavailable. Edit the result below.</p>;
  return <MergeDecisions key={data.review_sha256} data={data} disabled={disabled} onUseProposal={onUseProposal} />;
}

function MergeDecisions({ data, disabled, onUseProposal }: {
  data: Schema["ModelReviewReady"]; disabled: boolean; onUseProposal: (proposal: Schema["ModelProposal"]) => void;
}) {
  const client = useBackendClient();
  const { t } = useTranslation();
  const [decisions, setDecisions] = useState<Record<string, OntologyMergeDecisionState>>(() => buildInitialDecisionMap(data.rows, data.target_documents));
  const [result, setResult] = useState<{ data: Schema["ModelMergePreviewResponse"]; generation: number }>();
  const generation = useRef(0);
  const blocked = useRef(disabled);
  useLayoutEffect(() => {
    blocked.current = disabled; generation.current += 1; setResult(undefined);
    return () => { blocked.current = true; generation.current += 1; };
  }, [disabled]);
  const prepare = useMutation({
    mutationFn: async (command: { body: Schema["ModelMergePreviewRequest"]; generation: number }) => {
      if (blocked.current || command.generation !== generation.current) throw new Error("The merge selection changed. Preview it again.");
      const preview = requireData(await client.POST("/api/results/model-review/preview", { body: command.body }));
      if (!sameReference(preview.reference, command.body.reference) || preview.review_sha256 !== command.body.expected_review_sha256) {
        throw new Error("The merge preview does not match this review.");
      }
      return preview;
    },
    onSuccess: (preview, command) => {
      if (!blocked.current && command.generation === generation.current) setResult({ data: preview, generation: command.generation });
    },
  });
  const preview = !disabled && result?.generation === generation.current ? result.data : undefined;
  function requestPreview() {
    if (blocked.current) return;
    generation.current += 1; setResult(undefined);
    prepare.mutate({ generation: generation.current, body: { reference: data.reference,
      expected_review_sha256: data.review_sha256, decisions: buildDecisionPayloads(data.rows, decisions) } });
  }
  return <section aria-label="Model merge review">
    <h4 className="app-section-title">Merge decisions</h4>
    {data.rows.map(row => <OntologyMergeEntityCard key={row.source.iri} row={row} decision={decisions[row.source.iri]}
      targetDocuments={data.target_documents} disabled={disabled} t={t} onDecisionChange={decision => {
        if (blocked.current) return;
        generation.current += 1; setResult(undefined); setDecisions(current => ({ ...current, [row.source.iri]: decision }));
      }} />)}
    <AppButton size="sm" disabled={disabled || !areAllDecisionsComplete(data.rows, decisions) || prepare.isPending} onClick={requestPreview}>Preview merge</AppButton>
    {prepare.error && prepare.variables?.generation === generation.current && <p role="alert">{prepare.error.message}</p>}
    {preview && <>
      {preview.conflicts.map(conflict => <p role="alert" key={conflict.conflict_id}>{conflict.message}</p>)}
      {preview.status === "ready" && <><details><summary>Authored proposal</summary><pre>{JSON.stringify(preview.proposal, null, 2)}</pre></details>
        <AppButton size="sm" disabled={disabled} onClick={() => {
          if (!blocked.current && result?.generation === generation.current) onUseProposal(structuredClone(preview.proposal));
        }}>Use proposal</AppButton></>}
    </>}
  </section>;
}
