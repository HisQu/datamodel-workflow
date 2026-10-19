import type { ApiSchema } from "../apiSchema";

/**
 * Process items as the Workflow view reads them (`docs/components/processes.md` P-1, P-7,
 * P-13): a Workflow with its steps' roles and exports, a step's kind and the items its
 * selectors read, and an artifact with the Workflow that made it. Only what the view
 * draws; the full definitions stay on the item page.
 *
 * `dmw-workflow/1` has no roles: every step of a `/1` Workflow is part of the main
 * pipeline, as `/1` files are read as `/2` (P-1).
 */

export type StepKind = ApiSchema<"StepDefinition">["kind"];

/** `main` steps form the pipeline; `input` steps prepare one of its inputs (P-13). */
export type WorkflowStepRole = ApiSchema<"WorkflowRole">;

export type WorkflowStepStart = ApiSchema<"StepStart">;

/** An output part of an earlier step, or a sub-workflow's exported name. */
export interface OutputPartReference {
  readonly fromStep: string;
  readonly part: string;
}

export interface WorkflowDefinition {
  /** `VersionRef` `<item id>@<version>`. */
  readonly reference: string;
  readonly name: string;
  readonly description: string;
  readonly steps: readonly WorkflowDefinitionStep[];
  /** Exported name → the step output part it stands for. */
  readonly exports: Readonly<Record<string, OutputPartReference>>;
}

/** A Workflow's step: one pinned step, or one pinned sub-workflow (P-13). */
export type WorkflowDefinitionStep = StepUse | SubWorkflowUse;

export interface StepUse {
  readonly kind: "step";
  readonly key: string;
  readonly role: WorkflowStepRole;
  /** `VersionRef` of the step. */
  readonly step: string;
  readonly start: WorkflowStepStart;
  /** Input slot → the part it is bound to. */
  readonly inputBindings: Readonly<Record<string, OutputPartReference>>;
}

/** Runs every step of the sub-workflow in its place; those steps start and bind on their own. */
export interface SubWorkflowUse {
  readonly kind: "workflow";
  readonly key: string;
  readonly role: WorkflowStepRole;
  /** `VersionRef` of the sub-workflow. */
  readonly workflow: string;
}

/** The name of a built-in tool (`builtin:<name>@<version>`), or `null` for a tool item. */
export function builtInToolName(tool: string): string | null {
  return /^builtin:([^@]+)@/.exec(tool)?.[1] ?? null;
}

/** The pinned item a Workflow step names. */
export function referenceOfStep(step: WorkflowDefinitionStep): string {
  return step.kind === "step" ? step.step : step.workflow;
}

export interface StepSummary {
  /** `VersionRef`. */
  readonly reference: string;
  readonly name: string;
  readonly description: string;
  readonly kind: StepKind;
  /** For tool steps: a tool `VersionRef` or `builtin:<name>@<version>`; otherwise `null`. */
  readonly tool: string | null;
  /** The items its selectors read, in definition order. */
  readonly itemReads: readonly ItemRead[];
}

export interface ItemRead {
  /** The placeholder or tool input the item is read into. */
  readonly input: string;
  /** An item ID (floating selector) or a `VersionRef` (pinned selector). */
  readonly item: string;
}

/** An artifact a step reads, and the Workflow version whose run proposed it (P-13). */
export interface ArtifactSummary {
  /** `VersionRef` of the version the view shows. */
  readonly reference: string;
  readonly name: string;
  /** From the origin entry of the change set that brought this version; `null` if made by hand. */
  readonly madeBy: { readonly workflow: string; readonly thread: string | null } | null;
}

/**
 * Everything a Workflow pins, read once: the Workflows (itself, sub-workflows and the
 * producers of its artifacts) and steps by `VersionRef`, and artifacts by the `item` of
 * the read that names them. Anything missing is drawn as unresolved, never guessed.
 */
export interface ProcessCatalogue {
  readonly workflows: ReadonlyMap<string, WorkflowDefinition>;
  readonly steps: ReadonlyMap<string, StepSummary>;
  readonly artifacts: ReadonlyMap<string, ArtifactSummary>;
}
