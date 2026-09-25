import { addAnnotationStage, RecipeSet, removeAnnotationStage } from "./recipes";

const annotation: RecipeSet = { schema_version: 1, id: "annotation_default", stages: [
  { id: "annotate", parser: "annotation", validator: "annotation", messages: [
    { role: "user", template: "Annotate {intent} {document.header} {document.subentries} {allowed_labels} {guidelines}" },
  ] },
] };
const model: RecipeSet = { schema_version: 1, id: "my_research", stages: [
  { id: "plan", parser: "plan", validator: "plan", depends_on: [], messages: [
    { role: "user", template: "Historian wording stays here. {intent}" },
  ] },
  { id: "model", parser: "model", validator: "model", depends_on: ["plan"], messages: [
    { role: "user", template: "Use {stage.plan.output}" },
  ] },
] };

test("installed annotation inserts one explicit plan binding and round-trips without losing user text", () => {
  const composed = addAnnotationStage(model, annotation);
  expect(composed.stages.map(stage => stage.id)).toEqual(["annotate", "plan", "model"]);
  expect(composed.stages[1].depends_on).toEqual(["annotate"]);
  expect(composed.stages[1].messages[0].template).toContain("Historian wording stays here. {intent}");
  expect(composed.stages[1].messages[0].template).toContain("{stage.annotate.output}");
  expect(removeAnnotationStage(composed)).toEqual(model);
});

test("removal rejects edited or dangling annotation references rather than guessing at user text", () => {
  const composed = addAnnotationStage(model, annotation);
  const changed = { ...composed, stages: composed.stages.map((stage, index) => index === 1 ?
    { ...stage, messages: [{ role: "user" as const, template: stage.messages[0].template + " More notes" }] } : stage) };
  expect(() => removeAnnotationStage(changed)).toThrow("recipeCompositionBindingChanged");
  const dangling = { ...composed, stages: composed.stages.map((stage, index) => index === 2 ?
    { ...stage, messages: [{ role: "user" as const, template: "Also {stage.annotate.output}" }] } : stage) };
  expect(() => removeAnnotationStage(dangling)).toThrow("recipeCompositionBindingChanged");
});
