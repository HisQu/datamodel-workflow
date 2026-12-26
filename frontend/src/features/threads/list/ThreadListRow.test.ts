import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import i18n from "../../../i18n";
import { READ_THROUGH } from "../../sources/document/sourceDocumentCache";
import { SourceDocumentContext } from "../../sources/document/useSourceDocument";
import type { InboxPlace } from "./inboxPlacement";
import ThreadListRow from "./ThreadListRow";

const loading = vi.hoisted(() => ({ load: null as ((signal: AbortSignal) => Promise<unknown>) | null }));
vi.mock("../../../shared/loading/useLoad", () => ({
  useLoad: (load: (signal: AbortSignal) => Promise<unknown>) => {
    loading.load = load;
    return { state: { status: "loaded", value: "The Tempest" }, refresh: () => undefined };
  },
}));
vi.mock("../../../api/content/sourcesApi", () => ({
  readSourceDocument: vi.fn().mockResolvedValue({ metadata: { title: "The Tempest" }, key: "tempest.txt" }),
}));
vi.mock("../data/useThreadRowFacts", () => ({
  useThreadRowFacts: (summary: { projection: { display_status: string } }) => ({
    status: summary.projection.display_status,
    unread: false,
    lastActivityAt: "2026-10-20T12:00:00Z",
  }),
}));

it("shows the pinned segment subject independently of the Thread title", async () => {
  await i18n.changeLanguage("en");
  const markup = renderToStaticMarkup(
    withWorkspace(
      createElement(
        SourceDocumentContext.Provider,
        { value: READ_THROUGH },
        createElement(
          MemoryRouter,
          null,
          createElement(ThreadListRow, {
            summary: {
              threadId: "thread",
              projectId: "project",
              title: "Review",
              attachedConnector: null,
              parent: null,
              state: "saved",
              host: "host",
              lastEntryNumber: 1,
              lastEntryAt: "2026-10-20T12:00:00Z",
              projection: { revision: 1, through_entry: 1, display_status: "done", waited_on_status: "done" },
              canSettle: true,
              canSnooze: true,
              createdAt: "2026-10-01T09:00:00Z",
              latestTurnRequestedAt: null,
              latestTurnFinishedAt: null,
              latestPersonWrittenAt: null,
              subject: "play@old-blob#act.1/scene.2",
            },
            hostName: "Ada",
            selected: false,
            place: "active",
            snoozedUntil: null,
            pinned: false,
            canSettle: false,
            shown: { clock: "started", at: "2026-10-01T09:00:00Z" },
            onPlace: () => undefined,
          }),
        ),
      ),
    ),
  );
  expect(markup).toContain("Review");
  expect(markup).toContain("The Tempest");
  expect(markup).toContain("#act.1/scene.2");
  expect(markup.match(/<a /g)).toHaveLength(1);
  const signal = new AbortController().signal;
  await loading.load?.(signal);
  expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "play", version: "old-blob" }, signal);
});

// Spec: F44 with Johannes (27 Oct) and T3 Code: a Thread module C says is working offers neither Settle nor Snooze; one
// waiting for input offers Settle, which leaves it waiting, and no Snooze (Johannes, 1 Dec 13:15).
// Someone else's Run is hidden and unhidden, never settled (30 Nov 13:40), whatever it does (R-9).
it("offers Settle and Snooze only when the list line says the Thread can take them, and Hide on others' Runs", async () => {
  await i18n.changeLanguage("en");
  const own: { place: InboxPlace; canHide: boolean } = { place: "active", canHide: false };
  const row = (canSettle: boolean, canSnooze: boolean, display_status: "done" | "input" = "done", place = own) =>
    renderToStaticMarkup(
      withWorkspace(
        createElement(
          SourceDocumentContext.Provider,
          { value: READ_THROUGH },
          createElement(
            MemoryRouter,
            null,
            createElement(ThreadListRow, {
              summary: {
                threadId: "thread",
                projectId: "project",
                title: "Review",
                attachedConnector: null,
                parent: null,
                state: "live",
                host: "host",
                lastEntryNumber: 1,
                lastEntryAt: "2026-10-20T12:00:00Z",
                projection: { revision: 1, through_entry: 1, display_status, waited_on_status: display_status },
                subject: null,
                canSettle,
                canSnooze,
                createdAt: "2026-10-01T09:00:00Z",
                latestTurnRequestedAt: null,
                latestTurnFinishedAt: null,
                latestPersonWrittenAt: null,
              },
              hostName: null,
              selected: false,
              ...place,
              snoozedUntil: null,
              pinned: false,
              canSettle,
              shown: { clock: "started", at: "2026-10-01T09:00:00Z" },
              onPlace: () => undefined,
            }),
          ),
        ),
      ),
    );
  expect(row(true, true)).toContain("Snooze “Review”");
  expect(row(true, true)).toContain('aria-label="Settle"');
  expect(row(false, false)).not.toContain("Snooze “Review”");
  expect(row(false, false)).not.toContain('aria-label="Settle"');
  const waiting = row(true, false, "input");
  expect(waiting).toContain('aria-label="Settle"');
  expect(waiting).toContain("it still waits for an answer");
  expect(waiting).not.toContain("Snooze “Review”");
  expect(row(true, true)).not.toContain('aria-label="Hide"');
  const theirs = row(false, false, "done", { place: "active", canHide: true });
  expect(theirs).toContain('aria-label="Hide"');
  expect(theirs).not.toContain('aria-label="Settle"');
  const hidden = row(false, false, "done", { place: "settled", canHide: true });
  expect(hidden).toContain('aria-label="Unhide"');
  expect(hidden).not.toContain('aria-label="Un-settle"');
  // Pin stays whatever the Thread does, as in T3 Code.
  expect(row(false, false)).toContain('aria-label="Pin"');
});
