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
