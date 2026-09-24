import { ApiClient } from "../api/client";
import { createThreadApi } from "./api";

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

test("linked-record discovery sends branch and exact document ID as query parameters", async () => {
  const get = jest.fn().mockResolvedValue([]);
  const api = createThreadApi({ get, post: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  await api.list({ branch: "review", documentId: "RG 1/2" });
  expect(get).toHaveBeenCalledWith("/api/threads?branch=review&document_id=RG+1%2F2&limit=50");
});

test("model generation binds the saved correction, selected sources and previous draft", async () => {
  const post = jest.fn().mockResolvedValue({ _id: "thread-1" });
  const api = createThreadApi({ post, get: jest.fn(), put: jest.fn() } as unknown as ApiClient);
  const body = { expected_revision: 7, selection: { provider: "test", model: "test" },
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
