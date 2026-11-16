import { appPaths, type ReturnAfterSignIn } from "../../shared/routing/appPaths";

/**
 * A join link's way through signing in or registering (#192.2). The secret stays in this
 * window's memory: never in an address, the routing state or the browser's history. Only the way
 * back, `/join`, travels in the routing state, which sign-in and registration carry on. A reload
 * forgets it, and the link is opened again.
 */

let heldSecret = "";

/** Keep the secret while its holder signs in or registers; the routing state to pass on. */
export function holdJoinSecret(secret: string): ReturnAfterSignIn {
  heldSecret = secret;
  return { returnTo: appPaths.joinLink() };
}

/** The secret kept while away, or empty. */
export function heldJoinSecret(): string {
  return heldSecret;
}

/** Forget it, once the join page has it back. */
export function forgetHeldJoinSecret(): void {
  heldSecret = "";
}
