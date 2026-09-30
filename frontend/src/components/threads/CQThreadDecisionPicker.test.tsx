import { cqDecisionItem, resolvedIntentSource } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiClient } from "../../api/client";
import { Thread, ThreadItem } from "../../threads/types";
import CQThreadDecisionPicker from "./CQThreadDecisionPicker";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key,
  i18n: { language: "en" } }) }));

const sourceThread = (id: string, title: string): Thread => ({ current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: id, task: "datamodel",
  branch: "scholarly", documents: [], status: "needs_review", revision: 1,
  current_draft: null, intent_preview: title, created_at: "2026-09-27T10:00:00Z",
  updated_at: "2026-09-28T10:00:00Z" });
const item = (id: string, question: string, sequence = 4): ReturnType<typeof cqDecisionItem> => (cqDecisionItem({ item_id: id,
  type: "cq_decision", sequence, created_at: "2026-09-28T11:00:00Z", body: {
    request: { operation_id: id, source_selections: [{ source: { kind: "intent", item_id: "initial" },
      source_question_ids: [] }], action: "author", reason: "Research question", results: [
      { id: "q1", question, rationale: "Historian asks", scope: "document" }] },
    sources: [resolvedIntentSource({ kind: "intent", item_id: "initial", source_sha256: "a", collection: { questions: [], unresolved: [] } })],
    result: { questions: [{ id: "q1", question, rationale: "Historian asks", scope: "document" }],
      unresolved: [] }, result_sha256: "b", links: [], actor_id: "owner",
  } }));

test("pages same-branch modelling threads and picks only a saved decision with questions", async () => {
  const other = sourceThread("other", "Abbey petitions");
  const get = jest.fn(async (path: string) => path.startsWith("/api/threads?") ?
    [sourceThread("current", "Current"), other] : [item("decision-1", "Who petitioned?"),
      { ...item("empty", "No question"), body: { ...item("empty", "No question").body,
        result: { questions: [], unresolved: [] } } }]);
  const onChoose = jest.fn();
  const api = { get } as unknown as ApiClient;
  const view = render(<CQThreadDecisionPicker api={api} branch="scholarly"
    currentThreadId="current" onChoose={onChoose} />);
  expect(get).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  expect(await screen.findByRole("button", { name: /Abbey petitions/ })).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Current/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: /Abbey petitions/ }));
  const decision = await screen.findByRole("button", { name: /Who petitioned/ });
  expect(screen.queryByRole("button", { name: /No question/ })).toBeNull();
  fireEvent.click(decision);
  expect(onChoose.mock.calls[0][0]).toMatchObject({ source: {
    kind: "thread_decision", thread_id: "other", item_id: "decision-1",
  }, proposal: { questions: [{ id: "q1", question: "Who petitioned?" }] } });
  expect(get).toHaveBeenNthCalledWith(1, "/api/threads?branch=scholarly&task=datamodel&limit=50");
  expect(get).toHaveBeenNthCalledWith(2,
    "/api/threads/other/items?type=cq_decision&after_sequence=0&limit=50");
  view.rerender(<CQThreadDecisionPicker api={api} branch="scholarly" currentThreadId="current"
    disabled onChoose={onChoose} />);
  expect((screen.getByRole("button", { name: /Who petitioned/ }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: /Who petitioned/ }));
  expect(onChoose).toHaveBeenCalledTimes(1);
});

test("the same decision item ID in different threads remains two source identities", async () => {
  const get = jest.fn(async (path: string) => path.startsWith("/api/threads?") ?
    [sourceThread("thread:a", "First study"), sourceThread("thread", "Second study")] :
    [item("b:shared", path.includes("thread%3Aa") ? "First question" : "Second question")]);
  const onChoose = jest.fn();
  render(<CQThreadDecisionPicker api={{ get } as unknown as ApiClient} branch="scholarly"
    currentThreadId="current" onChoose={onChoose} />);
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  fireEvent.click(await screen.findByRole("button", { name: /First study/ }));
  fireEvent.click(await screen.findByRole("button", { name: /First question/ }));
  fireEvent.click(screen.getByRole("button", { name: /Second study/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Second question/ }));
  expect(onChoose.mock.calls.map(call => call[0].key)).toEqual([
    JSON.stringify(["thread_decision", "thread:a", "b:shared"]),
    JSON.stringify(["thread_decision", "thread", "b:shared"]),
  ]);
});

test("late decision pages cannot replace choices for a newly selected thread", async () => {
  let resolveOld!: (items: ThreadItem[]) => void;
  const old = new Promise<ThreadItem[]>(resolve => { resolveOld = resolve; });
  const get = jest.fn((path: string) => path.startsWith("/api/threads?") ?
    Promise.resolve([sourceThread("old", "Old research"), sourceThread("new", "New research")]) :
    path.includes("/old/") ? old : Promise.resolve([item("new-decision", "New question") ]));
  render(<CQThreadDecisionPicker api={{ get } as unknown as ApiClient} branch="scholarly"
    currentThreadId="current" onChoose={jest.fn()} />);
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  fireEvent.click(await screen.findByRole("button", { name: /Old research/ }));
  fireEvent.click(screen.getByRole("button", { name: /New research/ }));
  expect(await screen.findByRole("button", { name: /New question/ })).toBeTruthy();
  resolveOld([item("old-decision", "Old question")]);
  await waitFor(() => expect(get).toHaveBeenCalledTimes(3));
  expect(screen.queryByRole("button", { name: /Old question/ })).toBeNull();
});

