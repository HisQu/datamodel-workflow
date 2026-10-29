import type { SessionConfigOption, SessionModeState } from "@agentclientprotocol/sdk";

import type { AgentSetupRecord, UsageCost } from "../../protocol/messages.js";
import { withTimeout } from "../../timing/timeouts.js";
import { releaseWorkingFolder, type WorkingFolder } from "../../workspaces/workingFolders.js";
import type { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";
import type { AgentSlots, LiveSessionSummary, SessionClosedListener, SessionDirectory } from "../sessionDirectory.js";
import type { AcpAgentConnection } from "./acpAgentConnection.js";
import { currentModeOf } from "./acpSessionOpener.js";

/** One live ACP session: the server's session key mapped to the agent's own ID at the edge (T-5). */
export interface AcpLiveSession {
  readonly key: string;
  readonly agentId: string;
  readonly profileName: string;
  /** What the session runs with, fixed when it opens (agent-profiles.md AP-3). */
  readonly agentSetup: AgentSetupRecord;
  readonly skillServers: readonly string[];
  readonly connection: AcpAgentConnection;
  readonly acpSessionId: string;
  readonly workingFolder: WorkingFolder;
  readonly workspace: WorkspaceBoundary;
  /** As the agent last stated them, kept by the connection for the session's life (R3-3). */
  readonly configOptions: readonly SessionConfigOption[];
  readonly modes: SessionModeState | null;
  /** The agent's mode that never asks (TA-3), fixed when the session opens; `null` for an agent without one. */
  readonly neverAskingMode: string | null;
  /**
   * The agent's cumulative cost after the last turn: `undefined` before the first turn
   * (zero), `null` when it was not reported.
   */
  cumulativeCost: UsageCost | null | undefined;
  /** A turn runs in it; set through the registry's `startTurn` and `endTurn`. */
  busy: boolean;
}

export interface AgentSlotLimits {
  /** `maximum_agent_processes`. */
  readonly maximumProcesses: number;
  /** How long a closing session's adapter may take to answer `session/close` before it is ended anyway (AUD-22). */
  readonly closeAnswerMilliseconds: number;
  /** Whether an idle session may give way to a new one: the server agreed to `agent_session_eviction/1`. */
  readonly mayEvict: () => boolean;
}

/**
 * The live ACP sessions and the agent process slots they hold (connector.md CN-14). One
 * adapter process per session. A closing session is no longer found, so no turn starts in it.
 */
export class AcpSessionRegistry implements SessionDirectory, AgentSlots {
  /** Every session with a process, the least recently used first: a session moves to the end when a turn in it ends. */
  private readonly sessions = new Map<string, AcpLiveSession>();
  /** Sessions being ended, each with its end. */
  private readonly closing = new Map<string, Promise<void>>();
  /** Slots claimed for new sessions' keys, each ready once the session that gave way to it has ended. */
  private readonly claims = new Map<string, Promise<void>>();
  /** Closing sessions whose slot a claim holds already. */
  private readonly givingWay = new Set<string>();

  constructor(
    private readonly onSessionLost: SessionClosedListener,
    private readonly limits: AgentSlotLimits,
  ) {}

  /** Adapter processes running, closing ones included. */
  get processCount(): number {
    return this.sessions.size;
  }

  get(sessionKey: string): AcpLiveSession | undefined {
    return this.closing.has(sessionKey) ? undefined : this.sessions.get(sessionKey);
  }

  /** Registers a session in the slot claimed for it; if its adapter exits by itself, the server is told it is lost. */
  add(session: AcpLiveSession): void {
    this.claims.delete(session.key);
    this.sessions.set(session.key, session);
    void session.connection.exited().then(() => {
      if (this.closing.has(session.key) || this.sessions.get(session.key) !== session) return;
      void this.forget(session);
      this.onSessionLost(session.key, "agent_exited");
    });
  }

  startTurn(session: AcpLiveSession): void {
    session.busy = true;
  }

  /** The turn in the session ended: it is now the most recently used. */
  endTurn(session: AcpLiveSession): void {
    session.busy = false;
    if (this.sessions.get(session.key) !== session) return;
    this.sessions.delete(session.key);
    this.sessions.set(session.key, session);
  }

  find(sessionKey: string): LiveSessionSummary | undefined {
    const session = this.get(sessionKey);
    if (session === undefined) return undefined;
    return {
      key: session.key,
      routeKind: "agent",
      routeId: session.agentId,
      profileName: session.profileName,
      agentSetup: session.agentSetup.setup,
      neverAsks: session.neverAskingMode !== null && currentModeOf(session.configOptions) === session.neverAskingMode,
      skillServers: session.skillServers,
      busy: session.busy,
    };
  }

  liveSessionKeys(): string[] {
    return [...this.sessions.keys()].filter((key) => !this.closing.has(key));
  }

  available(inUse: ReadonlySet<string>): boolean {
    return this.slotsHeld() < this.limits.maximumProcesses || this.givesWayNext(inUse) !== undefined;
  }

  claim(sessionKey: string, inUse: ReadonlySet<string>): void {
    if (this.slotsHeld() < this.limits.maximumProcesses) {
      this.claims.set(sessionKey, Promise.resolve());
      return;
    }
    const idle = this.givesWayNext(inUse);
    if (idle === undefined) throw new Error("No agent process slot can be claimed.");
    this.givingWay.add(idle.key);
    // The server stops continuing it at once; its Thread's next turn starts fresh (T-5).
    this.onSessionLost(idle.key, "evicted");
    this.claims.set(sessionKey, this.end(idle, { askToClose: true }));
  }

  release(sessionKey: string): void {
    this.claims.delete(sessionKey);
  }

  /** Resolves once the slot claimed for this key is free: the session that gave way to it has ended. */
  slotReady(sessionKey: string): Promise<void> {
    return this.claims.get(sessionKey) ?? Promise.resolve();
  }

  /** Closes a session the connector or server no longer needs; no notification is sent. */
  async close(sessionKey: string): Promise<boolean> {
    const session = this.sessions.get(sessionKey);
    if (session === undefined) return false;
    await this.end(session, { askToClose: true });
    return true;
  }

  /** After a kill or a crash during a turn: the session is gone and the server is told. */
  async discardLost(sessionKey: string): Promise<void> {
    const session = this.sessions.get(sessionKey);
    if (session === undefined || this.closing.has(sessionKey)) return;
    await this.end(session, { askToClose: false });
    this.onSessionLost(sessionKey, "agent_exited");
  }

  async closeAll(): Promise<void> {
    await Promise.all([...this.sessions.values()].map((session) => this.end(session, { askToClose: true })));
  }

  /** Live sessions not giving way, and sessions being opened. */
  private slotsHeld(): number {
    return [...this.sessions.keys()].filter((key) => !this.givingWay.has(key)).length + this.claims.size;
  }

  /** The idle session that gives way first, the least recently used; none while eviction is not agreed. */
  private givesWayNext(inUse: ReadonlySet<string>): AcpLiveSession | undefined {
    if (!this.limits.mayEvict()) return undefined;
    for (const session of this.sessions.values()) {
      if (!session.busy && !inUse.has(session.key) && !this.closing.has(session.key)) return session;
    }
    return undefined;
  }

  /**
   * Ends a session's adapter, once however often it is asked: `session/close` first when
   * asked to, answered or not within the grace, then the process tree. Never rejects.
   */
  private end(session: AcpLiveSession, { askToClose }: { askToClose: boolean }): Promise<void> {
    const running = this.closing.get(session.key);
    if (running !== undefined) return running;
    const ended = (async () => {
      try {
        if (askToClose) {
          await withTimeout(session.connection.closeSession(session.acpSessionId), this.limits.closeAnswerMilliseconds, () => new Error("The agent did not answer session/close.")).catch(() => undefined);
        }
        await session.connection.terminate().catch(() => undefined);
      } finally {
        // A folder left behind is removed with the next start's leftovers (workingFolders.ts).
        await this.forget(session).catch(() => undefined);
        this.closing.delete(session.key);
      }
    })();
    this.closing.set(session.key, ended);
    return ended;
  }

  private async forget(session: AcpLiveSession): Promise<void> {
    this.sessions.delete(session.key);
    this.givingWay.delete(session.key);
    await releaseWorkingFolder(session.workingFolder);
  }
}
