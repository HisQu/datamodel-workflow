/**
 * Spec: TR-B1b-01 item 3 (orchestrator, 28 Oct): every library tool runs once in the
 * connector's real sandbox before a historian's PC runs it. Round B's "Render the ontology
 * documentation" wrote a cache beside its installed package, which the sandbox refuses; it
 * passed every test that ran it outside the connector.
 *
 * Each tool runs as a historian's PC runs it: its pinned environment installed fresh (a new
 * data folder, so nothing cached is installed; uv's download cache is shared), the turn's
 * run specification as the connector makes it (`toolRunSpecificationOf`), the tool's own
 * declared limits, the real launcher and its grants, inputs sent by reference staged through
 * the turn's source reads, and a workspace only where its fixture holds one. The fixture
 * (`server/seed/<library>/tool-fixtures/<tool file>.json`) is a request the server could
 * send; the server's tests/seed/test_tool_fixtures.py holds it to the tool's interface. A
 * tool that can't run yet is in the baseline next to this file, with its reason.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { parse as parseToml } from "smol-toml";
import { describe, expect, it } from "vitest";

import type { Logger } from "../../src/logging/logger.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import type { ToolRunRequest, ToolTurnStart, ToolValueKind } from "../../src/protocol/messages.js";
import { toolDetailsOfFile } from "../../src/tools/consent/toolDetails.js";
import { gitBlobIdOf } from "../../src/tools/gitBlobId.js";
import { NodeToolRuntime } from "../../src/tools/node/nodeToolRuntime.js";
import { toolEnvironmentsDirectory } from "../../src/tools/offeredToolRuntimes.js";
import { PythonEnvironments } from "../../src/tools/python/pythonEnvironments.js";
import { PythonToolRuntime } from "../../src/tools/python/pythonToolRuntime.js";
import { ToolRunner } from "../../src/tools/toolRunner.js";
import type { JsonValue } from "../../src/tools/toolRunTypes.js";
import { toolRunSpecificationOf } from "../../src/turns/toolTurnSpecification.js";
import { systemUv, temporaryDirectory, testConfiguration, uvIsInstalled } from "../support/fixtures.js";
import { fixtureSourceReader, frozenScope, sourceVersionRepository, type ScopeUnit } from "../support/sourceFixtures.js";

const seed = fileURLToPath(new URL("../../../server/seed", import.meta.url));
/** The libraries whose tools projects run: DMW's library (a project seed's own tools are its own). */
const libraries = ["library"] as const;
const baselineFile = fileURLToPath(new URL("./libraryToolSandbox.baseline.toml", import.meta.url));

interface ToolFixture {
  readonly parameters: Readonly<Record<string, JsonValue>>;
  readonly inputs: Readonly<Record<string, { readonly kind: string; readonly value: JsonValue }>>;
  readonly scopes?: Readonly<Record<string, { readonly scope: JsonValue; readonly units: readonly ScopeUnit[] }>>;
  readonly workspace?: Readonly<Record<string, string>>;
  readonly checkouts?: Readonly<Record<string, Readonly<Record<string, string>>>>;
}

const tools = libraries.flatMap((library) => fs.readdirSync(path.join(seed, library, "items", "tools")).map((file) => `${library}/${file}`));
const ratchet = new Map((parseToml(fs.readFileSync(baselineFile, "utf8"))["tools"] as { path: string; reason: string }[]).map((entry) => [entry.path, entry.reason]));
const fixtureFile = (tool: string): string => {
  const [library = "", file = ""] = tool.split("/");
  return path.join(seed, library, "tool-fixtures", `${file}.json`);
};
const runnable = tools.filter((tool) => !ratchet.has(tool));

