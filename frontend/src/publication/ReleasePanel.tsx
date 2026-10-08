import { useLayoutEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import useBackendClient, { requireData } from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import { sameArtifactRef } from "../types/artifactRef";
import useRequestScope from "../hooks/useRequestScope";
import type { CandidateView, ExtractionReleaseView, RegisterPilot, Schema } from "./types";

export interface ReleasePanelProps {
  ownerId: string;
  branch: string;
  publicationOperationId: string;
  pilot?: RegisterPilot;
  onCandidateReady: (candidate: CandidateView) => void;
  onReleased: (release: ExtractionReleaseView) => void;
}

/** Prepare, register recorded evidence, then explicitly approve the frozen release. */
export default function ReleasePanel(props: ReleasePanelProps) {
  return <OwnedRelease key={JSON.stringify([props.ownerId, props.branch, props.publicationOperationId])} {...props} />;
}

function OwnedRelease({ ownerId, branch, publicationOperationId, pilot, onCandidateReady, onReleased }: ReleasePanelProps) {
  const api = useBackendClient();
  const { t } = useTranslation();
  const label = (key: string, fallback: string) => t(`publication.${key}`, { defaultValue: fallback });
  const scope = useRequestScope(JSON.stringify([ownerId, branch, publicationOperationId]));
  const pilotScope = useRequestScope(JSON.stringify(pilot ?? null));
  const [candidate, setCandidate] = useState<CandidateView>();
  const [registered, setRegistered] = useState<string>();
  const [released, setReleased] = useState<ExtractionReleaseView>();
  const [rationale, setRationale] = useState("");
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const operation = useRef<{ identity: string; id: string; review: string } | undefined>(undefined);
  const approvalIdentity = JSON.stringify([candidate, pilot, rationale, reviewed]);
  const approvalScope = useRequestScope(approvalIdentity);
  const pilotIdentity = JSON.stringify(pilot ?? null);
  const pilotRegistered = !!registered && registered === pilotIdentity;
  useLayoutEffect(() => { setRegistered(undefined); setReviewed(false); }, [pilotIdentity]);
  const pilotMatches = !!candidate && !!pilot?.results.length && pilot.candidate_sha256 === candidate.candidate_sha256
    && pilot.results.every(reference => reference.kind === "extraction" && reference.origin
      && reference.origin.thread_id === pilot.thread_id && reference.sha256 === reference.origin.sha256);
  const prepare = async () => {
    const ticket = scope.capture();
    setBusy(true); setError(undefined); setRegistered(undefined); setCandidate(undefined); setReleased(undefined); setReviewed(false);
    try {
      const result = requireData(await api.POST("/api/threads/extraction-releases/prepare", {
        body: { branch, publication_operation_id: publicationOperationId },
      }));
      if (!scope.accepts(ticket)) return;
      if (result.result_reference.kind !== "candidate" || result.publication.operation_id !== publicationOperationId)
        throw new Error("The candidate differs from this publication operation.");
      setCandidate(result); onCandidateReady(result);
    } catch (cause) { if (scope.accepts(ticket)) setError(cause instanceof Error ? cause.message : "Candidate preparation failed."); }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  const register = async () => {
    if (!pilot || !pilotMatches) return;
    const ticket = scope.capture(); const selected = pilotScope.capture(); const captured = structuredClone(pilot);
    setBusy(true); setError(undefined); setRegistered(undefined); setReviewed(false);
    try {
      const result = requireData(await api.POST("/api/threads/extraction-releases/pilots", { body: captured }));
      if (!scope.accepts(ticket) || !pilotScope.accepts(selected)) return;
      if (result.thread_id !== captured.thread_id || result.pilot_id !== captured.pilot_id || result.candidate_sha256 !== captured.candidate_sha256
        || result.results.length !== captured.results.length || result.results.some((value, index) => !sameArtifactRef(value, captured.results[index])))
        throw new Error("The registered pilot differs from the selected evidence.");
      setRegistered(pilotIdentity);
    } catch (cause) { if (scope.accepts(ticket) && pilotScope.accepts(selected)) setError(cause instanceof Error ? cause.message : "Pilot registration failed."); }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  const approve = async () => {
    if (!candidate || !pilot || !pilotRegistered || !reviewed || !rationale.trim() || !pilotMatches || released) return;
    const ticket = scope.capture(); const selected = approvalScope.capture();
    if (operation.current?.identity !== approvalIdentity) operation.current = {
      identity: approvalIdentity, id: `release_${crypto.randomUUID().replace(/-/g, "")}`, review: `review_${crypto.randomUUID().replace(/-/g, "")}`,
    };
    const body: Schema["ApproveRelease"] = { branch, publication_operation_id: publicationOperationId,
      operation_id: operation.current.id, candidate_sha256: candidate.candidate_sha256,
      policy_sha256: candidate.policy_sha256, mapping_sha256: candidate.mapping_sha256,
      pilot_thread_id: pilot.thread_id, pilot_id: pilot.pilot_id,
      review: { decision: "approved", reviewer_id: ownerId, rationale: rationale.trim(), review_revision: operation.current.review } };
    setBusy(true); setError(undefined);
    try {
      const result = requireData(await api.POST("/api/threads/extraction-releases/approve", { body }));
      if (!scope.accepts(ticket) || !approvalScope.accepts(selected)) return;
      if (result.result_reference.kind !== "release" || result.release.candidate_sha256 !== body.candidate_sha256
        || result.release.policy_sha256 !== body.policy_sha256 || result.release.mapping_sha256 !== body.mapping_sha256)
        throw new Error("The release differs from the reviewed candidate and policy.");
      setReleased(result); onReleased(result);
    } catch (cause) { if (scope.accepts(ticket) && approvalScope.accepts(selected)) {
      setError(cause instanceof Error ? cause.message : "Release approval failed."); setReviewed(false);
    } }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  return <section className="app-card space-y-3 p-4" aria-label={label("releaseTitle", "Extraction release")}>
    <h3 className="app-section-title">{label("releaseTitle", "Extraction release")}</h3>
    <AppButton disabled={busy || !publicationOperationId || !!released} onClick={() => void prepare()}>{label("prepareRelease", "Prepare release candidate")}</AppButton>
    {candidate && <>
      <code>{candidate.candidate_sha256}</code>
      <details><summary>{label("frozenPolicy", "Frozen policy, mapping and recipe")}</summary>
        <pre>{candidate.policy_content}</pre><pre>{candidate.mapping_content}</pre><pre>{candidate.recipe_content}</pre></details>
      {pilot && <details><summary>{label("pilotReferences", "Selected pilot evidence")}</summary><pre>{JSON.stringify(pilot.results, null, 2)}</pre></details>}
      <AppButton disabled={busy || !pilotMatches || !!released} onClick={() => void register()}>{label("registerPilot", "Register reviewed pilot")}</AppButton>
      {pilotRegistered && <p role="status">{label("pilotRegistered", "Pilot registered")}</p>}
      <label className="app-label">{label("reviewRationale", "Release review rationale")}<textarea className="app-input w-full" value={rationale}
        disabled={busy || !!released} onChange={event => { setRationale(event.target.value); setReviewed(false); }} /></label>
      <label><input type="checkbox" checked={reviewed && pilotRegistered} disabled={busy || !pilotRegistered || !!released}
        onChange={event => setReviewed(event.target.checked)} />{label("approveNotice", "I reviewed this frozen candidate and registered pilot evidence")}</label>
      <AppButton variant="primary" disabled={busy || !reviewed || !rationale.trim() || !pilotRegistered || !pilotMatches || !!released}
        onClick={() => void approve()}>{label("approveRelease", "Approve extraction release")}</AppButton>
    </>}
    {released && <p role="status">{label("released", "Released")}: <code>{released.result_reference.sha256}</code></p>}
    {error && <p role="alert" className="app-error-text">{error}</p>}
  </section>;
}
