import { withinDeadline } from "../../api/http/deadline";
import { isAbortError } from "../../api/http/httpClient";
import { reportUiError, toUiError } from "../../errors/uiError";

interface PacedReadOptions {
  /** The shortest time between two reads, and how long one may take. */
  readonly everyMilliseconds: number;
  /** The same after a read that failed, unless the window gets the focus or is online again. */
  readonly afterFailureMilliseconds: number;
}

/**
 * A read that events ask for, at a pace no event sets: at once after a quiet time, else as soon as `everyMilliseconds`
 * have passed since the last, one at a time, and only while the window is visible. It is read again until its owner
 * says that what was wanted is there (`satisfied`), so a failure or an answer that came too early ends nothing. Where
 * the read's answer goes is the read's own affair; a failure is reported.
 */
export class PacedRead {
  private wanted = false;
  private reading: AbortController | null = null;
  private readAt = Number.NEGATIVE_INFINITY;
  private failed = false;
  private timer = 0;
  private read: ((signal: AbortSignal) => Promise<unknown>) | null = null;

  constructor(private readonly options: PacedReadOptions) {}

  /** Reads through `read` until the returned function is called; what is wanted then stays wanted. */
  start(read: (signal: AbortSignal) => Promise<unknown>): () => void {
    this.read = read;
    const sooner = () => {
      this.failed = false;
      this.next();
    };
    const shown = () => {
      this.next();
    };
    window.addEventListener("focus", sooner);
    window.addEventListener("online", sooner);
    document.addEventListener("visibilitychange", shown);
    this.next();
    return () => {
      window.removeEventListener("focus", sooner);
      window.removeEventListener("online", sooner);
      document.removeEventListener("visibilitychange", shown);
      window.clearTimeout(this.timer);
      this.read = null;
      this.reading?.abort();
      this.reading = null;
    };
  }

  want(): void {
    this.wanted = true;
    this.next();
  }

  /** What was wanted is there, from this read or another: one still on its way is stopped, so two never run at once. */
  satisfied(): void {
    this.wanted = false;
    this.reading?.abort();
    this.reading = null;
    this.next();
  }

  /** Reads now, or when it may; nothing while nothing is wanted, a read runs, it is stopped or the window hidden. */
  private next(): void {
    window.clearTimeout(this.timer);
    if (this.read === null || !this.wanted || this.reading !== null || document.hidden) return;
    const { everyMilliseconds, afterFailureMilliseconds } = this.options;
    const wait = this.readAt + (this.failed ? afterFailureMilliseconds : everyMilliseconds) - performance.now();
    if (wait <= 0) this.send(this.read);
    else
      this.timer = window.setTimeout(() => {
        this.next();
      }, wait);
  }

  private send(read: (signal: AbortSignal) => Promise<unknown>): void {
    const reading = new AbortController();
    this.reading = reading;
    this.readAt = performance.now();
    this.failed = false;
    const ended = (failed: boolean) => {
      if (this.reading !== reading) return;
      this.reading = null;
      this.failed = failed;
      this.next();
    };
    withinDeadline(this.options.everyMilliseconds, reading.signal, read).then(
      () => {
        ended(false);
      },
      (caught: unknown) => {
        if (!isAbortError(caught)) reportUiError(toUiError(caught));
        ended(true);
      },
    );
  }
}
