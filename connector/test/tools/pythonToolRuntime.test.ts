import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { beforeEach, describe, expect, it } from "vitest";

import { silentLogger } from "../../src/logging/logger.js";
import { toolEnvironmentsDirectory } from "../../src/tools/offeredToolRuntimes.js";
import { PythonEnvironments } from "../../src/tools/python/pythonEnvironments.js";
import { PythonToolRuntime } from "../../src/tools/python/pythonToolRuntime.js";
import { toolLocalData } from "../../src/tools/localData.js";
import { runFoldersDirectory } from "../../src/tools/runFolder.js";
import { runFolderVariable } from "../../src/tools/toolEnvironment.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import type { JsonValue, ToolOutputUploader, ToolRunResult, ToolRunSpecification } from "../../src/tools/toolRunTypes.js";
import { systemUv, temporaryDirectory, uvIsInstalled } from "../support/fixtures.js";
import { serverSdk } from "../support/toolTurnFixtures.js";

const fakePythonToolSource = fs.readFileSync(fileURLToPath(new URL("../fakes/fakePythonTool.py", import.meta.url)), "utf8");
const fakeToolReference = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb2@0123456789abcdef0123456789abcdef01234567";

let runCounter = 0;
/** The inputs every run's request names, as a tool reads them. */
const fictionalInputs = { units: [{ unit: "urn:example:unit:1", text: "Gerold Erdacht, Bf. v. Sonstwo." }] };

function specification(behaviour: string, changes: Partial<ToolRunSpecification> = {}, parameters: Record<string, JsonValue> = {}): ToolRunSpecification {
  runCounter += 1;
  // Each workspace input as the server names it in `request.json` (`dmw-tool-request/2`).
  const workspaceInputs = Object.fromEntries(Object.entries(changes.workspaceFiles ?? {}).map(([name, file]) => [name, { value: { path: file }, workspace_file: true }]));
  return {
    runId: `0192f0d0-9999-7000-8000-${String(runCounter).padStart(12, "0")}`,
    runtime: "python",
    tool: { name: "fake_python_tool", reference: fakeToolReference, fileName: "fake_python_tool.py", source: fakePythonToolSource },
    sdk: serverSdk(".py"),
    requestText: JSON.stringify({
      format: "dmw-tool-request/2",
      tool: { name: "fake_python_tool", ref: fakeToolReference },
      parameters: { behaviour, ...parameters },
      inputs: { units: { value: fictionalInputs.units }, ...workspaceInputs },
      model: null,
    }),
    fileSets: {},
    stagingBudget: { maximumBytes: 64 * 1024 * 1024, maximumFiles: 1000 },
    model: null,
    workspaceFiles: {},
    workspaceRoot: null,
    maximumWorkspaceFileBytes: 1024 * 1024,
    limits: { timeoutMilliseconds: 30_000, memoryMegabytes: 256, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 64 * 1024, threads: 3 },
    workspace: null,
    uploads: {},
    ...changes,
  };
}

/** Each test owns its runtime folder; uv retains the downloaded wheel cache. */
let dataDirectory: string;
let runner: ToolRunner;
let pythonRuntime: PythonToolRuntime;

function outputsOf(result: ToolRunResult): Readonly<Record<string, JsonValue>> {
  if (result.outcome.kind !== "completed") throw new Error(`Expected a completed run, got ${JSON.stringify(result.outcome)}.`);
  return result.outcome.outputs;
}

/** A folder of the user's with one fictional note, outside every run folder. */
function userFolder(): { folder: string; note: string } {
  const folder = temporaryDirectory("python-user-folder");
  const note = path.join(folder, "notes.txt");
  fs.writeFileSync(note, "A fictional private note.", "utf8");
  return { folder, note };
}

