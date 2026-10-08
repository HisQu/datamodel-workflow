import { Suspense, lazy, useState } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth/AuthContext";
import { useOntologyBranch } from "../ontologyBranch/OntologyBranchContext";
import useBackendClient, { requireData } from "../api/useBackendClient";
import DrawerTopBar from "../components/drawer/DrawerTopBar";
import ResizableSplitPane from "../components/ui/ResizableSplitPane";
import LoginForm from "../components/auth/LoginForm";
import DocumentSidebar from "./DocumentSidebar";
import RelatedThreads from "./RelatedThreads";
import DocumentWorkspace from "../documents/DocumentWorkspace";
import type { DocumentIdentity } from "../documents/DocumentWorkspace";
import type { components } from "../threads/api.generated";
import { parseArtifactRef } from "../types/artifactRef";
import { appViewUpdates, hasRecordNavigation, parseAppView } from "../navigation/appViews";
import "./application.css";

const OntologyViewerPage = lazy(() => import("../components/ontology/viewer/OntologyViewerPage"));
const PipelinesWorkspace = lazy(() => import("../components/pipelines/PipelinesWorkspace"));
const ThreadWorkspace = lazy(() => import("../discussions/ThreadWorkspace"));
const CorpusWorkspace = lazy(() => import("../components/source/CorpusWorkspace"));
const Profile = lazy(() => import("../components/auth/Profile"));
const RecordedResultView = lazy(() => import("../results/RecordedResultView"));

/** The familiar viewer shell owns navigation; each view owns its data and commands. */
export default function ApplicationWorkspace() {
  const { isAuthenticated, authInitialized, userId } = useAuth();
  if (!authInitialized) return <p role="status">Loading…</p>;
  if (!isAuthenticated) return <LoginForm />;
  return <OwnedWorkspace key={userId ?? "account-loading"} />;
}

