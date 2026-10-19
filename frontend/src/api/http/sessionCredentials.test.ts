import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { jsonBody, requestWithoutContent } from "./httpClient";
import { CSRF_TOKEN_HEADER, csrfHeaderFor, listenForEndedSession, rememberCsrfToken } from "./sessionCredentials";

const CSRF_TOKEN = "fictional-csrf-token";

describe("csrfHeaderFor", () => {
  it.each(["POST", "PUT", "PATCH", "DELETE"] as const)("sends the token on %s", (method) => {
    expect(csrfHeaderFor(method, CSRF_TOKEN)).toEqual([CSRF_TOKEN_HEADER, CSRF_TOKEN]);
  });

  it.each(["GET", "HEAD", "OPTIONS"] as const)("sends nothing on the safe method %s", (method) => {
    expect(csrfHeaderFor(method, CSRF_TOKEN)).toBeNull();
  });

  it("sends nothing without a session", () => {
    expect(csrfHeaderFor("POST", null)).toBeNull();
  });
});

describe("requests of the cookie session", () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    rememberCsrfToken(null);
    listenForEndedSession(null);
    fetchMock.mockReset();
    vi.unstubAllGlobals();
  });

  function sentHeaders(): Headers {
    const init = fetchMock.mock.calls[0]?.[1];
    return new Headers(init?.headers);
  }

  it("carry the remembered CSRF token on unsafe methods, and stop once it is forgotten", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    rememberCsrfToken(CSRF_TOKEN);
    await requestWithoutContent({ method: "POST", path: "/projects", body: jsonBody({ name: "Fiktiv" }) });
    expect(sentHeaders().get(CSRF_TOKEN_HEADER)).toBe(CSRF_TOKEN);
    expect(fetchMock.mock.calls[0]?.[1]?.credentials).toBe("same-origin");

    fetchMock.mockClear();
    rememberCsrfToken(null);
    await requestWithoutContent({ method: "DELETE", path: "/accounts/sessions/current" });
    expect(sentHeaders().has(CSRF_TOKEN_HEADER)).toBe(false);
  });

  it("report an ended session when the server answers authentication_required", async () => {
    const problem = {
      type: "urn:dmw:error:authentication_required",
      title: "Authentication required",
      status: 401,
      detail: "Log in first; the request carries no session.",
      instance: "/projects",
      code: "authentication_required",
      request_id: "fictional-request",
      details: {},
    };
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify(problem), { status: 401, headers: { "Content-Type": "application/problem+json" } }),
    );
    const sessionEnded = vi.fn();
    listenForEndedSession(sessionEnded);
    await expect(requestWithoutContent({ method: "GET", path: "/projects" })).rejects.toThrow();
    expect(sessionEnded).toHaveBeenCalledOnce();
  });
});
