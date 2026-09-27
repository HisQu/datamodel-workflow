import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../../auth/AuthContext";
import { corpusImportApi, CorpusRecord } from "../../api/corpusImports";
import { ApiError } from "../../utils/apiError";

interface Options {
  query: string;
  limit: number;
  enabled?: boolean;
  debounceMs?: number;
}

/** One scoped listing path for Sources and record pickers. No persistent client cache. */
export function useCorpusRecords({ query, limit, enabled = true, debounceMs = 250 }: Options) {
  const { fetchJSON } = useAuth();
  const api = useMemo(() => corpusImportApi(fetchJSON), [fetchJSON]);
  const [records, setRecords] = useState<CorpusRecord[]>([]);
  const [nextAfter, setNextAfter] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const controller = useRef<AbortController | null>(null);
  const serial = useRef(0);
  const lastQuery = useRef("");
  const prefix = query.trim();
  const cancel = useCallback(() => {
    controller.current?.abort();
    serial.current += 1;
  }, []);

  const load = useCallback(async (q: string, after?: string) => {
    controller.current?.abort();
    const request = new AbortController();
    controller.current = request;
    const current = ++serial.current;
    setLoading(true); setError(null);
    try {
      const page = await api.records({ q, after, limit, signal: request.signal });
      if (current !== serial.current || request.signal.aborted) return;
      setRecords(previous => {
        if (!after) return page.items;
        const seen = new Set(previous.map(item => item.document_id));
        return [...previous, ...page.items.filter(item => !seen.has(item.document_id))];
      });
      setNextAfter(page.next_after);
    } catch (cause) {
      if (current !== serial.current || request.signal.aborted) return;
      if (!after || (cause instanceof ApiError && cause.status === 409)) {
        setRecords([]); setNextAfter(null);
      }
      setError(cause);
    } finally {
      if (current === serial.current && !request.signal.aborted) setLoading(false);
    }
  }, [api, limit]);

  useEffect(() => {
    if (lastQuery.current !== prefix) {
      lastQuery.current = prefix;
      setRecords([]); setNextAfter(null); setError(null);
      if (enabled) setLoading(true);
    }
    if (!enabled) {
      cancel();
      setRecords([]); setNextAfter(null); setError(null);
      setLoading(false);
      return;
    }
    if (!prefix) void load(prefix);
    const timer = prefix ? window.setTimeout(() => void load(prefix), debounceMs) : null;
    return () => {
      if (timer !== null) window.clearTimeout(timer);
      cancel();
    };
  }, [cancel, debounceMs, enabled, load, prefix]);

  return {
    records, nextAfter, loading, error,
    refresh: () => { if (enabled) void load(prefix); },
    loadMore: () => { if (enabled && nextAfter && !loading) void load(prefix, nextAfter); },
  };
}
