// @vitest-environment happy-dom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getItemViewer } from "./typePresentations";

const served = vi.hoisted(() => ({ newer: true }));
vi.mock("../../serverStatus/appBuild", async (original) => ({
  ...(await original()),
  servedBuildIsNewer: () => Promise.resolve(served.newer),
}));

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal("fetch", () =>
    Promise.resolve(new Response(JSON.stringify({ view: "fictional_viewer" }), { status: 200 })),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

// Spec: F89: a tab left open across a deploy offers a reload instead of failing on answers it can no longer read. A
// viewer added on the server, as the question's was, is such an answer to the build before it.
it("asks a tab on an older build to reload when the server names a viewer it does not know", async () => {
  served.newer = true;
  await expect(getItemViewer("fictional@1")).rejects.toMatchObject({ uiError: { kind: "appOutdated" } });
  served.newer = false;
  await expect(getItemViewer("fictional@1")).rejects.toMatchObject({
    uiError: { kind: "unexpectedResponse", reason: "contractViolation" },
  });
});
