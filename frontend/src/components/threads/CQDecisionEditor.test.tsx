import { cqDecisionItem, cqQuestion, draftItem, modellingOutput, modellingStage, planProposal, resolvedArtifactSource, resolvedDraftSource, resolvedIntentSource, threadFixture, userMessageItem } from "../../threads/testFixtures";
import React from "react";
import "@testing-library/jest-dom";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import CQDecisionEditor from "./CQDecisionEditor";
import CQDecisionHistory from "./CQDecisionHistory";
import { cqSourceKey } from "../../threads/cqDecisions";
import { ApiClient } from "../../api/client";
import { CQCatalogueMenu, CQCatalogueQuestion, CQDecisionRequest, ThreadItem } from "../../threads/types";

jest.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));
let nextId = 0;
beforeEach(() => Object.defineProperty(global, "crypto", { configurable: true,
  value: { randomUUID: () => `test-${++nextId}` } }));

const question = { id: "q1", question: "Who petitioned?", rationale: "Source names the petitioner.", scope: "document" as const };
const draft: ThreadItem = draftItem({ item_id: "draft-1", sequence: 2, type: "draft", created_at: "2026-09-28T10:00:00Z",
  body: { revision: 1, content: modellingOutput({ kind: "datamodel", schema_version: 1, stages: [
    modellingStage({ stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
      proposal: { questions: [question], unresolved: [] } }),
  ] }) } });
const thread = threadFixture({ _id: "thread-1", task: "datamodel", status: "needs_review", revision: 4 });
const catalogueSource = { kind: "catalogue" as const, closure_sha256: "a".repeat(64),
  module_id: "abbey", cq_id: "CQ-17" };
const catalogueQuestion = { id: "cq-local-hash", question: "Who petitioned the abbey?",
  rationale: "Pinned catalogue question for local assessment.", scope: "document" as const };
const originalCatalogueQuestion: CQCatalogueQuestion = { cq_id: "CQ-17", module_id: "abbey",
  question: "Who petitioned the abbey?", scope: "document", query: "ASK WHERE { ?s ?p ?o }",
  expected: { reviewed_revision: "review-2", ask: true, rows: null }, origin: "historian", revision: "7",
  ordered: false, source_commit_sha: "b".repeat(40), not_applicable_reason: null,
  applicability_review_revision: null, reviewed_revision: "review-2" };
const catalogueMenu: CQCatalogueMenu = { closure_sha256: catalogueSource.closure_sha256, modules: [{
  module_id: "abbey", source: { repository: "core/catalogue", commit_sha: "b".repeat(40),
    path: "cqs/abbey.json", sha256: "c".repeat(64), blob_sha: "d".repeat(40) },
  questions: [{ source: catalogueSource, proposal: catalogueQuestion,
    catalogue_question: originalCatalogueQuestion },
    { source: { ...catalogueSource, cq_id: "CQ-18" },
      proposal: cqQuestion({ ...catalogueQuestion, id: "cq-second-hash", question: "Who answered?" }),
      catalogue_question: { ...originalCatalogueQuestion, cq_id: "CQ-18", question: "Who answered?" } }],
}] };

