import { describe, expect, it } from "vitest";
import { OWN_PASSWORD, typedValue, withoutPassword } from "./ownPassword.ts";

// Spec: #338 (S2's walk; the orchestrator, 21 Dec 22:28): "@password" in a fill types the segment person's own
// password, and the driver writes it nowhere: a failed fill's message and call log, which become the ACTION FAILED
// lines and walk.json's "error", carry "@password" instead. Fictional values only.
const PASSWORD = "Fictional-0a1b2c3d-Walk!";

describe("a walk's own-password fill", () => {
  it("types the person's own password for @password, and any other value as written", () => {
    expect(typedValue(OWN_PASSWORD, PASSWORD)).toBe(PASSWORD);
    expect(typedValue("A different fictional passphrase", PASSWORD)).toBe("A different fictional passphrase");
  });

  it("is refused without a signed-in person", () => {
    expect(() => typedValue(OWN_PASSWORD, undefined)).toThrow(OWN_PASSWORD);
  });

  it("leaves the password out of a failed fill's message and call log", () => {
    const failed = new Error(
      `locator.fill: Timeout 30000ms exceeded.\nCall log:\n  - fill("${PASSWORD}")\n  - value ${PASSWORD} rejected`,
    );

    const shown = withoutPassword(failed, PASSWORD);

    expect(shown.message).not.toContain(PASSWORD);
    expect(shown.message).toContain(`fill("${OWN_PASSWORD}")`);
    expect(shown.message.split("\n")).toHaveLength(4);
  });
});
