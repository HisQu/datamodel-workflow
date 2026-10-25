import { describe, expect, it } from "vitest";
import { companionLoginPathOf, resolverLoginPathOf } from "./companionLogin";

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

it("preserves an issued-IRI return path and refuses external sign-in destinations", () => {
  expect(resolverLoginPathOf("?resolver_login=%2Fid%2Fitems%2Ffictional%2Fversions%2Fabc")).toBe("/id/items/fictional/versions/abc");
  for (const path of ["https://evil.invalid/id/a", "//evil.invalid/id/a", "/other", "/id/\\evil"])
    expect(resolverLoginPathOf(`?resolver_login=${encodeURIComponent(path)}`)).toBeNull();
});
