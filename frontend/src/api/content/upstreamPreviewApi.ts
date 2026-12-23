import { type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
import { readArray, readBoolean, readInteger, readNullableString, readObject, readString } from "../http/jsonDecoding";
import { readFindingItem, readTermChange, type FindingItem, type TermChange } from "./conflictCheckDecoders";
import { readStringList } from "./contentDecoders";
import { readDocumentViewBlock, type DocumentViewBlock } from "./mergeBlockDecoders";
import { ontologyPath } from "./ontologyApi";
import { readModuleUpdate, type ModuleUpdate } from "./reviewDecoders";

/** An item an import would leave naming terms it removes; per term, its new name where it is renamed. */
export interface BrokenItem {
  readonly item: FindingItem;
  readonly terms: readonly string[];
  readonly renamedTo: readonly (string | null)[];
}

/** What importing a version would change, break and be refused for (#289), read as its review would read it. */
export type UpstreamPreview =
  | { readonly current: true }
  | {
      readonly current: false;
      readonly commit: string;
      readonly moduleUpdates: readonly ModuleUpdate[];
      readonly termChanges: readonly TermChange[];
      readonly broken: readonly BrokenItem[];
      /** Items it leaves as they are that use a term whose meaning it changes otherwise: its review lists them. */
      readonly otherUses: number;
      /** What its merge would refuse in the project's document view. */
      readonly documentView: readonly DocumentViewBlock[];
    };

function readBrokenItem(value: unknown): BrokenItem {
  const broken = readObject(value, "broken item");
  return {
    item: readFindingItem(broken["item"]),
    terms: readStringList(broken, "terms"),
    renamedTo: readArray(broken["renamed_to"], "new names", (name) => readNullableString({ name }, "name")),
  };
}

function readUpstreamPreview(body: unknown): UpstreamPreview {
  const preview = readObject(body, "import preview");
  if (readBoolean(preview, "current")) return { current: true };
  return {
    current: false,
    commit: readString(preview, "commit"),
    moduleUpdates: readArray(preview["module_updates"], "module updates", readModuleUpdate),
    termChanges: readArray(preview["term_changes"], "term changes", readTermChange),
    broken: readArray(preview["broken"], "broken items", readBrokenItem),
    otherUses: readInteger(preview, "other_uses"),
    documentView: readArray(preview["document_view"], "document view blocks", readDocumentViewBlock),
  };
}

/** A dry run of the import of the version the line `named` names at the model version `commit`, the line's read with `preview`: nothing is proposed. */
export function previewUpstreamImport(
  projectId: string,
  commit: string,
  named: string,
  signal?: AbortSignal,
): Promise<UpstreamPreview> {
  return requestJson({
    method: "POST",
    path: withQuery(ontologyPath(projectId, "upstream-version"), { version: commit, preview: "true" }),
    body: jsonBody({ named } satisfies ApiSchema<"UpstreamVersionLineBody">),
    signal,
    decodeResponse: (body) => readUpstreamPreview(readObject(body, "upstream version")["preview"]),
  });
}
