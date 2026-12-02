// /// dmw-tool
// format = "dmw-tool/1"
// item_id = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a"
// name = "fake_tool"
// description = "A scripted tool for the connector's tests; the parameter behaviour picks what it does."
// runtime = "node"
// model_use = "none"
// ///
// Run in a run folder next to the SDK the server sent, so "./dmw-tool-sdk.mjs" resolves there.
import fs from "node:fs";
import path from "node:path";

import { derivedData, model, modelFolder, readRequest, reportProgress, scopeDigest, sdkVersion, writeResult } from "./dmw-tool-sdk.mjs";

const request = readRequest();
const { behaviour, outside_file: outsideFile } = request.parameters;
const runFolder = process.env.DMW_RUN_FOLDER;

function attempt(action) {
  try {
    action();
    return "allowed";
  } catch (error) {
    return error.code ?? error.name;
  }
}

switch (behaviour) {
  case "expand":
    writeResult({ expanded: request.inputs.units.map((unit) => ({ ...unit, text: unit.text.replaceAll("Kl.", "Kloster") })) });
    break;
  case "embed":
    // As a local embedding tool: reads the model it was handed, contacts nothing.
    writeResult({ expanded: request.inputs.units.map((unit) => ({ ...unit, text: `${model().id}@${model().revision}` })) });
    break;
  case "undeclared_output":
    // A name of the tool's own choosing, shaped like a credential: it must not reach the Run.
    writeResult({ expanded: [], "Bearer abc": true });
    break;
  case "staged":
    // What the SDK reads from a staged file set: its units in order, and the scope's digest.
    writeResult({ expanded: [{ units: [...request.inputs.source], length: request.inputs.source.length, scope_digest: scopeDigest("source") }] });
    break;
  case "echo":
    writeResult({ echoed: request.inputs, tool: request.tool, workspace: request.workspace, model: model(), environment: process.env, sdk_version: sdkVersion });
    break;
  case "probe_permissions": {
    const { spawnSync } = await import("node:child_process");
    const { Worker } = await import("node:worker_threads");
    writeResult({
      read_outside: attempt(() => fs.readFileSync(outsideFile, "utf8")),
      write_outside_out: attempt(() => fs.writeFileSync(path.join(runFolder, "planted.txt"), "x")),
      write_outside_file: attempt(() => fs.writeFileSync(`${outsideFile}.copy`, "x")),
      child_process: attempt(() => spawnSync(process.execPath, ["--version"])),
      worker: attempt(() => new Worker("0", { eval: true })),
    });
    break;
  }
  case "read_outside":
    writeResult({ text: fs.readFileSync(outsideFile, "utf8") });
    break;
  case "sleep":
    await new Promise((resolve) => setTimeout(resolve, 60_000));
    break;
  case "report_progress":
    for (const done of [1, 2]) {
      reportProgress(done, 2);
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
    writeResult({ expanded: [] });
    break;
  case "exhaust_heap": {
    const kept = [];
    for (;;) kept.push(new Array(100_000).fill(kept.length));
  }
  case "large_output":
    fs.writeFileSync(path.join(runFolder, "out", "large.bin"), Buffer.alloc(2 * 1024 * 1024));
    writeResult({ done: true });
    break;
  case "runaway_output": {
    const chunk = Buffer.alloc(256 * 1024);
    const file = fs.openSync(path.join(runFolder, "out", "runaway.bin"), "w");
    for (;;) {
      fs.writeSync(file, chunk);
      await new Promise((resolve) => setTimeout(resolve, 5));
    }
  }
  case "derived_data": {
    const entry = path.join(derivedData(request.parameters.digest), "data.txt");
    const found = fs.existsSync(entry) ? fs.readFileSync(entry, "utf8") : null;
    fs.writeFileSync(entry, request.parameters.text, "utf8");
    writeResult({
      found,
      write_models: attempt(() => fs.writeFileSync(path.join(modelFolder(), "planted.txt"), "x")),
    });
    break;
  }
  case "exit_code":
    process.stderr.write("A fictional failure.\n");
    process.exit(3);
    break;
  case "write_stderr_and_exit":
    process.stderr.write(request.parameters.stderr);
    process.exit(request.parameters.exit_code);
    break;
  case "no_result":
    break;
  case "invalid_result":
    fs.writeFileSync(path.join(runFolder, "out", "result.json"), "{not json", "utf8");
    break;
  case "wait_for_connector":
    setInterval(() => undefined, 1000);
    break;
  default:
    throw new Error(`Unknown behaviour ${behaviour}`);
}
