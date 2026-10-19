import type { ToolRuntimeIdentity, ToolRuntimeKind } from "../protocol/messages.js";

/** The runtime names and the identity recorded with every run are the protocol's (invariant 2). */
export type { ToolRuntimeIdentity, ToolRuntimeKind };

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
  readonly limits: ToolRunLimits;
  readonly workspace: ToolWorkspaceGrant | null;
}

/** Why a tool run failed, as far as the connector can tell from outside the process. */
export type ToolFailureReason =
  | "runtime_unavailable"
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
  | { readonly kind: "failed"; readonly reason: ToolFailureReason; readonly exitCode: number | null }
  | { readonly kind: "timed_out" }
  | { readonly kind: "output_too_large"; readonly limit: "output_folder" | "result_file"; readonly maximumBytes: number }
  | { readonly kind: "stopped" };
