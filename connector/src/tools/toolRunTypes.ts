import type { FileSetReference, ToolInputFileReport, ToolModelIdentity, ToolRunRuntimeIdentity, ToolRuntimeKind } from "../protocol/messages.js";
import type { StagingBudget } from "./fileSets/stageFileSets.js";
import type { SdkFile } from "./runFolder.js";

/** The runtime names, the identity recorded with every run and its parts are the protocol's (invariant 2). */
export type { ToolInputFileReport, ToolModelIdentity, ToolRunRuntimeIdentity, ToolRuntimeKind };

/**
 * A runtime's own identity, without the tool's SDK, which comes with each run: its kind and
 * version, and a Python tool's environment.
 */
export type RuntimeIdentity = Omit<ToolRunRuntimeIdentity, "sdk_version" | "sdk_digest" | "model">;

/** Any JSON value, as a tool reads and writes it. */
export type JsonValue = string | number | boolean | null | readonly JsonValue[] | { readonly [key: string]: JsonValue };

/** The limits one tool run gets (processes.md P-6), already narrowed to the step's. */
export interface ToolRunLimits {
  readonly timeoutMilliseconds: number;
  /** The tool process's memory limit, as its runtime enforces it. */
  readonly memoryMegabytes: number;
  /** Everything the tool writes under `out/`, together. */
  readonly maximumOutputBytes: number;
  /** `out/result.json` alone. Its outputs travel inline in `turn.finished`, so it must fit in one frame. */
  readonly maximumResultBytes: number;
  /** The threads a tool's numeric libraries may start: the step's share of this PC's cores (#207). */
  readonly threads: number;
}

/**
 * The PC owner's opt-in (Q-81, profile setting `item_tools_workspace`): the tool may also
 * use the profile's workspace. Without it a tool works from its inputs and run folder only.
 */
export interface ToolWorkspaceGrant {
  readonly path: string;
  readonly access: "read" | "read_write";
}

/** An output whose bulk is a file under `out/` the connector uploads (processes.md P-7). */
export interface ToolOutputUploadPlan {
  /** The value's field that names the file: `{"file": <path under out/>}`. */
  readonly field: string;
  readonly maximumBytes: number;
}

/** Puts one output's file on the server; resolves to what the server stored. */
export type ToolOutputUploader = (output: string, file: string, signal: AbortSignal) => Promise<{ readonly sha256: string; readonly size_bytes: number }>;

/**
 * One run of a reviewed tool version, in the form the runner needs: files to stage, limits
 * to keep. The turn code builds it from `turn.start`; the runner knows nothing about turns,
 * and nothing about what the files mean.
 */
export interface ToolRunSpecification {
  /** Names the run folder; the turn ID. */
  readonly runId: string;
  readonly runtime: ToolRuntimeKind;
  readonly tool: {
    readonly name: string;
    /** The tool item's `VersionRef`. */
    readonly reference: string;
    /** The name the file gets in the run folder: the tool's name plus its runtime's suffix. */
    readonly fileName: string;
    /** The tool file, byte for byte as reviewed. */
    readonly source: string;
  };
  /** The tool SDK the server sent with the run, put into the run folder unchanged. */
  readonly sdk: { readonly version: string; readonly files: readonly SdkFile[] };
  /** `request.json`, written as the server sent it. */
  readonly requestText: string;
  /** The inputs the connector stages as file sets, by input name. */
  readonly fileSets: Readonly<Record<string, FileSetReference | undefined>>;
  /** What staging the file sets may take on this PC. */
  readonly stagingBudget: StagingBudget;
  /** An embedding tool's local model, which it loads from the model folder; else `null`. */
  readonly model: ToolModelIdentity | null;
  /**
   * Inputs copied from the profile's workspace: input name to the file's path in it. Each
   * is copied into the run folder and hashed before the tool starts.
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
 * The kind of cause a tool's environment could not be set up for, which the Run shows its own
 * text for (`details.reason` of `tool_environment_failed`): a pin the tool's author fixes, a
 * first-party package this connector carries no wheel of, or the network.
 */
export type ToolSetupCause = "tool_pin" | "package_not_carried" | "network";

/**
 * How a tool run ended. `stopped` means the caller's stop signal ended it; the caller
 * knows whether that was a cancel or the turn's own timeout.
 */
export type ToolRunOutcome =
  | { readonly kind: "completed"; readonly outputs: Readonly<Record<string, JsonValue>> }
  | { readonly kind: "failed"; readonly reason: ToolFailureReason; readonly exitCode: number | null; readonly detail?: string; readonly setupCause?: ToolSetupCause }
  | { readonly kind: "timed_out" }
  | { readonly kind: "output_too_large"; readonly limit: "output_folder" | "result_file"; readonly maximumBytes: number }
  | { readonly kind: "stopped" };

/**
 * What a run gives its turn: the outcome, the runtime that ran it (with a Python tool's
 * environment; `null` if none was ready), the SDK it staged by its digest (`null` if the run
 * ended before), and the workspace files it read.
 */
export interface ToolRunResult {
  readonly outcome: ToolRunOutcome;
  readonly runtime: RuntimeIdentity | null;
  readonly sdkDigest: string | null;
  readonly inputFiles: Readonly<Record<string, ToolInputFileReport>>;
}
