import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import { requireData, requireOwner } from "./contracts";
import type { ThreadQuery } from "./contracts";

export function useInbox(ownerId: string, query: ThreadQuery) {
  const client = useBackendClient();
  return useInfiniteQuery({
    queryKey: ["discussions", ownerId, "inbox", query], initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam, signal }) => {
      const response = await client.GET("/api/threads", { params: { query: { ...query, cursor: pageParam } }, signal });
      const items = requireData(response);
      items.forEach(item => requireOwner(item, ownerId));
      return { items, cursor: response.response.headers.get("X-Next-Cursor") ?? undefined };
    },
    getNextPageParam: page => page.cursor,
    refetchInterval: 10000,
  });
}

export function useRecipes(ownerId: string, branch: string) {
  const client = useBackendClient();
  return useQuery({ queryKey: ["discussions", ownerId, "recipes", branch],
    queryFn: async ({ signal }) => requireData(await client.GET("/api/pipelines/starters", { signal })),
  });
}

export function useDiscussion(ownerId: string, threadId: string, branch: string) {
  const client = useBackendClient();
  const queries = useQueryClient();
  const key = ["discussions", ownerId, "thread", branch, threadId];
  const run = useQuery({ queryKey: [...key, "run"],
    queryFn: async ({ signal }) => {
      const value = requireOwner(requireData(await client.GET("/api/runs/{thread_id}", {
        params: { path: { thread_id: threadId } }, signal,
      })), ownerId);
      if (value.thread_id !== threadId || value.branch !== branch) throw new Error("The response does not match this thread.");
      return value;
    },
    refetchInterval: query => ["queued", "running", "paused"].includes(query.state.data?.status ?? "") ? 2000 : false,
  });
  const events = useInfiniteQuery({ queryKey: [...key, "events"], enabled: !!run.data,
    initialPageParam: 0,
    queryFn: async ({ pageParam, signal }) => {
      const page = requireData(await client.GET("/api/threads/{thread_id}/events", {
        params: { path: { thread_id: threadId }, query: { after_sequence: pageParam, limit: 100 } }, signal,
      }));
      requireOwner(page.thread, ownerId);
      if (page.thread._id !== threadId || page.thread.branch !== branch || page.items.some(item => item.thread_id !== threadId)) {
        throw new Error("The history does not match this thread.");
      }
      return page;
    },
    getNextPageParam: page => page.items.length && page.next_sequence < page.thread.revision ? page.next_sequence : undefined,
    refetchInterval: ["queued", "running", "paused"].includes(run.data?.status ?? "") ? 2000 : false,
  });
  const runId = run.data?.prepared?.run_id;
  const nodes = useQuery({ queryKey: [...key, "nodes", runId, run.data?.revision], enabled: !!runId,
    queryFn: async ({ signal }) => {
      const value = requireData(await client.GET("/api/runs/{thread_id}/nodes", {
        params: { path: { thread_id: threadId }, query: { run_id: runId } }, signal,
      }));
      if (value.run_id !== runId) throw new Error("The steps do not match this run.");
      return value;
    },
  });
  const recording = useQuery({ queryKey: [...key, "recording", runId, run.data?.revision], enabled: !!runId,
    queryFn: async ({ signal }) => {
      const value = requireData(await client.GET("/api/runs/{thread_id}/recording", {
        params: { path: { thread_id: threadId }, query: { run_id: runId } }, signal,
      }));
      requireOwner(value.prepared.scope, ownerId);
      if (value.prepared.run_id !== runId) throw new Error("The recording does not match this run.");
      return value;
    },
  });
  const steps = useQuery({ queryKey: ["discussions", ownerId, "steps"], enabled: !!runId,
    queryFn: async ({ signal }) => requireData(await client.GET("/api/steps", { signal })),
  });
  async function refresh() {
    await Promise.all([
      queries.invalidateQueries({ queryKey: key }),
      queries.invalidateQueries({ queryKey: ["discussions", ownerId, "inbox"] }),
    ]);
  }
  return { run, events, nodes, recording, steps, refresh };
}
