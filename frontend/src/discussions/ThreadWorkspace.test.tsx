import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import useBackendClient from "../api/useBackendClient";
import ThreadWorkspace from "./ThreadWorkspace";
import type { ThreadWorkspaceProps } from "./ThreadWorkspace";
import type { Schema } from "./contracts";
import { owner, source, recipes, thread, run, recording, nodes, reviewStep, events, document } from "./fixtures.testSupport";

jest.mock("../auth/AuthContext", () => ({ useAuth: jest.fn() }));
jest.mock("openapi-fetch", () => ({ __esModule: true, default: jest.fn() }));
jest.mock("../api/useBackendClient", () => ({ __esModule: true, default: jest.fn(), requireData: jest.requireActual("../api/useBackendClient").requireData }));
jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

function response<T>(data: T, cursor?: string) {
  return { data, response: { ok: true, status: 200, headers: { get: (name: string) => name === "X-Next-Cursor" ? cursor ?? null : null } } };
}
let get: jest.Mock;
let post: jest.Mock;
let put: jest.Mock;
let prefRevision: number;
let preferences: Schema["UserWorkspacePreferences"];
let queries: QueryClient;
const auth = (id: string | null = owner) => (useAuth as jest.Mock).mockReturnValue({ userId: id, isAuthenticated: !!id });

beforeEach(() => {
  auth();
  Object.defineProperty(globalThis, "crypto", { configurable: true, value: { randomUUID: jest.fn(() => "new-fictional-thread") } });
  prefRevision = 0; preferences = { thread_sort: "date", thread_order: ["hidden", "one", "two"], read_revisions: {} };
  get = jest.fn(async (path: string, options?: any) => {
    if (path === "/api/threads") return response([thread("one"), thread("two")]);
    if (path === "/api/pipelines/starters") return response({ items: recipes });
    if (path === "/api/projects/{project_id}/preferences") return response({ owner_id: owner, project_id: "fictional-project", revision: prefRevision, preferences });
    if (path === "/api/runs/{thread_id}") return response({ ...run, thread_id: options.params.path.thread_id });
    if (path === "/api/runs/{thread_id}/nodes") return response(nodes);
    if (path === "/api/runs/{thread_id}/recording") return response(recording);
    if (path === "/api/steps") return response([reviewStep]);
    if (path === "/api/threads/{thread_id}/events") return response(events(options.params.path.thread_id));
    throw new Error(`Unexpected fixture endpoint ${path}`);
  });
  post = jest.fn(async (path: string, options: any) => path === "/api/threads" ? response(thread(options.body.thread_id)) : response(run));
  put = jest.fn(async (_path: string, options: any) => {
    preferences = options.body.preferences; prefRevision += 1;
    return response({ owner_id: owner, project_id: "fictional-project", revision: prefRevision, preferences });
  });
  (useBackendClient as jest.Mock).mockReturnValue({ GET: get, POST: post, PUT: put });
  queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
});
afterEach(() => queries.clear());

function workspace(extra: Partial<ThreadWorkspaceProps> = {}) {
  const props = { branch: "fixture", projectId: "fictional-project", onSelectThread: jest.fn(), onOpenDocument: jest.fn(), onOpenPipeline: jest.fn(), ...extra };
  const view = render(<QueryClientProvider client={queries}><ThreadWorkspace {...props} /></QueryClientProvider>);
  return { ...view, props };
}

test("inbox follows the server cursor, search and recipe filters without task aliases", async () => {
  get.mockReset();
  get.mockImplementation(async (path: string, options?: any) => {
    if (path === "/api/threads") return response([thread(options?.params.query.cursor ? "two" : "one")], options?.params.query.cursor ? undefined : "opaque-server-cursor");
    if (path === "/api/pipelines/starters") return response({ items: recipes });
    return response({ owner_id: owner, project_id: "fictional-project", preferences, revision: 0 });
  });
  workspace({ selectedDocumentId: "fictional-document" });
  await screen.findByText("Fixture one");
  fireEvent.click(screen.getByText("More threads"));
  await screen.findByText("Fixture two");
  expect(get.mock.calls.some(([path, options]) => path === "/api/threads" && options.params.query.cursor === "opaque-server-cursor")).toBe(true);
  fireEvent.change(screen.getByLabelText("Search threads"), { target: { value: "literal fixture" } });
  fireEvent.change(screen.getByLabelText("Filter by recipe"), { target: { value: "review" } });
  await waitFor(() => expect(get.mock.calls.some(([path, options]) => path === "/api/threads"
    && options.params.query.search === "literal fixture" && options.params.query.recipe_id === "review")).toBe(true));
  const listing = get.mock.calls.filter(([path]) => path === "/api/threads");
  listing.forEach(([, options]) => {
    expect(options.params.query.document_id).toBe("fictional-document");
    expect(options.params.query).not.toHaveProperty("task");
    expect(options.params.query).not.toHaveProperty("after");
  });
});

