import { useMemo } from "react";
import createClient from "openapi-fetch";
import type { paths } from "../threads/api.generated";
import { useAuth } from "../auth/AuthContext";
import { API_BASE } from "../config/api";
import { ApiError } from "../utils/apiError";

/** Typed HTTP commands share Patrick's authenticated transport and refresh policy. */
export default function useBackendClient() {
  const { fetchResponse } = useAuth();
  return useMemo(() => createClient<paths>({
    baseUrl: API_BASE,
    credentials: "include",
    fetch: fetchResponse,
  }), [fetchResponse]);
}

export function requireData<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (!result.response.ok) {
    const error = result.error;
    const detail = error && typeof error === "object" && "detail" in error ? error.detail : error;
    const message = typeof detail === "string" ? detail : detail && typeof detail === "object" && "message" in detail
      && typeof detail.message === "string" ? detail.message : result.response.statusText;
    throw new ApiError(`HTTP ${result.response.status}: ${message}`, result.response.status,
      JSON.stringify(error ?? {}), "application/json");
  }
  if (result.data === undefined) throw new Error("The server returned no result.");
  return result.data;
}
