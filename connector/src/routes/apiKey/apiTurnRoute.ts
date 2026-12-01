import type { ApiRouteConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { GtaCompletionRequest, GtaCompletionResponse, GtaMessage, GtaToolDefinition, GtaToolMode, GtaUsage } from "../../gta/gtaContract.js";
import { threadCompletionRequest } from "../../gta/gtaRequests.js";
import { routeHost } from "../../gta/gtaRoutes.js";
import type { GtaSidecar } from "../../gta/gtaSidecar.js";
import { JsonRpcError } from "../../gta/jsonRpcConnection.js";
import type { DmwToolClient, DmwToolClientFactory } from "../../mcp/dmwToolClient.js";
import type { ApiKeyRoute, TurnStart } from "../../protocol/messages.js";
import { createProblem } from "../../protocol/problems.js";
import type { ApiKeyResolver } from "../../secrets/apiKeyResolver.js";
import { concludeStopped, type TurnExecution, type TurnRoute } from "../turnRoute.js";
import { MissingKeyError, problemOfApiFailure, TurnStoppedError } from "./apiFailures.js";
import { boxPromptText, type OpenedBox } from "../../workspaces/runBoxes.js";
import type { ApiLiveSession, ApiSessionStore } from "./apiSessionStore.js";
import { boxToolDefinitions, callBoxTool, isBoxTool } from "./boxTools.js";

/** What the route needs of GTA (ADR-0020). */
export type ApiModelGateway = Pick<GtaSidecar, "stream" | "probe" | "identity">;

export interface ApiTurnRouteDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly sessions: ApiSessionStore;
  readonly apiKeys: ApiKeyResolver;
  readonly gta: ApiModelGateway;
  readonly connectTools: DmwToolClientFactory;
  /** After a turn that reached GTA: the call may have changed the route's status (credit, key). */
  readonly routeStatusMayHaveChanged: (routeId: string) => void;
}

/** A response cut off at its output limit; billed, so never sent again (GTA `output_limit`). */
interface LengthLimited {
  readonly partialText: string | null;
  readonly usage: GtaUsage | null;
}

/**
 * Runs a turn with the user's own API key through GTA (CN-6, ADR-0020). GTA translates the
 * request for the provider, streams, retries and reports usage; this route keeps the
 * session's history, offers DMW's tools and runs the calls the model asks for over MCP.
 */
export class ApiTurnRoute implements TurnRoute {
  constructor(private readonly dependencies: ApiTurnRouteDependencies) {}

  async run(execution: TurnExecution): Promise<void> {
    const { turn, result } = execution;
    const route = turn.route as ApiKeyRoute;
    const routeConfiguration = this.dependencies.configuration.api_routes[route.route_id];
    const session = this.sessionFor(turn, route);
    if (routeConfiguration === undefined || session === undefined) {
      const problem = createProblem("agent_session_unavailable", "The API-key session ended before the turn started.", execution.startMessageId);
      result.conclude({ outcome: "failed", problem });
      return;
    }
    result.setAgent({ name: route.route_id, version: null, model_id: route.model_id });
    const historyBefore = session.history.length;
    session.busy = true;
    // The box's tools and its block only where the turn has something there to use: a draft or skills (T-3c). A plain
    // turn's input is in its prompt already, and tool definitions cost tokens on every request.
    const box = execution.box.draft !== null || execution.box.skillsFolder !== null ? execution.box : null;
    session.history.push(...turnMessages(turn, box));
    let tools: DmwToolClient | null = null;
    let completed = false;
    try {
      if (!(await this.dependencies.apiKeys.isApiKeyPresent(routeConfiguration.key))) throw new MissingKeyError();
      tools = await this.dependencies.connectTools(session.mcp);
      const allowed = new Set(turn.tools.dmw);
      // Sorted, so every request of the session starts with the same tool definitions.
      const toolDefinitions: GtaToolDefinition[] = (await tools.listTools())
        .filter((tool) => allowed.has(tool.name))
        .map((tool) => ({ name: tool.name, description: tool.description, parameters: tool.inputSchema }))
        .concat(box === null ? [] : boxToolDefinitions)
        .sort((left, right) => (left.name < right.name ? -1 : left.name > right.name ? 1 : 0));
      await execution.events.beforeProviderContact();
      result.raiseProviderContact("possible");
      const toolMode = toolDefinitions.length === 0 ? "native" : await this.toolMode(route);
      const request = threadCompletionRequest({ route: routeConfiguration, model: route.model_id, threadId: turn.thread_id, tools: toolDefinitions, toolMode });
      await this.toolLoop(execution, session, routeConfiguration, request, tools);
      completed = true;
    } catch (error) {
      this.concludeFromError(execution, error);
    } finally {
      await tools?.close().catch(() => undefined);
      session.busy = false;
      // A turn that did not complete leaves no half-answered history behind.
      if (!completed) session.history.length = historyBefore;
      if (turn.agent_session.mode === "isolated") await this.dependencies.sessions.close(session.key);
      if (result.providerContact !== "none") this.dependencies.routeStatusMayHaveChanged(route.route_id);
    }
  }

