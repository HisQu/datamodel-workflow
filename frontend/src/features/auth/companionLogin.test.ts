import { describe, expect, it } from "vitest";
import { companionLoginPathOf } from "./companionLogin";

describe("companionLoginPathOf", () => {
  it("returns the bridge path the engine's login sent here", () => {
    const path = "/api/accounts/companion/login?login_challenge=abc-123";
    expect(companionLoginPathOf(`?companion_login=${encodeURIComponent(path)}`)).toBe(path);
  });

  it("ignores anything that is not our bridge path", () => {
    for (const other of [
      "https://evil.example/api/accounts/companion/login?login_challenge=x",
      "//evil.example/api/accounts/companion/login?login_challenge=x",
      "/api/accounts/sessions",
      "",
    ]) {
      expect(companionLoginPathOf(`?companion_login=${encodeURIComponent(other)}`)).toBeNull();
    }
    expect(companionLoginPathOf("")).toBeNull();
  });
});
