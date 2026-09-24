import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useSearchParams } from "react-router-dom";
import { annotationBatchViewUpdates } from "../../navigation/appViews";
import ThreadsInbox from "./ThreadsInbox";

const mockGet = jest.fn();
const mockApi = { get: mockGet, post: jest.fn(), put: jest.fn() };
const mockFetchJSON = jest.fn();
const mockT = (key: string) => key;
const mockRouterContext = React.createContext<[URLSearchParams, React.Dispatch<React.SetStateAction<URLSearchParams>>] | null>(null);

jest.mock("react-router-dom", () => ({ useSearchParams: () => require("react").useContext(mockRouterContext) }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: mockT }) }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: mockFetchJSON, userId: "reader" }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({ useOntologyBranch: () => ({ activeBranch: "main" }) }));
jest.mock("../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../threads/useThreadList", () => ({ useThreadList: () => ({
  threads: [], loading: false, loadingMore: false, hasMore: false, error: null,
  queryInput: "", setQueryInput: jest.fn(), upsert: jest.fn(),
  reload: jest.fn(), loadMore: jest.fn(),
}) }));
jest.mock("../../threads/useThreadEvents", () => ({ useThreadEvents: () => ({
  thread: null, items: [], loading: false, error: null, refresh: jest.fn(), adopt: jest.fn(),
}) }));
jest.mock("../../threads/workspaceMemory", () => ({ setThreadWorkspaceOwner: jest.fn() }));
jest.mock("./ThreadList", () => ({ __esModule: true, default: ({ onNew }: { onNew: () => void }) =>
  <button onClick={onNew}>new thread</button> }));
jest.mock("./ThreadComposer", () => ({ __esModule: true, default: () => <p>composer</p> }));
jest.mock("./LinkedRecordsPanel", () => ({ __esModule: true, default: () => null }));
jest.mock("./ThreadDetail", () => ({ __esModule: true, default: () => null }));
jest.mock("./ModelGenerationPanel", () => ({ __esModule: true, default: () => null }));

function Entry() {
  const [params, setParams] = useSearchParams();
  return <>
    <button onClick={() => setParams(previous => {
      const next = new URLSearchParams(previous);
      Object.entries(annotationBatchViewUpdates()).forEach(([key, value]) =>
        value === null ? next.delete(key) : next.set(key, value));
      return next;
    })}>drawer batch</button>
    <output data-testid="location">{params.toString()}</output>
    <ThreadsInbox selectedDocumentId={params.get("thread_document")} onOpenDocument={jest.fn()} />
  </>;
}

function Router() {
  const state = React.useState(() => new URLSearchParams("view=threads&new_thread=1&thread_document=RG-1"));
  return <mockRouterContext.Provider value={state}><Entry /></mockRouterContext.Provider>;
}

test("batch entry closes a composer and opening its child returns to the conversation", async () => {
  mockGet.mockImplementation(async (url: string) => {
    if (url.includes("thread-batches?")) return [{
      batch_id: "saved_batch", branch: "main", total: 1, finished: 1,
      scheduling_state: "complete", items: [{ document_id: "RG-2", thread_id: "saved_batch_000",
        scheduled: true, status: "needs_review", last_error: null }],
    }];
    if (url.includes("capabilities")) return { annotation_ready: false };
    return [];
  });
  render(<Router />);
  expect(await screen.findByText("composer")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "drawer batch" }));
  expect(await screen.findByLabelText("threads.batchDocuments")).toBeTruthy();
  expect(screen.queryByText("composer")).toBeNull();
  expect(screen.getByTestId("location").textContent).toContain("batch=1");
  expect(screen.getByTestId("location").textContent).not.toContain("thread_document");
  fireEvent.click(await screen.findByRole("button", { name: "RG-2" }));
  await waitFor(() => expect(screen.getByTestId("location").textContent).toContain("thread=saved_batch_000"));
  expect(screen.getByTestId("location").textContent).not.toContain("batch=1");
  expect(screen.queryByLabelText("threads.batchDocuments")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "new thread" }));
  expect(await screen.findByText("composer")).toBeTruthy();
  expect(screen.getByTestId("location").textContent).not.toContain("batch=1");
  fireEvent.click(screen.getByRole("button", { name: "drawer batch" }));
  expect(await screen.findByLabelText("threads.batchDocuments")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "new thread" }));
  expect(await screen.findByText("composer")).toBeTruthy();
  expect(screen.getByTestId("location").textContent).not.toContain("batch=1");
});