  private sessionFor(turn: TurnStart, route: ApiKeyRoute): ApiLiveSession | undefined {
    if (turn.agent_session.mode === "continue") return this.dependencies.sessions.get(turn.agent_session.key);
    if (turn.mcp === null) return undefined;
    const session: ApiLiveSession = {
      key: turn.agent_session.key,
      routeId: route.route_id,
      profileName: turn.permission_profile,
      skillServers: [...turn.tools.skill_servers],
      mcp: turn.mcp,
      history: [],
      busy: false,
    };
    this.dependencies.sessions.add(session);
    return session;
  }

  /**
   * Native tool calls where GTA's probe saw one, emulated otherwise (Q-93): the model is
   * probed once before its first turn with tools, and GTA keeps the answer.
   */
  private async toolMode(route: ApiKeyRoute): Promise<GtaToolMode> {
    const facts = await this.dependencies.gta.probe(route.route_id, route.model_id, false);
    return facts.native_tool_calls?.value === true ? "native" : "emulated";
  }

  private async toolLoop(
    execution: TurnExecution,
    session: ApiLiveSession,
    routeConfiguration: ApiRouteConfiguration,
    request: Omit<GtaCompletionRequest, "messages">,
    tools: DmwToolClient,
  ): Promise<void> {
    const { turn, result, events, stopSignal } = execution;
    for (let round = 0; ; round += 1) {
      const messages = session.history as GtaCompletionRequest["messages"];
      const answer = await this.complete(execution, session.routeId, routeConfiguration, { ...request, messages }, `round-${round}`);
      if ("partialText" in answer) {
        if (answer.partialText !== null) session.history.push({ role: "assistant", content: answer.partialText });
        result.conclude({ outcome: "completed", stopReason: "max_tokens" });
        return;
      }
      const message: GtaMessage = answer.message;
      session.history.push(message);
      const calls = message.tool_calls ?? [];
      if (calls.length === 0) {
        result.conclude({ outcome: "completed", stopReason: "end_turn" });
        return;
      }
      if (round + 1 > turn.limits.maximum_tool_rounds) {
        // Every requested call gets an answer, so the history stays valid for the next turn.
        for (const call of calls) session.history.push({ role: "tool", tool_call_id: call.id, content: "Not run: the turn reached its tool round limit." });
        result.conclude({ outcome: "completed", stopReason: "max_turn_requests" });
        return;
      }
      for (const call of calls) {
        if (stopSignal.aborted) throw new TurnStoppedError();
        events.progress({ kind: "tool_call", tool_call_id: call.id, title: call.name, tool_kind: "other", status: "in_progress" });
        const toolResult =
          isBoxTool(call.name)
            ? await callBoxTool(execution.box, call.name, call.arguments ?? {})
            : await tools.callTool(call.name, call.arguments ?? {}, stopSignal);
        events.progress({ kind: "tool_call", tool_call_id: call.id, title: call.name, tool_kind: "other", status: toolResult.isError ? "failed" : "completed" });
        const content = toolResult.isError ? `The tool reported an error:\n${toolResult.text}` : toolResult.text;
        session.history.push({ role: "tool", tool_call_id: call.id, content });
      }
    }
  }

