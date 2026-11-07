// The one place that knows the ACP SDK's connection API (NFR-12).
import { Readable, Writable } from "node:stream";

import {
  client as acpClient,
  methods,
  ndJsonStream,
  PROTOCOL_VERSION,
  type ClientConnection,
  type ContentBlock,
  type CreateElicitationResponse,
  type InitializeResponse,
  type LoadSessionRequest,
  type NewSessionRequest,
  type NewSessionResponse,
  type PromptResponse,
  type RequestPermissionRequest,
  type RequestPermissionResponse,
  type SessionConfigOption,
  type SessionNotification,
} from "@agentclientprotocol/sdk";

import { hasExited, killProcessTree, spawnProcessTree, waitForExit, type PipedChildProcess, type ProcessLaunch } from "../../childProcess/processTree.js";
import { withTimeout } from "../../timing/timeouts.js";
import { authStatusReportOf, type AuthStatusReport } from "./agentAccount/accountStatus.js";

/**
 * How the agent reopens a session of its own, as its `initialize` says (ACP): `resume`
 * without replaying the history, else `load`, which replays it as updates that no turn
 * handler receives; `null` when it offers neither.
 */
export type SessionReopening = "resume" | "load" | null;

/** What reopening a session gives, as `session/new` does apart from the ID. */
export interface ReopenedSession {
  readonly configOptions: readonly SessionConfigOption[];
  readonly modes: NewSessionResponse["modes"];
}

export interface SessionHandlers {
  onUpdate(notification: SessionNotification): void;
  onPermissionRequest(request: RequestPermissionRequest, signal: AbortSignal): Promise<RequestPermissionResponse>;
}

const clientInformation = { name: "dmw-connector", title: "DMW connector" } as const;

/**
 * The `authStatus` extension: an agent that announces it in `initialize`
 * (`agentCapabilities._meta.authStatus`) pushes which login it uses on this notification, and
 * `kind: "none"` when it knows it has none. Claude's adapter opens sessions while signed out
 * and refuses only the turn, so this is its one answer before a turn.
 */
const AUTH_STATUS_UPDATE = "_auth/status_update";

/**
 * Where the agent's URL elicitations go (ACP `elicitation/create`, mode `url`), such as Codex's
 * device-code sign-in: the address and the agent's message, until the person cancels it (`cancel`)
 * or the agent says it is complete (`elicitation/complete`). Only a connection that is given one
 * offers URL elicitation in `initialize`.
 */
export interface UrlElicitation {
  open(request: { readonly elicitationId: string; readonly url: string; readonly message: string }, signal: AbortSignal): Promise<"accept" | "decline" | "cancel">;
  complete(elicitationId: string): void;
}

/** The agent's latest login report, and who waits for the first one. */
class AuthStatusReports {
  report: AuthStatusReport | null = null;
  private readonly waiting = new Set<() => void>();

  receive(report: AuthStatusReport | null): void {
    if (report === null) return;
    this.report = report;
    for (const wake of this.waiting) wake();
    this.waiting.clear();
  }

  /** Resolves once a report arrived, or after `milliseconds` without one. */
  async first(milliseconds: number): Promise<void> {
    if (this.report !== null) return;
    await new Promise<void>((resolve) => {
      const timer = setTimeout(() => { this.waiting.delete(wake); resolve(); }, milliseconds);
      const wake = () => { clearTimeout(timer); resolve(); };
      this.waiting.add(wake);
    });
  }
}

/**
 * One adapter process and its ACP connection (one per session, so crashes stay contained,
 * CN-5). The connector offers no client file system and no terminal: the agent only gets
 * what it does itself, subject to the permission answers.
 */
export class AcpAgentConnection {
  private exitedFlag = false;

  private constructor(
    private readonly child: PipedChildProcess,
    private readonly connection: ClientConnection,
    readonly initializeResponse: InitializeResponse,
    /** Routes the agent's session updates and permission requests to the running turn. */
    private readonly handlersBySession: Map<string, SessionHandlers>,
    /**
     * Each session's config options as the agent last stated them in full: its `session/new`
     * and `setConfigOption` answers and every `config_option_update`, whether a turn is
     * attached or not (R3-3). The session's own, for its whole life.
     */
    private readonly configBySession: Map<string, readonly SessionConfigOption[]>,
    private readonly authStatus: AuthStatusReports,
  ) {
    void waitForExit(child).then(() => {
      this.exitedFlag = true;
      connection.close(new Error("The agent adapter exited."));
    });
  }

