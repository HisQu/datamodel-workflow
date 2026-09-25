import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import ThreadComposer from "./ThreadComposer";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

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
