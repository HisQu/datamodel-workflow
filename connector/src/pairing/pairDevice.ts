import os from "node:os";
import { setTimeout as sleep } from "node:timers/promises";

import type { ServerOrigin } from "../config/serverOrigin.js";
import { DeviceIdentity } from "../identity/deviceIdentity.js";
import { writePairingRecord, type PairingRecord } from "../identity/pairingRecord.js";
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

export type PairingOutcome =
  | { readonly kind: "paired"; readonly record: PairingRecord }
  | { readonly kind: "denied" }
  | { readonly kind: "expired" };

/** RFC 8628 §3.5: on `slow_down`, wait five seconds longer from then on. */
const slowDownIncrementSeconds = 5;

/**
 * The device authorization flow (connector.md CN-2). The key pair is made first; the
 * private key is stored in the keychain only once the user approved the device. With the
 * "Connect this PC" link's ticket, which the person confirmed here with its server and
 * account (F122), the authorization starts approved and no page opens; a ticket that no
 * longer counts falls back to the approval in the browser.
 */
export async function pairDevice(input: {
  readonly origin: ServerOrigin;
  readonly client: DeviceAuthorizationClient;
  readonly deviceKeys: SecretStore;
  readonly serverDirectory: string;
  readonly connectorVersion: string;
  readonly label: string;
  readonly pairingTicket?: string | undefined;
  readonly interaction: PairingInteraction;
}): Promise<PairingOutcome> {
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
