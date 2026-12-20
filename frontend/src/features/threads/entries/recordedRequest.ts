import type { TFunction } from "i18next";
import type { TurnRequestedPayload } from "../../../api/threads/liveMessages";

/**
 * The request a turn recorded (T-4) as one text file to review apart from the Run (#133): each input block in its
 * recorded order under its purpose, its text exactly as it was sent.
 */
export function recordedRequestText(input: TurnRequestedPayload["input"], t: TFunction): string {
  return input
    .map((block) => `=== ${t(`threads.turn.inputPurposes.${block.purpose}`)} ===\n${block.text}\n`)
    .join("\n");
}