test("creates with the exact recipe source and selected document then opens pipeline configuration", async () => {
  const view = workspace({ selectedDocumentId: "fictional-document" });
  await screen.findByText("Fixture one");
  fireEvent.click(screen.getByText("New thread"));
  fireEvent.change(screen.getByLabelText("Recipe"), { target: { value: screen.getByRole("option", { name: /Review fixture · Personal/ }).getAttribute("value") } });
  fireEvent.change(screen.getByLabelText("Intent"), { target: { value: "Inspect fictional material" } });
  fireEvent.click(screen.getByText("Create thread"));
  await waitFor(() => expect(view.props.onSelectThread).toHaveBeenCalledWith("new-fictional-thread"));
  expect(view.props.onOpenPipeline).toHaveBeenCalledWith("new-fictional-thread");
  expect(post).toHaveBeenCalledWith("/api/threads", { body: { thread_id: "new-fictional-thread", branch: "fixture",
    recipe_id: "review", recipe_source: source, intent: "Inspect fictional material", document_ids: ["fictional-document"] } });
  expect(post.mock.calls.some(([path]) => path === "/api/runs")).toBe(false);
});

test("Document New thread handoff opens compose immediately", async () => {
  workspace({ selectedDocumentId: document.document_id, initiallyCreating: true });
  await screen.findByRole("form", { name: "New thread" });
  expect(screen.getByLabelText("Intent")).toBeInTheDocument();
  expect(screen.getByText(`Document: ${document.document_id}`)).toBeInTheDocument();
});

test("recorded document links pass their complete frozen identities", async () => {
  const view = workspace({ threadId: "one" });
  await screen.findByText("Created fictional thread");
  screen.getAllByRole("button", { name: document.document_id }).forEach(button => fireEvent.click(button));
  const sourceButtons = await screen.findAllByRole("button", { name: "Open document" });
  sourceButtons.forEach(button => fireEvent.click(button));
  expect(view.props.onOpenDocument).toHaveBeenCalled();
  (view.props.onOpenDocument as jest.Mock).mock.calls.forEach(([reference]) => expect(reference).toEqual(document));
});

test("shows real history and recorded replies; human review carries current revision, actor and reason", async () => {
  workspace({ threadId: "one" });
  await screen.findByText("Fictional request from history");
  await screen.findByText("Recorded fictional answer");
  const review = await screen.findByText("Mark reviewed");
  expect(review).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Checked fixture evidence" } });
  fireEvent.click(review);
  await waitFor(() => expect(post).toHaveBeenCalledWith("/api/runs/{thread_id}/human-input", {
    params: { path: { thread_id: "one" } }, body: { expected_revision: 3,
      input: { actor_id: owner, step_id: "review", reason: "Checked fixture evidence", payload: { decision: "accept" } } },
  }));
});

test("manual order and unread revisions are saved with preference CAS and retain hidden IDs", async () => {
  const view = workspace();
  await screen.findByText("Fixture one");
  await waitFor(() => expect(screen.getByLabelText("Thread order")).not.toBeDisabled());
  fireEvent.change(screen.getByLabelText("Thread order"), { target: { value: "manual" } });
  await screen.findByLabelText("Move Fixture two up");
  await waitFor(() => expect(screen.getByLabelText("Move Fixture two up")).not.toBeDisabled());
  fireEvent.click(screen.getByLabelText("Move Fixture two up"));
  await waitFor(() => expect(put.mock.calls.some(([, options]) => options.body.preferences.thread_order.join(",") === "hidden,two,one")).toBe(true));
  await waitFor(() => expect(screen.getByLabelText("Move Fixture two up")).not.toBeDisabled());
  fireEvent.click(screen.getByText("Fixture one"));
  await waitFor(() => expect(put.mock.calls.some(([, options]) => options.body.preferences.read_revisions.one === 3)).toBe(true));
  expect(view.props.onSelectThread).toHaveBeenCalledWith("one");
  put.mock.calls.forEach(([, options]) => { expect(options.body.expected_revision).toEqual(expect.any(Number)); expect(options.body.operation_id).toBeTruthy(); });
});

test("a new owner never sees old data and stale creation cannot navigate the new workspace", async () => {
  let resolveCreate!: (value: unknown) => void;
  post.mockImplementation(() => new Promise(resolve => { resolveCreate = resolve; }));
  const view = workspace();
  await screen.findByText("Fixture one");
  fireEvent.click(screen.getByText("New thread"));
  fireEvent.change(screen.getByLabelText("Recipe"), { target: { value: screen.getByRole("option", { name: /Review fixture · Personal/ }).getAttribute("value") } });
  fireEvent.click(screen.getByText("Create thread"));
  await waitFor(() => expect(post).toHaveBeenCalled());
  auth("fictional-other");
  view.rerender(<QueryClientProvider client={queries}><ThreadWorkspace {...view.props} /></QueryClientProvider>);
  expect(screen.queryByText("Fixture one")).not.toBeInTheDocument();
  await act(async () => { resolveCreate(response(thread("new-fictional-thread"))); });
  expect(view.props.onSelectThread).not.toHaveBeenCalled();
  expect(view.props.onOpenPipeline).not.toHaveBeenCalled();
  await screen.findAllByText(/response does not belong/);
});
