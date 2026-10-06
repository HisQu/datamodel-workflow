import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import "@testing-library/jest-dom";
import AnnotationField from "./AnnotationField";

jest.mock("../../auth/AuthContext", () => ({
  useAuth: () => ({ fetchJSON: jest.fn() }),
}));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({
  DEFAULT_ONTOLOGY_BRANCH: "main",
  useOntologyBranch: () => ({ activeBranch: "main" }),
}));
jest.mock("../../hooks/useGithubTags", () => ({
  useGithubTags: () => ({ tags: [], loading: false, error: null, reload: jest.fn() }),
}));
jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));
jest.mock("../ui/MarkdownRenderer", () => () => null);
jest.mock("./NerDialog", () => () => null);

beforeAll(() => {
  HTMLCanvasElement.prototype.getContext = jest.fn(() => ({
    measureText: (text: string) => ({ width: text.length * 7 }),
  })) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});

test("renders migrated spans directly and leaves unannotated text visible", () => {
  const onAnnotationLabelClick = jest.fn();
  const { container } = render(<AnnotationField
    header={{ text: "Abardus", entities: [
      { type: "Person", value: "Abardus", start: 0, end: 7 },
    ] }}
    subentries={{
      "1": { id: 1, text: "Moravie", entities: [
        { type: "Ort", value: "Moravie", start: 0, end: 7 },
      ] },
      "2": { id: 2, text: "No annotations", entities: [] },
    }}
    onAnnotationLabelClick={onAnnotationLabelClick}
  />);

  expect(container).toHaveTextContent("No annotations");
  expect(screen.queryByRole("table")).not.toBeInTheDocument();
  fireEvent.click(screen.getByTitle("Ort"));
  expect(onAnnotationLabelClick).toHaveBeenCalledWith("Ort");
});
