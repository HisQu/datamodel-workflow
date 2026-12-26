// @vitest-environment happy-dom
import { afterEach, expect, it, vi } from "vitest";
import { isAnswerAboutTheThing, toUiError } from "../../errors/uiError";
import { requestJson } from "./httpClient";

// A newer build of the app is served, so this tab is the older one.
vi.mock("../../serverStatus/appBuild", async (original) => ({
  ...(await original<object>()),
  servedBuildIsNewer: () => Promise.resolve(true),
}));
afterEach(() => {
  vi.unstubAllGlobals();
});

async function failureOf(status: number, body: string) {
  const answer = new Response(body, { status, headers: { "content-type": "application/json" } });
  vi.stubGlobal("fetch", () => Promise.resolve(answer));
  return requestJson({ method: "GET", path: "/fictional", decodeResponse: (read) => read }).then(() => null, toUiError);
}

// Spec: what a person may no longer see does not stay on screen (`useLoad`), also in a tab left open across a deploy:
// a refusal stays one where its body can't be read, while any other unreadable answer asks for a reload (F89).
it("keeps a refusal a refusal on an older build, whatever its body", async () => {
  for (const status of [401, 403]) {
    const refused = await failureOf(status, "{not json");
    expect(refused).toMatchObject({ kind: "unexpectedResponse", status });
    expect(refused !== null && isAnswerAboutTheThing(refused)).toBe(true);
  }
  expect(await failureOf(400, "{not json")).toEqual({ kind: "appOutdated" });
});
