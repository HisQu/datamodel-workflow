import React from "react";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import App from "./App";

const mockTranslate = (key: string) => key;
const mockFetchJSON = jest.fn();
let mockAuthenticated = true;
let mockBranch = "research/topic";
let mockConsoleError: jest.SpyInstance;

// Jest 27 cannot resolve React Router 7's `react-router/dom` export. Use the
// same real declarative router exports through its package entry instead.
jest.mock("react-router-dom", () => {
  Object.assign(globalThis, { TextEncoder: require("util").TextEncoder });
  return jest.requireActual("react-router");
});
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: mockTranslate }) }));
jest.mock("./auth/AuthContext", () => ({
  AuthProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useAuth: () => ({ isAuthenticated: mockAuthenticated, userId: "owner-one", accountLoadFailed: false,
    account: null, permissionLevel: 1, fetchJSON: mockFetchJSON, logout: jest.fn() }),
}));
jest.mock("./ontologyBranch/OntologyBranchContext", () => ({
  OntologyBranchProvider: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  useOntologyBranch: () => ({ activeBranch: mockBranch }),
}));
jest.mock("./ontologyBranch/BranchSelector", () => () => <span>Branch control</span>);
jest.mock("./components/ui/LanguageThemeControls", () => () => null);
jest.mock("./components/ui/MarkdownRenderer", () => () => null);
jest.mock("./components/MainContent", () => () => null);
jest.mock("./components/RecordWorkspace", () => () => <div>Record workspace</div>);
jest.mock("./components/source/CorpusWorkspace", () => () => null);
jest.mock("./components/threads/ThreadsInbox", () => () => <div>Thread audit</div>);
jest.mock("./components/ontology/viewer/OntologyViewerPage", () => () => null);
jest.mock("./components/ui/ResizableSplitPane", () => () => null);
jest.mock("./components/auth/Profile", () => () => null);
jest.mock("./components/auth/AuthCubeShell", () => () => null);
jest.mock("./components/auth/LoginForm", () => () => <div>Login required</div>);
jest.mock("./auth/Verify", () => () => null);
jest.mock("./auth/ForgotPassword", () => () => null);
jest.mock("./auth/ResetPassword", () => () => null);
jest.mock("./components/threads/WorkflowOverview", () => () => <div>Workflow overview</div>);

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="route">{location.pathname}{location.search}</span>;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

function mount(initialEntry = "/app?branch=research%2Ftopic&project=project-one") {
  return render(<MemoryRouter initialEntries={[initialEntry]}><App /><LocationProbe /></MemoryRouter>);
}

function mockMetadataIO(metadata: Promise<unknown>) {
  mockFetchJSON.mockImplementation((path: string) => {
    if (path.includes("/api/regests/metadata")) return metadata;
    if (path.includes("/api/prompt-sets/default")) return Promise.resolve({
      prompt_set: { schema_version: 2, id: "installed", stages: [
        { id: "plan", parser: "plan", validator: "plan", messages: [{ role: "user", template: "Plan {intent}" }] },
        { id: "model", parser: "model", validator: "model", inputs: { plan: "plan" },
          messages: [{ role: "user", template: "Model {input.plan}" }] },
      ] }, can_write: false,
    });
    if (path.includes("/api/prompt-sets/")) return Promise.resolve({ items: [] });
    if (path.includes("/api/threads?")) return Promise.resolve([{
      _id: "thread-exact", owner_id: "owner-one", branch: mockBranch, task: "datamodel",
      intent_preview: "Saved attempt", status: "needs_review", current_attempt_id: "attempt-exact",
      documents: [], updated_at: "2026-09-01T12:00:00Z",
    }]);
    return Promise.resolve([]);
  });
}

beforeEach(() => {
  mockAuthenticated = true;
  mockBranch = "research/topic";
  mockFetchJSON.mockReset();
  mockConsoleError = jest.spyOn(console, "error").mockImplementation(() => {});
  sessionStorage.clear();
  localStorage.clear();
});

