import fs from "node:fs/promises";

import type { ToolModelIdentity } from "./toolRunTypes.js";

/** A tool's own count of its work: documents converted of all, say (F67). */
export interface WorkProgress {
  readonly done: number;
  readonly total: number;
}

/**
 * What a tool run reports while it runs: the bytes of a model fetched for it before its time
 * starts (vector-search.md V-4), then the tool's own count of its work.
 */
export type ToolRunProgress =
  | ({ readonly kind: "work" } & WorkProgress)
  | { readonly kind: "model_download"; readonly model: ToolModelIdentity; readonly receivedBytes: number; readonly finished: boolean };

/**
 * Reads the count a tool reports through its SDK (`report_progress`, `reportProgress`) from
 * `tmp/progress.json` while it runs, and hands each new one on. A file being replaced or not
 * yet written is skipped until the next check; a count that makes no sense is ignored.
 */
export function watchWorkProgress(file: string, checkMilliseconds: number, report: (progress: WorkProgress) => void): { close(): void } {
  let last = "";
  let checking = false;
  const interval = setInterval(() => {
    if (checking) return;
    checking = true;
    fs.readFile(file, "utf8")
      .then((text) => {
        const progress = workProgressOf(text);
        const key = progress === null ? "" : `${String(progress.done)}/${String(progress.total)}`;
        if (progress !== null && key !== last) {
          last = key;
          report(progress);
        }
      })
      .catch(() => undefined)
      .finally(() => { checking = false; });
  }, checkMilliseconds);
  return { close: () => { clearInterval(interval); } };
}

export function workProgressOf(text: string): WorkProgress | null {
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    return null;
  }
  if (value === null || typeof value !== "object") return null;
  const { done, total } = value as { done?: unknown; total?: unknown };
  if (!Number.isSafeInteger(done) || !Number.isSafeInteger(total)) return null;
  const counted = { done: done as number, total: total as number };
  return counted.total >= 1 && counted.done >= 0 && counted.done <= counted.total ? counted : null;
}
