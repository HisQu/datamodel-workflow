import { describe, expect, it } from "vitest";
import { addressesAgent, mentionsOf } from "./mentions";

const ADA = { userId: "0192f0c6-0000-7000-8000-0000000000a1", displayName: "Ada Fictional" };
const BORIS = { userId: "0192f0c6-0000-7000-8000-0000000000b2", displayName: "Boris Imaginary" };
const ENTRY = "0192f0c6-1111-7000-8000-00000000000f#12";
const AGENT = "@agent";

describe("mentions", () => {
  it("addresses the agent the way the server does, ignoring case", () => {
    expect(addressesAgent("@agent please summarise", AGENT)).toBe(true);
    expect(addressesAgent("Thanks, @Agent!", AGENT)).toBe(true);
    expect(addressesAgent("The agent did well.", AGENT)).toBe(false);
  });

  it("follows the installation's agent mention, not the shipped default", () => {
    expect(addressesAgent("@KI bitte zusammenfassen", "@ki")).toBe(true);
    expect(addressesAgent("@agent please", "@ki")).toBe(false);
    expect(mentionsOf("!bot, look", [], "!bot")).toEqual([{ kind: "agent" }]);
  });

  it("sends the agent, picked members still named, and entry references once each", () => {
    const text = `@agent compare with ${ENTRY} and ${ENTRY.toUpperCase()}, as @Ada Fictional asked`;
    expect(mentionsOf(text, [ADA, BORIS, ADA], AGENT)).toEqual([
      { kind: "agent" },
      { kind: "user", user_id: ADA.userId },
      { kind: "entry", entry: ENTRY },
    ]);
  });

  it("drops a picked member whose name was deleted from the text", () => {
    expect(mentionsOf("Never mind.", [ADA], AGENT)).toEqual([]);
  });
});
