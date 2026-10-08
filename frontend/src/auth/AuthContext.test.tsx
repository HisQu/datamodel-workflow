import React from "react";
import { act, render, waitFor } from "@testing-library/react";
import { AuthProvider, useAuth } from "./AuthContext";
import { clearThreadWorkspaceMemory, getThreadWorkspace, updateThreadWorkspace } from "../threads/workspaceMemory";

type Auth = ReturnType<typeof useAuth>;
let auth: Auth;

function Probe() {
  auth = useAuth();
  return <span>{auth.userId ?? "signed-out"}</span>;
}

function response(body: object, status = 200): Response {
  return { ok: status < 400, status, headers: new Headers({ "content-type": "application/json" }),
    text: async () => JSON.stringify(body) } as Response;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(complete => { resolve = complete; });
  return { promise, resolve };
}

beforeEach(() => {
  clearThreadWorkspaceMemory();
  document.cookie = "csrf_refresh=; Max-Age=0";
});
afterEach(() => jest.restoreAllMocks());

async function loginForTransport() {
  render(<AuthProvider><Probe /></AuthProvider>);
  await act(async () => auth.login("a", "password"));
  document.cookie = "csrf_refresh=csrf-value";
}

function transportResponse(input: RequestInfo | URL): Response | undefined {
  const url = String(input);
  if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
  if (url.endsWith("/auth/me")) return response({ id: "person-a", permission_level: 1 });
  if (url.endsWith("/auth/refresh")) return response({ access_token: "token-b" });
  return undefined;
}

test("a late unauthorized response reuses the refreshed token without another refresh", async () => {
  const late = deferred<Response>();
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const account = transportResponse(input);
    if (account) return account;
    if (new Headers(init?.headers).get("Authorization") === "Bearer token-b") return response({ ok: true });
    return String(input).endsWith("/api/late") ? late.promise : response({}, 401);
  });
  await loginForTransport();
  let pending!: Promise<unknown>;
  act(() => { pending = auth.fetchJSON("/api/late"); });
  await act(async () => { await auth.fetchJSON("/api/first"); });
  await act(async () => { late.resolve(response({}, 401)); await pending; });
  expect(auth.userId).toBe("person-a");
  expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/refresh"))).toHaveLength(1);
});

test("retrying a consumed POST Request preserves its body and headers", async () => {
  const bodies: string[] = [];
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const account = transportResponse(input);
    if (account) return account;
    const request = input as Request;
    bodies.push(await request.text());
    expect(new Headers(init?.headers).get("x-preview")).toBe("exact");
    return new Headers(init?.headers).get("Authorization") === "Bearer token-b" ? response({ ok: true }) : response({}, 401);
  });
  await loginForTransport();
  await act(async () => { await auth.fetchResponse(new Request("http://test.invalid/api/command", {
    method: "POST", headers: { "x-preview": "exact" }, body: JSON.stringify({ recipe_id: "ner_opa" }),
  })); });
  expect(bodies).toEqual(['{"recipe_id":"ner_opa"}', '{"recipe_id":"ner_opa"}']);
  expect(fetchMock).toHaveBeenCalledTimes(5);
});

test("an aborted retry does not sign out the valid account", async () => {
  jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const account = transportResponse(input);
    if (account) return account;
    if (new Headers(init?.headers).get("Authorization") === "Bearer token-b") throw new DOMException("Aborted", "AbortError");
    return response({}, 401);
  });
  await loginForTransport();
  await act(async () => { await expect(auth.fetchJSON("/api/probe")).rejects.toHaveProperty("name", "AbortError"); });
  expect(auth.userId).toBe("person-a");
  expect(auth.accessToken).toBe("token-b");
});

test("a rejected retry clears the expired session without retrying again", async () => {
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async input => transportResponse(input) ?? response({}, 401));
  await loginForTransport();
  await act(async () => { await expect(auth.fetchJSON("/api/probe")).rejects.toThrow("HTTP 401"); });
  expect(auth.userId).toBeNull();
  expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/api/probe"))).toHaveLength(2);
});

