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
        source_revision: typeof row.source_revision === "string" ? row.source_revision : undefined,
      };
      break;
    case "ontology": return {
      view: "ontology",
      branch: typeof row.branch === "string" ? row.branch : undefined,
      release_sha256: typeof row.release_sha256 === "string" ? row.release_sha256 : undefined,
      term_iri: typeof row.term_iri === "string" ? row.term_iri : undefined,
    };
    case "pipeline":
      if (typeof row.recipe_id === "string") return {
        view: "pipeline", recipe_id: row.recipe_id,
        thread_id: typeof row.thread_id === "string" ? row.thread_id : undefined,
      };
      break;
    case "thread":
      if (typeof row.thread_id === "string") return { view: "thread", thread_id: row.thread_id };
  }
}

function selection(value: unknown): Selection | undefined {
  const row = record(value);
  if (!row || typeof row.view !== "string" || !views.has(row.view)) return;
  const selected = target(row.target);
  // Exact source and artifact references are supplied by the API, never inferred
  // from a document's displayed label or a release's manifest identifier.
  const document = record(row.document);
  const reference = document && ["project_id", "corpus_id", "document_id", "revision", "text_sha256"]
    .every(key => typeof document[key] === "string") ? document as Schema["DocumentRef"] : undefined;
  const artifact = record(row.artifact);
  const artifactFields = ["sha256", "kind", "producer_id"] satisfies (keyof Schema["ArtifactRef"])[];
  const output = artifact && artifactFields.every(key => typeof artifact[key] === "string")
    ? artifact as Schema["ArtifactRef"] : undefined;
  return {
    view: row.view as NonNullable<Pane["view"]>, pinned: row.pinned === true,
    target: selected?.view === row.view ? selected : undefined,
    document: reference, artifact: output,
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
  return selected ? { view: selected.view, pin: selected.pinned ? selected.target : null } : null;
}

export function restoredPane(pane: Pane | null | undefined): Selection | undefined {
  return pane ? { view: pane.view ?? "document", target: pane.pin ?? undefined, pinned: !!pane.pin } : undefined;
}

export function moveThread(order: readonly string[], id: string, before: string): string[] {
  if (id === before) return [...order];
  const remaining = order.filter(value => value !== id);
  const index = remaining.indexOf(before);
  remaining.splice(index < 0 ? remaining.length : index, 0, id);
  return remaining;
}
