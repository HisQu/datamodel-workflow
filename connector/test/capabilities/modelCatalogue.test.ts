import { describe, expect, it } from "vitest";

import { codexModelFacts } from "../../src/capabilities/catalogues/codexModels.js";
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
  it("reads each listed model's stated context window and nothing it does not state", () => {
    const facts = codexModelFacts(
      JSON.stringify({ models: [{ slug: "m1", context_window: 1000 }, { slug: "m2", context_window: 0 }, { slug: "m3", visibility: "hide", context_window: 5 }, { context_window: 7 }] }),
      "codex debug models",
    );
    expect(facts).toEqual([{ modelId: "m1", key: "context_tokens", value: 1000, evidence: "codex debug models: context_window" }]);
    expect(codexModelFacts("not json", "x")).toEqual([]);
    expect(codexModelFacts(JSON.stringify([{ slug: "m1", context_window: 1 }]), "x")).toEqual([]);
  });

  it("runs the configured command with the agent's environment and names it without its folder", async () => {
    const read = await readModelCatalogue("fake", agentWithCatalogue("catalogue"), { dataDirectory: temporaryDirectory("catalogue"), timeoutMilliseconds: 10_000 });
    expect(read.kind).toBe("read");
    const facts = read.kind === "read" ? read.facts : [];
    expect(facts.map((fact) => `${fact.modelId ?? "*"} ${fact.key}=${String(fact.value)}`)).toEqual(["fake-model-a context_tokens=120000", "fake-model-b context_tokens=64000"]);
    expect(facts[0]?.evidence).toMatch(/^node fakeModelCatalogue\.mjs catalogue: context_window$/);
  });

  it("gives no facts for a command that fails, hangs or floods its output", async () => {
    const options = { dataDirectory: temporaryDirectory("catalogue"), timeoutMilliseconds: 1_500 };
    for (const mode of ["fail", "hang", "flood"]) {
      expect(await readModelCatalogue("fake", agentWithCatalogue(mode), options)).toEqual({ kind: "failed" });
    }
  });

  it("defaults to the program codex-acp's sessions run: CODEX_PATH, else its own @openai/codex; none for another adapter", () => {
    const codex = parseConfiguration(`[agents.codex]\nadapter = "@agentclientprotocol/codex-acp"\nprofile = "user"\n`, "t.toml").agents["codex"];
    const claude = parseConfiguration(`[agents.claude]\nadapter = "@agentclientprotocol/claude-agent-acp"\nprofile = "user"\n`, "t.toml").agents["claude"];
    if (codex === undefined || claude === undefined) throw new Error("no agent");
    const bundled = modelCatalogueOf(codex, {});
    expect(bundled?.catalogue.command[0]).toBe(process.execPath);
    expect(bundled?.catalogue.command[1]?.replaceAll("\\", "/")).toMatch(/@openai\/codex\/bin\/codex\.js$/);
    expect(bundled?.catalogue.command.slice(2)).toEqual(["debug", "models"]);
    expect(modelCatalogueOf(codex, { codex_path: "C:/tools/codex.exe" })).toEqual({
      catalogue: { command: ["C:/tools/codex.exe", "debug", "models"], format: "codex_models" },
      label: "codex debug models",
    });
    expect(modelCatalogueOf(claude, {})).toBeNull();
  });
});
