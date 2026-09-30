import { ThreadTask } from "../threads/types";

export type AppView = "regest" | "ontology" | "split" | "threads" | "sources" | "pipelines";

export const APP_VIEWS: ReadonlyArray<{ view: AppView; labelKey: string }> = [
  { view: "regest", labelKey: "app.regestView" },
  { view: "split", labelKey: "app.splitView" },
  { view: "ontology", labelKey: "app.ontologyView" },
  { view: "threads", labelKey: "threads.view" },
  { view: "sources", labelKey: "corpus.sources" },
  { view: "pipelines", labelKey: "pipelines.title" },
];

export function parseAppView(value: string | null): AppView {
  return APP_VIEWS.find(option => option.view === value)?.view ?? "regest";
}

export function appViewUpdates(nextView: AppView): Record<string, string | null> {
  return {
    view: nextView === "regest" ? null : nextView,
    dialog: null,
    ner_version: null,
    ontology_version: null,
    batch: null,
    new_thread_task: null,
  };
}

export function annotationBatchViewUpdates(): Record<string, string | null> {
  return { ...appViewUpdates("threads"), thread_document: null,
    thread: null, new_thread: null, batch: "1" };
}

export function threadViewUpdates(
  documentId: string | null,
  threadId: string | null = null,
  create = false,
  task?: ThreadTask
): Record<string, string | null> {
  return {
    ...appViewUpdates("threads"),
    thread_document: documentId,
    thread: threadId,
    new_thread: create ? "1" : null,
    new_thread_task: create ? task ?? null : null,
  };
}

export function legacyGenerationViewUpdates(dialog: string | null, documentId: string | null) {
  if (!documentId) return null;
  if (dialog === "ner-generate") return threadViewUpdates(documentId, null, true, "annotation");
  if (dialog === "ontology-generate") return threadViewUpdates(documentId, null, true, "datamodel");
  return null;
}

export function sourceThreadViewUpdates(documentId: string, threadId: string | null = null, create = false): Record<string, string | null> {
  return { ...threadViewUpdates(documentId, threadId, create), source_document: documentId };
}

export function linkedDocumentViewUpdates(documentId: string): Record<string, string | null> {
  return { ...appViewUpdates("sources"), source_document: documentId };
}

export function hasRecordNavigation(view: AppView): boolean {
  return view === "regest" || view === "split" || view === "ontology";
}
