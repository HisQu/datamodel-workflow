import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { BatchListing } from "../../api/threads/batchesApi";
import i18n from "../../i18n";
import { withWorkspace } from "../../shell/workspace/workspaceTestFixture";
import ProjectBatches from "./ProjectBatches";

const listed = vi.hoisted(() => ({ value: [] as BatchListing[] }));
vi.mock("../../shared/loading/useLoad", () => ({ useLoad: () => ({ state: { status: "loaded", value: listed.value }, reload: () => undefined }) }));

const batch = (title: string, unitCount: number): BatchListing => ({
  batchId: `batch-${title}`, title, workflow: "fictional-schema@1", state: "completed", pauseReason: null, unitCount,
  counts: { queued: 0, running: 0, waiting: 0, done: unitCount, failed: 0, skipped: 0, cancelled: 0 } as unknown as BatchListing["counts"],
  createdAt: "2026-11-13T09:00:00Z",
});
const render = () => renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null, createElement(ProjectBatches, { projectId: "fictional-project" }))));

beforeEach(async () => { await i18n.changeLanguage("en"); });

// Spec: #200, #209 6.1 (Johannes, 12 Nov): "single runs are no batch processes hence no stapelverarbeitung,
// stapel happens when more than one document is run and all autonomously at a time".
describe("the Documents page's batches", () => {
  // Built provisionally on the listing's unit count: a scope batch's units are its documents or segments.
  it("lists a batch of several units but not a Run of one", () => {
    listed.value = [batch("Fictional vita of one", 1), batch("Fictional corpus sweep", 3)];
    const markup = render();
    expect(markup).toContain("Fictional corpus sweep");
    expect(markup).not.toContain("Fictional vita of one");
  });

  it("shows no batches section while every listed run is a single one", () => {
    listed.value = [batch("Fictional vita of one", 1)];
    expect(render()).toBe("");
  });
});
