import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { gtaSidecarStateMachine, type GtaSidecarState } from "../../src/gta/gtaSidecar.js";
import { gtaRouteConfig, keyFingerprint } from "../../src/gta/gtaRoutes.js";
import { FakeOpenAiServer } from "../fakes/fakeOpenAiServer.js";
import { eventually } from "../support/fixtures.js";
import { testGtaSidecar, uvIsInstalled } from "../support/gtaTestInstallation.js";

const provider = new FakeOpenAiServer();
let baseUrl = "";

beforeAll(async () => {
  baseUrl = await provider.start();
});

afterAll(async () => {
  await provider.stop();
});

describe("the GTA sidecar's lifecycle", () => {
  it("allows only the transitions of its table", () => {
    expect(gtaSidecarStateMachine.canTransition("stopped", "starting")).toBe(true);
    expect(gtaSidecarStateMachine.canTransition("ready", "restarting")).toBe(true);
    expect(gtaSidecarStateMachine.canTransition("restarting", "ready")).toBe(false);
    expect(gtaSidecarStateMachine.canTransition("stopping", "starting")).toBe(false);
  });

  it("names a key by a fingerprint that does not contain it", () => {
    const fingerprint = keyFingerprint("fictional-key-value-not-real");
    expect(fingerprint).toMatch(/^sha256:[0-9a-f]{32}$/);
    expect(fingerprint).not.toContain("fictional");
    expect(keyFingerprint("another-fictional-key")).not.toBe(fingerprint);
  });
});

describe.skipIf(!uvIsInstalled())("the real GTA sidecar", () => {
  it("starts on first use, lists models, starts again after a crash, and stops", async () => {
    const states: GtaSidecarState[] = [];
    const gta = testGtaSidecar(() =>
      Promise.resolve([gtaRouteConfig("local", { api: "openai_compatible", base_url: baseUrl, key: "k", models: [], capability_overrides: [] }, "fictional-key-value-not-real")]),
    );
    gta.onStateChange((state) => states.push(state));
    try {
      expect(gta.state).toBe("stopped");
      const discovered = await gta.discover("local", true);
      expect(discovered.models.map((model) => model.model)).toEqual(["fake-model"]);
      expect(gta.identity).toMatchObject({ version: expect.any(String) as string, contract_version: "1.2.0" });
      expect((await gta.routesStatus())[0]).toMatchObject({ route_id: "local", state: "ok" });

      const processId = gta.processId;
      expect(processId).not.toBeNull();
      process.kill(processId ?? 0);
      await eventually(() => gta.state === "ready" && gta.processId !== processId, 60_000);
      expect(states).toEqual(["starting", "ready", "restarting", "starting", "ready"]);
      expect((await gta.discover("local", false)).models).toHaveLength(1);
    } finally {
      await gta.stop();
    }
    expect(gta.state).toBe("stopped");
    expect(gta.processId).toBeNull();
  }, 120_000);
});
