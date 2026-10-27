import { referenceOfStep, type ProcessCatalogue, type StepSummary, type StepUse, type WorkflowDefinition } from "../../../../api/content/processDefinitions";
import type { LoadedProcess } from "../../../workflows/data/processCatalogue";
import { FLATTENED_KEY_SEPARATOR } from "../../../workflows/model/workflowGraph";

/** A step of the Thread's Workflow by its progress key: how the Workflow uses it, and the pinned step. */
export interface StepInWorkflow {
  readonly use: StepUse;
  /** `null` while the step's definition could not be read. */
  readonly step: StepSummary | null;
  /** The Workflow version that pins it: the Thread's, or a sub-workflow's. */
  readonly inWorkflow: string;
}

/**
 * Every step use by its flattened progress key (`prepare_subject.expand` inside a
 * sub-workflow), as the runner keys its progress (T-7).
 */
export function stepsInWorkflow(process: LoadedProcess): ReadonlyMap<string, StepInWorkflow> {
  const byKey = new Map<string, StepInWorkflow>();
  collect(process.workflow, process.catalogue, "", byKey, new Set([process.workflow.reference]));
  return byKey;
}

function collect(workflow: WorkflowDefinition, catalogue: ProcessCatalogue, prefix: string, byKey: Map<string, StepInWorkflow>, seen: ReadonlySet<string>): void {
  for (const use of workflow.steps) {
    const key = prefix + use.key;
    if (use.kind === "step") {
      byKey.set(key, { use, step: catalogue.steps.get(use.step) ?? null, inWorkflow: workflow.reference });
      continue;
    }
    const reference = referenceOfStep(use);
    const inner = catalogue.workflows.get(reference);
    if (inner !== undefined && !seen.has(reference)) {
      collect(inner, catalogue, key + FLATTENED_KEY_SEPARATOR, byKey, new Set([...seen, reference]));
    }
  }
}
