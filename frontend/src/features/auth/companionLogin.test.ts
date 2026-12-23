import { afterEach, describe, expect, it } from "vitest";
import { rememberSession } from "../../api/http/sessionCredentials";
import { companionLoginPathOf, resolverLoginPathOf, signedInContinuationOf } from "./companionLogin";

describe("companionLoginPathOf", () => {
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
    // returns the bridge path the engine's login sent here.
    {
      const path = "/api/accounts/companion/login?login_challenge=abc-123";
      expect(companionLoginPathOf(`?companion_login=${encodeURIComponent(path)}`)).toBe(path);
    }
  });
});

it("preserves an issued-IRI return path and refuses external sign-in destinations", () => {
  expect(resolverLoginPathOf("?resolver_login=%2Fid%2Fitems%2Ffictional%2Fversions%2Fabc")).toBe(
    "/id/items/fictional/versions/abc",
  );
  for (const path of ["https://evil.invalid/id/a", "//evil.invalid/id/a", "/other", "/id/\\evil"])
    expect(resolverLoginPathOf(`?resolver_login=${encodeURIComponent(path)}`)).toBeNull();
});

// Spec: Sol re-check 4 P1 (session isolation, 30 Nov): the sign-in page sends a signed-in tab on with its own session named,
// so a companion app is signed in, and an IRI opened, as that tab's account, never as whichever session the cookie holds.
describe("signedInContinuationOf", () => {
  afterEach(() => {
    rememberSession(null);
  });

  it("names the tab's session in the continuation", () => {
    rememberSession({ csrfToken: "fictional-csrf", sessionTag: "fictional-tag" });
    const bridge = "/api/accounts/companion/login?login_challenge=abc-123";
    expect(signedInContinuationOf(`?companion_login=${encodeURIComponent(bridge)}`)).toBe(
      `${bridge}&dmw_session=fictional-tag`,
    );
    expect(signedInContinuationOf("?resolver_login=%2Fid%2Fitems%2Ffictional")).toBe(
      "/id/items/fictional?dmw_session=fictional-tag",
    );
    expect(signedInContinuationOf("")).toBeNull();
  });
});
