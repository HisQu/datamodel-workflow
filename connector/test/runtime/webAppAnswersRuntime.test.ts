import fs from "node:fs";
import http from "node:http";
import path from "node:path";

import { afterEach, describe, expect, it, vi } from "vitest";

import { ApprovalPageServer } from "../../src/approvalPage/approvalPageServer.js";
import { CapabilityReporter } from "../../src/capabilities/capabilityReporter.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { DeviceIdentity } from "../../src/identity/deviceIdentity.js";
import { readPairingRecord, writePairingRecord } from "../../src/identity/pairingRecord.js";
import { RotatingFileSink, StructuredLogger } from "../../src/logging/logger.js";
import type { PendingToolApproval, ServerMessageOfType, ToolRunStart } from "../../src/protocol/messages.js";
import { runConnector } from "../../src/runtime/connectorRuntime.js";
import { FakeHubServer } from "../fakes/fakeHubServer.js";
import { builtInAgentsOffToml, eventually, protocolExamplesDirectory, temporaryDirectory } from "../support/fixtures.js";
import { holdLock } from "../support/heldLock.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";
import { toolTurnStartMessage } from "../support/toolTurnFixtures.js";

const connectorId = "0192f0d0-9999-7000-8000-000000000009";
/** The account the fake hub's welcome names: the one this fictional pairing belongs to. */
const pairedUserId = "0192f0d0-7777-7000-8000-000000000007";

const stops: (() => Promise<void>)[] = [];

afterEach(async () => {
  for (const stop of stops.splice(0)) await stop();
});

/** The real connector runtime against a scripted hub: a fictional pairing, no agents, its own page on 127.0.0.1. */
async function runningConnector() {
  const identity = DeviceIdentity.generate();
  const hub = new FakeHubServer({ connectorId, publicKeyBase64Url: identity.publicKeyBase64Url() });
  const origin = parseServerOrigin(await hub.origin());
  const deviceKeys = new InMemorySecretStore();
  identity.save(deviceKeys, origin);
  const dataDirectory = temporaryDirectory("web-app-answers-runtime");
  const serverDirectory = path.join(dataDirectory, "server");
  fs.mkdirSync(serverDirectory, { recursive: true });
  const configuration = parseConfiguration(`[logging]\nmaximum_file_bytes = 65536\nfiles_kept = 1\n\n[tool_consent.page]\nopen_browser = "never"\n\n${builtInAgentsOffToml}`, "walk.toml");
  const said: string[] = [];
  const stop = new AbortController();
  writePairingRecord(serverDirectory, { server_origin: origin, connector_id: connectorId, public_key: identity.publicKeyBase64Url(), paired_at: "2026-10-29T13:00:00.000Z" });
  const sink = new RotatingFileSink(path.join(dataDirectory, "logs", "connector.jsonl"), configuration.logging.maximum_file_bytes, configuration.logging.files_kept);
  const stopped = runConnector(
    {
      configuration,
      configurationFile: path.join(dataDirectory, "connector.toml"),
      origin,
      pairing: { server_origin: origin, connector_id: connectorId, public_key: identity.publicKeyBase64Url(), paired_at: "2026-10-29T13:00:00.000Z" },
      dataDirectory,
      serverDirectory,
      apiKeyStore: new InMemorySecretStore(),
      deviceKeyStore: deviceKeys,
      logger: new StructuredLogger(sink, { server: origin }),
      say: (line) => said.push(line),
    },
    stop.signal,
  );
  stops.push(async () => {
    stop.abort();
    await stopped;
    await hub.stop();
  });
  await eventually(() => hub.messagesOfType("connector.hello.ack").length > 0 || hub.messagesOfType("connector.hello").length > 0, 20_000);
  return { hub, said, serverDirectory, stopped, sink };
}

type Hub = Awaited<ReturnType<typeof runningConnector>>["hub"];