describe.skipIf(!uvIsInstalled())("the tool runner with the Python runtime", () => {
  beforeEach(async () => {
    dataDirectory = temporaryDirectory("python-tools");
    const uv = await systemUv();
    const environments = new PythonEnvironments({
      purpose: "tools",
      uv,
      pythonPreference: "managed",
      findLinks: [],
      torchBackend: "cpu",
      installTimeoutMilliseconds: 300_000,
      uvCacheDirectory: null,
      directory: toolEnvironmentsDirectory(dataDirectory),
      logger: silentLogger,
    });
    const runtime = PythonToolRuntime.offer(uv, environments);
    if (runtime === null) throw new Error("uv was found but did not start.");
    pythonRuntime = runtime;
    runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [runtime], stderrLogBytes: 4096, logger: silentLogger, outputCheckMilliseconds: 50 });
  }, 300_000);

  const run = (spec: ToolRunSpecification, stop = new AbortController().signal, uploader: ToolOutputUploader | null = null) => runner.run(spec, stop, uploader);

  it("installs the tool's environment once, runs the tool isolated, and names the environment in its identity", async () => {
    const spec = specification("echo");
    const first = await run(spec);
    const outputs = outputsOf(first);
    expect(outputs["echoed"]).toEqual(fictionalInputs);
    expect(outputs["tool"]).toEqual({ name: "fake_python_tool", ref: fakeToolReference });
    expect(outputs["sdk_version"]).toBe(spec.sdk.version);
    expect(outputs["isolated"]).toBe(1);
    expect(first.runtime).toMatchObject({ runtime: "python" });
    expect(first.sdkDigest).toMatch(/^sha256-jcs:[0-9a-f]{64}$/);
    expect(first.runtime?.runtime_version).toMatch(/^3\.\d+\.\d+$/);
    expect(first.runtime?.environment_digest).toBe(`sha256:${createHash("sha256").update("").digest("hex")}`);
    const again = await run(specification("echo"));
    expect(again.runtime).toEqual(first.runtime);
    expect(fs.readdirSync(toolEnvironmentsDirectory(dataDirectory))).toHaveLength(1);
    expect(fs.readdirSync(runFoldersDirectory(dataDirectory))).toEqual([]);
  }, 300_000);

  it("gives the tool an empty environment: only the run folder and its limits", async () => {
    process.env["DMW_TEST_FICTIONAL_API_KEY"] = "sk-fictional-0000";
    try {
      const environment = outputsOf(await run(specification("echo")))["environment"] as Record<string, string>;
      const names = Object.entries(environment).filter(([, value]) => value !== "").map(([name]) => name.toUpperCase());
      expect(names).not.toContain("DMW_TEST_FICTIONAL_API_KEY");
      expect(names).toContain(runFolderVariable);
      // Spec: #207's last box (slice 9, built provisionally): the numeric libraries start as many threads as the step has cores.
      const threadVariables = ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "RAYON_NUM_THREADS"];
      const allowed = new Set([runFolderVariable, "DMW_MEMORY_LIMIT_MEGABYTES", "DMW_READ_PATHS", "DMW_WRITE_PATHS", "SYSTEMROOT", "TMP", "TEMP", "TMPDIR", "LC_CTYPE", ...threadVariables]);
      expect(names.filter((name) => !allowed.has(name))).toEqual([]);
      for (const variable of threadVariables) expect(environment[variable]).toBe("3");
    } finally {
      Reflect.deleteProperty(process.env, "DMW_TEST_FICTIONAL_API_KEY");
    }
  });

  it("gives the tool a temporary folder of its own, inside the run folder", async () => {
    const outputs = outputsOf(await run(specification("temporary_file")));
    expect(outputs["written"]).toBe(true);
    expect(outputs["folder"]).toMatch(/[\\/]tmp$/);
  });

  it("refuses, by declaration, reads and listings outside the run, writes outside out/, processes and the network", async () => {
    const { note } = userFolder();
    const outputs = outputsOf(await run(specification("probe_permissions", {}, { outside_file: note })));
    expect(outputs).toEqual({
      read_outside: "denied",
      write_outside_out: "denied",
      write_outside_file: "denied",
      list_outside: "denied",
      child_process: "denied",
      network: "denied",
      write_in_out: "allowed",
    });
  });

  it("lets a tool read an opted-in workspace", async () => {
    const { folder, note } = userFolder();
    const outputs = outputsOf(await run(specification("probe_permissions", { workspace: { path: folder, access: "read" } }, { outside_file: note })));
    expect(outputs).toMatchObject({ read_outside: "allowed", write_outside_file: "denied", child_process: "denied" });
  });

  it("reports an uncaught refusal as access_denied, a non-zero exit as a failure", async () => {
    const { note } = userFolder();
    expect((await run(specification("read_outside", {}, { outside_file: note }))).outcome).toMatchObject({ kind: "failed", reason: "access_denied" });
    expect((await run(specification("exit_code"))).outcome).toEqual({ kind: "failed", reason: "exited_with_error", exitCode: 3 });
  });

  it("limits the memory a tool really uses, not the address space its threads and libraries reserve (#208)", async () => {
    expect(outputsOf(await run(specification("reserve_without_using")))).toMatchObject({ threads: 64 });
  }, 60_000);

  // Windows refuses the allocation itself (the job object); elsewhere a parent outside the tool's interpreter watches it.
  it.skipIf(process.platform === "win32")("stops a tool past its memory limit while a native call holds its interpreter (#208)", async () => {
    const limits = { timeoutMilliseconds: 20_000, memoryMegabytes: 256, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 64 * 1024, threads: 1 };
    expect((await run(specification("hold_memory_in_native_code", { limits }))).outcome).toMatchObject({ kind: "failed", reason: "memory_exhausted" });
  }, 60_000);

  it("caps the tool's memory and kills a tool past its time", async () => {
    const limits = { timeoutMilliseconds: 30_000, memoryMegabytes: 128, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 64 * 1024, threads: 1 };
    expect((await run(specification("exhaust_memory", { limits }))).outcome).toMatchObject({ kind: "failed", reason: "memory_exhausted" });
    const started = Date.now();
    expect((await run(specification("sleep", { limits: { ...limits, timeoutMilliseconds: 1500 } }))).outcome).toEqual({ kind: "timed_out" });
    expect(Date.now() - started).toBeLessThan(15_000);
  }, 60_000);

  it("reads models from a model folder the PC owner linked elsewhere", async () => {
    const shared = temporaryDirectory("python-shared-models");
    fs.writeFileSync(path.join(shared, "fictional-model.txt"), "shared fictional weights", "utf8");
    const linkedData = temporaryDirectory("python-linked-models");
    fs.symlinkSync(shared, toolLocalData(linkedData).modelDirectory, "junction");
    const linked = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory: linkedData, runtimes: [pythonRuntime], stderrLogBytes: 4096, logger: silentLogger });
    const digest = `sha256:${"ef".repeat(32)}`;
    const outputs = outputsOf(await linked.run(specification("derived_data", {}, { digest, text: "an index" }), new AbortController().signal));
    expect(outputs["model"]).toBe("shared fictional weights");
    expect(outputs["write_models"]).toBe("denied");
  });

  it("keeps derived data by digest across runs and lets tools only read the models", async () => {
    const local = toolLocalData(dataDirectory);
    fs.writeFileSync(path.join(local.modelDirectory, "fictional-model.txt"), "fictional weights", "utf8");
    const digest = `sha256:${"cd".repeat(32)}`;
    const first = outputsOf(await run(specification("derived_data", {}, { digest, text: "an index" })));
    expect(first).toEqual({ found: null, model: "fictional weights", write_models: "denied", bad_digest: "refused" });
    const second = outputsOf(await run(specification("derived_data", {}, { digest, text: "an index" })));
    expect(second["found"]).toBe("an index");
    expect(fs.readFileSync(path.join(local.derivedDataDirectory, "work", "fake-tool", "state.txt"), "utf8")).toBe("kept");
  });

  it("copies a workspace file into the run folder, hashes it and reports it", async () => {
    const { folder } = userFolder();
    fs.mkdirSync(path.join(folder, "reports"));
    fs.writeFileSync(path.join(folder, "reports", "fabelwerk.txt"), "A fictional report.", "utf8");
    const result = await run(specification("workspace_file", { workspaceFiles: { report: "reports/fabelwerk.txt" }, workspaceRoot: folder }));
    const sha256 = `sha256:${createHash("sha256").update("A fictional report.").digest("hex")}`;
    expect(result.inputFiles).toEqual({ report: { path: "reports/fabelwerk.txt", sha256, size_bytes: 19 } });
    const outputs = outputsOf(result);
    expect(outputs["text"]).toBe("A fictional report.");
    expect(outputs["value"]).toMatchObject({ path: "reports/fabelwerk.txt", sha256, size_bytes: 19 });
  });

  it("refuses a workspace file that is missing, outside the workspace or without a workspace", async () => {
    const { folder } = userFolder();
    const missing = await run(specification("workspace_file", { workspaceFiles: { report: "reports/none.pdf" }, workspaceRoot: folder }));
    expect(missing.outcome).toMatchObject({ kind: "failed", reason: "input_unavailable" });
    const outside = await run(specification("workspace_file", { workspaceFiles: { report: "../notes.txt" }, workspaceRoot: path.join(folder, "sub") }));
    expect(outside.outcome).toMatchObject({ kind: "failed", reason: "input_unavailable" });
    const none = await run(specification("workspace_file", { workspaceFiles: { report: "notes.txt" }, workspaceRoot: null }));
    expect(none.outcome).toMatchObject({ kind: "failed", reason: "input_unavailable" });
  });

  it("uploads a declared output's file and puts its digest into the value", async () => {
    const received: { output: string; bytes: Buffer }[] = [];
    const uploader: ToolOutputUploader = (output, file) => {
      const bytes = fs.readFileSync(file);
      received.push({ output, bytes });
      return Promise.resolve({ sha256: `sha256:${createHash("sha256").update(bytes).digest("hex")}`, size_bytes: bytes.length });
    };
    const spec = specification("upload", { uploads: { corpus: { field: "documents", maximumBytes: 1024 } } });
    const outputs = outputsOf(await run(spec, new AbortController().signal, uploader));
    expect(received.map((upload) => upload.output)).toEqual(["corpus"]);
    const bytes = received[0]?.bytes ?? Buffer.alloc(0);
    expect(outputs["corpus"]).toEqual({
      documents: { sha256: `sha256:${createHash("sha256").update(bytes).digest("hex")}`, size_bytes: bytes.length },
      document_count: 1,
      segmentation: null,
    });
    const lying: ToolOutputUploader = () => Promise.resolve({ sha256: `sha256:${"0".repeat(64)}`, size_bytes: 1 });
    expect((await run(specification("upload", { uploads: spec.uploads }), new AbortController().signal, lying)).outcome).toMatchObject({ kind: "failed", reason: "upload_failed" });
    expect((await run(specification("upload", { uploads: spec.uploads }))).outcome).toMatchObject({ kind: "failed", reason: "upload_failed" });
  });

  it("refuses a tool whose script block is not pinned, before anything runs", async () => {
    const unpinned = fakePythonToolSource.replace("dependencies = []", 'dependencies = ["requests>=2"]');
    const spec = specification("echo");
    const result = await run({ ...spec, tool: { ...spec.tool, source: unpinned } });
    expect(result.outcome).toMatchObject({ kind: "failed", reason: "environment_failed" });
  });
});
