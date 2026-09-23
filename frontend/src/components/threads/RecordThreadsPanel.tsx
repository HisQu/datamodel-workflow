import React, { useEffect, useMemo } from "react";
import { useAuth } from "../../auth/AuthContext";
import { createApiClient } from "../../api/client";
import { createThreadApi } from "../../threads/api";
import { useThreadList } from "../../threads/useThreadList";
import { useOntologyBranch } from "../../ontologyBranch/OntologyBranchContext";
import ThreadList from "./ThreadList";

interface Props {
  documentId: string | null;
  onOpenThread: (threadId: string) => void;
  onNewThread: () => void;
}

export default function RecordThreadsPanel({ documentId, onOpenThread, onNewThread }: Props) {
  const { fetchJSON } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = useMemo(() => createApiClient(fetchJSON), [fetchJSON]);
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const list = useThreadList(threadApi, documentId || undefined, activeBranch);
  const hasActive = list.threads.some(thread => thread.status === "queued" || thread.status === "running");
  const reload = list.reload;
  useEffect(() => {
    if (!hasActive) return;
    const timer = window.setInterval(() => { if (!document.hidden) void reload(); }, 6000);
    return () => window.clearInterval(timer);
  }, [hasActive, reload]);
  return <ThreadList threads={list.threads} documentId={documentId || undefined}
    loading={list.loading} loadingMore={list.loadingMore} hasMore={list.hasMore} error={list.error}
    query={list.queryInput} onQueryChange={list.setQueryInput}
    onSelect={onOpenThread} onNew={onNewThread} onRetry={() => void list.reload()}
    onLoadMore={() => void list.loadMore()} />;
}