test("one pinned catalogue question is a local unassessed collection with its original ID", async () => {
  const get = jest.fn(async () => catalogueMenu);
  const api = { get } as unknown as ApiClient;
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  render(<CQDecisionEditor api={api} thread={thread} items={[]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  const source = await screen.findByLabelText("threads.cqBaseSource") as HTMLSelectElement;
  expect(source.textContent).toContain("abbey / CQ-17 · Who petitioned the abbey?");
  expect(source.textContent).toContain("abbey / CQ-18 · Who answered?");
  fireEvent.change(source, { target: { value: `catalogue:${catalogueSource.closure_sha256}:abbey:CQ-17` } });
  // Native <details> state is the contract: this verifies its disclosure starts collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Native <details>.open is the disclosure state under test.
  expect(screen.getByText(/ASK WHERE/).closest("details")?.open).toBe(false);
  fireEvent.click(screen.getByText("threads.cqCatalogueOriginal"));
  expect(await screen.findByText(/ASK WHERE/)).toBeTruthy();
  expect(screen.getByText(/threads.cqCatalogueReviewed/)).toBeTruthy();
  fireEvent.click(screen.getByText("threads.cqCatalogueExactEvidence"));
  expect(await screen.findByText(/review-2/)).toBeTruthy();
  const collection = screen.getByRole("group", { name: /threads.cqBaseCollection/ });
  expect(within(collection).getAllByRole("checkbox")).toHaveLength(1);
  fireEvent.click(within(collection).getByLabelText(/CQ-17 Who petitioned the abbey/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "keep" } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Assess this pinned CQ locally." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(get).toHaveBeenCalledWith("/api/threads/thread-1/cq-catalogue");
  expect(save.mock.calls[0][0]).toMatchObject({ source_selections: [{ source: catalogueSource,
    source_question_ids: ["cq-local-hash"] }], action: "keep", results: [catalogueQuestion] });
  expect(screen.getByText("threads.cqUnassessedNotice")).toBeTruthy();
});

test("two pinned catalogue questions expose each original row and merge by local IDs", async () => {
  const menu: CQCatalogueMenu = { ...catalogueMenu, modules: catalogueMenu.modules.map(module => ({
    ...module, questions: module.questions.map((entry, index) => index === 1 ? {
      ...entry, catalogue_question: { ...entry.catalogue_question, query: "SELECT ?answer WHERE { ?answer ?p ?o }" },
    } : entry),
  })) };
  const api = { get: jest.fn(async () => menu) } as unknown as ApiClient;
  const save = jest.fn(async (_request: CQDecisionRequest) => false);
  render(<CQDecisionEditor api={api} thread={thread} items={[]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  await screen.findByLabelText("threads.cqBaseSource");
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), {
    target: { value: `catalogue:${catalogueSource.closure_sha256}:abbey:CQ-17` },
  });
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "merge" } });
  fireEvent.change(screen.getByLabelText("threads.cqCompareWith"), {
    target: { value: `catalogue:${catalogueSource.closure_sha256}:abbey:CQ-18` },
  });
  const groups = screen.getAllByRole("group", { name: /threads.cq(Base|Compare)Collection/ });
  expect(groups).toHaveLength(2);
  fireEvent.click(within(groups[0]).getByText("threads.cqCatalogueOriginal"));
  fireEvent.click(within(groups[1]).getByText("threads.cqCatalogueOriginal"));
  expect(within(groups[0]).getByText(/ASK WHERE/)).toBeTruthy();
  expect(within(groups[1]).getByText(/SELECT \?answer WHERE/)).toBeTruthy();
  fireEvent.click(within(groups[0]).getByLabelText(/CQ-17 Who petitioned/));
  fireEvent.click(within(groups[1]).getByLabelText(/CQ-18 Who answered/));
  fireEvent.change(screen.getByLabelText("threads.cqResult"), { target: { value: "Who exchanged petitions?" } });
  fireEvent.change(screen.getByLabelText("threads.cqRationale"), { target: { value: "Both questions concern the exchange." } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Consolidate the pinned questions." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0].source_selections).toEqual([
    { source: catalogueSource, source_question_ids: ["cq-local-hash"] },
    { source: { ...catalogueSource, cq_id: "CQ-18" }, source_question_ids: ["cq-second-hash"] },
  ]);
  expect(save.mock.calls[0][0].results![0].id).not.toMatch(/cq-local-hash|cq-second-hash/);
});

