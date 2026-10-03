import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import { runKeys, refreshRun } from "../api/queryKeys";

export function useThreadChat(threadId: string, accountId: string | undefined) {
  const queryClient = useQueryClient();
  const thread = useQuery({
    queryKey: runKeys.status(accountId, threadId), enabled: Boolean(accountId),
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}", { params: { path: { thread_id: threadId } }, signal })),
    refetchInterval: query => ["queued", "running"].includes(query.state.data?.status ?? "") ? 2000 : false,
  });
  const events = useInfiniteQuery({
    queryKey: runKeys.events(accountId, threadId), enabled: Boolean(accountId), initialPageParam: 0,
    queryFn: async ({ pageParam, signal }) => requireData(await api.GET("/api/threads/{thread_id}/events", {
      params: { path: { thread_id: threadId }, query: { after_sequence: pageParam, limit: 100 } }, signal,
    })),
    getNextPageParam: page => page.next_sequence < page.thread.revision && page.items.length > 0 ? page.next_sequence : undefined,
    refetchInterval: ["queued", "running"].includes(thread.data?.status ?? "") ? 2000 : false,
  });
  const hasRun = Boolean(accountId && thread.data?.prepared);
  const nodes = useQuery({
    queryKey: runKeys.nodes(accountId, threadId), enabled: hasRun,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}/nodes", { params: { path: { thread_id: threadId } }, signal })),
    refetchInterval: ["queued", "running"].includes(thread.data?.status ?? "") ? 2000 : false,
  });
  const recording = useQuery({
    queryKey: runKeys.recording(accountId, threadId, thread.data?.prepared?.run_id, thread.data?.revision), enabled: hasRun,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}/recording", { params: { path: { thread_id: threadId } }, signal })),
  });
  const steps = useQuery({
    queryKey: ["step-catalogue", accountId], enabled: Boolean(accountId),
    queryFn: async ({ signal }) => requireData(await api.GET("/api/steps", { signal })),
  });
  async function refresh() {
    await refreshRun(queryClient, accountId, threadId);
  }
  return { thread, events, nodes, recording, steps, refresh };
}
