// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import { isAnswerAboutTheThing, toUiError } from "../../errors/uiError";
import { retryWhileBusy } from "./busyRetry";
import { requestJson } from "./httpClient";

// A newer build of the app is served, so this tab is the older one.
vi.mock("../../serverStatus/appBuild", async (original) => ({
  ...(await original<object>()),
  servedBuildIsNewer: () => Promise.resolve(true),
}));
afterEach(() => {
  vi.unstubAllGlobals();
});

function ask(status: number, body: string | ReadableStream) {
  const answer = new Response(body, { status, headers: { "content-type": "application/json" } });
  vi.stubGlobal("fetch", () => Promise.resolve(answer));
  return requestJson({ method: "GET", path: "/fictional", decodeResponse: (read) => read });
}
const failureOf = (status: number, body: string | ReadableStream) => ask(status, body).then(() => null, toUiError);
/** A body whose reading ends in `reason` instead of its end. */
const broken = (reason: unknown) =>
  new ReadableStream({
    pull: (controller) => {
      controller.error(reason);
    },
  });

// Spec: what a person may no longer see does not stay on screen (`useLoad`), also in a tab left open across a deploy:
// a refusal stays one where its body can't be read, while any other unreadable answer asks for a reload (F89).
it("keeps a refusal a refusal on an older build, whatever its body", async () => {
  for (const status of [401, 403])
    for (const body of ["{not json", broken(new TypeError("the connection broke"))]) {
      const refused = await failureOf(status, body);
      expect(refused).toMatchObject({ kind: "unexpectedResponse", status });
      expect(refused !== null && isAnswerAboutTheThing(refused)).toBe(true);
    }
  expect(await failureOf(400, "{not json")).toEqual({ kind: "appOutdated" });
});

it("leaves a request stopped while its refusal is read a stopped one", async () => {
  const stopped = new DOMException("The read was stopped.", "AbortError");
  await expect(ask(403, broken(stopped))).rejects.toBe(stopped);
});

// Spec: join links' address lock (`busyRetry.ts`): a page never spends a person's tries by itself. A 429 whose body
// broke off may be that lock, so it is no proxy's "busy" and is not sent again.
it("sends a request limited with a broken-off answer once", async () => {
  let sent = 0;
  const limited = () => {
    sent += 1;
    return ask(429, broken(new TypeError("the connection broke")));
  };
  const outcome = retryWhileBusy(
    limited,
    () => undefined,
    undefined,
    () => Promise.resolve(),
  );
  await expect(outcome).rejects.toThrow();
  expect(sent).toBe(1);
});
