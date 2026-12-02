// The one place that knows the ACP SDK's connection API (NFR-12).
import { Readable, Writable } from "node:stream";

import {
  client as acpClient,
  methods,
  ndJsonStream,
  PROTOCOL_VERSION,
  type ClientConnection,
  type ContentBlock,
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

/** The agent did not answer a request within its time limit. */
export class AgentAnswerTimeoutError extends Error {}

/** How long the agent may take to answer a request that opens or sets up its session, and its caller's Stop (a turn's), which ends the wait at once. */
export interface AnswerLimit {
  readonly milliseconds: number;
  readonly stopSignal?: AbortSignal | undefined;
}

/**
 * `answer`, or `AgentAnswerTimeoutError` once the limit has passed. A Stop closes the
 * connection, which ends the wait with the connection's error at once (ACP's own request
 * cancellation waits for the agent, which may never answer); an answer that came as the Stop
 * did is refused too, as its connection is closed. The caller ends the adapter.
 */
function answerWithin<T>(connection: ClientConnection, answer: Promise<T>, method: string, limit: AnswerLimit): Promise<T> {
  const { stopSignal } = limit;
  const stop = (): void => { connection.close(); };
  if (stopSignal?.aborted === true) stop();
  else stopSignal?.addEventListener("abort", stop, { once: true });
  // The check and the listener's removal in one step: no Stop closes the connection after it.
  return withTimeout(answer, limit.milliseconds, () => new AgentAnswerTimeoutError(`The agent did not answer ${method} in time.`)).then(
    (reply) => {
      stopSignal?.removeEventListener("abort", stop);
      if (stopSignal?.aborted === true) throw new Error(`Stopped while the agent answered ${method}.`);
      return reply;
    },
    (error: unknown) => {
      stopSignal?.removeEventListener("abort", stop);
      throw error;
    },
  );
}

/** The system would not start the agent's program; `systemError` is its reason (such as `EACCES`), never a path. */
export class AgentProgramNotStartedError extends Error {
  constructor(readonly systemError: string | null) {
    super("The agent's program did not start.");
  }
}

/**
 * The `authStatus` extension: an agent that announces it in `initialize`
 * (`agentCapabilities._meta.authStatus`) pushes which login it uses on this notification, and
 * `kind: "none"` when it knows it has none. Claude's adapter opens sessions while signed out
 * and refuses only the turn, so this is its one answer before a turn.
 */
const AUTH_STATUS_UPDATE = "_auth/status_update";

function authStatusKindOf(params: unknown): string | null {
  const status = typeof params === "object" && params !== null ? (params as Record<string, unknown>)["authStatus"] : null;
  const kind = typeof status === "object" && status !== null ? (status as Record<string, unknown>)["kind"] : null;
  return typeof kind === "string" ? kind : null;
}

/** The agent's latest login report, and who waits for the first one. */
class AuthStatusReports {
  kind: string | null = null;
  private readonly waiting = new Set<() => void>();

  receive(kind: string | null): void {
    if (kind === null) return;
    this.kind = kind;
    for (const wake of this.waiting) wake();
    this.waiting.clear();
  }

  /** Resolves once a report arrived, or after `milliseconds` without one. */
  async first(milliseconds: number): Promise<void> {
    if (this.kind !== null) return;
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
   * `stopSignal`: the caller's Stop (a turn's), which ends the wait for `initialize` at once.
   */
  static async start(
    launch: ProcessLaunch,
    initializeTimeoutMilliseconds: number,
    connectorVersion: string,
    options: { readonly signIn?: boolean; readonly stopSignal?: AbortSignal | undefined } = {},
  ): Promise<AcpAgentConnection> {
    const child = spawnProcessTree(launch);
    // Adapter diagnostics may echo prompts; they are drained, never logged.
    child.stderr.resume();
    const spawnFailure = new Promise<never>((_resolve, reject) => {
      child.once("error", (error: NodeJS.ErrnoException) => { reject(new AgentProgramNotStartedError(error.code ?? null)); });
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
      .onNotification(AUTH_STATUS_UPDATE, authStatusKindOf, (context) => { authStatus.receive(context.params); })
      .connect(stream);
    try {
      const initializeResponse = await answerWithin(
        connection,
        Promise.race([
          connection.agent.request(methods.agent.initialize, {
            protocolVersion: PROTOCOL_VERSION,
            clientCapabilities: {
              fs: { readTextFile: false, writeTextFile: false },
              terminal: false,
              ...(options.signIn === true ? { auth: { terminal: true } } : {}),
            },
            clientInfo: { ...clientInformation, version: connectorVersion },
          }),
          spawnFailure,
        ]),
        "initialize",
        { milliseconds: initializeTimeoutMilliseconds, stopSignal: options.stopSignal },
      );
      return new AcpAgentConnection(child, connection, initializeResponse, handlersBySession, configBySession, authStatus);
    } catch (error) {
      connection.close(error);
      await killProcessTree(child);
      throw error;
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
    const announced = this.initializeResponse.agentCapabilities?._meta?.["authStatus"];
    if (announced === undefined || announced === null) return null;
    await this.authStatus.first(milliseconds);
    return this.authStatus.kind === null ? null : this.authStatus.kind === "none";
  }

  get sessionReopening(): SessionReopening {
    const capabilities = this.initializeResponse.agentCapabilities;
    if (capabilities?.sessionCapabilities?.resume !== undefined && capabilities.sessionCapabilities.resume !== null) return "resume";
    return capabilities?.loadSession === true ? "load" : null;
  }

  /** Reopens a session of the agent's own by its ID (`sessionReopening` must not be `null`), within `limit`. */
  async reopenSession(request: LoadSessionRequest, reopening: "resume" | "load", limit: AnswerLimit): Promise<ReopenedSession> {
    const answer =
      reopening === "resume"
        ? this.connection.agent.request(methods.agent.session.resume, request)
        : this.connection.agent.request(methods.agent.session.load, request);
    const response = await answerWithin(this.connection, answer, `session/${reopening}`, limit);
    this.configBySession.set(request.sessionId, response.configOptions ?? []);
    return { configOptions: response.configOptions ?? [], modes: response.modes ?? null };
  }

  async newSession(request: NewSessionRequest, limit: AnswerLimit): Promise<NewSessionResponse> {
    const response = await answerWithin(this.connection, this.connection.agent.request(methods.agent.session.new, request), "session/new", limit);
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

  /** Sets one option within `limit`; the agent answers with every option and its current value. */
  async setConfigOption(sessionId: string, configId: string, value: string, limit: AnswerLimit): Promise<SessionConfigOption[]> {
    const answer = this.connection.agent.request(methods.agent.session.setConfigOption, { sessionId, configId, value });
    const response = await answerWithin(this.connection, answer, "session/set_config_option", limit);
    this.configBySession.set(sessionId, response.configOptions);
    return response.configOptions;
  }

  /** ACP `authenticate` with a method the agent runs itself, such as a login in the browser. */
  async authenticate(methodId: string): Promise<void> {
    await this.connection.agent.request(methods.agent.authenticate, { methodId });
  }

  /** Whether the agent announces its own sign-out (ACP `agentCapabilities.auth.logout`). */
  get supportsLogout(): boolean {
    const logout = this.initializeResponse.agentCapabilities?.auth?.logout;
    return logout !== undefined && logout !== null;
  }

  /** ACP `logout`: the agent signs out its own login, the one in the environment it was started with. */
  async logout(limit: AnswerLimit): Promise<void> {
    await answerWithin(this.connection, this.connection.agent.request(methods.agent.logout, {}), "logout", limit);
  }

  async setMode(sessionId: string, modeId: string, limit: AnswerLimit): Promise<void> {
    await answerWithin(this.connection, this.connection.agent.request(methods.agent.session.setMode, { sessionId, modeId }), "session/set_mode", limit);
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
