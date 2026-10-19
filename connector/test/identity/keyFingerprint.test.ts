import { describe, expect, it } from "vitest";

import { DeviceIdentity, keyFingerprint } from "../../src/identity/deviceIdentity.js";

describe("key fingerprint", () => {
  it("matches the server's form for a fixed fictional key", () => {
    // 32 bytes 0x01..0x20; the expected value was computed with the server's DevicePublicKey.
    expect(keyFingerprint("AQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobHB0eHyA")).toBe("ae21:6c2e:f524:7a37:82c1:35ef:a279:a3e4");
  });

  it("is what a new device identity shows", () => {
    const identity = DeviceIdentity.generate();
    expect(identity.keyFingerprint()).toBe(keyFingerprint(identity.publicKeyBase64Url()));
    expect(identity.keyFingerprint()).toMatch(/^([0-9a-f]{4}:){7}[0-9a-f]{4}$/);
  });
});
