import fs from "node:fs";

import type { GtaConfiguration } from "../config/generated/connectorConfiguration.js";
import type { Logger } from "../logging/logger.js";
import { childEnvironment } from "../childProcess/environment.js";
import { killProcessTree, spawnProcessTree, waitForExit, type PipedChildProcess } from "../childProcess/processTree.js";
import { backoffDelayMilliseconds } from "../timing/backoff.js";
import { withTimeout } from "../timing/timeouts.js";
import { ToolSetupFailure } from "../tools/python/pythonEnvironments.js";
import { StateMachine } from "../stateMachine/stateMachine.js";
import {
  gtaContractVersion,
  type GtaCompletionEvent,
  type GtaCompletionRequest,
  type GtaCompletionResponse,
  type GtaInitializeResult,
  type GtaModelFacts,
  type GtaRouteCapabilities,
  type GtaRouteConfig,
  type GtaRouteStatus,
} from "./gtaContract.js";
import type { RoutesStatusResultResult } from "./generated/routesStatusResult.js";
import type { GtaInstaller } from "./gtaInstallation.js";
import { JsonRpcConnection } from "./jsonRpcConnection.js";

/**
 * The sidecar's lifecycle (ADR-0020):
 *
 * - stopped: not started yet, or stopped with the connector.
 * - starting: installing GTA if needed, starting `gta serve --stdio`, calling `initialize`.
 * - ready: answering requests.
 * - failed: the last start failed; the next use tries again once its back-off has passed.
 * - restarting: it exited while ready; it starts again after a back-off.
 * - stopping: `shutdown` sent; waiting for it to exit.
 */
export type GtaSidecarState = "stopped" | "starting" | "ready" | "failed" | "restarting" | "stopping";

export const gtaSidecarStateMachine = new StateMachine<GtaSidecarState>("GTA sidecar", {
  stopped: ["starting", "stopping"],
  starting: ["ready", "failed", "stopping"],
  ready: ["restarting", "stopping"],
  failed: ["starting", "stopping"],
  restarting: ["starting", "stopping"],
  stopping: ["stopped"],
});

/** What ran a turn or found a fact: GTA's version and commit, the contract and the environment. */
export interface GtaIdentity {
  readonly version: string | null;
  readonly revision: string | null;
  readonly contract_version: string;
  readonly environment_digest: string;
}

/** GTA cannot be used now: it failed to install or start, or the connector is stopping. */
export class GtaUnavailableError extends Error {}

/** A start failure's own text for the PC's log: uv's words behind a setup failure, the system's behind a spawn error. */
function ownTextOf(error: unknown): string {
  if (error instanceof ToolSetupFailure) return `${error.message} uv: ${error.uvMessage}`;
  if (error instanceof Error) return error.cause instanceof Error ? `${error.message} ${error.cause.message}` : error.message;
  return String(error);
}

/** A cancelled completion is never retried, even if GTA did not acknowledge it. */
export class GtaCancelledError extends Error {}

export interface GtaSidecarDependencies {
  readonly gta: GtaConfiguration;
  readonly cacheDirectory: string;
  readonly install: GtaInstaller;
  /** The routes with their current keys from the keychain, read again now and then (`routeRecheckMilliseconds`). */
  readonly routes: () => Promise<GtaRouteConfig[]>;
  readonly connectorVersion: string;
  readonly logger: Logger;
  readonly cancellationGraceMilliseconds?: number;
}

interface Running {
  readonly child: PipedChildProcess;
  readonly connection: JsonRpcConnection;
  readonly identity: GtaIdentity;
  /** The event listener of each running `completion.stream`, by request ID. */
  readonly streams: Map<number | string, (event: GtaCompletionEvent) => void>;
  routeSync: Promise<void>;
  routesSignature: string;
  routesReadAt: number;
  /** The key generation the routes were read at; an older one is read again at once. */
  routesKeyGeneration: number;
}

/** How long a stopping GTA may take to exit by itself before it is killed. */
const exitGraceMilliseconds = 5000;

/**
 * How old the routes GTA was initialized with may be before a call reads the keychain again,
 * so a key stored or removed in another terminal is used within this time, while a turn's
 * many calls do not each read every key.
 */
