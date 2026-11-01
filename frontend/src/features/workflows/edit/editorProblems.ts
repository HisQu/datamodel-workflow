import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { DefinitionProblem } from "../../../api/content/authoring/processAuthoringApi";
import { definitionPath } from "../../processAuthoring/draft/useDefinitionCheck";
import { forwardBindings } from "../model/workflowPorts";

/**
 * Problems of a Workflow draft by step key (AU-6: "validation marks nodes with problems"):
 * the server's, whose paths name a step by its position (`steps.2.input_bindings…`), and
 * the editor's own, which it sees before the server answers: bindings that point forward
 * after a move. Whether a required input is filled is module B's to say, as it alone reads
 * defaults (WD-1+3 D-7). Problems at no step are kept apart, except those at the Workflow's
 * own name and description, which their fields show (WD-1+3 4c): they count, once.
 */
export interface EditorProblems {
  readonly byKey: ReadonlyMap<string, readonly string[]>;
  readonly general: readonly string[];
  readonly count: number;
}

/** The Workflow's own name and description, in each language: the paths its text fields show problems at. */
const OWN_TEXTS = /^(?:name|description|translations)(?:\.|$)/;

export function editorProblems(
  draft: WorkflowContent,
  serverProblems: readonly DefinitionProblem[],
  describe: { readonly forward: (slot: string) => string },
): EditorProblems {
  const byKey = new Map<string, string[]>();
  const general: string[] = [];
  const add = (key: string, message: string) => {
    const messages = byKey.get(key) ?? [];
    if (!messages.includes(message)) {
      messages.push(message);
    }
    byKey.set(key, messages);
  };
  let atTexts = 0;
  for (const problem of serverProblems) {
    const path = definitionPath(problem);
    const index = /^steps\.(\d+)(\.|$)/.exec(path)?.[1];
    const key = index === undefined ? undefined : draft.steps[Number(index)]?.key;
    if (OWN_TEXTS.test(path)) {
      atTexts += 1;
    } else if (key === undefined) {
      general.push(problem.message);
    } else {
      add(key, problem.message);
    }
  }
  for (const { key, slot } of forwardBindings(draft)) {
    add(key, describe.forward(slot));
  }
  const count = atTexts + general.length + [...byKey.values()].reduce((sum, messages) => sum + messages.length, 0);
  return { byKey, general, count };
}
