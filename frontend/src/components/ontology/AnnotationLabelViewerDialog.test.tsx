import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import AnnotationLabelViewerDialog from "./AnnotationLabelViewerDialog";

const mockGet = jest.fn();
const mockApi = { get: mockGet };
jest.mock("../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: jest.fn() }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({
  DEFAULT_ONTOLOGY_BRANCH: "main",
  useOntologyBranch: () => ({ activeBranch: "main" }),
}));
jest.mock("react-i18next", () => {
  const t = (key: string) => key;
  return { useTranslation: () => ({ t }) };
});

test("reopening uses refreshed tags for its default and preserves subsequent user selection", async () => {
  let resolveTags!: (value: unknown) => void;
  const refresh = new Promise((resolve) => { resolveTags = resolve; });
  let tagRequests = 0;
  mockGet.mockImplementation((path: string) => {
    if (path.includes("/tags")) {
      return ++tagRequests === 1
        ? Promise.resolve({ success: true, tags: [{ name: "v1.0.0", commit: "old" }] })
        : refresh;
    }
    return Promise.resolve({ success: true, available: true, labels: ["Person"] });
  });
  const props = { isOpen: true, defaultOntologyVersion: "1.0.0", onClose: jest.fn() };
  const view = render(<AnnotationLabelViewerDialog {...props} />);
  await waitFor(() => expect(screen.getByRole("combobox")).toHaveValue("v1.0.0"));
  view.rerender(<AnnotationLabelViewerDialog {...props} isOpen={false} />);
  mockGet.mockClear();
  view.rerender(<AnnotationLabelViewerDialog {...props} defaultOntologyVersion="2.0.0" />);
  expect(screen.getByRole("combobox")).toBeDisabled();
  expect(mockGet.mock.calls.some(([path]) => path.includes("/labels?"))).toBe(false);

  await act(async () => resolveTags({ success: true, tags: [
    { name: "v2.0.0", commit: "new" }, { name: "v1.0.0", commit: "old" },
  ] }));
  await waitFor(() => expect(screen.getByRole("combobox")).toHaveValue("v2.0.0"));
  expect(mockGet).toHaveBeenCalledWith(
    "/api/github_annotation/labels?ontology_version=v2.0.0&branch=main"
  );
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "v1.0.0" } });
  view.rerender(<AnnotationLabelViewerDialog {...props} defaultOntologyVersion="3.0.0" />);
  await waitFor(() => expect(screen.getByRole("combobox")).toHaveValue("v1.0.0"));
  expect(mockGet.mock.calls.filter(([path]) => path.includes("/tags"))).toHaveLength(1);
});
