import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import App from "./App";

const mockGET = jest.fn();
let mockAuthenticated = true;
let mockOwner = "owner-one";
jest.mock("react-router-dom", () => {
  Object.assign(globalThis, { TextEncoder: require("util").TextEncoder });
  return jest.requireActual("react-router");
});
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));
jest.mock("./auth/AuthContext", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useAuth: () => ({ isAuthenticated: mockAuthenticated, authInitialized: true, userId: mockOwner, account: null }),
}));
jest.mock("./api/useBackendClient", () => ({ __esModule: true,
  default: () => ({ GET: mockGET }), requireData: (result: { data: unknown }) => result.data,
}));
jest.mock("./ontologyBranch/OntologyBranchContext", () => ({
  OntologyBranchProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useOntologyBranch: () => ({ activeBranch: "research/topic" }),
}));
jest.mock("./ontologyBranch/BranchSelector", () => () => <span>Branch control</span>);
jest.mock("./components/ui/LanguageThemeControls", () => () => null);
jest.mock("./application/DocumentSidebar", () => ({ onSelect }: { onSelect: (ref: object) => void }) =>
  <button onClick={() => onSelect({ corpus_id: "fictional", document_id: "DEMO-1", revision: "revision-1" })}>Select document</button>);
jest.mock("./application/RelatedThreads", () => () => null);
jest.mock("./documents/DocumentWorkspace", () => ({ reference }: { reference?: { document_id: string; revision?: string } }) =>
  <div>Document {reference?.document_id} {reference?.revision}</div>);
jest.mock("./components/pipelines/PipelinesWorkspace", () => ({ onOpenThread, resultSeed }: { onOpenThread: (id: string) => void; resultSeed?: object }) =>
  <section aria-label="Pipeline"><button onClick={() => onOpenThread("thread-exact")}>Open history</button>
    {resultSeed && <span data-testid="pipeline-seed">{JSON.stringify(resultSeed)}</span>}</section>);
jest.mock("./results/RecordedResultView", () => ({ reference, onReuse, onOpenDocument }: {
  reference: object; onReuse: (reference: object) => void; onOpenDocument: (reference: object) => void;
}) => <section aria-label="Exact result"><span data-testid="result-ref">{JSON.stringify(reference)}</span>
  <button onClick={() => onReuse(reference)}>Reuse exact result</button>
  <button onClick={() => onOpenDocument({ project_id: "project-one", corpus_id: "fictional", document_id: "DEMO-1", revision: "old", text_sha256: "b".repeat(64) })}>Recorded document</button></section>);
jest.mock("./discussions/ThreadWorkspace", () => ({ threadId }: { threadId?: string }) => <div>Thread {threadId}</div>);
jest.mock("./components/ontology/viewer/OntologyViewerPage", () => () => <div>Patrick ontology</div>);
jest.mock("./components/ui/ResizableSplitPane", () => ({ left, right }: { left: React.ReactNode; right: React.ReactNode }) => <>{left}{right}</>);
jest.mock("./components/source/CorpusWorkspace", () => ({ selectedDocumentId, onSelectDocument }: {
  selectedDocumentId: string | null; onSelectDocument: (id: string) => void;
}) => <section aria-label="Managed sources"><span data-testid="managed-source">{selectedDocumentId ?? "None"}</span>
  <button onClick={() => onSelectDocument("DEMO-1")}>Select managed source</button></section>);
jest.mock("./components/auth/Profile", () => () => <div>Profile panel</div>);
jest.mock("./components/auth/AuthCubeShell", () => () => null);
jest.mock("./components/auth/LoginForm", () => () => <div>Login required</div>);
jest.mock("./auth/Verify", () => () => null);
jest.mock("./auth/ForgotPassword", () => () => null);
jest.mock("./auth/ResetPassword", () => () => null);

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="route">{location.pathname}{location.search}</span>;
}
function mount(entry = "/app?branch=research%2Ftopic&project=project-one") {
  return render(<MemoryRouter initialEntries={[entry]}><App /><LocationProbe /></MemoryRouter>);
}
beforeEach(() => {
  mockAuthenticated = true; mockOwner = "owner-one"; mockGET.mockReset();
  mockGET.mockResolvedValue({ data: { config: { corpus_id: "fictional" } } });
});

