import path from "node:path";

import { describe, expect, it } from "vitest";

import { silentLogger } from "../../src/logging/logger.js";
import { PythonEnvironments } from "../../src/tools/python/pythonEnvironments.js";
import { PythonToolRuntime } from "../../src/tools/python/pythonToolRuntime.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import { systemUv, temporaryDirectory, uvIsInstalled } from "../support/fixtures.js";
import { serverSdk } from "../support/toolTurnFixtures.js";

// Opt in: downloads the CPU numeric stack once; uv's cache is retained for later runs.
const enabled = process.env["DMW_TEST_NUMERIC"] === "1" && uvIsInstalled();
const modelCache = process.env["DMW_TEST_EMBEDDING_MODEL_CACHE"];
const header = `# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy==2.3.4", "faiss-cpu==1.12.0", "torch==2.8.0", "embedding[encode,faiss]==0.5.1","sentence-transformers==5.1.2"]
# [tool.uv]
# exclude-newer = "2026-10-01T00:00:00Z"
# ///
`;

describe.skipIf(!enabled)("numeric wheels in the confined Python tool runtime (slow)", () => {
  it("imports numpy, FAISS and CPU torch before the tool timeout, then builds a real index when a model is provisioned", async () => {
    const dataDirectory = temporaryDirectory("numeric-runtime");
    const uv = await systemUv();
    const environments = new PythonEnvironments({ purpose: "tools", uv, pythonPreference: "managed",
      findLinks: [path.resolve("../.local/dmw/wheels")], torchBackend: "cpu", installTimeoutMilliseconds: 600_000,
      uvCacheDirectory: null, directory: path.join(dataDirectory, "environments"), logger: silentLogger });
    const runtime = PythonToolRuntime.offer(uv, environments);
    if (runtime === null) throw new Error("uv could not start");
    const runner = new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [runtime], stderrLogBytes: 16000, logger: silentLogger });
    const body = `import numpy as np
import faiss
import torch
from dmw_tool_sdk import write_result, read_request, OUTPUT_DIRECTORY
assert torch.ones(2, device="cpu").sum().item() == 2
index = faiss.IndexFlatL2(2)
index.add(np.array([[1, 2]], dtype="float32"))
assert index.ntotal == 1
`;
    const source = header + body + (modelCache === undefined ? 'write_result({"imports": True})' : `
import json
from embedding.cli import main
corpus = OUTPUT_DIRECTORY / "corpus.jsonl"
corpus.write_text("\\n".join(json.dumps({"document_key": str(i), "project_id": "fictional", "corpus_id": "tiny", "document_id": str(i), "revision": "1", "text": text}) for i, text in enumerate(["The fictional town of Sonstwo has a library.", "A fictional dragon guards a bridge."])), encoding="utf-8")
report = OUTPUT_DIRECTORY / "build.json"
code = main(["index", "build", "--backend", "faiss", "--device", "cpu", "--model-cache", read_request()["parameters"]["model_cache"], "--documents", str(corpus), "--index", str(OUTPUT_DIRECTORY / "tiny.faiss"), "--output", str(report)])
assert code == 0
result = json.loads(report.read_text(encoding="utf-8"))
assert result["index"]["document_count"] == 2
write_result({"imports": True, "documents": result["index"]["document_count"]})
`);
    const result = await runner.run({ runId: "0192f0d0-9999-7000-8000-000000000099", runtime: "python",
      tool: { name: "numeric_probe", reference: "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8bb2@0123456789abcdef0123456789abcdef01234567", fileName: "numeric_probe.py", source },
      sdk: serverSdk(".py"), fileSets: {}, stagingBudget: { maximumBytes: 1024 * 1024, maximumFiles: 10 },
      requestText: JSON.stringify({ format: "dmw-tool-request/2", tool: { name: "numeric_probe", ref: "numeric_probe" }, parameters: modelCache === undefined ? {} : { model_cache: modelCache }, inputs: {}, model: null }),
      model: null, workspaceFiles: {}, workspaceRoot: null,
      maximumWorkspaceFileBytes: 1024, workspace: modelCache === undefined ? null : { path: modelCache, access: "read" }, uploads: {},
      limits: { timeoutMilliseconds: modelCache === undefined ? 30_000 : 120_000, memoryMegabytes: 8192, maximumOutputBytes: 1024 * 1024, maximumResultBytes: 4096, threads: 2 },
    }, new AbortController().signal);
    expect(result.outcome).toEqual({ kind: "completed", outputs: modelCache === undefined ? { imports: true } : { imports: true, documents: 2 } });
  }, 900_000);
});
