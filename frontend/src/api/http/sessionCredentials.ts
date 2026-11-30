/**
 * What the HTTP client knows about the browser's cookie session
 * (`docs/components/accounts.md`, Transports).
 *
 * The session token travels in an HttpOnly cookie that scripts cannot read. A cookie session
 * must also send its CSRF token in `X-CSRF-Token` on every unsafe method; the server hands it
 * out with the session. The session provider remembers the session here, and the client adds
 * its token.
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

/** Methods that change nothing; the server checks the CSRF token on all others. */
const SAFE_METHODS: ReadonlySet<HttpMethod> = new Set<HttpMethod>(["GET", "HEAD", "OPTIONS"]);

/** What the session provider hands over of a signed-in session. */
export interface RememberedSession {
  readonly csrfToken: string | null;
}

/** The session a request was sent in. */
export interface SentInSession {
  readonly epoch: number;
  readonly signedIn: boolean;
}

let rememberedSession: RememberedSession | null = null;
let currentEpoch = 0;
let sessionEndedListener: (() => void) | null = null;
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

/** Whether another session than `sentIn` is signed in in this tab now. */
export function isAnotherSessionSignedIn(sentIn: SentInSession): boolean {
  return rememberedSession !== null && sentIn.epoch !== currentEpoch;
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

export function csrfHeaderForRequest(method: HttpMethod): readonly [name: string, value: string] | null {
  return csrfHeaderFor(method, rememberedSession?.csrfToken ?? null);
}

/** One listener at a time: the session provider. Pass `null` to stop listening. */
export function listenForEndedSession(listener: (() => void) | null): void {
  sessionEndedListener = listener;
}

export function reportEndedSession(): void {
  sessionEndedListener?.();
}
