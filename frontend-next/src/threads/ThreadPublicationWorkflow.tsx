import type { InternalLinkEvent } from "../ui/internalLink";
import { useRef, useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import { ThreadPublicationSurface, ReleasePanel } from "../publication";
import type { ExtractionRelease, PublicationReceipt, PublishPublication, RegisterPilot, ReleasePreparation } from "../publication";
import AppButton from "../ui/AppButton";
import ReferenceChip from "./ReferenceChip";
import type { ArtifactRef, RecordedRun, Reference, Thread } from "./threadTypes";
import { acceptedModels, reviewedPilotResults, shapeReviewText } from "./threadPublicationEvidence";
import { sameResultReference } from "./exactResult";

export interface ThreadPublicationWorkflowProps {
  thread: Thread; recording: RecordedRun; accountId: string;
  onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  onCandidateReady?: (candidate: ReleasePreparation) => void;
  onReleased?: (release: ExtractionRelease) => void;
}

export default function ThreadPublicationWorkflow(props: ThreadPublicationWorkflowProps) {
  const models = acceptedModels(props.recording, props.accountId).filter(model => model.reference.origin?.thread_id === props.thread.thread_id);
  const [selection, setSelection] = useState("");
  const model = models.find(model => JSON.stringify(model.reference) === selection);
  if (props.thread.owner_id !== props.accountId || props.recording.prepared.scope.owner_id !== props.accountId
    || props.thread.prepared?.run_id !== props.recording.prepared.run_id || !models.length) return null;
  return <section aria-label="Publication and release" className="space-y-3">
    <label>Accepted model for publication<select className="app-input" value={model ? selection : ""} onChange={event => setSelection(event.target.value)}>
      <option value="">Select a recorded accepted model</option>
      {models.map(model => <option key={JSON.stringify(model.reference)} value={JSON.stringify(model.reference)}>{model.reference.producer_id} · {model.reference.origin?.draft_revision ?? model.reference.sha256}</option>)}
    </select></label>
    {model && <SelectedPublication key={JSON.stringify([props.accountId, props.thread.thread_id, model.reference])} {...props} modelReference={model.reference} shapeText={shapeReviewText(model)} />}
  </section>;
}

function SelectedPublication({ thread, accountId, modelReference, shapeText, onOpenReference, onCandidateReady, onReleased }: ThreadPublicationWorkflowProps & { modelReference: ArtifactRef; shapeText: string }) {
  const [publication, setPublication] = useState<{ receipt: PublicationReceipt; command: PublishPublication }>();
  const [candidate, setCandidate] = useState<ReleasePreparation>();
  const [candidateEpoch, setCandidateEpoch] = useState(0);
  const [pilot, setPilot] = useState<RegisterPilot>();
  return <>
    <ReferenceChip reference={modelReference} onOpen={onOpenReference} />
    <ThreadPublicationSurface thread={thread} modelReference={modelReference} shapeReviewText={shapeText} onPublished={(receipt, command) => {
      setPublication({ receipt, command }); setCandidate(undefined); setPilot(undefined);
    }} />
    {publication && <>
      <details><summary>Recorded publication operation and receipt</summary><pre>{JSON.stringify(publication, null, 2)}</pre></details>
      <ReleasePanel key={publication.command.operation_id} ownerId={accountId} branch={thread.branch} publicationOperationId={publication.command.operation_id} pilot={pilot}
        onCandidateReady={value => { setCandidate(value); setCandidateEpoch(epoch => epoch + 1); setPilot(undefined); onCandidateReady?.(value); }}
        onReleased={value => { onReleased?.(value); }} />
      {candidate && <><ReferenceChip reference={candidate.result_reference} onOpen={onOpenReference} />
        <PilotSelection key={JSON.stringify([accountId, candidate.result_reference, candidateEpoch])} accountId={accountId} branch={thread.branch} candidate={candidate} onChange={setPilot} onOpenReference={onOpenReference} /></>}
    </>}
  </>;
}

function PilotSelection({ accountId, branch, candidate, onChange, onOpenReference }: {
  accountId: string; branch: string; candidate: ReleasePreparation;
  onChange: (pilot: RegisterPilot | undefined) => void; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
}) {
  const [search, setSearch] = useState("");
  const [threadId, setThreadId] = useState("");
  const [selected, setSelected] = useState<ArtifactRef[]>([]);
  const operation = useRef<{ identity: string; id: string } | undefined>(undefined);
  const threads = useInfiniteQuery({
    queryKey: ["pilot-threads", accountId, branch, search], initialPageParam: undefined as string | undefined,
    queryFn: async ({ signal, pageParam }) => {
      const response = await api.GET("/api/threads", { params: { query: { branch, result_type: "extraction", search: search || undefined, cursor: pageParam } }, signal });
      return { items: requireData(response), cursor: response.response.headers.get("X-Next-Cursor") ?? undefined };
    }, getNextPageParam: page => page.cursor,
  });
  const rows = threads.data?.pages.flatMap(page => page.items).filter(row => row.owner_id === accountId) ?? [];
  const recording = useQuery({ queryKey: ["pilot-recording", accountId, branch, threadId, candidate.result_reference], enabled: Boolean(threadId),
    queryFn: async ({ signal }) => {
      const params = { path: { thread_id: threadId } };
      const thread = requireData(await api.GET("/api/runs/{thread_id}", { params, signal }));
      if (thread.thread_id !== threadId || thread.owner_id !== accountId || thread.branch !== branch || !thread.prepared) throw new Error("The selected pilot thread is not an owned recorded run on this branch.");
      const value = requireData(await api.GET("/api/runs/{thread_id}/recording", { params, signal }));
      if (value.prepared.run_id !== thread.prepared.run_id || value.prepared.scope.owner_id !== accountId) throw new Error("The pilot recording changed. Select the thread again.");
      return value;
    } });
  function update(references: ArtifactRef[]) {
    setSelected(references);
    const identity = JSON.stringify(references);
    if (operation.current?.identity !== identity) operation.current = { identity, id: `pilot_${crypto.randomUUID().replace(/-/g, "")}` };
    onChange(references.length ? { candidate_sha256: candidate.candidate_sha256, pilot_id: operation.current.id,
      thread_id: references[0].origin!.thread_id, results: references } : undefined);
  }
  const options = recording.data ? reviewedPilotResults(recording.data, accountId).filter(result => result.reference.origin?.thread_id === threadId) : [];
  return <section aria-label="Recorded pilot selection" className="space-y-3">
    <h4>Select recorded pilot evidence</h4><p>Choose checked extraction results with an owning reviewer’s recorded decision. Registration and release approval verify the frozen candidate and execution policy.</p>
    <label>Search pilot threads<input className="app-input" value={search} onChange={event => setSearch(event.target.value)} /></label>
    <label>Pilot thread<select className="app-input" value={threadId} onChange={event => setThreadId(event.target.value)}>
      <option value="">Select an owned extraction thread</option>{rows.map(row => <option key={row._id} value={row._id}>{row.name ?? row.intent_preview ?? row._id} · {row.status}</option>)}
    </select></label>
    {threads.hasNextPage && <AppButton disabled={threads.isFetchingNextPage} onClick={() => void threads.fetchNextPage()}>More pilot threads</AppButton>}
    {recording.isFetching && <p>Loading pilot recording…</p>}
    {recording.data && !options.length && <p>No checked extraction with an owning reviewer’s recorded acceptance decision is available in this run.</p>}
    {options.map(result => <label key={JSON.stringify(result.reference)} className="block"><input type="checkbox" checked={selected.some(reference => sameResultReference(reference, result.reference))}
      onChange={event => update(event.target.checked ? [...selected, result.reference] : selected.filter(reference => !sameResultReference(reference, result.reference)))} />{result.reference.producer_id} · {result.reference.sha256}</label>)}
    {selected.map(reference => <div key={JSON.stringify(reference)}><ReferenceChip reference={reference} onOpen={onOpenReference} /><AppButton onClick={() => update(selected.filter(value => !sameResultReference(value, reference)))}>Remove pilot result</AppButton></div>)}
    {[threads.error, recording.error].filter(Boolean).map((error, index) => <p role="alert" key={index}>{error?.message}</p>)}
  </section>;
}
