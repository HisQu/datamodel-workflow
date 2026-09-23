import { useCallback, useEffect, useRef, useState } from "react";
import { createThreadApi } from "./api";
import { Thread } from "./types";

function newestFirst(left: Thread, right: Thread): number {
  const timeDifference = new Date(right.updated_at).getTime() - new Date(left.updated_at).getTime();
  return timeDifference || right._id.localeCompare(left._id);
}

function mergeThreads(previous: Thread[], incoming: Thread[]): Thread[] {
  const byId = new Map(previous.map(thread => [thread._id, thread]));
  incoming.forEach(thread => byId.set(thread._id, thread));
  return Array.from(byId.values()).sort(newestFirst);
}

export function useThreadList(threadApi: ReturnType<typeof createThreadApi>, documentId?: string, branch?: string) {
  const scopeKey = JSON.stringify([documentId ?? "", branch ?? ""]);
  const [threads, setThreads] = useState<Thread[]>([]);
  const [loadedScope, setLoadedScope] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [nextAfter, setNextAfter] = useState("");
  const request = useRef(0);
  const currentScope = useRef({ documentId, branch });
  currentScope.current = { documentId, branch };

  const reload = useCallback(async () => {
    const token = ++request.current;
    setLoading(true);
    setError(null);
    try {
      const rows = await threadApi.list({ documentId, branch, limit: 50 });
      if (request.current === token) {
        setThreads(mergeThreads([], rows));
        setLoadedScope(scopeKey);
        setHasMore(rows.length === 50);
        setNextAfter(rows.length ? rows[rows.length - 1]._id : "");
      }
    } catch (cause) {
      if (request.current === token) {
        setThreads([]);
        setLoadedScope(scopeKey);
        setHasMore(false);
        setNextAfter("");
        setError(cause instanceof Error ? cause.message : "Could not load threads.");
      }
    } finally {
      if (request.current === token) setLoading(false);
    }
  }, [documentId, branch, scopeKey, threadApi]);

  const loadMore = useCallback(async () => {
    if (loadedScope !== scopeKey || loadingMore || !hasMore || !nextAfter) return;
    const token = ++request.current;
    setLoadingMore(true);
    try {
      const rows = await threadApi.list({ documentId, branch, after: nextAfter, limit: 50 });
      if (request.current === token) {
        setThreads(previous => mergeThreads(previous, rows));
        setHasMore(rows.length === 50);
        setNextAfter(rows.length ? rows[rows.length - 1]._id : "");
      }
    } catch (cause) {
      if (request.current === token) setError(cause instanceof Error ? cause.message : "Could not load threads.");
    } finally {
      if (request.current === token) setLoadingMore(false);
    }
  }, [documentId, branch, hasMore, loadedScope, loadingMore, nextAfter, scopeKey, threadApi]);

  useEffect(() => {
    setLoadingMore(false);
    void reload();
    return () => { request.current += 1; };
  }, [reload]);
  const upsert = useCallback((thread: Thread) => setThreads(previous => {
    const without = previous.filter(item => item._id !== thread._id);
    const { branch: currentBranch, documentId: currentDocumentId } = currentScope.current;
    if ((currentBranch && thread.branch !== currentBranch) ||
      (currentDocumentId && !thread.documents.some(document => document.document_id === currentDocumentId))) return without;
    return mergeThreads(without, [thread]);
  }), []);
  return { threads: loadedScope === scopeKey ? threads : [], loading: loading || loadedScope !== scopeKey,
    loadingMore: loadedScope === scopeKey && loadingMore, error: loadedScope === scopeKey ? error : null,
    hasMore: loadedScope === scopeKey && hasMore, reload, loadMore, upsert };
}
