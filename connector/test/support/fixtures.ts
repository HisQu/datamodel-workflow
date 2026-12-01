import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { removeFolder } from "../../src/storage/folderRemoval.js";

import { builtInAgents } from "../../src/config/agentCatalogue.js";
import { parseConfiguration, type ConnectorConfiguration } from "../../src/config/loadConfiguration.js";
import { parseServerOrigin } from "../../src/config/serverOrigin.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import { newMessageId } from "../../src/protocol/identifiers.js";
import type { UvCommand } from "../../src/tools/python/pythonEnvironments.js";
import type { UvProgram } from "../../src/tools/python/uvProgram.js";
import type { InputBlock, ServerMessageOfType, TurnStart } from "../../src/protocol/messages.js";
import type { AgentSlots } from "../../src/routes/sessionDirectory.js";
import { RunBoxes, type FetchedSkill, type OpenedBox } from "../../src/workspaces/runBoxes.js";

/** A `turn.start` of an agent turn. */
export type AgentTurnStartMessage = Omit<ServerMessageOfType<"turn.start">, "payload"> & { payload: TurnStart };

export const fakeAgentScript = fileURLToPath(new URL("../fakes/fakeAcpAgent.mjs", import.meta.url));
export const protocolExamplesDirectory = fileURLToPath(new URL("../../../schema/connector-protocol/examples", import.meta.url));
export const fakeToolScript = fileURLToPath(new URL("../fakes/fakeTool.mjs", import.meta.url));
/** A model catalogue in the shape of `codex debug models`; its first argument picks a failure instead. */
export const fakeModelCatalogueScript = fileURLToPath(new URL("../fakes/fakeModelCatalogue.mjs", import.meta.url));

/** The scripted fake tool's file, as a reviewed tool version's source would arrive. */
export function fakeToolSource(): string {
  return fs.readFileSync(fakeToolScript, "utf8");
}

/** Agent slots that are never full, for tests about something else. */
export const everySlotFree: AgentSlots = { available: () => true, fitLimit: () => undefined, free: () => null, claim: () => undefined, release: () => undefined, givingWay: () => null };

/** The paired server of the test fixtures: their MCP and upload URLs are on it. */
export const testServerOrigin = parseServerOrigin("https://dmw.example.invalid");

const createdDirectories: string[] = [];

/**
 * The test host's uv on PATH, standing in for the connector's pinned one (`UvProgram`), which a
 * test would otherwise download; the Python runtime's and GTA's tests run with it.
 */
export function systemUv(): Promise<UvCommand & Pick<UvProgram, "runtimeVersion">> {
  const version = execFileSync("uv", ["--version"], { encoding: "utf8", windowsHide: true }).trim();
  return Promise.resolve({ ensure: () => Promise.resolve("uv"), runtimeVersion: version });
}

/** Whether uv runs on this PC: the Python runtime's and GTA's tests need it. */
export function uvIsInstalled(): boolean {
  try {
    execFileSync("uv", ["--version"], { stdio: "ignore", windowsHide: true });
    return true;
  } catch {
    return false;
  }
}

export function temporaryDirectory(prefix: string): string {
  const directory = fs.mkdtempSync(path.join(process.env["DMW_TEST_TEMP_ROOT"] ?? os.tmpdir(), `dmw-connector-${prefix}-`));
  createdDirectories.push(directory);
  return directory;
}

/** Removes all test folders, trying the rest even if one remains locked. */
export async function removeTemporaryDirectories(): Promise<void> {
  const failed: string[] = [];
  for (const directory of createdDirectories.splice(0)) {
    if (!await removeFolder(directory)) failed.push(directory);
  }
  fs.rmSync(fakeAgentSettingsFile, { force: true });
  if (failed.length > 0) throw new Error(`Temporary folders remain: ${failed.join(", ")}`);
}

/** The fake agent's settings, one file per test process: the agent is started with its path. */
const fakeAgentSettingsFile = path.join(process.env["DMW_TEST_TEMP_ROOT"] ?? os.tmpdir(), `dmw-connector-fake-acp-${String(process.pid)}-${process.env["VITEST_POOL_ID"] ?? "0"}.json`);

/** Picks what the fake agent of `testConfiguration` does next, and where it records what it got. */
export function useFakeAgent(scenario: string, recordFile?: string): void {
  fs.writeFileSync(fakeAgentSettingsFile, JSON.stringify({ scenario, recordFile }), "utf8");
}

