import type { QueryClient } from "@tanstack/react-query";

/** Views of one recorded run share identity and invalidation, regardless of pane. */
export const runKeys = {
  thread: (account: string | undefined, id: string | undefined) => ["runs", account, id] as const,
  status: (account: string | undefined, id: string | undefined) => [...runKeys.thread(account, id), "status"] as const,
  nodes: (account: string | undefined, id: string | undefined, attempt?: string) => [...runKeys.thread(account, id), "nodes", attempt ?? "latest"] as const,
  recording: (account: string | undefined, id: string | undefined, attempt?: string, revision?: number) => [...runKeys.thread(account, id), "recording", attempt ?? "latest", revision] as const,
  events: (account: string | undefined, id: string) => [...runKeys.thread(account, id), "events"] as const,
};

export async function refreshRun(queries: QueryClient, account: string | undefined, id: string) {
  await Promise.all([
    queries.invalidateQueries({ queryKey: runKeys.thread(account, id) }),
    queries.invalidateQueries({ queryKey: ["threads"] }),
    queries.invalidateQueries({ queryKey: ["document"] }),
    queries.invalidateQueries({ queryKey: ["document-results"] }),
  ]);
}
