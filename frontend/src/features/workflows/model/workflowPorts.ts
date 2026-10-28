import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { InputSlot, ValueKind } from "../../../api/content/authoring/selectorDecoders";
import type { StepDefinition } from "../../../api/content/authoring/stepDecoders";
import { isStepUse, referenceOf, type Binding } from "./workflowDraft";

/**
 * What a step takes and gives in a Workflow (W-6, P-13; authoring-ui.md AU-6): its input
 * slots, which a Workflow binds, and its output parts with the value kinds each may hold.
 * The graph editor offers and refuses bindings with this, as the server's check does
 * (`definition_checks.py`): the source must be an earlier step, and the input must accept
 * one of the part's kinds.
 */

export interface StepPorts {
  readonly inputs: Readonly<Record<string, InputSlot>>;
  readonly outputs: Readonly<Record<string, readonly ValueKind[]>>;
}

/** Ports by the pinned version a Workflow step names; a version not read yet is missing. */
export type PortCatalogue = ReadonlyMap<string, StepPorts>;

/**
 * A step's ports, as the server's `output_part_kinds` gives them. Agent steps give
 * `answer` and, by their output, `result`; human steps give `comment` and, by their
 * response, `choice`, the reviewed input as `result` or a workspace file as `result`; tool
 * steps give their tool's outputs (`null` while the tool is unknown) and `result` when they
 * propose an output.
 */
export function stepPorts(step: StepDefinition, toolOutputs: Readonly<Record<string, ValueKind>> | null): StepPorts {
  switch (step.kind) {
    case "agent": {
      const result: ValueKind | null = step.output.kind === "text" ? null : step.output.kind;
      return { inputs: step.inputs, outputs: { answer: ["text"], ...(result === null ? {} : { result: [result] }) } };
    }
    case "human": {
      const response = step.response;
      const outputs: Record<string, readonly ValueKind[]> = { comment: ["text"] };
      if (response.kind === "choice") {
        outputs["choice"] = ["choice"];
      } else if (response.kind === "review_output") {
        outputs["result"] = step.inputs[response.input]?.accepts ?? [];
      } else if (response.kind === "workspace_file") {
        outputs["result"] = ["workspace_file"];
      }
      return { inputs: step.inputs, outputs };
    }
    case "tool": {
      const outputs: Record<string, readonly ValueKind[]> = Object.fromEntries(Object.entries(toolOutputs ?? {}).map(([name, kind]) => [name, [kind]]));
      if (step.propose !== null) {
        outputs["result"] = ["change_set"];
      }
      return { inputs: step.input_slots, outputs };
    }
    case "talk":
      // A review step offers a talk step; a Workflow never places one (F105). Ratchet: this
      // switch retypes the server's ports and goes with CP-04 (F102 sweep, X-02).
      return { inputs: {}, outputs: {} };
  }
}

/** A sub-workflow takes no bindings here; its exports are its output parts (P-13). */
export function subWorkflowPorts(workflow: WorkflowContent, inner: PortCatalogue): StepPorts {
  const outputs: Record<string, readonly ValueKind[]> = {};
  for (const [name, exported] of Object.entries(workflow.exports)) {
    const source = workflow.steps.find((step) => step.key === exported.from_step);
    const kinds = source === undefined ? undefined : inner.get(referenceOf(source))?.outputs[exported.part];
    outputs[name] = kinds ?? [];
  }
  return { inputs: {}, outputs };
}

export type BindRefusal = "sameStep" | "notEarlier" | "noSuchStep" | "noSuchSlot" | "noSuchPart" | "kindsDoNotFit" | "unknownPorts";

/** Every refusal, for their texts. */
export const BIND_REFUSALS: readonly BindRefusal[] = ["sameStep", "notEarlier", "noSuchStep", "noSuchSlot", "noSuchPart", "kindsDoNotFit", "unknownPorts"];

