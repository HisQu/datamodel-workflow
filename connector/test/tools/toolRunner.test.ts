import fs from "node:fs";
import path from "node:path";

import { afterEach, describe, expect, it } from "vitest";

import { silentLogger, StructuredLogger } from "../../src/logging/logger.js";
import { FileSetStagingRefused, type FileSetReader } from "../../src/tools/fileSets/fileSetReader.js";
import { spawnProcessTree, waitForExit, type ProcessLaunch } from "../../src/childProcess/processTree.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { pythonFailureMarkers } from "../../src/tools/python/pythonToolRuntime.js";
import { runFileOf } from "../../src/tools/runFile.js";
import { prepareRunFolder, runFoldersDirectory, writeRunFile } from "../../src/tools/runFolder.js";
import { runFolderVariable } from "../../src/tools/toolEnvironment.js";
import { toolLocalData } from "../../src/tools/localData.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import type { RuntimePreparation } from "../../src/tools/toolRuntime.js";
import type { JsonValue, ToolModelIdentity, ToolRunOutcome, ToolRunSpecification, ToolWorkspaceGrant } from "../../src/tools/toolRunTypes.js";
import type { ToolRunProgress } from "../../src/tools/workProgress.js";
import { toolTurnFinished } from "../../src/turns/toolTurnResult.js";
import { eventually, fakeToolSource, temporaryDirectory } from "../support/fixtures.js";
import { modelFetchedEarlier, serverSdk, toolTurnStartMessage } from "../support/toolTurnFixtures.js";

let runCounter = 0;
/** The inputs every run's request names, as a tool reads them. */
const fictionalInputs = { units: [{ unit: "urn:example:unit:1", text: "Gerold Erdacht, Bf. v. Sonstwo." }] };
const fakeToolReference = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@0123456789abcdef0123456789abcdef01234567";

function specification(
  behaviour: string,
  overrides: Partial<ToolRunSpecification["limits"]> = {},
  parameters: Record<string, JsonValue> = {},
  workspace: ToolWorkspaceGrant | null = null,
): ToolRunSpecification {
  runCounter += 1;
  const request = {
    format: "dmw-tool-request/2",
    tool: { name: "fake_tool", ref: fakeToolReference },
    parameters: { behaviour, ...parameters },
    inputs: { units: { value: fictionalInputs.units } },
    model: null,
  };
  return {
    runId: `0192f0d0-7777-7000-8000-${String(runCounter).padStart(12, "0")}`,
    runtime: "node",
    tool: { name: "fake_tool", reference: fakeToolReference, fileName: "fake_tool.mjs", source: fakeToolSource() },
    sdk: serverSdk(".mjs"),
    requestText: JSON.stringify(request),
    fileSets: {},
    stagingBudget: { maximumBytes: 64 * 1024 * 1024, maximumFiles: 1000 },
    model: null,
    workspaceFiles: {},
    workspaceRoot: null,
    maximumWorkspaceFileBytes: 1024 * 1024,
    limits: { timeoutMilliseconds: 10_000, memoryMegabytes: 64, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 64 * 1024, threads: 1, ...overrides },
    workspace,
    uploads: {},
  };
}

/** A run of an embedding tool: the connector fetches `model` for it, and the server's request names it for the tool. */
function withModel(spec: ToolRunSpecification, model: ToolModelIdentity): ToolRunSpecification {
  const request = JSON.parse(spec.requestText) as Record<string, unknown>;
  return { ...spec, model, requestText: JSON.stringify({ ...request, model }) };
}

function setUp() {
  const dataDirectory = temporaryDirectory("tools");
  const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 1024, logger: silentLogger, outputCheckMilliseconds: 50 });
  const run = async (spec: ToolRunSpecification, stopSignal = new AbortController().signal): Promise<ToolRunOutcome> => (await runner.run(spec, stopSignal)).outcome;
  return { dataDirectory, runner, run };
}

function outputsOf(outcome: ToolRunOutcome): Readonly<Record<string, JsonValue>> {
  if (outcome.kind !== "completed") throw new Error(`Expected a completed run, got ${JSON.stringify(outcome)}.`);
  return outcome.outputs;
}

const fictionalModel: ToolModelIdentity = { location: "local", id: "example-org/fictional-embedder", revision: "0123456789abcdef0123456789abcdef01234567", dimension: 8 };

