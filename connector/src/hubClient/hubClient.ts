import { liveConnectionUrl, type ServerOrigin } from "../config/serverOrigin.js";
import { ChallengeOriginMismatchError, signChallenge, type DeviceIdentity } from "../identity/deviceIdentity.js";
import type { Logger } from "../logging/logger.js";
import { buildConnectorMessage } from "../protocol/envelope.js";
import { newMessageId } from "../protocol/identifiers.js";
import {
  protocolMajorVersion,
  toolRunsFeature,
  toolRunsInTurnFeature,
  workspacesFeature,
  pagesFeature,
  runBoxesFeature, runPermissionModesFeature,
  agentProgramsFeature,
  agentSignInFeature,
  agentSignOutFeature,
  toolApprovalsFeature,
  agentSessionEvictionFeature,
  toolModelProvisioningFeature,
  stepInstructionsFeature,
  updatesFeature,
  webSocketSubprotocol,
  type ConnectorPayloadOfType,
  type ConnectorToServerMessage,
  type ServerToConnectorMessage,
} from "../protocol/messages.js";
import { createProblem } from "../protocol/problems.js";
import { OutboundMessageInvalidError, assertValidOutbound, parseInboundFrame } from "../protocol/validation.js";
import {
  hubConnectionStateMachine,
  stopReasonForCloseCode,
  type HubConnectionState,
  type HubStopReason,
} from "./connectionStates.js";
import { backoffDelayMilliseconds } from "../timing/backoff.js";
import type { HubSocket, HubSocketFactory } from "./hubSocket.js";

/** What the hub needs from the rest of the connector. */
export interface HubSessionDelegate {
  /** The hello's content; `reportMessageId` is the hello's own ID, named by report problems. */
  hello(reportMessageId: string): ConnectorPayloadOfType<"connector.hello">;
  heartbeat(): ConnectorPayloadOfType<"heartbeat">;
  /** After `connector.hello.ack`, and every `result_resend_seconds` while ready. */
  resendPendingResults(): void;
  /** Turn and session messages, capability refreshes, page openings. */
  handle(message: ServerToConnectorMessage): void;
}

export interface HubClientOptions {
  readonly origin: ServerOrigin;
  readonly connectorId: string;
  readonly identity: DeviceIdentity;
  readonly connectorVersion: string;
  readonly maximumFrameBytes: number;
  readonly resultResendMilliseconds: number;
  readonly reconnectInitialDelayMilliseconds: number;
  readonly reconnectMaximumDelayMilliseconds: number;
  readonly openSocket: HubSocketFactory;
  readonly logger: Logger;
  /** A tray runs this connector (`run --tray`), so the owner's Update can reach it (`updates/1`, F159). */
  readonly underTray?: boolean;
  readonly random?: () => number;
}

/** Silence for this many heartbeat intervals means the connection is gone (connector-protocol.md "Heartbeat"). */
const silentIntervalsBeforeReconnect = 2;

/**
 * The connector's one outward WebSocket (connector-protocol.md, ADR-0011): challenge
 * signing, hello, heartbeat, reconnect with back-off, and resumption from the hello.
 */
export class HubClient {
  private state: HubConnectionState = "idle";
  private socket: HubSocket | null = null;
  private delegate: HubSessionDelegate | null = null;
  private failedAttempts = 0;
  private frameLimit: number;
  private heartbeatTimer: NodeJS.Timeout | null = null;
  private silenceTimer: NodeJS.Timeout | null = null;
  private resendTimer: NodeJS.Timeout | null = null;
  private reconnectTimer: NodeJS.Timeout | null = null;
  private silenceLimitMilliseconds = 0;
  private stopReason: HubStopReason | null = null;
  private welcomedUserId: string | null = null;
  private welcomedFeatures: ReadonlySet<string> = new Set();
  private readonly stateListeners: ((state: HubConnectionState) => void)[] = [];
  private readonly stoppedPromise: Promise<HubStopReason>;
  private resolveStopped: (reason: HubStopReason) => void = () => undefined;

  constructor(private readonly options: HubClientOptions) {
    this.frameLimit = options.maximumFrameBytes;
    this.stoppedPromise = new Promise((resolve) => {
      this.resolveStopped = resolve;
    });
  }

  get connectionState(): HubConnectionState {
    return this.state;
  }

  /** The account this connector is paired with, as the server last said (`connection.welcome`); `null` before. */
  get pairedUserId(): string | null {
    return this.welcomedUserId;
  }

  /** Whether the server agreed to a feature this connector listed, as its last `connection.welcome` said. */
  agrees(feature: string): boolean {
    return this.welcomedFeatures.has(feature);
  }

  onStateChange(listener: (state: HubConnectionState) => void): void {
    this.stateListeners.push(listener);
  }

  /** Resolves with the reason once the hub stopped for good. */
  stopped(): Promise<HubStopReason> {
    return this.stoppedPromise;
  }

  start(delegate: HubSessionDelegate): void {
    this.delegate = delegate;
    void this.connect();
  }

