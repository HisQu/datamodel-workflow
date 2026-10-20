import { describe, expect, it } from "vitest";
import { readableChangeSetTitle } from "./changeSetTitle";

describe("readableChangeSetTitle", () => {
  it("drops the saved-run suffix and keeps any other title as it is", () => {
    expect(readableChangeSetTitle("Model: two petitions (1450) (saved run 01a15820-420c-70b1-adc9-de792184bf5a)")).toBe(
      "Model: two petitions (1450)",
    );
    expect(readableChangeSetTitle("Petitions (1450)")).toBe("Petitions (1450)");
  });
});
