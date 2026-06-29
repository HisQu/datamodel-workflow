const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "0.0.0.0"]);
const configuredApiBase = process.env.REACT_APP_API_BASE;

export const API_BASE = configuredApiBase || (LOCAL_HOSTS.has(window.location.hostname)
  ? "http://localhost:8000"
  : "");

export function apiUrl(path: string): string {
  if (!path) {
    return API_BASE;
  }
  return path.startsWith("/") ? `${API_BASE}${path}` : `${API_BASE}/${path}`;
}

