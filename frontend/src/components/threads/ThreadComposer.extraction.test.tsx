import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import ThreadComposer from "./ThreadComposer";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../source/SourcePicker", () => ({ __esModule: true, default: () => null }));

test("extraction is an explicit thread purpose and may link several records for later one-source runs", () => {
  const onSave = jest.fn(async () => {});
  render(<ThreadComposer api={{} as ApiClient} documentId={null} onSave={onSave}
    onGenerate={jest.fn(async () => {})} busy={false} generationReady={false} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.extractionTask" }));
  fireEvent.change(screen.getByLabelText("threads.documentId"), { target: { value: "RG-1" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.addRecord" }));
  fireEvent.change(screen.getByLabelText("threads.documentId"), { target: { value: "RG-2" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.addRecord" }));
  fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Extract source-backed claims" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.saveIntent" }));
  expect(onSave).toHaveBeenCalledWith(["RG-1", "RG-2"], "Extract source-backed claims", "extraction");
});

test("saved model draft handoff keeps source IDs and an editable extraction intent", () => {
  const onSave = jest.fn(async () => {});
  const modelDraft = { model_thread_id: "model-1", draft_item_id: "draft-1", draft_revision: 2 };
  render(<ThreadComposer api={{} as ApiClient} documentId={null} onSave={onSave}
    onGenerate={jest.fn(async () => {})} busy={false} generationReady={false}
    initial={{ documentIds: ["RG-1", "RG-2"], intent: "Source intent", task: "extraction", modelDraft }} />);
  expect(screen.getByDisplayValue("Source intent")).toBeTruthy();
  expect(screen.getByText("RG-1")).toBeTruthy();
  expect(screen.getByText("RG-2")).toBeTruthy();
  fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Extract source facts" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.saveIntent" }));
  expect(onSave).toHaveBeenCalledWith(["RG-1", "RG-2"], "Extract source facts", "extraction", modelDraft);
});

test("a record-prefilled modelling entry keeps the source and saves the datamodel task", () => {
  const onSave = jest.fn(async () => {});
  render(<ThreadComposer api={{} as ApiClient} documentId="RG-1" initialTask="datamodel" onSave={onSave}
    onGenerate={jest.fn(async () => {})} busy={false} generationReady={false} />);
  expect(screen.getByText("RG-1")).toBeTruthy();
  expect((screen.getByRole("button", { name: "threads.datamodelDiscussion" }) as HTMLButtonElement)
    .getAttribute("aria-pressed")).toBe("true");
  fireEvent.change(screen.getByLabelText("threads.intent"), { target: { value: "Model the petition" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.saveIntent" }));
  expect(onSave).toHaveBeenCalledWith(["RG-1"], "Model the petition", "datamodel");
});
