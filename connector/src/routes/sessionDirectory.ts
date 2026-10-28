import type { AgentSessionClosedReason, AgentSetupKind } from "../protocol/messages.js";

/** What turn admission and the hello need to know about one live session (T-5). */
export interface LiveSessionSummary {
  readonly key: string;
  readonly routeKind: "agent" | "api_key";
  /** The agent ID or the API route ID. */
  readonly routeId: string;
  readonly profileName: string;
  /** Agent sessions: the setup they opened with; a turn needing another one gets a new session. */
  readonly agentSetup?: AgentSetupKind;
  /** Agent sessions: the permission mode the session is in now, as the agent states it (TA-3); `null` without one. */
  readonly permissionMode?: string | null;
  readonly skillServers: readonly string[];
  /** A turn is running in it. */
  readonly busy: boolean;
}

/** Sessions are caches (ADR-0007): the server learns of every one the connector loses. */
export type SessionClosedListener = (sessionKey: string, reason: AgentSessionClosedReason) => void;

export interface SessionDirectory {
  find(sessionKey: string): LiveSessionSummary | undefined;
  liveSessionKeys(): string[];
  /** Closes a session on the server's request; returns whether it existed. */
  close(sessionKey: string): Promise<boolean>;
  closeAll(): Promise<void>;
}

/** Several directories seen as one (the ACP route's and the API-key route's). */
export class CombinedSessionDirectory implements SessionDirectory {
  constructor(private readonly directories: readonly SessionDirectory[]) {}

  find(sessionKey: string): LiveSessionSummary | undefined {
    for (const directory of this.directories) {
      const found = directory.find(sessionKey);
      if (found !== undefined) return found;
    }
    return undefined;
  }

  liveSessionKeys(): string[] {
    return this.directories.flatMap((directory) => directory.liveSessionKeys());
  }

  async close(sessionKey: string): Promise<boolean> {
    for (const directory of this.directories) {
      if (await directory.close(sessionKey)) return true;
    }
    return false;
  }

  async closeAll(): Promise<void> {
    await Promise.all(this.directories.map((directory) => directory.closeAll()));
  }
}
