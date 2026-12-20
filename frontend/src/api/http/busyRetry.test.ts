import { describe, expect, it } from "vitest";
import { UiErrorException } from "../../errors/uiError";
import { BUSY_RETRY_PAUSES_MS, retryWhileBusy } from "./busyRetry";

const PROXY_BUSY = new UiErrorException({ kind: "unexpectedResponse", status: 429, reason: "notProblemDetails" });
/** The server's address lock after failed secrets: a refusal of the person's own tries, not a busy moment. */
const LOCKED = new UiErrorException({
  kind: "problem",
  problem: {
    type: "urn:dmw:error:rate_limited",
    title: "",
    status: 429,
    detail: "",
    instance: "",
    code: "rate_limited",
    requestId: "",
    details: { retry_after_seconds: 15 },
  },
});
const REVOKED = new UiErrorException({
  kind: "problem",
  problem: {
    type: "urn:dmw:error:illegal_state_transition",
    title: "",
    status: 409,
    detail: "",
    instance: "",
    code: "illegal_state_transition",
    requestId: "",
    details: { state: "revoked" },
  },
});

const noPause = (): Promise<void> => Promise.resolve();
const unwatched = (): void => undefined;

describe("a request refused as busy (#192.2: a seminar room joining through one link)", () => {
  it("is tried again after a pause, saying so meanwhile, until it is answered", async () => {
    let tries = 0;
    const busy: boolean[] = [];
    const pauses: number[] = [];
    const request = (): Promise<string> => {
      tries += 1;
      return tries < 3 ? Promise.reject(PROXY_BUSY) : Promise.resolve("joined");
    };

    const answer = await retryWhileBusy(
      request,
      (now) => {
        busy.push(now);
      },
      undefined,
      (ms) => {
        pauses.push(ms);
        return Promise.resolve();
      },
    );

    expect(answer).toBe("joined");
    expect(busy).toEqual([true, true, false]);
    expect(pauses).toEqual(BUSY_RETRY_PAUSES_MS.slice(0, 2));
  });

  it("gives up after the last pause, and never retries a refusal that is not busy", async () => {
    let tries = 0;
    await expect(
      retryWhileBusy(
        () => {
          tries += 1;
          return Promise.reject(PROXY_BUSY);
        },
        unwatched,
        undefined,
        noPause,
      ),
    ).rejects.toBe(PROXY_BUSY);
    expect(tries).toBe(BUSY_RETRY_PAUSES_MS.length + 1);

    tries = 0;
    await expect(
      retryWhileBusy(
        () => {
          tries += 1;
          return Promise.reject(REVOKED);
        },
        unwatched,
        undefined,
        noPause,
      ),
    ).rejects.toBe(REVOKED);
    expect(tries).toBe(1);
  });

  // Spec: walk dmw-sandbox-join-links-bad88625-7b7d: retried by the page, a lookup refused by the
  // address lock reached the server again once the lock ran out, failed, and locked it again. A
  // page never spends a person's tries by itself: only the web server's limit, which no request
  // past it reaches the server, is tried again.
  it("never retries the server's lock, which only the person's own tries may meet again", async () => {
    let tries = 0;
    await expect(
      retryWhileBusy(
        () => {
          tries += 1;
          return Promise.reject(LOCKED);
        },
        unwatched,
        undefined,
        noPause,
      ),
    ).rejects.toBe(LOCKED);
    expect(tries).toBe(1);
  });
});
