import { useCallback, useEffect, useRef, useState } from "react";
import { createThreadApi } from "./api";
import { Thread, ThreadItem } from "./types";

export function useThreadEvents(threadApi: ReturnType<typeof createThreadApi>, id: string | null) {
  const [thread, setThread] = useState<Thread | null>(null);
  const [items, setItems] = useState<ThreadItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const cursor = useRef(0);
  const loadedId = useRef<string | null>(null);
  const request = useRef(0);
  const inFlight = useRef(false);
  const refreshPending = useRef(false);

  const refresh = useCallback(async (reset = false) => {
    if (!id) return;
    if (inFlight.current) { refreshPending.current = true; return; }
    const token = ++request.current;
    inFlight.current = true;
    setLoading(true);
    setError(null);
    try {
      let nextCursor = reset ? 0 : cursor.current;
      let nextItems: ThreadItem[] = [];
      let latest: Thread | null = null;
      for (let page = 0; page < 20; page += 1) {
        const response = await threadApi.events(id, nextCursor);
        latest = response.thread;
        nextItems = [...nextItems, ...response.items];
        if (response.next_sequence <= nextCursor || response.items.length < 200) {
          nextCursor = response.next_sequence;
          break;
        }
        nextCursor = response.next_sequence;
      }
      if (request.current !== token) return;
      cursor.current = nextCursor;
      setThread(latest);
      setItems(previous => reset ? nextItems : [...previous, ...nextItems]);
    } catch (cause) {
      if (request.current === token) setError(cause instanceof Error ? cause.message : "Failed to load thread.");
    } finally {
      if (request.current === token) inFlight.current = false;
      if (request.current === token) setLoading(false);
      if (refreshPending.current && request.current === token) {
        refreshPending.current = false;
        void refresh();
      }
    }
  }, [id, threadApi]);

  useEffect(() => {
    request.current += 1;
    inFlight.current = false;
    refreshPending.current = false;
    cursor.current = 0;
    loadedId.current = id;
    setThread(null);
    setItems([]);
    if (id) void refresh(true);
    return () => { request.current += 1; };
  }, [id, refresh]);

  useEffect(() => {
    if (!id || (thread?.status !== "queued" && thread?.status !== "running")) return;
    const timer = window.setInterval(() => {
      if (!document.hidden && loadedId.current === id) void refresh();
    }, 4000);
    return () => window.clearInterval(timer);
  }, [id, refresh, thread?.status]);

  const adopt = useCallback((value: Thread) => {
    if (loadedId.current === value._id) setThread(value);
  }, []);
  return { thread, items, loading, error, refresh, adopt };
}