test("logout clears unsent thread text immediately, even if the logout request fails", async () => {
  const logout = deferred<Response>();
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async input => {
    const url = String(input);
    if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
    if (url.endsWith("/auth/me")) return response({ id: "person-a", permission_level: 1 });
    if (url.endsWith("/auth/logout")) return logout.promise;
    throw new Error(url);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  await act(async () => auth.login("a", "password"));
  updateThreadWorkspace("person-a", "main", "thread-a", { draft: "Private draft" });
  let pending!: Promise<void>;
  act(() => { pending = auth.logout(); });
  expect(auth.userId).toBeNull();
  expect(getThreadWorkspace("person-a", "main", "thread-a").draft).toBe("");
  await act(async () => { logout.resolve(response({}, 500)); await pending; });
  expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/auth/logout"), expect.any(Object));
});

test("an expired refresh clears authentication and in-memory drafts", async () => {
  jest.spyOn(global, "fetch").mockImplementation(async input => {
    const url = String(input);
    if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
    if (url.endsWith("/auth/me")) return response({ id: "person-a", permission_level: 1 });
    return response({}, 401);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  await act(async () => auth.login("a", "password"));
  updateThreadWorkspace("person-a", "main", "thread-a", { draft: "Private draft" });
  await act(async () => { await expect(auth.fetchJSON("/api/threads")).rejects.toThrow("No CSRF cookie"); });
  expect(auth.userId).toBeNull();
  expect(getThreadWorkspace("person-a", "main", "thread-a").draft).toBe("");
});

test("a refresh completing after logout cannot restore the old account", async () => {
  const refresh = deferred<Response>();
  document.cookie = "csrf_refresh=csrf-value";
  jest.spyOn(global, "fetch").mockImplementation(async input => {
    const url = String(input);
    if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
    if (url.endsWith("/auth/me")) return response({ id: "person-a", permission_level: 1 });
    if (url.endsWith("/auth/refresh")) return refresh.promise;
    if (url.endsWith("/auth/logout")) return response({});
    return response({}, 401);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  await act(async () => auth.login("a", "password"));
  updateThreadWorkspace("person-a", "main", "thread-a", { draft: "Old text" });
  let pending!: Promise<unknown>;
  act(() => { pending = auth.fetchJSON("/api/threads").catch(error => error); });
  await waitFor(() => expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining("/auth/refresh"), expect.any(Object)));
  await act(async () => auth.logout());
  await act(async () => { refresh.resolve(response({ access_token: "late-token" })); await pending; });
  expect(auth.userId).toBeNull();
  expect(auth.accessToken).toBeNull();
  expect(getThreadWorkspace("person-a", "main", "thread-a").draft).toBe("");
});

test("a late old identity cannot replace a newer account or reveal its unsent draft", async () => {
  const oldMe = deferred<Response>();
  jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.endsWith("/auth/login")) {
      const login = JSON.parse(String(init?.body)).login;
      return response({ access_token: `token-${login}` });
    }
    if (url.endsWith("/auth/me")) {
      const token = new Headers(init?.headers).get("Authorization");
      return token === "Bearer token-a" ? oldMe.promise : response({ id: "person-b", permission_level: 2 });
    }
    throw new Error(url);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  let first!: Promise<void>;
  act(() => { first = auth.login("a", "password"); });
  await waitFor(() => expect(global.fetch).toHaveBeenCalledWith(expect.stringContaining("/auth/me"),
    expect.objectContaining({ headers: { Authorization: "Bearer token-a" } })));
  updateThreadWorkspace("person-a", "main", "thread-a", { draft: "Old account text" });
  await act(async () => auth.login("b", "password"));
  expect(auth.userId).toBe("person-b");
  expect(getThreadWorkspace("person-a", "main", "thread-a").draft).toBe("");
  await act(async () => { oldMe.resolve(response({ id: "person-a", permission_level: 1 })); await first; });
  expect(auth.userId).toBe("person-b");
  expect(auth.permissionLevel).toBe(2);
});

test("a successful identity read survives a same-session token refresh", async () => {
  const me = deferred<Response>();
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
    if (url.endsWith("/auth/me")) return me.promise;
    if (url.endsWith("/auth/refresh")) return response({ access_token: "token-b" });
    if (url.endsWith("/api/probe")) {
      return new Headers(init?.headers).get("Authorization") === "Bearer token-b"
        ? response({ ok: true }) : response({}, 401);
    }
    throw new Error(url);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  document.cookie = "csrf_refresh=csrf-value";
  let loginPending!: Promise<void>;
  act(() => { loginPending = auth.login("a", "password"); });
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/auth/me"),
    expect.objectContaining({ headers: { Authorization: "Bearer token-a" } })));
  await act(async () => { await auth.fetchJSON("/api/probe"); });
  expect(auth.accessToken).toBe("token-b");
  await act(async () => { me.resolve(response({ id: "person-a", permission_level: 1 })); await loginPending; });
  expect(auth.userId).toBe("person-a");
  expect(auth.accountLoadFailed).toBe(false);
  expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/me"))).toHaveLength(1);
});

test("an expired identity read retries once with the refreshed token", async () => {
  const oldMe = deferred<Response>();
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    const token = new Headers(init?.headers).get("Authorization");
    if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
    if (url.endsWith("/auth/me")) return token === "Bearer token-a" ? oldMe.promise
      : response({ id: "person-a", permission_level: 1 });
    if (url.endsWith("/auth/refresh")) return response({ access_token: "token-b" });
    if (url.endsWith("/api/probe")) return token === "Bearer token-b"
      ? response({ ok: true }) : response({}, 401);
    throw new Error(url);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  document.cookie = "csrf_refresh=csrf-value";
  let loginPending!: Promise<void>;
  act(() => { loginPending = auth.login("a", "password"); });
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining("/auth/me"),
    expect.objectContaining({ headers: { Authorization: "Bearer token-a" } })));
  await act(async () => { await auth.fetchJSON("/api/probe"); });
  await act(async () => { oldMe.resolve(response({}, 401)); await loginPending; });
  expect(auth.userId).toBe("person-a");
  expect(auth.accountLoadFailed).toBe(false);
  expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/me"))).toHaveLength(2);
});

