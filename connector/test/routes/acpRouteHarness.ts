// The ACP route against the scripted fake agent (test/fakes/fakeAcpAgent.mjs), shared by its tests.
import fs from "node:fs";
import path from "node:path";

import { AgentAccounts } from "../../src/agentAccounts/agentAccounts.js";
import type { AgentObservations } from "../../src/capabilities/agentObservations.js";
import type { LogFields, Logger } from "../../src/logging/logger.js";
import type { ProgressEvent, TurnStart } from "../../src/protocol/messages.js";
import { currentModelIdOf } from "../../src/routes/acp/acpSessionOpener.js";
import { AcpSessionRegistry } from "../../src/routes/acp/acpSessionRegistry.js";
import { AcpTurnRoute } from "../../src/routes/acp/acpTurnRoute.js";
import type { JournaledAgentSession } from "../../src/journal/turnJournal.js";
import { TurnResultBuilder } from "../../src/routes/turnResultBuilder.js";
import { runBoxFolder } from "../../src/workspaces/runBoxes.js";
import { temporaryDirectory, testBox, testConfiguration, turnStartMessage, useFakeAgent } from "../support/fixtures.js";
import { InMemorySecretStore } from "../support/inMemorySecretStore.js";

interface FakeAgentRecord {
  initialize?: { clientCapabilities: { fs: { readTextFile: boolean; writeTextFile: boolean }; terminal: boolean } };
  newSession?: { cwd: string; additionalDirectories?: string[]; mcpServers: { name: string; type?: string; headers?: { name: string; value: string }[]; env?: { name: string; value: string }[] }[] };
  resumeSession?: { sessionId: string; cwd: string; mcpServers: { name: string }[] };
  loadSession?: { sessionId: string; cwd: string; mcpServers: { name: string }[] };
  setConfigOption?: { configId: string; value: string };
  prompt?: { type: string; text: string }[];
  promptSelection?: { model: string; effort: string };
  permissionAnswers?: Record<string, { outcome: { outcome: string; optionId?: string } }>;
  cancelled?: boolean;
  grandchildPid?: number;
  environmentNames?: string[];
  sentIdleModel?: string;
}

const registries = new Set<AcpSessionRegistry>();

/** Ends every session the tests' routes still hold, also after a test ran past its time: no adapter outlives its test. */
export async function closeAcpRoutes(): Promise<void> {
  await Promise.all([...registries].map((registry) => registry.closeAll()));
  registries.clear();
}

/** A logger that keeps each line's event and fields, for what the connector's log says. */
function recordingLogger(): Logger & { readonly lines: { event: string; fields: LogFields }[] } {
  const lines: { event: string; fields: LogFields }[] = [];
  const logger = { lines, log: (_level: string, event: string, fields: LogFields = {}) => { lines.push({ event, fields }); }, child: () => logger };
  return logger;
}