/** Sends the turn and waits for the request it then waits on. */
async function waitingOn(hub: Hub, turn: ToolRunStart): Promise<PendingToolApproval> {
  const before = hub.messagesOfType("turn.rejected").length;
  hub.send("turn.start", turn);
  await eventually(() => hub.messagesOfType("turn.rejected").length > before, 10_000);
  const rejected = hub.messagesOfType("turn.rejected").at(-1)?.payload;
  expect(rejected).toMatchObject({ turn_id: turn.turn_id, retriable: true, problem: { code: "tool_consent_required" } });
  return rejected?.["pending_approval"] as PendingToolApproval;
}

/** Relays an answer as the server does and returns the connector's outcome. */
async function relay(hub: Hub, turn: ToolRunStart, pending: PendingToolApproval, answer: "approved" | "denied"): Promise<unknown> {
  const before = hub.messagesOfType("tool_approval.answered").length;
  hub.send("tool_approval.answer", { request_id: pending.request_id, turn_id: turn.turn_id, tool_ref: pending.tool.tool_ref, input_digest: pending.input_digest, answer, answered_by: pairedUserId });
  await eventually(() => hub.messagesOfType("tool_approval.answered").length > before, 10_000);
  return hub.messagesOfType("tool_approval.answered").at(-1)?.payload["outcome"];
}

function post(url: string, body: unknown, headers: Record<string, string> = {}): Promise<{ status: number; body: string }> {
  const target = new URL(url);
  return new Promise((resolve, reject) => {
    const request = http.request(target, { method: "POST", headers: { host: target.host, origin: target.origin, "content-type": "application/json", ...headers } }, (response) => {
      const chunks: Buffer[] = [];
      response.on("data", (chunk: Buffer) => chunks.push(chunk));
      response.on("end", () => { resolve({ status: response.statusCode ?? 0, body: Buffer.concat(chunks).toString("utf8") }); });
    });
    request.on("error", reject);
    request.end(JSON.stringify(body));
  });
}

