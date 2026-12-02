/**
 * What the HTTP client knows about the browser's cookie session
 * (`docs/components/accounts.md`, Transports).
 *
 * The session token travels in an HttpOnly cookie that scripts cannot read. A cookie session
 * must also send its CSRF token in `X-CSRF-Token` on every unsafe method; the server hands it
 * out with the session. The session provider remembers the session here, and the client adds
 * its token.
 *
 * Every tab shares the one cookie, so another tab's sign-in replaces it. A signed-in tab sends
 * its session's tag with every request (`X-DMW-Session`, or the `dmw_session` query parameter
 * in a URL the browser requests itself: an image, a download, the live socket), and the server
 * refuses a request whose cookie holds another session, or that names none, with
 * `authentication_required`.
 *
 * Each session this tab is in gets a new epoch: at every sign-in, sign-out and end. A request
 * keeps the epoch it was sent in, so an answer that arrives after its session ended can be
 * told apart and dropped, and only a request of the current signed-in session can end it with
 * `authentication_required`.
 *
 * When the server answers `authentication_required`, the session has ended (expired, or
 * ended elsewhere). The client reports that here, and the session provider listens.
 */
export type HttpMethod = "GET" | "HEAD" | "OPTIONS" | "POST" | "PUT" | "PATCH" | "DELETE";

export const CSRF_TOKEN_HEADER = "X-CSRF-Token";
export const SESSION_TAG_HEADER = "X-DMW-Session";
export const SESSION_TAG_PARAMETER = "dmw_session";

/** Methods that change nothing; the server checks the CSRF token on all others. */
const SAFE_METHODS: ReadonlySet<HttpMethod> = new Set<HttpMethod>(["GET", "HEAD", "OPTIONS"]);

/** What the session provider hands over of a signed-in session. */
export interface RememberedSession {
  readonly csrfToken: string | null;
  readonly sessionTag: string;
}

/** The session a request was sent in. */
export interface SentInSession {
  readonly epoch: number;
  readonly signedIn: boolean;
}

let rememberedSession: RememberedSession | null = null;
let currentEpoch = 0;
/**
 * Why the server refused a request of the signed-in session: it ended (expired, signed out
 * elsewhere, or another tab's sign-in replaced the cookie), or the request named no session
 * (`session_tag_required`), which only a tab out of step with its own session sends.
 */
export type EndedSessionReason = "ended" | "untagged";

let sessionEndedListener: ((reason: EndedSessionReason) => void) | null = null;
const sessionChangeListeners = new Set<() => void>();

/**
 * Set to the signed-in session, or `null` once there is none. Another session than the one
 * remembered starts a new epoch and tells every listener of `onSessionChange`.
 */
export function rememberSession(session: RememberedSession | null): void {
  if (session === rememberedSession) return;
  rememberedSession = session;
  currentEpoch += 1;
  for (const listener of sessionChangeListeners) listener();
}

/**
 * Registers once, at module load, what keeps state for one session in this tab and forgets
 * it when the session changes: at sign-in, sign-out and the session's end.
 */
export function onSessionChange(listener: () => void): void {
  sessionChangeListeners.add(listener);
}

export function sessionNow(): SentInSession {
  return { epoch: currentEpoch, signedIn: rememberedSession !== null };
}

/** Whether `sentIn` was a signed-in session that has ended in this tab: its answers belong to no one here now. */
export function hasSessionEnded(sentIn: SentInSession): boolean {
  return sentIn.signedIn && sentIn.epoch !== currentEpoch;
}

/** The header to send with a request of `method`, or `null` if none is needed or known. */
export function csrfHeaderFor(
  method: HttpMethod,
  csrfToken: string | null,
): readonly [name: string, value: string] | null {
  if (SAFE_METHODS.has(method) || csrfToken === null) {
    return null;
  }
  return [CSRF_TOKEN_HEADER, csrfToken];
}

/** The headers that tie a request of `method` to the tab's session: its tag, and the CSRF token where needed. */
export function sessionHeadersForRequest(method: HttpMethod): readonly (readonly [name: string, value: string])[] {
  if (rememberedSession === null) return [];
  const csrfHeader = csrfHeaderFor(method, rememberedSession.csrfToken);
  return [[SESSION_TAG_HEADER, rememberedSession.sessionTag], ...(csrfHeader === null ? [] : [csrfHeader])];
}

/** `url`, a URL the browser requests by itself, tied to the tab's session by its tag. */
export function withSessionTag(url: string): string {
  if (rememberedSession === null) return url;
  const separator = url.includes("?") ? "&" : "?";
  return `${url}${separator}${SESSION_TAG_PARAMETER}=${encodeURIComponent(rememberedSession.sessionTag)}`;
}

/**
 * The session a browser entry (an issued IRI) handed this page on to, named in its address, or null. The page's session
 * check names it in turn, so a session another tab signed in meanwhile is refused, not taken over (accounts.md,
 * Browser-session binding).
 */
export function handedOnSessionTag(search: string): string | null {
  return new URLSearchParams(search).get(SESSION_TAG_PARAMETER);
}

/** Takes the handed-on session out of the page's address once the check used it: a reload checks the browser's own. */
export function dropHandedOnSessionTag(): void {
  const address = new URL(window.location.href);
  if (!address.searchParams.has(SESSION_TAG_PARAMETER)) return;
  address.searchParams.delete(SESSION_TAG_PARAMETER);
  window.history.replaceState(window.history.state, "", address);
}

/** One listener at a time: the session provider. Pass `null` to stop listening. */
export function listenForEndedSession(listener: ((reason: EndedSessionReason) => void) | null): void {
  sessionEndedListener = listener;
}

export function reportEndedSession(reason: EndedSessionReason = "ended"): void {
  sessionEndedListener?.(reason);
}
