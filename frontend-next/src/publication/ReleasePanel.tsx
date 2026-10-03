import { useLayoutEffect, useRef, useState } from "react";
import AppButton from "../ui/AppButton";
import { useUiTranslation } from "../i18n/useUiTranslation";
import { releasePort } from "./ports";
import { useRequestScope } from "./useRequestScope";
import type { ApproveRelease, ExtractionRelease, RegisterPilot, ReleasePreparation } from "./types";

export interface ReleasePanelProps {
  ownerId: string;
  branch: string;
  publicationOperationId: string;
  /** Recorded pilot results selected by the owner; this panel never approves them. */
  pilot?: RegisterPilot;
  onCandidateReady?: (candidate: ReleasePreparation) => void;
  onReleased?: (release: ExtractionRelease) => void;
}

export default function ReleasePanel({ ownerId, branch, publicationOperationId, pilot, onCandidateReady, onReleased }: ReleasePanelProps) {
  const { t } = useUiTranslation();
  const identity = JSON.stringify([ownerId, branch, publicationOperationId]);
  const scope = useRequestScope(identity);
  const pilotIdentity = JSON.stringify(pilot);
  const currentPilot = useRef(pilotIdentity); currentPilot.current = pilotIdentity;
  const [candidate, setCandidate] = useState<ReleasePreparation>();
  const [registered, setRegistered] = useState<string>();
  const [released, setReleased] = useState<ExtractionRelease>();
  const [rationale, setRationale] = useState("");
  const [reviewed, setReviewed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const operation = useRef<{ identity: string; id: string; review: string } | undefined>(undefined);
  const approvalIdentity = JSON.stringify([identity, candidate, pilotIdentity, rationale, reviewed]);
  const currentApproval = useRef(approvalIdentity); currentApproval.current = approvalIdentity;
  useLayoutEffect(() => {
    setCandidate(undefined); setRegistered(undefined); setReleased(undefined);
    setRationale(""); setReviewed(false); setBusy(false); setError(undefined); operation.current = undefined;
  }, [identity]);
  const prepare = async () => {
    const ticket = scope.capture();
    setBusy(true); setError(undefined); setRegistered(undefined); setCandidate(undefined); setReleased(undefined); setReviewed(false);
    try {
      const result = await releasePort.prepare({ branch, publication_operation_id: publicationOperationId });
      if (scope.accepts(ticket)) { setCandidate(result); onCandidateReady?.(result); }
    } catch (cause) { if (scope.accepts(ticket)) setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  const pilotMatches = Boolean(candidate && pilot?.results.length && pilot.candidate_sha256 === candidate.candidate_sha256 &&
    pilot.results.every(reference => reference.origin && reference.sha256 === reference.origin.sha256));
  const register = async () => {
    if (!pilot || !pilotMatches) return;
    const ticket = scope.capture(); const captured = structuredClone(pilot);
    setBusy(true); setError(undefined); setRegistered(undefined); setReviewed(false);
    try {
      await releasePort.registerPilot(captured);
      if (scope.accepts(ticket) && currentPilot.current === pilotIdentity) setRegistered(pilotIdentity);
    } catch (cause) { if (scope.accepts(ticket) && currentPilot.current === pilotIdentity) setError(cause instanceof Error ? cause.message : String(cause)); }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  const approve = async () => {
    if (!candidate || !pilot || registered !== pilotIdentity || !reviewed || !rationale.trim() || !pilotMatches) return;
    const ticket = scope.capture();
    if (operation.current?.identity !== approvalIdentity) operation.current = {
      identity: approvalIdentity, id: `release_${crypto.randomUUID().replace(/-/g, "")}`, review: `review_${crypto.randomUUID().replace(/-/g, "")}`,
    };
    const body: ApproveRelease = { branch, publication_operation_id: publicationOperationId,
      operation_id: operation.current.id, candidate_sha256: candidate.candidate_sha256,
      policy_sha256: candidate.policy_sha256, mapping_sha256: candidate.mapping_sha256,
      pilot_thread_id: pilot.thread_id, pilot_id: pilot.pilot_id,
      review: { decision: "approved", reviewer_id: ownerId, rationale: rationale.trim(), review_revision: operation.current.review } };
    setBusy(true); setError(undefined);
    try {
      const result = await releasePort.approve(body);
      if (scope.accepts(ticket) && currentApproval.current === approvalIdentity) { setReleased(result); onReleased?.(result); }
    } catch (cause) { if (scope.accepts(ticket) && currentApproval.current === approvalIdentity) { setError(cause instanceof Error ? cause.message : String(cause)); setReviewed(false); } }
    finally { if (scope.accepts(ticket)) setBusy(false); }
  };
  return <section className="app-card space-y-3 p-4" aria-label={t("publication.releaseTitle")}>
    <h3>{t("publication.releaseTitle")}</h3>
    <p className="app-help-text">{t("publication.releaseNotice")}</p>
    <AppButton disabled={busy || !publicationOperationId} onClick={() => void prepare()}>{t("publication.prepareRelease")}</AppButton>
    {candidate && <>
      <code>{candidate.candidate_sha256}</code>
      <details><summary>{t("publication.frozenPolicy")}</summary><pre>{candidate.policy_content}</pre><pre>{candidate.mapping_content}</pre><pre>{candidate.recipe_content}</pre></details>
      {pilot && <details><summary>{t("publication.pilotReferences")}</summary><pre>{JSON.stringify(pilot.results, null, 2)}</pre></details>}
      <AppButton disabled={busy || !pilotMatches} onClick={() => void register()}>{t("publication.registerPilot")}</AppButton>
      {registered === pilotIdentity && <p role="status">{t("publication.pilotRegistered")}</p>}
      <label className="app-label">{t("publication.reviewRationale")}<textarea className="app-input w-full" value={rationale} disabled={busy || Boolean(released)} onChange={event => { setRationale(event.target.value); setReviewed(false); }} /></label>
      <label><input type="checkbox" checked={reviewed} disabled={busy || registered !== pilotIdentity || Boolean(released)} onChange={event => setReviewed(event.target.checked)} />{t("publication.approveNotice")}</label>
      <AppButton variant="primary" disabled={busy || !reviewed || !rationale.trim() || registered !== pilotIdentity || !pilotMatches || Boolean(released)} onClick={() => void approve()}>{t("publication.approveRelease")}</AppButton>
    </>}
    {released && <p role="status">{t("publication.released")}: <code>{released.result_reference.sha256}</code></p>}
    {error && <p role="alert" className="app-error-text">{error}</p>}
  </section>;
}
