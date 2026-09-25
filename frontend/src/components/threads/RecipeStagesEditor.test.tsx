import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import RecipeStagesEditor from "./RecipeStagesEditor";
import { RecipeSet, RecipeStageType } from "../../threads/recipes";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const types: RecipeStageType[] = [
  { type: "annotation", output: "annotations", inputs: [], tools: [] },
  { type: "plan", output: "plan", inputs: [{ name: "annotations", accepts: "annotations", required: false }], tools: [] },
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
  fireEvent.change(screen.getAllByLabelText("threads.recipeInput")[0], { target: { value: "annotate" } });
  const revised = onChange.mock.calls[0][0] as RecipeSet;
  expect(revised.stages[1].inputs).toEqual({ annotations: "annotate" });
  expect(revised.stages[1].messages).toEqual([
    { role: "user", template: "Questions" }, { role: "user", template: "{input.annotations}" },
  ]);
  expect((screen.getAllByRole("button", { name: "threads.recipeRemoveStage" })[1] as HTMLButtonElement).disabled).toBe(true);
});

test("renaming a stage keeps its editor open and rebinds downstream inputs", () => {
  function Harness() {
    const [current, setCurrent] = React.useState(recipe);
    return <><RecipeStagesEditor recipe={current} types={types} busy={false} onChange={setCurrent} onAdd={jest.fn()} />
      <output data-testid="downstream">{current.stages[2].inputs?.plan}</output></>;
  }
  render(<Harness />);
  fireEvent.click(screen.getByText(/2\. plan/));
  const input = screen.getAllByLabelText("threads.recipeStageId")[1] as HTMLInputElement;
  input.focus();
  fireEvent.change(input, { target: { value: "" } });
  expect(screen.getAllByLabelText("threads.recipeStageId")[1]).toBe(input);
  expect(input.closest("details")?.open).toBe(true);
  expect(global.document.activeElement).toBe(input);
  for (const value of ["n", "ne", "new_plan"]) {
    fireEvent.change(input, { target: { value } });
    expect(global.document.activeElement).toBe(input);
    expect(input.closest("details")?.open).toBe(true);
  }
  expect(screen.getByTestId("downstream").textContent).toBe("new_plan");
});
