import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { pipeline } from "node:stream/promises";
import { Transform } from "node:stream";

import { boundedFile, type BoundedFileRefusal } from "../workspaces/boundedFiles.js";
import { WorkspaceBoundary } from "../workspaces/workspaceBoundary.js";
import type { StagedWorkspaceFile } from "../protocol/generated/runFile.js";
import type { RunFolder } from "./runFolder.js";
import type { ToolInputFileReport } from "./toolRunTypes.js";

const refusalText: Readonly<Record<BoundedFileRefusal, string>> = {
  outside: "is outside the workspace.",
  missing: "is not in the workspace.",
  not_file: "is not a file.",
  too_large: "is larger than limits.maximum_workspace_input_megabytes.",
};

export type StagedWorkspaceFiles =
  | {
      readonly kind: "staged";
      /** What `run.json` names for each, as the SDK reads it: `{path, sha256, size_bytes, file}`. */
      readonly values: Readonly<Record<string, StagedWorkspaceFile>>;
      readonly reports: Readonly<Record<string, ToolInputFileReport>>;
    }
  | { readonly kind: "unavailable"; readonly input: string; readonly detail: string };

/**
 * Copies each `workspace_file` input from the profile's workspace into the run folder
 * (`inputs/<name>/<file name>`), hashing the bytes while they are copied (Q-81). The tool
 * then reads exactly the bytes whose SHA-256 the turn reports, and the workspace itself
 * stays out of its reach. A path must name a regular file inside the workspace, links
 * resolved, no larger than the configured limit.
 */
export async function stageWorkspaceFiles(
  folder: RunFolder,
  files: Readonly<Record<string, string>>,
  workspaceRoot: string | null,
  maximumBytes: number,
): Promise<StagedWorkspaceFiles> {
  const values: Record<string, StagedWorkspaceFile> = {};
  const reports: Record<string, ToolInputFileReport> = {};
  for (const [input, relativePath] of Object.entries(files).sort(([left], [right]) => left.localeCompare(right))) {
    const unavailable = (detail: string): StagedWorkspaceFiles => ({ kind: "unavailable", input, detail });
    if (workspaceRoot === null) return unavailable("The PC owner's profile gives tools no workspace.");
    const source = path.resolve(workspaceRoot, ...relativePath.split("/"));
    const checked = await boundedFile(new WorkspaceBoundary(workspaceRoot), source, maximumBytes);
    if (checked.kind === "refused") return unavailable(`${relativePath} ${refusalText[checked.reason]}`);
    const size = checked.sizeBytes;
    const targetDirectory = path.join(folder.inputDirectory, input);
    await fs.promises.mkdir(targetDirectory);
    const target = path.join(targetDirectory, path.basename(source));
    const sha256 = await copyHashing(source, target);
    reports[input] = { path: relativePath, sha256, size_bytes: size };
    values[input] = { path: relativePath, sha256, size_bytes: size, file: target };
  }
  return { kind: "staged", values, reports };
}

/** Copies a file and returns `sha256:` of the bytes copied. */
async function copyHashing(source: string, target: string): Promise<string> {
  const hash = createHash("sha256");
  const hashing = new Transform({
    transform(chunk: Buffer, _encoding, done) {
      hash.update(chunk);
      done(null, chunk);
    },
  });
  await pipeline(fs.createReadStream(source), hashing, fs.createWriteStream(target, { flags: "wx" }));
  return `sha256:${hash.digest("hex")}`;
}
