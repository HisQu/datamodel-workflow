import path from "node:path";

import type { Logger } from "../../logging/logger.js";
import type { WorkspaceChanged, WorkspaceSourceMoved } from "../../protocol/messages.js";
import { GitCli } from "./gitCli.js";
import { HostedWorkspace, type WorkspaceStatus } from "./hostedWorkspace.js";

export interface WorkspaceManagerOptions {
  readonly dataDirectory: string;
  /** Where the server is, to turn `/git/<id>.git` into a URL. */
  readonly serverUrl: string;
  readonly logger: Logger;
  /** Turns running now. Nothing a turn reads moves while this is above zero. */
  readonly turnsRunning: () => number;
  readonly git?: GitCli;
  readonly autosaveMilliseconds?: number;
  readonly tickMilliseconds?: number;
}

const defaultAutosaveMilliseconds = 60_000;
const defaultTickMilliseconds = 2_000;

/**
 * The hosted workspaces of this PC (M3-11, built provisionally, awaiting acceptance of
 * ADR-0022). The server describes a project's workspace with `workspace.changed`; this
 * keeps `work/` on the user's branch, saves it (autosave: when a turn ended and on a
 * timer, a fast-forward push; a PC that diverged saves to its device branch) and holds the
 * selected paths of each mounted source at its pinned commit.
 *
 * A change that arrives while a turn runs waits: the next quiet tick applies it.
 */
export class WorkspaceManager {
  private readonly workspaces = new Map<string, HostedWorkspace>();
  private readonly pending = new Map<string, WorkspaceChanged>();
  private readonly queues = new Map<string, Promise<void>>();
  private readonly git: GitCli;
  private lastAutosave = 0;
  private timer: NodeJS.Timeout | null = null;

  constructor(private readonly options: WorkspaceManagerOptions) {
    this.git = options.git ?? new GitCli();
  }

  /** `workspace.changed`: apply now, or after the running turns. */
  handleChanged(change: WorkspaceChanged): void {
    this.pending.set(change.project_id, change);
    if (this.options.turnsRunning() === 0) this.flush();
  }

  /** `workspace.source_moved`: the matching `workspace.changed` carries the new pin. */
  handleSourceMoved(move: WorkspaceSourceMoved): void {
    this.options.logger.log("info", "workspace_source_moved", { workspace_id: move.workspace_id, policy: move.policy });
  }

  /** Starts the quiet-time loop; returns what stops it. */
  start(): () => void {
    this.timer = setInterval(() => { void this.tick(); }, this.options.tickMilliseconds ?? defaultTickMilliseconds);
    return () => { if (this.timer !== null) clearInterval(this.timer); this.timer = null; };
  }

  /** Applies waiting changes and autosaves if due, when no turn runs. Resolves when done. */
  async tick(now: number = Date.now()): Promise<void> {
    if (this.options.turnsRunning() > 0) return;
    this.flush();
    if (now - this.lastAutosave >= (this.options.autosaveMilliseconds ?? defaultAutosaveMilliseconds)) {
      this.lastAutosave = now;
      await this.saveAll();
    }
    await Promise.all([...this.queues.values()]);
  }

  /** Saves every workspace's work now (for a test, a command, or the end of a turn). */
  async saveAll(): Promise<void> {
    for (const [projectId, workspace] of this.workspaces) {
      await this.enqueue(projectId, async () => {
        const outcome = await workspace.save();
        if (outcome !== "unchanged") this.options.logger.log("info", "workspace_saved", { project_id: projectId, outcome });
      });
    }
  }

  async idle(): Promise<void> {
    await Promise.all([...this.queues.values()]);
  }

  workspace(projectId: string): HostedWorkspace | undefined {
    return this.workspaces.get(projectId);
  }

  statuses(): readonly WorkspaceStatus[] {
    return [...this.workspaces.values()].map((workspace) => workspace.status());
  }

  private flush(): void {
    for (const [projectId, change] of [...this.pending]) {
      this.pending.delete(projectId);
      void this.enqueue(projectId, () => this.apply(projectId, change));
    }
  }

  private async apply(projectId: string, change: WorkspaceChanged): Promise<void> {
    let workspace = this.workspaces.get(projectId);
    if (workspace === undefined) {
      const folder = path.join(this.options.dataDirectory, "hosted-workspaces", projectId);
      workspace = new HostedWorkspace(folder, this.git, (clonePath) => `${this.options.serverUrl}${clonePath}`);
      this.workspaces.set(projectId, workspace);
    }
    await workspace.open(change);
    await workspace.materialiseMounts(() => this.options.turnsRunning() === 0);
    this.options.logger.log("info", "workspace_applied", { project_id: projectId, revision: change.revision });
  }

  private enqueue(projectId: string, task: () => Promise<void>): Promise<void> {
    const previous = this.queues.get(projectId) ?? Promise.resolve();
    const next = previous
      .then(task)
      .catch((error: unknown) => {
        this.options.logger.log("error", "workspace_sync_failed", {
          project_id: projectId,
          detail: error instanceof Error ? error.message : "unknown",
        });
      });
    this.queues.set(projectId, next);
    return next;
  }
}
