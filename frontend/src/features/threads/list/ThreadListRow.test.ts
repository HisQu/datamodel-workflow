import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import i18n from "../../../i18n";
import ThreadListRow from "./ThreadListRow";

const loading = vi.hoisted(() => ({ load: null as ((signal: AbortSignal) => Promise<string>) | null }));
vi.mock("../../../shared/loading/useLoad", () => ({ useLoad: (load: (signal: AbortSignal) => Promise<string>) => {
  loading.load = load;
  return { state: { status: "loaded", value: "The Tempest" } };
} }));
vi.mock("../../../api/content/sourcesApi", () => ({ readSourceDocument: vi.fn().mockResolvedValue({ metadata: { title: "The Tempest" }, key: "tempest.txt" }) }));
vi.mock("../data/useThreadRowFacts", () => ({ useThreadRowFacts: () => ({ status: "saved", unread: false, lastActivityAt: "2026-10-20T12:00:00Z" }) }));

it("shows the pinned segment subject independently of the Thread title", async () => {
  await i18n.changeLanguage("en");
  const markup = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ThreadListRow, {
    summary: {
      threadId: "thread", projectId: "project", title: "Review", parent: null, state: "saved", host: "host",
      lastEntryNumber: 1, lastEntryAt: "2026-10-20T12:00:00Z", openTurn: null, openHumanStepEntry: null,
      lastTurnFailed: false, workflowStepFailed: false, subject: "play@old-blob#act.1/scene.2",
    },
    hostName: "Ada", selected: false,
  })));
  expect(markup).toContain("Review");
  expect(markup).toContain("The Tempest");
  expect(markup).toContain("#act.1/scene.2");
  expect(markup.match(/<a /g)).toHaveLength(1);
  const signal = new AbortController().signal;
  await loading.load?.(signal);
  expect(readSourceDocument).toHaveBeenCalledWith({ documentId: "play", version: "old-blob" }, signal);
});
