import { createHash, createPrivateKey, createPublicKey, generateKeyPairSync, sign, type KeyObject } from "node:crypto";

import type { SecretStore } from "../secrets/secretStore.js";

/**
 * The connector's Ed25519 device key (connector.md CN-2, ADR-0009). The private key lives
 * in the OS keychain under the installation and server origin and never leaves the PC.
 */
export class DeviceIdentity {
  private constructor(private readonly privateKey: KeyObject) {}

  static generate(): DeviceIdentity {
    return new DeviceIdentity(generateKeyPairSync("ed25519").privateKey);
  }

  static load(store: SecretStore, serverOrigin: string): DeviceIdentity | null {
    const encoded = store.read(serverOrigin);
    if (encoded === null) return null;
    return new DeviceIdentity(
      createPrivateKey({ key: Buffer.from(encoded, "base64url"), format: "der", type: "pkcs8" }),
    );
  }

  save(store: SecretStore, serverOrigin: string): void {
    store.write(serverOrigin, this.privateKey.export({ format: "der", type: "pkcs8" }).toString("base64url"));
  }

  /** The raw 32-byte public key, base64url without padding, as the server stores it. */
  publicKeyBase64Url(): string {
    const jwk = createPublicKey(this.privateKey).export({ format: "jwk" });
    if (typeof jwk.x !== "string") throw new Error("Ed25519 public key has no x coordinate.");
    return jwk.x;
  }

  /** What the pairing page shows for this device, to compare before approving (Q-59). */
  keyFingerprint(): string {
    return keyFingerprint(this.publicKeyBase64Url());
  }

  signBase64Url(message: string): string {
    return sign(null, Buffer.from(message, "utf8"), this.privateKey).toString("base64url");
  }
}

const fingerprintBytes = 16;
const fingerprintGroupLength = 4;

/**
 * The server's fingerprint of a device key: the first 16 bytes of the SHA-256 of the raw
 * public key, hexadecimal in groups of four, joined by colons
 * (`server/src/dmw/accounts/domain/connectors.py`, `DevicePublicKey.fingerprint`).
 */
export function keyFingerprint(publicKeyBase64Url: string): string {
  const digest = createHash("sha256").update(Buffer.from(publicKeyBase64Url, "base64url")).digest("hex").slice(0, fingerprintBytes * 2);
  return (digest.match(new RegExp(`.{${String(fingerprintGroupLength)}}`, "g")) ?? []).join(":");
}

/**
 * The bytes the connector signs for one connection (connector-protocol.md
 * "Authentication"). The origin is the one the connector paired with and connected to,
 * never the one the challenge names.
 */
export function authenticationMessage(pairedOrigin: string, connectorId: string, nonce: string): string {
  return `dmw-connector-auth/1\n${pairedOrigin}\n${connectorId}\n${nonce}`;
}

export class ChallengeOriginMismatchError extends Error {
  constructor() {
    super("The server's challenge names another origin than the one this connector paired with; refused.");
  }
}

export function signChallenge(
  identity: DeviceIdentity,
  pairedOrigin: string,
  connectorId: string,
  challenge: { readonly nonce: string; readonly server_origin: string },
): string {
  if (challenge.server_origin.toLowerCase().replace(/\/+$/, "") !== pairedOrigin) throw new ChallengeOriginMismatchError();
  return identity.signBase64Url(authenticationMessage(pairedOrigin, connectorId, challenge.nonce));
}
