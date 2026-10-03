import { Suspense, lazy, useState } from "react";
import { useNavigate, useSearch } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import { useAuth } from "../auth";
import { useTheme } from "../theme/useTheme";
import { APP_THEMES, isAppTheme } from "../theme/themeTypes";
import ResizableSplitPane from "../ui/ResizableSplitPane";
import DocumentSelection from "../sources/DocumentSelection";
import ThreadIntentForm from "../threads/ThreadIntentForm";
import ThreadBar, { type OpenReference } from "./ThreadBar";
import { opposite, restoredPane, storedPane } from "./navigation";
import type { Selection, Side, WorkspaceSearch } from "./navigation";
import { usePreferences } from "./usePreferences";

const DocumentPane = lazy(() => import("../documents/DocumentPane"));
const OntologyPane = lazy(() => import("./OntologyPane"));
const PipelinePane = lazy(() => import("../pipeline/PipelinePane"));
const ThreadChat = lazy(() => import("../threads/ThreadChat"));
const viewNames = { document: "Document", ontology: "Ontology", pipeline: "Pipeline", thread: "Thread" } as const;

export default function Workspace() {
  const { account, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const search = useSearch({ from: "/" });
  const navigate = useNavigate({ from: "/" });
  const projectId = import.meta.env.VITE_PROJECT_ID ?? "main";
  const branch = search.branch ?? "main";
  const language = search.language ?? "en";
  const { current: saved, save } = usePreferences(projectId);
  const [history, setHistory] = useState<Record<Side, Selection[]>>({ left: [], right: [] });
  const [newThread, setNewThread] = useState(false);
  const [profile, setProfile] = useState(false);
  const project = useQuery({ queryKey: ["project-settings", account?.id, projectId],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/projects/{project_id}/settings", {
      params: { path: { project_id: projectId } }, signal,
    })) });
  const active = useQuery({ queryKey: ["thread-chat", account?.id, search.thread, "status"], enabled: !!search.thread,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}", {
      params: { path: { thread_id: search.thread! } }, signal,
    })), refetchInterval: query => ["queued", "running"].includes(query.state.data?.status ?? "") ? 2000 : false });
  const presentation = project.data?.config.corpus_presentation;
  const vocabulary = presentation?.locales?.[language] ?? presentation?.locales?.[presentation.default_locale ?? "en"];
  const corpusId = project.data?.config.corpus_id;
  const preferences = saved.data?.preferences;
  const left = search.left !== undefined ? search.left : restoredPane(preferences?.left) ?? { view: "document" as const };
  const right = search.right !== undefined ? search.right : restoredPane(preferences?.right);
  const panes = { left, right };
  const selectedDocumentIds = [...new Set([left, right].flatMap(pane => pane?.view === "document" && pane.target?.view === "document"
    ? [pane.target.document_id] : []))];
  function update(next: WorkspaceSearch) { void navigate({ search: next }); }
  function change(side: Side, next: Selection | null, remember = true) {
    const previous = panes[side];
    if (remember && previous) setHistory(current => ({ ...current, [side]: [...current[side], previous] }));
    const changed = { ...search, left, right, [side]: next };
    update(changed);
    if (preferences && !save.isPending) save.mutate({ ...preferences,
      left: storedPane(changed.left), right: storedPane(changed.right) });
  }
  function selectThread(id?: string) {
    update({ ...search, thread: id,
      left: left?.pinned ? left : left ? { view: left.view } : null,
      right: right?.pinned ? right : right ? { view: right.view } : null,
    });
  }
  function reference(side: Side, ref: OpenReference) {
    if ("document_id" in ref) change(opposite(side), { view: "document", document: ref,
      target: { view: "document", document_id: ref.document_id, source_revision: ref.revision } });
    else if (ref.origin) change(opposite(side), { view: "thread", artifact: ref,
      target: { view: "thread", thread_id: ref.origin.thread_id } });
  }
  function pane(side: Side, selection: Selection) {
    const target = selection.target;
    const threadId = target?.view === "thread" || target?.view === "pipeline" ? target.thread_id ?? search.thread : search.thread;
    const document = selection.document ?? (target?.view === "document" && corpusId
      ? { corpus_id: corpusId, document_id: target.document_id, revision: target.source_revision ?? undefined }
      : active.data?.documents?.[0]);
    const title = selection.view === "document" ? vocabulary?.document_singular ?? "Document" : viewNames[selection.view];
    return <section className="workspace-pane" aria-label={`${side} workspace`}>
      <header className="pane-header"><nav aria-label={`${side} view tabs`}>
        {Object.entries(viewNames).map(([view, name]) => <button key={view} aria-selected={selection.view === view} role="tab"
          onClick={() => change(side, { view: view as Selection["view"] })}>{view === "document" ? vocabulary?.document_singular ?? name : name}</button>)}
      </nav><div className="pane-actions">
        <button aria-label={`${side} back`} disabled={!history[side].length} onClick={() => {
          const previous = history[side].at(-1); if (!previous) return;
          setHistory(current => ({ ...current, [side]: current[side].slice(0, -1) })); change(side, previous, false);
        }}>←</button>
        <button aria-label={`${side} pin`} aria-pressed={!!selection.pinned} disabled={!target}
          onClick={() => change(side, { ...selection, pinned: !selection.pinned })}>{selection.pinned ? "Pinned" : "Follow thread"}</button>
        <button aria-label={`Close ${side} pane`} disabled={!panes[opposite(side)]} onClick={() => change(side, null)}>×</button>
      </div></header>
      <div className="pane-content"><Suspense fallback={<p>Loading {title.toLowerCase()}…</p>}>
        {selection.view === "document" && (document ? <>
          <button className="app-button" onClick={() => setNewThread(true)}>Start with a pipeline</button>
          <DocumentPane reference={document} branch={branch} vocabulary={vocabulary}
            onOpenReference={ref => reference(side, ref)} onOpenResult={ref => reference(side, ref)} />
        </> : <DocumentSelection corpusId={corpusId} vocabulary={vocabulary} onSelect={ref => change(side, {
          view: "document", target: { view: "document", document_id: ref.document_id, source_revision: ref.revision ?? undefined },
          document: ref,
        })} />)}
        {selection.view === "ontology" && <OntologyPane projectId={projectId}
          closure={target?.view === "ontology" ? target.release_sha256 ?? undefined : undefined}
          term={target?.view === "ontology" ? target.term_iri ?? undefined : undefined}
          onTerm={iri => change(side, { ...selection, target: { view: "ontology", term_iri: iri } })} />}
        {selection.view === "pipeline" && <PipelinePane threadId={threadId}
          recipeId={target?.view === "pipeline" ? target.recipe_id : undefined} branch={branch} onOpenReference={ref => reference(side, ref)} />}
        {selection.view === "thread" && (threadId ? <ThreadChat threadId={threadId} onOpenReference={ref => reference(side, ref)}
          onOpenPipeline={id => change(opposite(side), { view: "pipeline", target: { view: "pipeline", thread_id: id, recipe_id: active.data?.recipe_id ?? "" } })}
          onOpenThread={selectThread} /> : <p>Select a thread.</p>)}
      </Suspense></div>
    </section>;
  }
  const work = left && right ? <ResizableSplitPane left={pane("left", left)} right={pane("right", right)} ariaLabel="Workspace divider"
    storageKey={`workspace:${account?.id}:${projectId}:panes`} defaultLeftWidth={(preferences?.left_fraction ?? 0.5) * 100} className="pane-split" />
    : left ? pane("left", left) : right ? pane("right", right) : pane("left", { view: "document" });
  return <main className="workspace app-shell">
    <header className="global-bar"><strong>Datamodel Workflow</strong>
      <button onClick={() => right ? change("right", null) : change("right", { view: "ontology" })}>{right ? "One side" : "Two sides"}</button>
      <label>Branch<input className="app-input" value={branch} onChange={event => update({ ...search, branch: event.target.value })} /></label>
      <select aria-label="Language" className="app-input" value={language} onChange={event => update({ ...search, language: event.target.value })}>
        <option value="en">EN</option><option value="de">DE</option>
      </select>
      <select aria-label="Theme" className="app-input" value={theme} onChange={event => { if (isAppTheme(event.target.value)) setTheme(event.target.value); }}>
        {APP_THEMES.map(value => <option key={value} value={value}>{value}</option>)}
      </select>
      <button aria-label="Profile" aria-expanded={profile} onClick={() => setProfile(value => !value)}>
        {account?.portrait_data_url ? <img className="portrait" src={account.portrait_data_url} alt="" /> : account?.username}
      </button>
    </header>
    {profile && <section className="profile-summary app-card"><strong>{account?.username}</strong><p>{account?.email}</p>
      <button className="app-button" onClick={() => void logout().then(() => update({}))}>Log out</button></section>}
    {(project.error || saved.error || save.error) && <p role="alert">{(project.error ?? saved.error ?? save.error)?.message}</p>}
    {newThread && <section className="new-thread app-card"><header><h2>Start with a pipeline</h2>
      <button aria-label="Close new thread" onClick={() => setNewThread(false)}>×</button></header>
      <ThreadIntentForm branch={branch} documentIds={selectedDocumentIds} onCreated={id => {
        setNewThread(false); update({ ...search, thread: id, left, right: { view: "pipeline" } });
      }} /></section>}
    <div className="workspace-body"><ResizableSplitPane left={work}
      right={<ThreadBar projectId={projectId} branch={branch} active={search.thread} onSelect={selectThread} onNew={() => setNewThread(true)}
        onOpenReference={ref => reference("right", ref)} onOpenPipeline={id => change("right", { view: "pipeline", target: { view: "pipeline", recipe_id: active.data?.recipe_id ?? "", thread_id: id } })} />}
      ariaLabel="Thread bar divider" storageKey={`workspace:${account?.id}:${projectId}:threads`} defaultLeftWidth={search.thread ? 60 : 76}
      minLeftWidth={15} maxLeftWidth={85} className="workspace-split" />
    </div>
  </main>;
}
