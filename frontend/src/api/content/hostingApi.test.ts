import { afterEach, expect, it, vi } from "vitest";
import { configureSourceMirror, createSourceConnection, mountHostedSource, readProjectWorkspace } from "./hostingApi";

afterEach(() => { vi.unstubAllGlobals(); });

it("sends the existing mount, mirror and connection wire contracts", async () => {
  // Spec: M3-9-C1 screens must call the existing Git-host routes without inventing fields.
  const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValueOnce(Response.json({ repository: { repository_id: "workspace", name: "Workspace" }, mounts: [] }))
    .mockResolvedValueOnce(new Response(null, { status: 204 })).mockResolvedValueOnce(Response.json({ connection_id: "connection" }));
  vi.stubGlobal("fetch", fetch);
  await mountHostedSource("workspace", { sourceId: "source", name: "fiction", policy: "on_demand", selection: ["rg_json"] });
  await configureSourceMirror("source", "https://example.invalid/fiction.git", "main", 60);
  await createSourceConnection("source", { corpusId: "corpus", branch: "main", policy: "automatic", workflow: "workflow@pinned" });
  expect(fetch.mock.calls.map(([url, options]) => [url, options?.method, typeof options?.body === "string" ? JSON.parse(options.body) as unknown : null])).toEqual([
    ["/api/workspaces/workspace/mounts", "POST", { source_id: "source", name: "fiction", policy: "on_demand", selection: ["rg_json"] }],
    ["/api/sources/source/mirror", "PUT", { remote: "https://example.invalid/fiction.git", branches: ["main"], interval_seconds: 60 }],
    ["/api/sources/source/connections", "POST", { corpus_id: "corpus", branch: "main", policy: "automatic", workflow: "workflow@pinned" }],
  ]);
});

it("treats only a missing workspace as uncreated, preserving other failures", async () => {
  // Spec: the workspace GET's resource_not_found is the initial creation state.
  const missing = (kind: string) => Response.json({ code: "resource_not_found", status: 404, details: { resource_kind: kind } }, { status: 404, headers: { "Content-Type": "application/problem+json" } });
  const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValueOnce(missing("workspace")).mockResolvedValueOnce(missing("project"));
  vi.stubGlobal("fetch", fetch);
  expect(await readProjectWorkspace("project")).toBeNull();
  await expect(readProjectWorkspace("missing-project")).rejects.toMatchObject({ uiError: { kind: "problem", problem: { details: { resource_kind: "project" } } } });
});
