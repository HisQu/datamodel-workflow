import { UiErrorException } from "../../errors/uiError";
import { isAbortError } from "./httpClient";

/**
 * Runs `read` with a deadline: past `milliseconds` its requests stop, and it fails as an
 * answer that never came (`serverUnreachable`), which offers a retry. The caller's own
 * `signal` still aborts it as before.
 */
export async function withinDeadline<T>(milliseconds: number, signal: AbortSignal | undefined, read: (signal: AbortSignal) => Promise<T>): Promise<T> {
  const deadline = new AbortController();
  const timer = window.setTimeout(() => { deadline.abort(); }, milliseconds);
  try {
    return await read(signal === undefined ? deadline.signal : AbortSignal.any([signal, deadline.signal]));
  } catch (error) {
    if (isAbortError(error) && deadline.signal.aborted && signal?.aborted !== true) {
      throw new UiErrorException({ kind: "serverUnreachable" });
    }
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}
