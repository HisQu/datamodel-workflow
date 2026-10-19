import {
  commitPatches,
  itemReferenceAt,
  proposeChangeSet,
  readChangeSetHead,
  type RdfPatch,
} from "../../../api/content/changeSetsApi";
import type { TermDetails } from "../../../api/content/ontologyApi";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { patchOfTermEdit, targetModuleOf, type TermEdit } from "./termPatches";

/** Where a proposal goes: a new change set, or one the user already has open. */
export type ChangeSetChoice =
  | { readonly kind: "new"; readonly title: string }
  | { readonly kind: "existing"; readonly changeSetId: string };

/**
 * Propose `edit` as a triple patch of the module it belongs in; returns the change set's
 * ID, for its review. A new change set takes the patch on the module version shown; an
 * existing one on the module version at its head, so earlier edits there stay.
 */
export async function proposeTermEdit(
  projectId: string,
  details: TermDetails,
  edit: TermEdit,
  choice: ChangeSetChoice,
): Promise<string> {
  const shownModule = parseDocumentVersionRef(targetModuleOf(details, edit));
  if (shownModule === null) {
    throw new Error("The server named a module without an exact version.");
  }
  const patch = (basedOn: string): RdfPatch => ({
    itemId: shownModule.documentId,
    basedOn,
    ...patchOfTermEdit(details.term.iri, edit),
  });
  if (choice.kind === "new") {
    return proposeChangeSet(projectId, choice.title, [patch(shownModule.version)]);
  }
  const head = await readChangeSetHead(choice.changeSetId);
  const atHead = await itemReferenceAt(projectId, head, shownModule.documentId);
  // A module the change set removed is not found at its head; the server then says why.
  const basedOn = (atHead === null ? null : parseDocumentVersionRef(atHead)?.version) ?? shownModule.version;
  await commitPatches(choice.changeSetId, head, [patch(basedOn)]);
  return choice.changeSetId;
}
