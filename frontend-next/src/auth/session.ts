import { api } from "../api/client";
import { ApiError, requireData } from "../api/errors";
import type { components } from "../api/schema.generated";

type Account = components["schemas"]["UserOut"];
type Snapshot = { account: Account | null; initialized: boolean };

function refreshCsrf(): string | null {
  const cookie = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith("csrf_refresh="));
  return cookie ? decodeURIComponent(cookie.slice("csrf_refresh=".length)) || null : null;
}

export class AuthenticationChanged extends Error {
  constructor() {
    super("Authentication changed while the request was running");
    this.name = "AuthenticationChanged";
  }
}

/** Tokens and identity live only for this provider's lifetime. */
export class AuthSession {
  private token: string | null = null;
  private epoch = 0;
  private refreshPending: Promise<string> | null = null;
  private initialization: Promise<void> | null = null;
  private snapshot: Snapshot = { account: null, initialized: false };
  private readonly listeners = new Set<() => void>();

  constructor(private readonly resetQueries: () => void) {}

  getSnapshot = (): Snapshot => this.snapshot;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  private publish(update: Partial<Snapshot>): void {
    this.snapshot = { ...this.snapshot, ...update };
    for (const listener of this.listeners) listener();
  }

  private invalidate(): number {
    this.epoch += 1;
    this.token = null;
    this.refreshPending = null;
    this.resetQueries();
    this.publish({ account: null });
    return this.epoch;
  }

  private requireEpoch(epoch: number): void {
    if (epoch !== this.epoch) throw new AuthenticationChanged();
  }

  private refresh(): Promise<string> {
    if (this.refreshPending) return this.refreshPending;
    const epoch = this.epoch;
    const pending = (async () => {
      const csrf = refreshCsrf();
      if (!csrf) throw new ApiError("No refresh CSRF cookie", 401, "auth.refresh_csrf_missing");
      const refreshed = requireData(
        await api.POST("/auth/refresh", { headers: { "x-csrf-token": csrf } }),
      );
      this.requireEpoch(epoch);
      this.token = refreshed.access_token;
      return refreshed.access_token;
    })();
    const tracked = pending.finally(() => {
      if (this.refreshPending === tracked) this.refreshPending = null;
    });
    this.refreshPending = tracked;
    return tracked;
  }

  private async loadAccount(epoch: number): Promise<void> {
    const account = requireData(await api.GET("/auth/me"));
    this.requireEpoch(epoch);
    if (this.snapshot.account?.id !== account.id) this.resetQueries();
    this.publish({ account });
  }

  initialize = (): Promise<void> => {
    if (!this.initialization) {
      const epoch = this.epoch;
      this.initialization = (async () => {
        try {
          if (refreshCsrf()) {
            await this.refresh();
            await this.loadAccount(epoch);
          }
        } catch {
          if (this.epoch === epoch) this.invalidate();
        } finally {
          this.publish({ initialized: true });
        }
      })();
    }
    return this.initialization;
  };

  login = async (login: string, password: string): Promise<void> => {
    const epoch = this.invalidate();
    const body: components["schemas"]["LoginIn"] = { login, password };
    try {
      const authenticated = requireData(await api.POST("/auth/login", { body }));
      this.requireEpoch(epoch);
      this.token = authenticated.access_token;
      await this.loadAccount(epoch);
    } catch (error) {
      if (error instanceof AuthenticationChanged) return;
      if (this.epoch === epoch) this.invalidate();
      throw error;
    }
  };

  register = async (username: string, email: string, password: string): Promise<void> => {
    const body: components["schemas"]["RegisterIn"] = { username, email, password };
    requireData(await api.POST("/auth/register", { body }));
  };

  logout = async (): Promise<void> => {
    this.invalidate();
    requireData(await api.POST("/auth/logout"));
  };

  fetch: typeof fetch = async (input, init) => {
    const source = new Request(input, { ...init, credentials: "include", redirect: "error" });
    const path = new URL(source.url).pathname;
    if (path.startsWith("/auth/") && !path.startsWith("/auth/me")) {
      return globalThis.fetch(source);
    }
    const epoch = this.epoch;
    const token = this.token;
    const request = (bearer: string | null): Request => {
      const headers = new Headers(source.headers);
      if (bearer) headers.set("Authorization", `Bearer ${bearer}`);
      else headers.delete("Authorization");
      return new Request(source.clone(), { headers });
    };
    const first = await globalThis.fetch(request(token));
    this.requireEpoch(epoch);
    if (first.status !== 401) return first;
    try {
      const refreshed = this.token !== token && this.token ? this.token : await this.refresh();
      this.requireEpoch(epoch);
      const second = await globalThis.fetch(request(refreshed));
      this.requireEpoch(epoch);
      if (second.status === 401) this.invalidate();
      return second;
    } catch (error) {
      if (this.epoch === epoch) this.invalidate();
      throw error;
    }
  };
}
