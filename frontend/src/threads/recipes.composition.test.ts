import { insertRecipeStage, RecipeSet, RecipeStageType, upgradeModellingRecipe } from "./recipes";

const types: RecipeStageType[] = [
  { type: "annotation", output: "annotations", inputs: [], tools: [] },
  { type: "plan", output: "plan", inputs: [], tools: [] },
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
  const added = insertRecipeStage(base, source, types[2], types);
  expect(added.stages[2].tools).toEqual(["term_details"]);
  expect(added.stages[2].messages[0].template).toBe("Design {input.plan}");
  expect(added.stages[2].inputs).toEqual({ plan: "plan" });
  expect(() => insertRecipeStage(base, { ...source, messages: [{ role: "user",
    template: "{input.annotations}" }] }, { ...types[2], inputs: [
    ...types[2].inputs, { name: "annotations", accepts: "annotations", required: false },
  ] }, types)).toThrow("recipeCompositionUnsupported");
});
