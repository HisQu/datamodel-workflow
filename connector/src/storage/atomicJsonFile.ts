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
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const temporaryPath = `${filePath}.${process.pid}.tmp`;
  const descriptor = fs.openSync(temporaryPath, "w");
  try {
    fs.writeSync(descriptor, text, null, "utf8");
    fs.fsyncSync(descriptor);
  } finally {
    fs.closeSync(descriptor);
  }
  fs.renameSync(temporaryPath, filePath);
}

export function readJsonFile(filePath: string): unknown {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8")) as unknown;
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return undefined;
    throw error;
  }
}
