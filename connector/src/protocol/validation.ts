import { createJsonSchemaValidator, type SchemaViolation } from "../jsonSchema/jsonSchemaValidator.js";
import { connectorToServerSchema } from "./generated/connectorToServerSchema.js";
import { serverToConnectorSchema } from "./generated/serverToConnectorSchema.js";
import type { CapabilityFact, ConnectorToServerMessage, OfferedModel, ServerToConnectorMessage } from "./messages.js";

/** What became of one inbound text frame. */
export type InboundFrame =
  /** Not a JSON object, or no usable envelope: fatal, close 4400. */
  | { readonly kind: "unparsable" }
  /** A message type this connector does not know: answer `message_type_unsupported`. */
  | { readonly kind: "unsupported_type"; readonly messageId: string; readonly type: string }
  /** A known type whose content does not match the schema: answer `protocol_message_invalid`. */
  | { readonly kind: "invalid"; readonly messageId: string; readonly type: string; readonly violations: readonly SchemaViolation[] }
  | { readonly kind: "valid"; readonly message: ServerToConnectorMessage };

const inboundValidator = createJsonSchemaValidator<ServerToConnectorMessage>(serverToConnectorSchema, {
  applyDefaults: false,
});
const outboundValidator = createJsonSchemaValidator<ConnectorToServerMessage>(connectorToServerSchema, {
  applyDefaults: false,
});

const knownInboundTypes: ReadonlySet<string> = new Set(messageTypesOf(serverToConnectorSchema));

interface ReportDefinitions {
  readonly $defs: { readonly CapabilityReport: { readonly properties: { readonly facts: { readonly maxItems: number } } } } & Record<string, unknown>;
}
const outboundDefinitions = (connectorToServerSchema as ReportDefinitions).$defs;
const capabilityFactValidator = createJsonSchemaValidator<CapabilityFact>({ $ref: "#/$defs/CapabilityFact", $defs: outboundDefinitions }, { applyDefaults: false });
const offeredModelValidator = createJsonSchemaValidator<OfferedModel>({ $ref: "#/$defs/OfferedModel", $defs: outboundDefinitions }, { applyDefaults: false });

/** Catalogue identities must meet the same constraints as session model listings. */
export function isValidOfferedModel(model: OfferedModel): boolean {
  return offeredModelValidator.check(model).valid;
}

/** How many facts one capability report may carry, as the protocol schema says. */
export const reportFactLimit: number = outboundDefinitions.CapabilityReport.properties.facts.maxItems;

/** Whether one fact meets the protocol's constraints (lengths of IDs and evidence, key pattern). */
export function isValidCapabilityFact(fact: CapabilityFact): boolean {
  return capabilityFactValidator.check(fact).valid;
}

export function parseInboundFrame(text: string): InboundFrame {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { kind: "unparsable" };
  }
  if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) return { kind: "unparsable" };
  const envelope = parsed as Record<string, unknown>;
  const messageId = envelope["message_id"];
  const type = envelope["type"];
  if (typeof messageId !== "string" || typeof type !== "string") return { kind: "unparsable" };
  if (!knownInboundTypes.has(type)) return { kind: "unsupported_type", messageId, type };
  const checked = inboundValidator.check(parsed);
  if (!checked.valid) return { kind: "invalid", messageId, type, violations: checked.violations };
  return { kind: "valid", message: checked.value };
}

export class OutboundMessageInvalidError extends Error {
  constructor(
    readonly type: string,
    readonly violations: readonly SchemaViolation[],
  ) {
    super(`Outgoing ${type} does not match the protocol schema: ${violations.map((v) => `${v.path} ${v.message}`).join("; ")}`);
  }
}

/** Every outgoing message is checked too, so a connector bug never reaches the server. */
export function assertValidOutbound(message: ConnectorToServerMessage): void {
  const checked = outboundValidator.check(message);
  if (!checked.valid) throw new OutboundMessageInvalidError(message.type, checked.violations);
}

export function checkOutbound(value: unknown): readonly SchemaViolation[] {
  const checked = outboundValidator.check(value);
  return checked.valid ? [] : checked.violations;
}

export function checkInbound(value: unknown): readonly SchemaViolation[] {
  const checked = inboundValidator.check(value);
  return checked.valid ? [] : checked.violations;
}

/** The `type` constants of the message union a schema exported by the server describes. */
export function messageTypesOf(schema: object): string[] {
  const union = schema as {
    oneOf?: readonly { $ref?: string }[];
    $defs?: Record<string, { properties?: { type?: { const?: unknown } } }>;
  };
  const definitionPrefix = "#/$defs/";
  return (union.oneOf ?? [])
    .map((member) => member.$ref ?? "")
    .filter((reference) => reference.startsWith(definitionPrefix))
    .map((reference) => union.$defs?.[reference.slice(definitionPrefix.length)]?.properties?.type?.const)
    .filter((type): type is string => typeof type === "string");
}
