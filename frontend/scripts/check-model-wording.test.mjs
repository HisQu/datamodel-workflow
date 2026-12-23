import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, expect, it } from "vitest";

// Spec: rule.dmw-say-which-model (Johannes, 28 Oct) and the orchestrator's brief of 4 Nov: the
// screen texts of seed items (name, description, instructions, input labels) say which model,
// as the UI texts do; a bare "model" beyond the baseline fails the check.

let top;
let seed;

beforeEach(() => {
  top = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-seed-model-wording-"));
  const scripts = path.join(top, "frontend", "scripts");
  fs.mkdirSync(scripts, { recursive: true });
  for (const file of ["check-model-wording.mjs", "localeTexts.mjs"]) {
    fs.copyFileSync(fileURLToPath(new URL(file, import.meta.url)), path.join(scripts, file));
  }
  fs.writeFileSync(path.join(scripts, "model-wording-baseline.json"), "{}");
  for (const language of ["en", "de"]) {
    fs.mkdirSync(path.join(top, "frontend", "src", "i18n", "locales", language), { recursive: true });
    fs.mkdirSync(path.join(top, "frontend", "src", "features", "help", "content", language), { recursive: true });
  }
  seed = path.join(top, "server", "seed", "demo", "items");
  fs.mkdirSync(path.join(seed, "steps"), { recursive: true });
  fs.mkdirSync(path.join(seed, "artifacts"), { recursive: true });
  fs.mkdirSync(path.join(seed, "shapes"), { recursive: true });
});

afterEach(() => {
  fs.rmSync(top, { recursive: true, force: true });
});

const check = () =>
  spawnSync(process.execPath, [path.join(top, "frontend", "scripts", "check-model-wording.mjs")], { encoding: "utf8" });

/** A step item with the given screen texts; everything else as a seed step carries it. */
function step({
  name = "Review the change",
  instructions = "Read the change, then decide.",
  label = "Ontology",
  inputLabel = "Änderungen",
  prompt = "",
} = {}) {
  return JSON.stringify({
    declared_inputs: [{ accepts: [], default: null, description: "", label, name: "ontology", required: true }],
    description: "A curator decides on the change.",
    format: "dmw-step/2",
    instructions,
    item_id: "01a1a523-2a46-7736-a333-b5d58656ecf6",
    kind: "human",
    name,
    ...(prompt === "" ? {} : { prompt }),
    translations: {
      de: {
        description: "Ein Kurator entscheidet.",
        input_labels: { change_set: inputLabel },
        name: "Review der Änderung",
      },
    },
  });
}

const stepFile = () => path.join(seed, "steps", "review.json");
const stepId = "server/seed/demo/items/steps/review.json";

it.each([
  ["a step's name", { name: "Review the model" }, `${stepId} name`],
  ["a step's instructions", { instructions: "Check the model, then decide." }, `${stepId} instructions`],
  ["a declared input's label", { label: "Model to extend" }, `${stepId} declared_inputs.ontology.label`],
  ["a translated input label", { inputLabel: "Modelländerungen" }, `${stepId} translations.de.input_labels.change_set`],
])("fails on a bare model in %s", (_what, texts, id) => {
  fs.writeFileSync(stepFile(), step(texts));
  const result = check();
  expect(result.status, result.stdout).toBe(1);
  expect(result.stderr).toContain(`${id}: 1 bare "model"`);
});

it.each([
  [
    "an artifact's description",
    "artifacts/notes.md",
    "<!-- dmw-artifact/1 -->\n<!-- item_id: 01a155ea-395a-7d83-a736-ae61f0575f4c -->\n<!-- name: Notes -->\n<!-- description: Notes for the model. -->\n\n# Notes\n",
    "description",
  ],
  [
    "a shapes item's name",
    "shapes/rules.ttl",
    "# dmw-shapes/1\n# item_id: 01a18133-0fa7-74d5-8adb-331871978a07\n# name: Model rules\n\n@prefix sh: <http://www.w3.org/ns/shacl#> .\n",
    "name",
  ],
])("fails on a bare model in %s header", (_what, file, text, field) => {
  fs.writeFileSync(path.join(seed, file), text);
  const result = check();
  expect(result.status, result.stdout).toBe(1);
  expect(result.stderr).toContain(`server/seed/demo/items/${file} ${field}: 1 bare "model"`);
});

it("passes a named kind, a prompt for the agent and an item's body", () => {
  fs.writeFileSync(
    stepFile(),
    step({
      name: "Extend the data model",
      instructions: "Read the LLM model's proposal for the Datenmodell.",
      prompt: "Propose model terms.",
    }),
  );
  fs.writeFileSync(
    path.join(seed, "artifacts", "notes.md"),
    "<!-- dmw-artifact/1 -->\n<!-- item_id: 01a155ea-395a-7d83-a736-ae61f0575f4c -->\n<!-- name: Notes -->\n<!-- description: Notes for the data model. -->\n\n# Notes\n\nEvery model of a passage follows these notes.\n",
  );
  const result = check();
  expect(result.status, result.stderr).toBe(0);
});

it("passes a bare model the baseline names, with its count and reason", () => {
  fs.writeFileSync(stepFile(), step({ instructions: "Check the model, then decide." }));
  fs.writeFileSync(
    path.join(top, "frontend", "scripts", "model-wording-baseline.json"),
    JSON.stringify({ [`${stepId} instructions`]: { count: 1, reason: "Planted for the test." } }),
  );
  const result = check();
  expect(result.status, result.stderr).toBe(0);
});
