import { apiUrl } from "../config/api";

export type FetchJSON = <T = unknown>(
  input: RequestInfo | URL,
  init?: RequestInit
) => Promise<T>;

export interface ApiClient {
  get<T>(path: string, init?: RequestInit): Promise<T>;
  post<T>(path: string, body?: unknown, init?: RequestInit): Promise<T>;
}

const apiClientCache = new WeakMap<FetchJSON, ApiClient>();

export function createApiClient(fetchJSON: FetchJSON): ApiClient {
  const cachedClient = apiClientCache.get(fetchJSON);
  if (cachedClient) {
    return cachedClient;
  }

  const client: ApiClient = {
    get<T>(path: string, init?: RequestInit) {
      return fetchJSON<T>(apiUrl(path), init);
    },
    post<T>(path: string, body?: unknown, init: RequestInit = {}) {
      const headers = new Headers(init.headers || {});
      if (body !== undefined && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }
      return fetchJSON<T>(apiUrl(path), {
        ...init,
        method: "POST",
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    },
  };

  apiClientCache.set(fetchJSON, client);
  return client;
}