  /**
   * `signIn`: the connector can start the agent's own login program, so the agent may
   * announce `terminal` login methods (ACP `auth.terminal`); only signing in asks for that.
   * `elicitation`: where the agent's URL elicitations go; only then is URL elicitation offered.
   * `signal`: gives the start up; it rejects once the adapter's process tree has ended.
   */
  static async start(
    launch: ProcessLaunch,
    initializeTimeoutMilliseconds: number,
    connectorVersion: string,
    options: { readonly signIn?: boolean; readonly elicitation?: UrlElicitation; readonly signal?: AbortSignal } = {},
  ): Promise<AcpAgentConnection> {
    const { elicitation, signal } = options;
    const child = spawnProcessTree(launch);
    // Adapter diagnostics may echo prompts; they are drained, never logged.
    child.stderr.resume();
    const spawnFailure = new Promise<never>((_resolve, reject) => {
      child.once("error", (error) => { reject(error); });
    });
    let onAbort: (() => void) | undefined;
    const givenUp = new Promise<never>((_resolve, reject) => {
      onAbort = () => { reject(new Error("The agent's start was given up.")); };
      if (signal?.aborted === true) onAbort();
      else signal?.addEventListener("abort", onAbort, { once: true });
    });
    const handlersBySession = new Map<string, SessionHandlers>();
    const configBySession = new Map<string, readonly SessionConfigOption[]>();
    const authStatus = new AuthStatusReports();
    const stream = ndJsonStream(
      Writable.toWeb(child.stdin) as WritableStream<Uint8Array>,
      Readable.toWeb(child.stdout) as ReadableStream<Uint8Array>,
    );
    const connection = acpClient({ name: clientInformation.name })
      .onNotification(methods.client.session.update, (context) => {
        const { sessionId, update } = context.params;
        // Kept before any turn sees it: between turns no handler is attached.
        if (update.sessionUpdate === "config_option_update") configBySession.set(sessionId, update.configOptions);
        handlersBySession.get(sessionId)?.onUpdate(context.params);
      })
      .onRequest(methods.client.session.requestPermission, (context) => {
        const handlers = handlersBySession.get(context.params.sessionId);
        if (handlers === undefined) return { outcome: { outcome: "cancelled" } };
        return handlers.onPermissionRequest(context.params, context.signal);
      })
      .onNotification(AUTH_STATUS_UPDATE, authStatusReportOf, (context) => { authStatus.receive(context.params); })
      .onRequest(methods.client.elicitation.create, async (context): Promise<CreateElicitationResponse> => {
        const request = context.params;
        if (elicitation === undefined || request.mode !== "url" || typeof request.url !== "string" || typeof request.elicitationId !== "string") return { action: "decline" };
        return { action: await elicitation.open({ elicitationId: request.elicitationId, url: request.url, message: request.message }, context.signal) };
      })
      .onNotification(methods.client.elicitation.complete, (context) => { elicitation?.complete(context.params.elicitationId); })
      .connect(stream);
    try {
      const initializeResponse = await withTimeout(
        Promise.race([
          connection.agent.request(methods.agent.initialize, {
            protocolVersion: PROTOCOL_VERSION,
            clientCapabilities: {
              fs: { readTextFile: false, writeTextFile: false },
              terminal: false,
              ...(options.signIn === true ? { auth: { terminal: true } } : {}),
              ...(elicitation === undefined ? {} : { elicitation: { url: {} } }),
            },
            clientInfo: { ...clientInformation, version: connectorVersion },
          }),
          spawnFailure,
          givenUp,
        ]),
        initializeTimeoutMilliseconds,
        () => new Error("The agent did not answer initialize in time."),
      );
      return new AcpAgentConnection(child, connection, initializeResponse, handlersBySession, configBySession, authStatus);
    } catch (error) {
      connection.close(error);
      await killProcessTree(child);
      throw error;
    } finally {
      if (onAbort !== undefined) signal?.removeEventListener("abort", onAbort);
    }
  }

  get isAlive(): boolean {
    return !this.exitedFlag && !hasExited(this.child);
  }

  get supportsHttpMcp(): boolean {
    return this.initializeResponse.agentCapabilities?.mcpCapabilities?.http === true;
  }

  get supportsSessionClose(): boolean {
    return this.initializeResponse.agentCapabilities?.sessionCapabilities?.close !== undefined &&
      this.initializeResponse.agentCapabilities.sessionCapabilities.close !== null;
  }

