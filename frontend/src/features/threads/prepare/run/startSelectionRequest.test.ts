import { beforeEach, expect, it, vi } from "vitest";
import { startThread } from "../../../../api/threads/threadsApi";
import { requestJson } from "../../../../api/http/httpClient";
import { entryBindings } from "./entrySelection";
vi.mock("../../../../api/http/httpClient", async (original) => ({
  ...(await original<object>()),
  requestJson: vi.fn().mockResolvedValue({ threadId: "thread" }),
}));
beforeEach(() => {
  vi.clearAllMocks();
});
it.each([1, 3])("sends selection only for multiple entries (%s)", async (count) => {
  const entries = Array.from({ length: count }, (_, index) => ({
    document: { documentId: `doc${index}`, version: "v1" },
    label: `Entry ${index}`,
  }));
  await startThread({
    projectId: "project",
    title: "Fictional",
    workflow: null,
    clientRequestId: "request",
    bindings: { content_version: "project@commit", corpus_version: "corpus@commit", ...entryBindings(entries) },
  });
  const request = vi.mocked(requestJson).mock.calls[0]?.[0];
  const serialized = JSON.stringify(request?.body);
  if (count === 1) expect(serialized).not.toContain('"selection"');
  else expect(serialized).toContain('"selection":["doc0@v1","doc1@v1","doc2@v1"]');
});
