import type { TFunction } from "i18next";
import type { PlannedInput } from "../../../api/content/stepPlans";
import type { ItemAtVersion } from "../../threads/prepare";
import { editTarget } from "../graph/editTarget";
import { sourceItemKind } from "../model/graphSources";
import type { SourceGraphNode } from "../model/workflowGraph";
import { itemTypeText, typesText } from "./typeWords";

/**
 * One input card's facts (F61, F56), built here once for both places that show inputs: the
 * Workflow graph's input band and a step's inputs in a Thread. Each card shows its type in
 * DMW's ontology, never "Item" or "Type not declared"; its readable version (ADR-0033),
 * never a hash; whether it was made by hand or by a Workflow; and Edit, which opens the
 * edit Thread on the item (F51, F36). The graph lays the facts out on its fixed-size cards,
 * a step on `InputCard`.
 */
export interface InputCardFacts {
  /** Its type in words, such as "Label list" or "Several: Competency question". */
  readonly type: string;
  /** Such as `1.2.0`; `null` where the item has none. */
  readonly version: string | null;
  /** "Made by hand" or "Made by ‹Workflow›"; `null` where DMW doesn't record it. */
  readonly origin: string | null;
  /** The item Edit opens the edit Thread on; `null`: no Edit. */
  readonly edit: ItemAtVersion | null;
}

/** A source in the graph's input band; `edits`: the view has a project to edit in. */
export function sourceCardFacts(node: SourceGraphNode, title: string, edits: boolean, t: TFunction): InputCardFacts {
  return { type: itemTypeText(sourceItemKind(node), t), version: node.version, origin: sourceOrigin(node, t), edit: edits ? editTarget(node, title) : null };
}

/**
 * A step's input from its plan (ADR-0032 D7): its declared types, and the item picked for
 * it, which Edit opens. A value's version and origin are the item's, so only a picked item
 * has them.
 */
export function plannedCardFacts(input: PlannedInput, picked: ItemAtVersion | null, t: TFunction): InputCardFacts {
  return { type: typesText(input.accepts, t), version: null, origin: null, edit: picked };
}

/** "Version 1.2.0 · Made by hand": the line a card shows under its name; `null` when it knows neither. */
export function inputCardMeta(facts: Pick<InputCardFacts, "version" | "origin">, t: TFunction): string | null {
  const parts = [facts.version === null ? null : t("workflows.inputCard.version", { version: facts.version }), facts.origin].filter((part) => part !== null);
  return parts.length === 0 ? null : parts.join(" · ");
}

/** Only an artifact records what made its version: a Workflow run, or a person by hand. */
function sourceOrigin(node: SourceGraphNode, t: TFunction): string | null {
  if (node.kind !== "artifact") return null;
  const { madeBy } = node.artifact;
  // A Workflow that only proposes the artifact (`declared`) did not make this version: it opens in place.
  return madeBy === null ? t("workflows.node.madeByHand") : t("workflows.node.madeBy", { workflow: node.producer?.name ?? madeBy.workflow });
}
