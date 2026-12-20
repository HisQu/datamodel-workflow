import type { MissingItem, RoundRerun, SentItems } from "../../../api/knowledgeData/readingRoundsApi";
import { labelMeaning, type LabelListNames } from "../../annotation";

/** An item a reader may send: it says something and names its kind. */
export function sendable(item: MissingItem): boolean {
  return (item.description.trim() !== "" || item.quote.trim() !== "") && item.slotType !== "";
}

/**
 * What the lead's rerun sends the agent (the owner, 15 Dec: "the admin take that and rerun it"): the
 * reader's items one per line, each under its kind's name and meaning as the round's list gives them, the
 * words it is about quoted.
 */
export function rerunMessage(intro: string, items: readonly MissingItem[], kinds: LabelListNames | null): string {
  const lines = items.filter(sendable).map((item) => {
    const name = kinds?.labels.get(item.slotType) ?? item.slotType;
    const meaning = labelMeaning(kinds, item.slotType);
    const kind = meaning === name ? name : `${name} (${meaning})`;
    const said = [item.description.trim(), item.quote.trim() === "" ? "" : `"${item.quote.trim()}"`].filter(
      (part) => part !== "",
    );
    return `- ${kind}: ${said.join(" ")}`;
  });
  return [intro, ...lines].join("\n");
}

/** Whether a rerun took these sent items; sent again after it, they wait anew. */
export function takenBy(sent: SentItems, reruns: readonly RoundRerun[]): RoundRerun | undefined {
  return reruns.find((rerun) => rerun.reader === sent.annotator && rerun.stagedAt === sent.stagedAt);
}
