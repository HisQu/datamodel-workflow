import { describe, expect, it, vi } from "vitest";
import { boundedBuildCheck, buildIdOf, isOtherBuild, READ_AGAIN_AFTER_MILLISECONDS } from "./appBuild";

describe("a tab on an older build of the app (F89)", () => {
  it("never reads a reload into what it couldn't read, nor into development, where there is no build", () => {
    // The single-page fallback answers index.html's text, not a build file.
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf("<!doctype html>"))).toBe(false);
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf({ build: "" }))).toBe(false);
    expect(isOtherBuild("", buildIdOf({ build: "2026-10-28T18:00:00.000Z" }))).toBe(false);
    // counts as out of step only when the served build was read and differs.
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf({ build: "2026-10-28T18:00:00.000Z" }))).toBe(true);
    expect(isOtherBuild("2026-10-28T10:00:00.000Z", buildIdOf({ build: "2026-10-28T10:00:00.000Z" }))).toBe(false);
  });
});

// Spec: Sol's round of 17 Nov, F2: every unreadable live message asked for build.json, and a
// same build or a failed read set no bound, so a stream of them read it again and again. The
// check bounds itself for all its callers: one read in flight, then none for a while.
describe("the bounded look for a newer build", () => {
  const check = (served: () => Promise<string | null>) => {
    let clock = 0;
    const read = vi.fn(served);
    const onFound = vi.fn();
    const isNewer = boundedBuildCheck({ running: "2026-11-17T09:00:00.000Z", read, now: () => clock, onFound });
    return {
      isNewer,
      read,
      onFound,
      advance: (milliseconds: number) => {
        clock += milliseconds;
      },
    };
  };

  it("reads once for many unreadable messages, and again only after the interval", async () => {
    const { isNewer, read, advance } = check(() => Promise.resolve("2026-11-17T09:00:00.000Z"));
    expect(await Promise.all(Array.from({ length: 50 }, () => isNewer()))).toEqual(Array(50).fill(false));
    for (let message = 0; message < 50; message += 1) await isNewer();
    expect(read).toHaveBeenCalledTimes(1);
    advance(READ_AGAIN_AFTER_MILLISECONDS);
    await isNewer();
    expect(read).toHaveBeenCalledTimes(2);
    // bounds a failed read alike, and keeps a newer build found without reading again.
    {
      const failing = check(() => Promise.reject(new Error("offline")));
      for (let message = 0; message < 20; message += 1) expect(await failing.isNewer()).toBe(false);
      expect(failing.read).toHaveBeenCalledTimes(1);

      const newer = check(() => Promise.resolve("2026-11-17T18:00:00.000Z"));
      expect(await Promise.all([newer.isNewer(), newer.isNewer()])).toEqual([true, true]);
      expect(await newer.isNewer()).toBe(true);
      expect(newer.onFound).toHaveBeenCalledTimes(1);
      expect(newer.read).toHaveBeenCalledTimes(1);
    }
  });
});
