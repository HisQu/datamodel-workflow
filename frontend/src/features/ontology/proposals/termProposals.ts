import {
  commitPatches,
  itemReferenceAt,
  proposeChangeSet,
  readChangeSetHead,
  type ProposalOutcome,
  type RdfPatch,
} from "../../../api/content/changeSetsApi";
import type { TermDetails } from "../../../api/content/ontologyApi";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import type { ChangeSetChoice } from "../../changeSets/changeSetChoice";
import { patchOfTermEdit, targetModuleOf, type TermEdit } from "./termPatches";

/**
 * Propose `edit` as a triple patch of the module it belongs in; the outcome names the change
 * set, for its review, or says the model already states it. A new change set takes the
 * patch on the module version shown; an existing one on the module version at its head, so
 * earlier edits there stay.
 */
export async function proposeTermEdit(
  projectId: string,
  details: TermDetails,
  edit: TermEdit,
  choice: ChangeSetChoice,
  ownModules: ReadonlySet<string>,
): Promise<ProposalOutcome> {
  const target = targetModuleOf(details, edit, ownModules);
  if (target === null) {
    throw new Error("Only an inherited module holds this statement; the project can't change it.");
  }
  const shownModule = parseDocumentVersionRef(target);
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
  return { kind: "proposed", changeSetId: choice.changeSetId };
}
