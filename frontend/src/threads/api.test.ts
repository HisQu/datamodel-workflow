import { ApiClient } from "../api/client";
import { createThreadApi, currentThreadFromConflict, threadErrorMessage } from "./api";
import { ApiError } from "../utils/apiError";

test("stale candidate and source conflicts expose the server reason and current thread", () => {
  const current = { _id: "t1", revision: 5 };
  const error = new ApiError("HTTP 409", 409, JSON.stringify({ detail: {
    message: "source changed since the thread linked it", current,
  } }), "application/json");
  expect(threadErrorMessage(error)).toBe("source changed since the thread linked it");
  expect(currentThreadFromConflict(error)).toEqual(current);
});

test("cross-thread CQ discovery filters owned datamodel threads and only decision items", async () => {
  const get = jest.fn().mockResolvedValue([]);
  const api = createThreadApi({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  await api.list({ branch: "scholarly", task: "datamodel", after: "thread-1", limit: 50 });
  await api.cqDecisionItems("thread/2", 7, 50);
  expect(get).toHaveBeenNthCalledWith(1,
    "/api/threads?branch=scholarly&task=datamodel&after=thread-1&limit=50");
  expect(get).toHaveBeenNthCalledWith(2,
    "/api/threads/thread%2F2/items?type=cq_decision&after_sequence=7&limit=50");
});

test("extraction binds the pinned candidate and review to exact thread revisions", async () => {
  const get = jest.fn().mockResolvedValue({ ready: true, authority: "draft" });
  const post = jest.fn().mockResolvedValue({ thread: { _id: "t1" }, authority: "draft", release_authorized: false });
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  const request = { expected_revision: 4, document_id: "RG-2", intent_item_id: "message-1",
    candidate_sha256: "a".repeat(64), selection: { provider: "test" as const, model: "model", connection_id: "installation" } };
  await api.extractionCandidate();
  await api.extract("t1", request);
  await api.reviewExtraction("t1", { expected_revision: 5, draft_item_id: "draft-1", draft_revision: 1,
    decision: "reviewed" });
  expect(get).toHaveBeenCalledWith("/api/threads/extraction-candidate");
  expect(post).toHaveBeenNthCalledWith(1, "/api/threads/t1/extract", request);
  expect(post).toHaveBeenNthCalledWith(2, "/api/threads/t1/extraction-review", {
    expected_revision: 5, draft_item_id: "draft-1", draft_revision: 1, decision: "reviewed",
  });
});

test("saved modelling draft identity travels through create, candidate, extraction and pilot requests", async () => {
  const get = jest.fn().mockResolvedValue({ ready: true });
  const post = jest.fn().mockResolvedValue({});
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  const model_draft = { model_thread_id: "model/1", draft_item_id: "draft 2", draft_revision: 3 };
  await api.saveIntent({ thread_id: "extract-1", branch: "main", task: "extraction", document_ids: ["RG-1"],
    intent: "Extract source-backed facts", model_draft });
  await api.extractionCandidate(model_draft);
  await api.extract("extract-1", { expected_revision: 1, document_id: "RG-1", intent_item_id: "intent-1",
    candidate_sha256: "a".repeat(64), selection: { provider: "test" as const, model: "model", connection_id: "installation" }, model_draft });
  await api.registerExtractionPilot("extract-1", { expected_revision: 2, pilot_id: "pilot-1",
    candidate_sha256: "a".repeat(64), model_draft });
  expect(post.mock.calls.map(call => call[1].model_draft)).toEqual([model_draft, model_draft, model_draft]);
  expect(get).toHaveBeenCalledWith("/api/threads/extraction-candidate?model_thread_id=model%2F1&draft_item_id=draft+2&draft_revision=3");
});

test("acceptance returns a receipt and the updated thread is fetched separately", async () => {
  const receipt = { operation_id: "accept-1", accepted_revision: 1, scope: {} };
  const updated = { _id: "thread-1", status: "accepted" };
  const post = jest.fn().mockResolvedValue(receipt);
  const get = jest.fn().mockResolvedValue(updated);
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  const request = {
    operation_id: "accept-1", draft_item_id: "draft-1",
    draft_revision: 2, expected_accepted_revision: 0,
  };

  expect(await api.accept("thread-1", request)).toBe(receipt);
  expect(post).toHaveBeenCalledWith("/api/threads/thread-1/accept", request);
  expect(await api.get("thread-1")).toBe(updated);
  expect(get).toHaveBeenCalledWith("/api/threads/thread-1");
});

test("model example sharing posts the exact reviewed draft and slot revision", async () => {
  const post = jest.fn().mockResolvedValue({ operation_id: "share-1", accepted_revision: 1 });
  const get = jest.fn().mockResolvedValue({ eligible: true, shared: false, accepted_revision: 2 });
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  const request = { operation_id: "share-1", draft_item_id: "model-draft",
    draft_revision: 2, expected_accepted_revision: 0 };
  await api.shareExample("model/1", request);
  expect(post).toHaveBeenCalledWith("/api/threads/model%2F1/share-example", request);
  expect(await api.shareExampleState("model/1")).toEqual({ eligible: true, shared: false, accepted_revision: 2 });
  expect(get).toHaveBeenCalledWith("/api/threads/model%2F1/share-example");
});

test("linked-record discovery sends branch and exact document ID as query parameters", async () => {
  const get = jest.fn().mockResolvedValue([]);
  const api = createThreadApi({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  await api.list({ branch: "review", documentId: "RG 1/2" });
  expect(get).toHaveBeenCalledWith("/api/threads?branch=review&document_id=RG+1%2F2&limit=50");
});

test("linked-source refresh uses the documents update with an explicit refresh subset", async () => {
  const put = jest.fn().mockResolvedValue({ _id: "thread-1" });
  const api = createThreadApi({ get: jest.fn(), post: jest.fn(), put } as unknown as ApiClient);
  await api.replaceDocuments("thread-1", 7, ["A", "B"]);
  await api.replaceDocuments("thread-1", 8, ["A", "B"], ["B"]);
  expect(put).toHaveBeenNthCalledWith(1, "/api/threads/thread-1/documents",
    { expected_revision: 7, document_ids: ["A", "B"] });
  expect(put).toHaveBeenNthCalledWith(2, "/api/threads/thread-1/documents",
    { expected_revision: 8, document_ids: ["A", "B"], refresh_document_ids: ["B"] });
});

test("batch API uses scoped start and reload endpoints", async () => {
  const get = jest.fn().mockResolvedValue([]);
  const post = jest.fn().mockResolvedValue({ batch_id: "batch_1" });
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  const body = { batch_id: "batch_1", branch: "review", task: "annotation" as const,
    document_ids: ["RG 1", "RG 2"], intent: "Find persons",
    selection: { provider: "test" as const, model: "test", connection_id: "installation" } };
  await api.startBatch(body);
  await api.batches("review");
  await api.batch("batch_1");
  expect(post).toHaveBeenCalledWith("/api/thread-batches", body);
  expect(get).toHaveBeenCalledWith("/api/thread-batches?branch=review");
  expect(get).toHaveBeenCalledWith("/api/thread-batches/batch_1");
});

test("continuation and publication use explicit revisions and acknowledgement", async () => {
  const get = jest.fn().mockResolvedValue({});
  const post = jest.fn().mockResolvedValue({});
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  await api.continuationPreview("t1");
  await api.compact("t1", 7, "compact1");
  await api.continueInNewThread("t1", 7, "t2");
  await api.publicationReadiness("t1");
  const prepare = { expected_revision: 7, draft_item_id: "draft1", draft_revision: 1,
    expected_head_sha: "a".repeat(40), shapes_review_revision: "shapes1",
    reviewed_cqs: [{ question_id: "q1", reviewed_revision: "review1", ask: false }],
    current_sample_cqs: [],
    reviewed_fixture_cqs: [] };
  await api.preparePublication("t1", prepare);
  const publish = { expected_revision: 7, draft_item_id: "draft1", draft_revision: 1,
    expected_head_sha: "a".repeat(40), acknowledgement_sha256: "b".repeat(64),
    operation_id: "publish1", version: "1.2.3" };
  await api.publishPublication("t1", publish);
  expect(get).toHaveBeenCalledWith("/api/threads/t1/continuation-preview");
  expect(post).toHaveBeenCalledWith("/api/threads/t1/compact", { expected_revision: 7, operation_id: "compact1" });
  expect(post).toHaveBeenCalledWith("/api/threads/t1/continue-in-new-thread", { expected_revision: 7, new_thread_id: "t2" });
  expect(get).toHaveBeenCalledWith("/api/threads/t1/publication/readiness");
  expect(post).toHaveBeenCalledWith("/api/threads/t1/publication/prepare", prepare);
  expect(post).toHaveBeenCalledWith("/api/threads/t1/publish", publish);
});

test("model generation binds the saved correction, selected sources and previous draft", async () => {
  const post = jest.fn().mockResolvedValue({ _id: "thread-1" });
  const api = createThreadApi({ post, get: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  const body = { expected_revision: 7, selection: { provider: "test" as const, model: "test", connection_id: "installation" },
    document_ids: ["RG-1", "RG-2"], intent_item_id: "correction-1", prior_draft_item_id: "draft-1" };
  await api.generateModel("thread-1", body);
  expect(post).toHaveBeenCalledWith("/api/threads/thread-1/model", body);
  await api.continueModel("thread-1", 8);
  expect(post).toHaveBeenCalledWith("/api/threads/thread-1/continue", { expected_revision: 8 });
  await api.reviewModel("thread-1", { expected_revision: 9, draft_item_id: "draft-2",
    draft_revision: 1, decision: "reviewed" });
  expect(post).toHaveBeenCalledWith("/api/threads/thread-1/review", { expected_revision: 9,
    draft_item_id: "draft-2", draft_revision: 1, decision: "reviewed" });
});

test("manual model correction sends the exact current draft and full RDF strings", async () => {
  const put = jest.fn().mockResolvedValue({ _id: "thread-1", revision: 12 });
  const api = createThreadApi({ post: jest.fn(), get: jest.fn(), put } as unknown as ApiClient);
  const body = { expected_revision: 11, draft_item_id: "draft-2", draft_revision: 2,
    tbox: "@prefix ex: <https://example.test/> .", abox: "ex:a ex:p ex:b .", shapes: "" };
  await api.saveModelDraft("thread/1", body);
  expect(put).toHaveBeenCalledWith("/api/threads/thread%2F1/model-draft", body);
});

test("CQ catalogue is read from the current owner-scoped thread", async () => {
  const menu = { closure_sha256: "a".repeat(64), modules: [] };
  const get = jest.fn().mockResolvedValue(menu);
  const api = createThreadApi({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  expect(await api.cqCatalogue("thread/1")).toBe(menu);
  expect(get).toHaveBeenCalledWith("/api/threads/thread%2F1/cq-catalogue");
});

test("stage review fetches its frozen gate and posts exact checkpoint identity", async () => {
  const get = jest.fn().mockResolvedValue({ stage_leaves: [] });
  const post = jest.fn().mockResolvedValue({ _id: "thread-1" });
  const api = createThreadApi({ get, post, put: jest.fn() } as unknown as ApiClient);
  await api.stageReview("thread-1");
  expect(get).toHaveBeenCalledWith("/api/threads/thread-1/stage-review");
  const request = { expected_revision: 12, operation_id: "stage_review_op", attempt_id: "attempt-3",
    stage_id: "ontology", checkpoint_item_id: "checkpoint-9", checkpoint_sha256: "a".repeat(64),
    decision: "changes_requested" as const, reason: "Correct the class name" };
  await api.decideStageReview("thread-1", request);
  expect(post).toHaveBeenCalledWith("/api/threads/thread-1/stage-review", request);
});
