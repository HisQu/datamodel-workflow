import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { useNavigate, useSearch } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import { runKeys } from "../api/queryKeys";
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
import { usePaneViews } from "./usePaneViews";
import { setUiLanguage } from "../i18n";
import type { ArtifactRef, ExtractionRelease, ReleasePreparation } from "../publication/types";
import type { OntologyPin } from "../threads/threadTypes";
import ProjectBranchPicker from "../branches/ProjectBranchPicker";
import type { InternalLinkEvent } from '../ui/internalLink';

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
  useEffect(() => { void setUiLanguage(language); }, [language]);
  const { current: saved, save } = usePreferences(projectId);
  const [history, setHistory] = useState<Record<Side, Selection[]>>({ left: [], right: [] });
  const [newThread, setNewThread] = useState<string[] | null>(null);
  const [profile, setProfile] = useState(false);
  const scopeKey = JSON.stringify([account?.id, projectId, branch]);
  const [selectedAuthority, setSelectedAuthority] = useState<{
    ownerId: string; projectId: string; branch: string; reference: ArtifactRef; release?: ExtractionRelease;
  }>();
  const authority = selectedAuthority?.ownerId === account?.id && selectedAuthority?.projectId === projectId
    && selectedAuthority?.branch === branch ? selectedAuthority : undefined;
  function selectCandidate(candidate: ReleasePreparation) {
    if (account) setSelectedAuthority({ ownerId: account.id, projectId, branch, reference: candidate.result_reference });
  }
  function selectRelease(release: ExtractionRelease) {
    if (account) setSelectedAuthority({ ownerId: account.id, projectId, branch, reference: release.result_reference, release });
  }
  const project = useQuery({ queryKey: ["project-settings", account?.id, projectId],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/projects/{project_id}/settings", {
      params: { path: { project_id: projectId } }, signal,
    })) });
  const active = useQuery({ queryKey: runKeys.status(account?.id, search.thread), enabled: !!search.thread,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}", {
      params: { path: { thread_id: search.thread! } }, signal,
    })), refetchInterval: query => ["queued", "running"].includes(query.state.data?.status ?? "") ? 2000 : false });
  const recording = useQuery({ queryKey: runKeys.recording(account?.id, search.thread, active.data?.prepared?.run_id, active.data?.revision),
    enabled: !!search.thread && !!active.data?.prepared,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}/recording", {
      params: { path: { thread_id: search.thread! }, query: { run_id: active.data?.prepared?.run_id } }, signal,
    })) });
  const presentation = project.data?.config.corpus_presentation;
  const vocabulary = presentation?.locales?.[language] ?? presentation?.locales?.[presentation.default_locale ?? "en"];
  const corpusId = project.data?.config.corpus_id;
  const preferences = saved.data?.preferences;
  const left = search.left !== undefined ? search.left : restoredPane(preferences?.left) ?? { view: "document" as const };
  const right = search.right !== undefined ? search.right : restoredPane(preferences?.right);
  const panes = { left, right };
  const currentWorkspace = useRef({ scopeKey, panes, search });
  currentWorkspace.current = { scopeKey, panes, search };
  const memory = usePaneViews({ ownerId: account?.id, projectId, branch, contextId: search.thread });
  const rememberView = memory.remember;
  function update(next: WorkspaceSearch) { void navigate({ search: next }); }
  function change(side: Side, next: Selection | null, remember = true) {
    const current = currentWorkspace.current;
    const previous = resolved(current.panes[side]);
    if (remember && previous) setHistory(current => ({ ...current, [side]: [...current[side], previous] }));
    const changed = { ...current.search, left: current.panes.left, right: current.panes.right, [side]: next };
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
  function linkSide(side: Side, event?: InternalLinkEvent) { return event?.ctrlKey || event?.button === 1 ? side : opposite(side); }
  function reference(side: Side, ref: OpenReference, event?: InternalLinkEvent) {
    const destination = linkSide(side, event);
    if ("document_id" in ref) change(destination, { view: "document", document: ref,
      target: { view: "document", corpus_id: ref.corpus_id, document_id: ref.document_id, source_revision: ref.revision } });
    else change(destination, { view: "thread", artifact: ref,
      target: { view: "thread", result_reference: ref } });
  }
  function reuseResult(side: Side, ref: ArtifactRef) {
    const destination = opposite(side);
    const seed = structuredClone(ref);
    change(destination, { view: "pipeline", artifact: seed, pinned: true,
      target: { view: "pipeline", result_reference: seed } });
  }
  function pipeline(side: Side, threadId: string, runId?: string, event?: InternalLinkEvent) {
    change(linkSide(side, event), { view: "pipeline", target: { view: "pipeline", thread_id: threadId, run_id: runId } });
  }
  function ontology(side: Side, target: OntologyPin, event?: InternalLinkEvent) {
    change(linkSide(side, event), { view: "ontology", target });
  }
  function resolved(selection: Selection | null | undefined): Selection | undefined {
    if (!selection) return;
    const target = selection.target;
    const threadId = selection.view === "pipeline" && selection.artifact ? (target?.view === "pipeline" ? target.thread_id ?? undefined : undefined)
      : target?.view === "thread" || target?.view === "pipeline" ? target.thread_id ?? search.thread : search.thread;
    const document = selection.document ?? (target?.view === "document" && (target.corpus_id || corpusId)
      ? { corpus_id: target.corpus_id ?? corpusId!, document_id: target.document_id, revision: target.source_revision ?? undefined }
      : active.data?.documents?.[0]);
    const closure = target?.view === "ontology" ? target.release_sha256 ?? undefined : recording.data?.prepared.snapshot.closure_sha256;
    const effectiveTarget = target ?? (selection.view === "pipeline" && selection.artifact
      ? { view: "pipeline" as const, result_reference: selection.artifact }
      : selection.view === "document" && document
      ? { view: "document" as const, corpus_id: document.corpus_id, document_id: document.document_id, source_revision: document.revision }
      : selection.view === "ontology" ? { view: "ontology" as const, release_sha256: closure, branch }
        : selection.view === "pipeline" && threadId ? { view: "pipeline" as const, thread_id: threadId, recipe_id: active.data?.recipe_id, run_id: active.data?.prepared?.run_id }
          : selection.view === "thread" && threadId ? { view: "thread" as const, thread_id: threadId } : undefined);
    return { ...selection, target: effectiveTarget, document: selection.view === "document" ? document : selection.document };
  }
  const selectedLeft = resolved(left), selectedRight = resolved(right);
  useEffect(() => {
    if (selectedLeft) rememberView("left", selectedLeft);
    if (selectedRight) rememberView("right", selectedRight);
  }, [selectedLeft, selectedRight, rememberView]);
  function content(side: Side, selection: Selection) {
    const target = selection.target;
    const threadId = target?.view === "thread" || target?.view === "pipeline" ? target.thread_id ?? undefined : search.thread;
    const document = selection.document;
    const closure = target?.view === "ontology" ? target.release_sha256 ?? undefined : undefined;
    const title = selection.view === "document" ? vocabulary?.document_singular ?? "Document" : viewNames[selection.view];
    const resultSeed = selection.view === "pipeline" ? selection.artifact : undefined;
    const capturedPane = JSON.stringify(selection);
    function currentPane() {
      return currentWorkspace.current.scopeKey === scopeKey && (selection.pinned || currentWorkspace.current.search.thread === search.thread)
        && JSON.stringify(resolved(currentWorkspace.current.panes[side])) === capturedPane;
    }
    return <Suspense fallback={<p>Loading {title.toLowerCase()}…</p>}>
        {selection.view === "document" && (document ? <>
          <button className="app-button" onClick={() => setNewThread([document.document_id])}>Start with a pipeline</button>
          <DocumentPane reference={document} branch={branch} vocabulary={vocabulary}
            onOpenReference={(ref, event) => reference(side, ref, event)} onOpenResult={(ref, event) => reference(side, ref, event)} />
        </> : <DocumentSelection corpusId={corpusId} vocabulary={vocabulary} onSelect={ref => change(side, {
          view: "document", target: { view: "document", corpus_id: ref.corpus_id, document_id: ref.document_id, source_revision: ref.revision ?? undefined },
          document: ref,
        })} />)}
        {selection.view === "ontology" && <OntologyPane projectId={projectId}
          closure={closure}
          reference={target?.view === "ontology" ? target.result_reference ?? undefined : undefined}
          term={target?.view === "ontology" ? target.term_iri ?? undefined : undefined}
          onTerm={(iri, event) => change(linkSide(side, event), { ...selection, target: { ...(target?.view === "ontology" ? target : {}), view: "ontology", term_iri: iri } })} />}
        {selection.view === "pipeline" && <PipelinePane threadId={threadId}
          recipeId={target?.view === "pipeline" ? target.recipe_id || undefined : undefined}
          runId={target?.view === "pipeline" ? target.run_id ?? undefined : undefined}
          onRunChange={runId => { if (currentPane()) change(side, { ...selection, target: { view: "pipeline", thread_id: threadId, run_id: runId, ...(resultSeed ? { result_reference: resultSeed } : {}) } }); }} branch={branch} corpusId={corpusId} vocabulary={vocabulary}
          resultSeed={resultSeed} modelAuthority={resultSeed ? undefined : authority?.reference} release={resultSeed ? undefined : authority?.release}
          onOpenThread={id => { if (currentPane()) {
            const current = currentWorkspace.current;
            update({ ...current.search, thread: id, left: current.panes.left, right: current.panes.right,
              [side]: { ...selection, view: "pipeline", target: { view: "pipeline", thread_id: id, ...(resultSeed ? { result_reference: resultSeed } : {}) } } });
          } }}
          onOpenReference={(ref, event) => reference(side, ref, event)} />}
        {selection.view === "thread" && (threadId || selection.artifact ? <ThreadChat threadId={threadId ?? ""}
          resultReference={selection.artifact ?? (target?.view === "thread" ? target.result_reference ?? undefined : undefined)} onOpenReference={(ref, event) => reference(side, ref, event)}
          onOpenOntology={(pin, event) => ontology(side, pin, event)}
          onReuseResult={ref => reuseResult(side, ref)}
          onOpenPipeline={(id, runId, event) => pipeline(side, id, runId, event)}
          onCandidateReady={selectCandidate} onReleased={selectRelease}
          onOpenThread={selectThread} /> : <p>Select a thread.</p>)}
      </Suspense>;
  }
  function pane(side: Side, selection: Selection) {
    const visited = { ...memory.visited[side], [selection.view]: selection };
    return <section className="workspace-pane" aria-label={`${side} workspace`}>
      <header className="pane-header"><nav aria-label={`${side} view tabs`}>
        {Object.entries(viewNames).map(([view, name]) => <button key={view} aria-selected={selection.view === view} role="tab"
          onClick={() => { const next = memory.switchView(side, view as Selection["view"], selection); if (next) change(side, next); }}>{view === "document" ? vocabulary?.document_singular ?? name : name}</button>)}
      </nav><div className="pane-actions">
        <button aria-label={`${side} back`} disabled={!history[side].length} onClick={() => {
          const previous = history[side].at(-1); if (!previous) return;
          setHistory(current => ({ ...current, [side]: current[side].slice(0, -1) })); change(side, previous, false);
        }}>←</button>
        <button aria-label={`${side} pin`} aria-pressed={!!selection.pinned} disabled={!selection.target}
          onClick={() => change(side, selection.pinned ? { view: selection.view } : { ...selection, pinned: true })}>{selection.pinned ? "Pinned" : "Follow thread"}</button>
        <button aria-label={`Close ${side} pane`} disabled={!panes[opposite(side)]} onClick={() => change(side, null)}>×</button>
      </div></header>
      <div className="pane-content">{Object.values(visited).flatMap(entry => entry ? <div
        key={memory.mountKey(side, entry.view)}
        hidden={entry.view !== selection.view} className="pane-view" role="tabpanel">
        {content(side, entry)}
      </div> : [])}</div>
    </section>;
  }
  const work = <ResizableSplitPane left={selectedLeft ? pane("left", selectedLeft) : null} right={selectedRight ? pane("right", selectedRight) : null} ariaLabel="Workspace divider"
    storageKey={`workspace:${account?.id}:${projectId}:panes`} preferredLeftWidth={(preferences?.left_fraction ?? 0.5) * 100}
    onWidthCommit={width => { if (preferences && !save.isPending) save.mutate({ ...preferences, left_fraction: width / 100 }); }}
    className={`pane-split ${!selectedRight ? "pane-single-left" : !selectedLeft ? "pane-single-right" : ""}`} />;
  return <main className="workspace app-shell">
    <header className="global-bar"><strong>Datamodel Workflow</strong>
      <button onClick={() => right ? change("right", null) : change("right", { view: "ontology" })}>{right ? "One side" : "Two sides"}</button>
      {account && <ProjectBranchPicker projectId={projectId} accountId={account.id}
        selectedBranch={branch} onSelect={value => update({ ...search, branch: value })} />}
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
      <button aria-label="Close new thread" onClick={() => setNewThread(null)}>×</button></header>
      <ThreadIntentForm branch={branch} documentIds={newThread} corpusId={corpusId} vocabulary={vocabulary} onCreated={id => {
        setNewThread(null); update({ ...search, thread: id, left, right: { view: "pipeline" } });
      }} /></section>}
    <div className="workspace-body"><ResizableSplitPane left={work}
      right={<ThreadBar projectId={projectId} branch={branch} active={search.thread} onSelect={selectThread} onNew={() => setNewThread([])}
        onCandidateReady={selectCandidate} onReleased={selectRelease}
        onOpenOntology={(pin, event) => ontology("right", pin, event)}
        onReuseResult={ref => reuseResult("right", ref)}
        onOpenReference={(ref, event) => reference("right", ref, event)} onOpenPipeline={(id, runId, event) => pipeline("right", id, runId, event)} />}
      ariaLabel="Thread bar divider" storageKey={`workspace:${account?.id}:${projectId}:threads`}
      preferredLeftWidth={(1 - (preferences?.thread_bar_fraction ?? (search.thread ? 0.4 : 0.25))) * 100}
      onWidthCommit={width => { if (preferences && !save.isPending) save.mutate({ ...preferences, thread_bar_fraction: 1 - width / 100 }); }}
      minLeftWidth={15} maxLeftWidth={85} className="workspace-split" />
    </div>
  </main>;
}
