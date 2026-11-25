// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../../i18n";
import type { WorkflowSummary } from "../../api/content/workflowsApi";
import type { RecordedResult } from "../../api/knowledgeData/regestApi";
import type { HtmlPage } from "../../api/threads/htmlPagesApi";
import type { ThreadOverview } from "../../api/threads/threadDecoders";
import { readStartAutomaticHost } from "../../api/threads/threadHostingApi";
import { readThread } from "../../api/threads/threadsApi";
import { runOnOwnConnector, startPresentation } from "../threads";
import DocumentPresentation from "./DocumentPresentation";
import type { Presentation } from "./presentationWorkflow";

vi.mock("../threads", async (original) => ({ ...await original(), startPresentation: vi.fn(), runOnOwnConnector: vi.fn(), useLiveThread: () => undefined }));
vi.mock("../../api/threads/threadHostingApi", async (original) => ({ ...await original(), readStartAutomaticHost: vi.fn() }));
vi.mock("../../api/threads/threadsApi", async (original) => ({ ...await original(), readThread: vi.fn() }));
vi.mock("../../shell/workspace", () => ({ WorkspaceLink: ({ children }: { children: ReactNode }) => createElement("a", null, children), useWorkspace: () => ({ open: vi.fn() }) }));
vi.mock("../../theme/themeContext", () => ({ useTheme: () => ({ theme: "light" }) }));

// Spec: IM-DOCUMENTS "There by default": a due render starts under its due state's key and the part follows the one
// Run the start returned; whatever stops it is said, with Try again where a start can be repeated.
const ITEM = "01a18493-0000-7000-8000-0000000000aa";
const SHOWN = `01a18493-0000-7000-8000-0000000000d0@${"d".repeat(40)}`;
const OLD_PAGE = { threadId: "page-thread", entryNumber: 3, title: "Page", contentVersion: "content@v", workflow: `${ITEM}@${"9".repeat(40)}`, subject: SHOWN, recordedAt: "2026-11-01T10:00:00Z" } as HtmlPage;
const presentation = (page: HtmlPage | null, readAt = 0): Presentation => ({ workflow: { reference: `${ITEM}@${"e".repeat(40)}` } as WorkflowSummary, contentVersion: "content@v", readAt, page });
const accepted = (at: string) => [{ source: "thread#4", model: "m@c", accepted: true, acceptedAt: at, statements: [] }] as RecordedResult[];
const STARTED = { threadId: "new-thread", lastEntryNumber: 1 } as Awaited<ReturnType<typeof startPresentation>>;
const REPLACEMENT = { threadId: "replacement", lastEntryNumber: 1 } as Awaited<ReturnType<typeof startPresentation>>;
const runIn = (status: string, threadId = "new-thread") => ({ threadId, lastEntryNumber: 2, projection: { display_status: status, open_human_step: null } }) as unknown as ThreadOverview;
const startKeys = () => vi.mocked(startPresentation).mock.calls.map(([, , key]) => key);
const dueKey = (at: string) => `due.${ITEM}.${String(Date.parse(at))}`;
const AT = "2026-11-05T12:00:00Z";

