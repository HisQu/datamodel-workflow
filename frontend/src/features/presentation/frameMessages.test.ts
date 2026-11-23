import { describe, expect, it } from "vitest";

import { heightOfMessage } from "./frameMessages";

describe("a framed presentation page's height (one scrollbar, the workspace's)", () => {
  it("is read from the page's own message, in whole CSS pixels", () => {
    expect(heightOfMessage({ type: "dmw-presentation-height", height: 2400 })).toBe(2400);
  });

  it("is refused when it is not a bounded positive whole number, or another message", () => {
    for (const data of [
      { type: "dmw-presentation-height", height: 0 },
      { type: "dmw-presentation-height", height: -5 },
      { type: "dmw-presentation-height", height: 12.5 },
      { type: "dmw-presentation-height", height: "300" },
      { type: "dmw-presentation-height", height: 10_000_000 },
      { type: "dmw-term", height: 300 },
      null,
      "dmw-presentation-height",
    ]) expect(heightOfMessage(data)).toBeNull();
  });
});
