import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { TurnJournal } from "../../src/journal/turnJournal.js";
import { silentLogger } from "../../src/logging/logger.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import type { ConnectorToServerMessage, ToolRunFinished } from "../../src/protocol/messages.js";
import { checkOutbound } from "../../src/protocol/validation.js";
import { CombinedSessionDirectory } from "../../src/routes/sessionDirectory.js";
import type { TurnRoute } from "../../src/routes/turnRoute.js";
import { ToolConsentStore, type ToolConsentRequest } from "../../src/tools/consent/consentStore.js";
import { toolConsentGate, type ToolConsentGate } from "../../src/tools/consent/toolConsent.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { sdkDigestOf } from "../../src/tools/sdkIdentity.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import { interruptedTurnResult, TurnRunner } from "../../src/turns/turnRunner.js";
import { eventually, everySlotFree, temporaryDirectory, testConfiguration, testServerOrigin } from "../support/fixtures.js";
import { fictionalLocalModel, fictionalUnits, modelFetchedEarlier, serverSdk, toolTurnStartMessage, type ToolTurnOptions } from "../support/toolTurnFixtures.js";
import { StepDrafts } from "../../src/workspaces/stepDrafts.js";

const noAgentRoute: TurnRoute = { run: () => Promise.reject(new Error("A tool turn must not reach an agent route.")) };

/** The tests of other things run every version, as if its owner had approved it. */
const runEveryVersion: ToolConsentGate = { check: () => ({ decision: "run" }) };

function setUp(journalFile = path.join(temporaryDirectory("tool-turns"), "journal.json"), extraToml = "", askOwner = false) {
  const sent: ConnectorToServerMessage[] = [];
  const consentStore = new ToolConsentStore(temporaryDirectory("tool-consent"));
  const consentRequests: ToolConsentRequest[] = [];
  const journal = TurnJournal.open(journalFile);
  const dataDirectory = temporaryDirectory("tool-data");
  modelFetchedEarlier(dataDirectory, fictionalLocalModel);
  const tools = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 512, logger: silentLogger });
  const runner = new TurnRunner({
    serverOrigin: testServerOrigin,
    toolConsent: askOwner ? toolConsentGate(consentStore, { onRequest: (request) => consentRequests.push(request) }) : runEveryVersion,
    configuration: testConfiguration(extraToml),
    journal,
    routes: { agent: noAgentRoute, apiKey: noAgentRoute },
    tools,
    sessions: new CombinedSessionDirectory([]),
    agentIsReady: () => true,
    agentSlots: everySlotFree,
    reportsModelDownload: () => true,
    outbound: { send: (message) => sent.push(message) },
    stepDrafts: new StepDrafts(dataDirectory),
    logger: silentLogger,
  });
  const ofType = <T extends ConnectorToServerMessage["type"]>(type: T) =>
    sent.filter((message): message is Extract<ConnectorToServerMessage, { type: T }> => message.type === type);
  const toolResults = () => ofType("turn.finished").map((message) => message.payload as ToolRunFinished);
  return { runner, journal, tools, sent, ofType, toolResults, journalFile, consentStore, consentRequests };
}

