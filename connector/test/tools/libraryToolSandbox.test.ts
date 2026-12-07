/**
 * Spec: TR-B1b-01 item 3 (orchestrator, 28 Oct): every library tool runs once in the
 * connector's real sandbox before a historian's PC runs it. Round B's "Render the ontology
 * documentation" wrote a cache beside its installed package, which the sandbox refuses; it
 * passed every test that ran it outside the connector.
 *
 * Each tool runs as a historian's PC runs it: its pinned environment installed fresh (a new
 * data folder, so nothing cached is installed; uv's download cache is shared), the turn's
 * run specification as the connector makes it (`toolRunSpecificationOf`), the tool's own
 * declared limits, the real launcher and its grants, the server's own SDK, inputs sent as file
 * sets staged through the turn's file reads, and a workspace only where its fixture holds one. The fixture
 * (`server/seed/<library seed>/tool-fixtures/<tool file>.json`) is a request the server could
 * send, naming its tool; the server's tests/seed/test_tool_fixtures.py holds it to the tool's
 * interface and gives every tool of a library seed a fixture or a baseline entry with its reason.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import type { Logger } from "../../src/logging/logger.js";
import { turnInputDigest } from "../../src/protocol/canonicalJson.js";
import type { ToolRun, ToolRunStart } from "../../src/protocol/messages.js";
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
import { fixtureFileSetReader, gitCheckout, scopeFileSet, type ScopeUnit } from "../support/fileSetFixtures.js";
import { serverSdk } from "../support/toolTurnFixtures.js";

const seed = fileURLToPath(new URL("../../../server/seed", import.meta.url));

interface ToolFixture {
  /** The tool's file, by its path in the library seed that holds the fixture. */
  readonly tool: string;
  readonly parameters: Readonly<Record<string, JsonValue>>;
  readonly inputs: Readonly<Record<string, { readonly kind: string; readonly value: JsonValue }>>;
  readonly scopes?: Readonly<Record<string, { readonly scope: JsonValue; readonly units: readonly ScopeUnit[] }>>;
  readonly workspace?: Readonly<Record<string, string>>;
  readonly checkouts?: Readonly<Record<string, Readonly<Record<string, string>>>>;
}

/** Each library seed's fixtures, by the path below `seed/` of the tool each names. */
const fixtures = fs.readdirSync(seed).flatMap((library) => {
  const folder = path.join(seed, library, "tool-fixtures");
  if (!fs.existsSync(folder)) return [];
  return fs.readdirSync(folder).map((file) => {
    const fixture = JSON.parse(fs.readFileSync(path.join(folder, file), "utf8")) as ToolFixture;
    return { tool: `${library}/${fixture.tool}`, fixture };
  });
});

// The per-tool table below would pass with no rows.
if (fixtures.length === 0) throw new Error("No library tool has a fixture to run.");