const routeRecheckMilliseconds = 10_000;

/**
 * The pinned GTA as a local sidecar: `gta serve --stdio`, JSON-RPC 2.0 over
 * newline-delimited JSON (ADR-0020). It starts on first use, stays alive, starts again
 * with a back-off after a crash, and stops with the connector. Keys reach it in
 * `initialize` only, and stay in its memory; it writes nothing but protocol lines.
 */
export class GtaSidecar {
  private current: GtaSidecarState = "stopped";
  /** Bumped by `keysChanged`; routes read at an older generation are read again. */
  private keyGeneration = 0;
  private running: Running | null = null;
  private starting: Promise<Running> | null = null;
  private failedStarts = 0;
  /** The last start's failure, while in `failed`: reported again until `retryAt`. */
  private failure: { readonly message: string; readonly retryAt: number } | null = null;
  private restartTimer: NodeJS.Timeout | null = null;
  private readonly retiring = new Set<Promise<void>>();
  private lastIdentity: GtaIdentity | null = null;
  private readonly shutdown = new AbortController();
  private readonly stateListeners: ((state: GtaSidecarState) => void)[] = [];

  constructor(private readonly dependencies: GtaSidecarDependencies) {}

  get state(): GtaSidecarState {
    return this.current;
  }

  /** `null` until GTA has started once; afterwards the last one that ran. */
  get identity(): GtaIdentity | null {
    return this.lastIdentity;
  }

  /** The running GTA's process, for diagnostics; `null` when none runs. */
  get processId(): number | null {
    return this.running?.child.pid ?? null;
  }

  /**
   * A key was stored or replaced: the next request reads the routes and their keys again, at
   * once. A counter, not a timestamp, so a route read already under way can't clear it.
   */
  keysChanged(): void {
    this.keyGeneration += 1;
  }

  onStateChange(listener: (state: GtaSidecarState) => void): void {
    this.stateListeners.push(listener);
  }

  async routesStatus(): Promise<readonly GtaRouteStatus[]> {
    const result = (await this.call("routes.status", {})) as RoutesStatusResultResult;
    return result.routes.flatMap((entry) => entry.status ?? []);
  }

  async discover(routeId: string, force: boolean): Promise<GtaRouteCapabilities> {
    return (await this.call("capabilities.discover", { route_id: routeId, force })) as GtaRouteCapabilities;
  }

  /** One small request with a dummy tool, unless GTA has the answer cached. */
  async probe(routeId: string, model: string, force: boolean): Promise<GtaModelFacts> {
    return (await this.call("capabilities.probe", { route_id: routeId, model, force })) as GtaModelFacts;
  }

  /**
   * One completion; `onEvent` gets every `completion.event` before the response. Aborting
   * `signal` sends `completion.cancel`; an unresponsive GTA is retired after a grace period.
   */
  async stream(
    routeId: string,
    request: GtaCompletionRequest,
    onEvent: (event: GtaCompletionEvent) => void,
    signal: AbortSignal,
  ): Promise<GtaCompletionResponse> {
    const running = await this.ready();
    const call = running.connection.request("completion.stream", { route_id: routeId, request });
    running.streams.set(call.id, onEvent);
    let timer: NodeJS.Timeout | undefined;
    let removeCancel = (): void => undefined;
    const cancelled = new Promise<never>((_resolve, reject) => {
      const cancel = (): void => {
        void running.connection.request("completion.cancel", { request_id: call.id }).result.catch(() => undefined);
        timer = setTimeout(() => {
          reject(new GtaCancelledError("GTA completion cancelled."));
          this.exited(running, null);
          const retired = killProcessTree(running.child).catch(() => undefined).finally(() => { this.retiring.delete(retired); });
          this.retiring.add(retired);
        }, this.dependencies.cancellationGraceMilliseconds ?? 1000);
      };
      signal.addEventListener("abort", cancel, { once: true });
      removeCancel = () => { signal.removeEventListener("abort", cancel); };
      if (signal.aborted) cancel();
    });
    try {
      const answer = await Promise.race([call.result, cancelled]);
      if (signal.aborted) throw new GtaCancelledError("GTA completion cancelled.");
      return (answer as { response: GtaCompletionResponse }).response;
    } catch (error) {
      if (signal.aborted) throw new GtaCancelledError("GTA completion cancelled.");
      throw error;
    } finally {
      removeCancel();
      clearTimeout(timer);
      running.streams.delete(call.id);
    }
  }

