import { UiErrorException } from "../../errors/uiError";
import { isAbortError } from "./httpClient";

/**
 * Runs `read` with a deadline: when `milliseconds` pass, its requests stop and it fails at once
 * as an answer that did not come in time (`serverTimedOut`), which offers a retry, whatever `read`
 * still waits on. The caller's own `signal` still aborts it as before, with an `AbortError`.
 */
export async function withinDeadline<T>(
  milliseconds: number,
  signal: AbortSignal | undefined,
  read: (signal: AbortSignal) => Promise<T>,
): Promise<T> {
  const deadline = new AbortController();
  const stopped = (): Error =>
    signal?.aborted === true
      ? new DOMException("The read was stopped.", "AbortError")
      : new UiErrorException({ kind: "serverTimedOut" });
  let timer = 0;
  const expired = new Promise<never>((_resolve, reject) => {
    timer = window.setTimeout(() => {
      deadline.abort();
      reject(stopped());
    }, milliseconds);
  });
  try {
    return await Promise.race([
      read(signal === undefined ? deadline.signal : AbortSignal.any([signal, deadline.signal])),
      expired,
    ]);
  } catch (error) {
    if (isAbortError(error) && deadline.signal.aborted) throw stopped();
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}
