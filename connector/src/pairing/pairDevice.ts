import os from "node:os";
import { setTimeout as sleep } from "node:timers/promises";

import type { ServerOrigin } from "../config/serverOrigin.js";
import { DeviceIdentity } from "../identity/deviceIdentity.js";
import { readLocalPairing, writePairingRecord, type PairingRecord } from "../identity/pairingRecord.js";
import { protocolTimestamp } from "../protocol/identifiers.js";
import type { SecretStore } from "../secrets/secretStore.js";
import type { DeviceAuthorization, DeviceAuthorizationClient } from "./deviceAuthorizationClient.js";

export interface PairingInteraction {
  /**
   * Show the user code and open the verification page. `keyFingerprint` is what the page
   * shows for this device, so the user can check that they approve this PC (Q-59).
   */
  showUserCode(authorization: DeviceAuthorization, keyFingerprint: string): void;
  /** The pairing link's ticket no longer counts: the browser approves this PC instead. */
  ticketRefused(): void;
}

/**
 * The lock a running connector holds for its server (`runtime/processLock.ts`), which the command
 * line passes in, as pairing is a lower layer than the runtime (`layers.json`): taken, or held by
 * that live process (`null` when it hasn't named itself yet).
 */
export type ConnectorLockAttempt =
  | { readonly kind: "taken"; readonly release: () => void }
  | { readonly kind: "busy"; readonly processId: number | null };

export type PairingOutcome =
  | { readonly kind: "paired"; readonly record: PairingRecord }
  | { readonly kind: "already_paired"; readonly record: PairingRecord }
  | { readonly kind: "busy"; readonly processId: number | null }
  | { readonly kind: "denied" }
  | { readonly kind: "expired" };

export interface PairingInput {
  readonly origin: ServerOrigin;
  readonly client: DeviceAuthorizationClient;
  readonly deviceKeys: SecretStore;
  readonly serverDirectory: string;
  readonly connectorVersion: string;
  readonly label: string;
  readonly pairingTicket?: string | undefined;
  readonly interaction: PairingInteraction;
  /** `pair --if-not-paired`: a pairing that still counts (`readLocalPairing`) stays as it is. */
  readonly keepCurrentPairing: boolean;
  /** Held from before a code is asked for until the new pairing is saved or failed. */
  readonly takeConnectorLock: () => ConnectorLockAttempt;
}

/** RFC 8628 §3.5: on `slow_down`, wait five seconds longer from then on. */
const slowDownIncrementSeconds = 5;

/**
 * Pairs this PC with a server, or replaces its pairing (connector.md CN-2). A pairing is replaced
 * only under the connector lock, so never while the connector that uses it runs or another pairing
 * of that server is under way: then the answer is `busy`, and the server is asked for nothing. Until
 * the server approves the new device, the old key, record and ending facts stay as they are.
 */
export async function pairDevice(input: PairingInput): Promise<PairingOutcome> {
  // The keychain is read before a code is shown: a PC without one can't keep the key (Q-48),
  // so it stops here, not after the person approved it.
  input.deviceKeys.read(input.origin);
  // Looked at before the lock as well: a pairing that counts is kept while its connector runs (RE-7).
  const kept = keptPairing(input);
  if (kept !== null) return kept;
  const lock = input.takeConnectorLock();
  if (lock.kind === "busy") return { kind: "busy", processId: lock.processId };
  try {
    // A pairing that another process finished between the look and the lock is kept too.
    return keptPairing(input) ?? await authorize(input);
  } finally {
    lock.release();
  }
}

function keptPairing(input: PairingInput): PairingOutcome | null {
  if (!input.keepCurrentPairing) return null;
  const current = readLocalPairing(input.serverDirectory, input.origin, input.deviceKeys);
  return current.kind === "paired" ? { kind: "already_paired", record: current.record } : null;
}

/**
 * The device authorization flow. The key pair is made first; the private key is stored in the
 * keychain only once the user approved the device. With the "Connect this PC" link's ticket, which
 * the person confirmed here with its server and account (F122), the authorization starts approved
 * and no page opens; a ticket that no longer counts falls back to the approval in the browser.
 */
async function authorize(input: PairingInput): Promise<PairingOutcome> {
  const identity = DeviceIdentity.generate();
  const request = {
    public_key: identity.publicKeyBase64Url(),
    label: input.label,
    platform: { os: process.platform, arch: os.arch() },
    connector_version: input.connectorVersion,
  };
  const ticketed = input.pairingTicket === undefined ? null : await input.client.startWithTicket(request, input.pairingTicket);
  if (ticketed === "ticket_refused") input.interaction.ticketRefused();
  const approvedAtStart = ticketed !== null && ticketed !== "ticket_refused";
  const authorization = approvedAtStart ? ticketed : await input.client.start(request);
  if (!approvedAtStart) input.interaction.showUserCode(authorization, identity.keyFingerprint());

  let intervalSeconds = authorization.interval;
  // Approved at the start, it is collected at once.
  let waitSeconds = approvedAtStart ? 0 : intervalSeconds;
  const deadline = Date.now() + authorization.expires_in * 1000;
  while (Date.now() < deadline) {
    await sleep(waitSeconds * 1000);
    const poll = await input.client.poll(authorization.device_code);
    waitSeconds = intervalSeconds;
    switch (poll.status) {
      case "pending":
        continue;
      case "slow_down":
        intervalSeconds += slowDownIncrementSeconds;
        waitSeconds = intervalSeconds;
        continue;
      case "denied":
        return { kind: "denied" };
      case "expired":
        return { kind: "expired" };
      case "approved": {
        if (poll.connector_id === null) throw new Error("The server approved the device without a connector ID.");
        // The key goes first: a stop between the two leaves a key that isn't the record's, which no longer counts.
        identity.save(input.deviceKeys, input.origin);
        const record: PairingRecord = {
          server_origin: input.origin,
          connector_id: poll.connector_id,
          public_key: identity.publicKeyBase64Url(),
          paired_at: protocolTimestamp(),
        };
        writePairingRecord(input.serverDirectory, record);
        return { kind: "paired", record };
      }
    }
  }
  return { kind: "expired" };
}
