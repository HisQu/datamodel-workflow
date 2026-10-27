import { describe, expect, it } from "vitest";
import type { ContentVersion } from "../../api/content/workflowsApi";
import { resolveModelVersion, versionName } from "./modelVersions";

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

describe("resolveModelVersion", () => {
  const version = (commit: string) => ({ commit }) as ContentVersion;
  const versions = [version("c2"), version("c1")];

  it("shows the latest when the address names none", () => {
    expect(resolveModelVersion(versions, null)).toMatchObject({ commit: "c2", isLatest: true });
  });

  it("keeps a pinned version that is older than the listed page", () => {
    expect(resolveModelVersion(versions, "c0")).toEqual({ commit: "c0", listed: undefined, isLatest: false });
  });

  it("has nothing to show before the project's first version", () => {
    expect(resolveModelVersion([], null)).toBeNull();
  });
});
