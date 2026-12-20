import type { TFunction } from "i18next";
import { typesText } from "../../workflows/inputCards/typeWords";
import type { DisabledReason, PlannedInput, PreparedWorkflow, StepPlan } from "../../../api/content/stepPlans";

/** An input of a step's plan by its label; its name when the plan has no such input (or none yet). */
export function plannedInputLabel(plan: Pick<StepPlan, "inputs"> | null | undefined, name: string): string {
  return plan?.inputs.find((input) => input.name === name)?.label ?? name;
}

/** An input of a Workflow's start by its label: an exposed input's by name, else an asked input's by destination, else the name. */
export function workflowInputLabel(workflow: Pick<PreparedWorkflow, "inputs" | "asked">, name: string): string {
  return (
    workflow.inputs.find((input) => input.name === name)?.label ??
    workflow.asked.find((input) => input.destination === name)?.label ??
    name
  );
}

/** A step's name by its flat key, for a plan's wording. */
export type StepNameOf = (stepKey: string) => string;

/** Where an input's value comes from, in words (`threads.plan.sources`): what the server said, never decided here. */
export function sourceText(input: PlannedInput, t: TFunction, stepName: StepNameOf): string {
  const step = input.wiredFrom === null ? "" : stepName(input.wiredFrom.stepKey);
  // The project's item the step reads (Q1 option A): by its role, or the item the step names, its own default. A role
  // reads as its label (`threads.plan.roles`, PRV-091); one without a label as its key, spaced.
  if (input.source === "project_item") {
    const role = roleOf(input.value ?? input.default);
    if (role === null) return t("threads.plan.sources.step_default");
    return t("threads.plan.sources.projectRole", {
      role: t(`threads.plan.roles.${role}`, { defaultValue: role.replaceAll("_", " ") }),
    });
  }
  // Missing: a value the person can give, picked where its values are declared (#230), or something the Thread is bound to.
  const missing = !input.takesValue
    ? "missingFromThread"
    : input.domain.choices.length > 0
      ? "missingChoice"
      : "missing";
  const key = input.source === "missing" ? missing : input.source;
  return t(`threads.plan.sources.${key}`, { step });
}

/** The project role a step's own item reading names (`{"role": …}`); `null` for an item it names itself. */
function roleOf(target: unknown): string | null {
  if (typeof target !== "object" || target === null || !("role" in target)) return null;
  const role: unknown = target.role;
  return typeof role === "string" ? role : null;
}

/** A note under the source: the default a pending wire falls back to, or that a wired step gave nothing. */
export function sourceNote(input: PlannedInput, t: TFunction, stepName: StepNameOf): string | null {
  if (input.wiredFrom === null) return null;
  if (input.source === "wired_pending") {
    return input.default === null ? null : t("threads.plan.elseDefault", { value: shownValue(input.default) });
  }
  if (input.source === "workflow_default" || input.source === "step_default") {
    return t("threads.plan.gaveNothing", { step: stepName(input.wiredFrom.stepKey) });
  }
  return null;
}

/** Why a step cannot run, in words; `labelOf` names the input a reason concerns. */
export function reasonText(reason: DisabledReason, t: TFunction, labelOf: (input: string) => string): string {
  return t(`threads.plan.reasons.${reason.code}`, {
    input: reason.input === null ? "" : labelOf(reason.input),
    kinds: typesText(reason.accepts, t),
  });
}

/** "A", "A and B", "A, B and C". */
export function namesText(names: readonly string[], t: TFunction): string {
  if (names.length <= 1) return names[0] ?? "";
  return t("threads.plan.list", { first: names.slice(0, -1).join(", "), last: names[names.length - 1] });
}

export function shownValue(value: unknown): string {
  return typeof value === "string" ? value : JSON.stringify(value);
}
