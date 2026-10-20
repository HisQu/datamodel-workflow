import fs from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { TurnJournal } from "../../src/journal/turnJournal.js";
import { silentLogger } from "../../src/logging/logger.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import type { ToolConsentConfiguration } from "../../src/config/generated/connectorConfiguration.js";
import type { ConnectorToServerMessage, ToolTurnFinished } from "../../src/protocol/messages.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { CombinedSessionDirectory } from "../../src/routes/sessionDirectory.js";
import type { TurnRoute } from "../../src/routes/turnRoute.js";
import { toolConsentGate, ToolConsentStore, type ToolConsentRequest } from "../../src/tools/consent/toolConsent.js";
import { localModelSnapshot, toolLocalData } from "../../src/tools/localData.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import { interruptedTurnResult, TurnRunner } from "../../src/turns/turnRunner.js";
import { eventually, temporaryDirectory, testConfiguration, testServerOrigin } from "../support/fixtures.js";
import { fictionalLocalModel, toolTurnStartMessage, type ToolTurnOptions } from "../support/toolTurnFixtures.js";

const noAgentRoute: TurnRoute = { run: () => Promise.reject(new Error("A tool turn must not reach an agent route.")) };

/** The PC owner's consent settings; the tests of other things run every version. */
const runEveryVersion: ToolConsentConfiguration = { mode: "never", trusted_projects: [] };

function setUp(journalFile = path.join(temporaryDirectory("tool-turns"), "journal.json"), extraToml = "", consent = runEveryVersion) {
  const sent: ConnectorToServerMessage[] = [];
  const consentStore = new ToolConsentStore(temporaryDirectory("tool-consent"));
  const consentRequests: ToolConsentRequest[] = [];
  const journal = TurnJournal.open(journalFile);
  const dataDirectory = temporaryDirectory("tool-data");
  // The fictional model's checkpoint, as `just embedding-model-fetch` leaves it.
  fs.mkdirSync(localModelSnapshot(toolLocalData(dataDirectory), fictionalLocalModel), { recursive: true });
  const tools = new ToolRunner({ dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 512, logger: silentLogger });
  const runner = new TurnRunner({
    serverOrigin: testServerOrigin,
    toolConsent: toolConsentGate(consent, consentStore, (request) => consentRequests.push(request)),
    configuration: testConfiguration(extraToml),
    journal,
    routes: { agent: noAgentRoute, apiKey: noAgentRoute },
    tools,
    sessions: new CombinedSessionDirectory([]),
    agentIsReady: () => true,
    agentProcessCount: () => 0,
    outbound: { send: (message) => sent.push(message) },
    logger: silentLogger,
  });
  const ofType = <T extends ConnectorToServerMessage["type"]>(type: T) =>
    sent.filter((message): message is Extract<ConnectorToServerMessage, { type: T }> => message.type === type);
  const toolResults = () => ofType("turn.finished").map((message) => message.payload as ToolTurnFinished);
  return { runner, journal, tools, sent, ofType, toolResults, journalFile, consentStore, consentRequests };
}

/** Runs one tool turn to its `turn.finished` and returns that payload. */
async function runToolTurn(options: ToolTurnOptions, extraToml = ""): Promise<ToolTurnFinished> {
  const test = setUp(undefined, extraToml);
  const start = toolTurnStartMessage(options);
  test.runner.handleTurnStart(start);
  expect(test.ofType("turn.accepted")[0]?.payload).toEqual({ turn_id: start.payload.turn_id, attempt: 1 });
  await eventually(() => test.toolResults().length === 1, 15_000);
  for (const message of test.sent) expect(checkOutbound(message)).toEqual([]);
  const [finished] = test.toolResults();
  if (finished === undefined) throw new Error("No turn.finished.");
  return finished;
}