test("merges a saved decision from another owned thread into the current collection", async () => {
  const foreignThread = { ...thread, _id: "foreign", branch: "main", intent_preview: "Abbey study",
    updated_at: "2026-09-28T10:00:00Z" };
  const foreignQuestion = { ...question, question: "Who answered the petition?" };
  const foreignItem: ThreadItem = cqDecisionItem({ item_id: "foreign-decision", type: "cq_decision", sequence: 5,
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "foreign-decision", source_selections: [{ source: { kind: "intent", item_id: "initial" },
        source_question_ids: [] }], action: "author", results: [foreignQuestion], reason: "Record question" },
      sources: [resolvedIntentSource({ kind: "intent", item_id: "initial", source_sha256: "source",
        collection: { questions: [], unresolved: [] } })],
      result: { questions: [foreignQuestion], unresolved: [] }, result_sha256: "foreign-sha",
      links: [], actor_id: "owner",
    } });
  const get = jest.fn(async (path: string) => path.endsWith("/cq-catalogue") ?
    { closure_sha256: "", modules: [] } : path.startsWith("/api/threads?") ?
      [foreignThread] : [foreignItem]);
  const save = jest.fn(async (_request: CQDecisionRequest) => false);
  render(<CQDecisionEditor api={{ get } as unknown as ApiClient} thread={{ ...thread, branch: "main" }}
    items={[draft]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-1:1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "merge" } });
  fireEvent.click(screen.getByText("threads.cqFromAnotherThread"));
  fireEvent.click(await screen.findByRole("button", { name: /Abbey study/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Who answered the petition/ }));
  const groups = screen.getAllByRole("group", { name: /threads.cq(Base|Compare)Collection/ });
  expect(groups).toHaveLength(2);
  fireEvent.click(within(groups[1]).getByLabelText(/Who answered the petition/));
  fireEvent.change(screen.getByLabelText("threads.cqResult"), {
    target: { value: "Who petitioned and answered?" },
  });
  fireEvent.change(screen.getByLabelText("threads.cqRationale"), {
    target: { value: "Both questions describe an exchange." },
  });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), {
    target: { value: "Combine the related decisions." },
  });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0].source_selections).toEqual([
    { source: { kind: "draft", item_id: "draft-1", revision: 1, stage_id: "cq-1" },
      source_question_ids: ["q1"] },
    { source: { kind: "thread_decision", thread_id: "foreign", item_id: "foreign-decision" },
      source_question_ids: ["q1"] },
  ]);
  expect(save.mock.calls[0][0].results![0].id).not.toBe("q1");
});

