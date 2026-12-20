import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isAbortError, jsonBody, requestJson, requestWithoutContent } from "./httpClient";
import { apiWebSocketUrl, browserApiUrl } from "./apiConfiguration";
import {
  CSRF_TOKEN_HEADER,
  csrfHeaderFor,
  listenForEndedSession,
  rememberSession,
  SESSION_TAG_HEADER,
} from "./sessionCredentials";

const CSRF_TOKEN = "fictional-csrf-token";
const SESSION_TAG = "fictional-session-tag";

describe("csrfHeaderFor", () => {
  it.each(["POST", "PUT", "PATCH", "DELETE"] as const)("sends the token on %s", (method) => {
    expect(csrfHeaderFor(method, CSRF_TOKEN)).toEqual([CSRF_TOKEN_HEADER, CSRF_TOKEN]);
  });

  it.each([
    ["GET", CSRF_TOKEN],
    ["HEAD", CSRF_TOKEN],
    ["OPTIONS", CSRF_TOKEN],
    // Without a session.
    ["POST", null],
  ] as const)("sends nothing on the safe method %s, or with the token %j", (method, token) => {
    expect(csrfHeaderFor(method, token)).toBeNull();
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
    rememberSession({ csrfToken: CSRF_TOKEN, sessionTag: SESSION_TAG });
    await requestWithoutContent({ method: "POST", path: "/projects", body: jsonBody({ name: "Fiktiv" }) });
    expect(sentHeaders().get(CSRF_TOKEN_HEADER)).toBe(CSRF_TOKEN);
    expect(fetchMock.mock.calls[0]?.[1]?.credentials).toBe("same-origin");

    fetchMock.mockClear();
    rememberSession(null);
    await requestWithoutContent({ method: "DELETE", path: "/accounts/sessions/current" });
    expect(sentHeaders().has(CSRF_TOKEN_HEADER)).toBe(false);
  });

  // Spec: Sol re-check 3 P1 (session isolation, 30 Nov): every request of a signed-in tab names its session, so the server
  // refuses it when another tab's sign-in replaced the shared cookie; by header from the client, in the URL where the browser
  // requests by itself (an image, a download, the live socket). A signed-out tab names none.
  it("name the tab's session in every request and in the URLs the browser requests itself", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    rememberSession({ csrfToken: CSRF_TOKEN, sessionTag: SESSION_TAG });
    await requestWithoutContent({ method: "GET", path: "/projects" });
    expect(sentHeaders().get(SESSION_TAG_HEADER)).toBe(SESSION_TAG);
    expect(browserApiUrl("/projects/fiktiv/checkpoint")).toBe(
      `/api/projects/fiktiv/checkpoint?dmw_session=${SESSION_TAG}`,
    );
    expect(browserApiUrl("/avatars/fiktiv/picture?version=2")).toBe(
      `/api/avatars/fiktiv/picture?version=2&dmw_session=${SESSION_TAG}`,
    );
    expect(
      new URL(apiWebSocketUrl("/threads/live", "https://dmw.example.invalid/")).searchParams.get("dmw_session"),
    ).toBe(SESSION_TAG);

    fetchMock.mockClear();
    rememberSession(null);
    await requestWithoutContent({ method: "GET", path: "/accounts/sessions/current" });
    expect(sentHeaders().has(SESSION_TAG_HEADER)).toBe(false);
    expect(browserApiUrl("/projects/fiktiv/checkpoint")).toBe("/api/projects/fiktiv/checkpoint");
  });

  it("report an ended signed-in session when the server answers authentication_required", async () => {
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
    rememberSession({ csrfToken: CSRF_TOKEN, sessionTag: SESSION_TAG });
    await expect(requestWithoutContent({ method: "GET", path: "/projects" })).rejects.toThrow();
    expect(sessionEnded).toHaveBeenCalledOnce();
  });

  /** Sends a GET whose answer waits until the returned function gives it. */
  function waitingRequest(): { readonly result: Promise<unknown>; readonly answer: (response: Response) => void } {
    let answer: (response: Response) => void = () => undefined;
    fetchMock.mockImplementationOnce(
      () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    );
    const result = requestJson({ method: "GET", path: "/projects", decodeResponse: (body) => body });
    return {
      result: result.then(
        (value) => value,
        (error: unknown) => error,
      ),
      answer,
    };
  }

  // Spec: review P2 (composer collapse, 30 Nov) and Sol r1 S1: a late refusal of a request of an earlier session, signed in
  // or not (the session check), doesn't end the session signed in since, even for the same account.
  // The last case answers after the sign-in was dispatched but before the provider handed the new session over.
  const NEW_SESSION = { csrfToken: "fictional-csrf-new", sessionTag: "fictional-csrf-new-tag" };
  it.each([
    [
      "signed in, answered after sign-out and a new sign-in",
      { csrfToken: "fictional-csrf-old", sessionTag: "fictional-csrf-old-tag" },
      [null, NEW_SESSION],
    ],
    ["signed out, answered after a sign-in", null, [NEW_SESSION]],
    ["signed out, answered before the sign-in is handed over", null, []],
  ] as const)(
    "end only the session that sent the request when a late answer says authentication_required (sent %s)",
    async (_sent, before, meanwhile) => {
      const sessionEnded = vi.fn();
      listenForEndedSession(sessionEnded);
      rememberSession(before);
      const late = waitingRequest();
      for (const session of meanwhile) rememberSession(session);
      late.answer(
        new Response(JSON.stringify(AUTHENTICATION_REQUIRED), {
          status: 401,
          headers: { "Content-Type": "application/problem+json" },
        }),
      );
      await late.result;
      expect(sessionEnded).not.toHaveBeenCalled();
    },
  );

  // Spec: Sol re-checks 4 and 5: the server refuses a cookie request that names no session as malformed (so a tab of a
  // build from before tags offers the newer build's reload); the signed-in tab hears that as its own being out of step
  // ("untagged"), not as a session that ended.
  it("report a refusal for naming no session as untagged", async () => {
    const malformed = {
      ...AUTHENTICATION_REQUIRED,
      type: "urn:dmw:error:malformed_request",
      title: "Malformed request",
      status: 400,
      code: "malformed_request",
    };
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify({ ...malformed, details: { reason: "session_tag_required" } }), {
        status: 400,
        headers: { "Content-Type": "application/problem+json" },
      }),
    );
    const sessionEnded = vi.fn();
    listenForEndedSession(sessionEnded);
    rememberSession({ csrfToken: CSRF_TOKEN, sessionTag: SESSION_TAG });
    await expect(requestWithoutContent({ method: "GET", path: "/projects" })).rejects.toThrow();
    expect(sessionEnded).toHaveBeenCalledExactlyOnceWith("untagged");
  });

  // Spec: Sol r2 N1: a refusal whose body is still being read when its session ends, and another session signs in, doesn't
  // end that other session.
  it("end no replacement session when a refusal's body arrives after its session ended", async () => {
    const sessionEnded = vi.fn();
    listenForEndedSession(sessionEnded);
    rememberSession({ csrfToken: "fictional-csrf-old", sessionTag: "fictional-csrf-old-tag" });
    let sendBody: (text: string) => void = () => undefined;
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        sendBody = (text) => {
          controller.enqueue(new TextEncoder().encode(text));
          controller.close();
        };
      },
    });
    fetchMock.mockResolvedValueOnce(
      new Response(body, { status: 401, headers: { "Content-Type": "application/problem+json" } }),
    );
    const refused = requestJson({ method: "GET", path: "/projects", decodeResponse: (value) => value }).then(
      () => null,
      (error: unknown) => error,
    );
    await new Promise((resolve) => setTimeout(resolve, 0));
    rememberSession(null);
    rememberSession({ csrfToken: "fictional-csrf-new", sessionTag: "fictional-csrf-new-tag" });
    sendBody(JSON.stringify(AUTHENTICATION_REQUIRED));
    expect(isAbortError(await refused)).toBe(true);
    expect(sessionEnded).not.toHaveBeenCalled();
  });

  // Spec: review P2: an answer that arrives after its signed-in session ended in this tab is dropped as abandoned, so it
  // can't fill the next session; a request sent while signed out keeps its answer.
  it("drop the answer of a signed-in session that ended before it arrived", async () => {
    rememberSession({ csrfToken: "fictional-csrf-old", sessionTag: "fictional-csrf-old-tag" });
    const late = waitingRequest();
    rememberSession(null);
    late.answer(
      new Response(JSON.stringify({ name: "Fiktiv" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    expect(isAbortError(await late.result)).toBe(true);

    const signedOut = waitingRequest();
    rememberSession({ csrfToken: "fictional-csrf-new", sessionTag: "fictional-csrf-new-tag" });
    signedOut.answer(
      new Response(JSON.stringify({ name: "Öffentlich" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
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
