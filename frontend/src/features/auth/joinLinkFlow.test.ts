import { afterEach, describe, expect, it } from "vitest";
import { carryingReturnAfterSignIn, returnAfterSignInOf } from "../../shared/routing/appPaths";
import { forgetHeldJoinSecret, heldJoinSecret, holdJoinSecret } from "./joinLinkFlow";

const SECRET = "dmwj_fictional-seminar-secret";

afterEach(() => {
  forgetHeldJoinSecret();
});

describe("a join through signing in or registering (#192.2)", () => {
  it("keeps the secret in memory and passes on only the way back, through registration and sign-in", () => {
    const routingState = holdJoinSecret(SECRET);

    // Registration's way back to sign-in, then sign-in's way back, carry the routing state on.
    const afterRegistering = returnAfterSignInOf(routingState);
    const afterSigningIn = returnAfterSignInOf(afterRegistering);

    expect(afterSigningIn).toEqual({ returnTo: "/join" });
    expect(JSON.stringify([routingState, afterRegistering, afterSigningIn])).not.toContain(SECRET);
    expect(heldJoinSecret()).toBe(SECRET);
  });

  it("keeps the way back through an account that waits: register, wait, back to sign-in, join", () => {
    const atRegistration = holdJoinSecret(SECRET);
    const atSignIn = returnAfterSignInOf(atRegistration);
    const whileWaiting = carryingReturnAfterSignIn({ waitsFor: "email_confirmation" }, atSignIn);

    expect(whileWaiting.waitsFor).toBe("email_confirmation");
    expect(returnAfterSignInOf(whileWaiting)).toEqual({ returnTo: "/join" });
    expect(heldJoinSecret()).toBe(SECRET);
  });

  it("carries no return path that leaves the app or hides a character", () => {
    const backslash = String.fromCharCode(92);
    for (const returnTo of [
      "https://elsewhere.example/",
      "//elsewhere.example/",
      `/${backslash}elsewhere.example`,
      "/join\nnext",
      "/join\u0000",
    ]) {
      expect(returnAfterSignInOf({ returnTo })).toBeNull();
    }
    expect(returnAfterSignInOf(null)).toBeNull();
    expect(returnAfterSignInOf({ returnTo: "/projects?tab=access#links" })).toEqual({
      returnTo: "/projects?tab=access#links",
    });
  });
});
