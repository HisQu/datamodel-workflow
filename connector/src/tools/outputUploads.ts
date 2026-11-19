import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import type { RunFolder } from "./runFolder.js";
import type { JsonValue, ToolOutputUploadPlan, ToolOutputUploader } from "./toolRunTypes.js";

export type UploadedOutputs =
  | { readonly kind: "uploaded"; readonly outputs: Readonly<Record<string, JsonValue>> }
  /** `detail` is DMW's sentence, which the Run shows; `cause`, an exception's own text, is for the PC's log only. */
  | { readonly kind: "failed"; readonly output: string; readonly detail: string; readonly cause?: string };

/**
 * Uploads the files of outputs declared with an upload (processes.md P-7), while the run
 * folder still exists. The tool names each file as `{"file": <path under out/>}` in the
 * declared field; once the server has stored it, and its SHA-256 matches the bytes here,
 * the field holds `{sha256, size_bytes}` instead. Nothing else of the result changes. The
 * file must be a regular file really inside `out/`: not a link, not reached through a
 * linked folder, and with no second hard link, so a tool cannot make the connector upload
 * a file of the user's (security review L-6).
 */
export async function uploadOutputFiles(
  folder: RunFolder,
  outputs: Readonly<Record<string, JsonValue>>,
  uploads: Readonly<Record<string, ToolOutputUploadPlan>>,
  uploader: ToolOutputUploader | null,
  signal: AbortSignal,
): Promise<UploadedOutputs> {
  const replaced: Record<string, JsonValue> = { ...outputs };
  for (const [output, plan] of Object.entries(uploads)) {
    const failed = (detail: string): UploadedOutputs => ({ kind: "failed", output, detail });
    const value = outputs[output];
    if (!isObject(value)) return failed("The output is not an object.");
    const reference = value[plan.field];
    const relative = isObject(reference) ? reference["file"] : undefined;
    if (typeof relative !== "string") return failed(`The output's ${plan.field} names no file.`);
    const file = path.resolve(folder.outputDirectory, ...relative.split("/"));
    const inside = path.relative(folder.outputDirectory, file);
    if (inside === "" || inside.startsWith("..") || path.isAbsolute(inside)) return failed("The file is not under out/.");
    const regular = await regularFileInside(folder.outputDirectory, file);
    if (regular.kind === "refused") return failed(regular.detail);
    const size = regular.size;
    if (size > plan.maximumBytes) return failed(`The file is larger than the server takes (${String(plan.maximumBytes)} bytes).`);
    if (uploader === null) return failed("The server gave this turn no upload address.");
    const local = await sha256Of(file);
    let stored: { readonly sha256: string; readonly size_bytes: number };
    try {
      stored = await uploader(output, file, signal);
    } catch (error) {
      return { kind: "failed", output, detail: "The upload failed; the connector's log says why.", cause: (error as Error).message };
    }
    if (stored.sha256 !== local || stored.size_bytes !== size) return failed("The server stored other bytes than the tool wrote.");
    replaced[output] = { ...value, [plan.field]: { sha256: stored.sha256, size_bytes: stored.size_bytes } };
  }
  return { kind: "uploaded", outputs: replaced };
}

async function regularFileInside(directory: string, file: string): Promise<{ readonly kind: "regular"; readonly size: number } | { readonly kind: "refused"; readonly detail: string }> {
  let status: fs.Stats;
  try {
    status = await fs.promises.lstat(file);
  } catch {
    return { kind: "refused", detail: "The named file does not exist." };
  }
  if (!status.isFile()) return { kind: "refused", detail: "The named file is a link or not a regular file." };
  if (status.nlink > 1) return { kind: "refused", detail: "The named file has another hard link." };
  const [realDirectory, realFile] = await Promise.all([fs.promises.realpath(directory), fs.promises.realpath(file)]);
  const inside = path.relative(realDirectory, realFile);
  if (inside === "" || inside.startsWith("..") || path.isAbsolute(inside)) return { kind: "refused", detail: "The file is not under out/." };
  return { kind: "regular", size: status.size };
}

async function sha256Of(file: string): Promise<string> {
  const hash = createHash("sha256");
  for await (const chunk of fs.createReadStream(file)) hash.update(chunk as Buffer);
  return `sha256:${hash.digest("hex")}`;
}

function isObject(value: JsonValue | undefined): value is { readonly [key: string]: JsonValue } {
  return value !== null && value !== undefined && typeof value === "object" && !Array.isArray(value);
}
