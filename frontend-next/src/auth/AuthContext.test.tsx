import { act, cleanup, render, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api, ApiError, requireData } from "../api/client";
import type { components } from "../api/schema.generated";
import { AuthProvider, useAuth } from "./index";
import type { AuthState } from "./context";
import { AuthenticationChanged } from "./session";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));

let auth: AuthState;
let queryClient: QueryClient;
const requests: Request[] = [];

const accountA: components["schemas"]["UserOut"] = {
  id: "person-a", username: "Ada", email: "ada@example.test", email_verified: true,
  permission_level: 1, portrait_data_url: null,
};
const accountB: components["schemas"]["UserOut"] = {
  ...accountA, id: "person-b", username: "Bob", email: "bob@example.test",
};

function Probe() {
  auth = useAuth();
  return <span>{auth.account?.id ?? "signed-out"}</span>;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((complete) => { resolve = complete; });
  return { promise, resolve };
}

function response(data: unknown, status = 200): Response {
  return Response.json(data, { status });
}

function mockServer(handler: (request: Request) => Response | Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const request = new Request(input, init);
    requests.push(request);
    return handler(request);
  });
}

function path(request: Request): string {
  return new URL(request.url).pathname;
}

async function mount() {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={queryClient}><AuthProvider><Probe /></AuthProvider></QueryClientProvider>);
  await waitFor(() => expect(auth.initialized).toBe(true));
}

async function loginA() {
  await act(async () => auth.login("ada", "password123"));
  expect(auth.account).toEqual(accountA);
}

beforeEach(() => {
  requests.length = 0;
  document.cookie = "csrf_refresh=; Max-Age=0; Path=/";
  localStorage.clear();
  sessionStorage.clear();
});

afterEach(() => {
  cleanup();
  queryClient?.clear();
  vi.restoreAllMocks();
});

test("initializes anonymously without a cookie or token persistence", async () => {
  const fetch = mockServer(() => { throw new Error("No anonymous startup request expected"); });
  await mount();
  expect(auth.account).toBeNull();
  expect(fetch).not.toHaveBeenCalled();
  expect(localStorage.length).toBe(0);
  expect(sessionStorage.length).toBe(0);
});

test("login uses generated credentials and keeps the bearer token in memory", async () => {
  mockServer(async (request) => {
    if (path(request) === "/auth/login") {
      expect(await request.json()).toEqual({ login: "ada", password: "password123" });
      return response({ access_token: "token-a", token_type: "bearer" });
    }
    expect(path(request)).toBe("/auth/me");
    expect(request.headers.get("Authorization")).toBe("Bearer token-a");
    return response(accountA);
  });
  await mount();
  await loginA();
  expect(requests.every((request) => request.credentials === "include")).toBe(true);
  expect(localStorage.length).toBe(0);
  expect(sessionStorage.length).toBe(0);
});

test("register sends the generated registration body without changing identity", async () => {
  mockServer(async (request) => {
    expect(path(request)).toBe("/auth/register");
    expect(await request.json()).toEqual({ username: "Ada", email: "ada@example.test", password: "password123" });
    return response(accountA);
  });
  await mount();
  await act(async () => auth.register("Ada", "ada@example.test", "password123"));
  expect(auth.account).toBeNull();
});

test("logout immediately removes account data even when the server rejects it", async () => {
  const logout = deferred<Response>();
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    return logout.promise;
  });
  await mount();
  await loginA();
  queryClient.setQueryData(["private-draft"], "Private source interpretation");
  let pending!: Promise<unknown>;
  act(() => { pending = auth.logout().catch((error: unknown) => error); });
  expect(auth.account).toBeNull();
  expect(queryClient.getQueryCache().getAll()).toHaveLength(0);
  await act(async () => {
    logout.resolve(response({ detail: "Logout unavailable" }, 500));
    expect(await pending).toBeInstanceOf(ApiError);
  });
});

test("an expired access token without CSRF cannot refresh or retain private queries", async () => {
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    return response({ detail: "Expired" }, 401);
  });
  await mount();
  await loginA();
  queryClient.setQueryData(["private"], "old account data");
  await act(async () => {
    await expect(api.GET("/api/threads")).rejects.toMatchObject({ code: "auth.refresh_csrf_missing" });
  });
  expect(auth.account).toBeNull();
  expect(queryClient.getQueryCache().getAll()).toHaveLength(0);
  expect(requests.filter((request) => path(request) === "/auth/refresh")).toHaveLength(0);
});

