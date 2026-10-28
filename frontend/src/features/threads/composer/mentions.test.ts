import { describe, expect, it } from "vitest";
import { mentionsOf } from "./mentions";

const ENTRY = "0192f0c6-1111-7000-8000-00000000000f#12";

describe("mentions", () => {
  it("sends each entry reference once, and never a person or the agent (F70)", () => {
    const text = `compare with ${ENTRY} and ${ENTRY.toUpperCase()}, as @Ada Fictional asked`;
    expect(mentionsOf(text)).toEqual([{ kind: "entry", entry: ENTRY }]);
  });

  it("needs no mention for the agent: every message is to it", () => {
    expect(mentionsOf("What is going on?")).toEqual([]);
  });
});
