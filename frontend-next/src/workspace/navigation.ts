import type { components } from "../api/schema.generated";
import type { DocumentIdentity } from "../sources/references";

type Schema = components["schemas"];
export type Pane = Schema["WorkspacePane"];
export type PaneTarget = NonNullable<Pane["pin"]>;
export type Side = "left" | "right";
export type Selection = {
  view: NonNullable<Pane["view"]>;
  target?: PaneTarget;
  pinned?: boolean;
  document?: DocumentIdentity | Schema["DocumentRef"];
  artifact?: Schema["ArtifactRef"];
};
export type WorkspaceSearch = {
  left?: Selection | null;
  right?: Selection | null;
  thread?: string;
  branch?: string;
  language?: string;
};

const views = new Set(["document", "ontology", "pipeline", "thread"]);
function record(value: unknown): Record<string, unknown> | undefined {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? value as Record<string, unknown> : undefined;
}

function target(value: unknown): PaneTarget | undefined {
  const row = record(value);
  if (!row) return;
  switch (row.view) {
    case "document":
      if (typeof row.document_id === "string") return {
        view: "document", document_id: row.document_id,
        corpus_id: typeof row.corpus_id === "string" ? row.corpus_id : undefined,
        source_revision: typeof row.source_revision === "string" ? row.source_revision : undefined,
      };
      break;
    case "ontology": return {
      view: "ontology",
      branch: typeof row.branch === "string" ? row.branch : undefined,
      release_sha256: typeof row.release_sha256 === "string" ? row.release_sha256 : undefined,
      term_iri: typeof row.term_iri === "string" ? row.term_iri : undefined,
      result_reference: artifactReference(row.result_reference),
    };
    case "pipeline": {
      const recipeId = typeof row.recipe_id === "string" && row.recipe_id.trim() ? row.recipe_id : undefined;
      const threadId = typeof row.thread_id === "string" && row.thread_id.trim() ? row.thread_id : undefined;
      const resultReference = artifactReference(row.result_reference);
      if (recipeId || threadId || resultReference) return {
        view: "pipeline", ...(recipeId ? { recipe_id: recipeId } : {}),
        ...(threadId ? { thread_id: threadId } : {}),
        ...(threadId && typeof row.run_id === "string" ? { run_id: row.run_id } : {}),
        ...(resultReference ? { result_reference: resultReference } : {}),
      };
      break;
    }
    case "thread":
      if (typeof row.thread_id === "string" || artifactReference(row.result_reference)) return {
        view: "thread", thread_id: typeof row.thread_id === "string" ? row.thread_id : undefined,
        result_reference: artifactReference(row.result_reference),
      };
  }
}

function artifactReference(value: unknown): Schema["ArtifactRef"] | undefined {
  const row = record(value);
  const fields = ["sha256", "kind", "producer_id"] satisfies (keyof Schema["ArtifactRef"])[];
  return row && fields.every(key => typeof row[key] === "string") ? row as Schema["ArtifactRef"] : undefined;
}

function selection(value: unknown): Selection | undefined {
  const row = record(value);
  if (!row || typeof row.view !== "string" || !views.has(row.view)) return;
  const selected = target(row.target);
  // Exact source and artifact references are supplied by the API, never inferred
  // from a document's displayed label or a release's manifest identifier.
  const document = record(row.document);
  const reference = document && typeof document.corpus_id === "string" && typeof document.document_id === "string"
    ? {
      corpus_id: document.corpus_id, document_id: document.document_id,
      project_id: typeof document.project_id === "string" ? document.project_id : undefined,
      revision: typeof document.revision === "string" ? document.revision : undefined,
      text_sha256: typeof document.text_sha256 === "string" ? document.text_sha256 : undefined,
    } : undefined;
  const output = artifactReference(row.artifact);
  return {
    view: row.view as NonNullable<Pane["view"]>, pinned: row.pinned === true,
    target: selected?.view === row.view ? selected : undefined,
    document: reference, artifact: output ?? (selected?.view === "thread" || selected?.view === "pipeline" ? selected.result_reference ?? undefined : undefined),
  };
}

export function parseWorkspaceSearch(value: Record<string, unknown>): WorkspaceSearch {
  return {
    left: value.left === null ? null : selection(value.left),
    right: value.right === null ? null : selection(value.right),
    thread: typeof value.thread === "string" ? value.thread : undefined,
    branch: typeof value.branch === "string" ? value.branch : undefined,
    language: typeof value.language === "string" ? value.language : undefined,
  };
}

export function opposite(side: Side): Side { return side === "left" ? "right" : "left"; }

export function openPane(search: WorkspaceSearch, side: Side, next: Selection): WorkspaceSearch {
  return { ...search, [side]: next };
}

export function storedPane(selected: Selection | null | undefined): Pane | null {
  if (!selected) return null;
  const pin = selected.view === "pipeline" && selected.artifact
    ? { ...(selected.target?.view === "pipeline" ? selected.target : {}), view: "pipeline" as const, result_reference: selected.artifact }
    : selected.target;
  return { view: selected.view, pin: selected.pinned ? pin : null };
}

export function restoredPane(pane: Pane | null | undefined): Selection | undefined {
  return pane ? { view: pane.view ?? "document", target: pane.pin ?? undefined, pinned: !!pane.pin,
    artifact: pane.pin?.view === "thread" || pane.pin?.view === "pipeline" ? pane.pin.result_reference ?? undefined : undefined } : undefined;
}

export function moveThread(order: readonly string[], id: string, before: string): string[] {
  if (id === before) return [...order];
  const remaining = order.filter(value => value !== id);
  const index = remaining.indexOf(before);
  remaining.splice(index < 0 ? remaining.length : index, 0, id);
  return remaining;
}
