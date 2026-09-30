import { annotationOutput, assertionEvidence, assistantSummary, attemptItem, draftItem, modelProposal, modellingOutput, modellingStage, preparedInputs, threadFixture, userMessageItem } from "../../threads/testFixtures";
import React from "react";
import "@testing-library/jest-dom";
import { act, fireEvent, render, screen } from "@testing-library/react";
import ThreadConversation from "./ThreadConversation";
import { DatamodelDraft, ThreadItem } from "../../threads/types";
import { ApiClient } from "../../api/client";
import { clearThreadWorkspaceMemory, getThreadWorkspace, updateThreadWorkspace } from "../../threads/workspaceMemory";

jest.mock("react-i18next", () => ({ useTranslation: () => ({
  t: (key: string) => key, i18n: { language: "en" },
}) }));

const thread = threadFixture({ _id: "thread-a", branch: "main", task: "datamodel", status: "needs_input" });
const items: Array<ReturnType<typeof userMessageItem>> = [userMessageItem({ item_id: "first", sequence: 1, type: "user_message",
  created_at: "2026-09-24T10:00:00Z", body: { text: "Original request" } })];

beforeEach(() => {
  clearThreadWorkspaceMemory();
  Object.defineProperty(HTMLElement.prototype, "scrollHeight", { configurable: true, get: () => 500 });
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get: () => 200 });
});

test.each(["datamodel", "cqs", "tbox", "abox", "shacl", "verification", "assessment"] as const)(
  "saved %s draft exposes exact provenance download", kind => {
    const draft: ThreadItem = draftItem({ item_id: "draft-7", sequence: 2, type: "draft",
      created_at: "2026-09-24T11:00:00Z", body: { revision: 7,
        content: modellingOutput({ kind, schema_version: 1, report: { valid: false, issues: [] } }) } });
    const current = { ...thread, current_draft: { item_id: draft.item_id, revision: 7 } };
    render(<ThreadConversation api={{} as ApiClient} thread={current} items={[...items, draft]}
      ownerId="owner" busy={false} onAddMessage={jest.fn(async () => true)} />);
    expect(screen.getByRole("button", { name: "threads.downloadProvenance" })).toBeTruthy();
  });

test("a conversation without saved drafts and annotation drafts do not offer model provenance", () => {
  const draft: ThreadItem = draftItem({ item_id: "draft-7", sequence: 2, type: "draft",
    created_at: "2026-09-24T11:00:00Z", body: { content: annotationOutput() } });
  const props = { api: {} as ApiClient, thread, items: [...items], ownerId: "owner",
    busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} />);
  expect(screen.queryByRole("button", { name: "threads.downloadProvenance" })).toBeNull();
  view.rerender(<ThreadConversation {...props} thread={{ ...thread, task: "annotation" }}
    items={[...items, { ...draft, body: { ...draft.body, revision: 7 } }]} />);
  expect(screen.queryByRole("button", { name: "threads.downloadProvenance" })).toBeNull();
});

test("async history replay restores the saved position when the user was reading older messages", () => {
  updateThreadWorkspace("owner", "main", "thread-a", { scrollTop: 120, nearBottom: false });
  const props = { thread, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} items={[]} />);
  // scrollTop is the browser's native scroll position; the timeline has no semantic scroll role.
  // Locate the native scroll container because scrollTop has no semantic query.
  // eslint-disable-next-line testing-library/no-node-access -- Resolve the browser-native scroller whose position is under test.
  const timeline = screen.getByRole("region", { name: "threads.conversation" }).querySelector(".threads-timeline") as HTMLDivElement;
  expect(timeline.scrollTop).toBe(0);
  view.rerender(<ThreadConversation {...props} items={items} />);
  // Assert the browser-native scroll position restored by history replay.
  expect(timeline.scrollTop).toBe(120);
});

test("a conversation at the bottom follows a newly replayed message", () => {
  const props = { thread, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} items={items} />);
  // scrollTop is the browser's native scroll position; the timeline has no semantic scroll role.
  // Locate the native scroll container because scrollTop has no semantic query.
  // eslint-disable-next-line testing-library/no-node-access -- Resolve the browser-native scroller whose position is under test.
  const timeline = screen.getByRole("region", { name: "threads.conversation" }).querySelector(".threads-timeline") as HTMLDivElement;
  // Assert the browser-native scroll position at the bottom.
  expect(timeline.scrollTop).toBe(500);
  view.rerender(<ThreadConversation {...props} items={[...items, userMessageItem({
    item_id: "later", sequence: 2, type: "user_message", created_at: "2026-09-24T11:00:00Z", body: { text: "Later message" },
  })]} />);
  expect(timeline.scrollTop).toBe(500);
});

