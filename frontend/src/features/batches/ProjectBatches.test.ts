// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import ProjectBatches from "./ProjectBatches";

/**
 * Spec: `docs/components/workflows.md`, As built: batch runs. The Documents page lists the unfinished and the finished
 * batches the server answers as one list, newest first, so a batch that still runs shows however old it is. Read
 * through the real client and decoder. Fictional data only.
 */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, options?: { count?: number }) =>
      options?.count === undefined ? key : `${key}:${String(options.count)}`,
  }),
}));
vi.mock("../../shell/workspace", () => ({
  WorkspaceLink: ({ route, children }: { route: string; children: string }) =>
    createElement("a", { href: route }, children),
}));

afterEach(() => {
  vi.unstubAllGlobals();
});

const line = (batchId: string, state: string, createdAt: string) => ({
  batch_id: batchId,
  title: `Fictional ${batchId}`,
  workflow: "fictional-schema@1",
  state,
  pause_reason: null,
  unit_count: 3,
  document_count: null,
  counts: { pending: 0, running: 1, waiting_for_human: 0, done: 2, failed: 0, cancelled: 0 },
  created_by: "fictional-person",
  created_at: createdAt,
});

async function shown(unfinished: unknown[], finished: unknown[]): Promise<HTMLElement> {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const answer = {
    total: unfinished.length + finished.length,
    own: { waiting_for_human: 0, paused: 0, running: 1 },
    unfinished,
    finished,
    older: { unfinished: false, finished: true },
    membership: "fictional-membership",
  };
  const fetch = vi.fn((_input: string) => Promise.resolve(Response.json(answer)));
  vi.stubGlobal("fetch", fetch);
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(createElement(ProjectBatches, { projectId: "fictional-project" }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(fetch.mock.calls[0]?.[0]).toMatch(/\/projects\/fictional-project\/batches$/);
  return container;
}

it("lists both groups newest first, an old batch that still runs included", async () => {
  const container = await shown(
    [line("planned", "planned", "2026-12-02T09:00:00Z"), line("old", "running", "2026-11-01T09:00:00Z")],
    [line("done", "completed", "2026-12-02T09:00:00.500Z"), line("failed", "failed", "2026-12-01T09:00:00Z")],
  );
  expect([...container.querySelectorAll("li")].map((row) => row.textContent)).toEqual([
    "Fictional done, batches.state.completed, batches.list.progress:3",
    "Fictional planned, batches.state.planned, batches.list.progress:3",
    "Fictional failed, batches.state.failed, batches.list.progress:3",
    "Fictional old, batches.state.running, batches.list.progress:3",
  ]);
});

it("shows nothing while the project has no batch", async () => {
  expect((await shown([], [])).textContent).toBe("");
});
