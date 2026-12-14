import type { SessionConfigOption, SessionModeState } from "@agentclientprotocol/sdk";

import type { PermissionModesByKind } from "./permissionModes.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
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
  readonly threadId: string;
  readonly agentId: string;
  readonly profileName: string;
  /** What the session runs with, fixed when it opens (agent-profiles.md AP-3). */
  readonly agentSetup: AgentSetupRecord;
  readonly skillServers: readonly string[];
  readonly connection: AcpAgentConnection;
  readonly acpSessionId: string;
  readonly workingFolder: WorkingFolder;
  /** The Run's box, the session's working folder (threads.md T-3c). */
  readonly workspace: WorkspaceBoundary;
  /** The profile's own workspace beside the box; `null` for the box only. */
  readonly namedFolder: WorkspaceBoundary | null;
  /** Its commands run in the harness's OS sandbox, confined to the box (T-3c). */
  readonly commandsSandboxed: boolean;
  /** As the agent last stated them, kept by the connection for the session's life (R3-3). */
  readonly configOptions: readonly SessionConfigOption[];
  readonly modes: SessionModeState | null;
  /** The agent's mode of each kind (TA-3), fixed when the session opens; `null` for an agent DMW carries no adapter for. */
  readonly permissionModes: PermissionModesByKind | null;
  /**
   * The agent's cumulative cost after the last turn: `undefined` before the first turn
   * (zero), `null` when it was not reported.
   */
  cumulativeCost: UsageCost | null | undefined;
  /** A turn runs in it; set through the registry's `startTurn` and `endTurn`. */
  busy: boolean;
}

/** A slot claimed for a new session's key, or a running API-key turn's: free once the idle sessions giving way to it have ended. */
interface SlotClaim {
  readonly ready: Promise<void>;
  readonly givingWay: readonly string[];
}

/**
 * The live ACP sessions and the PC's agent slots (connector.md CN-14). One adapter process
 * per session. A running API-key turn holds a slot it claimed and gives it back when it ends.
 * A closing session is no longer found, so no turn starts in it.
 */
export class AcpSessionRegistry implements SessionDirectory, AgentSlots {
  /** Every session with a process, the least recently used first: a session moves to the end when a turn in it ends. */
  private readonly sessions = new Map<string, AcpLiveSession>();
  /** Sessions being ended, each with its end. */
  private readonly closing = new Map<string, Promise<void>>();
  /** Slots claimed for new sessions' keys. */
  private readonly claims = new Map<string, SlotClaim>();

  /**
   * `limits`: `agents_at_once`, read at each check so the PC owner's change applies at once,
   * and `cancel_grace_seconds` for how long a closing adapter may take to answer
   * `session/close` before it is ended anyway (AUD-22). `mayEvict`: whether an idle session
   * may give way, as the server agreed to `agent_session_eviction/1`.
   */
  constructor(
    private readonly onSessionLost: SessionClosedListener,
    private readonly limits: ConnectorConfiguration["limits"],
    private readonly mayEvict: () => boolean,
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
      neverAsks: session.permissionModes !== null && currentModeOf(session.configOptions) === session.permissionModes.full_access,
      skillServers: session.skillServers,
      busy: session.busy,
    };
  }

  liveSessionKeys(): string[] {
    return [...this.sessions.keys()].filter((key) => !this.closing.has(key));
  }

  available(inUse: ReadonlySet<string>): boolean {
    return this.slotsHeld() - this.mayGiveWay(inUse).length < this.slotLimit();
  }

  free(): number | null {
    const limit = this.slotLimit();
    return limit === Number.POSITIVE_INFINITY ? null : Math.max(0, limit - this.slotsHeld());
  }

  fitLimit(inUse: ReadonlySet<string>): void {
    // What stays once the sessions already closing have ended: every claim holds a slot then.
    const staying = [...this.sessions.keys()].filter((key) => !this.closing.has(key)).length + this.claims.size;
    const over = staying - this.slotLimit();
    if (over <= 0) return;
    for (const idle of this.mayGiveWay(inUse).slice(0, over)) {
      // As for a new session (`claim`): the server stops continuing it at once (T-5).
      this.onSessionLost(idle.key, "evicted");
      void this.end(idle, { askToClose: true });
    }
  }

  claim(sessionKey: string, inUse: ReadonlySet<string>): void {
    // As many idle sessions give way as the slots over the limit, the least recently used first:
    // one, or more after the PC owner lowered the limit.
    const over = this.slotsHeld() + 1 - this.slotLimit();
    const givingWay = over > 0 ? this.mayGiveWay(inUse).slice(0, over) : [];
    if (givingWay.length < over) throw new Error("No agent slot can be claimed.");
    // The server stops continuing them at once; their Threads' next turns start fresh (T-5).
    for (const idle of givingWay) this.onSessionLost(idle.key, "evicted");
    const ended = Promise.all(givingWay.map((idle) => this.end(idle, { askToClose: true })));
    this.claims.set(sessionKey, { ready: ended.then(() => undefined), givingWay: givingWay.map((idle) => idle.key) });
  }

  release(sessionKey: string): void {
    this.claims.delete(sessionKey);
  }

  givingWay(sessionKey: string): Promise<void> | null {
    const claim = this.claims.get(sessionKey);
    return claim === undefined || claim.givingWay.length === 0 ? null : claim.ready;
  }

  /**
   * The end of every session of `threadId` and `agentId` still closing, each bounded (`end`): a new one waits for it,
   * since a Thread and agent hold one working folder at a time (workingFolders.ts), and the server asks a fresh
   * session right after it asked this PC to close the old one (threads.md T-5).
   */
  closingOf(threadId: string, agentId: string): Promise<void> {
    const ends = [...this.sessions.values()].flatMap((session) => {
      const end = this.closing.get(session.key);
      return end !== undefined && session.threadId === threadId && session.agentId === agentId ? [end] : [];
    });
    return Promise.all(ends).then(() => undefined);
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

  /**
   * Every adapter until it has ended, closing ones too, and every claim none of whose giving-way
   * adapters still runs: until then its slot is theirs, so a claim given back early leaves them counted.
   */
  private slotsHeld(): number {
    const claimsHeld = [...this.claims.values()].filter((claim) => !claim.givingWay.some((key) => this.sessions.has(key))).length;
    return this.sessions.size + claimsHeld;
  }

  private slotLimit(): number {
    const setting = this.limits.agents_at_once;
    return setting === "unlimited" ? Number.POSITIVE_INFINITY : setting;
  }

  /** The idle sessions that may give way, the least recently used first; none while eviction is not agreed. */
  private mayGiveWay(inUse: ReadonlySet<string>): AcpLiveSession[] {
    if (!this.mayEvict()) return [];
    return [...this.sessions.values()].filter((session) => !session.busy && !inUse.has(session.key) && !this.closing.has(session.key));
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
          await withTimeout(session.connection.closeSession(session.acpSessionId), this.limits.cancel_grace_seconds * 1000, () => new Error("The agent did not answer session/close.")).catch(() => undefined);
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
    await releaseWorkingFolder(session.workingFolder);
  }
}
