import { describe, expect, it } from "vitest";
import { compareVersionLikeDesc } from "./versionSort";

describe("compareVersionLikeDesc", () => {
  it("orders semantic versions in descending order", () => {
    const values = ["1.5.8", "1.12.0", "1.9.3"];
    values.sort(compareVersionLikeDesc);
    expect(values).toEqual(["1.12.0", "1.9.3", "1.5.8"]);
  });

  it("extracts and sorts versions embedded in URL-like strings", () => {
    const values = [
      "https://example.org/releases/v1.4.0/notes",
      "v1.10.0",
      "1.9.0",
    ];
    values.sort(compareVersionLikeDesc);
    expect(values).toEqual([
      "v1.10.0",
      "1.9.0",
      "https://example.org/releases/v1.4.0/notes",
    ]);
  });

  it("keeps invalid version strings behind valid version values", () => {
    const values = ["https://example.org/no-version", "1.2.0", "abc"];
    values.sort(compareVersionLikeDesc);
    expect(values[0]).toBe("1.2.0");
  });
});