test("new activity does not pull a reader away from older messages", () => {
  const props = { thread, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} items={items} />);
  // scrollTop is the browser's native scroll position; the timeline has no semantic scroll role.
  // Locate the native scroll container because scrollTop has no semantic query.
  // eslint-disable-next-line testing-library/no-node-access -- Resolve the browser-native scroller whose position is under test.
  const timeline = screen.getByRole("region", { name: "threads.conversation" }).querySelector(".threads-timeline") as HTMLDivElement;
  // Seed the browser-native scroll position to model a reader above the bottom.
  timeline.scrollTop = 90;
  fireEvent.scroll(timeline);
  view.rerender(<ThreadConversation {...props} items={[...items, userMessageItem({
    item_id: "later", sequence: 2, type: "user_message", created_at: "2026-09-24T11:00:00Z", body: { text: "Later message" },
  })]} />);
  // Assert new activity preserves the browser-native scroll position.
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
  const persisted: ThreadItem[] = [...items, draftItem({ item_id: "draft-1", sequence: 2, type: "draft",
    created_at: "2026-09-24T11:00:00Z", body: { content: modellingOutput({ kind: "datamodel", schema_version: 1,
      assistant_messages: [assistantSummary({ stage_id: "plan", text: "The source makes two claims.", text_origin: "proposal_summary" })],
      report: { valid: true, issues: [] } }) } })];
  const props = { thread, items: persisted, ownerId: "owner", busy: false, onAddMessage: jest.fn(async () => true) };
  const view = render(<ThreadConversation {...props} />);
  expect(screen.getByText("The source makes two claims.")).toBeTruthy();
  view.unmount();
  render(<ThreadConversation {...props} />);
  expect(screen.getByText("The source makes two claims.")).toBeTruthy();
});

test("a human model revision is labelled separately from the original provider trace", () => {
  const earlier: ThreadItem = draftItem({ item_id: "draft-1", sequence: 2, type: "draft",
    created_at: "2026-09-24T11:00:00Z", body: { revision: 1, content: modellingOutput({
      kind: "datamodel", schema_version: 1, selected_model_stage_id: "model",
      assistant_messages: [assistantSummary({ stage_id: "model", text: "Provider summary", text_origin: "proposal_summary" })],
      stages: [modellingStage({ stage_id: "model", proposal_kind: "model", proposal: modelProposal({
        summary: "Original proposal", tbox: "old", abox: "old", shapes: "old",
      }) })], report: { valid: true, issues: [] },
    }) } });
  const corrected: ThreadItem = draftItem({ item_id: "draft-2", sequence: 3, type: "draft",
    created_at: "2026-09-24T12:00:00Z", body: { revision: 2, human_model_edit: {
      parent_draft_item_id: "draft-1", parent_draft_revision: 1,
      parent_output_sha256: "a".repeat(64), editor_id: "private-owner-id",
      evidence_documents: [{ project_id: "rg", corpus_id: "rg", document_id: "RG-1",
        revision: "r1", text_sha256: "b".repeat(64) }], changed_fields: ["tbox"],
    }, content: { ...(earlier.body.content as DatamodelDraft), stages: [modellingStage({ stage_id: "model", proposal_kind: "model",
      proposal: modelProposal({ summary: "Corrected proposal", tbox: "new", abox: "old", shapes: "old" }),
    })] } } });
  render(<ThreadConversation thread={{ ...thread, current_draft: { item_id: "draft-2", revision: 2 } }}
    items={[...items, earlier, corrected]} ownerId="owner" busy={false}
    onAddMessage={jest.fn(async () => true)} />);
  expect(screen.getAllByText("Provider summary")).toHaveLength(1);
  fireEvent.click(screen.getByText(/threads.humanModelCorrection/));
  expect(screen.getByText(/threads.humanModelChangedFields/).textContent)
    .toContain("threads.modelRdfField.tbox");
  expect(screen.getByText("Corrected proposal")).toBeTruthy();
  fireEvent.click(screen.getByText("threads.workflowExactProvenance"));
  expect(screen.getByText((_text, element) => element?.tagName === "P" &&
    Boolean(element.textContent?.startsWith("threads.humanModelParent:"))).textContent).toContain("draft-1");
  expect(screen.getByText(/threads.humanModelParentHash/).textContent).toContain("a".repeat(64));
  expect(screen.getByRole("region", { name: "threads.conversation" }).textContent)
    .not.toContain("private-owner-id");
});

