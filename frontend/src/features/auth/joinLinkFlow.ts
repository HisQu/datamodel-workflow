import { toUiError, type UiError } from "../../errors/uiError";
import { appPaths, type ReturnAfterSignIn } from "../../shared/routing/appPaths";

/**
 * A join link's way through signing in or registering (#192.2), and its retries while the
 * server is busy. The secret stays in this window's memory: never in an address, the routing
 * state or the browser's history. Only the way back, `/join`, travels in the routing state,
 * which sign-in and registration carry on. A reload forgets it, and the link is opened again.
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

/** The pauses before each new try of a preview or join the server refused as busy. A seminar
 * room joining from one shared address may meet a request limit for a moment. */
export const BUSY_RETRY_PAUSES_MS: readonly number[] = [1000, 2000, 4000, 8000];

/** Refused for now, not for good: the web server's request limit or the server's own. */
export function isBusyRefusal(error: UiError): boolean {
  return (error.kind === "unexpectedResponse" && error.status === 429) || (error.kind === "problem" && error.problem.code === "rate_limited");
}

/**
 * `request`, tried again after each pause while it is refused as busy; `onBusy(true)` while
 * waiting to try again, `onBusy(false)` once it is answered. Any other failure, or a busy one
 * after the last pause, is thrown.
 */
export async function retryWhileBusy<T>(
  request: () => Promise<T>,
  onBusy: (busy: boolean) => void,
  pause: (milliseconds: number) => Promise<void> = waitFor,
): Promise<T> {
  for (const pauseMs of [...BUSY_RETRY_PAUSES_MS, null]) {
    try {
      const answer = await request();
      onBusy(false);
      return answer;
    } catch (caught) {
      if (pauseMs === null || !isBusyRefusal(toUiError(caught))) {
        onBusy(false);
        throw caught;
      }
      onBusy(true);
      await pause(pauseMs);
    }
  }
  throw new Error("unreachable: the last pause is null");
}

function waitFor(milliseconds: number): Promise<void> {
  return new Promise((resolve) => { window.setTimeout(resolve, milliseconds); });
}
