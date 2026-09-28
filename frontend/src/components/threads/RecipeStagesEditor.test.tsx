import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import RecipeStagesEditor, { validOrder } from "./RecipeStagesEditor";
import { RecipeSet, RecipeStageType } from "../../threads/recipes";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("./WorkflowOverview", () => ({ __esModule: true, default: ({ recipe, onSelect }: any) => {
  const React = require("react");
  return React.createElement("nav", {}, recipe.stages.map((stage: any) =>
    React.createElement("button", { key: stage.id, onClick: () => onSelect(stage.id) }, stage.id)));
} }));

const types: RecipeStageType[] = [
  { type: "annotation", output: "annotations", inputs: [], tools: [] },
  { type: "cq", output: "cqs", inputs: [], tools: [] },
  { type: "plan", output: "plan", inputs: [{ name: "annotations", accepts: "annotations", required: false },
    { name: "cqs", accepts: "cqs", required: false }, { name: "prior_model", accepts: "model", required: false }], tools: [] },
  { type: "model", output: "model", inputs: [{ name: "plan", accepts: "plan", required: true }], tools: ["term_details"] },
];
const recipe: RecipeSet = { schema_version: 2, id: "work", stages: [
  { id: "annotate", parser: "annotation", validator: "annotation", inputs: {}, messages: [{ role: "user", template: "{intent}" }] },
  { id: "plan", parser: "plan", validator: "plan", inputs: {}, messages: [{ role: "user", template: "Questions" }] },
  { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" },
    messages: [{ role: "user", template: "Use {input.plan}" }] },
] };

test("input selection adds a typed binding without rewriting existing prompt text", () => {
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={recipe} types={types} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  expect(screen.getAllByLabelText("threads.recipeInput")).toHaveLength(1);
  fireEvent.change(screen.getByLabelText("threads.recipeInput"), { target: { value: "annotate" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[1].inputs).toEqual({ annotations: "annotate" });
  expect(revised.stages[1].messages).toEqual([
    { role: "user", template: "Questions" }, { role: "user", template: "{input.annotations}" },
  ]);
  expect((screen.getByRole("button", { name: "threads.recipeRemoveStage" }) as HTMLButtonElement).disabled).toBe(true);
});

test("an existing optional binding remains visible even if its producer is unavailable", () => {
  const stale: RecipeSet = { ...recipe, stages: recipe.stages.map(stage => stage.id === "plan" ?
    { ...stage, inputs: { prior_model: "older_model" } } : stage) };
  render(<RecipeStagesEditor recipe={stale} types={types} busy={false} onChange={jest.fn()} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  expect(screen.getAllByLabelText("threads.recipeInput")).toHaveLength(2);
  expect((screen.getAllByLabelText("threads.recipeInput")[1] as HTMLSelectElement).value).toBe("older_model");
});

test("renaming a stage keeps its editor open and rebinds downstream inputs", () => {
  function Harness() {
    const [current, setCurrent] = React.useState(recipe);
    return <><RecipeStagesEditor recipe={current} types={types} busy={false} onChange={setCurrent} onAdd={jest.fn()} />
      <output data-testid="downstream">{current.stages[2].inputs?.plan}</output></>;
  }
  render(<Harness />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  const input = screen.getByLabelText("threads.recipeStageId") as HTMLInputElement;
  input.focus();
  fireEvent.change(input, { target: { value: "" } });
  expect(screen.getByLabelText("threads.recipeStageId")).toBe(input);
  expect(global.document.activeElement).toBe(input);
  for (const value of ["n", "ne", "new_plan"]) {
    fireEvent.change(input, { target: { value } });
    expect(global.document.activeElement).toBe(input);
    expect(screen.getByLabelText("threads.recipeStageId")).toBe(input);
  }
  expect(screen.getByTestId("downstream").textContent).toBe("new_plan");
});

test("an unbound second CQ step points to the plan input without changing its existing selection", () => {
  const withQuestions: RecipeSet = { ...recipe, stages: [
    { id: "cq_2", parser: "cq", validator: "cq", inputs: {}, messages: [{ role: "user", template: "Questions" }] },
    { id: "cq_3", parser: "cq", validator: "cq", inputs: {}, messages: [{ role: "user", template: "Other questions" }] },
    { ...recipe.stages[1], inputs: { cqs: "cq_2" }, messages: [{ role: "user", template: "{input.cqs}" }] },
    recipe.stages[2],
  ] };
  render(<RecipeStagesEditor recipe={withQuestions} types={types} busy={false} onChange={jest.fn()} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "cq_3" }));
  expect(screen.getByText("threads.recipeCqUnbound")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  expect((screen.getAllByLabelText("threads.recipeInput").find(input =>
    (input as HTMLSelectElement).value === "cq_2") as HTMLSelectElement).value).toBe("cq_2");
  expect(screen.getByRole("option", { name: "cq_3" })).toBeTruthy();
});

test("catalogued external CQ source binds the plan and adds its prompt input", () => {
  const catalog = types.map(type => type.type === "plan" ? { ...type, inputs: type.inputs.map(port =>
    port.name === "cqs" ? { ...port, external_sources: [{ id: "prepared.cqs", label: "Selected CQ decision" }] } : port) } : type);
  const onChange = jest.fn();
  render(<RecipeStagesEditor recipe={recipe} types={catalog} busy={false} onChange={onChange} onAdd={jest.fn()} />);
  fireEvent.click(screen.getByRole("button", { name: "plan" }));
  fireEvent.change(screen.getAllByLabelText("threads.recipeInput")[1], { target: { value: "prepared.cqs" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[1].inputs?.cqs).toBe("prepared.cqs");
  expect(revised.stages[1].messages.some(message => message.template.includes("{input.cqs}"))).toBe(true);
  expect(validOrder(revised.stages, catalog)).toBe(true);
});
