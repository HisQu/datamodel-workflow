import { isAbortError } from "../../api/http/httpClient";
import { reportUiError, toUiError } from "../../errors/uiError";

interface PolledReadOptions<V> {
  readonly read: (signal: AbortSignal) => Promise<V>;
  /** What views see before the first answer, and again once the last view has left. */
  readonly initial: V;
  readonly everyMilliseconds: number;
}

/**
 * One read that every view showing it shares, kept current while shown, for what nothing announces live (CP-07):
 * read when the first view subscribes, again every `everyMilliseconds` while the page is visible and when the
 * window gets the focus back, and at once on `reread`. An answer applies only to the read it was started for: a
 * newer read aborts the older, and the last view leaving aborts the read on its way and forgets the value. A failed
 * read keeps the value read before and is reported.
 */
export class PolledRead<V> {
  private value: V;
  private readonly listeners = new Set<() => void>();
  private reading: AbortController | null = null;
  private stop: (() => void) | null = null;

  constructor(private readonly options: PolledReadOptions<V>) {
    this.value = options.initial;
  }

  /** For `useSyncExternalStore`, with `current`. */
  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    if (this.listeners.size === 1) this.start();
    return () => {
      this.listeners.delete(listener);
      if (this.listeners.size > 0) return;
      this.reading?.abort();
      this.reading = null;
      this.stop?.();
      this.stop = null;
      this.value = this.options.initial;
    };
  };

  readonly current = (): V => this.value;

  /** Read again now, past a read on its way, while anyone shows it: what it serves changed here. */
  reread(): void {
    if (this.listeners.size > 0) this.read();
  }

  private start(): void {
    const again = () => {
      this.read();
    };
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") again();
    }, this.options.everyMilliseconds);
    window.addEventListener("focus", again);
    this.stop = () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", again);
    };
    again();
  }

  private read(): void {
    this.reading?.abort();
    const controller = new AbortController();
    this.reading = controller;
    this.options.read(controller.signal).then(
      (value) => {
        if (controller.signal.aborted) return;
        this.reading = null;
        this.value = value;
        for (const listener of this.listeners) listener();
      },
      (caught: unknown) => {
        if (controller.signal.aborted || isAbortError(caught)) return;
        this.reading = null;
        reportUiError(toUiError(caught));
      },
    );
  }
}