afterEach(() => mockConsoleError.mockRestore());

test("the final Pipelines tab opens while record metadata is pending and keeps the route scope", async () => {
  const metadata = deferred<unknown>();
  mockMetadataIO(metadata.promise);
  mount();
  expect(screen.getByRole("status").textContent).toBe("app.loadingRegests");
  const tabs = within(screen.getByRole("group", { name: "app.title" })).getAllByRole("button");
  expect(tabs[tabs.length - 1].textContent).toBe("pipelines.title");
  fireEvent.click(tabs[tabs.length - 1]);
  await screen.findByRole("heading", { name: "pipelines.title" });
  expect(screen.queryByText("app.loadingRegests")).toBeNull();
  const route = new URL(screen.getByTestId("route").textContent!, "https://test.invalid");
  expect(route.searchParams.get("view")).toBe("pipelines");
  expect(route.searchParams.get("branch")).toBe("research/topic");
  expect(route.searchParams.get("project")).toBe("project-one");
  expect(screen.getByRole("button", { name: "pipelines.title" }).getAttribute("aria-pressed")).toBe("true");
  expect(mockFetchJSON.mock.calls.some(([path]) => String(path).includes("branch=research%2Ftopic"))).toBe(true);
  fireEvent.click(await screen.findByRole("button", { name: /Saved attempt/ }));
  expect(screen.getByText("Thread audit")).toBeTruthy();
  const auditRoute = new URL(screen.getByTestId("route").textContent!, "https://test.invalid");
  expect(auditRoute.searchParams.get("view")).toBe("threads");
  expect(auditRoute.searchParams.get("thread")).toBe("thread-exact");
  expect(auditRoute.searchParams.get("branch")).toBe("research/topic");
  expect(auditRoute.searchParams.get("project")).toBe("project-one");
  await act(async () => metadata.resolve({ items: [], page: 1, has_next: false }));
  expect(mockConsoleError).not.toHaveBeenCalled();
});

test("record load failure leaves Pipelines accessible and logout removes its private workspace", async () => {
  const metadata = deferred<unknown>();
  mockMetadataIO(metadata.promise);
  const view = mount();
  await act(async () => metadata.reject(new Error("record metadata unavailable")));
  expect(screen.getByRole("alert").textContent).toBe("app.errorPrefix");
  fireEvent.click(screen.getByRole("button", { name: "pipelines.title" }));
  await screen.findByRole("heading", { name: "pipelines.title" });
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("button", { name: "drawer.openAria" })).toBeNull();
  mockBranch = "another-branch";
  view.rerender(<MemoryRouter><App /><LocationProbe /></MemoryRouter>);
  await screen.findByRole("heading", { name: "pipelines.title" });
  expect(new URL(screen.getByTestId("route").textContent!, "https://test.invalid").searchParams.get("view"))
    .toBe("pipelines");
  mockAuthenticated = false;
  view.rerender(<MemoryRouter><App /><LocationProbe /></MemoryRouter>);
  expect(screen.getByText("Login required")).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "pipelines.title" })).toBeNull();
  expect(mockConsoleError.mock.calls.every(([message]) => message === "Error fetching regests metadata:")).toBe(true);
});

test("a direct Pipelines deep link does not load legacy records even with a retained record id", async () => {
  mockMetadataIO(deferred<unknown>().promise);
  mount("/app?view=pipelines&rid=RG-1&branch=research%2Ftopic&project=project-one");
  await screen.findByRole("button", { name: /Saved attempt/ });
  expect(screen.getByRole("heading", { name: "pipelines.title" })).toBeTruthy();
  expect(mockFetchJSON.mock.calls.some(([path]) => String(path).includes("/api/regest"))).toBe(false);
  expect(mockConsoleError).not.toHaveBeenCalled();
});
