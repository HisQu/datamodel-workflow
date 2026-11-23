import { expect, it } from "vitest";
import type { HtmlPage } from "../../api/threads/htmlPagesApi";
import type { ThreadSummary } from "../../api/threads/threadDecoders";
import { presentationRun, renderHold, type RenderFacts } from "./presentationWorkflow";

// Spec: IM-DOCUMENTS "There by default": opening a document renders its page by itself when there is none for
// its version or the page is older than its newest accepted result; once a visit, never while one runs or after one failed.
const PAGE = { recordedAt: "2026-11-23T10:00:00Z" } as HtmlPage;
const DUE: RenderFacts = { page: null, acceptedAt: ["2026-11-23T09:00:00Z"], latest: true, mayRender: true, connectorOnline: true, run: null, attempted: false };

it.each<[string, Partial<RenderFacts>, ReturnType<typeof renderHold>]>([
  ["no page of the version", {}, null],
  ["a page older than the newest acceptance", { page: PAGE, acceptedAt: ["2026-11-20T00:00:00Z", "2026-11-23T11:00:00Z"] }, null],
  ["a current page", { page: PAGE }, "current"],
  ["no accepted result", { acceptedAt: [] }, "noResults"],
  ["an older version of the document", { latest: false }, "notLatest"],
  ["no permission", { mayRender: false }, "noPermission"],
  ["no connector online", { connectorOnline: false }, "noConnector"],
  ["a render already working", { run: { state: "working", threadId: "t" } }, "working"],
  ["a render saved for a connector to be chosen", { run: { state: "waiting", threadId: "t" } }, "waiting"],
  ["a render that failed", { run: { state: "failed", threadId: "t" } }, "failed"],
  ["a render that ended since the newest acceptance, its page not yet read", { run: { state: "ended", threadId: "t" } }, "ended"],
  ["one already started in this visit", { attempted: true }, "attempted"],
])("with %s, it holds as %s", (_, facts, hold) => {
  expect(renderHold({ ...DUE, ...facts })).toBe(hold);
});

const ITEM = "01a18493-0000-7000-8000-0000000000aa";
const run = (createdAt: string, status: string, subject = "doc@v", item = ITEM) => ({
  threadId: `run-${createdAt}`, subject, createdAt, projection: { display_status: status, workflow: { reference: `${item}@${"e".repeat(40)}` } },
}) as unknown as ThreadSummary;

it("reads the newest presentation Run of the version: working or waiting whenever it started, failed or ended only since the newest acceptance", () => {
  const state = (...args: Parameters<typeof presentationRun>) => presentationRun(...args)?.state ?? null;
  const since = Date.parse("2026-11-23T09:00:00Z");
  const workflow = `${ITEM}@${"9".repeat(40)}`;
  expect(state([run("2026-11-23T08:00:00Z", "failed")], "doc@v", workflow, since)).toBeNull();
  expect(state([run("2026-11-23T08:00:00Z", "working")], "doc@v", workflow, since)).toBe("working");
  expect(state([run("2026-11-23T08:00:00Z", "offline")], "doc@v", workflow, since)).toBe("waiting");
  expect(state([run("2026-11-23T08:00:00Z", "ready")], "doc@v", workflow, since)).toBe("waiting");
  expect(state([run("2026-11-23T07:00:00Z", "working"), run("2026-11-23T08:00:00Z", "failed")], "doc@v", workflow, since)).toBe("working");
  expect(presentationRun([run("2026-11-23T10:00:00Z", "failed")], "doc@v", workflow, since)?.threadId).toBe("run-2026-11-23T10:00:00Z");
  expect(state([run("2026-11-23T10:00:00.500Z", "working"), run("2026-11-23T10:00:00Z", "failed")], "doc@v", workflow, since)).toBe("working");
  expect(state([run("2026-11-23T10:00:00Z", "failed"), run("2026-11-23T11:00:00Z", "working")], "doc@v", workflow, since)).toBe("working");
  expect(state([run("2026-11-23T10:00:00Z", "failed")], "doc@v", workflow, since)).toBe("failed");
  expect(state([run("2026-11-23T10:00:00Z", "done")], "doc@v", workflow, since)).toBe("ended");
  expect(state([run("2026-11-23T10:00:00Z", "working", "doc@other"), run("2026-11-23T10:00:00Z", "working", "doc@v", "01a18493-0000-7000-8000-0000000000bb")], "doc@v", workflow, since)).toBeNull();
});
