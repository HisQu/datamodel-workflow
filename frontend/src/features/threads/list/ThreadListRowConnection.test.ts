// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import ThreadListRow from "./ThreadListRow";

vi.mock("../data/useThreadRowFacts", () => ({
  useThreadRowFacts: () => ({ status: "done", unread: false, lastActivityAt: "2026-10-20T12:00:00Z" }),
}));

/** The classes that hide a part of the row while its actions take the host's and time's place (F44, F68). */
const HIDDEN_FOR_ACTIONS = ["group-hover:invisible", "group-focus-within:invisible"];

// Spec: the orchestrator, 4 Nov 09:43: the connection is a small sign in the row, its words on hover and to screen
// readers. Sol r1 (P2): the host and time give way to the row's actions on hover and focus, so the sign must not go
// with them.
it("keeps the connection's words while the row's actions replace its host and time", async () => {
  await i18n.changeLanguage("de");
  // No subject, so the row files the Run under nothing and needs no document.
  document.body.innerHTML = renderToStaticMarkup(
    withWorkspace(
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
            subject: null,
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
  );
  const words = [...document.querySelectorAll(".sr-only")].find((node) => node.textContent === "Nicht verbunden");
  expect(words).toBeDefined();
  const hiddenAncestors: string[] = [];
  for (let node = words?.parentElement ?? null; node !== null; node = node.parentElement) {
    const classes = node.classList;
    hiddenAncestors.push(...HIDDEN_FOR_ACTIONS.filter((name) => classes.contains(name)));
  }
  expect(hiddenAncestors).toEqual([]);
});
