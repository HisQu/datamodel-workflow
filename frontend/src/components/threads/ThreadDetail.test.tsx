import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import ThreadDetail from "./ThreadDetail";
import { Thread, ThreadItem } from "../../threads/types";

jest.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key }),
}));

beforeEach(() => {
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
  onRefresh: jest.fn(),
  onOpenDocument: jest.fn(),
  onEdit: jest.fn(async () => true),
  onAccept: jest.fn(async () => {}),
  onRetry: jest.fn(async () => {}),
  onStatus: jest.fn(async () => {}),
  onGenerateSaved: jest.fn(),
  onUpdateDocuments: jest.fn(async () => true),
  onAddNote: jest.fn(async () => true),
};

test("switching threads clears the prior thread's unsaved note and displays the new draft", () => {
  const view = render(<ThreadDetail {...actions} thread={thread("A", "draft-A")} items={items("draft-A", "Alice")} />);
  fireEvent.change(screen.getByLabelText("threads.addNote"), { target: { value: "Unsaved A" } });
  expect(screen.getByDisplayValue("Unsaved A")).toBeTruthy();

  view.rerender(<ThreadDetail {...actions} thread={thread("B", "draft-B")} items={items("draft-B", "Bob")} />);
  expect(screen.getByText("Bob (Person)")).toBeTruthy();
  expect(screen.queryByDisplayValue("Unsaved A")).toBeNull();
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
