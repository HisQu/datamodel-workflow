import type { ToolLocalData } from "./localData.js";
import type { JsonValue, ToolModelIdentity, ToolRunSpecification, ToolWorkspaceGrant } from "./toolRunTypes.js";

/**
 * `dmw-tool-io/1`: what the connector hands a tool in `request.json` and what the tool
 * hands back in `out/result.json` (processes.md P-6), the same for every runtime. Only
 * the connector and the runtimes' SDKs read and write it; the server never sees it, so
 * local paths may appear in it.
 */
export const toolIoFormat = "dmw-tool-io/1";

/**
 * One input, by value. Large inputs will come as `{path}` under `inputs/` once blobs are
 * fetched lazily (W2-2); the SDK resolves both forms, so tools do not change.
 */
export interface ToolRequestInput {
  readonly value: JsonValue;
  readonly source_scope?: true;
}

export interface ToolRequestDocument {
  readonly format: typeof toolIoFormat;
  readonly tool: { readonly name: string; readonly ref: string };
  readonly parameters: Readonly<Record<string, JsonValue>>;
  readonly inputs: Readonly<Record<string, ToolRequestInput>>;
  /**
   * The profile's workspace when the PC owner opted in (Q-81), else `null`; a tool must
   * then work from its inputs alone.
   */
  readonly workspace: ToolWorkspaceGrant | null;
  /** Derived data kept on this PC across runs, read and write (`localData.ts`). */
  readonly derived_data_folder: string;
  /** Model files fetched at install time, read only (`localData.ts`). */
  readonly model_folder: string;
  /**
   * The model an embedding tool loads from `model_folder` (its reviewed header's `[model]`):
   * exactly this ID and revision, or the tool fails. `null` for a tool that uses none.
   */
  readonly model: ToolModelIdentity | null;
}

/**
 * The request for one run. A `workspace_file` input's value is replaced by what the tool
 * reads: `{path, sha256, size_bytes, file}`, `file` being its copy in the run folder.
 */
export function buildToolRequest(specification: ToolRunSpecification, localData: ToolLocalData, stagedInputs: Readonly<Record<string, JsonValue>> = {}, sourceInputNames: readonly string[] = []): ToolRequestDocument {
  const inputs = { ...specification.inputs, ...stagedInputs };
  return {
    format: toolIoFormat,
    tool: { name: specification.tool.name, ref: specification.tool.reference },
    parameters: specification.parameters,
    inputs: Object.fromEntries(Object.entries(inputs).map(([name, value]) => [name, { value, ...(sourceInputNames.includes(name) ? { source_scope: true as const } : {}) }])),
    workspace: specification.workspace,
    derived_data_folder: localData.derivedDataDirectory,
    model_folder: localData.modelDirectory,
    model: specification.model,
  };
}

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
  if (!isPlainObject(document) || document["format"] !== toolIoFormat) return { kind: "invalid" };
  const outputs = document["outputs"];
  if (!isPlainObject(outputs)) return { kind: "invalid" };
  return { kind: "valid", outputs: outputs as Readonly<Record<string, JsonValue>> };
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
