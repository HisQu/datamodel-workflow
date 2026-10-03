import { expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import AnnotationTextEditor from "./AnnotationTextEditor";

test("existing annotations remain selectable when the release has no label list", () => {
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  render(
    <AnnotationTextEditor
      text="Berlin"
      entities={[{ id: "1", type: "Ort", value: "Berlin", start: 0, end: 6 }]}
      labelOptions={[]}
      selectedId="1"
      editable
      selectLabel="Select label"
      addLabel="Add"
      deleteLabel="Delete"
    />
  );

  expect((screen.getByRole("combobox", { name: "Select label" }) as HTMLSelectElement).value)
    .toBe("Ort");
  expect(screen.getByRole("option", { name: "Ort" })).toBeTruthy();
  expect(screen.getByRole("button", { name: "Delete" })).toBeTruthy();
});

test("read-only annotations can open their class without exposing editing controls", () => {
  cleanup();
  const select = vi.fn();
  render(<AnnotationTextEditor text="Berlin" entities={[{ id: "1", type: "Ort", value: "Berlin", start: 0, end: 6 }]}
    editable={false} selectLabel="Select label" addLabel="Add" deleteLabel="Delete" onSelectAnnotation={select} />);
  fireEvent.click(screen.getByTitle("Ort"));
  expect(select).toHaveBeenCalledWith("1");
  expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Add" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete" })).not.toBeInTheDocument();
});