describe("tool turns on the connector", () => {
  it("runs a reviewed tool and returns each declared output with its kind and digest, contacting no provider", async () => {
    const finished = await runToolTurn({});
    const expanded = [{ ...(toolTurnStartMessage().payload.tool.inputs["units"]?.value as object[])[0], text: "Gerold Erdacht, Mönch in Kloster Sonstwo." }];
    expect(finished).toMatchObject({
      outcome: "completed",
      provider_contact: "none",
      problem: null,
      tool_run: {
        runtime: { runtime: "node", runtime_version: process.versions.node, sdk_version: "dmw-tool-sdk/1" },
        run_digest: `sha256:${"ab".repeat(32)}`,
        memoized: false,
        outputs: { expanded: { kind: "text_units", value: expanded, digest: turnInputDigest(expanded) } },
        usage: { records: [] },
      },
    });
  });

  it.each([
    ["a timeout", { behaviour: "sleep", limits: { timeout_seconds: 1 } }, { code: "tool_timed_out" }],
    ["memory exhaustion", { behaviour: "exhaust_heap", limits: { memory_megabytes: 32 } }, { code: "tool_failed", details: { reason: "memory_exhausted" } }],
    ["a denied read", { behaviour: "read_outside", parameters: { outside_file: path.resolve("package.json") } }, { code: "tool_failed", details: { reason: "access_denied" } }],
    ["too large output", { behaviour: "large_output" }, { code: "tool_output_too_large", details: { limit: "output_folder" } }],
    ["a non-zero exit", { behaviour: "exit_code" }, { code: "tool_failed", details: { reason: "exited_with_error", exit_code: 3 } }],
    ["outputs it did not declare", { behaviour: "undeclared_output" }, { code: "tool_failed", details: { reason: "outputs_not_declared" } }],
  ] as const)("fails the turn on %s, with no outputs", async (_case, options, problem) => {
    const finished = await runToolTurn(options);
    expect(finished).toMatchObject({ outcome: "failed", provider_contact: "none", problem, tool_run: { outputs: {} } });
  });

  it("is refused when the PC owner's profile denies item tools, and nothing is journaled", () => {
    const test = setUp(undefined, `\n[permission_profiles.no-tools]\nworkspace = ""\nread = "deny"\nwrite = "deny"\nexecute = "deny"\nfetch = "deny"\nitem_tools = "deny"\n`);
    const start = toolTurnStartMessage({ permissionProfile: "no-tools" });
    test.runner.handleTurnStart(start);
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "item_tools_denied" } });
    expect(test.journal.find(start.payload.turn_id)).toBeUndefined();
  });

  it("asks the PC owner before a tool version first runs here, and runs it once they approved (security H-1)", async () => {
    const test = setUp(undefined, "", { mode: "ask", trusted_projects: [] });
    const first = toolTurnStartMessage();
    test.runner.handleTurnStart({ ...first, payload: { ...first.payload, provenance: { author: "Fictional author", reviewers: ["Fictional curator"] } } });
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "tool_consent_required" } });
    expect(test.journal.find(first.payload.turn_id)).toBeUndefined();
    expect(test.consentRequests).toEqual([expect.objectContaining({ tool_ref: first.payload.tool.tool.ref, author: "Fictional author", reviewers: ["Fictional curator"] })]);
    expect(test.consentStore.openRequests()).toHaveLength(1);

    test.consentStore.answer(first.payload.tool.tool.ref, "fake_tool", "approved", new Date());
    const again = toolTurnStartMessage();
    test.runner.handleTurnStart(again);
    expect(test.ofType("turn.accepted")[0]?.payload.turn_id).toBe(again.payload.turn_id);
    await eventually(() => test.toolResults().length === 1, 15_000);
    expect(test.toolResults()[0]?.outcome).toBe("completed");
  });

  it("refuses a version the owner declined, and runs a trusted project's versions without asking", async () => {
    const declined = setUp(undefined, "", { mode: "trusted_projects", trusted_projects: [] });
    const start = toolTurnStartMessage();
    declined.consentStore.answer(start.payload.tool.tool.ref, "fake_tool", "denied", new Date());
    declined.runner.handleTurnStart(start);
    expect(declined.ofType("turn.rejected")[0]?.payload).toMatchObject({ problem: { code: "item_tools_denied" } });
    const trusting = setUp(undefined, "", { mode: "trusted_projects", trusted_projects: [start.payload.project_id] });
    trusting.runner.handleTurnStart(toolTurnStartMessage());
    expect(trusting.ofType("turn.accepted")).toHaveLength(1);
    expect(trusting.consentRequests).toEqual([]);
    await eventually(() => trusting.toolResults().length === 1, 15_000);
  });

  it("is refused when its upload URL is not on the paired server's origin (security M-5)", () => {
    const test = setUp();
    const start = toolTurnStartMessage({ uploadedOutput: true });
    test.runner.handleTurnStart({ ...start, payload: { ...start.payload, output_upload: { url: "https://elsewhere.example.invalid/api/connector/tool-uploads/1", token: "dmwt_fictional" } } });
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "protocol_message_invalid" } });
    expect(test.journal.find(start.payload.turn_id)).toBeUndefined();
  });

  it("is refused when the tool needs a workspace file and the PC owner's profile gives tools no workspace", () => {
    const test = setUp();
    const start = toolTurnStartMessage({ workspaceFile: "reports/fabelwerk.pdf" });
    test.runner.handleTurnStart(start);
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "workspace_access_denied" } });
    expect(test.journal.find(start.payload.turn_id)).toBeUndefined();
  });

  it.each([
    ["a tool file that is not its blob", { tamper: (request) => ({ ...request, tool: { ...request.tool, text: `${request.tool.text}\n// changed` } }) }, "turn_input_digest_mismatch"],
    ["an embedding tool over an API (GTA, ADR-0020)", { modelUse: "embedding", model: { ...fictionalLocalModel, location: "api" } }, "tool_runtime_unavailable"],
    ["an embedding tool that names no model", { modelUse: "embedding" }, "protocol_message_invalid"],
    ["an embedding tool whose model is not on this PC", { modelUse: "embedding", model: { ...fictionalLocalModel, revision: "f".repeat(40) } }, "tool_runtime_unavailable"],
    ["a tool that uses no model but names one", { modelUse: "none", model: fictionalLocalModel }, "protocol_message_invalid"],
  ] satisfies [string, ToolTurnOptions, string][])("is refused for %s", (_case, options, code) => {
    const test = setUp();
    test.runner.handleTurnStart(toolTurnStartMessage(options));
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code } });
  });

  it("runs an embedding tool with a local model: the tool gets the model, contacts no provider, and the run names the model", async () => {
    const finished = await runToolTurn({ behaviour: "embed", modelUse: "embedding", model: fictionalLocalModel });
    expect(finished).toMatchObject({ outcome: "completed", provider_contact: "none", problem: null });
    expect(finished.tool_run.runtime.model).toEqual(fictionalLocalModel);
    expect(finished.tool_run.outputs["expanded"]?.value).toMatchObject([{ text: "example-org/fictional-embedder@0123456789abcdef0123456789abcdef01234567" }]);
  });

  it("names no model in the run of a tool that uses none", async () => {
    const finished = await runToolTurn({});
    expect(finished.tool_run.runtime).not.toHaveProperty("model");
  });

  it("is refused as busy, retriable, when every tool run slot is taken", () => {
    const test = setUp(undefined, "maximum_concurrent_tool_runs = 1\nmaximum_concurrent_turns = 4");
    test.runner.handleTurnStart(toolTurnStartMessage({ behaviour: "sleep" }));
    test.runner.handleTurnStart(toolTurnStartMessage());
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: true, problem: { code: "connector_busy" } });
    return test.runner.stopAll();
  });

  it("is cancelled on turn.cancel: the tool process is killed", async () => {
    const test = setUp();
    const start = toolTurnStartMessage({ behaviour: "sleep" });
    test.runner.handleTurnStart(start);
    await eventually(() => test.journal.stateOf(start.payload.turn_id) === "running");
    test.runner.handleTurnCancel({ ...start, type: "turn.cancel", payload: { turn_id: start.payload.turn_id, reason: "participant" } });
    await eventually(() => test.toolResults().length === 1, 10_000);
    expect(test.toolResults()[0]).toMatchObject({ outcome: "cancelled", problem: null });
  });

  it("after a connector restart reports a running tool turn interrupted once, and never runs it again", async () => {
    const first = setUp();
    const start = toolTurnStartMessage({ behaviour: "sleep" });
    first.runner.handleTurnStart(start);
    await eventually(() => first.journal.stateOf(start.payload.turn_id) === "running");
    // The connector dies here, with the tool process running.

    const restarted = setUp(first.journalFile);
    const runs = vi.spyOn(restarted.tools, "run");
    restarted.journal.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    restarted.runner.resendPendingResults();
    const [result] = restarted.toolResults();
    expect(result).toMatchObject({
      turn_id: start.payload.turn_id,
      outcome: "failed",
      provider_contact: "none",
      problem: { code: "turn_interrupted", request_id: start.message_id },
      tool_run: { run_digest: start.payload.tool.run_digest, runtime: { runtime: "node" }, outputs: {} },
    });
    for (const message of restarted.sent) expect(checkOutbound(message)).toEqual([]);
    restarted.runner.handleTurnStart(start);
    expect(restarted.ofType("turn.status")[0]?.payload).toEqual({ turn_id: start.payload.turn_id, state: "finishing" });
    expect(runs).not.toHaveBeenCalled();
    await first.runner.stopAll();
  });
});
