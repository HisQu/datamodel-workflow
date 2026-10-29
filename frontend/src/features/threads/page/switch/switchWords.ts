import type { TFunction } from "i18next";
import type { DisabledReason } from "../../../../api/content/stepPlans";
import type { MadeOutput, SwitchWorkflow } from "../../../../api/threads/workflowSwitchApi";
import { kindsText } from "../../../workflows/inputCards/typeWords";
import { namesText, reasonText } from "../../stepPlans/planText";

/**
 * What a Workflow a Thread can switch to does with what the Thread has (F126), in words: the
 * outputs it uses, the inputs its first step still misses, and those a later step asks for
 * when it is due (W-7 B). The server decides all of it; this words it.
 */
export interface SwitchSummary {
  /** The outputs made so far it carries, each named once: "Text from “Write notes”". */
  readonly uses: readonly string[];
  /** Labels of the first step's inputs nothing fills yet: given before switching. */
  readonly missingNow: readonly string[];
  /** Labels of later steps' inputs nothing fills yet: asked at their step. */
  readonly neededLater: readonly string[];
  /** Anything else that keeps it from starting, such as a value that doesn't fit, in words. */
  readonly problems: readonly string[];
}

/** An output made so far, in words: its kind and the step that made it. */
export function madeText(made: MadeOutput, t: TFunction): string {
  const kind = kindsText([made.kind], t);
  return made.stepName === null ? kind : t("threads.switch.madeBy", { kind, step: made.stepName });
}

export function switchSummary(workflow: SwitchWorkflow, made: readonly MadeOutput[], t: TFunction): SwitchSummary {
  const firstStep = workflow.steps[0]?.stepKey ?? null;
  const exposed = new Map(workflow.inputs.map((input) => [input.name, input]));
  const asked = new Map(workflow.asked.map((input) => [input.destination, input]));
  const labelOf = (input: string) => exposed.get(input)?.label ?? asked.get(input)?.label ?? input;
  const stepOf = (input: string) => stepOfDestination(exposed.get(input)?.destination ?? input);
  const missingNow: string[] = [];
  const neededLater: string[] = [];
  const problems: string[] = [];
  for (const reason of workflow.reasons) {
    if (isMissing(reason) && reason.input !== null) {
      (stepOf(reason.input) === firstStep ? missingNow : neededLater).push(labelOf(reason.input));
    } else {
      problems.push(reasonText(reason, t, labelOf));
    }
  }
  const used = [...new Set(workflow.carried.map((carried) => carried.output))];
  return {
    uses: used.flatMap((index) => (made[index] === undefined ? [] : [madeText(made[index], t)])),
    missingNow: unique(missingNow),
    neededLater: unique(neededLater),
    problems,
  };
}

/** The summary as the lines under a Workflow's card. */
export function switchSummaryLines(summary: SwitchSummary, t: TFunction): string[] {
  return [
    ...(summary.uses.length === 0 ? [] : [t("threads.switch.uses", { outputs: namesText(summary.uses, t) })]),
    ...(summary.missingNow.length === 0 ? [] : [t("threads.switch.missingNow", { inputs: quoted(summary.missingNow, t) })]),
    ...(summary.neededLater.length === 0 ? [] : [t("threads.switch.neededLater", { inputs: quoted(summary.neededLater, t) })]),
  ];
}

/** Why the switch can't be made yet, in one sentence; `null` when it can. */
export function switchBlocker(summary: SwitchSummary, t: TFunction): string | null {
  const sentences = [
    ...(summary.missingNow.length === 0 ? [] : [t("threads.switch.missingNow", { inputs: quoted(summary.missingNow, t) })]),
    ...summary.problems,
  ];
  return sentences.length === 0 ? null : sentences.map((sentence) => (sentence.endsWith(".") ? sentence : `${sentence}.`)).join(" ");
}

/** The label of a Workflow's step input by its destination: as it exposes it, asks for it, or the step plans it. */
export function inputLabel(workflow: SwitchWorkflow, destination: string): string {
  const step = stepOfDestination(destination);
  const name = destination.slice(step.length + 1);
  return (
    workflow.inputs.find((input) => input.destination === destination)?.label ??
    workflow.asked.find((input) => input.destination === destination)?.label ??
    workflow.steps.find((plan) => plan.stepKey === step)?.inputs.find((input) => input.name === name)?.label ??
    name
  );
}

/** The flat step key of a destination `<flat step key>.<input>`; a flat key may hold dots. */
export function stepOfDestination(destination: string): string {
  const cut = destination.lastIndexOf(".");
  return cut < 0 ? destination : destination.slice(0, cut);
}

function isMissing(reason: DisabledReason): boolean {
  return reason.code === "missing_input" || reason.code === "missing_context";
}

function quoted(labels: readonly string[], t: TFunction): string {
  return namesText(labels.map((label) => t("threads.prepare.run.quoted", { input: label })), t);
}

function unique(values: readonly string[]): string[] {
  return [...new Set(values)];
}