function OwnedWorkspace() {
  const { t, i18n } = useTranslation();
  const { userId } = useAuth();
  const { activeBranch } = useOntologyBranch();
  const api = useBackendClient();
  const [params, setParams] = useSearchParams();
  const { pathname } = useLocation();
  const [drawerOpen, setDrawerOpen] = useState(true);
  const view = parseAppView(params.get("view"));
  const showDrawer = hasRecordNavigation(view);
  const documentId = params.get("document_id") ?? params.get("rid") ?? params.get("source_document") ?? undefined;
  const threadId = params.get("thread") ?? undefined;
  const selectedResult = parseArtifactRef(params.get("result"));
  const resultSeed = parseArtifactRef(params.get("seed"));
  const modelAuthority = parseArtifactRef(params.get("authority"));
  const releaseId = params.get("release") ?? undefined;
  const release = useQuery({ queryKey: ["selected-release", userId, activeBranch, releaseId], enabled: !!releaseId,
    queryFn: async ({ signal }) => {
      const selected = requireData(await api.GET("/api/threads/extraction-releases/{release_sha256}", {
        params: { path: { release_sha256: releaseId! } }, signal,
      }));
      if (selected.release.release_sha256 !== releaseId) throw new Error("The release differs from the selection.");
      return selected;
    } });
  const projectId = params.get("project") ?? process.env.REACT_APP_PROJECT_ID ?? "rg";
  const project = useQuery({ queryKey: ["project-settings", userId, projectId], queryFn: async ({ signal }) =>
    requireData(await api.GET("/api/projects/{project_id}/settings", { params: { path: { project_id: projectId } }, signal })) });
  const corpusId = params.get("corpus_id") ?? project.data?.config.corpus_id;
  const presentation = project.data?.config.corpus_presentation;
  const vocabulary = presentation?.locales?.[i18n.language] ?? presentation?.locales?.[presentation.default_locale ?? "en"];
  const reference: DocumentIdentity | undefined = documentId && corpusId ? {
    document_id: documentId, corpus_id: corpusId, revision: params.get("source_revision") ?? undefined,
    text_sha256: params.get("source_hash") ?? undefined, project_id: params.get("source_project") ?? undefined,
  } : undefined;
  function update(changes: Record<string, string | null | undefined>) {
    setParams(previous => {
      const next = new URLSearchParams(previous);
      Object.entries(changes).forEach(([key, value]) => { if (value == null) next.delete(key); else next.set(key, value); });
      return next;
    });
  }
  function selectDocument(document: DocumentIdentity) {
    update({ ...appViewUpdates("regest"), document_id: document.document_id, corpus_id: document.corpus_id,
      source_revision: document.revision, source_hash: document.text_sha256, source_project: document.project_id,
      rid: null, source_document: null, result: null, seed: null });
  }
  function openDocument(target: string | components["schemas"]["DocumentRef"]) {
    selectDocument(typeof target === "string" ? { document_id: target, corpus_id: project.data?.config.corpus_id ?? corpusId ?? "" } : target);
  }
  function openThread(id?: string, sourceId = documentId, create = false) {
    update({ ...appViewUpdates("threads"), thread: id, thread_document: sourceId, new_thread: create ? "1" : null, result: null, seed: null });
  }
  function openPipeline(id = threadId) {
    update({ ...appViewUpdates("pipelines"), thread: id, new_thread: null, result: null, seed: null });
  }
  function openResult(result: components["schemas"]["ArtifactRef"]) {
    update({ ...appViewUpdates("threads"), result: JSON.stringify(result), seed: null, new_thread: null });
  }
  function reuseResult(result: components["schemas"]["ArtifactRef"]) {
    update({ ...appViewUpdates("pipelines"), seed: JSON.stringify(result), result: null, thread: null, new_thread: null });
  }
  function openOntologyLabel(label: string) {
    update({ ...appViewUpdates("ontology"), ontology_display: "structured", ontology_annotation_label: label,
      ontology_entity_iri: null, result: null, seed: null });
  }
  function selectCandidate(candidate: components["schemas"]["ReleasePreparationView"]) {
    update({ authority: JSON.stringify(candidate.result_reference), release: null });
  }
  function selectRelease(selected: components["schemas"]["ExtractionReleaseView"]) {
    update({ release: selected.release.release_sha256, authority: null });
  }
  const document = <DocumentWorkspace reference={reference} branch={activeBranch} vocabulary={vocabulary}
    onOpenResult={openResult} onOpenDocument={openDocument} onOpenOntologyLabel={openOntologyLabel}
    onNewThread={id => openThread(undefined, id, true)} />;
  const ontology = <OntologyViewerPage
    versionFromUrl={params.get("ontology_viewer_version") ?? ""}
    displayModeFromUrl={params.get("ontology_display")}
    entityTypeFromUrl={params.get("ontology_entity_type")}
    selectedEntityIriFromUrl={params.get("ontology_entity_iri")}
    fileIdFromUrl={params.get("ontology_file")}
    annotationLabelFromUrl={params.get("ontology_annotation_label")}
    onViewerParamsChange={update} />;
  function renderWorkArea() {
    if (pathname === "/app/profile") return <Profile embedded backPath="/app" />;
    if (view === "ontology") return ontology;
    if (project.isPending) return <p className="p-4" role="status">{t("common.loading")}</p>;
    if (project.error) return null;
    const invalidLink = params.has("result") && !selectedResult ? "recorded result"
      : params.has("seed") && !resultSeed ? "workflow input"
      : params.has("authority") && !modelAuthority ? "model authority" : undefined;
    if (invalidLink) return <p role="alert" className="app-error-text p-4">Invalid {invalidLink} link.</p>;
    switch (view) {
      case "split":
        return <ResizableSplitPane left={document} right={ontology} ariaLabel={t("app.splitView")}
          storageKey={`document-ontology:${userId}:${activeBranch}`} />;
      case "pipelines":
        if (releaseId && (release.isPending || release.error))
          return <p className="p-4" role="status">Load the selected release before preparing a pipeline.</p>;
        return <PipelinesWorkspace threadId={threadId} documentIds={documentId ? [documentId] : []}
          resultSeed={resultSeed} modelAuthority={modelAuthority} release={release.data}
          onOpenThread={id => openThread(id)} onOpenDocument={openDocument} onOpenResult={openResult} />;
      case "threads":
        if (selectedResult) return <RecordedResultView reference={selectedResult} branch={activeBranch}
          onReuse={reuseResult} onOpenDocument={openDocument} onOpenOntologyLabel={openOntologyLabel} />;
        return <ThreadWorkspace projectId={projectId} branch={activeBranch} threadId={threadId}
          initiallyCreating={params.get("new_thread") === "1"}
          selectedDocumentId={params.get("thread_document") ?? documentId ?? null}
          onSelectThread={id => openThread(id)} onOpenDocument={openDocument}
          onOpenPipeline={openPipeline} onOpenResult={openResult} onCandidateReady={selectCandidate} onReleased={selectRelease} />;
      case "sources":
        return <CorpusWorkspace selectedDocumentId={
          (!params.has("corpus_id") || corpusId === project.data?.config.corpus_id)
          && (!params.has("source_project") || params.get("source_project") === projectId) ? documentId ?? null : null}
          onSelectDocument={id => update({ document_id: id, corpus_id: project.data?.config.corpus_id,
            rid: null, source_document: null, source_revision: null, source_hash: null, source_project: null })}
          onOpenThread={(id, selected, create) => openThread(selected ?? undefined, id, create)} />;
      default:
        return <div className="application-document-workspace">{document}
          {documentId && <RelatedThreads documentId={documentId} branch={activeBranch} activeId={threadId}
            onSelect={id => openThread(id)} onNew={() => openThread(undefined, documentId, true)} />}
        </div>;
    }
  }
  return <div className="app-shell">
    <DrawerTopBar open={drawerOpen} onOpenDrawer={() => setDrawerOpen(true)} appView={view}
      showRecordNavigation={showDrawer} t={t} onAppViewChange={next => update(appViewUpdates(next))} />
    {showDrawer && drawerOpen && <>
      <button className="app-record-sidebar-backdrop" type="button" onClick={() => setDrawerOpen(false)} aria-label={t("common.close")} />
      <DocumentSidebar selectedId={documentId} onSelect={selectDocument} onClose={() => setDrawerOpen(false)} onPipeline={() => openPipeline()} />
    </>}
    <main className={`app-workspace-main ${showDrawer && drawerOpen ? "app-workspace-main-with-drawer" : ""}`}>
      <Suspense fallback={<p className="p-4" role="status">{t("common.loading")}</p>}>
        <div className="application-content">
          {project.error && <p role="alert" className="app-error-text p-4">{project.error.message}</p>}
          {release.error && <p role="alert" className="app-error-text p-4">{release.error.message}</p>}
          {renderWorkArea()}
        </div>
      </Suspense>
    </main>
  </div>;
}