export function setUp(scenario: string, routeOverrides: Partial<TurnStart> = {}, agentToml = "", limitsToml = "") {
  const directory = temporaryDirectory("acp");
  const dataDirectory = path.join(directory, "data");
  const workspace = path.join(directory, "workspace");
  fs.mkdirSync(workspace);
  const recordFile = path.join(directory, "record.json");
  useFakeAgent(scenario, recordFile);
  const configuration = testConfiguration(`${limitsToml}
[workspaces.notes]
path = "${workspace.replaceAll("\\", "/")}"

[permission_profiles.notes-read]
workspace = "notes"
read = "allow"
write = "allow"
execute = "deny"
fetch = "deny"
`, agentToml);
  const lostSessions: string[] = [];
  // One turn at a time: no session gives way here.
  const registry = new AcpSessionRegistry((key, reason) => lostSessions.push(`${key}:${reason}`), configuration.limits, () => false);
  registries.add(registry);
  // The agent's account state, as the running connector's reporter keeps it.
  const accounts = new AgentAccounts(configuration.agents, null);
  const observations: AgentObservations & { statuses: string[]; versions: (string | null)[]; contextWindows: string[]; sessionDefaultModels: (string | null)[] } = {
    statuses: [],
    versions: [],
    contextWindows: [],
    sessionDefaultModels: [],
    observeSession(_agentId, options) {
      this.sessionDefaultModels.push(currentModelIdOf(options));
    },
    beginLoginCheck: (agentId, setup) => accounts.beginCheck(agentId, setup),
    observeStatus(_agentId, status) {
      this.statuses.push(status);
    },
    observeAgentVersion(_agentId, version) {
      this.versions.push(version);
    },
    discoveredProgram: () => null,
    observeContextWindow(agentId, modelId, observation) {
      this.contextWindows.push(`${agentId} ${modelId} ${String(observation.tokens)}${observation.authoritative ? " authoritative" : ""}`);
    },
  };
  /** The journal's part a `resume` turn reads: each session key's agent and own session ID (E-2). */
  const journaled = new Map<string, JournaledAgentSession>();
  const logger = recordingLogger();
  const route = new AcpTurnRoute({
    configuration,
    dataDirectory,
    connectorVersion: "0.0.0-test",
    mcpBridge: { command: process.execPath, args: ["bridge.js", "mcp-bridge"] },
    skillServerKeys: new InMemorySecretStore(),
    registry,
    agentSessions: { agentSessionOf: (key) => journaled.get(key) },
    agentObservations: observations,
    logger,
  });
  const journal = (turn: TurnStart) => (agentSessionId: string) => {
    if (turn.route.kind === "agent") journaled.set(turn.agent_session.key, { agentId: turn.route.agent_id, agentSessionId });
  };
  const message = turnStartMessage({ permission_profile: "notes-read", ...routeOverrides });
  const result = new TurnResultBuilder(message.payload);
  const progress: ProgressEvent[] = [];
  const contact = { beforeCalls: 0, outputCalls: 0 };
  const stop = new AbortController();
  const run = () =>
    route.run({
      turn: message.payload,
      startMessageId: message.message_id,
      // The box the turn runner opens: where the session's working folder is (T-3c).
      box: testBox(runBoxFolder(dataDirectory, message.payload.thread_id)),
      result,
      stopSignal: stop.signal,
      events: {
        progress: (event) => progress.push(event),
        beforeProviderContact: () => {
          contact.beforeCalls += 1;
          return Promise.resolve();
        },
        providerOutputArrived: () => {
          contact.outputCalls += 1;
          result.raiseProviderContact("confirmed");
        },
        agentSessionOpened: journal(message.payload),
      },
    });
  /** Another turn through the same route and sessions, such as one that continues a session. */
  const runNext = async (overrides: Partial<TurnStart>): Promise<TurnResultBuilder> => {
    const next = turnStartMessage({ permission_profile: "notes-read", ...overrides });
    const nextResult = new TurnResultBuilder(next.payload);
    await route.run({
      turn: next.payload,
      startMessageId: next.message_id,
      box: testBox(runBoxFolder(dataDirectory, next.payload.thread_id)),
      result: nextResult,
      stopSignal: new AbortController().signal,
      events: {
        progress: () => undefined,
        beforeProviderContact: () => Promise.resolve(),
        providerOutputArrived: () => { nextResult.raiseProviderContact("confirmed"); },
        agentSessionOpened: journal(next.payload),
      },
    });
    return nextResult;
  };
  const readRecord = (): FakeAgentRecord => (fs.existsSync(recordFile) ? (JSON.parse(fs.readFileSync(recordFile, "utf8")) as FakeAgentRecord) : {});
  const box = runBoxFolder(dataDirectory, message.payload.thread_id);
  return { run, runNext, result, progress, contact, stop, readRecord, registry, lostSessions, observations, accounts, workspace, box, logger };
}
