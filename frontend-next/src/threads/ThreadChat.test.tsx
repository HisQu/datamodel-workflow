import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import ThreadChat from "./ThreadChat";
import PendingHumanInput from "./PendingHumanInput";
import ThreadRunControls from "./ThreadRunControls";
import ThreadContinuation from "./ThreadContinuation";
import ThreadIntentForm from "./ThreadIntentForm";
import ResultView from "./ResultView";
import { continuation, events, nodes, pendingNode, publicThread, recording, reviewStep, starters, target, thread } from "./threadFixtures.testSupport";
import { projection } from "../ontology/modelReview.testSupport";
import type { RecordedRun, StepResult } from './threadTypes';

vi.hoisted(() => vi.stubEnv("VITE_API_BASE", "http://localhost"));
vi.mock("../auth", async () => { const { account } = await import("./threadFixtures.testSupport"); return { useAuth: () => ({ account }) }; });

function mount(view: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(<QueryClientProvider client={client}>{view}</QueryClientProvider>);
}
function mockHttp(handler: (request: Request) => Response | Promise<Response>) {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => handler(new Request(input, init)));
}
function json(payload: unknown, status = 200) { return Response.json(payload, { status }); }
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("ThreadChat recorded state and canonical commands", () => {
  it.each([true, false])('uses the frozen source for an exactly matching historical edit target (matching selector: %s)', async matches => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    const reference = { ...target.reference, kind: 'annotations', origin: { ...target.reference.origin!, attempt_id: 'historical-run' } };
    const annotation: StepResult = { reference, report: { valid: true }, payload: { header: [{ type: 'Person', value: 'Ada', start: 0, end: 3 }], subentries: [] } };
    const document = { project_id: 'project', corpus_id: 'corpus', document_id: 'doc', revision: 'old-source', text_sha256: 'exact-source' };
    const selected: RecordedRun = { ...recording, checkpoints: [], prepared: { ...recording.prepared,
      context_reference: matches ? reference : { ...reference, sha256: 'other-result' }, bound_inputs: { 'external.result': annotation },
      documents: [{ document, source_id: 'doc', text: 'Ada', segments: [{ document, segment_id: 'header', start: 0, end: 3 }] }],
      steps: [{ id: 'edit', kind: 'edit', inputs: { target: 'external.result' } }] } };
    mockHttp(request => {
      const path = new URL(request.url).pathname;
      if (path === '/api/runs/thread') return json(thread);
      if (path.endsWith('/events')) return json(events);
      if (path.endsWith('/nodes')) return json({ ...nodes, pending_step_id: 'edit', nodes: [{ ...pendingNode, id: 'edit', kind: 'edit', output_type: 'edit' }] });
      if (path.endsWith('/recording')) return json(selected);
      if (path === '/api/steps') return json([{ ...reviewStep, kind: 'edit', output: 'edit' }]);
      throw new Error(`Unexpected request ${request.url}`);
    });
    mount(<ThreadChat threadId='thread' onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    await screen.findByText('Edit this exact result');
    if (matches) expect(screen.getByLabelText('Annotations on frozen source')).toBeInTheDocument();
    else expect(screen.queryByLabelText('Annotations on frozen source')).not.toBeInTheDocument();
  });
  it('offers an exactly resolved result to the pipeline without mutating or approving it', async () => {
    const opened = vi.fn();
    const fetch = mockHttp(async request => {
      expect(new URL(request.url).pathname).toBe('/api/results/read');
      expect(await request.json()).toEqual({ reference: target.reference });
      return json(target);
    });
    mount(<ThreadChat threadId='thread' resultReference={target.reference} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} onReuseResult={opened} />);
    fireEvent.click(await screen.findByRole('button', { name: 'Use as pipeline input' }));
    expect(opened).toHaveBeenCalledExactlyOnceWith(target.reference);
    expect(fetch).toHaveBeenCalledOnce();
    expect(screen.getByText('A model draft')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Accept result' })).not.toBeInTheDocument();
  });
  it.each(["exact", "recorded"])("opens a %s model term with its exact candidate and closure", async mode => {
    HTMLElement.prototype.scrollIntoView = vi.fn();
    const reference = mode === "exact" ? { ...target.reference, origin: { ...target.reference.origin!, attempt_id: "historical-run", item_id: "historical-item" } } : target.reference;
    const data = projection(reference);
    data.graph.entities.classes = [{ iri: "urn:Person", type: "classes", label: [{ value: "Person" }], definition: [], children: [], parents: [], domain: [], range: [] }];
    const open = vi.fn();
    mockHttp(request => {
      const path = new URL(request.url).pathname;
      if (path === "/api/results/read") return json({ ...target, reference });
      if (path === "/api/results/model-review") return json(data);
      if (path === "/api/runs/thread") return json(thread);
      if (path.endsWith("/events")) return json(events);
      if (path.endsWith("/nodes")) return json(nodes);
      if (path.endsWith("/recording")) return json(recording);
      if (path === "/api/steps") return json([reviewStep]);
      throw new Error(`Unexpected request ${request.url}`);
    });
    mount(<ThreadChat threadId="thread" resultReference={mode === "exact" ? reference : undefined} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} onOpenOntology={open} />);
    const summary = await screen.findByText("Model review and frozen candidate");
    const details = summary.closest("details")!;
    details.open = true; fireEvent(details, new Event("toggle"));
    fireEvent.click(await screen.findByRole("button", { name: "Person" }));
    expect(open).toHaveBeenCalledWith({ view: "ontology", result_reference: reference, release_sha256: data.snapshot.closure_sha256, term_iri: "urn:Person" });
  });
  it("opens canonical model review for the exact selected historical reference", async () => {
    const reference = { ...target.reference, origin: { ...target.reference.origin!, attempt_id: "historical-run", item_id: "historical-item" } };
    let reviewBody: unknown;
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (path === "/api/results/read") return json({ ...target, reference });
      if (path === "/api/results/model-review") {
        reviewBody = await request.json();
        return json({ status: "unavailable", reason: "private_context", reference, proposal: target.payload, report: target.report, check_evidence: null, comparison: null });
      }
      throw new Error(`Unexpected request ${request.url}`);
    });
    mount(<ThreadChat threadId="thread" resultReference={reference} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    expect(await screen.findByText("A model draft")).toBeInTheDocument();
    const summary = screen.getByText("Model review and frozen candidate");
    const details = summary.closest("details")!;
    details.open = true; fireEvent(details, new Event("toggle"));
    await waitFor(() => expect(reviewBody).toEqual({ reference }));
    expect(screen.getAllByText("A model draft").length).toBeGreaterThan(0);
    expect(screen.queryByText("Accepted result")).not.toBeInTheDocument();
  });
  it("shows actual authors and model recording, without calling a draft accepted", async () => {
    mockHttp(request => {
      const path = new URL(request.url).pathname;
      if (path === "/api/runs/thread") return json(thread);
      if (path.endsWith("/events")) return json(events);
      if (path.endsWith("/nodes")) return json(nodes);
      if (path.endsWith("/recording")) return json(recording);
      if (path === "/api/steps") return json([reviewStep]);
      throw new Error(`Unexpected request ${request.url}`);
    });
    const open = vi.fn();
    const pipeline = vi.fn();
    mount(<ThreadChat threadId="thread" onOpenReference={open} onOpenPipeline={pipeline} />);
    expect(await screen.findByText("A model draft")).toBeInTheDocument();
    expect(screen.getByText(/recorded-model \(software\)/)).toBeInTheDocument();
    expect(screen.getByText("owner", { selector: "strong" })).toBeInTheDocument();
    expect(screen.queryByText("Accepted result")).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Recorded conversation (1 messages)"));
    expect(screen.getByText("Recorded model response")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Open exact version"));
    expect(open).toHaveBeenCalledWith(target.reference);
    fireEvent.click(screen.getByText("Open pipeline"));
    expect(pipeline).toHaveBeenCalledWith("thread");
  });

  it("posts an explicit review decision with actor and observed revision", async () => {
    const saved = vi.fn(async () => {});
    const bodies: unknown[] = [];
    mockHttp(async request => { expect(new URL(request.url).pathname).toBe("/api/runs/thread/human-input"); bodies.push(await request.json()); return json({ ...thread, revision: 8 }); });
    mount(<PendingHumanInput thread={thread} node={pendingNode} step={reviewStep} accountId="owner" target={target} onSaved={saved} onRefresh={vi.fn(async () => {})} />);
    expect(screen.getByRole("button", { name: "Mark reviewed" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Checked the exact draft" } });
    fireEvent.click(screen.getByRole("button", { name: "Mark reviewed" }));
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    expect(bodies).toEqual([{ expected_revision: 7, input: { actor_id: "owner", step_id: "review-model", reason: "Checked the exact draft", payload: { decision: "accept" } } }]);
    expect(screen.queryByRole("button", { name: "Accept result" })).not.toBeInTheDocument();
  });

  it("refreshes after CAS conflict and does not advance the reviewer", async () => {
    const saved = vi.fn(async () => {});
    const refresh = vi.fn(async () => {});
    mockHttp(() => json({ detail: { message: "Thread revision changed", code: "revision_conflict" } }, 409));
    mount(<PendingHumanInput thread={thread} node={pendingNode} step={reviewStep} accountId="owner" onSaved={saved} onRefresh={refresh} />);
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Requested correction" } });
    fireEvent.click(screen.getByRole("button", { name: "Request changes" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Thread revision changed");
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
    expect(saved).not.toHaveBeenCalled();
  });

  it("does not submit on behalf of another assigned actor", () => {
    const fetch = mockHttp(() => { throw new Error("No write is authorized"); });
    mount(<PendingHumanInput thread={thread} node={{ ...pendingNode, awaiting_actor_id: "another-owner" }} step={reviewStep} accountId="owner" onSaved={vi.fn(async () => {})} onRefresh={vi.fn(async () => {})} />);
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "A reason" } });
    expect(screen.getByRole("button", { name: "Mark reviewed" })).toBeDisabled();
    expect(screen.getByText("This step is waiting for its assigned reviewer.")).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("accepts only through the acceptance node with an operation identity", async () => {
    const saved = vi.fn(async () => {});
    let body: unknown;
    mockHttp(async request => { body = await request.json(); return json({ ...thread, revision: 8 }); });
    mount(<PendingHumanInput thread={thread} node={{ ...pendingNode, id: "accept-model", kind: "accept", output_type: "accepted" }} step={{ ...reviewStep, kind: "accept", output: "accepted" }} accountId="owner" onSaved={saved} onRefresh={vi.fn(async () => {})} />);
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Accept this checked version" } });
    fireEvent.click(screen.getByRole("button", { name: "Accept result" }));
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    expect(body).toEqual({ expected_revision: 7, input: { actor_id: "owner", step_id: "accept-model", reason: "Accept this checked version", payload: { operation_id: expect.any(String) } } });
  });

  it("loads subsequent event history using the server sequence cursor", async () => {
    const cursors: string[] = [];
    mockHttp(request => {
      const url = new URL(request.url);
      if (url.pathname === "/api/runs/thread") return json({ ...thread, status: "draft", prepared: null });
      if (url.pathname === "/api/steps") return json([reviewStep]);
      if (url.pathname.endsWith("/events")) {
        cursors.push(url.searchParams.get("after_sequence") ?? "");
        return json(url.searchParams.get("after_sequence") === "0" ? { ...events, next_sequence: 1 } : { ...events, items: [{ _id: "note", item_id: "note", sequence: 7, thread_id: "thread", type: "user_message", body: { text: "Later recorded note" } }], next_sequence: 7 });
      }
      throw new Error(`Unexpected request ${request.url}`);
    });
    mount(<ThreadChat threadId="thread" onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    fireEvent.click(await screen.findByText("Load more recorded events"));
    expect(await screen.findByText("Later recorded note")).toBeInTheDocument();
    expect(cursors).toEqual(["0", "1"]);
    expect(screen.queryByText("Load more recorded events")).not.toBeInTheDocument();
  });

  it("submits plain authored edit payload for server encoding, without generated provenance", async () => {
    const saved = vi.fn(async () => {});
    let body: unknown;
    mockHttp(async request => {
      if (new URL(request.url).pathname === "/api/results/model-review") return json(projection(target.reference));
      body = await request.json(); return json({ ...thread, revision: 8 });
    });
    mount(<PendingHumanInput thread={thread} node={{ ...pendingNode, id: "edit-model", kind: "edit", output_type: "edit" }} step={{ ...reviewStep, kind: "edit", output: "edit" }} accountId="owner" target={target} onSaved={saved} onRefresh={vi.fn(async () => {})} />);
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Corrected the model" } });
    fireEvent.change(screen.getByLabelText("Authored result"), { target: { value: JSON.stringify({ ...target.payload, summary: "Corrected draft" }) } });
    fireEvent.click(screen.getByText("Submit edit for checking"));
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    expect(body).toEqual({ expected_revision: 7, input: { actor_id: "owner", step_id: "edit-model", reason: "Corrected the model", payload: { ...target.payload, summary: "Corrected draft" } } });
  });

  it("delegates preparation to the canonical pipeline surface without reconstructing a run", () => {
    const pipeline = vi.fn();
    const fetch = mockHttp(() => { throw new Error("Thread controls do not prepare runs"); });
    mount(<ThreadRunControls thread={{ ...thread, status: "draft" }} onSaved={vi.fn(async () => {})} onOpenPipeline={pipeline} />);
    fireEvent.click(screen.getByText("Prepare next attempt in pipeline"));
    expect(pipeline).toHaveBeenCalledWith("thread");
    expect(fetch).not.toHaveBeenCalled();
    expect(screen.queryByText("Preview run")).not.toBeInTheDocument();
  });

  it("reads an exact historical result rather than the producer's latest thread", async () => {
    const requests: { path: string; body: unknown }[] = [];
    const reference = { ...target.reference, origin: { ...target.reference.origin!, attempt_id: "earlier-run", item_id: "earlier-checkpoint" } };
    const earlier = { ...target, reference, payload: { ...target.payload, summary: "Earlier immutable draft" } };
    const history = { ...recording, prepared: { ...recording.prepared, run_id: "earlier-run" }, checkpoints: [{ ...recording.checkpoints[0], run_id: "earlier-run", result: earlier }] };
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      requests.push({ path, body: await request.json() });
      if (path === "/api/results/read") return json(earlier);
      if (path === "/api/results/history") return json(history);
      throw new Error(`Latest thread must not be read: ${request.url}`);
    });
    const pipeline = vi.fn();
    mount(<ThreadChat threadId="thread" resultReference={reference} onOpenReference={vi.fn()} onOpenPipeline={pipeline} />);
    expect(await screen.findByText("Earlier immutable draft")).toBeInTheDocument();
    expect(requests).toEqual([{ path: "/api/results/read", body: { reference } }]);
    expect(screen.queryByLabelText("Notes and continuation")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Mark reviewed" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByText("Open recorded pipeline"));
    expect(pipeline).toHaveBeenCalledWith("thread", "earlier-run");
    fireEvent.click(screen.getByText("Recorded producer history"));
    await waitFor(() => expect(screen.getAllByText("Earlier immutable draft")).toHaveLength(2));
    expect(requests).toEqual([{ path: "/api/results/read", body: { reference } }, { path: "/api/results/history", body: reference }]);
  });

  it("renders immutable originless results through the shared read authority", async () => {
    const reference = { kind: "release", producer_id: "release-owner", sha256: "release-hash" };
    const fetch = mockHttp(async request => { expect(new URL(request.url).pathname).toBe("/api/results/read"); expect(await request.json()).toEqual({ reference }); return json({ ...target, reference, payload: { summary: "Pinned release" } }); });
    mount(<ThreadChat threadId="thread" resultReference={reference} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    expect(await screen.findByText("Pinned release")).toBeInTheDocument();
    expect(screen.queryByText("Recorded producer history")).not.toBeInTheDocument();
    expect(fetch).toHaveBeenCalledOnce();
  });

  it("rejects a returned latest result when its exact hash differs", async () => {
    mockHttp(() => json({ ...target, reference: { ...target.reference, sha256: "latest-hash" } }));
    mount(<ThreadChat threadId="thread" resultReference={target.reference} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("differs from the selected exact reference");
    expect(screen.queryByText("A model draft")).not.toBeInTheDocument();
  });

  it("keeps a granted result readable without opening unauthorized producer history", async () => {
    mockHttp(request => new URL(request.url).pathname === "/api/results/read" ? json(target) : json({ detail: "Producer history is not authorized" }, 403));
    mount(<ThreadChat threadId="thread" resultReference={target.reference} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    expect(await screen.findByText("A model draft")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Recorded producer history"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Producer history is not authorized");
    expect(screen.getByText("A model draft")).toBeInTheDocument();
    expect(screen.queryByText(/recorded-model \(software\)/)).not.toBeInTheDocument();
  });

  it("does not show a mismatched producer history as the selected result", async () => {
    const wrongHistory = { ...recording, checkpoints: [{ ...recording.checkpoints[0], result: { ...target, reference: { ...target.reference, origin: { ...target.reference.origin!, item_id: "another-checkpoint" } } } }] };
    mockHttp(request => new URL(request.url).pathname === "/api/results/read" ? json(target) : json(wrongHistory));
    mount(<ThreadChat threadId="thread" resultReference={target.reference} onOpenReference={vi.fn()} onOpenPipeline={vi.fn()} />);
    expect(await screen.findByText("A model draft")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Recorded producer history"));
    expect(await screen.findByRole("alert")).toHaveTextContent("exact checkpoint and hash were not found");
    expect(screen.getAllByText("A model draft")).toHaveLength(1);
  });

  it("saves a note with operation identity and never starts a model run", async () => {
    const saved = vi.fn(async () => {});
    const requests: { path: string; body: unknown }[] = [];
    mockHttp(async request => { requests.push({ path: new URL(request.url).pathname, body: await request.json() }); return json(publicThread); });
    mount(<ThreadContinuation thread={thread} accountId="owner" onSaved={saved} onOpenReference={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Note for this thread"), { target: { value: "Carry this correction" } });
    fireEvent.click(screen.getByText("Save note"));
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    expect(requests).toEqual([{ path: "/api/threads/thread/messages", body: { expected_revision: 7, message_id: expect.any(String), text: "Carry this correction" } }]);
  });

  it("retries an unchanged note with the same operation identity", async () => {
    const saved = vi.fn(async () => {});
    const bodies: unknown[] = [];
    mockHttp(async request => { bodies.push(await request.json()); return bodies.length === 1 ? json({ detail: "Transient save failure" }, 503) : json(publicThread); });
    mount(<ThreadContinuation thread={thread} accountId="owner" onSaved={saved} onOpenReference={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Note for this thread"), { target: { value: "Retain this note" } });
    fireEvent.click(screen.getByText("Save note"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Transient save failure");
    fireEvent.click(screen.getByText("Save note"));
    await waitFor(() => expect(bodies).toHaveLength(2));
    expect(bodies[1]).toEqual(bodies[0]);
  });

  it("creates an explicit recipe intent without task aliases", async () => {
    let body: unknown;
    mockHttp(async request => { if (request.method === "GET") return json([reviewStep]); expect(new URL(request.url).pathname).toBe("/api/threads"); body = await request.json(); return json(publicThread); });
    const created = vi.fn();
    mount(<ThreadIntentForm recipeId="model-review" recipes={starters.items} branch="work" documentIds={["doc"]} onCreated={created} />);
    fireEvent.change(screen.getByLabelText("Intent"), { target: { value: "Review this source" } });
    fireEvent.click(screen.getByText("Create thread"));
    await waitFor(() => expect(created).toHaveBeenCalledWith("thread"));
    expect(body).toEqual({ thread_id: expect.any(String), recipe_id: "model-review", recipe_source: starters.items[0].source, branch: "work", document_ids: ["doc"], intent: "Review this source" });
  });

  it("selects a real starter when no recipe was supplied", async () => {
    const created = vi.fn();
    let body: unknown;
    mockHttp(async request => {
      if (request.method === "GET") return new URL(request.url).pathname === "/api/steps" ? json([reviewStep]) : json(starters);
      body = await request.json(); return json(publicThread);
    });
    mount(<ThreadIntentForm branch="main" documentIds={[]} onCreated={created} />);
    await screen.findByRole("option", { name: "Model review" });
    fireEvent.change(screen.getByLabelText("Pipeline"), { target: { value: screen.getByRole("option", { name: "Model review" }).getAttribute("value") } });
    fireEvent.change(screen.getByLabelText("Intent"), { target: { value: "Investigate a model" } });
    fireEvent.click(screen.getByText("Create thread"));
    await waitFor(() => expect(created).toHaveBeenCalledWith("thread"));
    expect(body).toMatchObject({ recipe_id: "model-review", recipe_source: starters.items[0].source, intent: "Investigate a model", document_ids: [] });
  });

  it("continues in a new thread using the observed revision without posting approvals", async () => {
    const saved = vi.fn(async () => {});
    const open = vi.fn();
    const requests: { path: string; body: unknown }[] = [];
    mockHttp(async request => {
      const path = new URL(request.url).pathname;
      if (request.method === "GET") return json(continuation);
      requests.push({ path, body: await request.json() }); return json({ ...publicThread, _id: "new-thread" });
    });
    mount(<ThreadContinuation thread={{ ...thread, status: "complete" }} accountId="owner" onSaved={saved} onOpenReference={vi.fn()} onOpenThread={open} />);
    fireEvent.click(screen.getByText("Continue with recorded state"));
    expect(await screen.findByText("Carry the correction")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Continue in a new thread"));
    await waitFor(() => expect(saved).toHaveBeenCalledOnce());
    expect(requests).toEqual([{ path: "/api/threads/thread/continue-in-new-thread", body: { expected_revision: 7, new_thread_id: expect.any(String) } }]);
    fireEvent.click(screen.getByText("Open continuation thread"));
    expect(open).toHaveBeenCalledWith("new-thread");
  });

  it("renders nested annotation groups and keeps reviewed distinct from acceptance", () => {
    const { rerender } = render(<ResultView result={{ ...target, reference: { ...target.reference, kind: "annotations" }, payload: { header: [{ type: "Person", value: "Ada" }], subentries: [[{ type: "Place", value: "Berlin" }]] } }} onOpenReference={vi.fn()} />);
    expect(screen.getByText("Ada")).toBeInTheDocument();
    expect(screen.getByText("Berlin")).toBeInTheDocument();
    rerender(<ResultView result={{ ...target, reference: { ...target.reference, kind: "decision" }, payload: { decision: "accept", reason: "Reviewed only", target: target.reference } }} onOpenReference={vi.fn()} />);
    expect(screen.getByText("Reviewed")).toBeInTheDocument();
    expect(screen.queryByText("Accepted result")).not.toBeInTheDocument();
  });
});