/** Turns DMW's built-in agents off, so a test's configuration holds only the agents it names. */
export const builtInAgentsOffToml = Object.keys(builtInAgents).map((agentId) => `[agents.${agentId}]\nenabled = false\n`).join("\n");

/**
 * A configuration with one scripted fake agent and one API route to a local fake server, and
 * no built-in agent; `agentToml` goes into the fake agent's table.
 */
export function testConfiguration(extraToml = "", agentToml = ""): ConnectorConfiguration {
  const nodePath = process.execPath.replaceAll("\\", "/");
  const scriptPath = fakeAgentScript.replaceAll("\\", "/");
  const settingsPath = fakeAgentSettingsFile.replaceAll("\\", "/");
  return parseConfiguration(
    `
[agents.fake]
command = ["${nodePath}", "${scriptPath}", "${settingsPath}"]
profile = "user"
${agentToml}

[api_routes.local]
api = "openai_compatible"
base_url = "http://127.0.0.1:9/v1"
key = "fictional-key"
models = ["fake-model"]

[limits]
cancel_grace_seconds = 1
progress_flush_milliseconds = 50
${extraToml}

${builtInAgentsOffToml}
`,
    "test.toml",
  );
}

const fictionalInput: InputBlock[] = [
  { purpose: "step_prompt", text: "You annotate one document of a fictional corpus. Gerold Erdacht lived in Sonstwo." },
  { purpose: "turn_note", text: "DMW tools in this step: read_source_text." },
];

let turnCounter = 0;

/** A valid `turn.start` with fictional values and a correct input digest. */
export function turnStartMessage(overrides: Partial<TurnStart> = {}): AgentTurnStartMessage {
  turnCounter += 1;
  const suffix = String(turnCounter).padStart(12, "0");
  const input = overrides.input ?? fictionalInput;
  const payload: TurnStart = {
    turn_id: `0192f0d0-2222-7000-8000-${suffix}`,
    attempt: 1,
    thread_id: "0192f0d0-3333-7000-8000-000000000003",
    project_id: "0192f0d0-4444-7000-8000-000000000004",
    request_entry_number: 42,
    based_on_entry_number: 41,
    kind: "step",
    step_key: "annotate",
    route: { kind: "agent", agent_id: "fake", model_id: null },
    permission_profile: "dmw_tools_only",
    agent_session: { mode: "isolated", key: `0192f0d0-5555-7000-8000-${suffix}` },
    input,
    input_digest: turnInputDigest(input),
    tools: { dmw: ["read_source_text"], skill_servers: [], agent_skills: [] },
    limits: { timeout_seconds: 60, maximum_tool_rounds: 5 },
    mcp: { url: "https://dmw.example.invalid/mcp", token: "dmwm_fictional-token-for-tests-only", expires_at: "2026-10-20T00:00:00.000Z" },
    ...overrides,
  };
  return {
    protocol: "dmw-connector/1",
    message_id: newMessageId(),
    sent_at: new Date().toISOString(),
    in_reply_to: null,
    type: "turn.start",
    payload,
  };
}

export function isProcessAlive(processId: number): boolean {
  try {
    process.kill(processId, 0);
    return true;
  } catch {
    return false;
  }
}

export async function eventually(check: () => boolean, timeoutMilliseconds = 5000): Promise<void> {
  const deadline = Date.now() + timeoutMilliseconds;
  while (!check()) {
    if (Date.now() > deadline) throw new Error("Condition not met in time.");
    await new Promise((resolve) => setTimeout(resolve, 20));
  }
}

/** The value, or a failed test when it is missing. */
export function required<T>(value: T | null | undefined, what = "value"): T {
  if (value === null || value === undefined) throw new Error(`Expected a ${what}.`);
  return value;
}

/** A Run's box as a turn opened it, with nothing in it (threads.md T-3c). */
export function testBox(folder: string = temporaryDirectory("run-box")): OpenedBox {
  return { folder, readOnly: [path.join(folder, "inputs")], skillsFolder: null, skills: [], draft: null };
}

/** Run boxes under `dataDirectory` whose skill fetch answers `skills` (none by default). */
export function testRunBoxes(dataDirectory: string, configuration: ConnectorConfiguration = testConfiguration(), skills: readonly FetchedSkill[] = []): RunBoxes {
  return new RunBoxes(dataDirectory, configuration, () => Promise.resolve(skills));
}
