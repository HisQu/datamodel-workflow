import { describe, expect, it } from "vitest";
import { mentionsOf } from "./mentions";

const ADA = { userId: "0192f0c6-0000-7000-8000-0000000000a1", displayName: "Ada Fictional" };
const BORIS = { userId: "0192f0c6-0000-7000-8000-0000000000b2", displayName: "Boris Imaginary" };
const ENTRY = "0192f0c6-1111-7000-8000-00000000000f#12";
describe("mentions", () => {
  it("sends every message to the agent, whether or not it names it (OW-01)", () => {
    expect(mentionsOf("What is going on?", [])).toEqual([{ kind: "agent" }]);
  });

  it("sends the agent, picked members still named, and entry references once each", () => {
    const text = `compare with ${ENTRY} and ${ENTRY.toUpperCase()}, as @Ada Fictional asked`;
    expect(mentionsOf(text, [ADA, BORIS, ADA])).toEqual([
      { kind: "agent" },
      { kind: "user", user_id: ADA.userId },
      { kind: "entry", entry: ENTRY },
    ]);
  });

  it("drops a picked member whose name was deleted from the text", () => {
    expect(mentionsOf("Never mind.", [ADA])).toEqual([{ kind: "agent" }]);
  });
});
