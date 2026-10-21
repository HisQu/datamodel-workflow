import fs from "node:fs";
import path from "node:path";

import type { WorkspaceChanged, WorkspaceMount } from "../../protocol/messages.js";
import { readJsonFile, writeJsonFileAtomically } from "../../storage/atomicJsonFile.js";
import { GitFailedError, type GitCli } from "./gitCli.js";

/** Never saved to the server, whatever the user keeps in the folder (SC-3). */
const localOnlyPatterns = [".env", ".env.*", "*.pem", "*.key", "node_modules/", ".venv/", "__pycache__/", ".dmw-cache/"] as const;
const workBranch = "work";
const userTracking = "refs/remotes/origin/user";
const mainTracking = "refs/remotes/origin/main";

export type SaveOutcome = "unchanged" | "saved" | "diverged";
export type ReconcileOutcome = "merged" | "conflict" | "nothing";

/** What a mount looks like on this PC. */
export interface MountHold {
  /** The folder name below `sources/`, kept so an unmounted source can still be removed. */
  readonly name: string;
  readonly commit: string;
  readonly selection: readonly string[];
}

/** Persisted beside the workspace folder: what this PC holds and what it was last told. */
export interface HostedWorkspaceState {
  readonly descriptor: WorkspaceChanged | null;
  /** Source ID → the commit and paths this PC has checked out. */
  readonly held: Readonly<Record<string, MountHold>>;
  /** Set when the user's branch moved elsewhere: this PC saves to its device branch. */
  readonly diverged: { readonly deviceBranch: string; readonly remoteHead: string | null } | null;
  readonly savedHead: string | null;
}

export interface MountStatus {
  readonly name: string;
  readonly pinned: string | null;
  readonly held: string | null;
  readonly updateAvailable: boolean;
  readonly selected: number;
}

export interface WorkspaceStatus {
  readonly projectId: string;
  readonly diverged: boolean;
  readonly mounts: readonly MountStatus[];
}

const emptyState: HostedWorkspaceState = { descriptor: null, held: {}, diverged: null, savedHead: null };

/**
 * One project's hosted workspace on this PC: the user's work in `work/`, and below
 * `sources/` the paths selected from mounted sources, each at its pinned commit.
 * Frozen source bodies are not cloned: a mount with no selection holds nothing, and a
 * selected one fetches the pinned commit without trees or blobs and then only what its
 * sparse checkout needs (SC-5, SC-6).
 */
export class HostedWorkspace {
  private state: HostedWorkspaceState;

  constructor(
    private readonly folder: string,
    private readonly git: GitCli,
    private readonly remoteUrl: (clonePath: string) => string,
  ) {
    this.state = this.readState();
  }

  get workFolder(): string {
    return path.join(this.folder, "work");
  }

  get descriptor(): WorkspaceChanged | null {
    return this.state.descriptor;
  }

  status(): WorkspaceStatus {
    const descriptor = this.state.descriptor;
    return {
      projectId: descriptor?.project_id ?? "",
      diverged: this.state.diverged !== null,
      mounts: (descriptor?.mounts ?? []).map((mount) => ({
        name: mount.name,
        pinned: mount.pinned,
        held: this.state.held[mount.source_id]?.commit ?? null,
        updateAvailable: mount.update_available,
        selected: mount.selection.length,
      })),
    };
  }

  /** Takes the server's description and makes `work/` exist on the user's branch. */
  async open(change: WorkspaceChanged): Promise<void> {
    this.setState({ ...this.state, descriptor: change });
    await this.ensureWork(change);
  }