test("thread and decision pagination can reach a later selectable question", async () => {
  const firstThreads = Array.from({ length: 50 }, (_, index) => sourceThread(`thread-${index}`, `Study ${index}`));
  const emptyDecision = (sequence: number): ReturnType<typeof cqDecisionItem> => ({ ...item(`empty-${sequence}`, "Omitted", sequence),
    body: { ...item(`empty-${sequence}`, "Omitted", sequence).body,
      result: { questions: [], unresolved: [] } } });
  const get = jest.fn(async (path: string) => path.startsWith("/api/threads?") ?
    path.includes("after=thread-49") ? [sourceThread("later", "Later study")] : firstThreads :
    path.includes("after_sequence=50") ? [item("later-decision", "Which later question?", 51)] :
      Array.from({ length: 50 }, (_, index) => emptyDecision(index + 1)));
  const onChoose = jest.fn();
  render(<CQThreadDecisionPicker api={{ get } as unknown as ApiClient} branch="scholarly"
    currentThreadId="current" onChoose={onChoose} />);
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  await screen.findByRole("button", { name: /Study 49/ });
  fireEvent.click(screen.getByRole("button", { name: "threads.loadMore" }));
  fireEvent.click(await screen.findByRole("button", { name: /Later study/ }));
  await waitFor(() => expect(get).toHaveBeenCalledWith(
    "/api/threads/later/items?type=cq_decision&after_sequence=0&limit=50"));
  fireEvent.click(screen.getByRole("button", { name: "threads.loadMore" }));
  fireEvent.click(await screen.findByRole("button", { name: /Which later question/ }));
  expect(onChoose.mock.calls[0][0].source).toEqual({
    kind: "thread_decision", thread_id: "later", item_id: "later-decision",
  });
  expect(get).toHaveBeenCalledWith(
    "/api/threads/later/items?type=cq_decision&after_sequence=50&limit=50");
});

test("a failed thread page can be retried without losing the picker", async () => {
  const get = jest.fn().mockRejectedValueOnce(new Error("offline"))
    .mockResolvedValueOnce([sourceThread("other", "Recovered study")]);
  render(<CQThreadDecisionPicker api={{ get } as unknown as ApiClient} branch="scholarly"
    currentThreadId="current" onChoose={jest.fn()} />);
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  expect(await screen.findByText("threads.cqOtherThreadUnavailable")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.retry" }));
  expect(await screen.findByRole("button", { name: /Recovered study/ })).toBeTruthy();
  expect(get).toHaveBeenCalledTimes(2);
});

test("switching API clients hides old private decisions before the new owner's list resolves", async () => {
  let resolveNewThreads!: (threads: Thread[]) => void;
  const newThreads = new Promise<Thread[]>(resolve => { resolveNewThreads = resolve; });
  const firstGet = jest.fn(async (path: string) => path.startsWith("/api/threads?") ?
    [sourceThread("old-private", "Old private study")] : [item("old-decision", "Old private question")]);
  const secondGet = jest.fn((path: string) => path.startsWith("/api/threads?") ? newThreads :
    Promise.resolve([item("new-decision", "New private question")]));
  const firstApi = { get: firstGet } as unknown as ApiClient;
  const secondApi = { get: secondGet } as unknown as ApiClient;
  const onChoose = jest.fn();
  const view = render(<CQThreadDecisionPicker api={firstApi} branch="scholarly"
    currentThreadId="current" onChoose={onChoose} />);
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  fireEvent.click(await screen.findByRole("button", { name: /Old private study/ }));
  expect(await screen.findByRole("button", { name: /Old private question/ })).toBeTruthy();
  view.rerender(<CQThreadDecisionPicker api={secondApi} branch="scholarly"
    currentThreadId="current" onChoose={onChoose} />);
  expect(screen.queryByRole("button", { name: /Old private study/ })).toBeNull();
  expect(screen.queryByRole("button", { name: /Old private question/ })).toBeNull();
  expect(secondGet).toHaveBeenCalledWith("/api/threads?branch=scholarly&task=datamodel&limit=50");
  resolveNewThreads([sourceThread("new-private", "New private study")]);
  fireEvent.click(await screen.findByRole("button", { name: /New private study/ }));
  fireEvent.click(await screen.findByRole("button", { name: /New private question/ }));
  expect(onChoose.mock.calls[0][0].source).toEqual({
    kind: "thread_decision", thread_id: "new-private", item_id: "new-decision",
  });
});
