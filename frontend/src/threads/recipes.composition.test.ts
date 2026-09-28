import { insertRecipeStage, recipeExplicitExampleMax, recipeMessagesUseMarker, removeRecipeMarker,
  rewriteRecipeMarker, RecipeSet, RecipeStageType, upgradeModellingRecipe } from "./recipes";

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

test("one token walk distinguishes escaped markers from active triple-brace markers", () => {
  const messages = [{ role: "user" as const,
    template: "{{input.plan}} and {{{input.plan}}} and {{block.evidence}} {block.evidence}" }];
  const blocks = { evidence: "Use {input.plan} and {{input.abox}}" };
  expect(recipeMessagesUseMarker(messages, blocks, "{input.plan}")).toBe(true);
  expect(recipeMessagesUseMarker(messages, blocks, "{input.abox}")).toBe(false);
  expect(removeRecipeMarker(messages[0].template, "{input.plan}"))
    .toBe("{{input.plan}} and {{}} and {{block.evidence}} {block.evidence}");
  expect(rewriteRecipeMarker(messages[0].template, "{block.evidence}", "{block.rules}"))
    .toBe("{{input.plan}} and {{{input.plan}}} and {{block.evidence}} {block.rules}");
});

test("explicit example count follows expanded blocks but bare markers keep attempt choice", () => {
  const base: RecipeSet = { schema_version: 2, id: "examples", blocks: { guide: "{examples:3}" },
    stages: [{ id: "plan", parser: "plan", validator: "plan", messages: [
      { role: "user", template: "{{examples:10}} {block.guide} {examples:2}" },
    ] }] };
  expect(recipeExplicitExampleMax(base)).toBe(3);
  expect(recipeExplicitExampleMax({ ...base, stages: [{ ...base.stages[0], messages: [
    { role: "user", template: "{{block.guide}} {examples:2}" },
  ] }] })).toBe(2);
  expect(recipeExplicitExampleMax({ ...base, stages: [{ ...base.stages[0], messages: [
    { role: "user", template: "{block.guide} {examples}" },
  ] }] })).toBeNull();
});

test("task-qualified example markers reserve the summed per-task maxima", () => {
  const recipe: RecipeSet = { schema_version: 2, id: "typed-examples", blocks: {
    model_examples: "{examples.datamodel:2}",
  }, stages: [{ id: "plan", parser: "plan", validator: "plan", messages: [
    { role: "user", template: "{examples.annotation:1} {block.model_examples}" },
    { role: "system", template: "{examples.annotation:3} {{examples.datamodel:10}}" },
  ] }] };
  expect(recipeExplicitExampleMax(recipe)).toBe(5);
  expect(recipeExplicitExampleMax({ ...recipe, stages: [{ ...recipe.stages[0], messages: [
    ...recipe.stages[0].messages, { role: "user", template: "{examples}" },
  ] }] })).toBeNull();
});
