import type { McpAccess } from "../../protocol/messages.js";
import type { LiveSessionSummary, SessionDirectory } from "../sessionDirectory.js";
import type { GtaMessage } from "../../gta/gtaContract.js";

/** One API-key session: its history lives in memory only, never on disk (CN-6). */
export interface ApiLiveSession {
  readonly key: string;
  readonly routeId: string;
  readonly profileName: string;
  readonly skillServers: readonly string[];
  readonly mcp: McpAccess;
  /** GTA messages, provider state included, so a provider gets its own replay data back. */
  history: GtaMessage[];
  busy: boolean;
}

export class ApiSessionStore implements SessionDirectory {
  private readonly sessions = new Map<string, ApiLiveSession>();

  get(sessionKey: string): ApiLiveSession | undefined {
    return this.sessions.get(sessionKey);
  }

  add(session: ApiLiveSession): void {
    this.sessions.set(session.key, session);
  }

  find(sessionKey: string): LiveSessionSummary | undefined {
    const session = this.sessions.get(sessionKey);
    if (session === undefined) return undefined;
    return {
      key: session.key,
      routeKind: "api_key",
      routeId: session.routeId,
      profileName: session.profileName,
      skillServers: session.skillServers,
      busy: session.busy,
    };
  }

  liveSessionKeys(): string[] {
    return [...this.sessions.keys()];
  }

  close(sessionKey: string): Promise<boolean> {
    return Promise.resolve(this.sessions.delete(sessionKey));
  }

  closeAll(): Promise<void> {
    this.sessions.clear();
    return Promise.resolve();
  }
}
