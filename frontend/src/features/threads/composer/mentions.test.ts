import { describe, expect, it } from "vitest";
import { addressesAgent, insertMention, matchingCandidates, mentionQueryAt, mentionsOf } from "./mentions";

const ADA = { userId: "0192f0c6-0000-7000-8000-0000000000a1", displayName: "Ada Fictional" };
const BORIS = { userId: "0192f0c6-0000-7000-8000-0000000000b2", displayName: "Boris Imaginary" };
const ENTRY = "0192f0c6-1111-7000-8000-00000000000f#12";

describe("mentions", () => {
  it("addresses the agent the way the server does, ignoring case", () => {
    expect(addressesAgent("@agent please summarise")).toBe(true);
    expect(addressesAgent("Thanks, @Agent!")).toBe(true);
    expect(addressesAgent("The agent did well.")).toBe(false);
  });

  it("finds the mention being typed at the caret", () => {
    expect(mentionQueryAt("Hello @ad", 9)).toEqual({ start: 6, query: "ad" });
    expect(mentionQueryAt("@", 1)).toEqual({ start: 0, query: "" });
    expect(mentionQueryAt("mail@example", 12)).toBeNull();
    expect(mentionQueryAt("@ada said hi", 12)).toBeNull();
  });

  it("offers the agent and members whose name or a word of it matches", () => {
    expect(matchingCandidates("ag", [ADA, BORIS])).toEqual([{ kind: "agent" }]);
    expect(matchingCandidates("imag", [ADA, BORIS])).toEqual([{ kind: "user", ...BORIS }]);
    expect(matchingCandidates("", [ADA])).toEqual([{ kind: "agent" }, { kind: "user", ...ADA }]);
  });

  it("inserts the chosen mention in place of the query", () => {
    const text = "Ask @bo about it";
    const query = mentionQueryAt(text, 7);
    expect(query).not.toBeNull();
    if (query !== null) {
      expect(insertMention(text, query, 7, { kind: "user", ...BORIS })).toEqual({
        text: "Ask @Boris Imaginary  about it",
        caret: 21,
      });
    }
  });

  it("sends the agent, picked members still named, and entry references once each", () => {
    const text = `@agent compare with ${ENTRY} and ${ENTRY.toUpperCase()}, as @Ada Fictional asked`;
    expect(mentionsOf(text, [ADA, BORIS, ADA])).toEqual([
      { kind: "agent" },
      { kind: "user", user_id: ADA.userId },
      { kind: "entry", entry: ENTRY },
    ]);
  });

  it("drops a picked member whose name was deleted from the text", () => {
    expect(mentionsOf("Never mind.", [ADA])).toEqual([]);
  });
});
