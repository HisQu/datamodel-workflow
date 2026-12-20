import { toUiError, type UiError } from "../../errors/uiError";

/**
 * A request refused for now, not for good, tried again by itself after short pauses: the
 * request layer owns this clock, as it owns the request. Callers say "busy, trying again"
 * while it waits.
 */

/** The pauses before each new try of a request refused as busy: a seminar room joining through
 * one link from one shared address may meet a request limit for a moment (#192.2). */
export const BUSY_RETRY_PAUSES_MS: readonly number[] = [1000, 2000, 4000, 8000];

/** Refused for now, not for good: the web server's request limit, which refused the request
 * before it reached the server. The server's own `rate_limited` is not busy: on join links it is
 * the address lock after failed secrets, and a retry would spend the person's tries by itself. */
export function isBusyRefusal(error: UiError): boolean {
  return error.kind === "unexpectedResponse" && error.status === 429;
}

/**
 * `request`, tried again after each pause while it is refused as busy; `onBusy(true)` while
 * waiting to try again, `onBusy(false)` once it is answered. Any other failure, or a busy one
 * after the last pause, is thrown. Once `signal` is aborted, as when its page is left, it
 * tries no more and throws the abort.
 */
export async function retryWhileBusy<T>(
  request: () => Promise<T>,
  onBusy: (busy: boolean) => void,
  signal?: AbortSignal,
  pause: (milliseconds: number) => Promise<void> = waitFor,
): Promise<T> {
  for (const pauseMs of [...BUSY_RETRY_PAUSES_MS, null]) {
    signal?.throwIfAborted();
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
  return new Promise((resolve) => {
    window.setTimeout(resolve, milliseconds);
  });
}
