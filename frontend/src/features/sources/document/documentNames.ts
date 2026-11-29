import type { SourceDocument } from "../../../api/content/sourcesApi";

/** A document as people know it: its title, if the import gave one, else its key (such as `V12/0003`). */
export function documentDisplayName(document: Pick<SourceDocument, "key" | "metadata">): string {
  return document.metadata["title"]?.trim() || document.key;
}
