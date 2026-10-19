import { describe, expect, it } from "vitest";
import { addressesAgent, insertMention, matchingCandidates, mentionQueryAt, mentionsOf } from "./mentions";

const ADA = { userId: "0192f0c6-0000-7000-8000-0000000000a1", displayName: "Ada Fictional" };
const BORIS = { userId: "0192f0c6-0000-7000-8000-0000000000b2", displayName: "Boris Imaginary" };
const ENTRY = "0192f0c6-1111-7000-8000-00000000000f#12";
const AGENT = "@agent";
const AGENT_CANDIDATE = { kind: "agent", mention: AGENT } as const;

describe("mentions", () => {
  it("addresses the agent the way the server does, ignoring case", () => {
    expect(addressesAgent("@agent please summarise", AGENT)).toBe(true);
    expect(addressesAgent("Thanks, @Agent!", AGENT)).toBe(true);
    expect(addressesAgent("The agent did well.", AGENT)).toBe(false);
  });

  it("follows the installation's agent mention, not the shipped default", () => {
    expect(addressesAgent("@KI bitte zusammenfassen", "@ki")).toBe(true);
    expect(addressesAgent("@agent please", "@ki")).toBe(false);
    expect(matchingCandidates("k", [], "@ki")).toEqual([{ kind: "agent", mention: "@ki" }]);
    expect(matchingCandidates("", [], "!bot")).toEqual([]);
    expect(mentionsOf("!bot, look", [], "!bot")).toEqual([{ kind: "agent" }]);
  });

  it("finds the mention being typed at the caret", () => {
    expect(mentionQueryAt("Hello @ad", 9)).toEqual({ start: 6, query: "ad" });
    expect(mentionQueryAt("@", 1)).toEqual({ start: 0, query: "" });
    expect(mentionQueryAt("mail@example", 12)).toBeNull();
    expect(mentionQueryAt("@ada said hi", 12)).toBeNull();
  });

  it("offers the agent and members whose name or a word of it matches", () => {
    expect(matchingCandidates("ag", [ADA, BORIS], AGENT)).toEqual([AGENT_CANDIDATE]);
    expect(matchingCandidates("imag", [ADA, BORIS], AGENT)).toEqual([{ kind: "user", ...BORIS }]);
    expect(matchingCandidates("", [ADA], AGENT)).toEqual([AGENT_CANDIDATE, { kind: "user", ...ADA }]);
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
