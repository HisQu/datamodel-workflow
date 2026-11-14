import { describe, expect, it } from "vitest";

import { codexModelCatalogue } from "../../src/capabilities/catalogues/codexModels.js";
import { modelCatalogueOf, readModelCatalogue } from "../../src/capabilities/catalogues/modelCatalogue.js";
import { parseConfiguration } from "../../src/config/loadConfiguration.js";
import { fakeModelCatalogueScript, temporaryDirectory } from "../support/fixtures.js";

const fakeCatalogue = fakeModelCatalogueScript.replaceAll("\\", "/");

function agentWithCatalogue(mode: string) {
  const configuration = parseConfiguration(
    `
[agents.fake]
command = ["${process.execPath.replaceAll("\\", "/")}", "unused.mjs"]
profile = "user"
model_catalogue = { command = ["${process.execPath.replaceAll("\\", "/")}", "${fakeCatalogue}", "${mode}"], format = "codex_models" }
`,
    "test.toml",
  );
  const agent = configuration.agents["fake"];
  if (agent === undefined) throw new Error("no agent");
  return agent;
}

describe("an agent's own model catalogue (CAP-1 reported)", () => {
  // Spec: F106 proposal section 7 supplies picker IDs and display names from visible catalogue rows, even without a window.
  it("lists visible models with provider names, leaving malformed identities out", () => {
    const parsed = codexModelCatalogue(JSON.stringify({ models: [
      { slug: "fictional-one", display_name: "Fictional One", context_window: 1000 },
      { slug: "fictional-two", display_name: "Fictional Two" },
      { slug: "hidden", display_name: "Hidden", visibility: "hide" },
      { slug: "m".repeat(201), display_name: "Invalid" },
      { slug: "no-name" },
      { slug: "long-name", display_name: "n".repeat(201) },
    ] }), "test catalogue");
    expect(parsed).toMatchObject({ models: [{ model_id: "fictional-one", display_name: "Fictional One" }, { model_id: "fictional-two", display_name: "Fictional Two" }] });
  });

  it("reads each listed model's stated window, counts refused rows and tells malformed output apart (R3-6)", () => {
    const parsed = codexModelCatalogue(
      JSON.stringify({
        models: [
          { slug: "m1", context_window: 1000 },
          { slug: "m2", context_window: 0 },
          { slug: "m3", visibility: "hide", context_window: 5 },
          { context_window: 7 },
          { slug: "m4" },
          "not a row",
        ],
      }),
      "codex debug models",
    );
    // A hidden model and one without a window are not refused; the other three are.
    expect(parsed).toEqual({ kind: "parsed", facts: [{ modelId: "m1", key: "context_tokens", value: 1000, evidence: "codex debug models: context_window" }], models: [], rejected: 3 });
    // The reviewer's three unusable rows.
    const unusable = JSON.stringify({ models: [{ slug: "", context_window: 1000 }, { slug: "fictional-b", context_window: "64000" }, { slug: "fictional-c", context_window: -1 }] });
    expect(codexModelCatalogue(unusable, "x")).toEqual({ kind: "parsed", facts: [], models: [], rejected: 3 });
    expect(codexModelCatalogue("not json", "x")).toEqual({ kind: "malformed" });
    expect(codexModelCatalogue(JSON.stringify([{ slug: "m1", context_window: 1 }]), "x")).toEqual({ kind: "malformed" });
  });

  it("runs the configured command with the agent's environment and names it without its folder", async () => {
    const read = await readModelCatalogue("fake", agentWithCatalogue("catalogue"), { dataDirectory: temporaryDirectory("catalogue"), timeoutMilliseconds: 10_000 });
    expect(read.kind).toBe("read");
    const facts = read.kind === "read" ? read.facts : [];
    expect(facts.map((fact) => `${fact.modelId ?? "*"} ${fact.key}=${String(fact.value)}`)).toEqual(["fake-model-a context_tokens=120000", "fake-model-b context_tokens=64000"]);
    expect(facts[0]?.evidence).toBe("codex_models catalogue of node: context_window");
  });

  // Spec: package codex-session-open (#203): a catalogue that was not read says why, in safe words only.
  it("gives no facts for a command that fails, hangs or floods its output, and says which", async () => {
    const options = { dataDirectory: temporaryDirectory("catalogue"), timeoutMilliseconds: 1_500 };
    const causes = { fail: "no_catalogue", hang: "timed_out", flood: "no_catalogue", not_json: "no_catalogue" };
    for (const [mode, cause] of Object.entries(causes)) {
      expect(await readModelCatalogue("fake", agentWithCatalogue(mode), options)).toEqual({ kind: "failed", cause });
    }
  });

  it("says a catalogue program that is not there did not start", async () => {
    const agent = { ...agentWithCatalogue("catalogue"), model_catalogue: { command: ["dmw-fictional-missing-codex"] as [string], format: "codex_models" as const } };
    expect(await readModelCatalogue("fake", agent, { dataDirectory: temporaryDirectory("catalogue"), timeoutMilliseconds: 1_500 })).toEqual({ kind: "failed", cause: "not_started" });
  });

  it("defaults to the program codex-acp's sessions run, the person's own Codex in CODEX_PATH (O-3); none without it or for another adapter", () => {
    const codex = parseConfiguration(`[agents.codex]
adapter = "@agentclientprotocol/codex-acp"
profile = "user"
`, "t.toml").agents["codex"];
    const claude = parseConfiguration(`[agents.claude]
adapter = "@agentclientprotocol/claude-agent-acp"
profile = "user"
`, "t.toml").agents["claude"];
    if (codex === undefined || claude === undefined) throw new Error("no agent");
    expect(modelCatalogueOf(codex, {})).toBeNull();
    expect(modelCatalogueOf(codex, { codex_path: "C:/tools/codex.exe" })).toEqual({
      catalogue: { command: ["C:/tools/codex.exe", "debug", "models"], format: "codex_models" },
      label: "codex_models catalogue of codex",
    });
    expect(modelCatalogueOf(claude, {})).toBeNull();
  });
});
