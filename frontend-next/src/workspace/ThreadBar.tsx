import type { InternalLinkEvent } from "../ui/internalLink";
import { Suspense, lazy, useDeferredValue, useState } from "react";
import { useInfiniteQuery, useMutation, useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import { useAuth } from "../auth";
import type { ThreadChatProps } from "../threads/ThreadChat";
import { moveThread } from "./navigation";
import { usePreferences } from "./usePreferences";
import type { components } from "../api/schema.generated";

const ThreadChat = lazy(() => import("../threads/ThreadChat"));
type Schema = components["schemas"];
type Thread = Schema["PublicThreadView"];
export type OpenReference = Schema["DocumentRef"] | Schema["ArtifactRef"];

function badge(thread: Thread): { symbol: string; className: string } {
  switch (thread.status) {
    case "accepted": return { symbol: "✓", className: "success" };
    case "queued": case "running": return { symbol: "●", className: "working" };
    case "needs_review": case "needs_input": return { symbol: "●", className: "attention" };
    case "failed": return { symbol: "!", className: "error" };
    case "rejected": return { symbol: "×", className: "error" };
    default: return { symbol: "○", className: "muted" };
  }
}

export default function ThreadBar({ projectId, branch, active, onSelect, onOpenReference, onOpenPipeline, onNew, onCandidateReady, onReleased, onOpenOntology, onReuseResult }: {
  projectId: string; branch: string; active?: string;
  onSelect: (id?: string) => void; onOpenReference: (reference: OpenReference, event?: InternalLinkEvent) => void;
  onOpenPipeline: (id: string, runId?: string, event?: InternalLinkEvent) => void; onNew: () => void;
} & Pick<ThreadChatProps, "onCandidateReady" | "onReleased" | "onOpenOntology" | "onReuseResult">) {
  const { account } = useAuth();
  const { current, save } = usePreferences(projectId);
  const [search, setSearch] = useState("");
  const [recipe, setRecipe] = useState("");
  const [needsYou, setNeedsYou] = useState(false);
  const deferred = useDeferredValue(search);
  const preferences = current.data?.preferences;
  const sort = preferences?.thread_sort ?? "date";
  async function loadPage(cursor?: string, status?: "needs_attention", signal?: AbortSignal) {
    const result = await api.GET("/api/threads", {
      params: { query: { branch, search: deferred || undefined, recipe_id: recipe || undefined, sort,
        status, cursor } }, signal,
    });
    return { items: requireData(result), cursor: result.response.headers.get("X-Next-Cursor") ?? undefined };
  }
  const threads = useInfiniteQuery({
    queryKey: ["threads", account?.id, projectId, branch, deferred, recipe, sort, needsYou], initialPageParam: undefined as string | undefined,
    queryFn: ({ signal, pageParam }) => loadPage(pageParam, needsYou ? "needs_attention" : undefined, signal),
    getNextPageParam: page => page.cursor, refetchInterval: 5000,
  });
  const starters = useQuery({ queryKey: ["pipeline-starters", branch],
    queryFn: async () => requireData(await api.GET("/api/pipelines/starters")) });
  const items = threads.data?.pages.flatMap(page => page.items) ?? [];
  function select(thread: Thread) {
    onSelect(thread._id);
    if (preferences && !save.isPending) save.mutate({ ...preferences,
      read_revisions: { ...preferences.read_revisions, [thread._id]: thread.revision } });
  }
  const next = useMutation({
    mutationFn: async () => {
      let cursor: string | undefined;
      do {
        const page = await loadPage(cursor, "needs_attention");
        const following = page.items.find(thread => thread._id !== active);
        if (following) return following;
        cursor = page.cursor;
      } while (cursor);
      return undefined;
    },
    onSuccess: following => { if (following) select(following); },
  });
  function keyboard(event: React.KeyboardEvent<HTMLElement>) {
    if (event.target instanceof HTMLElement && (event.target.matches("input,textarea,select") || event.target.isContentEditable)) return;
    if (event.key !== "j" && event.key !== "k") return;
    event.preventDefault();
    const index = items.findIndex(thread => thread._id === active);
    const item = items[Math.max(0, Math.min(items.length - 1, index + (event.key === "j" ? 1 : -1)))];
    if (item) select(item);
  }
  return <aside className={`thread-bar ${active ? "thread-open" : ""}`} aria-label="Threads" onKeyDown={keyboard}>
    <header><h2>Threads</h2><button onClick={onNew}>+</button>{active && <button aria-label="Back to thread list" onClick={() => onSelect()}>×</button>}</header>
    {active ? <div className="thread-conversation">
      <nav className="thread-rail" aria-label="Other threads">{items.map(thread => {
        const status = badge(thread);
        return <button key={thread._id} title={`${thread.name ?? thread.intent_preview ?? thread._id} · ${thread.status}`}
          aria-label={`Open ${thread.name ?? thread._id}`} aria-current={thread._id === active ? "true" : undefined}
          className={`status-${status.className}`} onClick={() => select(thread)}>{status.symbol}</button>;
      })}</nav>
      <Suspense fallback={<p>Loading thread…</p>}><ThreadChat threadId={active} onOpenReference={onOpenReference}
        onOpenPipeline={onOpenPipeline} onOpenThread={onSelect} onDecision={() => { if (needsYou && !next.isPending) next.mutate(); }}
        onOpenOntology={onOpenOntology}
        onReuseResult={onReuseResult}
        onCandidateReady={onCandidateReady} onReleased={onReleased} /></Suspense>
      {next.error && <p role="alert">{next.error.message}</p>}
    </div> : <>
      <input className="app-input" aria-label="Search threads" placeholder="Search threads" value={search} onChange={event => setSearch(event.target.value)} />
      <div className="thread-filters">
        <button aria-pressed={needsYou} onClick={() => setNeedsYou(value => !value)}>Needs you</button>
        <select className="app-input" aria-label="Thread order" value={sort} disabled={!preferences || save.isPending}
          onChange={event => { if (preferences) save.mutate({ ...preferences, thread_sort: event.target.value as NonNullable<typeof preferences.thread_sort> }); }}>
          <option value="date">Recent</option><option value="name">Name</option><option value="manual">My order</option>
        </select>
        <select className="app-input" aria-label="Filter by pipeline" value={recipe} onChange={event => setRecipe(event.target.value)}>
          <option value="">All pipelines</option>{starters.data?.items.map(item => <option key={item.recipe_id} value={item.recipe_id}>{item.name}</option>)}
        </select>
      </div>
      {threads.error && <p role="alert">{threads.error.message}</p>}
      {save.error && <p role="alert">{save.error.message}</p>}
      {items.map(thread => {
        const status = badge(thread);
        return <button key={thread._id} className="thread-row" draggable={sort === "manual" && !save.isPending}
          onDragStart={event => event.dataTransfer.setData("text/plain", thread._id)}
          onDragOver={event => { if (sort === "manual") event.preventDefault(); }}
          onDrop={event => {
            event.preventDefault(); const id = event.dataTransfer.getData("text/plain");
            if (!preferences || save.isPending || !items.some(item => item._id === id)) return;
            const order = [...new Set([...(preferences.thread_order ?? []), ...items.map(item => item._id)])];
            save.mutate({ ...preferences, thread_order: moveThread(order, id, thread._id) });
          }} onClick={() => select(thread)}>
          <span className={`status-symbol status-${status.className}`} title={thread.status}>{status.symbol}</span>
          <span><strong>{thread.name ?? thread.intent_preview ?? thread._id}</strong><small>{thread.recipe_id ?? "Pipeline"}</small></span>
          {thread.unread && <span className="unread" aria-label="Unread">●</span>}
        </button>;
      })}
      {threads.hasNextPage && <button disabled={threads.isFetchingNextPage} onClick={() => void threads.fetchNextPage()}>More threads</button>}
    </>}
  </aside>;
}
