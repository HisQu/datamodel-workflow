import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { DefinitionProblem } from "../../../api/content/authoring/processAuthoringApi";
import { definitionPath } from "../../processAuthoring/draft/useDefinitionCheck";
import { forwardBindings, unboundRequiredInputs, type PortCatalogue } from "../model/workflowPorts";

/**
 * Problems of a Workflow draft by step key (AU-6: "validation marks nodes with problems"):
 * the server's, whose paths name a step by its position (`steps.2.input_bindings…`), and
 * the editor's own, which it sees before the server answers: bindings that point forward
 * after a move, and required inputs left unbound. Problems at no step are kept apart.
 */
export interface EditorProblems {
  readonly byKey: ReadonlyMap<string, readonly string[]>;
  readonly general: readonly string[];
  readonly count: number;
}

export function editorProblems(
  draft: WorkflowContent,
  ports: PortCatalogue,
  serverProblems: readonly DefinitionProblem[],
  describe: { readonly forward: (slot: string) => string; readonly unbound: (slot: string) => string },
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
  for (const problem of serverProblems) {
    const index = /^steps\.(\d+)(\.|$)/.exec(definitionPath(problem))?.[1];
    const key = index === undefined ? undefined : draft.steps[Number(index)]?.key;
    if (key === undefined) {
      general.push(problem.message);
    } else {
      add(key, problem.message);
    }
  }
  for (const { key, slot } of forwardBindings(draft)) {
    add(key, describe.forward(slot));
  }
  for (const { key, slot } of unboundRequiredInputs(draft, ports)) {
    add(key, describe.unbound(slot));
  }
  const count = general.length + [...byKey.values()].reduce((sum, messages) => sum + messages.length, 0);
  return { byKey, general, count };
}