test("an attempt replays the exact selected annotation source without a new source lookup", () => {
  const document = { project_id: "p", corpus_id: "c", document_id: "RG-1", revision: "r2",
    text_sha256: "d".repeat(64) };
  const attempt: ThreadItem = attemptItem({ item_id: "attempt-annotation", sequence: 2, type: "attempt",
    created_at: "2026-09-24T11:00:00Z", body: { prepared: { inputs: preparedInputs({ selected_annotations: [{
      source_id: "source-rg-1", document, snapshot_sha256: "s".repeat(64),
      accepted_revision: 4, content_sha256: "a".repeat(64),
    }] }) } } });
  render(<ThreadConversation thread={thread} items={[...items, attempt]} ownerId="owner" busy={false}
    onAddMessage={jest.fn(async () => true)} />);
  expect(screen.getByText("threads.selectedAnnotations")).toBeTruthy();
  expect(screen.getByText(/RG-1 · r2/)).toBeTruthy();
  expect(screen.getByText("a".repeat(64))).toBeTruthy();
});

test("saved draft history replays search receipts without loading current records", () => {
  const exactText = "Frozen court record";
  const receipt = { project_id: "p", corpus_id: "c", query: "court", normalized_query: "court",
    query_mode: "terms_any", ranking: "text_score_desc", limit: 2, visibility_version: 3,
    candidate_count: 1, candidate_cap: 20, incomplete: false, omission_reasons: [],
    hits: [{ score: 1, source: { source_id: "search-1", document: { project_id: "p", corpus_id: "c",
      document_id: "RG-17", revision: "revision-12345678", text_sha256: "a".repeat(64) },
      text: exactText, segments: [] } }] };
  const history: ThreadItem[] = [draftItem({ item_id: "draft-search", sequence: 1, type: "draft",
    created_at: "2026-09-24T11:00:00Z", body: { content: modellingOutput({ kind: "datamodel", schema_version: 1,
      selected_model_stage_id: "model", stages: [modellingStage({ stage_id: "model", proposal_kind: "model",
        proposal: modelProposal({ evidence: [assertionEvidence({ source_id: "search-1", segment_id: "segment-1",
          quote: "Court record", basis: "explicit" })] }), transcript: [
        { role: "assistant", tool_calls: [{ id: "lookup-1", name: "corpus_search" }] },
        { role: "tool", tool_call_id: "lookup-1", content: JSON.stringify(receipt) },
      ] })] }) } })];
  const props = { thread, items: history, ownerId: "owner", busy: false,
    onAddMessage: jest.fn(async () => true), onOpenDocument: jest.fn() };
  const view = render(<ThreadConversation {...props} />);
  expect(screen.getByRole("button", { name: "threads.searchReceiptOpenCurrent" })).toBeTruthy();
  expect(screen.queryByText(exactText)).toBeNull();
  view.unmount();
  render(<ThreadConversation {...props} />);
  expect(screen.getByRole("button", { name: "threads.searchReceiptOpenCurrent" })).toBeTruthy();
  fireEvent.click(screen.getByText(/threads.draftActivity/));
  fireEvent.click(screen.getByRole("button", { name: "RG-17" }));
  expect(props.onOpenDocument).toHaveBeenCalledWith("RG-17");
  fireEvent.click(screen.getByRole("button", { name: "threads.searchReceiptOpenCurrent" }));
  expect(props.onOpenDocument).toHaveBeenCalledWith("RG-17");
});

test("an older attempt exposes its frozen CQ decision and exact questions", () => {
  const attempt: ThreadItem = attemptItem({ item_id: "attempt-1", sequence: 2, type: "attempt",
    created_at: "2026-09-28T10:00:00Z", body: { prepared: { inputs: preparedInputs({ selected_cqs: {
      thread_id: "thread-a", decision_item_id: "decision-1", result_sha256: "a".repeat(64),
      proposal: { questions: [{ id: "q1", question: "Who petitioned?", rationale: "Source wording",
        scope: "document" }], unresolved: ["Identity remains open"] },
    } }) } } });
  render(<ThreadConversation thread={thread} items={[...items, attempt]} ownerId="owner" busy={false}
    onAddMessage={jest.fn(async () => true)} />);
  fireEvent.click(screen.getByText("threads.item.attempt"));
  expect(screen.getByText(/decision-1/)).toBeTruthy();
  expect(screen.getByText(/Who petitioned/)).toBeTruthy();
  expect(screen.getByText(/Identity remains open/)).toBeTruthy();
});


test("historical messages with unknown timestamps show their content without invented dates", () => {
  render(<ThreadConversation thread={thread} items={[
    { ...items[0], created_at: undefined },
    { ...items[0], item_id: "second", sequence: 2, created_at: null,
      body: { text: "Historical follow-up" } },
  ]} ownerId="owner" busy={false} onAddMessage={jest.fn(async () => true)} />);
  const messages = screen.getAllByRole("listitem");
  expect(messages[0]).toHaveTextContent("threads.youOriginal request");
  expect(messages[1]).toHaveTextContent("threads.youHistorical follow-up");
  expect(screen.queryByText(/1970|Invalid Date/)).not.toBeInTheDocument();
});
