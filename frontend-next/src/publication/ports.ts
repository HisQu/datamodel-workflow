import { api, requireData } from "../api/client";
import type { ApproveRelease, BatchRequest, PreparePublication, PrepareRelease, PublishPublication, RegisterPilot, StartBatch } from "./types";

/** Mounted publication resources belong to the journal thread, never a run ID. */
export function publicationPort(threadId: string) {
  const params = { path: { thread_id: threadId } };
  return {
    readiness: async () => requireData(await api.GET("/api/threads/{thread_id}/publication/readiness", { params })),
    prepare: async (body: PreparePublication) => requireData(await api.POST("/api/threads/{thread_id}/publication/prepare", { params, body })),
    publish: async (body: PublishPublication) => requireData(await api.POST("/api/threads/{thread_id}/publish", { params, body })),
  };
}

export const releasePort = {
  prepare: async (body: PrepareRelease) => requireData(await api.POST("/api/threads/extraction-releases/prepare", { body })),
  registerPilot: async (body: RegisterPilot) => requireData(await api.POST("/api/threads/extraction-releases/pilots", { body })),
  approve: async (body: ApproveRelease) => requireData(await api.POST("/api/threads/extraction-releases/approve", { body })),
};

export const batchPort = {
  preview: async (body: BatchRequest) => requireData(await api.POST("/api/batches/preview", { body })),
  start: async (body: StartBatch) => requireData(await api.POST("/api/batches", { body })),
};
