import { insertRecipeStage, RecipeSet, RecipeStageType, upgradeModellingRecipe } from "./recipes";

const types: RecipeStageType[] = [
  { type: "annotation", output: "annotations", inputs: [], tools: [] },
  { type: "cq", output: "cqs", inputs: [{ name: "prior_model", accepts: "model", required: false }], tools: [] },
  { type: "plan", output: "plan", inputs: [{ name: "cqs", accepts: "cqs", required: false }], tools: [] },
  { type: "model", output: "model", inputs: [{ name: "plan", accepts: "plan", required: true }], tools: [] },
];

const legacy: RecipeSet = { schema_version: 1, id: "historian", stages: [
  { id: "plan", parser: "plan", validator: "plan", messages: [{ role: "user", template: "Questions {intent}" }] },
  { id: "model", parser: "model", validator: "model", depends_on: ["plan"],
    messages: [{ role: "user", template: "Design {stage.plan.output}" }] },
] };

test("a v1 preset upgrades to exact typed producer inputs without changing its source text", () => {
  const upgraded = upgradeModellingRecipe(legacy, types);
  expect(upgraded.schema_version).toBe(2);
  expect(upgraded.stages[0].messages[0].template).toBe("Questions {intent}");
  expect(upgraded.stages[1].inputs).toEqual({ plan: "plan" });
  expect(upgraded.stages[1].depends_on).toBeUndefined();
  expect(upgraded.stages[1].messages[0].template).toBe("Design {input.plan}");
  expect(legacy.stages[1].messages[0].template).toBe("Design {stage.plan.output}");
});

test("migration rejects two producer bindings that would collapse into one typed port", () => {
  const ambiguous: RecipeSet = { ...legacy, stages: [legacy.stages[0],
    { ...legacy.stages[0], id: "plan_2" },
    { ...legacy.stages[1], depends_on: ["plan", "plan_2"],
      messages: [{ role: "user", template: "{stage.plan.output} and {stage.plan_2.output}" }] },
  ] };
  expect(() => upgradeModellingRecipe(ambiguous, types)).toThrow("recipeCompositionAmbiguous");
});

test("inserting a configured step keeps its prompt and tools, and rejects missing inputs", () => {
  const base = upgradeModellingRecipe(legacy, types);
  const source = { ...base.stages[1], tools: ["term_details"] };
  const added = insertRecipeStage(base, source, types[3], types);
  expect(added.stages[2].tools).toEqual(["term_details"]);
  expect(added.stages[2].messages[0].template).toBe("Design {input.plan}");
  expect(added.stages[2].inputs).toEqual({ plan: "plan" });
  expect(() => insertRecipeStage(base, { ...source, messages: [{ role: "user",
    template: "{input.annotations}" }] }, { ...types[3], inputs: [
    ...types[3].inputs, { name: "annotations", accepts: "annotations", required: false },
  ] }, types)).toThrow("recipeCompositionUnsupported");
});

test("adding a CQ step before the plan binds its exact output for the next plan", () => {
  const base = upgradeModellingRecipe(legacy, types);
  const source = { id: "cq", parser: "cq" as const, validator: "cq" as const, inputs: {},
    messages: [{ role: "user" as const, template: "{intent} {sources} {guidelines} {datamodel.relevant} {interpretation_policy} {proposal_schema}" }] };
  const added = insertRecipeStage(base, source, types[1], types);
  expect(added.stages.map(stage => stage.parser)).toEqual(["cq", "plan", "model"]);
  expect(added.stages[1].inputs).toEqual({ cqs: "cq_2" });
  expect(added.stages[1].messages.at(-1)?.template).toContain("{input.cqs}");
  expect(added.stages[2].inputs).toEqual({ plan: "plan" });
  const second = insertRecipeStage(added, source, types[1], types);
  expect(second.stages.map(stage => stage.id)).toEqual(["cq_2", "cq_3", "plan", "model"]);
  expect(second.stages[2].inputs).toEqual({ cqs: "cq_2" });
  expect(second.stages[2].messages.filter(message => message.template.includes("{input.cqs}"))).toHaveLength(1);
});
