import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import SendToDesign from "./SendToDesign";
import { designFeedbackAvailable } from "./designFeedback";
import { publicThread, recording, starters, target, thread } from "./threadFixtures.testSupport";
import type { RecordedRun, Thread } from "./threadTypes";
import type { RecordedCheckpoint } from "./designFeedback";

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../auth", async () => { const { account } = await import("./threadFixtures.testSupport"); return { useAuth: () => ({ account }) }; });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const source = { source_id: "source", text: "Uploaded source", segments: [], document: { project_id: "project", corpus_id: "corpus", document_id: "upload", revision: "source-revision", text_sha256: "source-hash" } };
const extraction = { ...target, reference: { ...target.reference, kind: "extraction" }, payload: { summary: "Recorded extraction", abox: "", evidence: [] } };
const checkpoint = { ...recording.checkpoints[0], result: extraction };
const frozen: RecordedRun = { ...recording, prepared: { ...recording.prepared, documents: [source] }, checkpoints: [checkpoint] };

function mount(view: ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(view, { wrapper: ({ children }: { children: ReactNode }) => <QueryClientProvider client={queries}>{children}</QueryClientProvider> });
}
async function chooseAndSend() {
  fireEvent.click(screen.getByText("Send this result to design"));
  const option = await screen.findByRole("option", { name: "Model review" });
  fireEvent.change(screen.getByLabelText("Design pipeline"), { target: { value: option.getAttribute("value") } });
  fireEvent.change(screen.getByLabelText("Design feedback reason"), { target: { value: "This extraction reveals a missing relation" } });
  fireEvent.click(screen.getByText("Create design thread"));
}

describe("exact recorded feedback to design", () => {
  it("posts the exact current checkpoint, source and configured recipe without approving it", async () => {
    const bodies: unknown[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => {
      const request = new Request(input);
      if (request.method === "GET") return Response.json(starters);
      expect(new URL(request.url).pathname).toBe("/api/threads/thread/send-to-design");
      bodies.push(await request.json()); return Response.json({ ...publicThread, _id: "design-thread" });
    });
    const saved = vi.fn(async () => {});
    const open = vi.fn();
    const reference = vi.fn();
    mount(<SendToDesign thread={thread} recording={frozen} checkpoint={checkpoint} onSaved={saved} onOpenThread={open} onOpenReference={reference} />);
    await chooseAndSend();
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    expect(bodies).toEqual([{ expected_revision: 7, draft_item_id: "checkpoint", draft_revision: 1, new_thread_id: expect.any(String), reason: "This extraction reveals a missing relation", recipe_id: starters.items[0].recipe_id, recipe_source: starters.items[0].source }]);
    expect(screen.queryByText("Accept result")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Open design thread"));
    expect(open).toHaveBeenCalledWith("design-thread");
    fireEvent.click(screen.getAllByText("Open exact version")[1]);
    expect(reference).toHaveBeenCalledWith(source.document);
  });

  it("retains the original command when retrying after an uncertain response and revision refresh", async () => {
    const bodies: unknown[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async input => {
      const request = new Request(input);
      if (request.method === "GET") return Response.json(starters);
      bodies.push(await request.json()); return bodies.length === 1 ? Response.json({ detail: "Response unavailable" }, { status: 503 }) : Response.json({ ...publicThread, _id: "design-thread" });
    });
    const props = { recording: frozen, checkpoint, onSaved: vi.fn(async () => {}), onOpenReference: vi.fn() };
    const view = mount(<SendToDesign thread={thread} {...props} />);
    await chooseAndSend();
    expect(await screen.findByRole("alert")).toHaveTextContent("Response unavailable");
    view.rerender(<SendToDesign thread={{ ...thread, revision: 8 }} {...props} />);
    fireEvent.click(screen.getByText("Create design thread"));
    await waitFor(() => expect(bodies).toHaveLength(2));
    expect(bodies[1]).toEqual(bodies[0]);
  });

  it("offers feedback for recorded verification as well as extraction", () => {
    expect(designFeedbackAvailable(thread, frozen, { ...checkpoint, result: { ...extraction, reference: { ...extraction.reference, kind: "verification" } } })).toBe(true);
  });

  const unsupported: Array<[string, Thread, RecordedRun, RecordedCheckpoint]> = [
    ["no source", thread, { ...frozen, prepared: { ...frozen.prepared, documents: [] } }, checkpoint],
    ["historical run", { ...thread, prepared: { ...thread.prepared!, run_id: "newer-run" } }, frozen, checkpoint],
    ["active work", { ...thread, status: "running" } satisfies Thread, frozen, checkpoint],
    ["model draft", thread, frozen, { ...checkpoint, result: target }],
    ["no result", thread, frozen, { ...checkpoint, result: null }],
  ];
  it.each(unsupported)("does not offer unsupported feedback for %s", (_, selectedThread, selectedRecording, selectedCheckpoint) => {
    const fetch = vi.spyOn(globalThis, "fetch");
    mount(<SendToDesign thread={selectedThread} recording={selectedRecording} checkpoint={selectedCheckpoint} onSaved={vi.fn(async () => {})} onOpenReference={vi.fn()} />);
    expect(screen.queryByText("Send this result to design")).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });
});
