import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import useBackendClient, { requireData } from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import { artifactRefKey, sameArtifactRef } from "../types/artifactRef";
import { reviewedPilotResults } from "./evidence";
import type { ArtifactRef, CandidateView, RegisterPilot } from "./types";

interface Props {
  ownerId: string; projectId: string; branch: string; candidate: CandidateView;
  onChange: (pilot: RegisterPilot | undefined) => void;
  onOpenResult: (reference: ArtifactRef) => void; onOpenThread: (id: string) => void;
}

export default function PilotSelection(props: Props) {
  const { ownerId, branch, onChange } = props;
  const api = useBackendClient();
  const [search, setSearch] = useState("");
  const [threadId, setThreadId] = useState("");
  const threads = useInfiniteQuery({
    queryKey: ["publication", ownerId, props.projectId, branch, "pilot-threads", search], initialPageParam: undefined as string | undefined,
    queryFn: async ({ signal, pageParam }) => {
      const response = await api.GET("/api/threads", { params: { query: { branch, result_type: "extraction", search: search.trim() || undefined, cursor: pageParam } }, signal });
      return { items: requireData(response), cursor: response.response.headers.get("X-Next-Cursor") ?? undefined };
    }, getNextPageParam: page => page.cursor,
  });
  const rows = Array.from(new Map((threads.data?.pages.flatMap(page => page.items) ?? [])
    .filter(row => row.owner_id === ownerId && row.project_id === props.projectId && row.branch === branch).map(row => [row._id, row])).values());
  return <section aria-label="Recorded pilot selection" className="space-y-3">
    <h4 className="app-section-title">Recorded pilot evidence</h4>
    <p className="app-help-text">Choose checked extraction results with your recorded acceptance decision.</p>
    <label className="app-label">Search pilot threads<input className="app-input" value={search} onChange={event => setSearch(event.target.value)} /></label>
    <label className="app-label">Pilot thread<select className="app-input app-select" value={threadId} onChange={event => {
      onChange(undefined); setThreadId(event.target.value);
    }}><option value="">Select an owned extraction thread</option>
      {threadId && !rows.some(row => row._id === threadId) && <option value={threadId}>{threadId}</option>}
      {rows.map(row => <option key={row._id} value={row._id}>{row.name ?? row.intent_preview ?? row._id}: {row.status}</option>)}
    </select></label>
    {threads.hasNextPage && <AppButton disabled={threads.isFetchingNextPage} onClick={() => void threads.fetchNextPage()}>More pilot threads</AppButton>}
    {threads.error && <p role="alert" className="app-error-text">{threads.error.message}</p>}
    {threadId && <SelectedPilot key={threadId} {...props} threadId={threadId} />}
  </section>;
}

function SelectedPilot({ ownerId, projectId, branch, candidate, threadId, onChange, onOpenResult, onOpenThread }: Props & { threadId: string }) {
  const api = useBackendClient();
  const [selected, setSelected] = useState<ArtifactRef[]>([]);
  const operation = useRef<{ identity: string; id: string } | undefined>(undefined);
  const recording = useQuery({ queryKey: ["publication", ownerId, projectId, branch, "pilot-recording", threadId, artifactRefKey(candidate.result_reference)],
    queryFn: async ({ signal }) => {
      const params = { path: { thread_id: threadId } };
      const thread = requireData(await api.GET("/api/runs/{thread_id}", { params, signal }));
      if (thread.thread_id !== threadId || thread.owner_id !== ownerId || thread.project_id !== projectId || thread.branch !== branch || !thread.prepared)
        throw new Error("Select an owned recorded pilot on this branch.");
      const value = requireData(await api.GET("/api/runs/{thread_id}/recording", {
        params: { ...params, query: { run_id: thread.prepared.run_id } }, signal,
      }));
      if (value.prepared.run_id !== thread.prepared.run_id || value.prepared.scope.owner_id !== ownerId || value.prepared.scope.project_id !== projectId)
        throw new Error("The pilot recording changed. Select the thread again.");
      return value;
    },
  });
  const options = useMemo(() => recording.data ? reviewedPilotResults(recording.data, ownerId)
    .filter(result => result.reference.origin?.thread_id === threadId) : [], [recording.data, ownerId, threadId]);
  useLayoutEffect(() => {
    if (selected.length && (recording.isFetching || recording.error || selected.some(reference => !options.some(result => sameArtifactRef(reference, result.reference))))) {
      setSelected([]); onChange(undefined);
    }
  }, [selected, recording.isFetching, recording.error, options, onChange]);
  function update(references: ArtifactRef[]) {
    setSelected(references);
    const identity = JSON.stringify(references);
    if (operation.current?.identity !== identity) operation.current = { identity, id: `pilot_${crypto.randomUUID().replace(/-/g, "")}` };
    onChange(references.length ? { candidate_sha256: candidate.candidate_sha256, pilot_id: operation.current.id, thread_id: threadId, results: references } : undefined);
  }
  return <>
    <AppButton size="sm" onClick={() => onOpenThread(threadId)}>Open pilot thread</AppButton>
    {recording.isFetching && <p role="status">Loading pilot recording...</p>}
    {recording.error && <p role="alert" className="app-error-text">{recording.error.message}</p>}
    {!recording.isFetching && recording.data && !options.length && <p className="app-help-text">No checked extraction with your recorded acceptance is available in this run.</p>}
    {!recording.isFetching && !recording.error && options.map(result => <div key={artifactRefKey(result.reference)}>
      <label><input type="checkbox" checked={selected.some(reference => sameArtifactRef(reference, result.reference))}
        onChange={event => update(event.target.checked ? [...selected, result.reference] : selected.filter(reference => !sameArtifactRef(reference, result.reference)))} />
        {result.reference.producer_id}: {result.reference.sha256}</label>
      <AppButton size="xs" onClick={() => onOpenResult(result.reference)}>Open pilot result</AppButton>
    </div>)}
    {selected.map(reference => <AppButton size="xs" key={artifactRefKey(reference)} onClick={() => update(selected.filter(value => !sameArtifactRef(value, reference)))}>Remove {reference.producer_id}</AppButton>)}
  </>;
}