test("concurrent unauthorized requests share one CSRF refresh and retry with its token", async () => {
  const refresh = deferred<Response>();
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    if (path(request) === "/auth/refresh") {
      expect(request.headers.get("x-csrf-token")).toBe("csrf value");
      expect(request.credentials).toBe("include");
      return refresh.promise;
    }
    return request.headers.get("Authorization") === "Bearer token-b"
      ? response([]) : response({ detail: "Expired" }, 401);
  });
  await mount();
  await loginA();
  document.cookie = "csrf_refresh=csrf%20value; Path=/";
  const pending = Promise.all([api.GET("/api/threads"), api.GET("/api/threads")]);
  await waitFor(() => expect(requests.filter((request) => path(request) === "/auth/refresh")).toHaveLength(1));
  await act(async () => {
    refresh.resolve(response({ access_token: "token-b" }));
    expect((await pending).map(requireData)).toEqual([[], []]);
  });
  expect(auth.account).toEqual(accountA);
  expect(requests.filter((request) => path(request) === "/auth/refresh")).toHaveLength(1);
  expect(requests.filter((request) => path(request) === "/api/threads" && request.headers.get("Authorization") === "Bearer token-b")).toHaveLength(2);
});

test("a refresh completing after logout cannot restore identity or replay the request", async () => {
  const refresh = deferred<Response>();
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    if (path(request) === "/auth/refresh") return refresh.promise;
    if (path(request) === "/auth/logout") return response({ success: true });
    return response({}, 401);
  });
  await mount();
  await loginA();
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  const pending = api.GET("/api/threads").catch((error: unknown) => error);
  await waitFor(() => expect(requests.some((request) => path(request) === "/auth/refresh")).toBe(true));
  await act(async () => auth.logout());
  await act(async () => {
    refresh.resolve(response({ access_token: "late-token" }));
    expect(await pending).toBeInstanceOf(AuthenticationChanged);
  });
  expect(auth.account).toBeNull();
  expect(requests.filter((request) => path(request) === "/api/threads")).toHaveLength(1);
});

test("switching accounts discards the old identity and query cache while late responses stay private", async () => {
  const oldIdentity = deferred<Response>();
  const oldResult = deferred<Response>();
  mockServer(async (request) => {
    if (path(request) === "/auth/login") {
      const body: components["schemas"]["LoginIn"] = await request.json();
      return response({ access_token: body.login === "ada" ? "token-a" : "token-b" });
    }
    if (path(request) === "/auth/me") {
      return request.headers.get("Authorization") === "Bearer token-a" ? oldIdentity.promise : response(accountB);
    }
    return oldResult.promise;
  });
  await mount();
  let firstLogin!: Promise<void>;
  act(() => { firstLogin = auth.login("ada", "password123"); });
  await waitFor(() => expect(requests.some((request) => path(request) === "/auth/me")).toBe(true));
  queryClient.setQueryData(["old-private"], "Old account draft");
  const pending = api.GET("/api/threads").catch((error: unknown) => error);
  await act(async () => auth.login("bob", "password123"));
  expect(auth.account).toEqual(accountB);
  expect(queryClient.getQueryData(["old-private"])).toBeUndefined();
  queryClient.setQueryData(["new-private"], "New account draft");
  await act(async () => {
    oldIdentity.resolve(response(accountA));
    oldResult.resolve(response([]));
    await firstLogin;
    expect(await pending).toBeInstanceOf(AuthenticationChanged);
  });
  expect(auth.account).toEqual(accountB);
  expect(queryClient.getQueryData(["new-private"])).toBe("New account draft");
});

test.each([200, 401])("identity response %s survives a concurrent same-session refresh", async (status) => {
  const oldIdentity = deferred<Response>();
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/refresh") return response({ access_token: "token-b" });
    if (path(request) === "/auth/me") {
      return request.headers.get("Authorization") === "Bearer token-a" ? oldIdentity.promise : response(accountA);
    }
    return request.headers.get("Authorization") === "Bearer token-b" ? response([]) : response({}, 401);
  });
  await mount();
  let pending!: Promise<void>;
  act(() => { pending = auth.login("ada", "password123"); });
  await waitFor(() => expect(requests.some((request) => path(request) === "/auth/me")).toBe(true));
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  await act(async () => { requireData(await api.GET("/api/threads")); });
  await act(async () => { oldIdentity.resolve(response(status === 200 ? accountA : {}, status)); await pending; });
  expect(auth.account).toEqual(accountA);
  expect(requests.filter((request) => path(request) === "/auth/refresh")).toHaveLength(1);
  expect(requests.filter((request) => path(request) === "/auth/me")).toHaveLength(status === 200 ? 1 : 2);
});

