import { RecipeSet, upgradeModellingRecipe } from "./recipes";

const legacy: RecipeSet = { schema_version: 1, id: "historian", stages: [
  { id: "plan", parser: "plan", validator: "plan", messages: [{ role: "user", template: "Questions {intent}" }] },
  { id: "model", parser: "model", validator: "model", depends_on: ["plan"],
    messages: [{ role: "user", template: "Design {stage.plan.output}" }] },
] };

test("a v1 preset upgrades to exact typed producer inputs without changing its source text", () => {
  const upgraded = upgradeModellingRecipe(legacy);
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
  expect(() => upgradeModellingRecipe(ambiguous)).toThrow("recipeCompositionAmbiguous");
});
