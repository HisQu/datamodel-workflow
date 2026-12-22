// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PolledRead } from "./polledRead";

/**
 * A read shared by every view that shows it, kept current while shown (CP-07; PRV-180's requests for access): when it
 * reads, and which answers it believes. An answer applies only to the read it was started for.
 */

const reported = vi.hoisted(() => vi.fn());
vi.mock("../../errors/uiError", () => ({ reportUiError: reported, toUiError: (caught: unknown) => caught }));

interface Started {
  readonly signal: AbortSignal;
  readonly answer: (value: string) => void;
  readonly fail: (caught: unknown) => void;
}

let started: Started[] = [];
const EVERY = 120_000;

function polled(): PolledRead<string> {
  return new PolledRead<string>({
    read: (signal) =>
      new Promise<string>((answer, fail) => {
        started.push({ signal, answer, fail });
      }),
    initial: "none",
    everyMilliseconds: EVERY,
  });
}

/** Settle the started reads' promises. */
async function settled(): Promise<void> {
  await Promise.resolve();
  await Promise.resolve();
}

function hidden(value: boolean): void {
  Object.defineProperty(document, "visibilityState", { configurable: true, get: () => (value ? "hidden" : "visible") });
}

beforeEach(() => {
  vi.useFakeTimers();
  started = [];
  reported.mockClear();
  hidden(false);
});
afterEach(() => {
  vi.useRealTimers();
});

describe("PolledRead", () => {
  it("reads once for every view that shows it, again on its clock only while visible, and on focus", () => {
    const read = polled();
    read.subscribe(() => undefined);
    read.subscribe(() => undefined);
    expect(started).toHaveLength(1);

    hidden(true);
    vi.advanceTimersByTime(EVERY);
    expect(started).toHaveLength(1);
    hidden(false);
    vi.advanceTimersByTime(EVERY);
    expect(started).toHaveLength(2);
    window.dispatchEvent(new Event("focus"));
    expect(started).toHaveLength(3);
  });

  it("believes only the newest read: an older answer that comes later is dropped", async () => {
    const read = polled();
    const heard = vi.fn();
    read.subscribe(heard);
    read.reread();
    const [older, newer] = started;
    expect(older?.signal.aborted).toBe(true);

    newer?.answer("newer");
    older?.answer("older");
    await settled();

    expect(read.current()).toBe("newer");
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it("forgets everything once the last view leaves: the read on its way is aborted and its answer dropped", async () => {
    const read = polled();
    const leave = read.subscribe(() => undefined);
    started[0]?.answer("first");
    await settled();
    read.reread();
    leave();

    started[1]?.answer("late");
    await settled();
    vi.advanceTimersByTime(EVERY);
    read.reread();

    expect(started[1]?.signal.aborted).toBe(true);
    expect(read.current()).toBe("none");
    expect(started).toHaveLength(2);
  });

  it("keeps what it read when a later read fails, and reports the failure", async () => {
    const read = polled();
    read.subscribe(() => undefined);
    started[0]?.answer("first");
    await settled();
    read.reread();

    started[1]?.fail(new Error("Fictional: the server is away."));
    await settled();

    expect(read.current()).toBe("first");
    expect(reported).toHaveBeenCalledTimes(1);
  });
});
