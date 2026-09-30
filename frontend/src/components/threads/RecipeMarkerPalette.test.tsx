import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import RecipeMarkerPalette from "./RecipeMarkerPalette";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

test("palette inserts task-qualified example markers and leaves legacy text to existing recipes", () => {
  const onInsert = jest.fn();
  render(<RecipeMarkerPalette disabled={false} onInsert={onInsert} />);
  const marker = screen.getByRole("combobox", { name: "threads.recipeInsertMarker" });
  expect(screen.queryByRole("option", { name: "{examples:N}" })).toBeNull();
  fireEvent.change(marker, { target: { value: "examples.annotation" } });
  fireEvent.change(screen.getByLabelText("threads.recipeExampleCount"), { target: { value: "2" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInsert" }));
  expect(onInsert).toHaveBeenLastCalledWith("{examples.annotation:2}");
  fireEvent.change(marker, { target: { value: "examples.datamodel" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInsert" }));
  expect(onInsert).toHaveBeenLastCalledWith("{examples.datamodel:2}");
});


test("workflow context is offered as an explicit marker without the retired policy marker", () => {
  const onInsert = jest.fn();
  render(<RecipeMarkerPalette disabled={false} onInsert={onInsert} />);
  expect(screen.queryByRole("option", { name: "{interpretation_policy}" })).toBeNull();
  fireEvent.change(screen.getByRole("combobox", { name: "threads.recipeInsertMarker" }),
    { target: { value: "{workflow_context}" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.recipeInsert" }));
  expect(onInsert).toHaveBeenCalledWith("{workflow_context}");
});
