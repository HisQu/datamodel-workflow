import { createPublicKey, verify } from "node:crypto";

import { describe, expect, it } from "vitest";

import {
  authenticationMessage,
  ChallengeOriginMismatchError,
  DeviceIdentity,
  signChallenge,
} from "../../src/identity/deviceIdentity.js";
import { required } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const origin = "https://dmw.example.invalid";
const connectorId = "0192f0d0-6666-7000-8000-000000000006";
const nonce = "ZmljdGlvbmFsLW5vbmNlLWZvci10ZXN0cy0zMmJ5dGVz";

/** Verifies as the server does: with the stored raw public key only. */
function serverVerifies(publicKeyBase64Url: string, message: string, signatureBase64Url: string): boolean {
  const publicKey = createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: publicKeyBase64Url }, format: "jwk" });
  return verify(null, Buffer.from(message, "utf8"), publicKey, Buffer.from(signatureBase64Url, "base64url"));
}

describe("challenge signing (connector-protocol.md Authentication)", () => {
  it("signs origin, connector ID and nonce so the server can verify with the public key alone", () => {
    const identity = DeviceIdentity.generate();
    const signature = signChallenge(identity, origin, connectorId, { nonce, server_origin: origin });
    expect(Buffer.from(identity.publicKeyBase64Url(), "base64url")).toHaveLength(32);
    expect(serverVerifies(identity.publicKeyBase64Url(), authenticationMessage(origin, connectorId, nonce), signature)).toBe(true);
    expect(authenticationMessage(origin, connectorId, nonce)).toBe(`dmw-connector-auth/1\n${origin}\n${connectorId}\n${nonce}`);
  });

  it("makes a signature useless for another origin or nonce", () => {
    const identity = DeviceIdentity.generate();
    const signature = signChallenge(identity, origin, connectorId, { nonce, server_origin: origin });
    expect(serverVerifies(identity.publicKeyBase64Url(), authenticationMessage("https://other.example.invalid", connectorId, nonce), signature)).toBe(false);
    expect(serverVerifies(identity.publicKeyBase64Url(), authenticationMessage(origin, connectorId, "b3RoZXI"), signature)).toBe(false);
  });

  it("refuses a challenge that names another origin than the paired one", () => {
    const identity = DeviceIdentity.generate();
    expect(() => signChallenge(identity, origin, connectorId, { nonce, server_origin: "https://evil.example.invalid" })).toThrow(
      ChallengeOriginMismatchError,
    );
  });

  it("keeps the private key in the secret store and signs the same after loading it", () => {
    const store = new InMemorySecretStore();
    const identity = DeviceIdentity.generate();
    identity.save(store, origin);
    const loaded = DeviceIdentity.load(store, origin);
    expect(loaded?.publicKeyBase64Url()).toBe(identity.publicKeyBase64Url());
    const signature = required(loaded, "loaded identity").signBase64Url("fictional message");
    expect(serverVerifies(identity.publicKeyBase64Url(), "fictional message", signature)).toBe(true);
  });
});
