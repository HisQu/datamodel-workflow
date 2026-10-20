import { describe, expect, it } from "vitest";
import { reflowText } from "./statementText";

describe("reflowText", () => {
  it("joins wrapped lines and keeps blank lines as paragraph breaks", () => {
    expect(reflowText("An occurrence asserted\n  by a factoid.\n\nEvents may be\nlegal.\n")).toBe("An occurrence asserted by a factoid.\n\nEvents may be legal.");
  });

  it("leaves a one-line text as it is", () => {
    expect(reflowText("Ereignis")).toBe("Ereignis");
  });
});
