import React from "react";
import { act, fireEvent, render, screen } from "@testing-library/react";
import ThreadConversation from "./ThreadConversation";
import { Thread, ThreadItem } from "../../threads/types";
import { clearThreadWorkspaceMemory, getThreadWorkspace, updateThreadWorkspace } from "../../threads/workspaceMemory";

jest.mock("react-i18next", () => ({ useTranslation: () => ({
  t: (key: string) => key, i18n: { language: "en" },
}) }));

const thread = { _id: "thread-a", branch: "main", task: "datamodel", status: "needs_input" } as Thread;
const items: ThreadItem[] = [{ item_id: "first", sequence: 1, type: "user_message",
  created_at: "2026-09-24T10:00:00Z", body: { text: "Original request" } }];

beforeEach(() => {
  clearThreadWorkspaceMemory();
  Object.defineProperty(HTMLElement.prototype, "scrollHeight", { configurable: true, get: () => 500 });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get: () => 200 });
});

test("async history replay restores the saved position when the user was reading older messages", () => {
  updateThreadWorkspace("owner", "main", "thread-a", { scrollTop: 120, nearBottom: false });
  const props = { thread, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} items={[]} />);
  const timeline = screen.getByRole("region", { name: "threads.conversation" }).querySelector(".threads-timeline") as HTMLDivElement;
  expect(timeline.scrollTop).toBe(0);
  view.rerender(<ThreadConversation {...props} items={items} />);
  expect(timeline.scrollTop).toBe(120);
});

test("a conversation at the bottom follows a newly replayed message", () => {
  const props = { thread, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} items={items} />);
  const timeline = screen.getByRole("region", { name: "threads.conversation" }).querySelector(".threads-timeline") as HTMLDivElement;
  expect(timeline.scrollTop).toBe(500);
  view.rerender(<ThreadConversation {...props} items={[...items, {
    item_id: "later", sequence: 2, type: "user_message", created_at: "2026-09-24T11:00:00Z", body: { text: "Later message" },
  }]} />);
  expect(timeline.scrollTop).toBe(500);
});

test("new activity does not pull a reader away from older messages", () => {
  const props = { thread, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} items={items} />);
  const timeline = screen.getByRole("region", { name: "threads.conversation" }).querySelector(".threads-timeline") as HTMLDivElement;
  timeline.scrollTop = 90;
  fireEvent.scroll(timeline);
  view.rerender(<ThreadConversation {...props} items={[...items, {
    item_id: "later", sequence: 2, type: "user_message", created_at: "2026-09-24T11:00:00Z", body: { text: "Later message" },
  }]} />);
  expect(timeline.scrollTop).toBe(90);
});

test("a save resolving after logout cannot repopulate cleared message memory", async () => {
  let finish!: (saved: boolean) => void;
  const saving = new Promise<boolean>(resolve => { finish = resolve; });
  const view = render(<ThreadConversation thread={thread} items={items} ownerId="owner" busy={false}
    onAddMessage={() => saving} />);
  fireEvent.change(screen.getByLabelText("threads.addMessage"), { target: { value: "Unsent private text" } });
  fireEvent.click(screen.getByRole("button", { name: "threads.saveMessage" }));
  view.unmount();
  clearThreadWorkspaceMemory();
  await act(async () => finish(true));
  expect(getThreadWorkspace("owner", "main", "thread-a").draft).toBe("");
});

test("assistant summaries are replayed from persisted draft items after remount", () => {
  const persisted: ThreadItem[] = [...items, { item_id: "draft-1", sequence: 2, type: "draft",
    created_at: "2026-09-24T11:00:00Z", body: { content: { kind: "datamodel", schema_version: 1,
      assistant_messages: [{ stage_id: "plan", text: "The source makes two claims.", text_origin: "proposal_summary" }],
      report: { valid: true, issues: [] } } } }];
  const props = { thread, items: persisted, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const first = render(<ThreadConversation {...props} />);
  expect(screen.getByText("The source makes two claims.")).toBeTruthy();
  first.unmount();
  render(<ThreadConversation {...props} />);
  expect(screen.getByText("The source makes two claims.")).toBeTruthy();
});

test("an older attempt exposes its frozen CQ decision and exact questions", () => {
  const attempt: ThreadItem = { item_id: "attempt-1", sequence: 2, type: "attempt",
    created_at: "2026-09-28T10:00:00Z", body: { prepared: { inputs: { selected_cqs: {
      thread_id: "thread-a", decision_item_id: "decision-1", result_sha256: "a".repeat(64),
      proposal: { questions: [{ id: "q1", question: "Who petitioned?", rationale: "Source wording",
        scope: "document" }], unresolved: ["Identity remains open"] },
    } } } } };
  render(<ThreadConversation thread={thread} items={[...items, attempt]} ownerId="owner" busy={false}
    onAddMessage={jest.fn(async () => true)} />);
  fireEvent.click(screen.getByText("threads.item.attempt"));
  expect(screen.getByText(/decision-1/)).toBeTruthy();
  expect(screen.getByText(/Who petitioned/)).toBeTruthy();
  expect(screen.getByText(/Identity remains open/)).toBeTruthy();
});
