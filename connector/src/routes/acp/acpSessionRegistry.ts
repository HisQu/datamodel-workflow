import type { SessionConfigOption, SessionModeState } from "@agentclientprotocol/sdk";

import type { AgentSetupRecord, UsageCost } from "../../protocol/messages.js";
import { releaseWorkingFolder, type WorkingFolder } from "../../workspaces/workingFolders.js";
import type { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";
import type { LiveSessionSummary, SessionClosedListener, SessionDirectory } from "../sessionDirectory.js";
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
  busy: boolean;
}

export class AcpSessionRegistry implements SessionDirectory {
  private readonly sessions = new Map<string, AcpLiveSession>();
  private readonly closing = new Set<string>();

  constructor(private readonly onSessionLost: SessionClosedListener) {}

  get processCount(): number {
    return this.sessions.size;
  }

  get(sessionKey: string): AcpLiveSession | undefined {
    return this.sessions.get(sessionKey);
  }

  /** Registers a session; if its adapter exits by itself, the server is told it is lost. */
  add(session: AcpLiveSession): void {
    this.sessions.set(session.key, session);
    void session.connection.exited().then(() => {
      if (this.closing.has(session.key) || this.sessions.get(session.key) !== session) return;
      void this.forget(session);
      this.onSessionLost(session.key, "agent_exited");
    });
  }

  find(sessionKey: string): LiveSessionSummary | undefined {
    const session = this.sessions.get(sessionKey);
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
    return [...this.sessions.keys()];
  }

  /** Closes a session the connector or server no longer needs; no notification is sent. */
  async close(sessionKey: string): Promise<boolean> {
    const session = this.sessions.get(sessionKey);
    if (session === undefined) return false;
    this.closing.add(sessionKey);
    try {
      await session.connection.closeSession(session.acpSessionId).catch(() => undefined);
      await session.connection.terminate();
    } finally {
      await this.forget(session);
      this.closing.delete(sessionKey);
    }
    return true;
  }

  /** After a kill or a crash during a turn: the session is gone and the server is told. */
  async discardLost(sessionKey: string): Promise<void> {
    const session = this.sessions.get(sessionKey);
    if (session === undefined) return;
    this.closing.add(sessionKey);
    try {
      await session.connection.terminate();
    } finally {
      await this.forget(session);
      this.closing.delete(sessionKey);
    }
    this.onSessionLost(sessionKey, "agent_exited");
  }

  async closeAll(): Promise<void> {
    await Promise.all(this.liveSessionKeys().map((key) => this.close(key)));
  }

  private async forget(session: AcpLiveSession): Promise<void> {
    this.sessions.delete(session.key);
    await releaseWorkingFolder(session.workingFolder);
  }
}
