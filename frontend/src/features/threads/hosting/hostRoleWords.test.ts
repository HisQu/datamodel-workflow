import { describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import { hostRoleText } from "./hostRoleWords";

const TEXTS: readonly Parameters<typeof hostRoleText>[1][] = [
  "offerTitle",
  "offerExplanation",
  "accept",
  "takeOver",
  "askTitle",
  "askExplanation",
  "requestFrom",
  "handOffTitle",
  "handOffDescription",
  "nonePaired",
];
/** What only a Run whose agent runs on a PC may say: an agent, or the subscription and account it runs with. */
const AGENT_CLAIMS = /agent|subscription|Abonnement|(their|your) account|deren Konto|Ihrem Konto/i;
const PC = /\bPC\b/;

/** Each host-role text of a Run with these needs, in both languages. */
function textsFor(
  needs: { connector: boolean; llm: boolean },
  texts: readonly Parameters<typeof hostRoleText>[1][] = TEXTS,
): readonly string[] {
  return ["en", "de"].flatMap((lng) =>
    texts.map((text) => i18n.t(hostRoleText({ needs }, text), { lng, host: "Fictional Host", name: "Fictional Name" })),
  );
}

// Spec: Johannes, 16 Nov (package run-needs-honest), and Sol on a7efba949, P2 2: the host-role texts say nothing false
// about a PC, an agent, an account or a subscription; what is true follows module C's two needs.
describe("the host role's texts", () => {
  it("name no PC, agent or subscription on a Run that needs no connector", () => {
    expect(
      textsFor({ connector: false, llm: false }).filter((text) => PC.test(text) || AGENT_CLAIMS.test(text)),
    ).toEqual([]);
    // say its tools run on the PC, with no agent, account or subscription, on a Run that uses a connector and no LLM.
    expect(textsFor({ connector: true, llm: false }).filter((text) => AGENT_CLAIMS.test(text))).toEqual([]);
    expect(
      textsFor({ connector: true, llm: false }, [
        "offerExplanation",
        "askExplanation",
        "handOffDescription",
        "nonePaired",
      ]).filter((text) => !PC.test(text)),
    ).toEqual([]);
    // say its agent runs on the PC on a Run whose agent runs on a connector.
    expect(
      textsFor({ connector: true, llm: true }, [
        "offerExplanation",
        "askExplanation",
        "handOffDescription",
        "nonePaired",
      ]).filter((text) => !/agent/i.test(text)),
    ).toEqual([]);
  });
});
