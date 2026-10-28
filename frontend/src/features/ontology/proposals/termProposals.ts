import {
  commitPatches,
  itemReferenceAt,
  proposeChangeSet,
  readChangeSetHead,
  type ProposalOutcome,
  type RdfPatch,
} from "../../../api/content/changeSetsApi";
import type { TermDetails } from "../../../api/content/ontologyApi";
import { parseDocumentVersionRef, type DocumentVersionRef } from "../../../shared/references/contentReferences";
import type { ChangeSetChoice } from "../../changeSets/changeSetChoice";
import { patchOfTermEdit, targetModuleOf, type TermEdit, type TriplePatch } from "./termPatches";

/**
 * Propose `edits` of one term in one commit, as one triple patch per module they belong in;
 * the outcome names the change set, for its review, or says the model already states them.
 * A new change set takes each patch on the module version shown; an existing one on the
 * module version at its head, so earlier edits there stay.
 */
export async function proposeTermEdits(
  projectId: string,
  details: TermDetails,
  edits: readonly TermEdit[],
  choice: ChangeSetChoice,
  ownModules: ReadonlySet<string>,
): Promise<ProposalOutcome> {
  const byModule = patchesByModule(details, edits, ownModules);
  const patches = (basedOn: (module: DocumentVersionRef) => string): RdfPatch[] =>
    [...byModule].map(([, { module, patch }]) => ({ itemId: module.documentId, basedOn: basedOn(module), ...patch }));
  if (choice.kind === "new") {
    return proposeChangeSet(projectId, choice.title, patches((module) => module.version));
  }
  const head = await readChangeSetHead(choice.changeSetId);
  const atHead = new Map<string, string>();
  for (const { module } of byModule.values()) {
    const reference = await itemReferenceAt(projectId, head, module.documentId);
    // A module the change set removed is not found at its head; the server then says why.
    atHead.set(module.documentId, (reference === null ? null : parseDocumentVersionRef(reference)?.version) ?? module.version);
  }
  await commitPatches(choice.changeSetId, head, patches((module) => atHead.get(module.documentId) ?? module.version));
  return { kind: "proposed", changeSetId: choice.changeSetId };
}

/** Each module's edits as one patch, its triples in the order of the edits. */
function patchesByModule(
  details: TermDetails,
  edits: readonly TermEdit[],
  ownModules: ReadonlySet<string>,
): Map<string, { readonly module: DocumentVersionRef; readonly patch: TriplePatch }> {
  const byModule = new Map<string, { readonly module: DocumentVersionRef; readonly patch: TriplePatch }>();
  for (const edit of edits) {
    const target = targetModuleOf(details, edit, ownModules);
    if (target === null) {
      throw new Error("Only an inherited module holds this statement; the project can't change it.");
    }
    const module = parseDocumentVersionRef(target);
    if (module === null) {
      throw new Error("The server named a module without an exact version.");
    }
    const patch = patchOfTermEdit(details.term.iri, edit);
    const earlier = byModule.get(target)?.patch;
    byModule.set(target, {
      module,
      patch: earlier === undefined ? patch : { addTurtle: earlier.addTurtle + patch.addTurtle, removeTurtle: earlier.removeTurtle + patch.removeTurtle },
    });
  }
  return byModule;
}
