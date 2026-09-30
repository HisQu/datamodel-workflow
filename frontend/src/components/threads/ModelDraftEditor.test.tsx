import { modelProposal, modellingOutput, modellingStage } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { DatamodelDraft } from "../../threads/types";
import ModelDraftEditor from "./ModelDraftEditor";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../ontology/TtlMonacoEditor", () => ({
  __esModule: true,
  default: ({ rawValue, rawEditable, onRawChange }: {
    rawValue: string; rawEditable: boolean; onRawChange: (value: string) => void;
  }) => <textarea value={rawValue} disabled={!rawEditable}
    onChange={event => onRawChange(event.target.value)} />,
}));

const content: DatamodelDraft = modellingOutput({
  kind: "datamodel", schema_version: 1, selected_model_stage_id: "terminal",
  stages: [
    modellingStage({ stage_id: "earlier", proposal_kind: "model", proposal: modelProposal({
      tbox: "old tbox", abox: "old abox", shapes: "old shapes",
    }) }),
    modellingStage({ stage_id: "terminal", proposal_kind: "model", proposal: modelProposal({
      tbox: "current tbox", abox: "current abox", shapes: "current shapes",
    }) }),
  ],
});

test("edits the selected terminal model and keeps text after failed or rejected saves", async () => {
  const onSave = jest.fn().mockResolvedValueOnce(false).mockRejectedValueOnce(new Error("Save failed"))
    .mockResolvedValueOnce(true);
  render(<ModelDraftEditor content={content} busy={false} onSave={onSave} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.editModelRdf" }));
  const tbox = within(screen.getByRole("group", { name: "threads.modelRdfField.tbox" }))
    .getByRole("textbox") as HTMLTextAreaElement;
  const abox = within(screen.getByRole("group", { name: "threads.modelRdfField.abox" }))
    .getByRole("textbox") as HTMLTextAreaElement;
  const shapes = within(screen.getByRole("group", { name: "threads.modelRdfField.shapes" }))
    .getByRole("textbox") as HTMLTextAreaElement;
  expect([tbox.value, abox.value, shapes.value]).toEqual([
    "current tbox", "current abox", "current shapes",
  ]);
  const save = screen.getByRole("button", { name: "threads.saveModelRdf" });
  expect((save as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(tbox, { target: { value: "revised tbox" } });
  fireEvent.click(save);
  await waitFor(() => expect(onSave).toHaveBeenCalledWith({
    tbox: "revised tbox", abox: "current abox", shapes: "current shapes",
  }));
  await waitFor(() => expect(tbox.value).toBe("revised tbox"));
  expect(screen.getByRole("button", { name: "threads.saveModelRdf" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.saveModelRdf" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Save failed");
  expect(tbox.value).toBe("revised tbox");
  fireEvent.click(screen.getByRole("button", { name: "threads.saveModelRdf" }));
  await waitFor(() => expect(screen.queryByRole("group", { name: "threads.modelRdfField.tbox" })).toBeNull());
  expect(onSave).toHaveBeenCalledTimes(3);
});

test("busy or incomplete proposals cannot start an RDF correction", () => {
  const onSave = jest.fn();
  const view = render(<ModelDraftEditor content={content} busy={true} onSave={onSave} />);
  expect((screen.getByRole("button", { name: "threads.editModelRdf" }) as HTMLButtonElement).disabled).toBe(true);
  view.rerender(<ModelDraftEditor content={{ ...content, stages: [
    modellingStage({ stage_id: "terminal", proposal_kind: "model", proposal: null }),
  ] }} busy={false} onSave={onSave} />);
  expect(screen.queryByRole("button", { name: "threads.editModelRdf" })).toBeNull();
});