test("unavailable catalogue keeps private questions usable and permits an explicit retry", async () => {
  const get = jest.fn().mockRejectedValueOnce(new Error("not configured")).mockResolvedValue(catalogueMenu);
  const api = { get } as unknown as ApiClient;
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  render(<CQDecisionEditor api={api} thread={thread} items={[draft]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  expect(await screen.findByText("threads.cqCatalogueUnavailable")).toBeTruthy();
  expect(screen.getByLabelText("threads.cqBaseSource")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.retry" }));
  await waitFor(() => expect((screen.getByLabelText("threads.cqBaseSource") as HTMLSelectElement)
    .textContent).toContain("CQ-17"));
  expect(get).toHaveBeenCalledTimes(2);
});

test("late catalogue results cannot populate a different open thread", async () => {
  let resolveOld!: (menu: CQCatalogueMenu) => void;
  const old = new Promise<CQCatalogueMenu>(resolve => { resolveOld = resolve; });
  const nextMenu: CQCatalogueMenu = { ...catalogueMenu,
    modules: catalogueMenu.modules.map(module => ({ ...module, questions: [
      { source: { ...catalogueSource, cq_id: "CQ-new" },
        proposal: cqQuestion({ ...catalogueQuestion, id: "cq-new", question: "What changed?" }),
        catalogue_question: { ...originalCatalogueQuestion, cq_id: "CQ-new", question: "What changed?" } },
    ] })) };
  const get = jest.fn((path: string) => path.includes("thread-1") ? old : Promise.resolve(nextMenu));
  const api = { get } as unknown as ApiClient;
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  const view = render(<CQDecisionEditor api={api} thread={thread} items={[draft]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  await waitFor(() => expect(get).toHaveBeenCalledWith("/api/threads/thread-1/cq-catalogue"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-1:1:cq-1" } });
  view.rerender(<CQDecisionEditor api={api} thread={{ ...thread, _id: "thread-2" }}
    items={[draft]} busy={false} onSave={save} />);
  await waitFor(() => expect((screen.getByLabelText("threads.cqBaseSource") as HTMLSelectElement)
    .textContent).toContain("CQ-new"));
  expect((screen.getByLabelText("threads.cqBaseSource") as HTMLSelectElement).value).toBe("");
  resolveOld(catalogueMenu);
  await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
  expect((screen.getByLabelText("threads.cqBaseSource") as HTMLSelectElement).textContent).not.toContain("CQ-17");
});

test("refreshing the API transport preserves an unsaved selection in the same thread", async () => {
  const firstApi = { get: jest.fn(async () => ({ closure_sha256: "", modules: [] })) } as unknown as ApiClient;
  const secondApi = { get: jest.fn(async () => ({ closure_sha256: "", modules: [] })) } as unknown as ApiClient;
  const save = jest.fn(async (_request: CQDecisionRequest) => false);
  const view = render(<CQDecisionEditor api={firstApi} thread={thread} items={[draft]}
    busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-1:1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Keep this question." } });
  view.rerender(<CQDecisionEditor api={secondApi} thread={thread} items={[draft]}
    busy={false} onSave={save} />);
  await waitFor(() => expect(screen.queryByText("threads.cqCatalogueLoading")).toBeNull());
  expect((screen.getByLabelText("threads.cqBaseSource") as HTMLSelectElement).value).toBe("draft:draft-1:1:cq-1");
  expect((screen.getByLabelText(/q1 Who petitioned/) as HTMLInputElement).checked).toBe(true);
  expect((screen.getByLabelText("threads.cqReason") as HTMLTextAreaElement).value).toBe("Keep this question.");
});

test("saves an explicit exact-source keep decision", async () => {
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  render(<CQDecisionEditor thread={thread} items={[draft]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-1:1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "keep" } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Keep the source wording." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0]).toMatchObject({ expected_revision: 4,
    source_selections: [{ source: { kind: "draft", item_id: "draft-1", revision: 1, stage_id: "cq-1" },
      source_question_ids: ["q1"] }], action: "keep", results: [question], reason: "Keep the source wording." });
});

test("keep preserves source bytes and revision-only retry reuses the operation ID", async () => {
  const spaced = { ...question, question: " Who petitioned? ", rationale: " Source names the petitioner. " };
  const source: ThreadItem = { ...draft, body: { ...draft.body, content: modellingOutput({ kind: "datamodel" as const, schema_version: 1,
    stages: [modellingStage({ stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
      proposal: { questions: [spaced], unresolved: [] } })] }) } };
  const save = jest.fn(async (_request: CQDecisionRequest) => false);
  const view = render(<CQDecisionEditor thread={thread} items={[source]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-1:1:cq-1" } });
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
  Object.defineProperty(global, "crypto", { configurable: true,
    value: { randomUUID: () => "collision" } });
  const source: ThreadItem = { ...draft, body: { ...draft.body, content: modellingOutput({ kind: "datamodel" as const, schema_version: 1,
    stages: [modellingStage({ stage_id: "cq-1", proposal_kind: "cq", report: { valid: true, issues: [] },
      proposal: { questions: [question,
        { id: "q2", question: "Who held the land?", rationale: "Land record", scope: "document" },
        { id: "q3", question: "When?", rationale: "Date source", scope: "document" },
        { id: "cq_collision", question: "Unselected collision", rationale: "Identity", scope: "document" }],
        unresolved: [] } })] }) } };
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  render(<CQDecisionEditor thread={thread} items={[source]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "draft:draft-1:1:cq-1" } });
  fireEvent.click(screen.getByLabelText(/q1 Who petitioned/));
  fireEvent.click(screen.getByLabelText(/q2 Who held the land/));
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "merge" } });
  fireEvent.change(screen.getByLabelText("threads.cqResult"), { target: { value: "Who petitioned for the land?" } });
  fireEvent.change(screen.getByLabelText("threads.cqRationale"), { target: { value: "The records describe one petition." } });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), { target: { value: "Combine related questions." } });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  expect(save.mock.calls[0][0]).toMatchObject({ action: "merge",
    source_selections: [{ source_question_ids: ["q1", "q2"] }],
    results: [{ question: "Who petitioned for the land?", rationale: "The records describe one petition.",
      scope: "document" }] });
  expect(save.mock.calls[0][0].results![0].id).toBe("cq_collision_2");
});

test("authors multiple unassessed questions from the exact saved initial request", async () => {
  const save = jest.fn(async (_request: CQDecisionRequest) => true);
  const initial: ThreadItem = userMessageItem({ item_id: "thread-1:initial", sequence: 1, type: "user_message",
    created_at: "2026-09-28T09:00:00Z", body: { text: "Trace who sought the abbey land." } });
  const later: ThreadItem = userMessageItem({ item_id: "later", sequence: 3, type: "user_message",
    created_at: "2026-09-28T12:00:00Z", body: { text: "Correction with a different source." } });
  render(<CQDecisionEditor thread={thread} items={[later, initial]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  fireEvent.change(screen.getByLabelText("threads.cqBaseSource"), { target: { value: "intent:thread-1:initial" } });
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
  expect(save.mock.calls[0][0]).toMatchObject({ source_selections: [{
    source: { kind: "intent", item_id: "thread-1:initial" }, source_question_ids: [] }],
    action: "author", reason: "Start with two separate questions.",
    results: [{ question: "Who requested the land?", scope: "document" },
      { question: "Who held it before?", scope: "document" }] });
});

test("saved intent history shows its exact source text and result separately", () => {
  const item: ThreadItem = cqDecisionItem({ item_id: "decision-author", sequence: 2, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "decision-author", source_selections: [{ source: { kind: "intent", item_id: "thread-1:initial" }, source_question_ids: [] }],
        action: "author", results: [question], reason: "Record the initial interpretation." },
      sources: [resolvedIntentSource({ kind: "intent", item_id: "thread-1:initial", intent_text: "Who sought the land?",
        source_sha256: "source-hash", collection: { questions: [], unresolved: [] } })],
      result: { questions: [question], unresolved: [] }, result_sha256: "result-hash", links: [], actor_id: "historian",
    } });
  render(<ol><CQDecisionHistory item={item} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getByText(/Who sought the land/)).toBeTruthy();
  expect(screen.getByText(/Who petitioned/)).toBeTruthy();
  expect(screen.queryByText("threads.cqSelectedQuestions")).toBeNull();
});

test("history shows exact selected input, resulting question and attribution", () => {
  const item: ThreadItem = cqDecisionItem({ item_id: "decision-1", sequence: 3, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "decision-1", source_selections: [{ source: { kind: "draft", item_id: "draft-1", revision: 1,
        stage_id: "cq-1" }, source_question_ids: ["q1"] }], action: "reword",
        results: [{ ...question, question: "Which person petitioned?" }], reason: "Clarify the role." },
      sources: [resolvedDraftSource({ kind: "draft", item_id: "draft-1", revision: 1, stage_id: "cq-1",
        source_sha256: "abc", collection: { questions: [question], unresolved: [] } })],
      result: { questions: [{ ...question, question: "Which person petitioned?" }], unresolved: [] },
      result_sha256: "def", links: [{ source_selection_index: 0, source_question_id: "q1", result_question_id: "q1" }], actor_id: "historian",
    } });
  render(<ol><CQDecisionHistory item={item} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getByText(/Who petitioned/)).toBeTruthy();
  expect(screen.getByText(/Which person petitioned/)).toBeTruthy();
  expect(screen.getByText(/historian/)).toBeTruthy();
  expect(screen.getByText(/Clarify the role/)).toBeTruthy();
  expect(screen.getByText(/q1 → q1/)).toBeTruthy();
});

test("merge selects colliding IDs from a base CQ and a valid plan in an independent artifact draft", async () => {
  const baseQuestion = { ...question, question: "Who petitioned?" };
  const compareQuestion = { ...question, question: "Who answered the petition?" };
  const base: ThreadItem = { ...draft, item_id: "base-draft", body: { ...draft.body, revision: 1,
    content: modellingOutput({ kind: "cqs", schema_version: 1, stages: [modellingStage({ stage_id: "base-cq", proposal_kind: "cq",
      report: { valid: true, issues: [] }, proposal: { questions: [
        baseQuestion, cqQuestion({ ...question, id: "q_retained", question: "What was retained?" })], unresolved: [] } })] }) } };
  const comparison: ThreadItem = { ...draft, item_id: "artifact-draft", sequence: 3,
    body: { ...draft.body, revision: 2, content: modellingOutput({ kind: "shacl", schema_version: 1, stages: [
      modellingStage({ stage_id: "invalid-plan", proposal_kind: "plan", report: { valid: false, issues: [] },
        proposal: planProposal({ questions: [compareQuestion], unresolved: [] }) }),
      modellingStage({ stage_id: "compare-plan", proposal_kind: "plan", report: { valid: true, issues: [] },
        proposal: planProposal({ questions: [compareQuestion,
          cqQuestion({ ...question, id: "q_not_imported", question: "What was excluded?" })], unresolved: [] }) }),
    ] }) } };
  const save = jest.fn(async (_request: CQDecisionRequest) => false);
  const view = render(<CQDecisionEditor thread={thread} items={[base, comparison]} busy={false} onSave={save} />);
  fireEvent.click(screen.getByText("threads.cqConsolidation"));
  const baseSelect = screen.getByLabelText("threads.cqBaseSource");
  expect((baseSelect as HTMLSelectElement).textContent).toContain("compare-plan");
  expect((baseSelect as HTMLSelectElement).textContent).not.toContain("invalid-plan");
  fireEvent.change(baseSelect, { target: { value: "draft:base-draft:1:base-cq" } });
  fireEvent.change(screen.getByLabelText("threads.cqAction"), { target: { value: "merge" } });
  fireEvent.change(screen.getByLabelText("threads.cqCompareWith"), {
    target: { value: "draft:artifact-draft:2:compare-plan" },
  });
  const groups = screen.getAllByRole("group", { name: /threads.cq(Base|Compare)Collection/ });
  expect(groups).toHaveLength(2);
  fireEvent.click(within(groups[0] as HTMLElement).getByLabelText(/q1 Who petitioned/));
  expect((screen.getByRole("button", { name: "threads.cqSaveDecision" }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(within(groups[1] as HTMLElement).getByLabelText(/q1 Who answered/));
  fireEvent.change(screen.getByLabelText("threads.cqResult"), {
    target: { value: "Who petitioned and who answered?" },
  });
  fireEvent.change(screen.getByLabelText("threads.cqRationale"), {
    target: { value: "These are sides of one exchange." },
  });
  fireEvent.change(screen.getByLabelText("threads.cqReason"), {
    target: { value: "Consolidate the exchange." },
  });
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
  const first = save.mock.calls[0][0];
  expect(first.source_selections).toEqual([
    { source: { kind: "draft", item_id: "base-draft", revision: 1, stage_id: "base-cq" },
      source_question_ids: ["q1"] },
    { source: { kind: "draft", item_id: "artifact-draft", revision: 2, stage_id: "compare-plan" },
      source_question_ids: ["q1"] },
  ]);
  expect(["q1", "q_retained", "q_not_imported"]).not.toContain(first.results![0].id);
  view.rerender(<CQDecisionEditor thread={{ ...thread, revision: 5 }} items={[base, comparison]}
    busy={false} onSave={save} />);
  fireEvent.click(screen.getByRole("button", { name: "threads.cqSaveDecision" }));
  await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
  expect(save.mock.calls[1][0].operation_id).toBe(first.operation_id);
  expect(save.mock.calls[1][0].expected_revision).toBe(5);
});

test("new saved merge reopens grouped frozen sources, retained base question, and qualified lineage", () => {
  const baseQuestion = { ...question, question: "Who petitioned?" };
  const comparison = { ...question, question: "Who answered?" };
  const merged = cqQuestion({ ...question, id: "cq_merged", question: "Who petitioned and answered?" });
  const item: ThreadItem = cqDecisionItem({ item_id: "decision-merged", sequence: 4, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "merge-1", source_selections: [
        { source: { kind: "draft", item_id: "base-draft", revision: 1, stage_id: "base-cq" },
          source_question_ids: ["q1"] },
        { source: { kind: "draft", item_id: "artifact-draft", revision: 2, stage_id: "compare-plan" },
          source_question_ids: ["q1"] },
      ], action: "merge", results: [merged], reason: "The accounts describe one exchange." },
      sources: [
        resolvedDraftSource({ kind: "draft", item_id: "base-draft", revision: 1, stage_id: "base-cq",
          source_sha256: "base-sha", collection: { questions: [baseQuestion,
            cqQuestion({ ...question, id: "q_retained", question: "What remained?" })], unresolved: [] } }),
        resolvedDraftSource({ kind: "draft", item_id: "artifact-draft", revision: 2, stage_id: "compare-plan",
          source_sha256: "compare-sha", collection: { questions: [comparison,
            cqQuestion({ ...question, id: "q_not_imported", question: "What was excluded?" })], unresolved: [] } }),
      ],
      result: { questions: [merged, cqQuestion({ ...question, id: "q_retained", question: "What remained?" })],
        unresolved: [] },
      result_sha256: "result-sha", actor_id: "historian", links: [
        { source_selection_index: 0, source_question_id: "q1", result_question_id: "cq_merged" },
        { source_selection_index: 1, source_question_id: "q1", result_question_id: "cq_merged" },
      ],
    } });
  render(<ol><CQDecisionHistory item={item} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getAllByText(/Who petitioned/)).toHaveLength(2);
  expect(screen.getByText(/Who answered/)).toBeTruthy();
  expect(screen.getByText(/What remained/)).toBeTruthy();
  expect(screen.queryByText(/What was excluded/)).toBeNull();
  expect(screen.getByText(/threads.cqBaseCollection q1 → cq_merged/)).toBeTruthy();
  expect(screen.getByText(/threads.cqCompareCollection q1 → cq_merged/)).toBeTruthy();
  expect(screen.getByText(/The accounts describe one exchange/)).toBeTruthy();
  // Native <details> state and its own content are the disclosure contract under test.
  // eslint-disable-next-line testing-library/no-node-access -- Select the native disclosure element to inspect its open state and scoped content.
  const provenance = screen.getByText("threads.cqProvenance").closest("details")!;
  expect(provenance.open).toBe(false);
  expect(within(provenance).getByText(/historian/)).toBeTruthy();
  expect(within(provenance).getByText(/threads.cqBaseCollection q1/)).toBeTruthy();
  const questions = screen.getAllByRole("listitem");
  const petitionQuestion = questions.find(row => within(row).queryByText("Who petitioned?"));
  const mergedQuestion = questions.find(row => within(row).queryByText("Who petitioned and answered?"));
  expect(petitionQuestion).toBeTruthy();
  expect(mergedQuestion).toBeTruthy();
  expect(within(petitionQuestion!).queryByText("q1")).toBeNull();
  expect(within(mergedQuestion!).queryByText("cq_merged")).toBeNull();
});

test("catalogue decision history keeps the original pinned question and review evidence collapsed", async () => {
  const item: ThreadItem = cqDecisionItem({ item_id: "catalogue-decision", sequence: 5, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "catalogue-decision", source_selections: [
        { source: catalogueSource, source_question_ids: [catalogueQuestion.id] },
      ], action: "keep", results: [catalogueQuestion], reason: "Assess this pinned question." },
      sources: [{ ...catalogueSource, catalogue_source: catalogueMenu.modules[0].source,
        catalogue_question: originalCatalogueQuestion, source_sha256: "source-sha",
        collection: { questions: [catalogueQuestion], unresolved: [] } }],
      result: { questions: [catalogueQuestion], unresolved: [] }, result_sha256: "result-sha",
      links: [{ source_selection_index: 0, source_question_id: catalogueQuestion.id,
        result_question_id: catalogueQuestion.id }], actor_id: "owner",
    } });
  render(<ol><CQDecisionHistory item={item} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getAllByText(/abbey \/ CQ-17/).length).toBeGreaterThan(0);
  expect(screen.getAllByText(/Who petitioned the abbey/).length).toBeGreaterThan(0);
  expect(screen.getByText(/threads.cqUnassessed/)).toBeTruthy();
  // Native <details> state is the contract: this verifies its disclosure starts collapsed.
  // eslint-disable-next-line testing-library/no-node-access -- Native <details>.open is the disclosure state under test.
  expect(screen.getByText(/ASK WHERE/).closest("details")?.open).toBe(false);
  // Native <details> state and its own content are the disclosure contract under test.
  // eslint-disable-next-line testing-library/no-node-access -- Select the native disclosure element to inspect its open state and scoped content.
  const provenance = screen.getByText("threads.cqProvenance").closest("details")!;
  expect(provenance.open).toBe(false);
  fireEvent.click(screen.getByText("threads.cqCatalogueOriginal"));
  expect(await screen.findByText(/ASK WHERE/)).toBeTruthy();
  expect(within(provenance).getByText(/cqs\/abbey\.json/)).toBeTruthy();
  expect(within(provenance).getByText(catalogueSource.closure_sha256)).toBeTruthy();
});

