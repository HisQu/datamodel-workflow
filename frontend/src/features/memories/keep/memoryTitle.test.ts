import { describe, expect, it } from "vitest";
import { suggestedMemoryTitle } from "./memoryTitle";

describe("the title suggested for a kept passage", () => {
  it("keeps a short passage whole, on one line, without Markdown marks", () => {
    expect(suggestedMemoryTitle("Dates before 1582:\n**Julian** calendar")).toBe("Dates before 1582: Julian calendar");
  });

  it("cuts a long passage at a word", () => {
    const title = suggestedMemoryTitle(
      "We model the petitioner as a role, not a subclass, because a person petitions once.",
    );
    expect(title).toBe("We model the petitioner as a role, not a subclass, because…");
    expect(title.length).toBeLessThanOrEqual(61);
  });
});
