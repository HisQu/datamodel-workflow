import { threadFixture } from "../../threads/testFixtures";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { ApiClient } from "../../api/client";

import ExtractionPilotPanel from "./ExtractionPilotPanel";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const document = { project_id: "test", corpus_id: "records", document_id: "record-1",
  revision: "1", text_sha256: "a".repeat(64) };
const thread = threadFixture({ _id: "t1", task: "extraction", branch: "main", status: "needs_input",
  revision: 4, documents: [document], current_draft: null });
const candidate = { ready: true, candidate_sha256: "b".repeat(64) };
const pilot = { pilot_id: "pilot1", thread_id: "t1", candidate_sha256: candidate.candidate_sha256,
  created_at: "2026-09-25T00:00:00Z", authority: "draft", release_authorized: false,
  total: 1, counts: { missing: 1 }, unassessed_cq_count: 0,
  members: [{ source: document, status: "missing" }] };

test("registration retries one ID and shows persisted draft facts", async () => {
  Object.defineProperty(global, "crypto", { configurable: true, value: { randomUUID: () => "pilot-1" } });
  const get = jest.fn(async (path: string) => {
    if (path.endsWith("/extraction-candidate")) return candidate;
    if (path.endsWith("/pilots")) return { items: [], next_after: null };
    return pilot;
  });
  const post = jest.fn().mockRejectedValueOnce(new Error("response lost")).mockResolvedValue(pilot);
  const api = { get, post, put: jest.fn() } as unknown as ApiClient;
  render(<ExtractionPilotPanel api={api} thread={thread} busy={false} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.pilotRegister" }));
  await screen.findByRole("alert");
  fireEvent.click(screen.getByRole("button", { name: "threads.pilotRetryRegistration" }));
  await waitFor(() => expect(post).toHaveBeenCalledTimes(2));
  expect(post.mock.calls[0][1]).toEqual(post.mock.calls[1][1]);
  await screen.findByText(/record-1/);
  expect(screen.getByText("threads.pilotNotice")).toBeTruthy();
});

test("pilot registration uses the extraction thread's frozen modelling draft", async () => {
  const model_draft = { model_thread_id: "model-1", draft_item_id: "draft-1", draft_revision: 2 };
  const get = jest.fn(async (path: string) => {
    if (path.includes("/extraction-candidate")) return candidate;
    if (path.endsWith("/pilots")) return { items: [], next_after: null };
    return pilot;
  });
  const post = jest.fn().mockResolvedValue(pilot);
  render(<ExtractionPilotPanel api={{ get, post, put: jest.fn() } as unknown as ApiClient}
    thread={{ ...thread, model_draft }} busy={false} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.pilotRegister" }));
  await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
  expect(get.mock.calls.some(call => call[0].includes("model_thread_id=model-1"))).toBe(true);
  expect(post.mock.calls[0][1].model_draft).toEqual(model_draft);
});

test("a late pilot list from the prior owner/thread cannot replace the selected context", async () => {
  let finishOld: ((value: unknown) => void) | undefined;
  const oldList = new Promise<unknown>(resolve => { finishOld = resolve; });
  const next = { ...pilot, pilot_id: "pilot2", thread_id: "t2", members: [{
    source: { ...document, document_id: "record-2" }, status: "reviewed",
  }] };
  const get = jest.fn(async (path: string) => {
    if (path === "/api/threads/t1/pilots") return oldList;
    if (path === "/api/threads/t2/pilots") return { items: [{ pilot_id: "pilot2", thread_id: "t2",
      candidate_sha256: next.candidate_sha256, created_at: next.created_at }], next_after: null };
    return next;
  });
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  const view = render(<ExtractionPilotPanel key="owner1:t1" api={api} thread={thread} busy={false} />);
  view.rerender(<ExtractionPilotPanel key="owner2:t2" api={api} thread={{ ...thread, _id: "t2" }} busy={false} />);
  await screen.findByText(/record-2/);
  finishOld?.({ items: [{ pilot_id: "pilot1" }], next_after: null });
  await waitFor(() => expect(screen.queryByText(/record-1/)).toBeNull());
});

test("changing the selected pilot hides prior facts until the matching result arrives", async () => {
  let finishSecond: ((value: unknown) => void) | undefined;
  const secondResult = new Promise<unknown>(resolve => { finishSecond = resolve; });
  const newer = { ...pilot, pilot_id: "pilot2", members: [{
    source: { ...document, document_id: "record-2" }, status: "reviewed",
  }] };
  const get = jest.fn(async (path: string) => {
    if (path.endsWith("/pilots")) return { items: [
      { pilot_id: "pilot1", candidate_sha256: pilot.candidate_sha256, created_at: pilot.created_at },
      { pilot_id: "pilot2", candidate_sha256: pilot.candidate_sha256, created_at: pilot.created_at },
    ], next_after: null };
    return path.endsWith("/pilot1") ? pilot : secondResult;
  });
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  render(<ExtractionPilotPanel api={api} thread={thread} busy={false} />);
  await screen.findByText(/record-1/);
  fireEvent.change(screen.getByLabelText("threads.pilotPrevious"), { target: { value: "pilot2" } });
  expect(screen.queryByText(/record-1/)).toBeNull();
  finishSecond?.(newer);
  await screen.findByText(/record-2/);
});

test("older pilots load by the server cursor without duplicating existing choices", async () => {
  const older = { ...pilot, pilot_id: "pilot0", members: [{
    source: { ...document, document_id: "record-0" }, status: "reviewed",
  }] };
  const get = jest.fn(async (path: string) => {
    if (path === "/api/threads/t1/pilots") return { items: [{
      pilot_id: "pilot1", candidate_sha256: pilot.candidate_sha256, created_at: pilot.created_at,
    }], next_after: "pilot1" };
    if (path.endsWith("?after=pilot1")) return { items: [{
      pilot_id: "pilot0", candidate_sha256: pilot.candidate_sha256, created_at: older.created_at,
    }], next_after: null };
    return path.endsWith("/pilot0") ? older : pilot;
  });
  const api = { get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient;
  render(<ExtractionPilotPanel api={api} thread={thread} busy={false} />);
  await screen.findByText(/record-1/);
  fireEvent.click(screen.getByRole("button", { name: "threads.pilotLoadMore" }));
  const previous = await screen.findByLabelText("threads.pilotPrevious");
  expect(await within(previous).findAllByRole("option")).toHaveLength(2);
  expect(get).toHaveBeenCalledWith("/api/threads/t1/pilots?after=pilot1");
  fireEvent.change(screen.getByLabelText("threads.pilotPrevious"), { target: { value: "pilot0" } });
  await screen.findByText(/record-0/);
  expect(screen.queryByRole("button", { name: "threads.pilotLoadMore" })).toBeNull();
});
