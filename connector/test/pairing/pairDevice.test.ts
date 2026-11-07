import { afterEach, describe, expect, it } from "vitest";

import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { DeviceAuthorizationClient } from "../../src/pairing/deviceAuthorizationClient.js";
import { pairDevice, type PairingInteraction } from "../../src/pairing/pairDevice.js";
import { removeTemporaryDirectories, temporaryDirectory } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

const origin = parseServerOrigin("https://dmw.example.invalid");
const ticket = "dmwp_fictional-ticket-for-tests";
const authorization = {
  device_code: "dmwd_fictional",
  user_code: "BCDF-GHJK",
  verification_uri: `${origin}/connectors/pair`,
  verification_uri_complete: `${origin}/connectors/pair?user_code=BCDF-GHJK`,
  expires_in: 600,
  interval: 0,
};
const ticketRefused = { status: 404, detail: "This pairing link is no longer valid.", details: { resource_kind: "pairing_ticket" } };

/** A server that answers each route from a queue, and records what it was sent. */
function fakeServer(answers: Record<string, { status: number; body: unknown }[]>) {
  const sent: { path: string; body: Record<string, unknown> }[] = [];
  const fetchFunction = ((url: string | URL, init?: RequestInit) => {
    const path = new URL(url).pathname;
    sent.push({ path, body: JSON.parse(init?.body as string) as Record<string, unknown> });
    const answer = answers[path]?.shift();
    if (answer === undefined) return Promise.reject(new Error(`unexpected request to ${path}`));
    return Promise.resolve(new Response(JSON.stringify(answer.body), { status: answer.status, headers: { "Content-Type": "application/json" } }));
  }) as typeof fetch;
  return { sent, client: new DeviceAuthorizationClient(origin, 5_000, fetchFunction) };
}

function recordingInteraction() {
  const shown: string[] = [];
  const interaction: PairingInteraction = {
    showUserCode: (started) => { shown.push(`code ${started.user_code}`); },
    ticketRefused: () => { shown.push("ticket refused"); },
  };
  return { shown, interaction };
}

function pair(client: DeviceAuthorizationClient, interaction: PairingInteraction, pairingTicket?: string) {
  return pairDevice({
    origin,
    client,
    deviceKeys: new InMemorySecretStore(),
    serverDirectory: temporaryDirectory("pairing"),
    connectorVersion: "0.1.2",
    label: "Fictional laptop",
    pairingTicket,
    interaction,
    keepCurrentPairing: false,
    takeConnectorLock: () => ({ kind: "taken", release: () => undefined }),
  });
}

afterEach(async () => { await removeTemporaryDirectories(); });

describe("pairing with the \"Connect this PC\" link's ticket (F122)", () => {
  it("pairs at once once the person confirmed it here, without the approval page", async () => {
    const { sent, client } = fakeServer({
      "/api/connectors/device-authorizations": [{ status: 201, body: authorization }],
      "/api/connectors/device-authorizations/poll": [{ status: 200, body: { status: "approved", connector_id: "connector-1", interval: 5 } }],
    });
    const { shown, interaction } = recordingInteraction();

    const outcome = await pair(client, interaction, ticket);

    expect(outcome).toMatchObject({ kind: "paired", record: { connector_id: "connector-1" } });
    expect(shown).toEqual([]);
    expect(sent[0]?.body["pairing_ticket"]).toBe(ticket);
  });

  it("falls back to the approval in the browser when the ticket no longer counts", async () => {
    const { sent, client } = fakeServer({
      "/api/connectors/device-authorizations": [{ status: 404, body: ticketRefused }, { status: 201, body: authorization }],
      "/api/connectors/device-authorizations/poll": [{ status: 200, body: { status: "approved", connector_id: "connector-1", interval: 0 } }],
    });
    const { shown, interaction } = recordingInteraction();

    const outcome = await pair(client, interaction, ticket);

    expect(outcome.kind).toBe("paired");
    expect(shown).toEqual(["ticket refused", "code BCDF-GHJK"]);
    expect(sent.map((request) => "pairing_ticket" in request.body)).toEqual([true, false, false]);
  });

  it("names the ticket's account for the dialog, and none for a ticket that no longer counts", async () => {
    const { client } = fakeServer({
      "/api/connectors/pairing-tickets/look-up": [
        { status: 200, body: { email: "cora@example.invalid", expires_in: 540 } },
        { status: 404, body: ticketRefused },
      ],
    });

    expect(await client.lookUpTicket(ticket)).toEqual({ email: "cora@example.invalid" });
    expect(await client.lookUpTicket(ticket)).toBeNull();
  });
});