  /** Commits what changed in `work/` and saves it to the server (autosave). */
  async save(): Promise<SaveOutcome> {
    const change = this.requireDescriptor();
    if (!fs.existsSync(path.join(this.workFolder, ".git"))) return "unchanged";
    await this.git.run(this.workFolder, ["add", "-A"]);
    const pending = await this.git.run(this.workFolder, ["status", "--porcelain"]);
    if (pending.stdout.trim() !== "") await this.git.run(this.workFolder, ["commit", "-q", "-m", "Autosave"]);
    const head = await this.head();
    if (head === null || head === this.state.savedHead) return "unchanged";
    const token = change.git_token;
    const destination = this.state.diverged === null ? change.user_branch : this.state.diverged.deviceBranch;
    const pushed = await this.git.run(
      this.workFolder,
      ["push", "-q", "origin", `${workBranch}:refs/heads/${destination}`, ...(this.state.diverged === null ? [] : ["--force"])],
      { token, allowFailure: true },
    );
    if (pushed.code === 0) {
      this.setState({ ...this.state, savedHead: head });
      return this.state.diverged === null ? "saved" : "diverged";
    }
    if (!/rejected|non-fast-forward|fetch first/u.test(pushed.stderr)) throw new GitFailedError(["push"], pushed);
    // Another PC saved to the user's branch first: keep this PC's work on its own branch.
    await this.git.run(this.workFolder, ["push", "-q", "--force", "origin", `${workBranch}:refs/heads/${change.device_branch}`], { token });
    const remoteHead = await this.fetchUserBranch(change);
    this.setState({
      ...this.state,
      savedHead: head,
      diverged: { deviceBranch: change.device_branch, remoteHead },
    });
    return "diverged";
  }

  /** After a divergence: merge the user's branch in; on success save and go back to it. */
  async reconcile(): Promise<ReconcileOutcome> {
    const change = this.requireDescriptor();
    if (this.state.diverged === null) return "nothing";
    await this.fetchUserBranch(change);
    const merged = await this.git.run(this.workFolder, ["merge", "--no-edit", userTracking], { allowFailure: true });
    if (merged.code !== 0) {
      await this.git.run(this.workFolder, ["merge", "--abort"], { allowFailure: true });
      return "conflict";
    }
    await this.git.run(this.workFolder, ["push", "-q", "origin", `${workBranch}:refs/heads/${change.user_branch}`], { token: change.git_token });
    this.setState({ ...this.state, diverged: null, savedHead: await this.head() });
    return "merged";
  }

  /**
   * Makes every mount match the server: selected paths at the pinned commit. `mayMove`
   * is asked before each checkout is changed; a running turn answers no and the mount
   * stays at the commit it holds (a turn's inputs never move under it).
   */
  async materialiseMounts(mayMove: () => boolean): Promise<void> {
    const change = this.requireDescriptor();
    for (const mount of change.mounts) {
      if (!mayMove()) return;
      await this.materialise(change, mount);
    }
    const names = new Set(change.mounts.map((mount) => mount.source_id));
    for (const sourceId of Object.keys(this.state.held)) {
      const hold = this.state.held[sourceId];
      if (!names.has(sourceId) && hold !== undefined) this.release(sourceId, path.join(this.folder, "sources", hold.name));
    }
  }

  private async materialise(change: WorkspaceChanged, mount: WorkspaceMount): Promise<void> {
    const target = path.join(this.folder, "sources", mount.name);
    const held = this.state.held[mount.source_id];
    if (mount.pinned === null || mount.selection.length === 0) {
      if (held !== undefined) this.release(mount.source_id, target);
      return;
    }
    if (held?.commit === mount.pinned && sameSelection(held.selection, mount.selection)) return;
    const first = !fs.existsSync(path.join(target, ".git"));
    if (first) {
      fs.mkdirSync(target, { recursive: true });
      await this.git.run(target, ["init", "-q"]);
      await this.git.run(target, ["remote", "add", "origin", this.remoteUrl(`/git/${mount.source_id}.git`)]);
      await this.git.run(target, ["config", "extensions.partialClone", "origin"]);
      await this.git.run(target, ["config", "remote.origin.promisor", "true"]);
      await this.git.run(target, ["config", "remote.origin.partialclonefilter", "tree:0"]);
    }
    await this.git.run(target, ["sparse-checkout", "set", "--no-cone", ...mount.selection.map((selected) => `/${selected}`)]);
    await this.git.run(target, ["fetch", "-q", "--depth=1", "--filter=tree:0", "origin", mount.pinned], { token: change.git_token });
    await this.git.run(target, ["checkout", "-q", "--detach", "-f", mount.pinned], { token: change.git_token });
    this.setState({
      ...this.state,
      held: { ...this.state.held, [mount.source_id]: { name: mount.name, commit: mount.pinned, selection: [...mount.selection] } },
    });
  }