  /**
   * Whether the agent says it has no login, in its own `authStatus` report: `true` for
   * `kind: "none"`, `false` for any login it names, `null` when it announced no such report
   * or sent none within `milliseconds` (then nothing is claimed either way).
   */
  async reportsNoLogin(milliseconds: number): Promise<boolean | null> {
    const report = await this.firstAuthStatus(milliseconds);
    return report === null ? null : report.kind === "signed_out";
  }

  /** Whether the agent pushes its login reports (the `authStatus` extension). */
  get announcesAuthStatus(): boolean {
    const announced = this.initializeResponse.agentCapabilities?._meta?.["authStatus"];
    return announced !== undefined && announced !== null;
  }

  /** The agent's first login report, within `milliseconds`; `null` when it announced none or sent none in time. */
  async firstAuthStatus(milliseconds: number): Promise<AuthStatusReport | null> {
    if (!this.announcesAuthStatus) return null;
    await this.authStatus.first(milliseconds);
    return this.authStatus.report;
  }

  /** Whether the agent signs out on ACP `logout` (`agentCapabilities.auth.logout`). */
  get supportsLogout(): boolean {
    const logout = this.initializeResponse.agentCapabilities?.auth?.logout;
    return logout !== undefined && logout !== null;
  }

  /** ACP `logout`: the agent signs its own login out, in the environment it was started with. */
  async logout(): Promise<void> {
    await this.connection.agent.request(methods.agent.logout, {});
  }

  get sessionReopening(): SessionReopening {
    const capabilities = this.initializeResponse.agentCapabilities;
    if (capabilities?.sessionCapabilities?.resume !== undefined && capabilities.sessionCapabilities.resume !== null) return "resume";
    return capabilities?.loadSession === true ? "load" : null;
  }

  /** Reopens a session of the agent's own by its ID (`sessionReopening` must not be `null`). */
  async reopenSession(request: LoadSessionRequest, reopening: "resume" | "load"): Promise<ReopenedSession> {
    const response =
      reopening === "resume"
        ? await this.connection.agent.request(methods.agent.session.resume, request)
        : await this.connection.agent.request(methods.agent.session.load, request);
    this.configBySession.set(request.sessionId, response.configOptions ?? []);
    return { configOptions: response.configOptions ?? [], modes: response.modes ?? null };
  }

  async newSession(request: NewSessionRequest): Promise<NewSessionResponse> {
    const response = await this.connection.agent.request(methods.agent.session.new, request);
    this.configBySession.set(response.sessionId, response.configOptions ?? []);
    return response;
  }

  /** The session's config options as the agent last stated them; none before it did. */
  configOptionsOf(sessionId: string): readonly SessionConfigOption[] {
    return this.configBySession.get(sessionId) ?? [];
  }

  attachSessionHandlers(sessionId: string, handlers: SessionHandlers): void {
    this.handlersBySession.set(sessionId, handlers);
  }

  detachSessionHandlers(sessionId: string): void {
    this.handlersBySession.delete(sessionId);
  }

  /** Sets one option; the agent answers with every option and its current value. */
  async setConfigOption(sessionId: string, configId: string, value: string): Promise<SessionConfigOption[]> {
    const response = await this.connection.agent.request(methods.agent.session.setConfigOption, { sessionId, configId, value });
    this.configBySession.set(sessionId, response.configOptions);
    return response.configOptions;
  }

  /** ACP `authenticate` with a method the agent runs itself, such as a login in the browser. */
  async authenticate(methodId: string): Promise<void> {
    await this.connection.agent.request(methods.agent.authenticate, { methodId });
  }

  async setMode(sessionId: string, modeId: string): Promise<void> {
    await this.connection.agent.request(methods.agent.session.setMode, { sessionId, modeId });
  }

  prompt(sessionId: string, prompt: ContentBlock[]): Promise<PromptResponse> {
    return this.connection.agent.request(methods.agent.session.prompt, { sessionId, prompt });
  }

  async cancel(sessionId: string): Promise<void> {
    await this.connection.agent.notify(methods.agent.session.cancel, { sessionId });
  }

  async closeSession(sessionId: string): Promise<void> {
    if (this.supportsSessionClose && this.isAlive) {
      await this.connection.agent.request(methods.agent.session.close, { sessionId });
    }
  }

  /**
   * Ends the adapter and every process it started. The tree is killed before its input
   * closes: an adapter that exits on end of input first would orphan its children, and
   * `taskkill /T` no longer finds them (F-1).
   */
  async terminate(): Promise<void> {
    this.connection.close();
    await killProcessTree(this.child);
    this.child.stdin.end();
  }

  /** Resolves when the adapter process has exited, for whatever reason. */
  exited(): Promise<void> {
    return waitForExit(this.child);
  }
}
