import { describe, expect, it } from "vitest";
import { buildIdOf, isOtherBuild } from "./appBuild";

describe("a tab on an older build of the app (F89)", () => {
  it("counts as out of step only when the served build was read and differs", () => {
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf({ build: "2026-10-28T18:00:00.000Z" }))).toBe(true);
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf({ build: "2026-10-28T10:00:00.000Z" }))).toBe(false);
  });

  it("never reads a reload into what it couldn't read, nor into development, where there is no build", () => {
    // The single-page fallback answers index.html's text, not a build file.
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf("<!doctype html>"))).toBe(false);
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf({ build: "" }))).toBe(false);
    expect(isOtherBuild("", buildIdOf({ build: "2026-10-28T18:00:00.000Z" }))).toBe(false);
  });
});
