import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useSearchParams } from "react-router-dom";
import { threadViewUpdates } from "../../navigation/appViews";
import OntologyField from "./OntologyField";

const mockFetchJSON = jest.fn();
const mockT = (key: string) => key;
const mockRouterContext = React.createContext<[
  URLSearchParams, React.Dispatch<React.SetStateAction<URLSearchParams>>
] | null>(null);
jest.mock("react-router-dom", () => ({ useSearchParams: () => {
  const [params, setParams] = require("react").useContext(mockRouterContext);
  // React Router evaluates each functional update against the current location, not a queued setState value.
  return [params, (next: (previous: URLSearchParams) => URLSearchParams) => setParams(next(params))];
} }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({ useOntologyBranch: () => ({ activeBranch: "main" }) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: mockT,
  i18n: { language: "en" } }) }));
jest.mock("./OntologyContentView", () => ({ __esModule: true, default: () => null }));
jest.mock("./review/OntologyReviewPanel", () => ({ __esModule: true, default: ({ onRetry }: {
  onRetry: () => void;
}) => <button onClick={onRetry}>Retry historical ontology</button> }));

function ReviewRoute() {
  const [params, setParams] = useSearchParams();
  const openModelThread = () => setParams(previous => {
    const next = new URLSearchParams(previous);
    Object.entries(threadViewUpdates("RG-1", null, true, "datamodel")).forEach(([key, value]) =>
      value === null ? next.delete(key) : next.set(key, value));
    return next;
  });
  const closeReview = () => setParams(previous => {
    const next = new URLSearchParams(previous);
    next.delete("dialog"); next.delete("ontology_version");
    return next;
  });
  return <><output data-testid="location">{params.toString()}</output>
    <OntologyField regestId="RG-1" onCreateModelThread={openModelThread}
      dialogState={params.get("dialog") === "ontology-review" ? "ontology-review" : "none"}
      ontologyReviewVersionFromUrl={params.get("ontology_version") || ""}
      onDialogStateChange={closeReview} /></>;
}

function Router({ initialSearch = "view=regest&rid=RG-1&dialog=ontology-review&ontology_version=1.2.0" }: {
  initialSearch?: string;
}) {
  const state = React.useState(() => new URLSearchParams(initialSearch));
  return <mockRouterContext.Provider value={state}><ReviewRoute /></mockRouterContext.Provider>;
}

test("record Ontology Generate opens a record-prefilled datamodel composer", () => {
  render(<Router initialSearch="view=regest&rid=RG-1" />);
  fireEvent.click(screen.getByRole("button", { name: "ontologyField.generate" }));
  const location = screen.getByTestId("location").textContent || "";
  expect(location).toContain("view=threads");
  expect(location).toContain("thread_document=RG-1");
  expect(location).toContain("new_thread=1");
  expect(location).toContain("new_thread_task=datamodel");
});

test("historical Retry rejects its old version and makes one transition to the datamodel composer", async () => {
  mockFetchJSON.mockImplementation(async (url: string) => url.includes("merge-review") ?
    { success: true, data: { rows: [], explanation: "", tbox: "", abox: "" } } : { success: true });
  render(<Router />);
  fireEvent.click(await screen.findByRole("button", { name: "Retry historical ontology" }));
  await waitFor(() => expect(screen.getByTestId("location").textContent).toContain("new_thread_task=datamodel"));
  const location = screen.getByTestId("location").textContent || "";
  expect(location).toContain("view=threads");
  expect(location).toContain("thread_document=RG-1");
  expect(location).toContain("new_thread=1");
  expect(location).not.toContain("dialog=ontology-review");
  expect(mockFetchJSON).toHaveBeenCalledWith(expect.stringContaining("/api/ontology/reject"),
    expect.objectContaining({ method: "POST", body: expect.stringContaining('"version":"1.2.0"') }));
});