test("portrait upload and removal update the shared account without another identity read", async () => {
  const fetchMock = jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.endsWith("/auth/login")) return response({ access_token: "token-a" });
    if (url.endsWith("/auth/me")) return response({ id: "person-a", username: "Ada", permission_level: 1,
      portrait_data_url: null });
    if (url.endsWith("/auth/me/portrait")) return response({ id: "person-a", username: "Ada",
      permission_level: 1, portrait_data_url: init?.method === "PUT" ? "data:image/jpeg;base64,AAA" : null });
    throw new Error(url);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  await act(async () => auth.login("a", "password"));
  await act(async () => auth.savePortrait(new File(["image"], "portrait.png", { type: "image/png" })));
  expect(auth.account?.portrait_data_url).toBe("data:image/jpeg;base64,AAA");
  const upload = fetchMock.mock.calls.find(([input, init]) => String(input).endsWith("/auth/me/portrait") &&
    init?.method === "PUT");
  expect(upload?.[1]?.body).toBeInstanceOf(FormData);
  expect((upload?.[1]?.body as FormData).get("file")).toBeInstanceOf(File);
  await act(async () => auth.removePortrait());
  expect(auth.account?.portrait_data_url).toBeNull();
  expect(fetchMock.mock.calls.filter(([input]) => String(input).endsWith("/auth/me"))).toHaveLength(1);
});

test("a late portrait response cannot replace the next account", async () => {
  const oldPortrait = deferred<Response>();
  jest.spyOn(global, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.endsWith("/auth/login")) {
      const login = JSON.parse(String(init?.body)).login;
      return response({ access_token: `token-${login}` });
    }
    if (url.endsWith("/auth/me")) {
      const token = new Headers(init?.headers).get("Authorization");
      return response({ id: token === "Bearer token-a" ? "person-a" : "person-b",
        username: token === "Bearer token-a" ? "Ada" : "Bob", permission_level: 1 });
    }
    if (url.endsWith("/auth/me/portrait")) return oldPortrait.promise;
    throw new Error(url);
  });
  render(<AuthProvider><Probe /></AuthProvider>);
  await act(async () => auth.login("a", "password"));
  let pending!: Promise<void>;
  act(() => { pending = auth.savePortrait(new File(["image"], "portrait.png", { type: "image/png" })); });
  await act(async () => auth.login("b", "password"));
  await act(async () => { oldPortrait.resolve(response({ id: "person-a", username: "Ada",
    permission_level: 1, portrait_data_url: "data:image/jpeg;base64,OLD" })); await pending; });
  expect(auth.userId).toBe("person-b");
  expect(auth.account?.portrait_data_url).toBeNull();
});
