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
