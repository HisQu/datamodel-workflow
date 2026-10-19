import { describe, expect, it } from "vitest";
import { apiUrl, liveConnectionUrl, parseServerOrigin } from "../../src/config/serverOrigin.js";

describe("server paths under the one public origin (Q-35)", () => {
  const origin = parseServerOrigin("https://dmw.example.invalid");

  it("puts the API routes under /api", () => {
    expect(apiUrl(origin, "/connectors/device-authorizations").toString()).toBe(
      "https://dmw.example.invalid/api/connectors/device-authorizations",
    );
  });

  it("opens the live connection on /api/connectors/live over wss", () => {
    expect(liveConnectionUrl(origin)).toBe("wss://dmw.example.invalid/api/connectors/live");
    expect(liveConnectionUrl(parseServerOrigin("http://127.0.0.1:8080"))).toBe("ws://127.0.0.1:8080/api/connectors/live");
  });
});
