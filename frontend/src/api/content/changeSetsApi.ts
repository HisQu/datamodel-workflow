import type { ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readArray, readInteger, readNullableString, readObject, readString } from "../http/jsonDecoding";
import { firstCharacters } from "../../shared/formatting/firstCharacters";
import { readChangeSetSummary, type ChangeSetState, type ChangeSetSummary } from "./reviewDecoders";

/**
 * Change sets of the project content (`docs/components/content.md` D-5, D-17): open one
 * with edits, or commit more edits on the head the user saw. The web app proposes triple
 * patches to RDF items and whole process items; every edit of an existing item names the
 * version it was made on.
 */

/** Triples to add to and remove from one ontology module, as Turtle. */
export interface RdfPatch {
  readonly itemId: string;
  /** The module version (blob ID) the patch was made on. */
  readonly basedOn: string;
  readonly addTurtle: string;
  readonly removeTurtle: string;
}

const PAGE_SIZE = 100;

/** One edit that patches an ontology module's triples, for a commit. */
export function rdfPatchEdit(patch: RdfPatch): ApiSchema<"PatchRdfItemBody"> {
  return {
    operation: "patch_rdf",
    kind: "ontology_module",
    item_id: patch.itemId,
    based_on: patch.basedOn,
    add_turtle: patch.addTurtle,
    remove_turtle: patch.removeTurtle,
  };
}

/** The head the answered write itself left: the view's `head` is read after its checks and may be a later commit's. */
const readWrittenHead = (body: unknown): string | null =>
  readNullableString(readObject(body, "change set view"), "written_head");

const readChangeSetId = (body: unknown): string =>
  readString(readObject(readObject(body, "change set view")["change_set"], "change set"), "change_set_id");

/** One edit of a commit: create, replace, patch, remove or derive an item (D-8 to D-10, ADR-0037
 * D7), or a Workflow's edit with the copies made while editing it (WD-1+3 D-8b). */
export type ItemEdit = ApiSchema<"ChangeSetEditBody">;

/** What a proposal did: opened a change set, or found that every edit would store what the
 * latest version holds, so none opened. */
export type ProposalOutcome =
  | { readonly kind: "proposed"; readonly changeSetId: string; readonly writtenHead: string | null }
  | { readonly kind: "nothingToChange" };

const readProposalOutcome = (body: unknown): ProposalOutcome =>
  readObject(body, "proposal")["outcome"] ===
  ("nothing_to_change" satisfies ApiSchema<"NothingToChangeBody">["outcome"])
    ? { kind: "nothingToChange" }
    : { kind: "proposed", changeSetId: readChangeSetId(body), writtenHead: readWrittenHead(body) };

/** The longest title the server takes: `title.maxLength` of `ChangeSetProposalBody` (a test holds them equal). */
export const CHANGE_SET_TITLE_MAX_LENGTH = 200;

/** A title as it is proposed, and as a form shows it before: cut to the server's limit. */
export function fitChangeSetTitle(title: string): string {
  return firstCharacters(title, CHANGE_SET_TITLE_MAX_LENGTH);
}

/**
 * Open a change set with the edits as its first commit, unless they change nothing; its title, which may name an item
 * by a whole question, is cut to the server's limit. A new
 * Workflow under a name a current one holds saves as its next version where its edit says so
 * (`intent`; `exact_items` is a seed loader's, never the app's). With `retryKey`, a proposal
 * sent again, such as after a lost response, finds the change set the first one opened.
 */
export function proposeItemEdits(
  projectId: string,
  title: string,
  edits: readonly ItemEdit[],
  retryKey?: string,
): Promise<ProposalOutcome> {
  return requestJson({
    method: "POST",
    path: `/projects/${encodeURIComponent(projectId)}/content/change-sets`,
    body: jsonBody({
      title: fitChangeSetTitle(title),
      description: "",
      edits: [...edits],
      exact_items: false,
      process_checks: "as_touched",
      client_key: retryKey ?? null,
    } satisfies ApiSchema<"ChangeSetProposalBody">),
    decodeResponse: readProposalOutcome,
  });
}

/** Commit the edits on `expectedHead`, and the head this commit left; a head that moved is refused. */
export function commitItemEdits(
  changeSetId: string,
  expectedHead: string,
  edits: readonly ItemEdit[],
): Promise<string | null> {
  return requestJson({
    method: "POST",
    path: `/content/change-sets/${encodeURIComponent(changeSetId)}/commits`,
    body: jsonBody({
      expected_head: expectedHead,
      edits: [...edits],
      exact_items: false,
    } satisfies ApiSchema<"ChangeSetCommitBody">),
    decodeResponse: readWrittenHead,
  });
}

