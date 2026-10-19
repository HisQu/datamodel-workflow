import { newMessageId, protocolTimestamp } from "./identifiers.js";
import {
  protocolEnvelopeVersion,
  type ConnectorMessageOfType,
  type ConnectorMessageType,
  type ConnectorPayloadOfType,
} from "./messages.js";

/** Wraps a payload in the envelope every message carries (connector-protocol.md). */
export function buildConnectorMessage<T extends ConnectorMessageType>(
  type: T,
  payload: ConnectorPayloadOfType<T>,
  inReplyTo: string | null = null,
  messageId: string = newMessageId(),
): ConnectorMessageOfType<T> {
  return {
    protocol: protocolEnvelopeVersion,
    message_id: messageId,
    sent_at: protocolTimestamp(),
    in_reply_to: inReplyTo,
    type,
    payload,
  } as ConnectorMessageOfType<T>;
}
