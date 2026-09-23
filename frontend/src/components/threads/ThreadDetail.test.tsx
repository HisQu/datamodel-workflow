import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import ThreadDetail from "./ThreadDetail";
import { Thread, ThreadItem } from "../../threads/types";
import { clearThreadWorkspaceMemory } from "../../threads/workspaceMemory";

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }),
}));

beforeEach(() => {
  clearThreadWorkspaceMemory();
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});
afterEach(() => jest.restoreAllMocks());

const thread = (id: string, itemId: string): Thread => ({
  _id: id,
  task: "annotation",
  branch: "main",
  documents: [{ project_id: "rg", corpus_id: "rg", document_id: id, revision: "v1", text_sha256: "a".repeat(64) }],
  status: "needs_review",
  revision: 3,
  current_draft: { item_id: itemId, revision: 1 },
  created_at: "2026-09-23T00:00:00Z",
  updated_at: "2026-09-23T00:00:00Z",
});

const items = (itemId: string, value: string): ThreadItem[] => [{
  item_id: itemId,
  sequence: 2,
  type: "draft",
  created_at: "2026-09-23T00:00:00Z",
  body: { content: { draft: { header: [{ type: "Person", value }], subentries: [] }, report: { valid: true, issues: [] } } },
}];

const actions = {
  loading: false,
  busy: false,
  error: null,
  conflict: false,
  ownerId: "owner",
  onRetryLoad: jest.fn(),
  onEdit: jest.fn(async () => true),
  onAccept: jest.fn(async () => {}),
  onRetry: jest.fn(async () => {}),
  onStatus: jest.fn(async () => {}),
  onGenerateSaved: jest.fn(),
  onAddMessage: jest.fn(async () => true),
};

test("switching threads preserves each unsent message without mixing drafts", () => {
  const view = render(<ThreadDetail key="A" {...actions} thread={thread("A", "draft-A")} items={items("draft-A", "Alice")} />);
  fireEvent.change(screen.getByLabelText("threads.addMessage"), { target: { value: "Unsaved A" } });
  expect(screen.getByDisplayValue("Unsaved A")).toBeTruthy();

  view.rerender(<ThreadDetail key="B" {...actions} thread={thread("B", "draft-B")} items={items("draft-B", "Bob")} />);
  expect(screen.getByText("Bob (Person)")).toBeTruthy();
  expect(screen.queryByDisplayValue("Unsaved A")).toBeNull();
  view.rerender(<ThreadDetail key="A" {...actions} thread={thread("A", "draft-A")} items={items("draft-A", "Alice")} />);
  expect(screen.getByDisplayValue("Unsaved A")).toBeTruthy();
});

test("the conversation keeps the original request and later messages in order", () => {
  const messages: ThreadItem[] = [
    { item_id: "later", sequence: 3, type: "user_message", created_at: "2026-09-24T10:00:00Z", body: { text: "Follow-up question" } },
    { item_id: "initial", sequence: 1, type: "user_message", created_at: "2026-09-23T10:00:00Z", body: { text: "Full original request, including its details." } },
    { item_id: "status", sequence: 2, type: "status", created_at: "2026-09-23T10:01:00Z", body: { to: "needs_input" } },
    { item_id: "latest", sequence: 4, type: "user_message", created_at: "2026-09-24T11:00:00Z", body: { text: "Second follow-up" } },
  ];
  render(<ThreadDetail {...actions} thread={{ ...thread("A", "draft-A"), current_draft: null }} items={messages} />);
  const original = screen.getByText("Full original request, including its details.");
  const followUp = screen.getByText("Follow-up question");
  const latest = screen.getByText("Second follow-up");
  expect(original.compareDocumentPosition(followUp) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(followUp.compareDocumentPosition(latest) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getAllByText("threads.you")).toHaveLength(3);
  expect(original.closest("li")?.querySelector("time")?.getAttribute("datetime")).toBe("2026-09-23T10:00:00Z");
  expect(screen.getByText("threads.item.status").closest("details")?.open).toBe(false);
});

test("an accepted annotation remains visible without draft editing actions", () => {
  const accepted = { ...thread("A", "draft-A"), status: "accepted" as const };
  const draft = items("draft-A", "Bob");
  draft[0].body.content!.draft!.header[0] = { type: "Person", value: "Bob", start: 0, end: 3 };
  const history: ThreadItem[] = [{
    item_id: "attempt-A", sequence: 1, type: "attempt", created_at: "2026-09-23T00:00:00Z",
    body: { prepared: { header: { text: "Bob" }, subentries: [], allowed_labels: ["Person"] } },
  }, ...draft];
  render(<ThreadDetail {...actions} thread={accepted} items={history} />);
  expect(screen.getByText("threads.draftReview")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "threads.saveDraft" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.accept" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.addEntity" })).toBeNull();
  expect(screen.queryByRole("button", { name: "threads.remove" })).toBeNull();
});