  /** Stops GTA for good: `shutdown`, then its exit, killed after a grace period. */
  async stop(): Promise<void> {
    if (this.current === "stopping" || (this.current === "stopped" && this.shutdown.signal.aborted)) return;
    this.shutdown.abort();
    if (this.restartTimer !== null) clearTimeout(this.restartTimer);
    await this.starting?.catch(() => undefined);
    this.transition("stopping");
    const running = this.running;
    this.running = null;
    if (running !== null) {
      const exited = waitForExit(running.child);
      void running.connection.request("shutdown", {}).result.catch(() => undefined);
      running.child.stdin.end();
      await withTimeout(exited, exitGraceMilliseconds, () => new Error("GTA did not exit")).catch(() => killProcessTree(running.child));
      running.connection.close(new GtaUnavailableError("GTA stopped."));
    }
    await Promise.all(this.retiring);
    this.transition("stopped");
  }

  private async call(method: string, params: object): Promise<unknown> {
    const running = await this.ready();
    return withTimeout(running.connection.request(method, params).result, this.dependencies.gta.request_timeout_seconds * 1000, () => new GtaUnavailableError(`GTA did not answer ${method} in time.`));
  }

  /** A started GTA whose routes carry the current keys. */
  private async ready(): Promise<Running> {
    const running = await this.started();
    await this.syncRoutes(running);
    return running;
  }

  private async started(): Promise<Running> {
    if (this.shutdown.signal.aborted) throw new GtaUnavailableError("The connector is stopping.");
    if (this.current === "ready" && this.running !== null) return this.running;
    if (this.starting !== null) return this.starting;
    if (this.current === "failed" && this.failure !== null && Date.now() < this.failure.retryAt) throw new GtaUnavailableError(this.failure.message);
    if (this.restartTimer !== null) {
      clearTimeout(this.restartTimer);
      this.restartTimer = null;
    }
    this.starting = this.start().finally(() => { this.starting = null; });
    return this.starting;
  }

  private async start(): Promise<Running> {
    this.transition("starting");
    const { gta, logger } = this.dependencies;
    let child: PipedChildProcess | null = null;
    try {
      const installation = await this.dependencies.install(this.shutdown.signal);
      fs.mkdirSync(this.dependencies.cacheDirectory, { recursive: true });
      child = spawnProcessTree({
        command: installation.interpreter,
        args: ["-I", "-m", "gta", "serve", "--stdio", "--cache-dir", this.dependencies.cacheDirectory],
        cwd: this.dependencies.cacheDirectory,
        environment: childEnvironment({ kind: "gta_sidecar" }),
      });
      const started = child;
      const connection = new JsonRpcConnection(started.stdin, started.stdout, logger);
      started.stderr.resume();
      started.once("error", (error: NodeJS.ErrnoException) => { connection.close(new GtaUnavailableError(`GTA could not be started${error.code === undefined ? "" : ` (${error.code})`}.`, { cause: error })); });
      const keyGeneration = this.keyGeneration;
      const routes = await this.dependencies.routes();
      const initialized = (await withTimeout(
        connection.request("initialize", this.initializeParams(routes)).result,
        gta.start_timeout_seconds * 1000,
        () => new GtaUnavailableError("GTA did not finish initialize in time."),
      )) as GtaInitializeResult;
      const streams = new Map<number | string, (event: GtaCompletionEvent) => void>();
      connection.onNotification("completion.event", (params) => {
        const notification = params as { request_id: number | string; event: GtaCompletionEvent };
        streams.get(notification.request_id)?.(notification.event);
      });
      const running: Running = {
        child: started,
        connection,
        streams,
        identity: {
          version: initialized.gta_version,
          revision: initialized.gta_revision ?? null,
          contract_version: initialized.contract_version,
          environment_digest: installation.environmentDigest,
        },
        routeSync: Promise.resolve(),
        routesSignature: routesSignatureOf(routes),
        routesReadAt: Date.now(),
        routesKeyGeneration: keyGeneration,
      };
      started.once("exit", (code) => { this.exited(running, code); });
      this.running = running;
      this.lastIdentity = running.identity;
      this.failedStarts = 0;
      this.failure = null;
      this.transition("ready");
      logger.log("info", "gta_ready", { gta_version: running.identity.version, gta_revision: running.identity.revision, environment_digest: running.identity.environment_digest });
      return running;
    } catch (error) {
      if (child !== null) await killProcessTree(child);
      // A Run and the PC's page are told DMW's words; another program's text (uv's, the system's) stays in the log.
      const dmwWords = error instanceof GtaUnavailableError || error instanceof ToolSetupFailure;
      const message = dmwWords ? `GTA could not be started: ${error.message}` : "GTA could not be started on this PC; the connector's log says why.";
      this.failure = { message, retryAt: Date.now() + this.nextBackoffMilliseconds() };
      if (!this.shutdown.signal.aborted) this.transition("failed");
      logger.log("warn", "gta_start_failed", { failed_starts: this.failedStarts, detail: ownTextOf(error) });
      throw new GtaUnavailableError(message);
    }
  }

