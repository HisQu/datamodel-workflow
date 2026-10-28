import { commitPatches, proposeChangeSet, readChangeSetHead, type ProposalOutcome, type RdfPatch } from "../../../api/content/changeSetsApi";
import { getItemVersionById } from "../../../api/content/itemsApi";
import type { TermDetails } from "../../../api/content/ontologyApi";
import { toUiError } from "../../../errors/uiError";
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
    atHead.set(module.documentId, (await moduleVersionAt(projectId, head, module.documentId)) ?? module.version);
  }
  await commitPatches(choice.changeSetId, head, patches((module) => atHead.get(module.documentId) ?? module.version));
  return { kind: "proposed", changeSetId: choice.changeSetId };
}

/** The module's version at `commit`; `null` for a module the change set removed, whose commit the server then refuses, saying why. */
async function moduleVersionAt(projectId: string, commit: string, moduleId: string): Promise<string | null> {
  try {
    return parseDocumentVersionRef((await getItemVersionById(projectId, moduleId, commit)).reference)?.version ?? null;
  } catch (caught: unknown) {
    const error = toUiError(caught);
    if (error.kind === "problem" && error.problem.code === "resource_not_found") return null;
    throw caught;
  }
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
