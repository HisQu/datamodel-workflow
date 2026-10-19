import { StateMachine } from "../stateMachine/stateMachine.js";

/**
 * The hub connection (connector-protocol.md "Connection lifecycle", "Reconnect and
 * resumption"). There is no transport-level resumption: every reconnect authenticates
 * again and rebuilds state from the hello.
 *
 * - idle: not started.
 * - connecting: opening the WebSocket.
 * - authenticating: open; waiting for `auth.challenge`, then `connection.welcome`.
 * - greeting: `connector.hello` sent; waiting for its ack.
 * - ready: acknowledged; pending results are sent again; turns flow.
 * - backing_off: lost; waiting before the next attempt.
 * - stopped: revoked, replaced, refused or shut down; never reconnects.
 */
export type HubConnectionState = "idle" | "connecting" | "authenticating" | "greeting" | "ready" | "backing_off" | "stopped";

export const hubConnectionStateMachine = new StateMachine<HubConnectionState>("hub connection", {
  idle: ["connecting", "stopped"],
  connecting: ["authenticating", "backing_off", "stopped"],
  authenticating: ["greeting", "backing_off", "stopped"],
  greeting: ["ready", "backing_off", "stopped"],
  ready: ["backing_off", "stopped"],
  backing_off: ["connecting", "stopped"],
  stopped: [],
});

/** Why the hub stopped for good; each needs the user, not a retry. */
export type HubStopReason =
  | "shutdown"
  | "revoked"
  | "replaced"
  | "authentication_refused"
  | "protocol_version_unsupported"
  | "challenge_origin_mismatch";

/** Close codes that end the connector instead of a reconnect (connector-protocol.md "Errors"). */
export function stopReasonForCloseCode(code: number): HubStopReason | null {
  switch (code) {
    case 4403:
      return "revoked";
    case 4409:
      return "replaced";
    case 4426:
      return "protocol_version_unsupported";
    default:
      return null;
  }
}
