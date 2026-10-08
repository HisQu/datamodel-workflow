import React, { useDeferredValue, useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import AppButton from "../components/ui/AppButton";
import ThreadStatusBadge from "../components/threads/ThreadStatusBadge";
import { moveThread, recipeKey } from "./contracts";
import type { DocumentTarget, Reference, Schema, Thread } from "./contracts";
import { useInbox, useRecipes } from "./useDiscussionData";
import { useWorkspacePreferences } from "./useWorkspacePreferences";
import ThreadHistory from "./ThreadHistory";
import NewThread from "./NewThread";
import "../components/threads/threads.css";
import "./discussions.css";

export interface ThreadWorkspaceProps {
  selectedDocumentId?: string | null;
  branch: string;
  threadId?: string | null;
  onSelectThread: (id: string) => void;
  onOpenDocument: (document: DocumentTarget) => void;
  onOpenResult?: (reference: Reference) => void;
  onCandidateReady?: (candidate: Schema["ReleasePreparationView"]) => void;
  onReleased?: (release: Schema["ExtractionReleaseView"]) => void;
  /** Receives the thread ID so the pipeline view can configure its frozen recipe source. */
  onOpenPipeline: (id: string) => void;
  onNewThread?: () => void;
  initiallyCreating?: boolean;
  /** Optional for preference access before any thread exists. Otherwise inferred from the server. */
  projectId?: string;
}

export default function ThreadWorkspace(props: ThreadWorkspaceProps) {
  const { userId, isAuthenticated } = useAuth();
  if (!isAuthenticated || !userId) return <p className="app-text-muted">Sign in to view threads.</p>;
  return <OwnedWorkspace key={JSON.stringify([userId, props.branch, props.selectedDocumentId ?? null, props.projectId ?? null])}
    {...props} ownerId={userId} />;
}

function OwnedWorkspace({ ownerId, ...props }: ThreadWorkspaceProps & { ownerId: string }) {
  const [search, setSearch] = useState("");
  const [recipe, setRecipe] = useState("");
  const [attention, setAttention] = useState(false);
  const [creating, setCreating] = useState(props.initiallyCreating ?? false);
  const [inferredProject, setInferredProject] = useState<string>();
  const deferred = useDeferredValue(search.trim());
  const preferences = useWorkspacePreferences(ownerId, props.projectId ?? inferredProject);
  const saved = preferences.current.data?.preferences;
  const sort = saved?.thread_sort;
  const inbox = useInbox(ownerId, { branch: props.branch, document_id: props.selectedDocumentId ?? undefined,
    search: deferred || undefined, recipe_id: recipe || undefined, sort, status: attention ? "needs_attention" : undefined, limit: 50 });
  const recipes = useRecipes(ownerId, props.branch);
  const items = Array.from(new Map((inbox.data?.pages.flatMap(page => page.items) ?? []).map(item => [item._id, item])).values());
  const firstProject = items[0]?.project_id;
  useEffect(() => { if (firstProject) setInferredProject(firstProject); }, [firstProject]);
  useEffect(() => { setCreating(props.initiallyCreating ?? false); }, [props.initiallyCreating, props.threadId]);
  const canSave = !!saved && !preferences.save.isPending;
  function select(thread: Thread) {
    setCreating(false);
    props.onSelectThread(thread._id);
    if (saved && canSave) preferences.save.mutate({ ...saved,
      read_revisions: { ...saved.read_revisions, [thread._id]: thread.revision } });
  }
  function markRead(projectId: string, revision: number) {
    if (!props.projectId) setInferredProject(projectId);
    const id = props.threadId;
    if (id && saved && canSave && (saved.read_revisions?.[id] ?? 0) < revision) {
      preferences.save.mutate({ ...saved, read_revisions: { ...saved.read_revisions, [id]: revision } });
    }
  }
  function reorder(id: string, before: string) {
    if (!saved || !canSave || sort !== "manual" || !items.some(item => item._id === id)) return;
    const order = Array.from(new Set([...(saved.thread_order ?? []), ...items.map(item => item._id)]));
    preferences.save.mutate({ ...saved, thread_order: moveThread(order, id, before) });
  }
  return <section className="discussion-workspace app-text" aria-label="Thread workspace">
    <aside className="discussion-inbox" aria-label="Thread inbox">
      <header className="discussion-heading"><h2 className="app-section-title">Threads</h2>
        <AppButton size="sm" onClick={() => { setCreating(true); props.onNewThread?.(); }}>New thread</AppButton></header>
      <input className="app-input w-full" aria-label="Search threads" placeholder="Search threads" value={search}
        onChange={event => setSearch(event.target.value)} />
      <div className="discussion-filters">
        <select className="app-input app-select" aria-label="Filter by recipe" value={recipe} onChange={event => setRecipe(event.target.value)}>
          <option value="">All recipes</option>{Array.from(new Map((recipes.data?.items ?? []).map(item => [item.recipe_id, item])).values())
            .map(item => <option key={recipeKey(item)} value={item.recipe_id}>{item.name}</option>)}
        </select>
        <select className="app-input app-select" aria-label="Thread order" value={sort ?? "date"} disabled={!canSave}
          onChange={event => { if (saved) preferences.save.mutate({ ...saved, thread_sort: event.target.value as "date" | "name" | "manual" }); }}>
          <option value="date">Recent</option><option value="name">Name</option><option value="manual">My order</option>
        </select>
        <AppButton size="sm" aria-pressed={attention} onClick={() => setAttention(value => !value)}>Needs you</AppButton>
      </div>
      {inbox.isPending && <p role="status">Loading threads…</p>}
      {inbox.error && <p role="alert">{inbox.error.message} <AppButton size="xs" onClick={() => void inbox.refetch()}>Retry</AppButton></p>}
      {!inbox.isPending && !inbox.error && !items.length && <p className="app-text-muted">No threads found.</p>}
      <ol className="discussion-thread-list">{items.map((thread, index) => <li key={thread._id} draggable={sort === "manual" && canSave}
        onDragStart={event => event.dataTransfer.setData("text/plain", thread._id)}
        onDragOver={event => { if (sort === "manual" && canSave) event.preventDefault(); }}
        onDrop={event => { event.preventDefault(); reorder(event.dataTransfer.getData("text/plain"), thread._id); }}>
        <button type="button" className={`threads-list-card${props.threadId === thread._id ? " threads-list-card-active" : ""}`}
          aria-current={props.threadId === thread._id ? "true" : undefined} onClick={() => select(thread)}>
          <strong>{thread.name || thread.intent_preview || thread._id}</strong>
          <span className="threads-list-card-meta"><ThreadStatusBadge status={thread.status} task={thread.task} compact />
            {thread.unread && (saved?.read_revisions?.[thread._id] ?? 0) < thread.revision && <span className="app-chip app-chip-info" aria-label="Unread">Unread</span>}</span>
          {thread.message_preview && <small>{thread.message_preview}</small>}
        </button>
        {sort === "manual" && <AppButton size="xs" disabled={!canSave || index === 0}
          aria-label={`Move ${thread.name || thread._id} up`} onClick={() => reorder(thread._id, items[index - 1]._id)}>Move up</AppButton>}
      </li>)}</ol>
      {inbox.hasNextPage && <AppButton size="sm" disabled={inbox.isFetchingNextPage} onClick={() => void inbox.fetchNextPage()}>More threads</AppButton>}
      {preferences.current.error && <p role="alert">{preferences.current.error.message}</p>}
      {preferences.save.error && <p role="alert">{preferences.save.error.message}</p>}
      {recipes.error && <p role="alert">{recipes.error.message}</p>}
    </aside>
    <div className="discussion-content">
      {creating ? <NewThread key={props.selectedDocumentId ?? "new"} ownerId={ownerId} branch={props.branch}
        documentId={props.selectedDocumentId ?? undefined} recipes={recipes.data?.items ?? []}
        onCancel={() => setCreating(false)} onCreated={thread => {
          setCreating(false); setInferredProject(thread.project_id); props.onSelectThread(thread._id); props.onOpenPipeline(thread._id);
        }} /> : props.threadId ? <ThreadHistory key={JSON.stringify([ownerId, props.branch, props.threadId])}
        ownerId={ownerId} branch={props.branch} threadId={props.threadId} onOpenDocument={props.onOpenDocument}
        onOpenPipeline={props.onOpenPipeline} onSelectThread={props.onSelectThread} onOpenResult={props.onOpenResult}
        onCandidateReady={props.onCandidateReady} onReleased={props.onReleased}
        onRead={markRead} /> : <p className="app-text-muted">Select a thread or create one.</p>}
    </div>
  </section>;
}
