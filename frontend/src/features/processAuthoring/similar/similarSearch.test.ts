import { afterEach, describe, expect, it, vi } from "vitest";
import { searchProcessItems } from "./processSearchApi";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import { similarQuery, watchSimilarItems } from "./similarSearch";

const ITEM = {
  kind: "step",
  item_id: "fictional-step",
  name: "Annotate letters",
  description: "Find named people.",
  version: "a".repeat(40),
  reference: `fictional-step@${"a".repeat(40)}`,
  details: { inputs: { corpus: "text" } },
  score: 0.8,
};
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("similar item requests", () => {
  it("encodes project/query and repeated kinds, retaining the exact reference and details", async () => {
    const fetch = vi.fn().mockResolvedValue(Response.json({ items: [ITEM] }));
    vi.stubGlobal("fetch", fetch);
    const signal = new AbortController().signal;
    const items = await searchProcessItems("project /", "letters & people", ["step", "workflow"], signal);
    const url = new URL(String(fetch.mock.calls[0]?.[0]), "https://example.invalid");
    expect(url.pathname).toContain("project%20%2F/content/process-items/search");
    expect(url.searchParams.get("query")).toBe("letters & people");
    expect(url.searchParams.getAll("kinds")).toEqual(["step", "workflow"]);
    expect(url.searchParams.get("limit")).toBe("5");
    expect(fetch.mock.calls[0]?.[1]).toMatchObject({ method: "GET", signal });
    expect(items[0]).toMatchObject({ reference: ITEM.reference, version: ITEM.version, details: ITEM.details });
  });

  it("rejects malformed result details rather than displaying unchecked content", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ items: [{ ...ITEM, details: [] }] })));
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
    await expect(searchProcessItems("project", "letters", [])).rejects.toThrow();
    consoleError.mockRestore();
  });

  it("normalizes text and bounds long descriptions", () => {
    expect(similarQuery("  Letters ", " People\n places ")).toBe("Letters People places");
    expect(similarQuery(" ", "\n")).toBe("");
    expect(similarQuery("Letters", "x".repeat(20000))).toHaveLength(1000);
  });

  it("debounces typing and cancels a pending request on cleanup", async () => {
    vi.useFakeTimers();
    const fetch = vi.fn().mockResolvedValue(Response.json({ items: [] }));
    vi.stubGlobal("fetch", fetch);
    const receive = vi.fn();
    const stopFirst = watchSimilarItems("project", "letter", ["step"], receive);
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS - 1);
    expect(fetch).not.toHaveBeenCalled();
    stopFirst();
    const stop = watchSimilarItems("project", "letters", ["step"], receive);
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(receive).toHaveBeenCalledWith({ status: "loaded", value: [] });
    stop();
    const request = fetch.mock.calls[0]?.[1] as RequestInit | undefined;
    expect(request?.signal?.aborted).toBe(true);
  });

  it("ignores an older success even when fetch ignores cancellation", async () => {
    vi.useFakeTimers();
    let finish: ((response: Response) => void) | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(
        () =>
          new Promise<Response>((resolve) => {
            finish = resolve;
          }),
      ),
    );
    const receive = vi.fn();
    const stop = watchSimilarItems("project", "old", ["skill"], receive);
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    stop();
    finish?.(Response.json({ items: [ITEM] }));
    await vi.runAllTimersAsync();
    expect(receive).not.toHaveBeenCalled();
    // suppresses a late failure after unmount.
    {
      vi.useFakeTimers();
      let fail: ((error: Error) => void) | undefined;
      vi.stubGlobal(
        "fetch",
        vi.fn().mockImplementation(
          () =>
            new Promise<Response>((_resolve, reject) => {
              fail = reject;
            }),
        ),
      );
      const receive = vi.fn();
      const stop = watchSimilarItems("project", "letters", ["artifact"], receive);
      await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
      stop();
      fail?.(new TypeError("offline"));
      await vi.runAllTimersAsync();
      expect(receive).not.toHaveBeenCalled();
    }
  });

  it("reports failures without blocking authoring", async () => {
    vi.useFakeTimers();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    const receive = vi.fn();
    const stop = watchSimilarItems("project", "letters", ["artifact"], receive);
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
    expect(receive).toHaveBeenCalledWith({ status: "failed", error: { kind: "serverUnreachable" } });
    stop();
  });
});
