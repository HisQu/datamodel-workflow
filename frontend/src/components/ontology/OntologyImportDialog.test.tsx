import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import OntologyImportDialog from "./OntologyImportDialog";

jest.mock("./TtlMonacoEditor", () => () => null);

test("partial selections retain one picker and dropzone for adding or replacing files", () => {
  const onFileInputChange = jest.fn();
  const onDrop = jest.fn();
  const onRemoveFile = jest.fn();
  const file = { id: "core", filename: "core.ttl", ttlContent: "ttl", known: true };
  const props = {
    isOpen: true,
    manifestFiles: ["core", "geo"].map((id) => ({
      id, label: id, filename: `${id}.ttl`, raw_path: id, processed_path: id,
      generation_context: id === "core",
    })),
    selectedFiles: [file],
    canPushToGithub: false,
    onClose: jest.fn(), onFileInputChange, onDrop, onRemoveFile,
    onDragOver: jest.fn(), onPushToGithub: jest.fn(), t: (key: string) => key,
  };
  const view = render(<OntologyImportDialog {...props} />);
  const picker = screen.getByLabelText("ontologyViewer.ttlFiles");
  expect(view.container.querySelectorAll('input[type="file"]')).toHaveLength(1);
  expect(screen.getByText("ontologyViewer.errors.missingFiles")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "ontologyViewer.pushGithub" })).toBeDisabled();
  fireEvent.change(picker, { target: { files: [new File(["ttl"], "geo.ttl")] } });
  expect(onFileInputChange).toHaveBeenCalledTimes(1);
  fireEvent.drop(screen.getByText("ontologyViewer.ttlFilesDropzone").parentElement!, {
    dataTransfer: { files: [new File(["replacement"], "core.ttl")] },
  });
  expect(onDrop).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByTitle("ontologyViewer.removeFile"));
  expect(onRemoveFile).toHaveBeenCalledWith("core");
  view.rerender(<OntologyImportDialog {...props} selectedFiles={[]} />);
  expect(screen.getByLabelText("ontologyViewer.ttlFiles")).toBe(picker);
  fireEvent.change(picker, { target: { files: [new File(["ttl"], "core.ttl")] } });
  expect(onFileInputChange).toHaveBeenCalledTimes(2);
});