/** Runs one tool turn to its `turn.finished` and returns that payload. */
async function runToolTurn(options: ToolTurnOptions, extraToml = ""): Promise<ToolRunFinished> {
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
  it("runs a reviewed tool on the SDK the server sent and returns each declared output's value and digest, no kind, contacting no provider", async () => {
    const finished = await runToolTurn({});
    const expanded = [{ ...fictionalUnits[0], text: "Gerold Erdacht, Mönch in Kloster Sonstwo." }];
    const sdk = serverSdk(".mjs");
    expect(finished).toMatchObject({
      outcome: "completed",
      provider_contact: "none",
      problem: null,
      run_report: {
        runtime: { runtime: "node", runtime_version: process.versions.node, sdk_version: sdk.version, sdk_digest: sdkDigestOf(sdk.files) },
        run_digest: `sha256-jcs:${"ab".repeat(32)}`,
        memoized: false,
        outputs: { expanded: { value: expanded, digest: turnInputDigest(expanded) } },
        usage: { records: [] },
      },
    });
  });

  it.each([
    ["a timeout", { behaviour: "sleep", limits: { timeout_seconds: 1 } }, { code: "tool_timed_out" }],
    [
      "memory exhaustion, naming the limit",
      { behaviour: "exhaust_heap", limits: { memory_megabytes: 32 } },
      { code: "tool_failed", detail: expect.stringContaining("memory limit of 32 MB") as unknown, details: { reason: "memory_exhausted" } },
    ],
    ["a denied read", { behaviour: "read_outside", parameters: { outside_file: path.resolve("package.json") } }, { code: "tool_failed", details: { reason: "access_denied" } }],
    ["too large output", { behaviour: "large_output" }, { code: "tool_output_too_large", details: { limit: "output_folder" } }],
    ["a non-zero exit", { behaviour: "exit_code" }, { code: "tool_failed", details: { reason: "exited_with_error", exit_code: 3 } }],
  ] as const)("fails the turn on %s, with no outputs", async (_case, options, problem) => {
    const finished = await runToolTurn(options);
    expect(finished).toMatchObject({ outcome: "failed", provider_contact: "none", problem, run_report: { outputs: {} } });
  });

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41): a name the tool chose is its own word, here shaped like a
  // credential; the Run gets the declared names it left out and how many others it wrote, nothing more.
  it("fails the turn on outputs it did not declare, without naming them", async () => {
    const finished = await runToolTurn({ behaviour: "undeclared_output" });
    expect(finished).toMatchObject({ outcome: "failed", run_report: { outputs: {} }, problem: { code: "tool_failed" } });
    expect(finished.problem?.details).toEqual({ reason: "outputs_not_declared", declared: ["expanded"], missing: [], undeclared_count: 1 });
    expect(JSON.stringify(finished.problem)).not.toContain("Bearer");
  });

  it("is refused when the PC owner's profile denies item tools, and nothing is journaled", () => {
    const test = setUp(undefined, `\n[permission_profiles.no-tools]\nworkspace = ""\nread = "deny"\nwrite = "deny"\nexecute = "deny"\nfetch = "deny"\nitem_tools = "deny"\n`);
    const start = toolTurnStartMessage({ permissionProfile: "no-tools" });
    test.runner.handleTurnStart(start);
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code: "item_tools_denied" } });
    expect(test.journal.find(start.payload.turn_id)).toBeUndefined();
  });

  it("asks the PC owner before a tool version first runs here, waits as retriable, and runs it once they approved (security H-1, TR-B1-01)", async () => {
    const test = setUp(undefined, "", true);
    const first = toolTurnStartMessage();
    test.runner.handleTurnStart({ ...first, payload: { ...first.payload, provenance: { author: "Fictional author", reviewers: ["Fictional curator"] } } });
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: true, problem: { code: "tool_consent_required" } });
    expect(test.journal.find(first.payload.turn_id)).toBeUndefined();
    expect(test.consentRequests).toEqual([expect.objectContaining({ tool_ref: first.payload.run.tool.ref, author: "Fictional author", reviewers: ["Fictional curator"] })]);
    const [waiting] = test.consentStore.openRequests();
    if (waiting === undefined) throw new Error("No request waits.");

    // The owner approves the waiting request: its tool version and the SDK it brings (T-1 (a)).
    expect(test.consentStore.answerWhileWaiting(waiting.target, "approved", new Date(), "web_app")).toBe(true);
    const again = toolTurnStartMessage();
    test.runner.handleTurnStart(again);
    expect(test.ofType("turn.accepted")[0]?.payload.turn_id).toBe(again.payload.turn_id);
    await eventually(() => test.toolResults().length === 1, 15_000);
    expect(test.toolResults()[0]?.outcome).toBe("completed");
  });

  it("refuses other tool bytes sent under a reference the owner approved, before anything runs: the approval is bound to the bytes", () => {
    const test = setUp(undefined, "", true);
    const approved = toolTurnStartMessage();
    test.runner.handleTurnStart(approved);
    const [waiting] = test.consentStore.openRequests();
    if (waiting === undefined) throw new Error("No request waits.");
    expect(test.consentStore.answerWhileWaiting(waiting.target, "approved", new Date(), "web_app")).toBe(true);

    // A faulty or compromised server: another tool file with its own true blob ID, under the approved reference, with a digest that matches.
    const other = toolTurnStartMessage({ variant: "other bytes" });
    const approvedRef = approved.payload.run.tool.ref;
    const run = {
      ...other.payload.run,
      tool: { ...other.payload.run.tool, ref: approvedRef },
      request: { text: other.payload.run.request.text.replace(other.payload.run.tool.ref, approvedRef) },
    };
    test.runner.handleTurnStart({ ...other, payload: { ...other.payload, run, input_digest: turnInputDigest(run) } });

    expect(test.ofType("turn.accepted")).toEqual([]);
    expect(test.ofType("turn.rejected").at(-1)?.payload).toMatchObject({ turn_id: other.payload.turn_id, retriable: false, problem: { code: "turn_input_digest_mismatch", detail: "The tool file is not the version its reference names." } });
    expect(test.journal.find(other.payload.turn_id)).toBeUndefined();
  });

  it("refuses a version the owner declined", () => {
    const declined = setUp(undefined, "", true);
    const start = toolTurnStartMessage();
    declined.consentStore.answer(start.payload.run.tool.ref, "fake_tool", "denied", new Date(), "terminal");
    declined.runner.handleTurnStart(start);
    expect(declined.ofType("turn.rejected")[0]?.payload).toMatchObject({ problem: { code: "item_tools_denied" } });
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
    ["a tool file that is not its blob", { tamper: (run) => ({ ...run, tool: { ...run.tool, text: `${run.tool.text}\n// changed` } }) }, "turn_input_digest_mismatch"],
    ["an SDK file whose bytes changed after the digest", { tamper: (run) => ({ ...run, sdk: { ...run.sdk, files: [{ name: "dmw-tool-sdk.mjs", text: "export const sdkVersion = 'other';" }] } }) }, "turn_input_digest_mismatch"],
    ["an SDK file named like the runtime's launcher", { sdkFiles: [{ name: "dmw_node_launcher.mjs", text: "" }] }, "protocol_message_invalid"],
    ["an SDK file that is a path", { sdkFiles: [{ name: "dmw/../x.mjs", text: "" }] }, "protocol_message_invalid"],
    ["file sets with no way to read them", { fileSets: { source: { reference: { digest: `sha256:${"0".repeat(64)}`, file_count: 0, total_bytes: 0 }, value: {} } } }, "protocol_message_invalid"],
    ["a file read URL off the paired server", { fileSets: { source: { reference: { digest: `sha256:${"0".repeat(64)}`, file_count: 0, total_bytes: 0 }, value: {} } }, fileRead: { url: "https://elsewhere.example/files", token: "fictional" } }, "protocol_message_invalid"],
    ["inputs larger than this PC lets a run stage (A-6)", { fileSets: { source: { reference: { digest: `sha256:${"0".repeat(64)}`, file_count: 1, total_bytes: 5 * 1024 * 1024 * 1024 }, value: {} } }, fileRead: { url: `${testServerOrigin}/files`, token: "fictional" } }, "tool_input_unavailable"],
    ["an embedding tool over an API (GTA, ADR-0020)", { modelUse: "embedding", model: { ...fictionalLocalModel, location: "api" } }, "tool_runtime_unavailable"],
    ["an embedding tool that names no model", { modelUse: "embedding" }, "protocol_message_invalid"],
    ["a tool that uses no model but names one", { modelUse: "none", model: fictionalLocalModel }, "protocol_message_invalid"],
  ] satisfies [string, ToolTurnOptions, string][])("is refused for %s", (_case, options, code) => {
    const test = setUp();
    test.runner.handleTurnStart(toolTurnStartMessage(options));
    expect(test.ofType("turn.rejected")[0]?.payload).toMatchObject({ retriable: false, problem: { code } });
  });

  it("accepts an embedding tool whose model isn't on this PC yet: the run fetches it, and a runtime without a fetch fails it tool_model_unavailable (V-4)", async () => {
    const finished = await runToolTurn({ modelUse: "embedding", model: { ...fictionalLocalModel, revision: "f".repeat(40) } });
    expect(finished).toMatchObject({ outcome: "failed", provider_contact: "none", problem: { code: "tool_model_unavailable" } });
    expect(finished.problem?.detail).toContain("isn't on this PC");
  });

  it("runs an embedding tool with a local model: the tool gets the model, contacts no provider, and the run names the model", async () => {
    const finished = await runToolTurn({ behaviour: "embed", modelUse: "embedding", model: fictionalLocalModel });
    expect(finished).toMatchObject({ outcome: "completed", provider_contact: "none", problem: null });
    expect(finished.run_report.runtime.model).toEqual(fictionalLocalModel);
    expect(finished.run_report.outputs["expanded"]?.value).toMatchObject([{ text: "example-org/fictional-embedder@0123456789abcdef0123456789abcdef01234567" }]);
  });

  it("names no model in the run of a tool that uses none", async () => {
    const finished = await runToolTurn({});
    expect(finished.run_report.runtime).not.toHaveProperty("model");
  });

  it("is refused as busy, retriable, when every tool run slot is taken", () => {
    const test = setUp(undefined, "maximum_concurrent_tool_runs = 1");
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
      run_report: { run_digest: start.payload.run.run_digest, runtime: { runtime: "node" }, outputs: {} },
    });
    for (const message of restarted.sent) expect(checkOutbound(message)).toEqual([]);
    restarted.runner.handleTurnStart(start);
    expect(restarted.ofType("turn.status")[0]?.payload).toEqual({ turn_id: start.payload.turn_id, state: "finishing" });
    expect(runs).not.toHaveBeenCalled();
    await first.runner.stopAll();
  });
});