test("cross-thread decision history shows frozen question wording and source-qualified revision evidence", () => {
  const crossSource = { kind: "thread_decision" as const, thread_id: "foreign", item_id: "decision-1" };
  const item: ThreadItem = cqDecisionItem({ item_id: "local-merge", sequence: 7, type: "cq_decision",
    created_at: "2026-09-28T11:00:00Z", body: {
      request: { operation_id: "local-merge", source_selections: [
        { source: crossSource, source_question_ids: ["q1"] },
      ], action: "reword", results: [{ ...question, question: "Who answered the petition?" }],
      reason: "Clarify the answerer." },
      sources: [{ ...crossSource, source_sha256: "source-sha", source_decision_sha256: "decision-sha",
        collection: { questions: [question], unresolved: [] } }],
      result: { questions: [{ ...question, question: "Who answered the petition?" }], unresolved: [] },
      result_sha256: "result-sha", links: [{ source_selection_index: 0, source_question_id: "q1",
        result_question_id: "q1" }], actor_id: "owner",
    } });
  const onOpenThread = jest.fn();
  render(<ol><CQDecisionHistory item={item} onOpenThread={onOpenThread} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  expect(screen.getAllByText(/Who petitioned/).length).toBeGreaterThan(0);
  expect(screen.getByText(/Who answered the petition/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "threads.cqOpenSourceThread" }));
  expect(onOpenThread).toHaveBeenCalledWith("foreign");
  // Native <details> state and its own content are the disclosure contract under test.
  // eslint-disable-next-line testing-library/no-node-access -- Select the native disclosure element to inspect its open state and scoped content.
  const provenance = screen.getByText("threads.cqProvenance").closest("details")!;
  expect(provenance.open).toBe(false);
  fireEvent.click(screen.getByText("threads.cqProvenance"));
  expect(within(provenance).getByText("foreign")).toBeTruthy();
  expect(within(provenance).getByText("decision-1")).toBeTruthy();
  expect(within(provenance).getByText("decision-sha")).toBeTruthy();
});