  private release(sourceId: string, target: string): void {
    fs.rmSync(target, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    const { [sourceId]: _released, ...rest } = this.state.held;
    this.setState({ ...this.state, held: rest });
  }

  private async ensureWork(change: WorkspaceChanged): Promise<void> {
    const work = this.workFolder;
    if (!fs.existsSync(path.join(work, ".git"))) {
      fs.mkdirSync(work, { recursive: true });
      await this.git.run(work, ["init", "-q", `--initial-branch=${workBranch}`]);
      await this.git.run(work, ["remote", "add", "origin", this.remoteUrl(change.clone_path)]);
      const exclude = path.join(work, ".git", "info", "exclude");
      fs.mkdirSync(path.dirname(exclude), { recursive: true });
      fs.appendFileSync(exclude, `${localOnlyPatterns.join("\n")}\n`);
    }
    await this.git.run(work, ["remote", "set-url", "origin", this.remoteUrl(change.clone_path)]);
    const userHead = await this.fetchUserBranch(change);
    const mainHead = await this.fetchRef(change, "main", mainTracking);
    if ((await this.head()) !== null) return;
    const start = userHead !== null ? userTracking : mainHead !== null ? mainTracking : null;
    if (start === null) return;
    await this.git.run(work, ["checkout", "-q", "-B", workBranch, start]);
    this.setState({ ...this.state, savedHead: await this.head() });
  }

  private fetchUserBranch(change: WorkspaceChanged): Promise<string | null> {
    return this.fetchRef(change, change.user_branch, userTracking);
  }

  private async fetchRef(change: WorkspaceChanged, branch: string, tracking: string): Promise<string | null> {
    const fetched = await this.git.run(this.workFolder, ["fetch", "-q", "origin", `+refs/heads/${branch}:${tracking}`], {
      token: change.git_token,
      allowFailure: true,
    });
    if (fetched.code !== 0 && !/couldn't find remote ref/u.test(fetched.stderr)) throw new GitFailedError(["fetch"], fetched);
    const found = await this.git.run(this.workFolder, ["rev-parse", "--verify", "-q", tracking], { allowFailure: true });
    return found.code === 0 ? found.stdout.trim() : null;
  }

  private async head(): Promise<string | null> {
    const result = await this.git.run(this.workFolder, ["rev-parse", "--verify", "-q", "HEAD"], { allowFailure: true });
    return result.code === 0 ? result.stdout.trim() : null;
  }

  private requireDescriptor(): WorkspaceChanged {
    if (this.state.descriptor === null) throw new Error("The server has not described this workspace yet.");
    return this.state.descriptor;
  }

  private statePath(): string {
    return path.join(this.folder, "state.json");
  }

  private readState(): HostedWorkspaceState {
    const stored = readJsonFile(this.statePath()) as HostedWorkspaceState | undefined;
    return stored === undefined ? emptyState : stored;
  }

  private setState(next: HostedWorkspaceState): void {
    this.state = next;
    // The token is kept in memory only; the server sends a fresh one after every connect.
    const stored = next.descriptor === null ? next : { ...next, descriptor: { ...next.descriptor, git_token: "" } };
    writeJsonFileAtomically(this.statePath(), stored);
  }
}

function sameSelection(left: readonly string[], right: readonly string[]): boolean {
  return left.length === right.length && left.every((path_, index) => path_ === right[index]);
}