  /** One request through GTA, its text streamed as progress and its usage recorded. */
  private async complete(
    execution: TurnExecution,
    routeId: string,
    routeConfiguration: ApiRouteConfiguration,
    request: GtaCompletionRequest,
    messageKey: string,
  ): Promise<GtaCompletionResponse | LengthLimited> {
    const { result, events, stopSignal } = execution;
    if (stopSignal.aborted) throw new TurnStoppedError();
    let firstOutput = true;
    try {
      const response = await this.dependencies.gta.stream(
        routeId,
        request,
        (event) => {
          if (firstOutput) {
            firstOutput = false;
            events.providerOutputArrived();
          }
          if (event.type === "text_delta") {
            const index = result.appendMessageText(messageKey, event.text);
            events.progress({ kind: "message_delta", message_index: index, text: event.text });
          }
        },
        stopSignal,
      );
      this.recordRun(execution, routeConfiguration, response.usage ?? null);
      return response;
    } catch (error) {
      if (!(error instanceof JsonRpcError) || error.gtaCode !== "output_limit") throw error;
      const usage = error.data?.usage ?? null;
      this.recordRun(execution, routeConfiguration, usage);
      return { partialText: error.data?.partial?.message.content ?? null, usage };
    }
  }

  /** Usage as the provider reported it (GTA's `None` stays `null`), and the GTA that ran it. */
  private recordRun(execution: TurnExecution, routeConfiguration: ApiRouteConfiguration, usage: GtaUsage | null): void {
    const agent = execution.result.agentRan;
    const gta = this.dependencies.gta.identity;
    if (gta !== null) execution.result.setAgent({ ...agent, gta });
    execution.result.addUsageRecord({
      route_kind: "api_key",
      agent_name: null,
      agent_version: null,
      provider: routeHost(routeConfiguration),
      model_id: agent.model_id,
      input_tokens: usage?.input_tokens ?? null,
      output_tokens: usage?.output_tokens ?? null,
      cached_input_tokens: usage?.cached_input_tokens ?? null,
      cache_write_input_tokens: usage?.cache_write_input_tokens ?? null,
      reasoning_tokens: usage?.reasoning_tokens ?? null,
      // These APIs report no cost (CN-6).
      cost: null,
      source: "provider_reported",
    });
  }

  private concludeFromError(execution: TurnExecution, error: unknown): void {
    if (execution.stopSignal.aborted || error instanceof TurnStoppedError) {
      concludeStopped(execution);
      return;
    }
    execution.result.conclude({ outcome: "failed", problem: problemOfApiFailure(error, execution) });
  }
}

/** CN-6: `agent_instructions` is the system message of a new session; the other blocks form one user message, with the box's block last (T-3c). */
export function turnMessages(turn: TurnStart, box: OpenedBox | null = null): GtaMessage[] {
  const messages: GtaMessage[] = [];
  const newSession = turn.agent_session.mode !== "continue";
  const instructions = turn.input.filter((block) => block.purpose === "agent_instructions");
  if (newSession && instructions.length > 0) {
    messages.push({ role: "system", content: instructions.map((block) => block.text).join("\n\n") });
  }
  const userTexts = turn.input.filter((block) => !(newSession && block.purpose === "agent_instructions")).map((block) => block.text);
  if (box !== null) userTexts.push(boxPromptText(box));
  if (userTexts.length > 0) messages.push({ role: "user", content: userTexts.join("\n\n") });
  return messages;
}
