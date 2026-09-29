import React from "react";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useSearchParams } from "react-router-dom";
import { threadViewUpdates } from "../../navigation/appViews";
import ThreadsInbox from "./ThreadsInbox";

let mockBranch = "main";
let mockUserId: string | null = "reader";
const mockGet = jest.fn();
const mockPost = jest.fn();
const mockApi = { get: mockGet, post: mockPost, put: jest.fn() };
const mockSetOptions = jest.fn();
const mockRouterContext = React.createContext<[
  URLSearchParams, React.Dispatch<React.SetStateAction<URLSearchParams>>
] | null>(null);

jest.mock("react-router-dom", () => ({ useSearchParams: () => {
  const [params, setParams] = require("react").useContext(mockRouterContext);
  return [params, (next: React.SetStateAction<URLSearchParams>, options?: { replace?: boolean }) => {
    mockSetOptions(options);
    setParams(next);
  }];
} }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../auth/AuthContext", () => ({ useAuth: () => ({ fetchJSON: jest.fn(), userId: mockUserId }) }));
jest.mock("../../ontologyBranch/OntologyBranchContext", () => ({ useOntologyBranch: () => ({ activeBranch: mockBranch }) }));
jest.mock("../../api/client", () => ({ createApiClient: () => mockApi }));
jest.mock("../../threads/useThreadList", () => ({ useThreadList: () => ({ threads: [], loading: false,
  loadingMore: false, hasMore: false, error: null, queryInput: "", setQueryInput: jest.fn(), upsert: jest.fn(),
  reload: jest.fn(), loadMore: jest.fn() }) }));
jest.mock("../../threads/useThreadEvents", () => ({ useThreadEvents: () => ({ thread: null, items: [],
  loading: false, error: null, refresh: jest.fn(), adopt: jest.fn() }) }));
jest.mock("../../threads/workspaceMemory", () => ({ setThreadWorkspaceOwner: jest.fn() }));
jest.mock("./ThreadList", () => ({ __esModule: true, default: ({ onNew }: { onNew: () => void }) =>
  <button onClick={onNew}>Ordinary new thread</button> }));
jest.mock("./ThreadComposer", () => ({ __esModule: true, default: ({ documentId, initialTask, onSave }: {
  documentId: string | null; initialTask?: "annotation" | "datamodel" | "extraction";
  onSave: (ids: string[], intent: string, task: "annotation" | "datamodel" | "extraction") => Promise<void>;
}) => {
  const [task] = require("react").useState(initialTask ?? (documentId ? "annotation" : "datamodel"));
  const [draft, setDraft] = require("react").useState("");
  return <div><output data-testid="composer-task">{task}</output>
    <output data-testid="composer-document">{documentId}</output>
    <input aria-label="Unsaved intent" value={draft} onChange={event => setDraft(event.target.value)} />
    <button onClick={() => void onSave(documentId ? [documentId] : [], draft, task)}>Save intent</button></div>;
} }));
jest.mock("./LinkedRecordsPanel", () => ({ __esModule: true, default: () => null }));
jest.mock("./ThreadDetail", () => ({ __esModule: true, default: () => null }));
jest.mock("./ModelGenerationPanel", () => ({ __esModule: true, default: () => null }));
jest.mock("./ThreadBatchPanel", () => ({ __esModule: true, default: () => null }));

function Entry() {
  const [params, setParams] = useSearchParams();
  const navigate = (documentId: string, task?: "datamodel", create = true) => setParams(previous => {
    const next = new URLSearchParams(previous);
    Object.entries(threadViewUpdates(documentId, null, create, task)).forEach(([key, value]) =>
      value === null ? next.delete(key) : next.set(key, value));
    return next;
  });
  return <><button onClick={() => navigate("RG-1")}>Annotation entry</button>
    <button onClick={() => navigate("RG-1", "datamodel")}>Ontology entry</button>
    <button onClick={() => navigate("RG-2", "datamodel")}>Other record model</button>
    <button onClick={() => navigate("RG-3", undefined, false)}>Other record threads</button>
    <output data-testid="location">{params.toString()}</output>
    <ThreadsInbox selectedDocumentId={params.get("thread_document")} onOpenDocument={jest.fn()} /></>;
}

function Router() {
  const state = React.useState(() => new URLSearchParams(
    "view=threads&thread_document=RG-1&new_thread=1&new_thread_task=datamodel"));
  return <mockRouterContext.Provider value={state}><Entry /></mockRouterContext.Provider>;
}

beforeEach(() => {
  mockBranch = "main"; mockUserId = "reader";
  mockPost.mockReset();
  mockSetOptions.mockClear();
  mockGet.mockImplementation(async (url: string) => url.includes("capabilities") ?
    { annotation_ready: true, datamodel_generation_ready: true } : []);
});

test("ontology entry preselects a datamodel record and each explicit same-record entry resets the composer", async () => {
  render(<Router />);
  expect((await screen.findByTestId("composer-task")).textContent).toBe("datamodel");
  expect(screen.getByTestId("composer-document").textContent).toBe("RG-1");
  await waitFor(() => expect(screen.getByTestId("location").textContent).not.toContain("new_thread_task"));
  fireEvent.change(screen.getByLabelText("Unsaved intent"), { target: { value: "Old unsaved model" } });
  fireEvent.click(screen.getByRole("button", { name: "Ontology entry" }));
  await waitFor(() => expect((screen.getByLabelText("Unsaved intent") as HTMLInputElement).value).toBe(""));
  fireEvent.click(screen.getByRole("button", { name: "Annotation entry" }));
  await waitFor(() => expect(screen.getByTestId("composer-task").textContent).toBe("annotation"));
  fireEvent.click(screen.getByRole("button", { name: "Ontology entry" }));
  await waitFor(() => expect(screen.getByTestId("composer-task").textContent).toBe("datamodel"));
  fireEvent.click(screen.getByRole("button", { name: "Other record model" }));
  await waitFor(() => expect(screen.getByTestId("composer-document").textContent).toBe("RG-2"));
  expect(screen.getByTestId("composer-task").textContent).toBe("datamodel");
  fireEvent.click(screen.getByRole("button", { name: "Other record threads" }));
  await waitFor(() => expect(screen.queryByTestId("composer-task")).toBeNull());
  fireEvent.click(screen.getByRole("button", { name: "Ordinary new thread" }));
  expect((await screen.findByTestId("composer-task")).textContent).toBe("annotation");
});

test("a legacy ontology entry waits for the account owner before consuming the datamodel command", async () => {
  mockUserId = null;
  const view = render(<Router />);
  expect(screen.queryByTestId("composer-task")).toBeNull();
  expect(screen.getByTestId("location").textContent).toContain("new_thread=1");
  mockUserId = "reader";
  view.rerender(<Router />);
  expect((await screen.findByTestId("composer-task")).textContent).toBe("datamodel");
  expect(screen.getByTestId("composer-document").textContent).toBe("RG-1");
  await waitFor(() => expect(screen.getByTestId("location").textContent).not.toContain("new_thread=1"));
  expect(mockSetOptions).toHaveBeenCalledWith({ replace: true });
});

test("branch and owner switches close the old composer rather than carrying its task", async () => {
  const view = render(<Router />);
  expect((await screen.findByTestId("composer-task")).textContent).toBe("datamodel");
  mockBranch = "review";
  view.rerender(<Router />);
  await waitFor(() => expect(screen.queryByTestId("composer-task")).toBeNull());
  fireEvent.click(screen.getByRole("button", { name: "Annotation entry" }));
  expect((await screen.findByTestId("composer-task")).textContent).toBe("annotation");
  mockUserId = "another-reader";
  view.rerender(<Router />);
  await waitFor(() => expect(screen.queryByTestId("composer-task")).toBeNull());
});

test("an old owner's deferred save cannot navigate the new owner's workspace", async () => {
  let resolveSave!: (value: unknown) => void;
  mockPost.mockImplementation(() => new Promise(resolve => { resolveSave = resolve; }));
  const originalCrypto = Object.getOwnPropertyDescriptor(global, "crypto");
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "old-owner" } });
  try {
    const view = render(<Router />);
    expect((await screen.findByTestId("composer-task")).textContent).toBe("datamodel");
    fireEvent.change(screen.getByLabelText("Unsaved intent"), { target: { value: "Old private intent" } });
    fireEvent.click(screen.getByRole("button", { name: "Save intent" }));
    expect(mockPost).toHaveBeenCalledWith("/api/threads/intents", expect.objectContaining({ intent: "Old private intent" }));
    mockUserId = "another-reader";
    view.rerender(<Router />);
    await act(async () => resolveSave({ _id: "old-private-thread", branch: "main", revision: 1 }));
    expect(screen.getByTestId("location").textContent).not.toContain("thread=old-private-thread");
  } finally {
    if (originalCrypto) Object.defineProperty(global, "crypto", originalCrypto);
    else Reflect.deleteProperty(global, "crypto");
  }
});
