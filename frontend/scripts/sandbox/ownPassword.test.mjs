import { describe, expect, it } from "vitest";
import { OWN_PASSWORD, typedValue } from "./ownPassword.ts";

// Spec: #338 (S2's walk; the orchestrator, 21 Dec 22:28): "@password" in a fill types the segment person's own
// password; a segment without a person can't use it. That it is written nowhere is walkOutput.test.mjs's.
// Fictional values only.
const PASSWORD = "Fictional-0a1b2c3d-Walk!";

describe("a walk's own-password fill", () => {
  it("types the person's own password for @password, and any other value as written", () => {
    expect(typedValue(OWN_PASSWORD, PASSWORD)).toBe(PASSWORD);
    expect(typedValue("A different fictional passphrase", PASSWORD)).toBe("A different fictional passphrase");
  });

  it("is refused without a signed-in person", () => {
    expect(() => typedValue(OWN_PASSWORD, undefined)).toThrow(OWN_PASSWORD);
  });
});
