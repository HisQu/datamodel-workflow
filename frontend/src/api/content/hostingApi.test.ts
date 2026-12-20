import { afterEach, expect, it, vi } from "vitest";
import { importFromCloud, uploadDocuments } from "./hostingApi";

afterEach(() => {
  vi.unstubAllGlobals();
});

const imported = { source: { repository_id: "source", name: "fiction" }, connection_id: "connection" };

it("sends one Cloud import and one upload in the server's wire contracts", async () => {
  // Spec: content.md D-18: Cloud is one call; an upload is a tar with the Workflow as a query.
  const fetch = vi
    .fn<typeof globalThis.fetch>()
    .mockResolvedValueOnce(Response.json(imported, { status: 201 }))
    .mockResolvedValueOnce(
      Response.json({
        ...imported,
        created_source: true,
        commit: "c".repeat(40),
        import_state: null,
        file_count: 2,
        thread_id: "thread",
        run_failure: null,
        import_commit: "c".repeat(40),
      }),
    );
  vi.stubGlobal("fetch", fetch);

  const cloud = await importFromCloud("project", {
    remote: "https://example.invalid/fiction.git",
    corpusId: "corpus",
    policy: "on_demand",
    branch: "main",
    intervalSeconds: null,
    workflow: "workflow@pinned",
    externalConnectionId: null,
  });
  const upload = await uploadDocuments("corpus", new Blob(["tar"]), "workflow@pinned");

  expect(cloud).toEqual({ sourceId: "source", sourceName: "fiction", connectionId: "connection" });
  // M2-2: the answer names the import's Run and the commit it imports.
  expect(upload).toMatchObject({
    createdSource: true,
    importState: null,
    fileCount: 2,
    threadId: "thread",
    runFailure: null,
    importCommit: "c".repeat(40),
  });
  const [cloudCall, uploadCall] = fetch.mock.calls;
  const cloudBody = cloudCall?.[1]?.body;
  expect([
    cloudCall?.[0],
    cloudCall?.[1]?.method,
    typeof cloudBody === "string" ? (JSON.parse(cloudBody) as unknown) : null,
  ]).toEqual([
    "/api/projects/project/source-imports",
    "POST",
    {
      remote: "https://example.invalid/fiction.git",
      corpus_id: "corpus",
      policy: "on_demand",
      branch: "main",
      interval_seconds: null,
      workflow: "workflow@pinned",
      external_connection_id: null,
    },
  ]);
  expect([uploadCall?.[0], uploadCall?.[1]?.method, new Headers(uploadCall?.[1]?.headers).get("content-type")]).toEqual(
    ["/api/corpora/corpus/source-imports?workflow=workflow%40pinned", "POST", "application/x-tar"],
  );
});
