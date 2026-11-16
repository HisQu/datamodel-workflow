import { describe, expect, it } from "vitest";
import { UiErrorException } from "../../errors/uiError";
import { BUSY_RETRY_PAUSES_MS, retryWhileBusy } from "./busyRetry";

const PROXY_BUSY = new UiErrorException({ kind: "unexpectedResponse", status: 429, reason: "notProblemDetails" });
const REVOKED = new UiErrorException({
  kind: "problem",
  problem: { type: "urn:dmw:error:illegal_state_transition", title: "", status: 409, detail: "", instance: "", code: "illegal_state_transition", requestId: "", details: { state: "revoked" } },
});

const noPause = (): Promise<void> => Promise.resolve();
const unwatched = (): void => undefined;

describe("a request refused as busy (#192.2: a seminar room joining through one link)", () => {
  it("is tried again after a pause, saying so meanwhile, until it is answered", async () => {
    let tries = 0;
    const busy: boolean[] = [];
    const pauses: number[] = [];
    const request = (): Promise<string> => { tries += 1; return tries < 3 ? Promise.reject(PROXY_BUSY) : Promise.resolve("joined"); };

    const answer = await retryWhileBusy(request, (now) => { busy.push(now); }, (ms) => { pauses.push(ms); return Promise.resolve(); });

    expect(answer).toBe("joined");
    expect(busy).toEqual([true, true, false]);
    expect(pauses).toEqual(BUSY_RETRY_PAUSES_MS.slice(0, 2));
  });

  it("gives up after the last pause, and never retries a refusal that is not busy", async () => {
    let tries = 0;
    await expect(retryWhileBusy(() => { tries += 1; return Promise.reject(PROXY_BUSY); }, unwatched, noPause)).rejects.toBe(PROXY_BUSY);
    expect(tries).toBe(BUSY_RETRY_PAUSES_MS.length + 1);

    tries = 0;
    await expect(retryWhileBusy(() => { tries += 1; return Promise.reject(REVOKED); }, unwatched, noPause)).rejects.toBe(REVOKED);
    expect(tries).toBe(1);
  });
});
