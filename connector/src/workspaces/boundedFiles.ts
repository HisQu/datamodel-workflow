import fs from "node:fs";

import type { WorkspaceBoundary } from "./workspaceBoundary.js";

/** Why a file is not read: outside its folder (links resolved), missing, not a regular file, or over the limit. */
export type BoundedFileRefusal = "outside" | "missing" | "not_file" | "too_large";

export type BoundedFile = { readonly kind: "file"; readonly sizeBytes: number } | { readonly kind: "refused"; readonly reason: BoundedFileRefusal };

/**
 * The one check before the connector reads a file someone else named or wrote (Q-81): a
 * regular file inside `boundary`, links resolved, no larger than `maximumBytes`. Staging a
 * workspace input and reading a step's draft (threads.md T-3b) both pass it.
 */
export async function boundedFile(boundary: WorkspaceBoundary, source: string, maximumBytes: number): Promise<BoundedFile> {
  if (!boundary.contains(source)) return { kind: "refused", reason: "outside" };
  let stat: fs.Stats;
  try {
    stat = await fs.promises.stat(source);
  } catch {
    return { kind: "refused", reason: "missing" };
  }
  if (!stat.isFile()) return { kind: "refused", reason: "not_file" };
  if (stat.size > maximumBytes) return { kind: "refused", reason: "too_large" };
  return { kind: "file", sizeBytes: stat.size };
}
