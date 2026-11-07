import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ExclusiveLock } from "../../src/storage/exclusiveLock.js";
import { temporaryDirectory } from "../support/fixtures.js";
import { holdLock } from "../support/heldLock.js";

describe("looking at a lock without taking it (C1-P1 and C1-P5, 7 Nov)", () => {
  // Spec: `forget` and `status` ask whether another process holds a lock; asking creates nothing.
  it("says no for a lock file that doesn't exist, and creates none", () => {
    const file = path.join(temporaryDirectory("lock-look"), "connector-lock.sqlite");

    expect(ExclusiveLock.isHeld(file)).toBe(false);
    expect(fs.existsSync(file)).toBe(false);
  });

  // Spec: a held lock reads as held while its holder lives, and as free once it ended; looking takes
  // nothing, so the lock can be taken right after.
  it("says yes while another process holds the lock, no once it ended, and leaves it free to take", async () => {
    const file = path.join(temporaryDirectory("lock-look"), "connector-lock.sqlite");
    const holder = await holdLock(file);

    expect(ExclusiveLock.isHeld(file)).toBe(true);
    await holder.kill();
    expect(ExclusiveLock.isHeld(file)).toBe(false);
    ExclusiveLock.acquire(file, 0).release();
  });
});
