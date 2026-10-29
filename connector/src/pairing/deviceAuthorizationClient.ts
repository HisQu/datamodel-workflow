import { apiUrl, type ServerOrigin } from "../config/serverOrigin.js";

/*
 * Pairing over HTTP (connector-protocol.md "Pairing (HTTP)", RFC 8628). These routes are
 * not in schema/openapi.json yet; the shapes below follow the spec and are checked at
 * runtime. Q-52 asks for them in the OpenAPI document, so they can be generated too.
 */

export interface DeviceAuthorizationRequest {
  readonly public_key: string;
  readonly label: string;
  readonly platform: { readonly os: string; readonly arch: string };
  readonly connector_version: string;
}

/** The account a pairing link's ticket pairs with, which the person sees before connecting (F122): its email, which no other account can have. */
export interface PairingTicketHolder {
  readonly email: string;
}

export interface DeviceAuthorization {
  readonly device_code: string;
  readonly user_code: string;
  readonly verification_uri: string;
  readonly verification_uri_complete: string;
  readonly expires_in: number;
  readonly interval: number;
}

export type DeviceAuthorizationStatus = "pending" | "slow_down" | "approved" | "denied" | "expired";

export interface DeviceAuthorizationPoll {
  readonly status: DeviceAuthorizationStatus;
  readonly connector_id: string | null;
}

export class PairingRequestError extends Error {}

export class DeviceAuthorizationClient {
  constructor(
    private readonly origin: ServerOrigin,
    private readonly requestTimeoutMilliseconds: number,
    private readonly fetchFunction: typeof fetch = fetch,
  ) {}

  async start(request: DeviceAuthorizationRequest): Promise<DeviceAuthorization> {
    return authorizationOf(await this.post(startPath, request));
  }

  /**
   * Starts it approved, with the "Connect this PC" link's ticket, once the person confirmed
   * its server and account here (F122); `ticket_refused` when the ticket no longer counts,
   * and nothing started.
   */
  async startWithTicket(request: DeviceAuthorizationRequest, ticket: string): Promise<DeviceAuthorization | "ticket_refused"> {
    const answer = await this.post(startPath, { ...request, pairing_ticket: ticket });
    if (answer.status === 404 && resourceKindOf(answer.body) === "pairing_ticket") return "ticket_refused";
    return authorizationOf(answer);
  }

  async poll(deviceCode: string): Promise<DeviceAuthorizationPoll> {
    const routePath = "/connectors/device-authorizations/poll";
    const body = okBody(await this.post(routePath, { device_code: deviceCode }), routePath);
    if (!isDeviceAuthorizationPoll(body)) throw new PairingRequestError("The server's poll answer has an unexpected shape.");
    return { status: body.status, connector_id: body.connector_id ?? null };
  }

  /** The account a ticket pairs with; `null` when the server knows no valid ticket like it. */
  async lookUpTicket(ticket: string): Promise<PairingTicketHolder | null> {
    const routePath = "/connectors/pairing-tickets/look-up";
    const answer = await this.post(routePath, { ticket });
    if (answer.status === 404) return null;
    const body = okBody(answer, routePath);
    if (!isPairingTicketHolder(body)) throw new PairingRequestError("The server's pairing ticket answer has an unexpected shape.");
    return { email: body.email };
  }

  private async post(routePath: string, body: unknown): Promise<{ readonly status: number; readonly body: unknown }> {
    let response: Response;
    try {
      response = await this.fetchFunction(apiUrl(this.origin, routePath), {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(body),
        // Redirects are not followed during pairing (CN-2).
        redirect: "error",
        signal: AbortSignal.timeout(this.requestTimeoutMilliseconds),
      });
    } catch (error) {
      throw new PairingRequestError(`Could not reach ${this.origin}: ${(error as Error).message}`);
    }
    return { status: response.status, body: await response.json().catch(() => null) };
  }
}

const startPath = "/connectors/device-authorizations";

function authorizationOf(answer: { readonly status: number; readonly body: unknown }): DeviceAuthorization {
  const body = okBody(answer, startPath);
  if (!isDeviceAuthorization(body)) throw new PairingRequestError("The server's device authorization has an unexpected shape.");
  return body;
}

/** A successful answer's body; any other answer is an error that says what the server said. */
function okBody(answer: { readonly status: number; readonly body: unknown }, routePath: string): unknown {
  if (answer.status >= 200 && answer.status < 300) return answer.body;
  const detail = answer.body !== null && typeof answer.body === "object" ? (answer.body as Record<string, unknown>)["detail"] : undefined;
  throw new PairingRequestError(`The server answered ${String(answer.status)} to ${routePath}${typeof detail === "string" ? `: ${detail}` : "."}`);
}

/** The kind of record a problem says was not found. */
function resourceKindOf(body: unknown): unknown {
  const details = body !== null && typeof body === "object" ? (body as Record<string, unknown>)["details"] : undefined;
  return details !== null && typeof details === "object" ? (details as Record<string, unknown>)["resource_kind"] : undefined;
}

function isPairingTicketHolder(value: unknown): value is PairingTicketHolder {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return typeof record["email"] === "string";
}

function isDeviceAuthorization(value: unknown): value is DeviceAuthorization {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return (
    ["device_code", "user_code", "verification_uri", "verification_uri_complete"].every(
      (key) => typeof record[key] === "string",
    ) &&
    typeof record["expires_in"] === "number" &&
    typeof record["interval"] === "number"
  );
}

const pollStatuses: ReadonlySet<string> = new Set<DeviceAuthorizationStatus>([
  "pending",
  "slow_down",
  "approved",
  "denied",
  "expired",
]);

function isDeviceAuthorizationPoll(
  value: unknown,
): value is { status: DeviceAuthorizationStatus; connector_id?: string | null } {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  const connectorId = record["connector_id"];
  return (
    typeof record["status"] === "string" &&
    pollStatuses.has(record["status"]) &&
    (connectorId === null || connectorId === undefined || typeof connectorId === "string")
  );
}
