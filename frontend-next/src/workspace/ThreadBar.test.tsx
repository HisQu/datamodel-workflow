import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { components } from "../api/schema.generated";
import { account, events, nodes, publicThread, recording, reviewStep, starters, thread } from "../threads/threadFixtures.testSupport";
// Load the real conversation during test bootstrap; production still uses its lazy boundary.
import "../threads/ThreadChat";
import ThreadBar from "./ThreadBar";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../auth", async () => {
  const { account } = await import("../threads/threadFixtures.testSupport");
  return { useAuth: () => ({ account }) };
});

type Thread = components["schemas"]["PublicThreadView"];
const source: components["schemas"]["DocumentRef"] = {
  project_id: "project", corpus_id: "corpus", document_id: "doc", revision: "source-r1", text_sha256: "source-hash",
};
const preferences: components["schemas"]["UserWorkspaceRevision"] = {
  owner_id: account.id, project_id: "project", revision: 0,
  preferences: { thread_sort: "date", read_revisions: {} },
};
const clients = new Set<QueryClient>();
function page(items: Thread[], cursor?: string) {
  return Response.json(items, { headers: cursor ? { "X-Next-Cursor": cursor } : {} });
}
function mount(active?: string) {
  const onSelect = vi.fn();
  const onOpenReference = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  clients.add(client);
  const view = (active?: string) => <QueryClientProvider client={client}><ThreadBar projectId="project" branch="work" active={active}
    onSelect={onSelect} onOpenReference={onOpenReference} onOpenPipeline={vi.fn()} onNew={vi.fn()} /></QueryClientProvider>;
  const mounted = render(view(active));
  return { onSelect, onOpenReference, openThread: (id: string) => mounted.rerender(view(id)) };
}
function mockHttp(inbox: (url: URL) => Response) {
  const marks: components["schemas"]["UserWorkspacePreferences"][] = [];
  const decisions: unknown[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const request = new Request(input, init);
    const url = new URL(request.url);
    if (url.pathname === "/api/threads") return inbox(url);
    if (url.pathname === "/api/projects/project/preferences") {
      if (request.method === "GET") return Response.json(preferences);
      const body = await request.json();
      marks.push(body.preferences);
      return Response.json({ ...preferences, revision: 1, preferences: body.preferences });
    }
    if (url.pathname === "/api/pipelines/starters") return Response.json(starters);
    if (url.pathname === "/api/runs/thread") return Response.json({ ...thread, revision: decisions.length ? 8 : 7 });
    if (url.pathname === "/api/threads/thread/events") return Response.json({ ...events, items: [{
      ...events.items[0], body: { actor_id: "owner", event: {
        type: "created", intent: thread.intent, recipe_id: thread.recipe_id, branch: "work", documents: [source],
      } },
    }] });
    if (url.pathname === "/api/runs/thread/nodes") return Response.json(nodes);
    if (url.pathname === "/api/runs/thread/recording") return Response.json(recording);
    if (url.pathname === "/api/steps") return Response.json([reviewStep]);
    if (url.pathname === "/api/runs/thread/human-input") {
      decisions.push(await request.json());
      return Response.json({ ...thread, revision: 8 });
    }
    throw new Error(`Unexpected request ${request.url}`);
  });
  return { marks, decisions };
}
async function review() {
  await screen.findByRole("button", { name: "Mark reviewed" });
  fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Checked the exact source" } });
  fireEvent.click(screen.getByRole("button", { name: "Mark reviewed" }));
}
async function startReviewSession() {
  const mounted = mount();
  fireEvent.click(screen.getByRole("button", { name: "Needs you" }));
  await screen.findByRole("button", { name: "More threads" });
  mounted.openThread("thread");
  return mounted;
}
afterEach(() => {
  cleanup();
  clients.forEach(client => client.clear());
  clients.clear();
  vi.restoreAllMocks();
});

