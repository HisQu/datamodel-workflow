import { afterEach, describe, expect, it } from "vitest";
import { UiErrorException } from "../../errors/uiError";
import { carryingReturnAfterSignIn, returnAfterSignInOf } from "../../shared/routing/appPaths";
import { BUSY_RETRY_PAUSES_MS, forgetHeldJoinSecret, heldJoinSecret, holdJoinSecret, retryWhileBusy } from "./joinLinkFlow";

const SECRET = "dmwj_fictional-seminar-secret";
const PROXY_BUSY = new UiErrorException({ kind: "unexpectedResponse", status: 429, reason: "notProblemDetails" });
const REVOKED = new UiErrorException({
  kind: "problem",
  problem: { type: "urn:dmw:error:illegal_state_transition", title: "", status: 409, detail: "", instance: "", code: "illegal_state_transition", requestId: "", details: { state: "revoked" } },
});

const noPause = (): Promise<void> => Promise.resolve();
const unwatched = (): void => undefined;

afterEach(() => { forgetHeldJoinSecret(); });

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
    for (const returnTo of ["https://elsewhere.example/", "//elsewhere.example/", `/${backslash}elsewhere.example`, "/join\nnext", "/join\u0000"]) {
      expect(returnAfterSignInOf({ returnTo })).toBeNull();
    }
    expect(returnAfterSignInOf(null)).toBeNull();
    expect(returnAfterSignInOf({ returnTo: "/projects?tab=access#links" })).toEqual({ returnTo: "/projects?tab=access#links" });
  });
});

describe("a preview or join refused as busy (#192.2)", () => {
  it("is tried again after a pause, saying so meanwhile, until it is answered", async () => {
    let tries = 0;
    const busy: boolean[] = [];
    const pauses: number[] = [];
    const request = (): Promise<string> => { tries += 1; return tries < 3 ? Promise.reject(PROXY_BUSY) : Promise.resolve("joined"); };

    const answer = await retryWhileBusy(request, (now) => { busy.push(now); }, (ms) => { pauses.push(ms); return Promise.resolve(); });

    expect(answer).toBe("joined");
    expect(busy).toEqual([true, true, false]);
    expect(pauses).toEqual(BUSY_RETRY_PAUSES_MS.slice(0, 2));
  });

  it("gives up after the last pause, and never retries a refusal that is not busy", async () => {
    let tries = 0;
    await expect(retryWhileBusy(() => { tries += 1; return Promise.reject(PROXY_BUSY); }, unwatched, noPause)).rejects.toBe(PROXY_BUSY);
    expect(tries).toBe(BUSY_RETRY_PAUSES_MS.length + 1);

    tries = 0;
    await expect(retryWhileBusy(() => { tries += 1; return Promise.reject(REVOKED); }, unwatched, noPause)).rejects.toBe(REVOKED);
    expect(tries).toBe(1);
  });
});
