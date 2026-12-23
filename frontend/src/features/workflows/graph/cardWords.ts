import type { TFunction } from "i18next";
import type { StepDisplayState } from "../../../api/threads/liveMessages";
import { stepStateText } from "../../threads/status/stepStateWords";
import type { CardWords } from "../model/cardGeometry";
import type { GraphNode } from "../model/workflowGraph";
import type { CardInteraction } from "./cardInteraction";
import { portWordsLength, type NodeText } from "./nodeText";
import { addsPersonInputMark, stepKindOfDefinition } from "./stepKind";

/**
 * The words a card shows that it must not cut, as the card renders them: its number and
 * kind, with the kind mark's icons (its kind's, and the raised hand when `needsPerson` adds it),
 * its chips (on request, the Run's state, the editor's marks), whether its Edit
 * button and a chevron stand beside them, and each port's purpose and type (review round 2, R4; F40). `cardGeometry`
 * widens the card for them.
 */
export function cardWords(
  node: GraphNode,
  text: NodeText,
  state: StepDisplayState | null,
  interaction: Pick<CardInteraction, "marks" | "canOpen" | "edit">,
  needsPerson: boolean,
  t: TFunction,
): CardWords {
  const { marks } = interaction;
  const definitionKind = node.kind === "step" && node.step !== null ? node.step.definition.kind : null;
  const icons =
    definitionKind === null || stepKindOfDefinition(definitionKind) === null
      ? 0
      : addsPersonInputMark(definitionKind, needsPerson)
        ? 2
        : 1;
  const chips = [
    text.optional,
    state === null ? null : stepStateText(state, t),
    marks?.changed === true ? t("workflows.edit.changedChip") : null,
    marks !== null && marks.problemCount > 0 ? t("workflows.edit.problemChip", { count: marks.problemCount }) : null,
  ].flatMap((chip) => (chip === null ? [] : [chip.length]));
  return {
    header: (text.number === null ? 0 : text.number.length + 1) + text.kind.length,
    icons,
    chips,
    chevron: interaction.canOpen,
    edit: interaction.edit !== null,
    ports: new Map(node.ports.map((port) => [port.id, portWordsLength(node, port, t)])),
  };
}
