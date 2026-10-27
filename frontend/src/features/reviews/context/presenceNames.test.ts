import { describe, expect, it } from "vitest";
import { initials } from "../../../ui/avatars/initials";
import { othersAt } from "./presenceNames";

describe("presence names", () => {
  it("makes initials of up to two words", () => {
    expect(initials("Ada Fictional Lovelace")).toBe("AF");
    expect(initials(" bo ")).toBe("B");
  });

  it("names the others at a unit, not the viewer", () => {
    const present = [
      { userId: "ada", unitKey: "term:x#Abbey", since: "2026-10-21T09:00:00Z" },
      { userId: "bo", unitKey: "term:x#Abbey", since: "2026-10-21T09:01:00Z" },
      { userId: "cy", unitKey: "conversation", since: "2026-10-21T09:02:00Z" },
    ];
    const names: Readonly<Record<string, string>> = { ada: "Ada", bo: "Bo", cy: "Cy" };

    expect(othersAt(present, "term:x#Abbey", "ada", (id) => names[id] ?? id)).toEqual(["Bo"]);
  });
});
