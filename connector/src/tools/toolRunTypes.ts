import type { ToolModelIdentity, ToolRunReport, ToolRuntimeIdentity, ToolRuntimeKind } from "../protocol/messages.js";

/** The runtime names and the identity recorded with every run are the protocol's (invariant 2). */
export type { ToolModelIdentity, ToolRuntimeIdentity, ToolRuntimeKind };

/** A workspace file a run read, as `turn.finished` reports it. */
export type ToolInputFileReport = NonNullable<ToolRunReport["input_files"]>[string];

/** Any JSON value, as a tool reads and writes it. */
export type JsonValue = string | number | boolean | null | readonly JsonValue[] | { readonly [key: string]: JsonValue };

/** The limits one tool run gets (processes.md P-6), already narrowed to the step's. */
export interface ToolRunLimits {
  readonly timeoutMilliseconds: number;
  /** The tool process's memory limit, as its runtime enforces it. */
  readonly memoryMegabytes: number;
  /** Everything the tool writes under `out/`, together. */
  readonly maximumOutputBytes: number;
  /**
   * `out/result.json` alone. Its outputs travel inline in `turn.finished` (derived data by
   * manifest comes with W2-2), so it must fit in one protocol frame.
   */
  readonly maximumResultBytes: number;
}

/**
 * The PC owner's opt-in (Q-81, profile setting `item_tools_workspace`): the tool may also
 * use the profile's workspace. Without it a tool works from its inputs and run folder only.
 */
export interface ToolWorkspaceGrant {
  readonly path: string;
  readonly access: "read" | "read_write";
}

/**
 * One run of a reviewed tool version on frozen inputs, in the form the runner needs. The
 * turn code builds it from `turn.start`; the runner knows nothing about turns.
 */
/** An output whose bulk is a file under `out/` the connector uploads (processes.md P-7). */
export interface ToolOutputUploadPlan {
  /** The value's field that names the file: `{"file": <path under out/>}`. */
  readonly field: string;
  readonly maximumBytes: number;
}

/** Puts one output's file on the server; resolves to what the server stored. */
export type ToolOutputUploader = (output: string, file: string, signal: AbortSignal) => Promise<{ readonly sha256: string; readonly size_bytes: number }>;

export interface ToolRunSpecification {
  /** Names the run folder; the turn ID. */
  readonly runId: string;
  readonly runtime: ToolRuntimeKind;
  readonly tool: {
    readonly name: string;
    /** The tool item's `VersionRef`, passed to the tool as is. */
    readonly reference: string;
    /** The name the file gets in the run folder: the tool's name plus its runtime's suffix. */
    readonly fileName: string;
    /** The tool file, byte for byte as reviewed. */
    readonly source: string;
  };
  readonly parameters: Readonly<Record<string, JsonValue>>;
  readonly inputs: Readonly<Record<string, JsonValue>>;
  /** An embedding tool's local model, which it loads from the model folder; else `null`. */
  readonly model: ToolModelIdentity | null;
  /**
   * Inputs of kind `workspace_file`: input name to the file's path in the profile's
   * workspace. Each is copied into the run folder and hashed before the tool starts.
   */
  readonly workspaceFiles: Readonly<Record<string, string>>;
  /** The profile's workspace, for `workspaceFiles`; `null` when the PC owner opted out. */
  readonly workspaceRoot: string | null;
  readonly maximumWorkspaceFileBytes: number;
  readonly limits: ToolRunLimits;
  readonly workspace: ToolWorkspaceGrant | null;
  /** Outputs declared with an upload, by name. */
  readonly uploads: Readonly<Record<string, ToolOutputUploadPlan>>;
}

/** Why a tool run failed, as far as the connector can tell from outside the process. */
export type ToolFailureReason =
  | "runtime_unavailable"
  | "environment_failed"
  | "model_unavailable"
  | "input_unavailable"
  | "upload_failed"
  | "start_failed"
  | "exited_with_error"
  | "memory_exhausted"
  | "access_denied"
  | "result_missing"
  | "result_invalid";

/**
 * How a tool run ended. `stopped` means the caller's stop signal ended it; the caller
 * knows whether that was a cancel or the turn's own timeout.
 */
export type ToolRunOutcome =
  | { readonly kind: "completed"; readonly outputs: Readonly<Record<string, JsonValue>> }
  | { readonly kind: "failed"; readonly reason: ToolFailureReason; readonly exitCode: number | null; readonly detail?: string }
  | { readonly kind: "timed_out" }
  | { readonly kind: "output_too_large"; readonly limit: "output_folder" | "result_file"; readonly maximumBytes: number }
  | { readonly kind: "stopped" };

/**
 * What a run gives its turn: the outcome, the runtime that ran it (with a Python tool's
 * environment; `null` if none was ready) and the workspace files it read.
 */
export interface ToolRunResult {
  readonly outcome: ToolRunOutcome;
  readonly runtime: ToolRuntimeIdentity | null;
  readonly inputFiles: Readonly<Record<string, ToolInputFileReport>>;
}
