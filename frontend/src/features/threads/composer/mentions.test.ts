import { describe, expect, it } from "vitest";
import { mentionsOf } from "./mentions";

const ENTRY = "0192f0c6-1111-7000-8000-00000000000f#12";

describe("mentions", () => {
  it("sends each entry reference once, and never a person or the agent (F70)", () => {
    const text = `compare with ${ENTRY} and ${ENTRY.toUpperCase()}, as @Ada Fictional asked`;
    expect(mentionsOf(text)).toEqual([{ kind: "entry", entry: ENTRY }]);
    // needs no mention for the agent: every message is to it.
    expect(mentionsOf("What is going on?")).toEqual([]);
  });

  it("gives the agent each picked tool still in the text, once, and none deleted from it (W2-6)", () => {
    const expand = {
      reference: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@" + "a".repeat(40),
      name: "expand_abbreviations",
    };
    const other = { reference: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9b@" + "b".repeat(40), name: "fictional_other" };
    expect(mentionsOf(`Expand this with ${expand.reference}`, [expand, other, expand])).toEqual([
      { kind: "tool", tool: expand.reference },
    ]);
  });
});
