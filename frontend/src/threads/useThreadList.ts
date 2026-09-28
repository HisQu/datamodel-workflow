import { useCallback, useEffect, useRef, useState } from "react";
import { createThreadApi } from "./api";
import { Thread, ThreadTask } from "./types";

function newestFirst(left: Thread, right: Thread): number {
  const timeDifference = new Date(right.updated_at).getTime() - new Date(left.updated_at).getTime();
  return timeDifference || right._id.localeCompare(left._id);
}

function mergeThreads(previous: Thread[], incoming: Thread[]): Thread[] {
  const byId = new Map(previous.map(thread => [thread._id, thread]));
  incoming.forEach(thread => {
    const old = byId.get(thread._id);
    byId.set(thread._id, { ...old, ...thread,
      message_preview: thread.message_preview ?? old?.message_preview,
      intent_preview: thread.intent_preview ?? old?.intent_preview });
  });
  return Array.from(byId.values()).sort(newestFirst);
}

export function useThreadList(threadApi: ReturnType<typeof createThreadApi>, documentId?: string, branch?: string,
  task?: ThreadTask) {
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const scopeKey = JSON.stringify([documentId ?? "", branch ?? "", task ?? "", query]);
  const [threads, setThreads] = useState<Thread[]>([]);
  const [loadedScope, setLoadedScope] = useState("");
  const [loadedClient, setLoadedClient] = useState<ReturnType<typeof createThreadApi> | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [nextAfter, setNextAfter] = useState("");
  const request = useRef(0);
  const lastReloadAt = useRef(0);
  const currentScope = useRef({ documentId, branch, task, query, threadApi });
  currentScope.current = { documentId, branch, task, query, threadApi };
  const scopeIsCurrent = useCallback(() => JSON.stringify([
    currentScope.current.documentId ?? "", currentScope.current.branch ?? "", currentScope.current.task ?? "",
    currentScope.current.query,
  ]) === scopeKey && currentScope.current.threadApi === threadApi, [scopeKey, threadApi]);

  useEffect(() => {
    const next = queryInput.trim();
    if (next === query) return;
    const timer = window.setTimeout(() => setQuery(next), 300);
    return () => window.clearTimeout(timer);
  }, [queryInput, query]);

  const reload = useCallback(async () => {
    if (!scopeIsCurrent()) return;
    const token = ++request.current;
    lastReloadAt.current = Date.now();
    setLoading(true);
    setError(null);
    try {
      const rows = await threadApi.list({ documentId, branch, ...(task ? { task } : {}),
        ...(query ? { query } : {}), limit: 50 });
      if (request.current === token && scopeIsCurrent()) {
        setThreads(mergeThreads([], rows));
        setLoadedScope(scopeKey);
        setLoadedClient(threadApi);
        setHasMore(rows.length === 50);
        setNextAfter(rows.length ? rows[rows.length - 1]._id : "");
      }
    } catch (cause) {
      if (request.current === token && scopeIsCurrent()) {
        setThreads([]);
        setLoadedScope(scopeKey);
        setLoadedClient(threadApi);
        setHasMore(false);
        setNextAfter("");
        setError(cause instanceof Error ? cause.message : "Could not load threads.");
      }
    } finally {
      if (request.current === token && scopeIsCurrent()) setLoading(false);
    }
  }, [documentId, branch, task, query, scopeKey, scopeIsCurrent, threadApi]);

  const loadMore = useCallback(async () => {
    if (!scopeIsCurrent() || loadedScope !== scopeKey || loadedClient !== threadApi ||
        loadingMore || !hasMore || !nextAfter) return;
    const token = ++request.current;
    setLoadingMore(true);
    try {
      const rows = await threadApi.list({ documentId, branch, ...(task ? { task } : {}),
        ...(query ? { query } : {}), after: nextAfter, limit: 50 });
      if (request.current === token && scopeIsCurrent()) {
        setThreads(previous => mergeThreads(previous, rows));
        setHasMore(rows.length === 50);
        setNextAfter(rows.length ? rows[rows.length - 1]._id : "");
      }
    } catch (cause) {
      if (request.current === token && scopeIsCurrent()) setError(cause instanceof Error ? cause.message : "Could not load threads.");
    } finally {
      if (request.current === token && scopeIsCurrent()) setLoadingMore(false);
    }
  }, [documentId, branch, task, query, hasMore, loadedScope, loadedClient,
    loadingMore, nextAfter, scopeKey, scopeIsCurrent, threadApi]);

  useEffect(() => {
    setLoadingMore(false);
    void reload();
    return () => { request.current += 1; };
  }, [reload]);
  useEffect(() => {
    const refreshIfDue = () => {
      if (!document.hidden && Date.now() - lastReloadAt.current >= 10000) void reload();
    };
    const onVisibility = () => { if (!document.hidden) refreshIfDue(); };
    const timer = window.setInterval(refreshIfDue, 30000);
    window.addEventListener("focus", refreshIfDue);
    window.addEventListener("online", refreshIfDue);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", refreshIfDue);
      window.removeEventListener("online", refreshIfDue);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [reload]);
  const upsert = useCallback((thread: Thread) => setThreads(previous => {
    // Only the server can decide whether a thread still matches all saved messages.
    if (currentScope.current.query) return previous;
    const without = previous.filter(item => item._id !== thread._id);
    const { branch: currentBranch, documentId: currentDocumentId, task: currentTask } = currentScope.current;
    if ((currentBranch && thread.branch !== currentBranch) ||
      (currentTask && thread.task !== currentTask) ||
      (currentDocumentId && !thread.documents.some(document => document.document_id === currentDocumentId))) return without;
    return mergeThreads(previous, [thread]);
  }), []);
  const ready = loadedScope === scopeKey && loadedClient === threadApi && queryInput.trim() === query;
  return { threads: ready ? threads : [], loading: loading || !ready,
    loadingMore: ready && loadingMore, error: ready ? error : null,
    hasMore: ready && hasMore, reload, loadMore, upsert, queryInput, setQueryInput };
}
