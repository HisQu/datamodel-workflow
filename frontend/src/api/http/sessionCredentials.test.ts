import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isAbortError, jsonBody, requestJson, requestWithoutContent } from "./httpClient";
import { CSRF_TOKEN_HEADER, csrfHeaderFor, listenForEndedSession, rememberSession } from "./sessionCredentials";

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
    rememberSession(null);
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
    rememberSession({ csrfToken: CSRF_TOKEN });
    await requestWithoutContent({ method: "POST", path: "/projects", body: jsonBody({ name: "Fiktiv" }) });
    expect(sentHeaders().get(CSRF_TOKEN_HEADER)).toBe(CSRF_TOKEN);
    expect(fetchMock.mock.calls[0]?.[1]?.credentials).toBe("same-origin");

    fetchMock.mockClear();
    rememberSession(null);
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

  /** Sends a GET whose answer waits until the returned function gives it. */
  function waitingRequest(): { readonly result: Promise<unknown>; readonly answer: (response: Response) => void } {
    let answer: (response: Response) => void = () => undefined;
    fetchMock.mockImplementationOnce(() => new Promise<Response>((resolve) => { answer = resolve; }));
    const result = requestJson({ method: "GET", path: "/projects", decodeResponse: (body) => body });
    return { result: result.then((value) => value, (error: unknown) => error), answer };
  }

  // Spec: review P2 (composer collapse, 30 Nov): a late refusal of a request of an earlier session, signed in or not, doesn't
  // end the session signed in since, even for the same account.
  it.each([
    ["signed in", { csrfToken: "fictional-csrf-old" }],
    ["signed out", null],
  ] as const)("end only the session that sent the request when a late answer says authentication_required (sent %s)", async (_sent, before) => {
    const sessionEnded = vi.fn();
    listenForEndedSession(sessionEnded);
    rememberSession(before);
    const late = waitingRequest();
    rememberSession(null);
    rememberSession({ csrfToken: "fictional-csrf-new" });
    late.answer(new Response(JSON.stringify(AUTHENTICATION_REQUIRED), { status: 401, headers: { "Content-Type": "application/problem+json" } }));
    await late.result;
    expect(sessionEnded).not.toHaveBeenCalled();
  });

  // Spec: review P2: an answer that arrives after its signed-in session ended in this tab is dropped as abandoned, so it
  // can't fill the next session; a request sent while signed out keeps its answer.
  it("drop the answer of a signed-in session that ended before it arrived", async () => {
    rememberSession({ csrfToken: "fictional-csrf-old" });
    const late = waitingRequest();
    rememberSession(null);
    late.answer(new Response(JSON.stringify({ name: "Fiktiv" }), { status: 200, headers: { "Content-Type": "application/json" } }));
    expect(isAbortError(await late.result)).toBe(true);

    const signedOut = waitingRequest();
    rememberSession({ csrfToken: "fictional-csrf-new" });
    signedOut.answer(new Response(JSON.stringify({ name: "Öffentlich" }), { status: 200, headers: { "Content-Type": "application/json" } }));
    expect(await signedOut.result).toEqual({ name: "Öffentlich" });
  });
});

const AUTHENTICATION_REQUIRED = {
  type: "urn:dmw:error:authentication_required",
  title: "Authentication required",
  status: 401,
  detail: "Log in first; the request carries no session.",
  instance: "/projects",
  code: "authentication_required",
  request_id: "fictional-request",
  details: {},
};
