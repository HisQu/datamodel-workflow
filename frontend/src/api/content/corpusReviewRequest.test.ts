// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import { requestJson } from "../http/httpClient";
import { CORPUS_REVIEW_TIMEOUT_MS, corpusReviewRequest } from "./corpusReviewRequest";

vi.mock("../http/httpClient", () => ({
  requestJson: vi.fn(),
  isAbortError: (error: unknown) => error instanceof DOMException && error.name === "AbortError",
}));
afterEach(() => {
  vi.useRealTimers();
  vi.clearAllMocks();
});

// Spec: C6's synchronous full-corpus routes get ten minutes, without replay.
it("allows work past thirty seconds and bounds the entire request at ten minutes", async () => {
  vi.useFakeTimers();
  let signal: AbortSignal | undefined;
  vi.mocked(requestJson).mockImplementation((request) => {
    signal = request.signal;
    return new Promise((_resolve, reject) => {
      signal?.addEventListener("abort", () => {
        reject(new DOMException("Deadline", "AbortError"));
      });
    });
  });
  const pending = corpusReviewRequest({
    method: "POST",
    path: "/content/corpus-change-sets/fictional/merge",
    decodeResponse: () => null,
  });
  const rejected = expect(pending).rejects.toMatchObject({ uiError: { kind: "serverTimedOut" } });
  await vi.advanceTimersByTimeAsync(30_001);
  expect(signal?.aborted).toBe(false);
  await vi.advanceTimersByTimeAsync(CORPUS_REVIEW_TIMEOUT_MS - 30_001);
  await rejected;
  expect(requestJson).toHaveBeenCalledOnce();
  expect(vi.getTimerCount()).toBe(0);
});

it("releases its deadline after completion and respects caller cancellation", async () => {
  vi.useFakeTimers();
  vi.mocked(requestJson).mockResolvedValue("done");
  await expect(corpusReviewRequest({ method: "GET", path: "/fictional", decodeResponse: () => "done" })).resolves.toBe(
    "done",
  );
  expect(vi.getTimerCount()).toBe(0);
  const controller = new AbortController();
  vi.mocked(requestJson).mockImplementation(
    (request) =>
      new Promise((_resolve, reject) => {
        request.signal?.addEventListener("abort", () => {
          reject(new DOMException("Closed", "AbortError"));
        });
      }),
  );
  const pending = corpusReviewRequest({
    method: "GET",
    path: "/fictional",
    signal: controller.signal,
    decodeResponse: () => null,
  });
  const rejected = expect(pending).rejects.toMatchObject({ name: "AbortError" });
  controller.abort();
  await rejected;
  expect(vi.getTimerCount()).toBe(0);
});
