/**
 * A server origin as the connector pairs with it and signs it (connector-protocol.md
 * "Authentication"): scheme, host and port, lowercase, no trailing slash. Only https;
 * http only for a loopback server (connector.md CN-2).
 */
export type ServerOrigin = string & { readonly __brand: "ServerOrigin" };

const loopbackHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);

export class ServerOriginError extends Error {}

export function parseServerOrigin(input: string): ServerOrigin {
  let url: URL;
  try {
    url = new URL(input);
  } catch {
    throw new ServerOriginError(`Not a URL: ${input}`);
  }
  const host = url.hostname.toLowerCase();
  if (url.protocol === "http:" && !loopbackHosts.has(host)) {
    throw new ServerOriginError("Only https servers are accepted; http only for a loopback server.");
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new ServerOriginError("Only https servers are accepted.");
  }
  if (url.username !== "" || url.password !== "") throw new ServerOriginError("A server URL may not carry credentials.");
  return url.origin.toLowerCase() as ServerOrigin;
}

/**
 * Whether a URL the server sent (MCP endpoint, upload) points at the paired server: exactly
 * its origin, no credentials in the URL (security review M-5). Anything else would carry a
 * turn's token, or its outputs, to another host or over plain http.
 */
export function isOnServerOrigin(url: string, origin: ServerOrigin): boolean {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return false;
  }
  return parsed.origin.toLowerCase() === origin && parsed.username === "" && parsed.password === "";
}

/**
 * The fixed path under the origin where the server's API lives (Q-35): the web app and the
 * API share one origin. The signed challenge names only the origin, never this path.
 */
export const API_PATH_PREFIX = "/api";

/** The URL of an API route path, written without the prefix, such as `/connectors/live`. */
export function apiUrl(origin: ServerOrigin, routePath: string): URL {
  return new URL(`${API_PATH_PREFIX}${routePath}`, origin);
}

/** The connector's WebSocket URL for an origin (connector-protocol.md "Transport and framing"). */
export function liveConnectionUrl(origin: ServerOrigin): string {
  const url = apiUrl(origin, "/connectors/live");
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return url.toString();
}
