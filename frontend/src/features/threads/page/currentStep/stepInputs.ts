import type { SelectorKind } from "../../../../api/content/authoring/selectorDecoders";
import type { StepDefinition } from "../../../../api/content/authoring/stepDecoders";
import type { ApiSchema } from "../../../../api/apiSchema";
import type { StepProgressState } from "../../../../api/threads/threadDecoders";
import { progressKeyBeside, type StepInWorkflow } from "./stepUses";

type InputSlot = ApiSchema<"InputSlot">;

/**
 * Where an input's value comes from (R-5): an earlier step's result, the Thread's document,
 * the project's content through a selector, the step's own setting, or nowhere yet.
 */
export type InputSource =
  /** `fromStep` is the producer's progress key. */
  | { readonly kind: "result"; readonly fromStep: string; readonly part: string }
  /** Wired to a step that settled without the result, as a skipped one does (R-6: a skip makes no output). */
  | { readonly kind: "noResult"; readonly fromStep: string }
  | { readonly kind: "document" }
  | { readonly kind: "project"; readonly selector: SelectorKind }
  | { readonly kind: "stepSetting"; readonly value: unknown }
  | { readonly kind: "missing" }
  | { readonly kind: "notSet" };

export interface StepInput {
  /** The slot, placeholder or parameter name. */
  readonly name: string;
  /** The value kinds it takes; empty where the definition names none (a placeholder, a parameter). */
  readonly kinds: readonly string[];
  readonly required: boolean;
  readonly source: InputSource;
}

/**
 * The current step's inputs from today's declarations (W-4 slots, selectors, P-2 parameters),
 * so the person sees what goes in and why Run waits. Built provisionally: once P4's `prepare`
 * (ADR-0032 D7) answers readiness, its inputs and disabled reasons replace this reading.
 */
export interface InputFacts {
  readonly threadHasSubject: boolean;
  /** The runner's state of a step by progress key (T-7). */
  readonly progressOf: (progressKey: string) => StepProgressState | undefined;
}

export function inputsOfStep(step: StepInWorkflow, facts: InputFacts): readonly StepInput[] {
  if (step.step === null) {
    return [];
  }
  const definition = step.step.definition;
  const slots = Object.entries(slotsOf(definition)).map(([name, slot]): StepInput => {
    const bound = step.bindings[name];
    const producer = bound === undefined ? null : progressKeyBeside(step, bound.fromStep);
    const source: InputSource =
      bound === undefined || producer === null
        ? { kind: slot.required ? "missing" : "notSet" }
        : facts.progressOf(producer) === "skipped"
          ? { kind: "noResult", fromStep: producer }
          : { kind: "result", fromStep: producer, part: bound.part };
    return { name, kinds: slot.accepts, required: slot.required, source };
  });
  const reads = step.step.selectorReads.map((read): StepInput => {
    const subject = read.selector.kind === "subject_text";
    const source: InputSource = !subject ? { kind: "project", selector: read.selector.kind } : facts.threadHasSubject ? { kind: "document" } : { kind: "missing" };
    return { name: read.input, kinds: [], required: true, source };
  });
  const parameters = definition.kind === "tool"
    ? Object.entries(definition.parameters).map(([name, value]): StepInput => ({ name, kinds: [], required: false, source: { kind: "stepSetting", value } }))
    : [];
  return [...slots, ...reads, ...parameters];
}

function slotsOf(definition: StepDefinition): Readonly<Record<string, InputSlot>> {
  return definition.kind === "tool" ? definition.input_slots : definition.inputs;
}

/** The required inputs nothing fills: why Run waits ("Needs input"). */
export function missingInputs(inputs: readonly StepInput[]): readonly StepInput[] {
  return inputs.filter((input) => input.source.kind === "missing" || (input.required && input.source.kind === "noResult"));
}