/**
 * The Node runtime with a fictional model fetch, standing in for the Python runtime's. Its next
 * fetch (`fetch`) writes the revision's snapshot as the Hugging Face cache does and takes
 * `seconds`; or is cut short after its snapshot folder and part of a file are written, as a
 * dropped connection leaves it; or fails at once, as on an offline PC; or (`shared_store`) puts
 * its `bytes` where huggingface_hub 1.33 keeps a Xet file, in the cache's shared
 * `blobs/<2 hex>/<hash>` beside the model's folder, whose snapshot then holds only a link (an
 * empty file here). A failure prints the model folder's path. Each fetch that runs adds a line
 * to `fetchLog`.
 */
class FetchingNodeRuntime extends NodeToolRuntime {
  readonly fetchLog = path.join(temporaryDirectory("fetch-log"), "fetches.txt");

  /** `holds`: writes the snapshot, then runs until it is stopped, so it never ends ready by itself. */
  constructor(public fetch: { readonly kind: "writes"; readonly seconds: number } | { readonly kind: "holds" } | { readonly kind: "cut_short" } | { readonly kind: "offline" } | { readonly kind: "shared_store"; readonly bytes: number }) {
    super();
  }

  get fetches(): number {
    return fs.existsSync(this.fetchLog) ? fs.readFileSync(this.fetchLog, "utf8").split("\n").filter(Boolean).length : 0;
  }

  override modelFetch(model: ToolModelIdentity, modelDirectory: string): ProcessLaunch {
    const snapshot = path.join(modelDirectory, `models--${model.id.replaceAll("/", "--")}`, "snapshots", model.revision);
    const write = `fs.mkdirSync(${JSON.stringify(snapshot)}, { recursive: true }); fs.writeFileSync(${JSON.stringify(path.join(snapshot, "weights.bin"))}, Buffer.alloc(65536));`;
    const offline = `process.stderr.write("requests.exceptions.ConnectionError: cannot reach huggingface.co for " + ${JSON.stringify(modelDirectory)}); process.exit(1);`;
    const store = path.join(modelDirectory, "blobs", "5e", `5e${"0".repeat(62)}`);
    const shared = this.fetch.kind === "shared_store"
      ? `fs.mkdirSync(${JSON.stringify(snapshot)}, { recursive: true }); fs.writeFileSync(${JSON.stringify(path.join(snapshot, "weights.bin"))}, ""); fs.mkdirSync(${JSON.stringify(path.dirname(store))}, { recursive: true }); fs.writeFileSync(${JSON.stringify(store)}, Buffer.alloc(${String(this.fetch.bytes)})); setTimeout(() => {}, 1000);`
      : "";
    const body = this.fetch.kind === "writes" ? `${write} setTimeout(() => {}, ${String(this.fetch.seconds * 1000)});` : this.fetch.kind === "holds" ? `${write} setInterval(() => {}, 1000);` : this.fetch.kind === "cut_short" ? `${write} ${offline}` : this.fetch.kind === "shared_store" ? shared : offline;
    const script = `const fs = require("node:fs"); fs.appendFileSync(${JSON.stringify(this.fetchLog)}, "fetch\\n"); ${body}`;
    return { command: process.execPath, args: ["-e", script], cwd: modelDirectory, environment: { ...process.env } };
  }
}

/** A folder of the user's with one fictional note, outside every run folder. */
function userFolder(): { folder: string; note: string } {
  const folder = temporaryDirectory("user-folder");
  const note = path.join(folder, "notes.txt");
  fs.writeFileSync(note, "A fictional private note.", "utf8");
  return { folder, note };
}

