import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { getRawAsset } from "node:sea";
import { fileURLToPath } from "node:url";

import { defaultConnectorPaths } from "../config/paths.js";
import { isPackaged } from "./packagedRuntime.js";

/**
 * The files the connector carries besides its code (plan CI-4.2), by their path in the
 * connector folder, such as `tool-sdk/node/dmw-tool-sdk.mjs`. The packaging script embeds
 * each under that name (`scripts/package-sea.mjs`).
 */
export type BundledFileName =
  | "tool-sdk/node/dmw-tool-sdk.mjs"
  | "tool-sdk/python/dmw_tool_sdk.py"
  | "tool-sdk/python/dmw_tool_launcher.py"
  | "package-lock.json";

/** The connector folder in development: `src/` and `dist/` sit at the same depth below it. */
const developmentRoot = new URL("../../", import.meta.url);

/**
 * A real file holding the bundled file: the source file in development, else the embedded
 * copy, written once into the data folder under its content hash. Called when a file is
 * used, never at import: a Node tool's process imports this module under the permission
 * model, where nothing may be written.
 */
export function bundledFilePath(name: BundledFileName): string {
  if (!isPackaged()) return fileURLToPath(new URL(name, developmentRoot));
  return cachedAssetPath(name, Buffer.from(getRawAsset(name)));
}

function cachedAssetPath(name: string, bytes: Buffer): string {
  const hash = createHash("sha256").update(bytes).digest("hex").slice(0, 16);
  const file = path.join(defaultConnectorPaths().dataDirectory, "bundled", hash, path.basename(name));
  if (!fs.existsSync(file)) {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const partial = `${file}.${String(process.pid)}.partial`;
    fs.writeFileSync(partial, bytes);
    fs.renameSync(partial, file);
  }
  return file;
}
