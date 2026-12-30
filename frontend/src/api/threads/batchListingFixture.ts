import { act } from "react";
import { vi } from "vitest";

/** For tests: a project's batches as the listing route answers them, each read held until the test answers it. */

export function batchLine(batchId: string, over: Record<string, unknown> = {}, counts: Record<string, number> = {}) {
  const none = { pending: 0, running: 0, waiting_for_human: 0, done: 0, failed: 0, cancelled: 0 };
  const about = { title: `Fictional ${batchId}`, workflow: "fictional-schema@1", state: "running", pause_reason: null };
  const made = { created_by: "ada", created_at: "2026-12-01T09:00:00Z", unit_count: 40, document_count: null };
  return { batch_id: batchId, ...about, ...made, ...over, counts: { ...none, done: 12, ...counts } };
}

type Lines = readonly ReturnType<typeof batchLine>[];

export function batchListing(unfinished: Lines, finished: Lines = [], over: object = {}) {
  const own = { waiting_for_human: 0, paused: 0, running: 0 };
  const total = unfinished.length + finished.length;
  return { total, own, unfinished, finished, older: { unfinished: false, finished: false }, restarted: false, ...over };
}

interface ListingRead {
  readonly projectId: string;
  /** With this listing; `null`: the read fails. */
  readonly answer: (listing: object | null) => Promise<void>;
}

/** Every listing read from now on, in order; any other request goes to `elsewhere`. */
export function heldListingReads(
  elsewhere: (path: string, method: string) => Promise<Response> = () => Promise.reject(new TypeError("offline")),
): readonly ListingRead[] {
  const reads: ListingRead[] = [];
  vi.stubGlobal("fetch", (url: string, { method = "GET", signal }: RequestInit = {}) => {
    const projectId = method === "GET" ? /\/projects\/([^/]+)\/batches$/.exec(url)?.[1] : undefined;
    if (projectId === undefined) return elsewhere(url, method);
    return new Promise<Response>((resolve, reject) => {
      signal?.addEventListener("abort", () => {
        reject(new DOMException("aborted", "AbortError"));
      });
      const answer = (listing: object | null) =>
        act(async () => {
          if (listing === null) reject(new TypeError("offline"));
          else resolve(Response.json(listing));
          for (let turn = 0; turn < 20; turn++) await Promise.resolve();
        });
      reads.push({ projectId, answer });
    });
  });
  return reads;
}