describe("the library tools in the connector's sandbox", () => {
  it("has a fixture for every library tool not in the baseline, and a baseline of tools that exist", () => {
    expect(runnable.filter((tool) => !fs.existsSync(fixtureFile(tool)))).toEqual([]);
    expect([...ratchet.keys()].filter((tool) => !tools.includes(tool))).toEqual([]);
    expect([...ratchet].filter(([tool, reason]) => fs.existsSync(fixtureFile(tool)) || reason.trim() === "")).toEqual([]);
    const fixtures = libraries.flatMap((library) => {
      const folder = path.join(seed, library, "tool-fixtures");
      return fs.existsSync(folder) ? fs.readdirSync(folder).map((file) => `${library}/${file.replace(/\.json$/, "")}`) : [];
    });
    expect(fixtures.filter((tool) => !tools.includes(tool))).toEqual([]);
  });

  describe.skipIf(!uvIsInstalled())("each runnable tool, once", () => {
    const stderr = new Map<string, string>();
    const logger: Logger = {
      log: (_level, event, fields) => { if (event === "tool_stderr") stderr.set(String(fields?.["turn_id"]), String(fields?.["stderr_tail"])); },
      child: () => logger,
    };
    /** A runner on a new data folder, so the tool's environment is installed fresh. */
    const freshRunner = async (): Promise<ToolRunner> => {
      const dataDirectory = temporaryDirectory("library-tool-sandbox");
      const uv = await systemUv();
      const environments = new PythonEnvironments({ purpose: "tools", uv, pythonPreference: "managed", findLinks: [], installTimeoutMilliseconds: 600_000, uvCacheDirectory: null, directory: toolEnvironmentsDirectory(dataDirectory), logger });
      const python = PythonToolRuntime.offer(uv, environments);
      if (python === null) throw new Error("uv was found but did not start.");
      return new ToolRunner({ dataDirectory, runtimes: [python, new NodeToolRuntime()], stderrLogBytes: 16_384, logger });
    };

    it.each(runnable.map((tool, index) => [tool, index] as const))("%s completes on its fixture", async (tool, index) => {
      const [library = "", file = ""] = tool.split("/");
      const text = fs.readFileSync(path.join(seed, library, "items", "tools", file), "utf8");
      const blobId = gitBlobIdOf(text, 40);
      const reference = `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${blobId}`;
      const details = toolDetailsOfFile(reference, text, null);
      if (details === null || details.limits === null) throw new Error(`${tool}: its header names no runtime or no limits.`);
      expect(details.model_use, "a tool that runs a model is in the baseline").toBe("none");
      const fixture = JSON.parse(fs.readFileSync(fixtureFile(tool), "utf8")) as ToolFixture;

      const scopes = Object.fromEntries(Object.entries(fixture.scopes ?? {}).map(([name, given]) => [name, frozenScope(given.scope, given.units)]));
      const workspace = fixture.workspace === undefined && fixture.checkouts === undefined ? null : temporaryDirectory("library-tool-workspace");
      for (const [relative, body] of Object.entries(fixture.workspace ?? {})) writeFile(workspace, relative, body);
      for (const [relative, files] of Object.entries(fixture.checkouts ?? {})) {
        sourceVersionRepository(Object.entries(files).map(([name, body]) => [name, "100644", Buffer.from(body, "utf8")] as const), [], undefined, path.join(workspace ?? "", relative));
      }

      const values = {
        ...fixture.inputs,
        ...Object.fromEntries(Object.entries(scopes).map(([name, scope]) => [name, { kind: "text_units", value: scope.descriptor as unknown as JsonValue }])),
      };
      const request: ToolRunRequest = {
        tool: { ref: reference, blob_id: blobId, name: details.tool_name, file_name: `${details.tool_name}${path.extname(file)}`, text },
        runtime: details.runtime as ToolRunRequest["runtime"],
        model_use: "none",
        parameters: { ...fixture.parameters },
        inputs: Object.fromEntries(Object.entries(values).map(([name, given]) => [name, { kind: given.kind as ToolValueKind, value: given.value, digest: turnInputDigest(given.value) }])),
        // Only an uploaded output changes the run (an upload plan); the check asks whether it completes.
        outputs: {},
        limits: details.limits,
        run_digest: `sha256-jcs:${"ab".repeat(32)}`,
      };
      const turn: ToolTurnStart = {
        turn_id: `0192f0d0-5555-7000-8000-${String(index).padStart(12, "0")}`, attempt: 1,
        thread_id: "0192f0d0-3333-7000-8000-000000000003", project_id: "0192f0d0-4444-7000-8000-000000000004",
        request_entry_number: 2, based_on_entry_number: 1, step_key: "ad_hoc",
        route: { kind: "tool_runtime", runtime: request.runtime },
        permission_profile: workspace === null ? "dmw_tools_only" : "fixture-tools",
        tool: request, input_digest: turnInputDigest(request),
      };
      const configuration = testConfiguration(workspace === null ? "" : workspaceProfile(workspace));

      const result = await (await freshRunner()).run(toolRunSpecificationOf(turn, configuration), new AbortController().signal, null, fixtureSourceReader(scopes));

      expect(result.outcome, stderr.get(turn.turn_id) ?? "").toMatchObject({ kind: "completed" });
    }, 900_000);
  });
});

function writeFile(root: string | null, relative: string, body: string): void {
  if (root === null) throw new Error("A workspace file without a workspace.");
  const destination = path.join(root, relative);
  fs.mkdirSync(path.dirname(destination), { recursive: true });
  fs.writeFileSync(destination, body, "utf8");
}

/** A permission profile whose workspace is `folder`, opened to reviewed tools for reading (Q-81). */
function workspaceProfile(folder: string): string {
  return `
[workspaces.fixture]
path = "${folder.replaceAll("\\", "/")}"

[permission_profiles.fixture-tools]
workspace = "fixture"
read = "deny"
write = "deny"
execute = "deny"
fetch = "deny"
item_tools_workspace = "read"
`;
}
