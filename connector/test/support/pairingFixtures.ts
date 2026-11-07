import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { writePairingRecord, type PairingRecord } from "../../src/identity/pairingRecord.js";
import type { SecretStore } from "../../src/secrets/secretStore.js";

/**
 * Pairs this fictional PC with `origin` as the connector does once approved: the device key in
 * `deviceKeys`, then the record naming its public key. With `heldKey`, the PC holds that other key
 * instead, as after a stop between the two writes; with `null`, it holds none.
 */
export function pairThisPc(
  serverDirectory: string,
  origin: string,
  deviceKeys: SecretStore,
  connectorId: string,
  options: { readonly pairedAt?: string | undefined; readonly heldKey?: DeviceIdentity | null | undefined } = {},
): PairingRecord {
  const identity = DeviceIdentity.generate();
  const held = options.heldKey === undefined ? identity : options.heldKey;
  if (held === null) deviceKeys.remove(origin);
  else held.save(deviceKeys, origin);
  const record = { server_origin: origin, connector_id: connectorId, public_key: identity.publicKeyBase64Url(), paired_at: options.pairedAt ?? "2026-11-01T10:00:00Z" };
  writePairingRecord(serverDirectory, record);
  return record;
}