let host: HTMLDivElement;
let root: Root;
const onRendered = vi.fn();
async function render(shownPresentation = presentation(null), results = accepted(AT)) {
  await act(async () => {
    root.render(createElement(DocumentPresentation, { projectId: "project", shown: SHOWN, presentation: shownPresentation, results, mayRender: true, onRendered, ownView: createElement("p", null, "own view") }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
}
const button = (text: string) => [...host.querySelectorAll("button")].find((each) => each.textContent === text);
const click = async (text: string) => { await act(async () => { button(text)?.click(); await Promise.resolve(); await Promise.resolve(); }); };
const remount = () => { act(() => { root.unmount(); }); root = createRoot(host); };

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  window.localStorage.clear();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  vi.mocked(startPresentation).mockReset().mockResolvedValue(STARTED);
  vi.mocked(runOnOwnConnector).mockReset().mockResolvedValue(true);
  vi.mocked(readStartAutomaticHost).mockResolvedValue({ connectorId: "connector", route: null, settings: null, lastEntryNumber: null });
  vi.mocked(readThread).mockReset().mockResolvedValue(runIn("working"));
  onRendered.mockReset();
});
afterEach(() => { act(() => { root.unmount(); }); host.remove(); });

it("shows why a start was refused, and Try again sends the same key", async () => {
  vi.mocked(startPresentation).mockRejectedValueOnce(new Error("refused"));
  await render();
  expect(host.querySelector("[role='alert']")).not.toBeNull();
  await click("Try again");
  expect(startKeys()).toEqual([dueKey(AT), dueKey(AT)]);
});

it("keeps the refused request's own key for Try again while an earlier Run is followed", async () => {
  await render();
  vi.mocked(startPresentation).mockRejectedValueOnce(new Error("refused"));
  await render(presentation(null), accepted("2026-11-20T12:00:00Z"));
  await click("Try again");
  expect(startKeys()).toEqual([dueKey(AT), dueKey("2026-11-20T12:00:00Z"), dueKey("2026-11-20T12:00:00Z")]);
});

it("shows a failed Run with Try again, which starts one replacement under its own key", async () => {
  vi.mocked(startPresentation).mockImplementation((_project, _shown, key) => Promise.resolve(key.startsWith("retry.") ? REPLACEMENT : STARTED));
  vi.mocked(readThread).mockImplementation((id) => Promise.resolve(id === "new-thread" ? runIn("failed") : runIn("working", id)));
  await render();
  await click("Try again");
  expect(startKeys()).toEqual([dueKey(AT), "retry.new-thread"]);
});

it("follows a failed Run's replacement again after a remount, under the same keys", async () => {
  vi.mocked(startPresentation).mockImplementation((_project, _shown, key) => Promise.resolve(key.startsWith("retry.") ? REPLACEMENT : STARTED));
  vi.mocked(readThread).mockImplementation((id) => Promise.resolve(id === "new-thread" ? runIn("failed") : runIn("working", id)));
  await render();
  await click("Try again");
  remount();
  vi.mocked(readThread).mockClear();
  await render();
  expect(startKeys()).toEqual([dueKey(AT), "retry.new-thread", dueKey(AT), "retry.new-thread"]);
  expect(vi.mocked(readThread).mock.calls.map(([id]) => id)).toContain("replacement");
  expect(button("Try again")).toBeUndefined();
});

it("says when its Run can't be read, and when it was saved for a connector choice", async () => {
  vi.mocked(readThread).mockRejectedValue(new Error("unreadable"));
  await render();
  expect(host.querySelector("[role='alert']")).not.toBeNull();
  remount();
  vi.mocked(readThread).mockResolvedValue(runIn("working"));
  vi.mocked(runOnOwnConnector).mockResolvedValue(false);
  await render();
  expect(host.textContent).toContain("Saved; open its Run to choose where it runs.");
});

it("says its Run ended without a page only once the page was read again after it ended", async () => {
  vi.mocked(readThread).mockResolvedValue(runIn("done"));
  await render();
  expect(onRendered).toHaveBeenCalled();
  expect(host.textContent).not.toContain("The Run ended without a page.");
  await render(presentation(null, Number.MAX_SAFE_INTEGER));
  expect(host.textContent).toContain("The Run ended without a page.");
});

it("says why when hosting would ask where to run it, and starts nothing, also over an older page", async () => {
  vi.mocked(readStartAutomaticHost).mockResolvedValue(null);
  await render(presentation(OLD_PAGE));
  expect(vi.mocked(startPresentation)).not.toHaveBeenCalled();
  expect(host.textContent).toContain("Choose a connector or route to render the page.");
  expect(host.querySelector("iframe")).not.toBeNull();
});
