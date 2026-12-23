import { describe, expect, it } from "vitest";
import { onSignOut, runSignOutCleanups } from "./signOutCleanups";

describe("what a feature keeps for one account in this browser (W-06)", () => {
  it("is dropped at sign-out for that account, and one failing cleanup doesn't stop the others", () => {
    const dropped: string[] = [];
    onSignOut(() => {
      throw new Error("storage blocked");
    });
    onSignOut((userId) => {
      dropped.push(userId);
    });
    runSignOutCleanups("0192f0d0-1111-7000-8000-000000000001");
    expect(dropped).toEqual(["0192f0d0-1111-7000-8000-000000000001"]);
  });
});