test("resource permission denial preserves authentication and never triggers refresh", async () => {
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    return response({ detail: { code: "project.permission_denied", message: "Review permission is required" } }, 403);
  });
  await mount();
  await loginA();
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  await expect(api.GET("/api/threads").then(requireData)).rejects.toMatchObject({ status: 403, code: "project.permission_denied" });
  expect(auth.account).toEqual(accountA);
  expect(requests.some((request) => path(request) === "/auth/refresh")).toBe(false);
});

test.each([401, 403])("startup refresh rejection %s completes safely without identity reads or redirects", async (status) => {
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  mockServer((request) => {
    expect(path(request)).toBe("/auth/refresh");
    expect(request.headers.get("x-csrf-token")).toBe("csrf-value");
    expect(request.redirect).toBe("error");
    return response({ detail: "Refresh cookie expired or CSRF rejected" }, status);
  });
  await mount();
  expect(auth.account).toBeNull();
  expect(requests).toHaveLength(1);
});

test("a second unauthorized response clears authentication without another refresh", async () => {
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    if (path(request) === "/auth/refresh") return response({ access_token: "token-b" });
    return response({ detail: "Unauthorized" }, 401);
  });
  await mount();
  await loginA();
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  await act(async () => { await expect(api.GET("/api/threads").then(requireData)).rejects.toMatchObject({ status: 401 }); });
  expect(auth.account).toBeNull();
  expect(requests.filter((request) => path(request) === "/auth/refresh")).toHaveLength(1);
  expect(requests.filter((request) => path(request) === "/api/threads")).toHaveLength(2);
});

test.each([401, 403])("a rejected refresh cookie (%s) clears identity and private queries", async (status) => {
  mockServer((request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    if (path(request) === "/auth/refresh") return response({ detail: "Refresh denied" }, status);
    return response({}, 401);
  });
  await mount();
  await loginA();
  queryClient.setQueryData(["private"], "Source evidence");
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  await act(async () => { await expect(api.GET("/api/threads")).rejects.toMatchObject({ status }); });
  expect(auth.account).toBeNull();
  expect(queryClient.getQueryCache().getAll()).toHaveLength(0);
  expect(requests.filter((request) => path(request) === "/api/threads")).toHaveLength(1);
});

test("refresh replay preserves a generated mutation body and its expected revision", async () => {
  const mutations: components["schemas"]["CancelRun"][] = [];
  mockServer(async (request) => {
    if (path(request) === "/auth/login") return response({ access_token: "token-a" });
    if (path(request) === "/auth/me") return response(accountA);
    if (path(request) === "/auth/refresh") return response({ access_token: "token-b" });
    expect(path(request)).toBe("/api/runs/thread-id/cancel");
    const body: components["schemas"]["CancelRun"] = await request.json();
    mutations.push(body);
    return request.headers.get("Authorization") === "Bearer token-b" ? response({}) : response({}, 401);
  });
  await mount();
  await loginA();
  document.cookie = "csrf_refresh=csrf-value; Path=/";
  const body: components["schemas"]["CancelRun"] = { expected_revision: 7, reason: "Wrong source selected" };
  await act(async () => {
    await api.POST("/api/runs/{thread_id}/cancel", { params: { path: { thread_id: "thread-id" } }, body });
  });
  expect(mutations).toEqual([body, body]);
});

test("a denied identity read is surfaced after credentials succeed", async () => {
  mockServer((request) => path(request) === "/auth/login"
    ? response({ access_token: "token-a" }) : response({ detail: "Identity unavailable" }, 401));
  await mount();
  await act(async () => {
    await expect(auth.login("ada", "password123")).rejects.toMatchObject({ code: "auth.refresh_csrf_missing" });
  });
  expect(auth.account).toBeNull();
});
