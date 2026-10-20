import { describe, expect, it } from "vitest";
import { versionName } from "./modelVersions";

describe("versionName", () => {
  it("names a merge by its change set, without the saved-run suffix or the trailers", () => {
    expect(versionName("Merge change set 'Model: two petitions (1450) (saved run 01a15820-420c)'\n\nDMW-Change-Set: 01a1\n")).toBe(
      "Model: two petitions (1450)",
    );
  });

  it("keeps any other subject", () => {
    expect(versionName("Create project content\n")).toBe("Create project content");
  });
});
