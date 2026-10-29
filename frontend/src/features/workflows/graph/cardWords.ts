import type { TFunction } from "i18next";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { stepProgressText } from "../../threads/status/stepStateWords";
import type { CardWords } from "../model/cardGeometry";
import type { GraphNode } from "../model/workflowGraph";
import type { CardInteraction } from "./cardInteraction";
import { portWordsLength, type NodeText } from "./nodeText";

/**
 * The words a card shows that it must not cut, as the card renders them: its number and
 * kind, its chips (on request, the Thread's state, the editor's marks), whether its Edit
 * button and a chevron stand beside them, and each port's purpose and type (review round 2, R4; F40). `cardGeometry`
 * widens the card for them.
 */
export function cardWords(node: GraphNode, text: NodeText, state: StepProgressState | null, interaction: Pick<CardInteraction, "marks" | "canOpen" | "edit">, t: TFunction): CardWords {
  const { marks } = interaction;
  const chips = [
    text.optional,
    state === null ? null : stepProgressText(state, t),
    marks?.changed === true ? t("workflows.edit.changedChip") : null,
    marks !== null && marks.problemCount > 0 ? t("workflows.edit.problemChip", { count: marks.problemCount }) : null,
  ].flatMap((chip) => (chip === null ? [] : [chip.length]));
  return {
    header: (text.number === null ? 0 : text.number.length + 1) + text.kind.length,
    chips,
    chevron: interaction.canOpen,
    edit: interaction.edit !== null,
    ports: new Map(node.ports.map((port) => [port.id, portWordsLength(node, port, t)])),
  };
}
