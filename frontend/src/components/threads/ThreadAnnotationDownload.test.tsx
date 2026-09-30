import { annotationOutput, attemptItem, draftItem } from "../../threads/testFixtures";
import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { Thread, ThreadItem } from "../../threads/types";
import { downloadFile } from "../../utils/download";
import ThreadAnnotationDownload, { threadAnnotationDownloadPayload } from "./ThreadAnnotationDownload";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
jest.mock("../../utils/download", () => ({
  ...jest.requireActual("../../utils/download"),
  downloadFile: jest.fn(),
}));
beforeEach(() => (downloadFile as jest.Mock).mockClear());

const source = {
  project_id: "rg", corpus_id: "rg", document_id: "RG-1",
  revision: "source-rev-1", text_sha256: "a".repeat(64),
};
const thread: Thread = {
  current_attempt_id: null, lane: "interactive", owner_id: "owner", project_id: "rg", _id: "thread-1", task: "annotation", branch: "main", documents: [{ ...source, revision: "source-rev-2" }],
  status: "needs_review", revision: 8, current_draft: { item_id: "draft-2", revision: 2 },
  created_at: "", updated_at: "",
};
const attempt: ThreadItem = attemptItem({
  item_id: "attempt-1", sequence: 2, type: "attempt", created_at: "",
  body: { prepared: { document: source, header: { start: 0, end: "Alice".length, text: "Alice" }, subentries: [{ start: 0, end: "Bob".length, text: "Bob" }],
    snapshot: { commit_sha: "commit-1", closure_sha256: "closure-1" } } },
});
const draft: ThreadItem = draftItem({
  item_id: "draft-2", sequence: 3, type: "draft", created_at: "",
  body: { attempt_id: "attempt-1", revision: 2, content: annotationOutput({
    draft: { header: [{ type: "Person", value: "Alice", start: 0, end: 5 }],
      subentries: [[{ type: "Person", value: "Bob", start: 0, end: 3 }]] },
    report: { valid: true, issues: [] },
  }) },
});

test("thread download uses the saved draft and its exact producing attempt", () => {
  render(<ThreadAnnotationDownload thread={thread} draftItem={draft} attemptItem={attempt} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadSavedDraft" }));
  fireEvent.click(screen.getByRole("button", { name: "JSON (.json)" }));
  const file = (downloadFile as jest.Mock).mock.calls[0][0];
  const exported = JSON.parse(file.content);
  expect(exported).toEqual({
    task: "annotation", thread_id: "thread-1", branch: "main",
    draft_item_id: "draft-2", draft_revision: 2, attempt_id: "attempt-1",
    source_document: source, snapshot: { commit_sha: "commit-1", closure_sha256: "closure-1" },
    header_text: "Alice", subentry_texts: ["Bob"],
    annotation: { header: [{ type: "Person", value: "Alice", start: 0, end: 5 }],
      subentries: [[{ type: "Person", value: "Bob", start: 0, end: 3 }]] },
    report: { valid: true, issues: [] },
  });
  expect(exported.source_document.revision).not.toBe(thread.documents[0].revision);
  expect(file.filename).toMatch(/^annotation_draft_RG-1_thread-1_draft-2_r2_.*\.json$/);
});

test("unrelated attempts and stale draft revisions cannot be downloaded", () => {
  expect(threadAnnotationDownloadPayload(thread, draft, { ...attempt, item_id: "attempt-2" })).toBeNull();
  expect(threadAnnotationDownloadPayload(thread, { ...draft, body: { ...draft.body, revision: 1 } }, attempt)).toBeNull();
  render(<ThreadAnnotationDownload thread={thread} draftItem={draft}
    attemptItem={{ ...attempt, item_id: "attempt-2" }} />);
  expect(screen.queryByRole("button")).toBeNull();
});

test("saved-draft Markdown names its frozen source, and unsaved edits can disable export", () => {
  const { rerender } = render(<ThreadAnnotationDownload thread={thread} draftItem={draft}
    attemptItem={attempt} disabled />);
  expect((screen.getByRole("button", { name: "threads.downloadSavedDraft" }) as HTMLButtonElement).disabled).toBe(true);
  rerender(<ThreadAnnotationDownload thread={thread} draftItem={draft} attemptItem={attempt} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.downloadSavedDraft" }));
  fireEvent.click(screen.getByRole("button", { name: "Markdown (.md)" }));
  const file = (downloadFile as jest.Mock).mock.calls[0][0];
  expect(file.content).toContain("threads.exportSourceRevision: source-rev-1");
  expect(file.content).toContain("threads.exportDraftIdentity: thread-1/draft-2#2");
  expect(file.content).not.toContain("guidelineVersion");
});