/** Why `from` cannot fill input `slot` of step `key`, or `null` if it can. */
export function bindRefusal(definition: WorkflowContent, ports: PortCatalogue, key: string, slot: string, from: Binding): BindRefusal | null {
  if (from.from_step === key) {
    return "sameStep";
  }
  const targetIndex = definition.steps.findIndex((step) => step.key === key);
  const sourceIndex = definition.steps.findIndex((step) => step.key === from.from_step);
  const target = definition.steps[targetIndex];
  const source = definition.steps[sourceIndex];
  if (target === undefined || source === undefined || !isStepUse(target)) {
    return "noSuchStep";
  }
  if (sourceIndex > targetIndex) {
    return "notEarlier";
  }
  const targetPorts = ports.get(target.step);
  const sourcePorts = ports.get(referenceOf(source));
  if (targetPorts === undefined || sourcePorts === undefined) {
    return "unknownPorts";
  }
  const input = targetPorts.inputs[slot];
  if (input === undefined) {
    return "noSuchSlot";
  }
  const kinds = sourcePorts.outputs[from.part];
  if (kinds === undefined) {
    return "noSuchPart";
  }
  return kinds.some((kind) => input.accepts.includes(kind)) ? null : "kindsDoNotFit";
}

/** Every earlier part that may fill an input, in step order: what the input's menu offers. */
export function bindableSources(definition: WorkflowContent, ports: PortCatalogue, key: string, slot: string): readonly Binding[] {
  const sources: Binding[] = [];
  for (const step of definition.steps) {
    if (step.key === key) {
      break;
    }
    for (const part of Object.keys(ports.get(referenceOf(step))?.outputs ?? {})) {
      const from = { from_step: step.key, part };
      if (bindRefusal(definition, ports, key, slot, from) === null) {
        sources.push(from);
      }
    }
  }
  return sources;
}

/** Every step's inputs that could take a part: "Inputs that do" in a refusal. */
export function inputsAccepting(definition: WorkflowContent, ports: PortCatalogue, kinds: readonly ValueKind[]): readonly { readonly key: string; readonly slot: string }[] {
  return definition.steps.flatMap((step) =>
    Object.entries(ports.get(referenceOf(step))?.inputs ?? {})
      .filter(([, input]) => input.accepts.some((kind) => kinds.includes(kind)))
      .map(([slot]) => ({ key: step.key, slot })),
  );
}

/** Bindings that name a step that is not earlier any more, such as after a move. */
export function forwardBindings(definition: WorkflowContent): readonly { readonly key: string; readonly slot: string }[] {
  const order = new Map(definition.steps.map((step, index) => [step.key, index]));
  return definition.steps.flatMap((step, index) =>
    isStepUse(step)
      ? Object.entries(step.input_bindings)
          .filter(([, binding]) => (order.get(binding.from_step) ?? -1) >= index || !order.has(binding.from_step))
          .map(([slot]) => ({ key: step.key, slot }))
      : [],
  );
}

/** Required inputs no binding fills: the server reports them too; the graph marks them. */
export function unboundRequiredInputs(definition: WorkflowContent, ports: PortCatalogue): readonly { readonly key: string; readonly slot: string }[] {
  return definition.steps.flatMap((step) =>
    isStepUse(step)
      ? Object.entries(ports.get(step.step)?.inputs ?? {})
          .filter(([slot, input]) => input.required && !(slot in step.input_bindings))
          .map(([slot]) => ({ key: step.key, slot }))
      : [],
  );
}

/** Every part a step of the Workflow gives, for the exports panel. */
export function workflowParts(definition: WorkflowContent, ports: PortCatalogue): readonly { readonly from: Binding; readonly kinds: readonly ValueKind[] }[] {
  return definition.steps.flatMap((step) => Object.entries(ports.get(referenceOf(step))?.outputs ?? {}).map(([part, kinds]) => ({ from: { from_step: step.key, part }, kinds })));
}
