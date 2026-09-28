import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import CQDecisionEditor from "./CQDecisionEditor";
import CQDecisionHistory from "./CQDecisionHistory";
import { CQDecisionRequest, Thread, ThreadItem } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));
let nextId = 0;
beforeEach(() => Object.defineProperty(global, "crypto", { configurable: true,
  value: { randomUUID: () => `test-${++nextId}` } }));

const question = { id: "q1", question: "Who petitioned?", rationale: "Source names the petitioner.", scope: "document" };
const draft: ThreadItem = { item_id: "draft-1", sequence: 2, type: "draft", created_at: "2026-09-28T10:00:00Z",
  body: { revision: 1, content: { kind: "datamodel", schema_version: 1, stages: [
    { stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
      proposal: { questions: [question], unresolved: [] } },
  ] } } };
const thread = { _id: "thread-1", task: "datamodel", status: "needs_review", revision: 4 } as Thread;

test("saves an explicit exact-source keep decision", async () => {
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  render(<CQDecisionEditor thread={thread} items={[draft]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqSource"), { target: { value: "draft:draft-1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "keep" } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Keep the source wording." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0]).toMatchObject({ expected_revision: 4,
    source: { kind: "draft", item_id: "draft-1", revision: 1, stage_id: "cq-1" }, action: "keep",
    source_question_ids: ["q1"], results: [question], reason: "Keep the source wording." });
});

test("keep preserves source bytes and revision-only retry reuses the operation ID", async () => {
  const spaced = { ...question, question: " Who petitioned? ", rationale: " Source names the petitioner. " };
  const source = { ...draft, body: { ...draft.body, content: { kind: "datamodel" as const, schema_version: 1,
    stages: [{ stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
      proposal: { questions: [spaced], unresolved: [] } }] } } };
  const save = jest.fn(async (_request: CQDecisionRequest) => false);
  const view = render(<CQDecisionEditor thread={thread} items={[source]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqSource"), { target: { value: "draft:draft-1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "keep" } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Exact wording." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  view.rerender(<CQDecisionEditor thread={{ ...thread, revision: 5 }} items={[source]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
  expect(save.mock.calls[0][0].results).toEqual([spaced]);
  expect(save.mock.calls[1][0].expected_revision).toBe(5);
  expect(save.mock.calls[1][0].operation_id).toBe(save.mock.calls[0][0].operation_id);
});

test("merge sends only selected inputs and a complete proposed result", async () => {
  const source = { ...draft, body: { ...draft.body, content: { kind: "datamodel" as const, schema_version: 1,
    stages: [{ stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
      proposal: { questions: [question,
        { id: "q2", question: "Who held the land?", rationale: "Land record", scope: "document" },
        { id: "q3", question: "When?", rationale: "Date source", scope: "document" }], unresolved: [] } }] } } };
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  render(<CQDecisionEditor thread={thread} items={[source]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqSource"), { target: { value: "draft:draft-1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.click(screen.getByLabelText(/q2 Who held the land/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "merge" } });
  fireEvent.change(screen.getByLabelText("threads.cqResult"), { target: { value: "Who petitioned for the land?" } });
  fireEvent.change(screen.getByLabelText("threads.cqRationale"), { target: { value: "The records describe one petition." } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Combine related questions." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0]).toMatchObject({ action: "merge", source_question_ids: ["q1", "q2"],
    results: [{ question: "Who petitioned for the land?", rationale: "The records describe one petition.",
      scope: "document" }] });
});

test("authors multiple unassessed questions from the exact saved initial request", async () => {
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  const initial: ThreadItem = { item_id: "thread-1:initial", sequence: 1, type: "user_message",
    created_at: "2026-09-28T09:00:00Z", body: { text: "Trace who sought the abbey land." } };
  const later: ThreadItem = { item_id: "later", sequence: 3, type: "user_message",
    created_at: "2026-09-28T12:00:00Z", body: { text: "Correction with a different source." } };
  render(<CQDecisionEditor thread={thread} items={[later, initial]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqSource"), { target: { value: "intent:thread-1:initial" } });
  expect(screen.getByText(/Trace who sought the abbey land/)).toBeTruthy();
  expect(screen.queryByText(/Correction with a different source/)).toBeNull();
  expect(screen.queryByLabelText("threads.cqAction")).toBeNull();
  fireEvent.change(screen.getByLabelText("threads.cqResult"), { target: { value: "Who requested the land?" } });
  fireEvent.change(screen.getByLabelText("threads.cqRationale"), { target: { value: "The request is central." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqAddResult" }));
  fireEvent.change(screen.getAllByLabelText("threads.cqResult")[1], { target: { value: "Who held it before?" } });
  const rationales = screen.getAllByLabelText("threads.cqRationale");
  fireEvent.change(rationales[1], { target: { value: "The prior holder matters." } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Start with two separate questions." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0]).toMatchObject({ source: { kind: "intent", item_id: "thread-1:initial" },
    action: "author", source_question_ids: [], reason: "Start with two separate questions.",
    results: [{ question: "Who requested the land?", scope: "document" },
      { question: "Who held it before?", scope: "document" }] });
});

test("saved intent history shows its exact source text and result separately", () => {
  const item: ThreadItem = { item_id: "decision-author", sequence: 2, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "decision-author", source: { kind: "intent", item_id: "thread-1:initial" },
        action: "author", source_question_ids: [], results: [question], reason: "Record the initial interpretation." },
      source: { kind: "intent", item_id: "thread-1:initial", intent_text: "Who sought the land?",
        source_sha256: "source-hash", collection: { questions: [], unresolved: [] } },
      result: { questions: [question], unresolved: [] }, result_sha256: "result-hash", links: [], actor_id: "historian",
    } };
  render(<ol><CQDecisionHistory item={item} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getByText(/Who sought the land/)).toBeTruthy();
  expect(screen.getByText(/Who petitioned/)).toBeTruthy();
  expect(screen.queryByText("threads.cqSelectedQuestions")).toBeNull();
});

test("history shows exact selected input, resulting question and attribution", () => {
  const item: ThreadItem = { item_id: "decision-1", sequence: 3, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "decision-1", source: { kind: "draft", item_id: "draft-1", revision: 1,
        stage_id: "cq-1" }, action: "reword", source_question_ids: ["q1"],
        results: [{ ...question, question: "Which person petitioned?" }], reason: "Clarify the role." },
      source: { kind: "draft", item_id: "draft-1", revision: 1, stage_id: "cq-1",
        source_sha256: "abc", collection: { questions: [question], unresolved: [] } },
      result: { questions: [{ ...question, question: "Which person petitioned?" }], unresolved: [] },
      result_sha256: "def", links: [{ source_question_id: "q1", result_question_id: "q1" }], actor_id: "historian",
    } };
  render(<ol><CQDecisionHistory item={item} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getByText(/Who petitioned/)).toBeTruthy();
  expect(screen.getByText(/Which person petitioned/)).toBeTruthy();
  expect(screen.getByText(/historian/)).toBeTruthy();
  expect(screen.getByText(/Clarify the role/)).toBeTruthy();
  expect(screen.getByText(/q1 → q1/)).toBeTruthy();
});
