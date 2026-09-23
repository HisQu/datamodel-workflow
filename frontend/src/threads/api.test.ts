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
