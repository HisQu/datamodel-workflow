import { fireEvent, render, screen } from "@testing-library/react";
import AnnotationTextEditor from "./AnnotationTextEditor";

test("existing annotations remain selectable when the release has no label list", () => {
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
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

test("read-only annotation labels and annotated text navigate without entering edit mode", () => {
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  const navigate = jest.fn();
  const select = jest.fn();
  render(<AnnotationTextEditor text="Berlin"
    entities={[{ id: "1", type: "Ort", value: "Berlin", start: 0, end: 6 }]}
    editable={false} selectLabel="Select label" addLabel="Add" deleteLabel="Delete"
    onAnnotationLabelClick={navigate} onSelectAnnotation={select} />);
  fireEvent.click(screen.getAllByRole("button", { name: "Ort" }).find(button => !(button as HTMLButtonElement).disabled)!);
  fireEvent.click(screen.getByText("Berlin"));
  expect(navigate.mock.calls).toEqual([["Ort"], ["Ort"]]);
  expect(select).not.toHaveBeenCalled();
  expect(screen.queryByRole("combobox")).toBeNull();
});

test("editing annotations selects the span without navigating away", () => {
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  const navigate = jest.fn();
  const select = jest.fn();
  render(<AnnotationTextEditor text="Berlin"
    entities={[{ id: "1", type: "Ort", value: "Berlin", start: 0, end: 6 }]}
    editable selectLabel="Select label" addLabel="Add" deleteLabel="Delete"
    onAnnotationLabelClick={navigate} onSelectAnnotation={select} />);
  fireEvent.click(screen.getAllByRole("button", { name: "Ort" })[0]);
  expect(select).toHaveBeenCalledWith("1");
  expect(navigate).not.toHaveBeenCalled();
});
