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
  /** Agent sessions: whether the mode the session is in now, as the agent states it, is its mode that never asks (TA-3). */
  readonly neverAsks?: boolean;
  readonly skillServers: readonly string[];
  /** A turn is running in it. */
  readonly busy: boolean;
}

/** Sessions are caches (ADR-0007): the server learns of every one the connector loses. */
export type SessionClosedListener = (sessionKey: string, reason: AgentSessionClosedReason) => void;

/**
 * The PC's agent slots, at most `agents_at_once` unless the PC owner set it unlimited
 * (connector.md CN-14, X-2): one per live agent session, one per session being opened and one
 * per running API-key turn. Where the server agreed to `agent_session_eviction/1`, a new one
 * takes the slot of the least recently used idle session, which closes; a session a turn runs
 * in, or is about to, never gives way.
 */
export interface AgentSlots {
  /** Whether a turn that needs a slot can have one now; `inUse`: the sessions turns run in here. */
  available(inUse: ReadonlySet<string>): boolean;
  /**
   * Over the limit, as after the PC owner lowered it: idle sessions give way until it fits, the
   * least recently used first; a busy one keeps its slot until its turn has ended.
   */
  fitLimit(inUse: ReadonlySet<string>): void;
  /** Slots free now; `null` when unlimited. */
  free(): number | null;
  /** Takes a slot for a turn's session key, closing an idle session for it if one must give way; only while `available`. */
  claim(sessionKey: string, inUse: ReadonlySet<string>): void;
  /** Gives back a slot claimed for this key that no session took; does nothing once one did. */
  release(sessionKey: string): void;
  /** While an idle session gives way to the slot claimed for this key: its end; `null` when the slot is free now. */
  givingWay(sessionKey: string): Promise<void> | null;
}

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