describe("the library tools in the connector's sandbox", () => {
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
      const environments = new PythonEnvironments({ purpose: "tools", uv, pythonPreference: "managed", findLinks: [], torchBackend: "cpu", installTimeoutMilliseconds: 600_000, uvCacheDirectory: null, directory: toolEnvironmentsDirectory(dataDirectory), logger });
      const python = PythonToolRuntime.offer(uv, environments);
      if (python === null) throw new Error("uv was found but did not start.");
      return new ToolRunner({ modelFetchTimeoutMilliseconds: 60_000, dataDirectory, runtimes: [python, new NodeToolRuntime()], stderrLogBytes: 16_384, logger });
    };

    it.each(fixtures.map(({ tool, fixture }, index) => [tool, fixture, index] as const))("%s completes on its fixture", async (tool, fixture, index) => {
      const text = fs.readFileSync(path.join(seed, tool), "utf8");
      const blobId = gitBlobIdOf(text, 40);
      const reference = `0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a@${blobId}`;
      const details = toolDetailsOfFile(reference, text, null);
      if (details === null || details.limits === null) throw new Error(`${tool}: its header names no runtime or no limits.`);
      expect(details.model_use, "a tool that runs a model is in the baseline").toBe("none");

      const scopes = Object.fromEntries(Object.entries(fixture.scopes ?? {}).map(([name, given]) => [name, scopeFileSet(given.scope, given.units)]));
      const workspace = fixture.workspace === undefined && fixture.checkouts === undefined ? null : temporaryDirectory("library-tool-workspace");
      for (const [relative, body] of Object.entries(fixture.workspace ?? {})) writeFile(workspace, relative, body);
      for (const [relative, files] of Object.entries(fixture.checkouts ?? {})) {
        gitCheckout(Object.entries(files).map(([name, body]) => [name, Buffer.from(body, "utf8")] as const), path.join(workspace ?? "", relative));
      }

      // The request as the server writes it (`dmw-tool-request/2`): inline values, file sets, workspace files.
      const workspaceFiles = Object.fromEntries(Object.entries(fixture.inputs).flatMap(([name, given]) => {
        const file = given.kind === "workspace_file" ? (given.value as { readonly path?: unknown } | null)?.path : undefined;
        return typeof file === "string" ? [[name, file]] : [];
      }));
      const request = {
        format: "dmw-tool-request/2",
        tool: { name: details.tool_name, ref: reference },
        parameters: { ...fixture.parameters },
        inputs: {
          ...Object.fromEntries(Object.entries(fixture.inputs).map(([name, given]) => [name, name in workspaceFiles ? { value: given.value, workspace_file: true } : { value: given.value }])),
          ...Object.fromEntries(Object.entries(scopes).map(([name, scope]) => [name, { value: scope.descriptor, files: true }])),
        },
        model: null,
      };
      const sdk = serverSdk(details.runtime === "python" ? ".py" : ".mjs");
      const run: ToolRun = {
        tool: { ref: reference, blob_id: blobId, name: details.tool_name, file_name: `${details.tool_name}${path.extname(tool)}`, text },
        runtime: details.runtime,
        model_use: "none",
        limits: details.limits,
        run_digest: `sha256-jcs:${"ab".repeat(32)}`,
        // Only an uploaded output changes the run (an upload plan); the check asks whether it completes.
        outputs: {},
        sdk: { version: sdk.version, files: sdk.files.map((file) => ({ ...file })) as ToolRun["sdk"]["files"] },
        request: { text: JSON.stringify(request) },
        workspace_files: workspaceFiles,
        file_sets: Object.fromEntries(Object.entries(scopes).map(([name, scope]) => [name, scope.set.reference])),
      };
      const turn: ToolRunStart = {
        turn_id: `0192f0d0-5555-7000-8000-${String(index).padStart(12, "0")}`, attempt: 1,
        thread_id: "0192f0d0-3333-7000-8000-000000000003", project_id: "0192f0d0-4444-7000-8000-000000000004",
        request_entry_number: 2, based_on_entry_number: 1, step_key: "ad_hoc",
        route: { kind: "tool_runtime", runtime: run.runtime },
        permission_profile: workspace === null ? "dmw_tools_only" : "fixture-tools",
        run, input_digest: turnInputDigest(run), approval: "automatic",
      };
      const configuration = testConfiguration(workspace === null ? "" : workspaceProfile(workspace));
      const specification = toolRunSpecificationOf(turn, configuration);

      const sets = Object.fromEntries(Object.entries(scopes).map(([name, scope]) => [name, scope.set]));
      const result = await (await freshRunner()).run(specification, new AbortController().signal, null, fixtureFileSetReader(sets));

      expect(result.outcome, stderr.get(turn.turn_id) ?? "").toMatchObject({ kind: "completed" });
      // Spec: release 18 fixes the installer path: dmw_tools_only has no workspace;
      // the matcher joins ordered vocabulary parts and returns terms from their Turtle.
      if (tool === "library/items/tools/match-term-candidates.py") {
        expect(turn.permission_profile).toBe("dmw_tools_only");
        expect(specification.workspace).toBeNull();
        expect(specification.workspaceFiles).toEqual({});
        if (result.outcome.kind !== "completed") throw new Error("The installer matcher did not complete.");
        expect(result.outcome.outputs["candidates"]).toContain("https://fictional.example/taxonomy#Scribe");
        expect(result.outcome.outputs["candidates"]).toContain("Turtle sha256:eb2552972efc02cc5e84aa9755f73fc5962cad81d9743a46585f1d200ae48503");
        // Spec: RT-2 and RT-1 (4 Nov), with the real pinned RapidFuzz: an individual's trigger finds
        // it; "Ortwin de Sonstwo" shares only "de" with "día de la semana", which is no candidate.
        expect(result.outcome.outputs["candidates"]).toContain("https://fictional.example/taxonomy#vacant");
        expect(result.outcome.outputs["candidates"]).not.toContain("https://fictional.example/taxonomy#weekday");
      }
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
