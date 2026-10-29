import { parse as parseToml } from "smol-toml";

import type { ToolProvenance, ToolTurnStart } from "../../protocol/messages.js";
import { workspaceFilesOf } from "../../turns/toolTurnSpecification.js";
import { readScriptMetadata } from "../python/scriptMetadata.js";

/** What a tool version uses a model for, as automatic approval names it (connector.md TA-3). */
export type ToolModelUseClass = "none" | "local_embedding" | "api_embedding";

export interface ToolLimitsShown {
  readonly timeout_seconds: number;
  readonly memory_megabytes: number;
  readonly output_megabytes: number;
}

/**
 * What the PC owner sees about one tool version before answering, in the terminal and on
 * the approval page. Names, versions and declared facts only: no tool code, no paths
 * outside the workspace files the step names.
 */
export interface ToolDetails {
  readonly tool_ref: string;
  readonly tool_name: string;
  /** What the tool does, in its own header's words (`description`); `null` when it has none. */
  readonly description: string | null;
  readonly runtime: string;
  /** The PEP 723 block's `requires-python` and pins; Node tools use the built-in modules only. */
  readonly requires_python: string | null;
  readonly dependencies: readonly string[];
  /** `null` when the version did not come through a merged change set, or the server did not say. */
  readonly author: string | null;
  readonly reviewers: readonly string[];
  readonly provenance_known: boolean;
  readonly model_use: ToolModelUseClass;
  /** `<id>@<revision>` of an embedding model. */
  readonly model: string | null;
  /** `null`: the header names none, so the server's defaults apply. */
  readonly limits: ToolLimitsShown | null;
  /** The value kinds of its inputs, each once. */
  readonly input_kinds: readonly string[];
  /** Workspace files the step gives it, by the path the participant named. */
  readonly workspace_files: readonly string[];
  /** Whether it reads the project's source documents through the server. */
  readonly reads_sources: boolean;
}

/** The details of the tool version a turn runs, from the turn's frozen request. */
export function toolDetailsOfTurn(turn: ToolTurnStart): ToolDetails {
  const { tool } = turn.tool;
  const model = turn.tool.model ?? null;
  return {
    tool_ref: tool.ref,
    tool_name: tool.name,
    description: descriptionOf(readToolHeader(tool.text)),
    runtime: turn.tool.runtime,
    ...pythonEnvironmentOf(turn.tool.runtime, tool.text),
    ...provenanceShown(turn.provenance ?? null),
    model_use: modelUseClassOf(turn.tool.model_use, model?.location ?? null),
    model: model === null ? null : `${model.id}@${model.revision}`,
    limits: turn.tool.limits,
    input_kinds: [...new Set(Object.values(turn.tool.inputs).flatMap((input) => (input === undefined ? [] : [input.kind])))],
    workspace_files: Object.values(workspaceFilesOf(turn)),
    reads_sources: turn.source_read != null,
  };
}

/**
 * The details of a library's tool file, read from the file itself (its `dmw-tool` header
 * and, for Python, its `script` block); `null` if the header does not parse. The caller
 * has checked the file against its blob ID.
 */
export function toolDetailsOfFile(ref: string, text: string, provenance: ToolProvenance | null): ToolDetails | null {
  const header = readToolHeader(text);
  if (header === null) return null;
  const runtime = header["runtime"];
  const name = header["name"];
  if ((runtime !== "node" && runtime !== "python") || typeof name !== "string") return null;
  const model = recordOf(header["model"]);
  const inputs = recordOf(header["inputs"]) ?? {};
  const modelId = model?.["id"];
  const modelRevision = model?.["revision"];
  return {
    tool_ref: ref,
    tool_name: name,
    description: descriptionOf(header),
    runtime,
    ...pythonEnvironmentOf(runtime, text),
    ...provenanceShown(provenance),
    model_use: modelUseClassOf(header["model_use"] === "embedding" ? "embedding" : "none", typeof model?.["location"] === "string" ? model["location"] : null),
    model: typeof modelId === "string" && typeof modelRevision === "string" ? `${modelId}@${modelRevision}` : null,
    limits: limitsOf(recordOf(header["limits"])),
    input_kinds: [...new Set(Object.values(inputs).flatMap((input) => stringsOf(recordOf(input)?.["accepts"])))],
    workspace_files: [],
    reads_sources: false,
  };
}

function descriptionOf(header: Record<string, unknown> | null): string | null {
  const description = header?.["description"];
  return typeof description === "string" && description.trim() !== "" ? description.trim() : null;
}

function modelUseClassOf(modelUse: string, location: string | null): ToolModelUseClass {
  if (modelUse === "none") return "none";
  return location === "local" ? "local_embedding" : "api_embedding";
}

function pythonEnvironmentOf(runtime: string, text: string): Pick<ToolDetails, "requires_python" | "dependencies"> {
  const metadata = runtime === "python" ? readScriptMetadata(text) : null;
  const declared = metadata?.kind === "valid" ? metadata.metadata : null;
  return { requires_python: declared?.requiresPython ?? null, dependencies: declared?.dependencies ?? [] };
}

function provenanceShown(provenance: ToolProvenance | null): Pick<ToolDetails, "author" | "reviewers" | "provenance_known"> {
  return { author: provenance?.author ?? null, reviewers: provenance?.reviewers ?? [], provenance_known: provenance !== null };
}

function limitsOf(limits: Record<string, unknown> | null): ToolLimitsShown | null {
  const timeout = limits?.["timeout_seconds"];
  const memory = limits?.["memory_megabytes"];
  const output = limits?.["output_megabytes"];
  return typeof timeout === "number" && typeof memory === "number" && typeof output === "number"
    ? { timeout_seconds: timeout, memory_megabytes: memory, output_megabytes: output }
    : null;
}

/** The `/// dmw-tool` header block, written with `#` (Python) or `//` (Node) comments. */
function readToolHeader(text: string): Record<string, unknown> | null {
  const lines = text.split("\n").map((line) => line.replace(/\r$/, ""));
  const prefix = ["#", "//"].find((candidate) => lines[0] === `${candidate} /// dmw-tool`);
  if (prefix === undefined) return null;
  const content: string[] = [];
  for (const line of lines.slice(1)) {
    if (line === `${prefix} ///`) {
      try {
        return parseToml(content.join("\n"));
      } catch {
        return null;
      }
    }
    if (line === prefix) content.push("");
    else if (line.startsWith(`${prefix} `)) content.push(line.slice(prefix.length + 1));
    else return null;
  }
  return null;
}

function recordOf(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
}

function stringsOf(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
}