/** The items that still run an older version of what a change set changes, read on its `head` (#282), and the edits
 * that move them, with the Workflows that run them; the review commits those on that head (`commitItemEdits`). */
export interface ChangeSetDependents {
  readonly head: string;
  readonly names: readonly string[];
  readonly edits: readonly ItemEdit[];
}

/** What moving the dependents would move on the change set's head. */
export function readChangeSetDependents(changeSetId: string, signal?: AbortSignal): Promise<ChangeSetDependents> {
  return requestJson({
    method: "GET",
    path: `/content/change-sets/${encodeURIComponent(changeSetId)}/dependents`,
    signal,
    decodeResponse: (body) => {
      const read = readObject(body, "change set dependents");
      return {
        head: readString(read, "head"),
        names: readArray(read["moves"], "dependent moves", (move) =>
          readString(readObject(move, "dependent move"), "name"),
        ),
        edits: readArray(read["edits"], "dependent edits", readReplaceEdit),
      };
    },
  });
}

/** A whole-item replacement the server planned, passed back to it unchanged: its content is not read here. */
function readReplaceEdit(value: unknown): ItemEdit {
  const edit = readObject(value, "dependent edit");
  const content = readObject(edit["content"], "dependent edit content") as ApiSchema<"ReplaceItemBody">["content"];
  return {
    operation: "replace",
    item_id: readString(edit, "item_id"),
    based_on: readNullableString(edit, "based_on"),
    content,
  };
}

/** The commit a change set's edits apply to now. */
export function readChangeSetHead(changeSetId: string, signal?: AbortSignal): Promise<string> {
  return requestJson({
    method: "GET",
    path: `/content/change-sets/${encodeURIComponent(changeSetId)}`,
    signal,
    decodeResponse: (body) => readString(readObject(body, "change set view"), "head"),
  });
}

/** One change set by its ID, in whatever state and project it is. */
export function readChangeSet(changeSetId: string, signal?: AbortSignal): Promise<ChangeSetSummary> {
  return requestJson({
    method: "GET",
    path: `/content/change-sets/${encodeURIComponent(changeSetId)}`,
    signal,
    decodeResponse: (body) => readChangeSetSummary(readObject(body, "change set view")["change_set"]),
  });
}

/** A change set's head, and the item versions its own edits made there. */
export interface ChangeSetEdits {
  readonly head: string;
  /** The `VersionRef` each item it adds or changes has at its head. */
  readonly edited: ReadonlySet<string>;
}

/** What a change set edits (`readChangeSetHead` with its items): not what its base holds. */
export function readChangeSetEdits(changeSetId: string, signal?: AbortSignal): Promise<ChangeSetEdits> {
  return requestJson({
    method: "GET",
    path: `/content/change-sets/${encodeURIComponent(changeSetId)}`,
    signal,
    decodeResponse: (body) => {
      const view = readObject(body, "change set view");
      const versions = readArray(view["items"], "change set items", (item) =>
        readNullableString(readObject(item, "change set item"), "new"),
      );
      return { head: readString(view, "head"), edited: new Set(versions.filter((version) => version !== null)) };
    },
  });
}

/** The project's change sets in one state, newest first. */
export function listChangeSets(
  projectId: string,
  state: ChangeSetState,
  signal?: AbortSignal,
): Promise<readonly ChangeSetSummary[]> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/change-sets`, { state }),
    signal,
    decodeResponse: (body) => readArray(body, "change sets", readChangeSetSummary),
  });
}

/** The `VersionRef` an item has at one commit of the project content (`null`: the latest), or `null`. */
export async function itemReferenceAt(
  projectId: string,
  commit: string | null,
  itemId: string,
  signal?: AbortSignal,
): Promise<string | null> {
  for (let offset = 0; ; offset += PAGE_SIZE) {
    const page = await requestJson({
      method: "GET",
      path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/items`, {
        version: commit,
        offset,
        limit: PAGE_SIZE,
      }),
      signal,
      decodeResponse: (body) => {
        const listing = readObject(body, "item listing");
        return {
          total: readInteger(listing, "total_item_count"),
          items: readArray(listing["items"], "items", (item) => {
            const entry = readObject(item, "item");
            return { itemId: readString(entry, "item_id"), reference: readString(entry, "reference") };
          }),
        };
      },
    });
    const found = page.items.find((item) => item.itemId === itemId);
    if (found !== undefined) {
      return found.reference;
    }
    if (offset + PAGE_SIZE >= page.total) {
      return null;
    }
  }
}
