import { readAuthoredItem } from "../../../../api/content/authoring/processAuthoringApi";
import type { ArtifactContent } from "../../../../api/content/authoring/processContentDecoders";
import { itemReferenceAt } from "../../../../api/content/changeSetsApi";
import { artifactDefinitions, BINDINGS_SCHEMA, readItemListing } from "../../../../api/content/processItemsApi";
import { isJsonObject } from "../../../../api/http/jsonDecoding";
import type { CommitBuilder } from "../../../changeSets";
import { itemEditAt } from "../../../processAuthoring";

/** The role a project binds its document view to (PG-5, document-view.md DV-2). */
const ABOX_VIEW_ROLE = "abox_view";
const ABOX_VIEW_SCHEMA = "dmw-abox-view/1";

/** A project artifact that can be the document view: one of schema `dmw-abox-view/1`. */
export interface EligibleView {
  readonly itemId: string;
  readonly name: string;
}

/**
 * What the Document view setting shows (DV-2): the view the project binds now (`null`: the generic
 * view), the artifacts it may bind, and its bindings artifact, which the choice writes (`null`: it
 * has none yet).
 */
export interface DocumentViewChoice {
  readonly bound: string | null;
  readonly views: readonly EligibleView[];
  readonly bindings: string | null;
}

/** The project's latest content read for the setting: its artifacts, by schema. */
export async function readDocumentViewChoice(projectId: string, signal: AbortSignal): Promise<DocumentViewChoice> {
  const artifacts = [...(await readItemListing(projectId, signal)).entries()].filter(([, item]) => item.kind === "artifact");
  const names = new Map(artifacts.map(([itemId, item]) => [item.reference, { itemId, name: item.name }] as const));
  const views: EligibleView[] = [];
  let bindings: string | null = null;
  let bound: string | null = null;
  for await (const [reference, definition] of artifactDefinitions([...names.keys()], signal)) {
    const listed = names.get(reference);
    if (listed === undefined || definition === null) continue;
    if (definition["schema"] === ABOX_VIEW_SCHEMA) views.push(listed);
    if (definition["schema"] === BINDINGS_SCHEMA) {
      bindings = listed.itemId;
      const roles = isJsonObject(definition["content"]) ? definition["content"]["roles"] : null;
      const target = isJsonObject(roles) ? roles[ABOX_VIEW_ROLE] : null;
      bound = typeof target === "string" ? target : null;
    }
  }
  return { bound, views, bindings };
}

/**
 * The bindings with `view` bound to the document view role, or the role cleared for `null` (the
 * generic view); every other binding kept as it is. Without bindings, a project's first.
 */
export function withDocumentView(bindings: ArtifactContent | null, view: string | null, name: string): ArtifactContent {
  const stored = bindings ?? { kind: "artifact", name, media_type: "application/json", schema: BINDINGS_SCHEMA, derived_from: [], content: { module: "project" } };
  const content = isJsonObject(stored.content) ? stored.content : {};
  const { [ABOX_VIEW_ROLE]: _previous, ...roles } = isJsonObject(content["roles"]) ? content["roles"] : {};
  return { ...stored, content: { ...content, roles: view === null ? roles : { ...roles, [ABOX_VIEW_ROLE]: view } } };
}

/**
 * The commit that binds `view` (DV-2), built on the change set's head: the bindings item there,
 * replaced, or created as `bindingsId` where the project has none. Saved through the ordinary
 * change set, it is reviewed and merged like any edit; nothing else stores the choice.
 */
export function documentViewCommit(projectId: string, bindingsId: string, view: string | null, name: string): CommitBuilder {
  return async (head) => {
    const reference = await itemReferenceAt(projectId, head, bindingsId);
    if (reference === null && view === null) return [];
    const stored = reference === null ? null : (await readAuthoredItem(reference)).content;
    const bindings = stored?.kind === "artifact" ? stored.definition : null;
    const target = reference === null ? { itemId: bindingsId, base: null } : { itemId: bindingsId, base: reference, derivation: null };
    return [await itemEditAt(projectId, head, target, withDocumentView(bindings, view, name))];
  };
}