  stop(reason: HubStopReason = "shutdown"): void {
    if (this.state === "stopped") return;
    this.stopReason = reason;
    this.clearTimers();
    this.socket?.close(1000, "connector stopping");
    this.socket = null;
    this.transition("stopped");
    this.resolveStopped(reason);
  }

  /** Sends while authenticated; otherwise drops (reliable messages are resent from the journal). */
  send(message: ConnectorToServerMessage): void {
    if (this.socket === null || (this.state !== "greeting" && this.state !== "ready")) return;
    this.write(message);
  }

  private async connect(): Promise<void> {
    if (this.state === "stopped") return;
    this.transition("connecting");
    try {
      const socket = await this.options.openSocket(liveConnectionUrl(this.options.origin), webSocketSubprotocol, {
        onText: (text) => { this.receive(socket, text); },
        onBinary: () => { this.failConnection(socket, 4400, "binary frames are a protocol error"); },
        onClose: (code) => { this.connectionClosed(socket, code); },
      });
      this.socket = socket;
      if (this.isStopped()) {
        socket.close(1000, "connector stopping");
        return;
      }
      this.transition("authenticating");
      this.armSilenceTimer(this.options.reconnectMaximumDelayMilliseconds);
    } catch {
      this.scheduleReconnect(null);
    }
  }

  private receive(socket: HubSocket, text: string): void {
    if (socket !== this.socket) return;
    if (Buffer.byteLength(text, "utf8") > this.frameLimit) {
      this.failConnection(socket, 1009, "frame too large");
      return;
    }
    this.armSilenceTimer(this.silenceLimitMilliseconds || this.options.reconnectMaximumDelayMilliseconds);
    const frame = parseInboundFrame(text);
    switch (frame.kind) {
      case "unparsable":
        this.failConnection(socket, 4400, "unparsable message");
        return;
      case "unsupported_type":
        this.write(buildConnectorMessage("error", { problem: createProblem("message_type_unsupported", "Unknown message type.", frame.messageId, { type: frame.type }) }, frame.messageId));
        return;
      case "invalid":
        this.options.logger.log("warn", "inbound_message_invalid", { type: frame.type, message_id: frame.messageId });
        this.write(buildConnectorMessage("error", { problem: createProblem("protocol_message_invalid", "The message does not match its schema.", frame.messageId, { type: frame.type }) }, frame.messageId));
        return;
      case "valid":
        this.dispatch(frame.message);
        return;
    }
  }

  private dispatch(message: ServerToConnectorMessage): void {
    switch (message.type) {
      case "auth.challenge": {
        try {
          const signature = signChallenge(this.options.identity, this.options.origin, this.options.connectorId, message.payload);
          this.write(buildConnectorMessage("auth.response", {
            connector_id: this.options.connectorId,
            signature,
            connector_version: this.options.connectorVersion,
            protocol_versions: [protocolMajorVersion],
            features: [toolRunsFeature, toolRunsInTurnFeature, workspacesFeature, pagesFeature, agentSignInFeature, agentSignOutFeature, agentProgramsFeature, toolApprovalsFeature, agentSessionEvictionFeature, toolModelProvisioningFeature, stepInstructionsFeature, runBoxesFeature, runPermissionModesFeature, ...(this.options.underTray === true ? [updatesFeature] : [])],
          }, message.message_id));
        } catch (error) {
          if (!(error instanceof ChallengeOriginMismatchError)) throw error;
          this.stop("challenge_origin_mismatch");
        }
        return;
      }
      case "connection.welcome": {
        const welcome = message.payload;
        if (welcome.protocol_version !== protocolMajorVersion) {
          this.stop("protocol_version_unsupported");
          return;
        }
        this.frameLimit = Math.min(this.options.maximumFrameBytes, welcome.maximum_frame_bytes);
        this.welcomedUserId = welcome.user_id;
        this.welcomedFeatures = new Set(welcome.features);
        this.startHeartbeat(welcome.heartbeat_interval_seconds * 1000);
        const helloId = newMessageId();
        this.transition("greeting");
        this.write(buildConnectorMessage("connector.hello", this.requireDelegate().hello(helloId), null, helloId));
        return;
      }
      case "connector.hello.ack":
        if (this.state !== "greeting") return;
        this.failedAttempts = 0;
        this.transition("ready");
        this.requireDelegate().resendPendingResults();
        this.resendTimer = setInterval(() => { this.requireDelegate().resendPendingResults(); }, this.options.resultResendMilliseconds);
        return;
      case "connection.rejected":
        this.options.logger.log("error", "connection_rejected", { code: message.payload.problem.code });
        this.stop(message.payload.problem.code === "protocol_version_unsupported" ? "protocol_version_unsupported" : "authentication_refused");
        return;
      case "connection.closing":
        if (message.payload.reason === "replaced") this.stop("replaced");
        else this.scheduleReconnectAfterClose(message.payload.reconnect_after_seconds);
        return;
      case "connector.revoked":
        this.stop("revoked");
        return;
      case "heartbeat.ack":
      case "capabilities.changed.ack":
        return;
      case "error":
        this.options.logger.log("warn", "server_reported_problem", { code: message.payload.problem.code, in_reply_to: message.in_reply_to });
        return;
      case "capabilities.refresh":
      case "turn.start":
      case "turn.cancel":
      case "turn.finished.ack":
      case "agent_session.close":
      case "workspace.changed":
      case "workspace.source_moved":
      case "page.open":
      case "draft.read":
      case "agent_sign_in.start":
      case "tool_approval.answer":
      case "update.install":
        if (this.state === "greeting" || this.state === "ready") this.requireDelegate().handle(message);
        return;
      case "agent_program.use_tested":
        // Only where the server agreed to it (ADR-0046 D-5): a server that did not list it switches nothing.
        if ((this.state === "greeting" || this.state === "ready") && this.agrees(agentProgramsFeature)) this.requireDelegate().handle(message);
        return;
      case "agent_sign_out.start":
        // Only where the server agreed to it: a server that did not list it signs nobody out.
        if ((this.state === "greeting" || this.state === "ready") && this.agrees(agentSignOutFeature)) this.requireDelegate().handle(message);
        return;
    }
  }

