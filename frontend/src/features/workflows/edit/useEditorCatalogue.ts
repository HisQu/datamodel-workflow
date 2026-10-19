import { useEffect, useMemo, useState } from "react";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { StepCatalogue } from "../../../api/content/authoring/stepCatalogueApi";
import type { ProcessCatalogue, StepSummary, WorkflowDefinition } from "../../../api/content/processDefinitions";
import { readProcessItem } from "../../../api/content/processItemsApi";
import { isAbortError } from "../../../api/http/httpClient";
import { reportUiError, toUiError } from "../../../errors/uiError";
import { readToolInterface } from "../../processAuthoring/steps/useToolInterface";
import { referenceOf } from "../model/workflowDraft";
import { stepPorts, subWorkflowPorts, type PortCatalogue, type StepPorts } from "../model/workflowPorts";

/** How deep sub-workflows are read for their exports' kinds; the server's limit is higher. */
const MAXIMUM_DEPTH = 4;

interface Read {
  readonly step: StepSummary | null;
  readonly workflow: WorkflowDefinition | null;
  readonly ports: StepPorts | null;
}

/**
 * Everything the graph editor draws and checks for the versions its draft pins (AU-6):
 * each step's or sub-workflow's summary, for the node, and its ports, for binding. Starts
 * from the catalogue the Workflow view already read; a version added from the palette or
 * made in the step form is read when it appears. `pending` counts reads under way.
 */
export function useEditorCatalogue(draft: WorkflowContent, base: ProcessCatalogue, stepCatalogue: StepCatalogue | null): { readonly catalogue: ProcessCatalogue; readonly ports: PortCatalogue; readonly pending: number } {
  const [reads, setReads] = useState<ReadonlyMap<string, Read>>(() => new Map());
  const [requested, setRequested] = useState<ReadonlySet<string>>(() => new Set());
  const wanted = useMemo(() => [...new Set(draft.steps.map(referenceOf))].filter((reference) => !requested.has(reference)), [draft, requested]);

  // Render-time bookkeeping: each version is requested once.
  if (wanted.length > 0) {
    setRequested(new Set([...requested, ...wanted]));
  }

  useEffect(() => {
    const missing = [...requested].filter((reference) => !reads.has(reference));
    if (missing.length === 0) {
      return undefined;
    }
    const controller = new AbortController();
    for (const reference of missing) {
      readVersion(reference, stepCatalogue, controller.signal, 0).then(
        (read) => {
          setReads((current) => new Map(current).set(reference, read));
        },
        (caught: unknown) => {
          if (!isAbortError(caught)) {
            reportUiError(toUiError(caught));
            setReads((current) => new Map(current).set(reference, { step: null, workflow: null, ports: null }));
          }
        },
      );
    }
    return () => {
      controller.abort();
    };
  }, [requested, reads, stepCatalogue]);

  return useMemo(() => {
    const workflows = new Map(base.workflows);
    const steps = new Map(base.steps);
    const ports = new Map<string, StepPorts>();
    for (const [reference, read] of reads) {
      if (read.step !== null) {
        steps.set(reference, read.step);
      }
      if (read.workflow !== null) {
        workflows.set(reference, read.workflow);
      }
      if (read.ports !== null) {
        ports.set(reference, read.ports);
      }
    }
    const pending = [...requested].filter((reference) => !reads.has(reference)).length;
    return { catalogue: { workflows, steps, artifacts: base.artifacts }, ports, pending };
  }, [base, reads, requested]);
}

/** A step's or sub-workflow's summary and ports; a sub-workflow's exports need its own steps. */
async function readVersion(reference: string, stepCatalogue: StepCatalogue | null, signal: AbortSignal, depth: number): Promise<Read> {
  const [summary, item] = await Promise.all([readProcessItem(reference, signal), readAuthoredItem(reference, signal)]);
  const content = item.content;
  if (content?.kind === "step") {
    const definition = content.definition;
    const tool = definition.kind === "tool" ? await readToolInterface(definition.tool, stepCatalogue, signal).catch(() => null) : null;
    const outputs = tool === null ? null : Object.fromEntries(Object.entries(tool.outputs).map(([name, output]) => [name, output.kind]));
    return { step: summary.kind === "step" ? summary.step : null, workflow: null, ports: stepPorts(definition, outputs) };
  }
  if (content?.kind === "workflow" && summary.kind === "workflow") {
    return { step: null, workflow: summary.workflow, ports: depth >= MAXIMUM_DEPTH ? null : await workflowPortsOf(content.definition, stepCatalogue, signal, depth + 1) };
  }
  return { step: null, workflow: null, ports: null };
}

async function workflowPortsOf(workflow: WorkflowContent, stepCatalogue: StepCatalogue | null, signal: AbortSignal, depth: number): Promise<StepPorts> {
  const exported = new Set(Object.values(workflow.exports).map((binding) => binding.from_step));
  const inner = await Promise.all(
    workflow.steps
      .filter((step) => exported.has(step.key))
      .map(async (step) => [referenceOf(step), (await readVersion(referenceOf(step), stepCatalogue, signal, depth)).ports] as const),
  );
  const ports: PortCatalogue = new Map(inner.flatMap(([reference, found]) => (found === null ? [] : [[reference, found] as const])));
  return subWorkflowPorts(workflow, ports);
}
