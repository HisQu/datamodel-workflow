import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import i18n from "../../../i18n";
import { READ_THROUGH } from "../../sources/document/sourceDocumentCache";
import { SourceDocumentContext } from "../../sources/document/useSourceDocument";
import ThreadListRow from "./ThreadListRow";

const loading = vi.hoisted(() => ({ load: null as ((signal: AbortSignal) => Promise<unknown>) | null }));
vi.mock("../../../shared/loading/useLoad", () => ({ useLoad: (load: (signal: AbortSignal) => Promise<unknown>) => {
  loading.load = load;
  return { state: { status: "loaded", value: "The Tempest" }, refresh: () => undefined };
} }));
vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn().mockResolvedValue({ metadata: { title: "The Tempest" }, key: "tempest.txt" }) }));
vi.mock("../data/useThreadRowFacts", () => ({ useThreadRowFacts: () => ({ status: "done", unread: false, lastActivityAt: "2026-10-20T12:00:00Z" }) }));

it("shows the pinned segment subject independently of the Thread title", async () => {
  await i18n.changeLanguage("en");
  const markup = renderToStaticMarkup(withWorkspace(createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(MemoryRouter, null, createElement(ThreadListRow, {
    summary: {
      threadId: "thread", projectId: "project", title: "Review", attachedConnector: null, parent: null, state: "saved", host: "host",
      lastEntryNumber: 1, lastEntryAt: "2026-10-20T12:00:00Z", projection: { revision: 1, through_entry: 1, display_status: "done" },
      canSettleOrSnooze: true, createdAt: "2026-10-01T09:00:00Z", latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null, subject: "play@old-blob#act.1/scene.2",
    },
    hostName: "Ada", selected: false, place: "active", snoozedUntil: null, pinned: false, onPlace: () => undefined,
  })))));
  expect(markup).toContain("Review");
  expect(markup).toContain("The Tempest");
  expect(markup).toContain("#act.1/scene.2");
  expect(markup.match(/<a /g)).toHaveLength(1);
  const signal = new AbortController().signal;
  await loading.load?.(signal);
  expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "play", version: "old-blob" }, signal);
});

// Spec: F44 with Johannes (27 Oct) and T3 Code: a Thread module C says is working or waiting for input offers neither Settle nor Snooze.
it("offers Settle and Snooze only when the list line says the Thread can take them", async () => {
  await i18n.changeLanguage("en");
  const row = (canSettleOrSnooze: boolean) =>
    renderToStaticMarkup(withWorkspace(createElement(SourceDocumentContext.Provider, { value: READ_THROUGH }, createElement(MemoryRouter, null, createElement(ThreadListRow, {
      summary: {
        threadId: "thread", projectId: "project", title: "Review", attachedConnector: null, parent: null, state: "live", host: "host", lastEntryNumber: 1,
        lastEntryAt: "2026-10-20T12:00:00Z", projection: { revision: 1, through_entry: 1, display_status: "done" }, subject: null, canSettleOrSnooze, createdAt: "2026-10-01T09:00:00Z", latestTurnRequestedAt: null, latestTurnFinishedAt: null, latestPersonWrittenAt: null,
      },
      hostName: null, selected: false, place: "active", snoozedUntil: null, pinned: false, onPlace: () => undefined,
    })))));
  expect(row(true)).toContain("Snooze “Review”");
  expect(row(true)).toContain('aria-label="Settle"');
  expect(row(false)).not.toContain("Snooze “Review”");
  expect(row(false)).not.toContain('aria-label="Settle"');
  // Pin stays whatever the Thread does, as in T3 Code.
  expect(row(false)).toContain('aria-label="Pin"');
});
