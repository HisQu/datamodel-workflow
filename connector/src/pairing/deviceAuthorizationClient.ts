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
    const body = await this.post("/connectors/device-authorizations", request);
    if (!isDeviceAuthorization(body)) {
      throw new PairingRequestError("The server's device authorization has an unexpected shape.");
    }
    return body;
  }

  async poll(deviceCode: string): Promise<DeviceAuthorizationPoll> {
    const body = await this.post("/connectors/device-authorizations/poll", { device_code: deviceCode });
    if (!isDeviceAuthorizationPoll(body)) throw new PairingRequestError("The server's poll answer has an unexpected shape.");
    return { status: body.status, connector_id: body.connector_id ?? null };
  }

  private async post(routePath: string, body: unknown): Promise<unknown> {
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
    if (!response.ok) throw new PairingRequestError(`The server answered ${response.status} to ${routePath}.`);
    return await response.json();
  }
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