describe("ThreadBar review queue", () => {
  it("requests the canonical attention group for Needs you, including input threads", async () => {
    const queries: URL[] = [];
    const input = { ...publicThread, _id: "input", name: "Correct this draft", status: "needs_input" as const };
    mockHttp(url => {
      queries.push(url);
      return page(url.searchParams.get("status") === "needs_attention" ? [input] : [publicThread]);
    });
    const { onSelect } = mount();
    await screen.findByRole("button", { name: /Pipeline/ });
    fireEvent.click(screen.getByRole("button", { name: "Needs you" }));
    fireEvent.click(await screen.findByRole("button", { name: /Correct this draft/ }));
    expect(onSelect).toHaveBeenCalledWith("input");
    expect(queries.some(url => url.searchParams.get("status") === "needs_attention"
      && url.searchParams.get("branch") === "work" && url.searchParams.get("sort") === "date")).toBe(true);
    expect(queries.some(url => url.searchParams.get("status") === "needs_review")).toBe(false);
  });

  it("after a real decision reads fresh cursor pages, skips active, and marks only the selected revision", async () => {
    const cursors: string[] = [];
    const cached = { ...publicThread, _id: "cached", revision: 1 };
    const following = { ...publicThread, _id: "following", status: "needs_input" as const, revision: 19 };
    let sessionOpen = false;
    const { marks, decisions } = mockHttp(url => {
      if (url.searchParams.get("status") !== "needs_attention") return page([publicThread, cached]);
      const cursor = url.searchParams.get("cursor") ?? "";
      cursors.push(cursor);
      return cursor === "" ? page(sessionOpen ? [publicThread] : [publicThread, cached], "after-active") : page([following]);
    });
    const { onSelect, onOpenReference } = await startReviewSession();
    sessionOpen = true;
    cursors.length = 0;
    const sourceChip = await screen.findByText(/doc.*source-r1/, { selector: "summary" });
    const sourceDetails = sourceChip.closest("details")!;
    sourceDetails.open = true;
    fireEvent.click(within(sourceDetails).getByRole("button", { name: "Open exact version" }));
    expect(onOpenReference).toHaveBeenCalledExactlyOnceWith(source);
    await review();
    await waitFor(() => expect(onSelect).toHaveBeenCalledExactlyOnceWith("following"));
    await waitFor(() => expect(marks).toEqual([{ thread_sort: "date", read_revisions: { following: 19 } }]));
    // Refreshing the run and saving read preferences also refresh the visible first page.
    expect(cursors.filter(Boolean)).toEqual(["after-active"]);
    expect(decisions).toEqual([{ expected_revision: 7, input: {
      actor_id: "owner", step_id: "review-model", reason: "Checked the exact source", payload: { decision: "accept" },
    } }]);
  });

  it("leaves the active thread selected when the attention pages are exhausted", async () => {
    const cursors: string[] = [];
    const { marks } = mockHttp(url => {
      if (url.searchParams.get("status") !== "needs_attention") return page([publicThread]);
      const cursor = url.searchParams.get("cursor") ?? "";
      cursors.push(cursor);
      return cursor === "" ? page([publicThread], "end") : page([]);
    });
    const { onSelect } = await startReviewSession();
    cursors.length = 0;
    await review();
    await waitFor(() => expect(cursors.filter(Boolean)).toEqual(["end"]));
    expect(onSelect).not.toHaveBeenCalled();
    expect(marks).toEqual([]);
  });

  it("shows a failed next-page read without selecting or marking a thread", async () => {
    const { marks } = mockHttp(url => {
      if (url.searchParams.get("status") !== "needs_attention") return page([publicThread]);
      return url.searchParams.has("cursor")
        ? Response.json({ detail: { message: "Queue could not be read" } }, { status: 503 })
        : page([publicThread], "next");
    });
    const { onSelect } = await startReviewSession();
    await review();
    expect(await screen.findByRole("alert")).toHaveTextContent("Queue could not be read");
    expect(onSelect).not.toHaveBeenCalled();
    expect(marks).toEqual([]);
  });

  it("keeps an ordinary multi-step thread open after a decision without querying the attention queue", async () => {
    const queries: URL[] = [];
    const { marks, decisions } = mockHttp(url => { queries.push(url); return page([publicThread]); });
    const { onSelect } = mount("thread");
    await review();
    await screen.findByText(/paused.*revision 8/);
    await waitFor(() => expect(screen.getByRole("button", { name: "Mark reviewed" })).toBeDisabled());
    expect(decisions).toHaveLength(1);
    expect(queries.every(url => !url.searchParams.has("status"))).toBe(true);
    expect(onSelect).not.toHaveBeenCalled();
    expect(marks).toEqual([]);
  });
});