  private write(message: ConnectorToServerMessage): void {
    try {
      assertValidOutbound(message);
    } catch (error) {
      if (!(error instanceof OutboundMessageInvalidError)) throw error;
      this.options.logger.log("error", "outbound_message_invalid", { type: message.type, detail: error.message });
      return;
    }
    const text = JSON.stringify(message);
    if (Buffer.byteLength(text, "utf8") > this.frameLimit) {
      // A result this large stays undelivered in the journal (Q-55).
      this.options.logger.log("error", "outbound_frame_too_large", { type: message.type, bytes: Buffer.byteLength(text, "utf8") });
      return;
    }
    this.socket?.send(text);
  }

  private startHeartbeat(intervalMilliseconds: number): void {
    this.silenceLimitMilliseconds = intervalMilliseconds * silentIntervalsBeforeReconnect;
    this.armSilenceTimer(this.silenceLimitMilliseconds);
    this.heartbeatTimer = setInterval(() => {
      this.write(buildConnectorMessage("heartbeat", this.requireDelegate().heartbeat()));
    }, intervalMilliseconds);
  }

  private armSilenceTimer(milliseconds: number): void {
    if (this.silenceTimer !== null) clearTimeout(this.silenceTimer);
    const socket = this.socket;
    this.silenceTimer = setTimeout(() => {
      if (socket !== null && socket === this.socket) this.failConnection(socket, 4000, "no message from the server");
    }, milliseconds);
  }

  private failConnection(socket: HubSocket, code: number, reason: string): void {
    if (socket !== this.socket) return;
    this.options.logger.log("warn", "connection_failed", { close_code: code, reason });
    socket.close(code, reason);
    this.connectionClosed(socket, code);
  }

  private connectionClosed(socket: HubSocket, code: number): void {
    if (socket !== this.socket || this.isStopped()) return;
    this.socket = null;
    const stopReason = stopReasonForCloseCode(code);
    if (stopReason !== null) {
      this.stop(stopReason);
      return;
    }
    this.scheduleReconnect(null);
  }

  private scheduleReconnectAfterClose(reconnectAfterSeconds: number | null): void {
    const socket = this.socket;
    this.socket = null;
    socket?.close(1000, "server closing");
    this.scheduleReconnect(reconnectAfterSeconds === null ? null : reconnectAfterSeconds * 1000);
  }

  private scheduleReconnect(requestedDelayMilliseconds: number | null): void {
    if (this.isStopped()) return;
    this.clearTimers();
    this.transition("backing_off");
    const delay =
      requestedDelayMilliseconds ??
      backoffDelayMilliseconds(
        this.failedAttempts,
        this.options.reconnectInitialDelayMilliseconds,
        this.options.reconnectMaximumDelayMilliseconds,
        this.options.random,
      );
    this.failedAttempts += 1;
    this.options.logger.log("info", "reconnect_scheduled", { delay_milliseconds: delay, attempt: this.failedAttempts });
    this.reconnectTimer = setTimeout(() => { void this.connect(); }, delay);
  }

  private clearTimers(): void {
    for (const timer of [this.heartbeatTimer, this.resendTimer]) if (timer !== null) clearInterval(timer);
    for (const timer of [this.silenceTimer, this.reconnectTimer]) if (timer !== null) clearTimeout(timer);
    this.heartbeatTimer = this.resendTimer = this.silenceTimer = this.reconnectTimer = null;
  }

  private transition(next: HubConnectionState): void {
    if (this.state === next) return;
    this.state = hubConnectionStateMachine.assertTransition(this.state, next);
    for (const listener of this.stateListeners) listener(next);
  }

  private isStopped(): boolean {
    return this.stopReason !== null;
  }

  private requireDelegate(): HubSessionDelegate {
    if (this.delegate === null) throw new Error("The hub was not started.");
    return this.delegate;
  }
}
