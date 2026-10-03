import createClient from "openapi-fetch";
import type { paths } from "./schema.generated";
import { authAwareFetch } from "./transport";

export const api = createClient<paths>({
  baseUrl: import.meta.env.VITE_API_BASE ?? "",
  credentials: "include",
  fetch: authAwareFetch,
});

export { ApiError, apiError, requireData } from "./errors";