describe("a waiting tool version answered in the web app, through the running connector (connector.md TA-6)", () => {
  // Spec: R3-S1: cleanup may rotate the log, but refusal still prevents reusing this credential.
  it("retains the refusal after cleanup rotates the only log", async () => {
    const { hub, serverDirectory, stopped, sink } = await runningConnector();
    const write = sink.write.bind(sink);
    vi.spyOn(sink, "write").mockImplementation((line: string) => {
      if ((JSON.parse(line) as { event: string }).event === "connector_stopping") {
        // Put this event one byte before the configured rotation boundary.
        write(" ".repeat(65536));
        write(" ".repeat(65536 - Buffer.byteLength(line, "utf8") - 1));
      }
      write(line);
    });
    const refused = JSON.parse(fs.readFileSync(path.join(protocolExamplesDirectory, "connection.rejected.json"), "utf8")) as ServerMessageOfType<"connection.rejected">;
    hub.send("connection.rejected", refused.payload);
    await expect(stopped).resolves.toBe("authentication_refused");
    expect(JSON.parse(fs.readFileSync(path.join(serverDirectory, `pairing-ended-${connectorId}.json`), "utf8"))).toMatchObject({ reason: "authentication_refused", at: expect.any(String) as unknown });
  });

  // Spec: owner's R1 steer: stop after refusal; successful re-pairing replaces the old record.
  it.each(["authentication_refused", "revoked"] as const)("stops after %s and keeps the pairing until replacement", async (reason) => {
    const { hub, serverDirectory, stopped } = await runningConnector();
    const pairing = readPairingRecord(serverDirectory);
    if (reason === "revoked") hub.send("connector.revoked", {});
    else {
      const refused = JSON.parse(fs.readFileSync(path.join(protocolExamplesDirectory, "connection.rejected.json"), "utf8")) as { payload: object };
      hub.send("connection.rejected", refused.payload);
    }
    await expect(stopped).resolves.toBe(reason);
    expect(readPairingRecord(serverDirectory)).toEqual(pairing);
    expect(JSON.parse(fs.readFileSync(path.join(serverDirectory, `pairing-ended-${connectorId}.json`), "utf8"))).toMatchObject({ reason, at: expect.any(String) as unknown });
    expect(hub.connections).toBe(1);
  });

  // Spec: a server asking for a protocol update has not refused the PC's credential (R1-S1).
  it("keeps the pairing when the server asks for a protocol update", async () => {
    const { hub, serverDirectory, stopped } = await runningConnector();
    const pairing = readPairingRecord(serverDirectory);
    const refused = JSON.parse(fs.readFileSync(path.join(protocolExamplesDirectory, "connection.rejected.json"), "utf8")) as ServerMessageOfType<"connection.rejected">;
    hub.send("connection.rejected", { problem: { ...refused.payload.problem, code: "protocol_version_unsupported", type: "urn:dmw:error:protocol_version_unsupported", status: 426, title: "Protocol version unsupported" } });
    await expect(stopped).resolves.toBe("protocol_version_unsupported");
    expect(readPairingRecord(serverDirectory)).toEqual(pairing);
    expect(fs.existsSync(path.join(serverDirectory, `pairing-ended-${connectorId}.json`))).toBe(false);
  });

  // Spec: once `runConnector` has resolved, none of the work it started still runs: none of it writes a log line.
  it("ends the work it started in the background before it says it has ended", async () => {
    // The API routes' check, started in the background, fails only once the runtime has stopped
    // everything else: the approval page, the last of its own parts, has stopped.
    let failLate = (): void => undefined;
    const lateCheck = new Promise<void>((_resolve, reject) => {
      failLate = () => { reject(new Error("fictional late failure")); };
    });
    void lateCheck.catch(() => undefined);
    vi.spyOn(CapabilityReporter.prototype, "refreshApiRoutes").mockReturnValue(lateCheck);
    // A failure before the release below must not leave the runtime waiting on it in the teardown.
    stops.push(() => { failLate(); return Promise.resolve(); });
    const pageStops = vi.spyOn(ApprovalPageServer.prototype, "stop");
    const { hub, stopped, sink } = await runningConnector();
    let ended = false;
    void stopped.then(() => { ended = true; });
    const writtenAfterEnd: string[] = [];
    const write = sink.write.bind(sink);
    vi.spyOn(sink, "write").mockImplementation((line: string) => {
      if (ended) writtenAfterEnd.push((JSON.parse(line) as { event: string }).event);
      write(line);
    });
    hub.send("connector.revoked", {});
    await eventually(() => pageStops.mock.results.length > 0, 10_000);
    await pageStops.mock.results[0]?.value;
    // A turn of the event loop later: past every step the runtime takes once its page has stopped.
    await new Promise<void>((resolve) => { setImmediate(() => { failLate(); resolve(); }); });
    await expect(stopped).resolves.toBe("revoked");
    expect(writtenAfterEnd).toEqual([]);
  });

  // Spec: refusal belongs to the running pairing; a newly approved replacement stays (R1-S2).
  it("keeps a new pairing when the old runtime is revoked", async () => {
    const { hub, serverDirectory, stopped } = await runningConnector();
    const replacement = { server_origin: await hub.origin(), connector_id: "fictional-new-pc", public_key: "fictional-new-key", paired_at: "2026-10-30T00:00:00Z" };
    writePairingRecord(serverDirectory, replacement);
    hub.send("connector.revoked", {});
    await expect(stopped).resolves.toBe("revoked");
    expect(readPairingRecord(serverDirectory)).toEqual(replacement);
    expect(fs.existsSync(path.join(serverDirectory, `pairing-ended-${replacement.connector_id}.json`))).toBe(false);
  });

  it("records the owner's approval and runs the step, records a decline, and lets an answer on the PC's page win", async () => {
    const { hub, said } = await runningConnector();

    // Approved in the web app: recorded, and the next attempt runs the tool.
    const first = toolTurnStartMessage().payload;
    const firstPending = await waitingOn(hub, first);
    expect(firstPending).toMatchObject({ input_digest: first.input_digest, tool: { tool_ref: first.run.tool.ref } });
    expect(await relay(hub, first, firstPending, "approved")).toBe("recorded");
    hub.send("turn.start", { ...first, attempt: 2 });
    await eventually(() => hub.messagesOfType("turn.finished").some((message) => message.payload["turn_id"] === first.turn_id), 20_000);
    expect(hub.messagesOfType("turn.accepted").map((message) => message.payload["turn_id"])).toContain(first.turn_id);
    expect(await relay(hub, first, firstPending, "approved")).toBe("not_pending");

    // Declined in the web app: the next attempt is refused as a declined version.
    const second = toolTurnStartMessage({ variant: "another version" }).payload;
    const secondPending = await waitingOn(hub, second);
    expect(await relay(hub, second, secondPending, "denied")).toBe("recorded");
    const rejections = hub.messagesOfType("turn.rejected").length;
    hub.send("turn.start", { ...second, attempt: 2 });
    await eventually(() => hub.messagesOfType("turn.rejected").length > rejections, 10_000);
    expect(hub.messagesOfType("turn.rejected").at(-1)?.payload).toMatchObject({ turn_id: second.turn_id, retriable: false, problem: { code: "item_tools_denied" } });

    // Answered on the PC's own page first: the web app's answer then finds nothing.
    const third = toolTurnStartMessage({ variant: "a third version" }).payload;
    const thirdPending = await waitingOn(hub, third);
    // A waiting tool opens nothing on the PC (Johannes, 3 Nov 18:47): its owner asks for the
    // page's sign-in link, as `dmw-connector tools page` does.
    const pageUrl = said.find((line) => line.startsWith("Tool approvals and agents on this PC: "))?.split(" ")[7] ?? "";
    expect((await post(new URL("api/sign-in-link", pageUrl).toString(), {})).status).toBe(202);
    const link = said.findLast((line) => line.includes("#unlock="))?.split(" ").at(-1) ?? "";
    const page = new URL(link);
    const { session } = JSON.parse((await post(`${page.origin}/api/session`, { token: page.hash.replace("#unlock=", "") })).body) as { session: string };
    const answered = await post(`${page.origin}/api/answer`, { tool_ref: third.run.tool.ref, answer: "approved", waiting_only: true }, { authorization: `Bearer ${session}` });
    expect(answered.status).toBe(200);
    expect(JSON.parse(answered.body)).toMatchObject({ waiting: [], answers: expect.arrayContaining([expect.objectContaining({ tool_ref: first.run.tool.ref, via: "web_app" })]) as unknown });
    expect(await relay(hub, third, thirdPending, "denied")).toBe("not_pending");
  }, 60_000);

  it("keeps running when the consent files stay busy, answering nothing, so the person tries again (Sol r2 S4)", async () => {
    const { hub, serverDirectory } = await runningConnector();
    const turn = toolTurnStartMessage({ variant: "busy lock" }).payload;
    const pending = await waitingOn(hub, turn);
    // Another process holds the store's lock past the answer's wait: the answer gives up.
    const holder = await holdLock(path.join(serverDirectory, "tool-consent-lock.sqlite"));
    hub.send("tool_approval.answer", { request_id: pending.request_id, turn_id: turn.turn_id, tool_ref: pending.tool.tool_ref, input_digest: pending.input_digest, answer: "approved", answered_by: pairedUserId });
    await new Promise((resolve) => setTimeout(resolve, 3000));
    expect(hub.messagesOfType("tool_approval.answered")).toEqual([]);
    await holder.kill();
    expect(await relay(hub, turn, pending, "approved")).toBe("recorded");
  }, 60_000);
});