describe("the tool runner with the Node runtime", () => {
  const fictionalKeyVariable = "DMW_TEST_FICTIONAL_API_KEY";
  afterEach(() => { Reflect.deleteProperty(process.env, fictionalKeyVariable); });

  it("runs a tool on the request the server wrote, with the SDK it sent, and returns its outputs; the run folder is gone afterwards", async () => {
    const test = setUp();
    const spec = specification("echo");
    const result = await test.runner.run(spec, new AbortController().signal);
    const outputs = outputsOf(result.outcome);
    expect(outputs["echoed"]).toEqual(fictionalInputs);
    expect(outputs["tool"]).toEqual({ name: "fake_tool", ref: spec.tool.reference });
    expect(outputs["workspace"]).toBeNull();
    expect(outputs["model"]).toBeNull();
    expect(outputs["sdk_version"]).toBe(spec.sdk.version);
    expect(result.sdkDigest).toMatch(/^sha256-jcs:[0-9a-f]{64}$/);
    expect(fs.readdirSync(runFoldersDirectory(test.dataDirectory))).toEqual([]);
    expect(test.runner.identityOf("node")).toEqual({ runtime: "node", runtime_version: process.versions.node });
  });

  // Spec: D-4 of the connector-setup draft (15 Nov 09:41): a file set that can't be staged tells the Run DMW's
  // sentence; the exception's own text (here a parser's, quoting the server's answer) stays in the PC's log.
  it("tells the Run DMW's sentence when a file set can't be staged, never the exception's text", async () => {
    const lines: string[] = [];
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools-staging"), runtimes: [new NodeToolRuntime()], stderrLogBytes: 1024, logger: new StructuredLogger({ write: (line) => lines.push(line) }) });
    const unparsable = new SyntaxError(`Unexpected token 'B', "Bearer abc" is not valid JSON`);
    const reader: FileSetReader = { page: () => Promise.reject(unparsable), contents: () => Promise.reject(unparsable), content: () => Promise.reject(unparsable) };
    const spec = { ...specification("echo"), fileSets: { source: { digest: `sha256:${"0".repeat(64)}`, file_count: 1, total_bytes: 1 } } };
    const result = await runner.run(spec, new AbortController().signal, null, reader);
    expect(result.outcome).toEqual({ kind: "failed", reason: "input_unavailable", exitCode: null, detail: "A file set the tool needs could not be staged on this PC; the connector's log says why." });
    expect(lines.some((line) => line.includes("tool_input_staging_failed") && line.includes("not valid JSON"))).toBe(true);
  });

  it("keeps the stager's own refusal, in DMW's words, for the Run", async () => {
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools-refused"), runtimes: [new NodeToolRuntime()], stderrLogBytes: 1024, logger: silentLogger });
    const refused = new FileSetStagingRefused("A file set answer exceeds its byte bound.");
    const reader: FileSetReader = { page: () => Promise.reject(refused), contents: () => Promise.reject(refused), content: () => Promise.reject(refused) };
    const spec = { ...specification("echo"), fileSets: { source: { digest: `sha256:${"0".repeat(64)}`, file_count: 1, total_bytes: 1 } } };
    expect((await runner.run(spec, new AbortController().signal, null, reader)).outcome).toMatchObject({ reason: "input_unavailable", detail: "A file set answer exceeds its byte bound." });
  });

  it("hands on each new count a tool reports of its work while it runs (F67)", async () => {
    const dataDirectory = temporaryDirectory("tools");
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [new NodeToolRuntime()], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50 });
    const reported: ToolRunProgress[] = [];
    const result = await runner.run(specification("report_progress"), new AbortController().signal, null, null, (progress) => { reported.push(progress); });
    expect(result.outcome).toEqual({ kind: "completed", outputs: { expanded: [] } });
    // Progress is lossy: a count may be skipped, and the run may end before the last is read.
    expect(reported.length).toBeGreaterThan(0);
    expect([[{ kind: "work", done: 1, total: 2 }], [{ kind: "work", done: 2, total: 2 }], [{ kind: "work", done: 1, total: 2 }, { kind: "work", done: 2, total: 2 }]]).toContainEqual(reported);
  });

  it("hands an embedding tool its local model in request.json", async () => {
    const test = setUp();
    modelFetchedEarlier(test.dataDirectory, fictionalModel);
    const outputs = outputsOf(await test.run(withModel(specification("echo"), fictionalModel)));
    expect(outputs["model"]).toEqual(fictionalModel);
  });

  it("fetches a model the tool names once per PC, before the tool's time starts, and reports its bytes (V-4)", async () => {
    const runtime = new FetchingNodeRuntime({ kind: "writes", seconds: 1 });
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [runtime], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50 });
    const reported: ToolRunProgress[] = [];
    // The fetch takes longer than the tool may run: it counts against neither.
    const first = await runner.run(withModel(specification("echo", { timeoutMilliseconds: 500 }), fictionalModel), new AbortController().signal, null, null, (progress) => { reported.push(progress); });
    expect(outputsOf(first.outcome)["model"]).toEqual(fictionalModel);
    expect(reported).toContainEqual({ kind: "model_download", model: fictionalModel, receivedBytes: 65536, finished: false });
    // The download ends where the tool starts, whether or not the tool counts its work (Sol r1 S4).
    expect(reported.at(-1)).toEqual({ kind: "model_download", model: fictionalModel, receivedBytes: 65536, finished: true });
    const second = await runner.run(withModel(specification("echo"), fictionalModel), new AbortController().signal);
    expect(second.outcome.kind).toBe("completed");
    expect(runtime.fetches).toBe(1);
  });

  it("fails the run model_unavailable when the fetch fails, saying why without a local path", async () => {
    const dataDirectory = temporaryDirectory("tools");
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [new FetchingNodeRuntime({ kind: "offline" })], stderrLogBytes: 1024, logger: silentLogger });
    const { outcome } = await runner.run(withModel(specification("echo"), fictionalModel), new AbortController().signal);
    expect(outcome).toMatchObject({ kind: "failed", reason: "model_unavailable" });
    const detail = outcome.kind === "failed" ? outcome.detail ?? "" : "";
    expect(detail).toContain("could not reach huggingface.co");
    expect(detail).not.toContain(dataDirectory);
  });

  it("fetches again after a fetch cut short, though its snapshot folder is there (Sol r1 S1)", async () => {
    const runtime = new FetchingNodeRuntime({ kind: "cut_short" });
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [runtime], stderrLogBytes: 1024, logger: silentLogger });
    const first = await runner.run(withModel(specification("echo"), fictionalModel), new AbortController().signal);
    expect(first.outcome).toMatchObject({ kind: "failed", reason: "model_unavailable" });
    runtime.fetch = { kind: "writes", seconds: 0 };
    const second = await runner.run(withModel(specification("echo"), fictionalModel), new AbortController().signal);
    expect(second.outcome.kind).toBe("completed");
    expect(runtime.fetches).toBe(2);
  });

  // Spec: the guard and the progress count what the whole model folder gains from the fetch's
  // start (orchestrator, 3 Nov, after proof job dmw-proof-model-fetch-linux-803a4617-768f: with
  // huggingface_hub 1.33 the model's own folder held 9 MB of a 1.13 GB fetch at its end).
  it("counts the bytes a fetch puts in the cache's shared blob store, to the end of the download", async () => {
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [new FetchingNodeRuntime({ kind: "shared_store", bytes: 65536 })], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50 });
    const reported: ToolRunProgress[] = [];
    const { outcome } = await runner.run({ ...specification("echo"), model: fictionalModel }, new AbortController().signal, null, null, (progress) => { reported.push(progress); });
    expect(outcome.kind).toBe("completed");
    expect(reported.at(-1)).toEqual({ kind: "model_download", model: fictionalModel, receivedBytes: 65536, finished: true });
  });

  it("stops a fetch at the cap when its bytes go to the cache's shared blob store", async () => {
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [new FetchingNodeRuntime({ kind: "shared_store", bytes: 200_000 })], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50, maximumModelBytes: 100_000 });
    const { outcome } = await runner.run({ ...specification("echo"), model: fictionalModel }, new AbortController().signal);
    expect(outcome).toMatchObject({ kind: "failed", reason: "model_unavailable" });
    expect(outcome.kind === "failed" ? outcome.detail : "").toContain("grew past");
  });

  it("counts only what a fetch adds, not files the model folder held before it", async () => {
    const dataDirectory = temporaryDirectory("tools");
    // What a stopped fetch leaves, as on the sandbox PC that hit the guard (loop L-A, 3 Nov).
    const leftover = path.join(toolLocalData(dataDirectory).modelDirectory, `models--${fictionalModel.id.replaceAll("/", "--")}`, "blobs", "abandoned.incomplete");
    fs.mkdirSync(path.dirname(leftover), { recursive: true });
    fs.writeFileSync(leftover, Buffer.alloc(200_000));
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [new FetchingNodeRuntime({ kind: "writes", seconds: 1 })], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50, maximumModelBytes: 100_000 });
    const reported: ToolRunProgress[] = [];
    const { outcome } = await runner.run({ ...specification("echo"), model: fictionalModel }, new AbortController().signal, null, null, (progress) => { reported.push(progress); });
    expect(outcome.kind).toBe("completed");
    expect(reported.at(-1)).toEqual({ kind: "model_download", model: fictionalModel, receivedBytes: 65536, finished: true });
  });

  it("gives every run waiting for one fetch its own progress and its own stop (Sol r1 S3)", async () => {
    const runtime = new FetchingNodeRuntime({ kind: "writes", seconds: 1 });
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [runtime], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50 });
    const stopFirst = new AbortController();
    const seen = { first: [] as ToolRunProgress[], second: [] as ToolRunProgress[] };
    const first = runner.run(withModel(specification("echo"), fictionalModel), stopFirst.signal, null, null, (progress) => { seen.first.push(progress); });
    const second = runner.run(withModel(specification("echo"), fictionalModel), new AbortController().signal, null, null, (progress) => { seen.second.push(progress); });
    await eventually(() => seen.first.length > 0 && seen.second.length > 0);
    stopFirst.abort();
    expect((await first).outcome.kind).toBe("stopped");
    expect((await second).outcome.kind).toBe("completed");
    expect(runtime.fetches).toBe(1);
  });

  it("lets a run that comes while a given-up fetch still ends wait for that end, then fetch anew (Sol r2 S3)", async () => {
    // The first fetch runs until it is stopped: on a slow host a fetch with a deadline of its own could end ready
    // before the test gave it up (gate c439b5e0, 16 Nov), and then there is no given-up fetch to wait for.
    const runtime = new FetchingNodeRuntime({ kind: "holds" });
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [runtime], stderrLogBytes: 1024, logger: silentLogger, progressCheckMilliseconds: 50 });
    const stopFirst = new AbortController();
    const seen: ToolRunProgress[] = [];
    const first = runner.run(withModel(specification("echo"), fictionalModel), stopFirst.signal, null, null, (progress) => { seen.push(progress); });
    // The fetch has started, and the run is waiting on it.
    await eventually(() => runtime.fetches === 1 && seen.length > 0);
    stopFirst.abort();
    runtime.fetch = { kind: "writes", seconds: 0 };
    const second = await runner.run(withModel(specification("echo"), fictionalModel), new AbortController().signal);
    expect((await first).outcome.kind).toBe("stopped");
    expect(second.outcome.kind).toBe("completed");
    expect(runtime.fetches).toBe(2);
  });

  it("gives the tool an empty environment: no key, token or path of the connector's", async () => {
    process.env[fictionalKeyVariable] = "sk-fictional-0000";
    const test = setUp();
    const environment = outputsOf(await test.run(specification("echo")))["environment"] as Record<string, string>;
    const withValues = Object.entries(environment).filter(([, value]) => value !== "").map(([name]) => name.toUpperCase());
    const expected = process.platform === "win32" ? [runFolderVariable, "SYSTEMROOT"] : [runFolderVariable];
    expect(withValues.sort()).toEqual(expected.sort());
  });

  it("denies reads outside the run folder, writes outside out/, child processes and workers", async () => {
    const test = setUp();
    const { note } = userFolder();
    const outputs = outputsOf(await test.run(specification("probe_permissions", {}, { outside_file: note })));
    expect(outputs).toEqual({
      read_outside: "ERR_ACCESS_DENIED",
      write_outside_out: "ERR_ACCESS_DENIED",
      write_outside_file: "ERR_ACCESS_DENIED",
      child_process: "ERR_ACCESS_DENIED",
      worker: "ERR_ACCESS_DENIED",
    });
  });

  it("lets a tool read an opted-in workspace, and write to it only with read_write", async () => {
    const test = setUp();
    const { folder, note } = userFolder();
    const readOnly = outputsOf(await test.run(specification("probe_permissions", {}, { outside_file: note }, { path: folder, access: "read" })));
    expect(readOnly).toMatchObject({ read_outside: "allowed", write_outside_file: "ERR_ACCESS_DENIED", child_process: "ERR_ACCESS_DENIED" });
    const readWrite = outputsOf(await test.run(specification("probe_permissions", {}, { outside_file: note }, { path: folder, access: "read_write" })));
    expect(readWrite).toMatchObject({ read_outside: "allowed", write_outside_file: "allowed", write_outside_out: "ERR_ACCESS_DENIED" });
  });

  it("reports an uncaught denied read as a failed run, access_denied", async () => {
    const test = setUp();
    const { note } = userFolder();
    expect(await test.run(specification("read_outside", {}, { outside_file: note }))).toMatchObject({ kind: "failed", reason: "access_denied" });
  });

  it("kills a tool that runs past its timeout", async () => {
    const test = setUp();
    const started = Date.now();
    expect(await test.run(specification("sleep", { timeoutMilliseconds: 500 }))).toEqual({ kind: "timed_out" });
    expect(Date.now() - started).toBeLessThan(8000);
  });

  it("reports a tool that exhausts its memory", async () => {
    const test = setUp();
    expect(await test.run(specification("exhaust_heap", { memoryMegabytes: 32 }))).toMatchObject({ kind: "failed", reason: "memory_exhausted" });
  });

  it("refuses output over the limits: the out/ folder, after the run and while it runs, and the inline result", async () => {
    const test = setUp();
    const folderTooLarge = { kind: "output_too_large", limit: "output_folder", maximumBytes: 1024 * 1024 };
    expect(await test.run(specification("large_output"))).toEqual(folderTooLarge);
    expect(await test.run(specification("runaway_output"))).toEqual(folderTooLarge);
    expect(await test.run(specification("echo", { maximumResultBytes: 100 }))).toEqual({ kind: "output_too_large", limit: "result_file", maximumBytes: 100 });
  });

  // Spec: E13 (26 Nov, his import's step 2): a tool's refusal in its own words reaches the Run,
  // bounded to one line, whatever the log's tail keeps; any other stderr stays in the PC's log.
  it("hands the Run the launcher's marked refusal, and nothing else of stderr", async () => {
    class PythonStderrRuntime extends NodeToolRuntime {
      override readonly failureMarkers = pythonFailureMarkers;
    }
    const runtime = new PythonStderrRuntime();
    // A tail smaller than the refusal: the refusal does not depend on what the log keeps.
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools-refusal"), runtimes: [runtime], stderrLogBytes: 8, logger: silentLogger });
    const ending = async (stderr: string) => {
      const result = await runner.run(specification("write_stderr_and_exit", {}, { stderr, exit_code: 1 }), new AbortController().signal);
      const start = toolTurnStartMessage();
      return toolTurnFinished({ turn: start.payload, result, runtime: runtime.identity, startMessageId: start.message_id, startedAt: new Date() }).problem;
    };
    const marker = pythonFailureMarkers.refusalLine ?? "";
    const refusal = "The checkout is at 1111111111111111111111111111111111111111, not at the pinned 2222222222222222222222222222222222222222.";
    expect(await ending(`progress: reading the manifest\n${marker}${refusal}\n`)).toMatchObject({ code: "tool_failed", detail: `The tool stopped: ${refusal}`, details: { reason: "exited_with_error", exit_code: 1 } });
    const generic = "The tool did not finish with a valid result.";
    expect(await ending("A fictional private note.\n")).toMatchObject({ detail: generic });
    expect(await ending(`${marker}Refused\u001b[31m here.\n`)).toMatchObject({ detail: "The tool stopped: Refused [31m here." });
    const long = await ending(`${marker}${"x".repeat(1000)}\n`);
    expect(long?.detail).toBe(`The tool stopped: ${"x".repeat(399)}…`);
    expect(await ending(`${marker}${"x".repeat(5000)}\n`)).toMatchObject({ detail: generic });
  });

  it("reports a non-zero exit, a missing result and an invalid result as failures", async () => {
    const test = setUp();
    expect(await test.run(specification("exit_code"))).toEqual({ kind: "failed", reason: "exited_with_error", exitCode: 3 });
    expect(await test.run(specification("no_result"))).toEqual({ kind: "failed", reason: "result_missing", exitCode: 0 });
    expect(await test.run(specification("invalid_result"))).toEqual({ kind: "failed", reason: "result_invalid", exitCode: 0 });
  });

  it("refuses a runtime this PC does not offer, and a file name that does not fit the runtime", async () => {
    const test = setUp();
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: test.dataDirectory, runtimes: [], stderrLogBytes: 0, logger: silentLogger });
    expect(await runner.run(specification("echo"), new AbortController().signal)).toEqual({
      outcome: { kind: "failed", reason: "runtime_unavailable", exitCode: null },
      runtime: null,
      sdkDigest: null,
      inputFiles: {},
    });
    const spec = specification("echo");
    await expect(test.run({ ...spec, tool: { ...spec.tool, fileName: "dmw-tool-sdk.mjs" } })).rejects.toThrow(/tool's name/);
  });

  // Spec: #206, #207 first box: the Run gets the setup's cause in words without a path, and its
  // kind as `details.reason`, by which the web app tells a network failure from every other.
  it("reports why the tool's environment could not be set up, and of what kind, to the Run", async () => {
    class OfflineRuntime extends NodeToolRuntime {
      override prepare(): Promise<RuntimePreparation> {
        return Promise.resolve({ kind: "failed", detail: "uv: dns error for /home/fictional/.cache", problem: "uv could not reach a package source over the network.", setupCause: "network" });
      }
    }
    const runtime = new OfflineRuntime();
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: temporaryDirectory("tools"), runtimes: [runtime], stderrLogBytes: 0, logger: silentLogger });
    const result = await runner.run(specification("echo"), new AbortController().signal);
    const start = toolTurnStartMessage();
    const finished = toolTurnFinished({ turn: start.payload, result, runtime: runtime.identity, startMessageId: start.message_id, startedAt: new Date() });
    expect(finished.problem).toMatchObject({ code: "tool_environment_failed", detail: "uv could not reach a package source over the network.", details: { reason: "network" } });
  });

  it("refuses an SDK file that would take another file's place, or that is not one plain dmw name of the runtime (A-8)", async () => {
    const test = setUp();
    const spec = specification("echo");
    const sdk = (name: string): ToolRunSpecification => ({ ...spec, runId: specification("echo").runId, sdk: { ...spec.sdk, files: [{ name, text: "" }] } });
    const tool = { ...spec.tool, name: "dmw_tool", fileName: "dmw_tool.mjs" };
    await expect(test.run({ ...sdk("dmw_tool.mjs"), tool })).rejects.toThrow(/another file's place/);
    for (const name of ["dmw_node_launcher.mjs", "dmw/../x.mjs", "DMW_TOOL_SDK.mjs", "dmw_sdk.py", "dmw_sdk.mjs.", "json.mjs", "dmw_sdk.mjs:stream"]) {
      await expect(test.run(sdk(name)), name).rejects.toThrow(/SDK file/);
    }
    // Refused before any folder was made.
    const folders = runFoldersDirectory(test.dataDirectory);
    expect(fs.existsSync(folders) ? fs.readdirSync(folders) : []).toEqual([]);
  });

  it("stops a tool when the caller's stop signal fires", async () => {
    const test = setUp();
    const stop = new AbortController();
    const outcome = test.run(specification("sleep"), stop.signal);
    setTimeout(() => { stop.abort("cancel"); }, 300);
    expect(await outcome).toEqual({ kind: "stopped" });
  });

  it("keeps derived data by digest across runs and lets tools only read the models", async () => {
    const test = setUp();
    const digest = `sha256:${"ab".repeat(32)}`;
    const first = outputsOf(await test.run(specification("derived_data", {}, { digest, text: "an index" })));
    expect(first).toEqual({ found: null, write_models: "ERR_ACCESS_DENIED" });
    const second = outputsOf(await test.run(specification("derived_data", {}, { digest, text: "an index" })));
    expect(second["found"]).toBe("an index");
    const entry = path.join(toolLocalData(test.dataDirectory).derivedDataDirectory, "entries", "ab".repeat(32), "data.txt");
    expect(fs.readFileSync(entry, "utf8")).toBe("an index");
  });

  it("ends the tool when the connector's end of stdin closes, whatever SDK the run brought: the launcher's job (CN-12, A-9)", async () => {
    const dataDirectory = temporaryDirectory("tools");
    const runtime = new NodeToolRuntime();
    const spec = specification("wait_for_connector");
    const folder = prepareRunFolder(dataDirectory, spec.runId, {
      toolFileName: spec.tool.fileName,
      toolFileSuffix: runtime.toolFileSuffix,
      toolSource: spec.tool.source,
      launcherFiles: runtime.launcherFiles,
      sdkFiles: spec.sdk.files,
      requestText: spec.requestText,
    });
    writeRunFile(folder, runFileOf(folder, toolLocalData(dataDirectory), null, {}, {}));
    const child = spawnProcessTree(runtime.launch(folder, spec.limits, { readPaths: [folder.path], writePaths: [folder.outputDirectory] }));
    await new Promise((resolve) => setTimeout(resolve, 500));
    expect(child.exitCode).toBeNull();
    child.stdin.end();
    await waitForExit(child);
    expect(child.exitCode).toBe(70);
  });
});
