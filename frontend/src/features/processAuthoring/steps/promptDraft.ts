import { itemReferenceAt, type ItemEdit } from "../../../api/content/changeSetsApi";
import type { StepDefinition } from "../../../api/content/authoring/stepDecoders";
import { stepContentOf } from "./stepDefinitions";

/**
 * The prompt of an agent step being written (AU-4): an existing prompt version, or a new
 * prompt saved with the step in the same change set. A new prompt gets its item ID in the
 * browser, so the step's commit can pin the version the prompt's commit wrote.
 */
export type PromptDraft =
  | { readonly kind: "existing"; /** `""` while none is chosen. */ readonly reference: string }
  | {
      readonly kind: "new";
      readonly itemId: string;
      readonly name: string;
      readonly description: string;
      readonly text: string;
    };

/** The prompt of a step that is not an agent step, or of a new agent step: none chosen. */
export const NO_PROMPT: PromptDraft = { kind: "existing", reference: "" };

export function promptDraftOf(reference: string): PromptDraft {
  return { kind: "existing", reference };
}

/** The edit that creates a new prompt; `null` for an existing one or none. */
export function newPromptEdit(
  prompt: PromptDraft | null,
  fallbackName: string,
): (ItemEdit & { readonly operation: "create"; readonly item_id: string }) | null {
  if (prompt?.kind !== "new") {
    return null;
  }
  const name = prompt.name.trim() === "" ? fallbackName : prompt.name.trim();
  return {
    operation: "create",
    item_id: prompt.itemId,
    intent: "new",
    content: {
      kind: "prompt",
      name,
      ...(prompt.description === "" ? {} : { description: prompt.description }),
      text: prompt.text,
    },
  };
}

/** The prompt version a step saved on `head` pins (`null`: on `main`): a new prompt's there, else the `chosen` one. */
export async function promptAt(project: string, head: string | null, draft: PromptDraft | null, chosen: string | null) {
  return draft?.kind === "new" ? itemReferenceAt(project, head, draft.itemId) : chosen;
}

/**
 * The step as the person left it, for the agent ("Ask the agent", AU-2): a prompt or agent
 * instructions written in the form and not yet saved stand, as their text, where the step will
 * pin their version, so nothing the person wrote is left out of what the agent is asked about.
 */
export function stepAsWritten(
  step: StepDefinition,
  prompt: PromptDraft | null,
  instructions: PromptDraft | null,
  names: { readonly prompt: string; readonly instructions: string },
): unknown {
  const written = (draft: PromptDraft | null, name: string) => newPromptEdit(draft, name)?.content;
  if (step.kind !== "agent") return stepContentOf(step);
  const newPrompt = written(prompt, names.prompt);
  const newInstructions = written(instructions, names.instructions);
  return {
    kind: "step",
    definition: {
      ...step,
      ...(newPrompt === undefined ? {} : { prompt: newPrompt }),
      ...(newInstructions === undefined ? {} : { agent_instructions: newInstructions }),
    },
  };
}
