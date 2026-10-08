import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import AnnotationField from "./AnnotationField";

const mockReloadTags = jest.fn(async () => {});
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: jest.fn() }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({
  useOntologyBranch: () => ({ activeBranch: "scholarly" }),
}));
jest.mock("../../hooks/useGithubTags", () => ({ useGithubTags: () => ({
  tags: [], loading: false, error: null, reload: mockReloadTags,
}) }));
jest.mock("../ui/MarkdownRenderer", () => ({ __esModule: true, default: () => null }));
jest.mock("./NerDialog", () => ({ __esModule: true, default: ({ isOpen, reviewFromUrl }: {
  isOpen: boolean; reviewFromUrl: boolean;
}) => isOpen ? <div data-testid="historical-dialog">{reviewFromUrl ? "review" : "copy"}</div> : null }));

test("Generate opens a record thread, while historical copy and review remain distinct", () => {
  const onCreateAnnotationThread = jest.fn();
  const onDialogStateChange = jest.fn();
  const props = { header: { text: "A petition" }, subentries: {}, regestId: "RG-1",
    annotation_guideline_delta: { version: "1" }, onCreateAnnotationThread, onDialogStateChange };
  const view = render(<AnnotationField {...props} />);
  fireEvent.click(screen.getByRole("button", { name: "annotationField.generate" }));
  expect(onCreateAnnotationThread).toHaveBeenCalledTimes(1);
  expect(screen.queryByTestId("historical-dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "annotationField.copyPriorVersion" }));
  expect(screen.getByTestId("historical-dialog").textContent).toBe("copy");
  view.rerender(<AnnotationField {...props} dialogState="ner-review" nerReviewVersionFromUrl="v1" />);
  expect(screen.getByTestId("historical-dialog").textContent).toBe("review");
  expect(screen.getByText("annotationField.threadResultsHint")).toBeTruthy();
});

test("header and subentry spans forward their labels while keeping the historical fallback", () => {
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  const navigate = jest.fn();
  render(<AnnotationField regestId="demo-record" onCreateAnnotationThread={() => {}}
    header={{ text: "Ada", entities: [{ type: "Person", value: "Ada", start: 0, end: 3 }] }}
    subentries={{
      location: { id: 1, text: "Berlin", entities: [{ type: "Ort", value: "Berlin", start: 0, end: 6 }] },
      legacy: { id: 2, text: "Older annotation", entities: [{ type: "Person", value: "Legacy person" }] },
    }} onAnnotationLabelClick={navigate} />);
  fireEvent.click(screen.getByText("Ada"));
  fireEvent.click(screen.getByText("Berlin"));
  expect(navigate.mock.calls).toEqual([["Person"], ["Ort"]]);
  expect(screen.getByText("Legacy person")).toBeTruthy();
  expect(screen.getByText("annotationField.deprecatedFormat")).toBeTruthy();
});
