import { expect, it } from "vitest";
import type { TurnRequestedPayload } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { recordedRequestText } from "./recordedRequest";

// Spec: #133: the exact recorded request of a turn downloads as one text file, each block under its purpose.
it("writes each recorded block's text unchanged, in its order, under its purpose", () => {
  const input = [
    { purpose: "step_instructions", text: "Annotate the fictional charter.\n" },
    { purpose: "step_prompt", text: "Charter 7: Abbot Fictus grants a mill." },
  ] as TurnRequestedPayload["input"];
  expect(recordedRequestText(input, i18n.getFixedT("en"))).toBe(
    "=== Step's agent instructions ===\nAnnotate the fictional charter.\n\n\n=== Step prompt ===\nCharter 7: Abbot Fictus grants a mill.\n",
  );
});