  /** GTA exited by itself: every waiting call fails, and it starts again after a back-off. */
  private exited(running: Running, code: number | null): void {
    running.connection.close(new GtaUnavailableError("GTA exited."));
    if (this.running !== running || this.current !== "ready") return;
    this.running = null;
    this.transition("restarting");
    const delay = this.nextBackoffMilliseconds();
    this.dependencies.logger.log("warn", "gta_exited", { exit_code: code, restart_in_milliseconds: delay });
    this.restartTimer = setTimeout(() => {
      this.restartTimer = null;
      this.started().catch(() => undefined);
    }, delay);
    this.restartTimer.unref();
  }

  /** The wait before the next start, growing with each failure in a row. */
  private nextBackoffMilliseconds(): number {
    const { gta } = this.dependencies;
    const delay = backoffDelayMilliseconds(this.failedStarts, gta.restart_initial_delay_milliseconds, gta.restart_maximum_delay_milliseconds);
    this.failedStarts += 1;
    return delay;
  }

  private initializeParams(routes: readonly GtaRouteConfig[]): object {
    return { contract_version: gtaContractVersion, client: { name: "dmw-connector", version: this.dependencies.connectorVersion }, routes };
  }

  /** Initializes GTA again when a route or its key changed since the routes were last read. */
  private syncRoutes(running: Running): Promise<void> {
    const fresh = () => Date.now() - running.routesReadAt < routeRecheckMilliseconds && running.routesKeyGeneration === this.keyGeneration;
    if (fresh()) return running.routeSync;
    running.routeSync = running.routeSync.catch(() => undefined).then(async () => {
      if (this.running !== running) throw new GtaUnavailableError("GTA restarted during route refresh.");
      if (fresh()) return;
      const keyGeneration = this.keyGeneration;
      const signature = await withTimeout(
        this.refreshRoutes(running),
        this.dependencies.gta.request_timeout_seconds * 1000,
        () => new GtaUnavailableError("GTA did not finish route refresh in time."),
      );
      if (this.running !== running) throw new GtaUnavailableError("GTA restarted during route refresh.");
      running.routesSignature = signature;
      running.routesReadAt = Date.now();
      // The generation this read began at: a key stored meanwhile is read at the next call.
      running.routesKeyGeneration = keyGeneration;
    });
    return running.routeSync;
  }

  /** Returns a candidate signature; a timed-out refresh cannot publish freshness later. */
  private async refreshRoutes(running: Running): Promise<string> {
    const routes = await this.dependencies.routes();
    const signature = routesSignatureOf(routes);
    if (signature !== running.routesSignature) {
      await running.connection.request("initialize", this.initializeParams(routes)).result;
    }
    return signature;
  }

  private transition(next: GtaSidecarState): void {
    this.current = gtaSidecarStateMachine.assertTransition(this.current, next);
    for (const listener of this.stateListeners) listener(next);
  }
}

/** Routes compared without their keys: the fingerprint changes with the key. */
function routesSignatureOf(routes: readonly GtaRouteConfig[]): string {
  return JSON.stringify(routes.map(({ credentials: _credentials, ...route }) => route));
}
