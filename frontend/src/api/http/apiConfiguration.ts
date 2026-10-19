/**
 * Where the DMW server's HTTP API is. Set `VITE_DMW_API_BASE_URL` at build time (see
 * `.env.example`). The default `/api` is the path the Vite dev server forwards to the server.
 */
const DEFAULT_API_BASE_URL = "/api";

export const API_BASE_URL: string = withoutTrailingSlash(
  import.meta.env.VITE_DMW_API_BASE_URL ?? DEFAULT_API_BASE_URL,
);

/** The URL of an API path such as `/health/ready`. */
export function apiUrl(path: `/${string}`): string {
  return `${API_BASE_URL}${path}`;
}

function withoutTrailingSlash(baseUrl: string): string {
  const trimmed = baseUrl.trim();
  return trimmed.endsWith("/") ? trimmed.slice(0, -1) : trimmed;
}
