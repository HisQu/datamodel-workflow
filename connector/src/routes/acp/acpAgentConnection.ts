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
  ) {
    void waitForExit(child).then(() => {
      this.exitedFlag = true;
      connection.close(new Error("The agent adapter exited."));
    });
  }

  /**
   * `signIn`: the connector can start the agent's own login program, so the agent may
   * announce `terminal` login methods (ACP `auth.terminal`); only signing in asks for that.
   */
  static async start(
    launch: ProcessLaunch,
    initializeTimeoutMilliseconds: number,
    connectorVersion: string,
    options: { readonly signIn?: boolean } = {},
  ): Promise<AcpAgentConnection> {
    const child = spawnProcessTree(launch);
    // Adapter diagnostics may echo prompts; they are drained, never logged.
    child.stderr.resume();
    const spawnFailure = new Promise<never>((_resolve, reject) => {
      child.once("error", (error) => { reject(error); });
    });
    const handlersBySession = new Map<string, SessionHandlers>();
    const configBySession = new Map<string, readonly SessionConfigOption[]>();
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
            },
            clientInfo: { ...clientInformation, version: connectorVersion },
          }),
          spawnFailure,
        ]),
        initializeTimeoutMilliseconds,
        () => new Error("The agent did not answer initialize in time."),
      );
      return new AcpAgentConnection(child, connection, initializeResponse, handlersBySession, configBySession);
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
