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

/** The connector's WebSocket URL for an origin (connector-protocol.md "Transport and framing"). */
export function liveConnectionUrl(origin: ServerOrigin): string {
  const url = new URL(origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = "/connectors/live";
  return url.toString();
}
