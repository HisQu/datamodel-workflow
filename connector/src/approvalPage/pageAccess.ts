import { createHash, randomBytes, timingSafeEqual } from "node:crypto";

/**
 * Who may use the approval page (connector.md TA-1): only someone who opened a one-time
 * link the connector made, and only from the page's own origin. A link's token is used
 * once and expires; it buys a session secret the page sends as a bearer header. Nothing
 * is kept but SHA-256 digests, in memory: sessions end with the connector.
 */
export const unlockTokenLifetimeMilliseconds = 10 * 60 * 1000;
export const sessionLifetimeMilliseconds = 12 * 60 * 60 * 1000;
const secretBytes = 32;

function digestOf(secret: string): Buffer {
  return createHash("sha256").update(secret, "utf8").digest();
}

export class PageAccess {
  private readonly unlockTokens = new Map<string, number>();
  private readonly sessions = new Map<string, number>();

  constructor(
    private readonly now: () => number = () => Date.now(),
    private readonly random: (size: number) => Buffer = randomBytes,
  ) {}

  /** A fresh one-time token for a sign-in link. */
  issueUnlockToken(): string {
    this.prune();
    const token = this.random(secretBytes).toString("base64url");
    this.unlockTokens.set(digestOf(token).toString("hex"), this.now() + unlockTokenLifetimeMilliseconds);
    return token;
  }

  /** Trades a valid, unused token for a session secret; `null` otherwise. The token is spent either way. */
  redeem(token: string): string | null {
    this.prune();
    const key = digestOf(token).toString("hex");
    const expiresAt = this.unlockTokens.get(key);
    this.unlockTokens.delete(key);
    if (expiresAt === undefined) return null;
    const session = this.random(secretBytes).toString("base64url");
    this.sessions.set(digestOf(session).toString("hex"), this.now() + sessionLifetimeMilliseconds);
    return session;
  }

  /** Whether an `Authorization` header carries a live session. */
  authorizes(authorization: string | undefined): boolean {
    if (authorization?.startsWith("Bearer ") !== true) return false;
    this.prune();
    const presented = digestOf(authorization.slice("Bearer ".length));
    for (const key of this.sessions.keys()) {
      if (timingSafeEqual(Buffer.from(key, "hex"), presented)) return true;
    }
    return false;
  }

  private prune(): void {
    const now = this.now();
    for (const map of [this.unlockTokens, this.sessions]) {
      for (const [key, expiresAt] of map) if (expiresAt <= now) map.delete(key);
    }
  }
}

export interface PageRequestHeaders {
  readonly host?: string | undefined;
  readonly origin?: string | undefined;
  readonly referer?: string | undefined;
  readonly "sec-fetch-site"?: string | undefined;
  readonly "sec-fetch-mode"?: string | undefined;
  readonly "sec-fetch-dest"?: string | undefined;
  readonly "content-type"?: string | undefined;
}

/** The page's own origin, and the DMW web app the connector is paired with (TA-4). */
export interface PageOrigins {
  readonly page: string;
  readonly webApp: string;
}

/**
 * Why a request may not reach the page, or `null`. Against other web pages and DNS
 * rebinding: the `Host` must be the page's own loopback address, a present `Origin` must be
 * the page's origin, and a browser must call the request `same-origin` or `none` (typed or
 * opened from outside a page). The one exception is the paired web app's link. A write must
 * be JSON, which no form can send and no other origin can send without a preflight the page
 * never answers.
 */
export function requestProblem(method: string, path: string, headers: PageRequestHeaders, origins: PageOrigins): string | null {
  if (headers.host === undefined || `http://${headers.host}` !== origins.page) return "The Host header is not this page's address.";
  if (headers.origin !== undefined && headers.origin !== origins.page) return "The request comes from another origin.";
  const site = headers["sec-fetch-site"];
  if (site !== undefined && site !== "same-origin" && site !== "none" && !isLinkFromWebApp(method, path, headers, origins.webApp)) {
    return "The browser says the request comes from another site, and not from a link in the DMW web app this connector is paired with.";
  }
  if (method === "POST" && headers["content-type"]?.split(";")[0]?.trim() !== "application/json") return "A write must be JSON.";
  return null;
}

/**
 * The web app's **Approve on this PC** (TA-4): a top-level navigation to the page itself
 * whose `Referer` is the paired web app. A browser sets `Referer` and the `Sec-Fetch-*`
 * headers itself, so no other site can claim them. From a deployed server the link is
 * `cross-site`, from a local one `same-site`; any other page on either stays refused.
 */
function isLinkFromWebApp(method: string, path: string, headers: PageRequestHeaders, webApp: string): boolean {
  return method === "GET" && path === "/"
    && headers["sec-fetch-mode"] === "navigate" && headers["sec-fetch-dest"] === "document"
    && originOf(headers.referer) === webApp;
}

function originOf(url: string | undefined): string | null {
  if (url === undefined || !URL.canParse(url)) return null;
  return new URL(url).origin;
}

/** Allows one action per interval, such as opening the browser for a sign-in link. */
export class Throttle {
  private last = Number.NEGATIVE_INFINITY;

  constructor(
    private readonly intervalMilliseconds: number,
    private readonly now: () => number = () => Date.now(),
  ) {}

  tryNow(): boolean {
    const now = this.now();
    if (now - this.last < this.intervalMilliseconds) return false;
    this.last = now;
    return true;
  }
}
