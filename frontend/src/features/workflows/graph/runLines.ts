import type { TFunction } from "i18next";
import { valueText } from "../../threads/status/valueText";
import type { GraphRun, NodeRun } from "../model/graphRun";

/**
 * What a card says of the Run in place of its key fact (WD-4): a step's first output as C
 * summed it up (`valueText`); a group that stopped part way, how many of its steps are done.
 * Nothing for a step that made nothing yet.
 */
export function runCardLines(run: GraphRun, t: TFunction): ReadonlyMap<string, string> {
  return new Map([...run].flatMap(([nodeId, facts]) => {
    const line = runLine(facts, t);
    return line === null ? [] : [[nodeId, line] as const];
  }));
}

function runLine({ attempt, group }: NodeRun, t: TFunction): string | null {
  if (group !== null) {
    return group.settled > 0 && group.settled < group.steps ? t("threads.runGraph.groupSettled", { settled: group.settled, steps: group.steps }) : null;
  }
  const made = attempt?.outputs?.[0];
  return made === undefined ? null : valueText(made, t);
}