test("saved artifact history keeps selector identity, provenance and source-thread navigation", () => {
  const savedSource = { kind: "saved_artifact" as const, selector: { thread_id: "producer",
    item_id: "saved-1", stage_id: "cq-final", sha256: "artifact-sha" } };
  expect(cqSourceKey(savedSource)).toBe(cqSourceKey({ ...savedSource,
    selector: { ...savedSource.selector, sha256: "artifact-sha" } }));
  expect(cqSourceKey(savedSource)).not.toBe(cqSourceKey({ ...savedSource,
    selector: { ...savedSource.selector, item_id: "saved-2" } }));
  expect(cqSourceKey(savedSource)).not.toBe(cqSourceKey({ ...savedSource,
    selector: { ...savedSource.selector, sha256: "other-hash" } }));
  const item: ThreadItem = cqDecisionItem({ item_id: "saved-artifact-decision", sequence: 8, type: "cq_decision",
    body: { request: { operation_id: "saved-artifact-decision", source_selections: [
      { source: savedSource, source_question_ids: ["q1"] },
    ], action: "keep", results: [question], reason: "Keep the saved question." },
    sources: [resolvedArtifactSource({ ...savedSource, source_sha256: "artifact-sha",
      collection: { questions: [question], unresolved: [] } })],
    result: { questions: [question], unresolved: [] }, result_sha256: "result-sha", links: [], actor_id: "owner" } });
  const onOpenThread = jest.fn();
  render(<ol><CQDecisionHistory item={item} onOpenThread={onOpenThread} /></ol>);
  fireEvent.click(screen.getByText("threads.cqDecisionHistory"));
  fireEvent.click(screen.getByRole("button", { name: "threads.cqOpenSourceThread" }));
  expect(onOpenThread).toHaveBeenCalledWith("producer");
  fireEvent.click(screen.getByText("threads.cqProvenance"));
  expect(screen.getByText("saved-1")).toBeTruthy();
  expect(screen.getByText("cq-final")).toBeTruthy();
  expect(screen.getAllByText("artifact-sha").length).toBeGreaterThan(0);
});


