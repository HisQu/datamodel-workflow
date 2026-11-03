import type { JsonValue } from "./toolRunTypes.js";

/**
 * `dmw-tool-io/1`'s result half: what a tool's SDK writes to `out/result.json` and the
 * connector reads after a clean exit, the same for every runtime (processes.md P-6). The
 * request half is the server's (`request.json`, written as it came) and the run's own facts
 * are `run.json` (`runFile.ts`).
 */
export const toolResultFormat = "dmw-tool-io/1";

export type ToolResultReading =
  | { readonly kind: "valid"; readonly outputs: Readonly<Record<string, JsonValue>> }
  | { readonly kind: "invalid" };

/** Checks the text of `out/result.json`: `{format, outputs: {name: value}}`. */
export function readToolResult(text: string): ToolResultReading {
  let document: unknown;
  try {
    document = JSON.parse(text);
  } catch {
    return { kind: "invalid" };
  }
  if (!isPlainObject(document) || document["format"] !== toolResultFormat) return { kind: "invalid" };
  const outputs = document["outputs"];
  if (!isPlainObject(outputs)) return { kind: "invalid" };
  return { kind: "valid", outputs: outputs as Readonly<Record<string, JsonValue>> };
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
