import { appPaths } from "../../../shared/routing/appPaths";
import { parseResultKey } from "../../../shared/references/threadReferences";

/** The page of a recorded result, by its key (`<thread>#<n>`, `/r<k>` for a revision); the server only serves valid keys. */
export function proposalPath(source: string) {
  const key = parseResultKey(source);
  if (key === null) throw new Error(`Not a result key: ${source}`);
  const path = appPaths.extraction(key.entry.threadId, key.entry.number);
  return key.revision === 0 ? path : `${path}?revision=${String(key.revision)}`;
}