test.each([undefined, null])("CQ sources and history omit unknown timestamp %s", created_at => {
  const undated: ThreadItem = { ...draft, created_at };
  const decision: ThreadItem = cqDecisionItem({ item_id: "decision-unknown", sequence: 3, type: "cq_decision", created_at,
    body: { request: { operation_id: "decision-unknown", source_selections: [{
      source: { kind: "intent", item_id: "initial" }, source_question_ids: [],
    }], action: "author", results: [question], reason: "Saved historical question" },
    sources: [resolvedIntentSource({ kind: "intent", item_id: "initial", source_sha256: "source",
      collection: { questions: [], unresolved: [] } })],
    result: { questions: [question], unresolved: [] }, result_sha256: "result", links: [], actor_id: "owner" } });
  render(<><CQDecisionEditor thread={thread} items={[undated]} busy={false}
    onSave={jest.fn(async () => false)} /><ul><CQDecisionHistory item={decision} /></ul></>);
  expect(screen.getByRole("option", { name: "threads.cqDraftSource cq-1 · threads.revision", hidden: true })).toBeInTheDocument();
  expect(screen.getByText(/Saved historical question/)).toBeInTheDocument();
  expect(screen.queryByText(/1970|Invalid Date/)).not.toBeInTheDocument();
});
