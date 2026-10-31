import type { TFunction } from "i18next";
import type { ProjectedValue } from "../../../api/threads/liveMessages";
import type { GraphRun, NodeRun } from "../model/graphRun";

/** The kinds whose size a card names in their own words; any other set is so many items. */
const COUNTED = new Set(["annotations", "instance_data", "text_units"]);

/**
 * What a card says of the Run in place of its key fact (WD-4): a step's first output as C
 * summed it up, how a text begins or how many a set holds, else what kind it is; a group
 * that stopped part way, how many of its steps are done. Nothing for a step that made
 * nothing yet.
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

/** A value at a glance, in the words of the Run view's kinds (`threads.toolTurn.valueKinds`). */
export function valueText(value: ProjectedValue, t: TFunction): string {
  if (value.text !== undefined && value.text !== null) return value.text;
  if (value.count !== undefined && value.count !== null) {
    return t(`threads.runGraph.count.${COUNTED.has(value.kind) ? value.kind : "other"}`, { count: value.count });
  }
  return t(`threads.toolTurn.valueKinds.${value.kind}`);
}
