import { createPublicKey, randomBytes, verify } from "node:crypto";
import type { AddressInfo } from "node:net";

import { WebSocketServer, type WebSocket } from "ws";

import { authenticationMessage } from "../../src/identity/deviceIdentity.js";
import { newMessageId } from "../../src/protocol/identifiers.js";

export interface FakeHubOptions {
  readonly connectorId: string;
  readonly publicKeyBase64Url: string;
  readonly heartbeatIntervalSeconds?: number;
  /** The origin the challenge names; defaults to the server's own. */
  readonly challengeOrigin?: string;
  /** The features this server speaks; the welcome agrees to those the connector lists too. */
  readonly features?: readonly string[];
}

interface ReceivedMessage {
  readonly connection: number;
  readonly type: string;
  readonly message_id: string;
  readonly in_reply_to: string | null;
  readonly payload: Record<string, unknown>;
}

/**
 * A scripted connector hub for tests (connector-protocol.md "Connection lifecycle"):
 * challenge, signature check with the public key only, welcome, hello ack. Tests drive
 * everything else through `send` and `dropConnection`.
 */
export class FakeHubServer {
  readonly received: ReceivedMessage[] = [];
  readonly authenticatedConnections: number[] = [];
  private readonly server = new WebSocketServer({
    host: "127.0.0.1",
    port: 0,
    handleProtocols: (protocols) => (protocols.has("dmw-connector.v1") ? "dmw-connector.v1" : false),
  });
  private connectionCount = 0;
  private current: WebSocket | null = null;
  private readonly nonces = new Map<number, string>();

  constructor(private readonly options: FakeHubOptions) {
    this.server.on("connection", (socket) => { this.accept(socket); });
  }

  async origin(): Promise<string> {
    if (!this.server.address()) await new Promise((resolve) => this.server.once("listening", resolve));
    const { port } = this.server.address() as AddressInfo;
    return `http://127.0.0.1:${port}`;
  }

  get connections(): number {
    return this.connectionCount;
  }

  messagesOfType(type: string): ReceivedMessage[] {
    return this.received.filter((message) => message.type === type);
  }

  send(type: string, payload: object, inReplyTo: string | null = null): void {
    this.current?.send(JSON.stringify({ protocol: "dmw-connector/1", message_id: newMessageId(), sent_at: new Date().toISOString(), in_reply_to: inReplyTo, type, payload }));
  }

  /** The connection breaks without a close handshake, as when a network goes away. */
  dropConnection(): void {
    this.current?.terminate();
  }

  close(code: number): void {
    this.current?.close(code, "test");
  }

  async stop(): Promise<void> {
    for (const client of this.server.clients) client.terminate();
    await new Promise<void>((resolve) => {
      this.server.close(() => { resolve(); });
    });
  }

  private accept(socket: WebSocket): void {
    this.connectionCount += 1;
    const connection = this.connectionCount;
    this.current = socket;
    const nonce = randomBytes(32).toString("base64url");
    this.nonces.set(connection, nonce);
    socket.on("message", (data: Buffer) => { this.receive(connection, JSON.parse(data.toString("utf8")) as ReceivedMessage); });
    void this.origin().then((origin) => {
      this.send("auth.challenge", { nonce, server_origin: this.options.challengeOrigin ?? origin, server_time: new Date().toISOString(), protocol_versions: [1] });
    });
  }

  private receive(connection: number, message: ReceivedMessage): void {
    this.received.push({ ...message, connection });
    if (message.type === "auth.response") void this.authenticate(connection, message);
    if (message.type === "connector.hello") this.send("connector.hello.ack", {}, message.message_id);
    if (message.type === "heartbeat") this.send("heartbeat.ack", { server_time: new Date().toISOString() }, message.message_id);
  }

  private async authenticate(connection: number, message: ReceivedMessage): Promise<void> {
    const origin = await this.origin();
    const signed = authenticationMessage(origin, this.options.connectorId, this.nonces.get(connection) ?? "");
    const publicKey = createPublicKey({ key: { kty: "OKP", crv: "Ed25519", x: this.options.publicKeyBase64Url }, format: "jwk" });
    const valid =
      message.payload["connector_id"] === this.options.connectorId &&
      verify(null, Buffer.from(signed, "utf8"), publicKey, Buffer.from(String(message.payload["signature"]), "base64url"));
    if (!valid) {
      this.close(4401);
      return;
    }
    this.authenticatedConnections.push(connection);
    this.send("connection.welcome", {
      connection_id: "0192f0d0-8888-7000-8000-000000000008",
      protocol_version: 1,
      user_id: "0192f0d0-7777-7000-8000-000000000007",
      heartbeat_interval_seconds: this.options.heartbeatIntervalSeconds ?? 15,
      missed_heartbeats_before_offline: 3,
      maximum_frame_bytes: 4194304,
      mcp_endpoint_url: "https://dmw.example.invalid/mcp",
      features: (this.options.features ?? []).filter((feature) => (message.payload["features"] as string[]).includes(feature)),
      server_time: new Date().toISOString(),
    }, message.message_id);
  }
}
