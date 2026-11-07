import fs from "node:fs";
import path from "node:path";
import { readableJsonText } from "./readableJson.js";

/** Replaces a JSON file atomically, in the readable layout (Q-133): write a temporary file,
 * flush it, rename (CN-12). */
export function writeJsonFileAtomically(filePath: string, value: unknown): void {
  writeTextFileAtomically(filePath, `${readableJsonText(value)}\n`);
}

/** Replaces a text file atomically, the same way. */
export function writeTextFileAtomically(filePath: string, text: string): void {
  writeFileAtomically(filePath, Buffer.from(text, "utf8"));
}

/** Replaces a file atomically with exactly these bytes, the same way. */
export function writeFileAtomically(filePath: string, bytes: Uint8Array): void {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const temporaryPath = `${filePath}.${process.pid}${temporarySuffix}`;
  const descriptor = fs.openSync(temporaryPath, "w");
  try {
    fs.writeSync(descriptor, bytes);
    fs.fsyncSync(descriptor);
  } finally {
    fs.closeSync(descriptor);
  }
  fs.renameSync(temporaryPath, filePath);
}

const temporarySuffix = ".tmp";

/**
 * The temporary files a write of `filePath` left when its process ended before the rename
 * (`<name>.<process id>.tmp` beside it), plain files only: what `forget` removes with the file.
 */
export function atomicWriteLeftovers(filePath: string): string[] {
  const folder = path.dirname(filePath);
  const prefix = `${path.basename(filePath)}.`;
  let entries: fs.Dirent[];
  try {
    entries = fs.readdirSync(folder, { withFileTypes: true });
  } catch (error) {
    if (["ENOENT", "ENOTDIR"].includes((error as NodeJS.ErrnoException).code ?? "")) return [];
    throw error;
  }
  return entries
    .filter((entry) => entry.isFile() && entry.name.startsWith(prefix) && entry.name.endsWith(temporarySuffix)
      && /^\d+$/.test(entry.name.slice(prefix.length, -temporarySuffix.length)))
    .map((entry) => path.join(folder, entry.name))
    .sort();
}

export function readJsonFile(filePath: string): unknown {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8")) as unknown;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined;
    throw error;
  }
}