test("Patrick's tabs keep their order and link the pipeline to private history", async () => {
  mount();
  const tabs = screen.getAllByRole("button").filter(button => button.classList.contains("app-topbar-view-button"));
  expect(tabs.map(button => button.textContent)).toEqual(["app.regestView", "app.splitView", "app.ontologyView", "threads.view", "corpus.sources", "pipelines.title"]);
  fireEvent.click(screen.getByRole("button", { name: "pipelines.title" }));
  await screen.findByRole("region", { name: "Pipeline" });
  expect(screen.queryByRole("button", { name: "Select document" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Open history" }));
  await screen.findByText("Thread thread-exact");
  const route = new URL(screen.getByTestId("route").textContent!, "https://test.invalid");
  expect(route.searchParams.get("branch")).toBe("research/topic");
  expect(route.searchParams.get("project")).toBe("project-one");
  expect(route.searchParams.get("thread")).toBe("thread-exact");
  expect(mockGET.mock.calls.some(([path]) => String(path).includes("/api/regest"))).toBe(false);
});

test("document selection pins its source revision and keeps Patrick's split viewer", async () => {
  mount();
  fireEvent.click(screen.getByRole("button", { name: "Select document" }));
  await screen.findByText("Document DEMO-1 revision-1");
  fireEvent.click(screen.getByRole("button", { name: "app.splitView" }));
  await screen.findByText("Patrick ontology");
  expect(screen.getByText("Document DEMO-1 revision-1")).toBeTruthy();
  expect(new URL(screen.getByTestId("route").textContent!, "https://test.invalid").searchParams.get("source_revision")).toBe("revision-1");
});

test("profile control toggles the embedded panel, keeping the viewer URL", async () => {
  mount("/app?view=ontology&branch=research%2Ftopic");
  await screen.findByText("Patrick ontology");
  fireEvent.click(screen.getByRole("link", { name: "app.profile" }));
  await screen.findByText("Profile panel");
  fireEvent.click(screen.getByRole("link", { name: "app.profile" }));
  await screen.findByText("Patrick ontology");
});

test("logout removes the private workflow surface", async () => {
  const view = mount("/app?view=pipelines");
  await screen.findByRole("region", { name: "Pipeline" });
  mockAuthenticated = false;
  view.rerender(<MemoryRouter><App /><LocationProbe /></MemoryRouter>);
  expect(screen.getByText("Login required")).toBeTruthy();
  expect(screen.queryByRole("region", { name: "Pipeline" })).toBeNull();
});

const recorded = { kind: "model", producer_id: "model", sha256: "a".repeat(64), origin: {
  thread_id: "private-producer", attempt_id: "old-run", item_id: "old-item", stage_id: "model", sha256: "a".repeat(64),
} };

test("an exact result opens and seeds the pipeline without opening its private producing thread", async () => {
  mount(`/app?view=threads&project=project-one&result=${encodeURIComponent(JSON.stringify(recorded))}`);
  expect(JSON.parse((await screen.findByTestId("result-ref")).textContent!)).toEqual(recorded);
  expect(screen.queryByText(/Thread private-producer/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Reuse exact result" }));
  expect(JSON.parse((await screen.findByTestId("pipeline-seed")).textContent!)).toEqual(recorded);
  const route = new URL(screen.getByTestId("route").textContent!, "https://test.invalid");
  expect(route.searchParams.get("thread")).toBeNull();
  expect(JSON.parse(route.searchParams.get("seed")!)).toEqual(recorded);
});

test("historical result document links retain the complete source identity", async () => {
  mount(`/app?view=threads&project=project-one&result=${encodeURIComponent(JSON.stringify(recorded))}`);
  fireEvent.click(await screen.findByRole("button", { name: "Recorded document" }));
  await screen.findByText("Document DEMO-1 old");
  const route = new URL(screen.getByTestId("route").textContent!, "https://test.invalid");
  expect(route.searchParams.get("source_revision")).toBe("old");
  expect(route.searchParams.get("source_hash")).toBe("b".repeat(64));
  expect(route.searchParams.get("source_project")).toBe("project-one");
  expect(route.searchParams.get("result")).toBeNull();
});


test.each([
  "corpus_id=foreign&source_project=project-one",
  "corpus_id=fictional&source_project=foreign-project",
])("source management does not reinterpret a foreign document ID: %s", async identity => {
  mount(`/app?view=sources&project=project-one&document_id=DEMO-1&${identity}&source_revision=old&source_hash=${"b".repeat(64)}`);
  expect((await screen.findByTestId("managed-source")).textContent).toBe("None");
  fireEvent.click(screen.getByRole("button", { name: "Select managed source" }));
  expect(screen.getByTestId("managed-source").textContent).toBe("DEMO-1");
  const route = new URL(screen.getByTestId("route").textContent!, "https://test.invalid");
  expect(route.searchParams.get("corpus_id")).toBe("fictional");
  for (const key of ["source_revision", "source_hash", "source_project", "rid", "source_document"])
    expect(route.searchParams.has(key)).toBe(false);
});

test("a historical document in the installed corpus can open current source management", async () => {
  mount("/app?view=sources&project=project-one&document_id=DEMO-1&corpus_id=fictional&source_project=project-one&source_revision=old");
  expect((await screen.findByTestId("managed-source")).textContent).toBe("DEMO-1");
});
