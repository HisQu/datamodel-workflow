import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import useBackendClient, { requireData } from "../api/useBackendClient";
import ThreadPublicationPanel from "../components/threads/ThreadPublicationPanel";
import AppButton from "../components/ui/AppButton";
import { artifactRefKey } from "../types/artifactRef";
import { acceptedModels, shapeReviewText } from "./evidence";
import ReleasePanel from "./ReleasePanel";
import PilotSelection from "./PilotSelection";
import useRequestScope from "../hooks/useRequestScope";
import type { ArtifactRef, CandidateView, ExtractionReleaseView, RecipeThread, RecordedRunView, RegisterPilot, Schema } from "./types";

export interface ThreadPublicationWorkflowProps {
  run: RecipeThread;
  recording: RecordedRunView;
  ownerId: string;
  branch: string;
  onCandidateReady: (candidate: CandidateView) => void;
  onReleased: (release: ExtractionReleaseView) => void;
  onOpenResult: (reference: ArtifactRef) => void;
  onOpenThread: (id: string) => void;
  onSaved: () => void | Promise<void>;
}
export type { CandidateView } from "./types";

/** Original publication UI over exact generic journal commands. */
export default function ThreadPublicationWorkflow(props: ThreadPublicationWorkflowProps) {
  const { userId, isAuthenticated } = useAuth();
  const { run, recording, ownerId, branch } = props;
  if (!isAuthenticated || userId !== ownerId || run.owner_id !== ownerId || run.branch !== branch
    || recording.prepared.scope.owner_id !== ownerId || recording.prepared.scope.project_id !== run.project_id
    || run.prepared?.run_id !== recording.prepared.run_id) return null;
  return <OwnedWorkflow key={JSON.stringify([ownerId, run.project_id, branch, run.thread_id, recording.prepared.run_id])} {...props} />;
}

function OwnedWorkflow(props: ThreadPublicationWorkflowProps) {
  const models = acceptedModels(props.recording, props.ownerId).filter(model => model.reference.origin?.thread_id === props.run.thread_id);
  const [selection, setSelection] = useState("");
  const model = models.find(value => artifactRefKey(value.reference) === selection);
  if (!models.length) return null;
  return <section aria-label="Publication and release" className="space-y-3">
    <label className="app-label">Accepted model for publication<select className="app-input app-select" value={model ? selection : ""}
      onChange={event => setSelection(event.target.value)}><option value="">Select a recorded accepted model</option>
      {models.map(value => <option key={artifactRefKey(value.reference)} value={artifactRefKey(value.reference)}>{value.reference.producer_id}: {value.reference.origin?.draft_revision ?? value.reference.sha256}</option>)}
    </select></label>
    {model && <SelectedPublication key={artifactRefKey(model.reference)} {...props} modelReference={model.reference} shapeText={shapeReviewText(model)} />}
  </section>;
}

function SelectedPublication({ run, ownerId, branch, modelReference, shapeText, onCandidateReady, onReleased, onOpenResult, onOpenThread, onSaved }: ThreadPublicationWorkflowProps & {
  modelReference: ArtifactRef; shapeText: string;
}) {
  const api = useBackendClient();
  const scope = useRequestScope(JSON.stringify([ownerId, run.project_id, branch, run.thread_id, modelReference]));
  const params = { path: { thread_id: run.thread_id } };
  const [publication, setPublication] = useState<{ receipt: Schema["PublicationReceipt"]; command: Schema["PublishPublication"] }>();
  const [candidate, setCandidate] = useState<CandidateView>();
  const [candidateEpoch, setCandidateEpoch] = useState(0);
  const [pilot, setPilot] = useState<RegisterPilot>();
  const [refreshError, setRefreshError] = useState<string>();
  async function saved() {
    const ticket = scope.capture();
    try { await onSaved(); if (scope.accepts(ticket)) setRefreshError(undefined); }
    catch (cause) { if (scope.accepts(ticket)) setRefreshError(cause instanceof Error ? cause.message : "Refresh failed. Reload the thread."); }
  }
  return <>
    <AppButton size="xs" onClick={() => onOpenResult(modelReference)}>Open accepted model</AppButton>
    <ThreadPublicationPanel thread={run} modelReference={modelReference} shapeReviewText={shapeText}
      onReadiness={async () => requireData(await api.GET("/api/threads/{thread_id}/publication/readiness", { params }))}
      onPrepare={async body => requireData(await api.POST("/api/threads/{thread_id}/publication/prepare", { params, body }))}
      onPublish={async body => requireData(await api.POST("/api/threads/{thread_id}/publish", { params, body }))}
      onPublished={(receipt, command) => {
        if (!receipt.candidate_sha256) throw new Error("The publication returned no candidate identity.");
        setPublication({ receipt: { ...receipt, candidate_sha256: receipt.candidate_sha256 }, command });
        setCandidate(undefined); setPilot(undefined); void saved();
      }} />
    {publication && <>
      <details><summary>Recorded publication operation and receipt</summary><pre>{JSON.stringify(publication, null, 2)}</pre></details>
      <ReleasePanel key={publication.command.operation_id} ownerId={ownerId} branch={branch} publicationOperationId={publication.command.operation_id} pilot={pilot}
        onCandidateReady={value => { setCandidate(value); setCandidateEpoch(epoch => epoch + 1); setPilot(undefined); onCandidateReady(value); }}
        onReleased={value => { onReleased(value); void saved(); }} />
      {candidate && <>
        <AppButton size="xs" onClick={() => onOpenResult(candidate.result_reference)}>Open frozen candidate</AppButton>
        <PilotSelection key={JSON.stringify([artifactRefKey(candidate.result_reference), candidateEpoch])} ownerId={ownerId} projectId={run.project_id} branch={branch}
          candidate={candidate} onChange={setPilot} onOpenResult={onOpenResult} onOpenThread={onOpenThread} />
      </>}
    </>}
    {refreshError && <p role="alert" className="app-error-text">{refreshError}</p>}
  </>;
}
