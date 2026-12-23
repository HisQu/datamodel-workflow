import type { ItemChange } from "../../../api/content/reviewDecoders";

/**
 * The versions a change is read between: the one it replaces, or for a library copy the library
 * version it changes (D7), and the one it proposes.
 */
export function comparedVersions(item: ItemChange): {
  readonly oldReference: string | null;
  readonly newReference: string | null;
} {
  return { oldReference: item.oldReference ?? item.librarySource, newReference: item.newReference };
}
