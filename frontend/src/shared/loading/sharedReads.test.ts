import { describe, expect, it, vi } from "vitest";
import { SharedReads } from "./sharedReads";

const signal = () => new AbortController().signal;

/** A read that finishes when the test says so, and notes whether it was aborted. */
function controlledRead() {
  let finish: (value: string) => void = () => undefined;
  let aborted = false;
  const start = vi.fn(
    (shared: AbortSignal) =>
      new Promise<string>((resolve, reject) => {
        finish = resolve;
        shared.addEventListener("abort", () => {
          aborted = true;
          reject(new DOMException("Aborted", "AbortError"));
        });
      }),
  );
  return {
    start,
    finish: (value: string) => {
      finish(value);
    },
    wasAborted: () => aborted,
  };
}

describe("shared reads", () => {
  it("reads a key once for every caller, and keeps it for later ones", async () => {
    const reads = new SharedReads<string>(4);
    const start = vi.fn(() => Promise.resolve("value"));
    await Promise.all([reads.read("a", start, signal()), reads.read("a", start, signal())]);
    await expect(reads.read("a", start, signal())).resolves.toBe("value");
    expect(start).toHaveBeenCalledTimes(1);
  });

  it("ends only the aborted caller's wait, and aborts the read when the last caller leaves", async () => {
    const reads = new SharedReads<string>(4);
    const read = controlledRead();
    const first = new AbortController();
    const second = new AbortController();
    const firstWait = reads.read("a", read.start, first.signal);
    const secondWait = reads.read("a", read.start, second.signal);
    first.abort();
    await expect(firstWait).rejects.toMatchObject({ name: "AbortError" });
    expect(read.wasAborted()).toBe(false);
    second.abort();
    await expect(secondWait).rejects.toMatchObject({ name: "AbortError" });
    expect(read.wasAborted()).toBe(true);
    void reads.read("a", read.start, signal());
    expect(read.start).toHaveBeenCalledTimes(2);
  });

  it("reads again after a failure", async () => {
    const reads = new SharedReads<string>(4);
    const start = vi
      .fn<(shared: AbortSignal) => Promise<string>>()
      .mockRejectedValueOnce(new Error("fictional failure"))
      .mockResolvedValue("value");
    await expect(reads.read("a", start, signal())).rejects.toThrow("fictional failure");
    await expect(reads.read("a", start, signal())).resolves.toBe("value");
    expect(start).toHaveBeenCalledTimes(2);
  });

  it("keeps only the most recently read keys", async () => {
    const reads = new SharedReads<string>(2);
    const started: string[] = [];
    const read = (key: string) =>
      reads.read(
        key,
        () => {
          started.push(key);
          return Promise.resolve(key);
        },
        signal(),
      );
    for (const key of ["a", "b", "a", "c", "a", "b"]) {
      await read(key);
    }
    // "b" was the least recently read when "c" came, so only "b" is read again.
    expect(started).toEqual(["a", "b", "c", "b"]);
  });

  it("applies the bound when a read finishes too, dropping the least recently read", async () => {
    const reads = new SharedReads<string>(1);
    const running = controlledRead();
    const first = reads.read("a", running.start, signal());
    await reads.read("b", () => Promise.resolve("b"), signal());
    running.finish("a");
    await first;
    await Promise.resolve();
    // "a" was asked for before "b", so "a" goes and "b" stays.
    const readB = vi.fn(() => Promise.resolve("b"));
    await reads.read("b", readB, signal());
    expect(readB).not.toHaveBeenCalled();
    void reads.read("a", running.start, signal());
    expect(running.start).toHaveBeenCalledTimes(2);
  });

  it("aborts what runs on clear, and never returns a read that finishes after it", async () => {
    const reads = new SharedReads<string>(4);
    const read = controlledRead();
    const waiting = reads.read("a", read.start);
    reads.clear();
    expect(read.wasAborted()).toBe(true);
    await expect(waiting).rejects.toMatchObject({ name: "AbortError" });
    void reads.read("a", read.start);
    expect(read.start).toHaveBeenCalledTimes(2);
  });

  it("never drops a read that still runs, so whoever asks next shares it", async () => {
    const reads = new SharedReads<string>(1);
    const running = controlledRead();
    const first = reads.read("a", running.start, signal());
    await reads.read("b", () => Promise.resolve("b"), signal());
    await reads.read("c", () => Promise.resolve("c"), signal());
    void reads.read("a", running.start, signal());
    running.finish("a");
    await expect(first).resolves.toBe("a");
    expect(running.start).toHaveBeenCalledTimes(1);
  });

  it("tells watchers when a key is read", async () => {
    const reads = new SharedReads<string>(4);
    const listener = vi.fn();
    const stop = reads.watch("a", listener);
    await reads.read("a", () => Promise.resolve("value"), signal());
    await Promise.resolve();
    expect(listener).toHaveBeenCalledTimes(1);
    stop();
    reads.clear();
    await reads.read("a", () => Promise.resolve("value"), signal());
    await Promise.resolve();
    expect(listener).toHaveBeenCalledTimes(1);
  });
});
