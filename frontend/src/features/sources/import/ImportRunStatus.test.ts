// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import {
  listSourceConnections,
  readUpdateRun,
  type ConnectionStatusView,
  type SourceConnection,
} from "../connections/sourceConnectionsApi";
import ImportRunStatus from "./ImportRunStatus";

const connection: SourceConnection = {
  connectionId: "connection",
  sourceId: "source",
  sourceName: "letters",
  sourceRemote: null,
  corpusId: "corpus",
  branch: "main",
  host: "user",
  policy: "automatic",
  upstream: null,
  upstreamAt: null,
  imported: null,
  importedAt: null,
  requests: [],
  state: "up_to_date",
};
// The fetch arrived and its import Run started.
const started: ConnectionStatusView[] = [
  {
    connection: {
      ...connection,
      upstream: "c".repeat(40),
      requests: [{ newCommit: "c".repeat(40), state: "started", thread: "thread-1" }],
      state: "update_running",
    },
    thread: { status: "working", threadState: "live", connectorOnline: true },
    runCheck: "readable",
  },
];
/** The same started import, whose Run gave this person `runCheck`. */
const unread = (runCheck: "unavailable" | "failed"): ConnectionStatusView[] =>
  started.map((view) => ({ ...view, thread: null, runCheck }));

// A Cloud source whose first fetch has not arrived: its branch has no commit yet.
vi.mock("../connections/sourceConnectionsApi", () => ({ listSourceConnections: vi.fn(), readUpdateRun: vi.fn() }));

let host: HTMLDivElement;
let root: Root;

function setVisibility(visibility: DocumentVisibilityState) {
  Object.defineProperty(document, "visibilityState", { value: visibility, configurable: true });
}
async function renderWatching(
  onStarted: ((threadId: string) => void) | undefined = vi.fn(),
  firstFetch: "asked" | "unanswered" = "unanswered",
  commit: string | null = null,
) {
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(ImportRunStatus, {
            projectId: "project",
            sourceId: "source",
            connectionId: "connection",
            commit,
            onStarted,
            firstFetch,
            patienceMinutes: 15,
          }),
        ),
      ),
    );
    await vi.advanceTimersByTimeAsync(0);
  });
}
async function wait(milliseconds: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(milliseconds);
  });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.useFakeTimers();
  vi.mocked(listSourceConnections)
    .mockReset()
    .mockResolvedValue([{ connection, thread: null }]);
  setVisibility("visible");
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  host.remove();
  vi.useRealTimers();
  setVisibility("visible");
});

// Spec: a first fetch whose answer never arrived is watched for a stated time; then the form says so and gives no reason.
it("says when nothing arrived within the time it waits for a fetch", async () => {
  await renderWatching();
  await wait(14 * 60_000);
  expect(host.textContent).toBe("Waiting for the repository to arrive…");

  await wait(60_000);

  expect(host.textContent).toBe("Nothing has arrived within 15 minutes. Source connections show it once it does.");
});

// Spec: only a read made after the deadline ends the wait; a page hidden meanwhile reads again and finds the Run.
it("ends the wait only on a fresh read, so a hidden page still finds the Run", async () => {
  const onStarted = vi.fn();
  await renderWatching(onStarted);
  setVisibility("hidden");
  await wait(16 * 60_000);
  expect(host.textContent).toBe("Waiting for the repository to arrive…");

  vi.mocked(listSourceConnections).mockResolvedValue(started);
  setVisibility("visible");
  await wait(3000);

  expect(onStarted).toHaveBeenCalledWith("thread-1");
});

// Spec: the connection that lost the update's answer may still be down at the first read; the form reads again.
it("keeps reading after a failed read and hands over to the Run", async () => {
  vi.mocked(listSourceConnections)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockResolvedValue(started);
  const onStarted = vi.fn();
  await renderWatching(onStarted);

  await wait(3000);

  expect(onStarted).toHaveBeenCalledWith("thread-1");
});

// Spec: while the server fetches, the form waits for it and never calls the fetch overdue.
it("waits for the server's fetch past the time it waits for an unanswered ask", async () => {
  vi.mocked(listSourceConnections).mockResolvedValue([
    { connection: { ...connection, state: "fetching" }, thread: null },
  ]);
  await renderWatching(vi.fn(), "unanswered");

  await wait(16 * 60_000);

  expect(host.textContent).toBe("Waiting for the repository to arrive…");
});

// Spec: a fetch that ended says what happened: its real reason, or that the branch has no commit yet.
it.each([
  [
    { state: "fetch_failed", fetchFailure: "stalled" } as const,
    "The fetch failed. The repository’s host stopped sending data. Update now tries again.",
  ],
  [
    { state: "up_to_date" } as const,
    "The fetch found no commits on this branch yet. Once it has one, Update now under Source connections imports it.",
  ],
])("says how the server's fetch ended", async (served, text) => {
  vi.mocked(listSourceConnections).mockResolvedValue([{ connection: { ...connection, ...served }, thread: null }]);
  await renderWatching(vi.fn(), "asked");

  expect(host.textContent).toBe(text);
});

// Spec: an import's receipt turns into its Run only on the first word on that Run (WA-12); a Run this person can't open
// leaves them on the receipt, which says so in place of the line that links it.
it("stays on the receipt of an import whose Run can't be opened, also once access is given", async () => {
  vi.mocked(listSourceConnections).mockResolvedValue(unread("unavailable"));
  const onStarted = vi.fn();
  await renderWatching(onStarted);
  expect(host.textContent).toBe("Import Run unavailable");
  expect(host.querySelector("a")).toBeNull();

  vi.mocked(listSourceConnections).mockResolvedValue(started);
  await i18n.changeLanguage("de"); // reads the list again
  await wait(0);

  expect(host.querySelector("a")?.getAttribute("href")).toBe("/threads/thread-1");
  expect(onStarted).not.toHaveBeenCalled();
});

it("links the Run whose check got no answer, and opens it by itself neither now nor later", async () => {
  vi.mocked(listSourceConnections).mockResolvedValue(unread("failed"));
  const onStarted = vi.fn();
  await renderWatching(onStarted);
  expect(host.textContent).toBe("The import runs as a Run of the import process schema. Open the Run · Update started");

  vi.mocked(listSourceConnections).mockResolvedValue(started);
  await i18n.changeLanguage("de");
  await wait(0);

  expect(onStarted).not.toHaveBeenCalled();
});

// Spec: only a start hands over: a failed request names an old Run, and a wait that ended hands nothing over later.
it("opens nothing for a request that failed, also when it is asked again and starts", async () => {
  const [view] = started;
  if (view === undefined) throw new Error("no started import");
  const requests = view.connection.requests.map((request) => ({ ...request, state: "failed" as const }));
  const connection = { ...view.connection, requests, state: "update_failed" as const };
  vi.mocked(listSourceConnections).mockResolvedValue([{ connection, thread: null }]);
  vi.mocked(readUpdateRun).mockResolvedValue({ threadId: "thread-1", thread: null, check: "unavailable" });
  const onStarted = vi.fn();
  await renderWatching(onStarted);
  expect(host.textContent).toBe("Import Run unavailable");

  vi.mocked(listSourceConnections).mockResolvedValue(started);
  await i18n.changeLanguage("de");
  await wait(0);

  expect(onStarted).not.toHaveBeenCalled();
});

// Spec: a source feeds each corpus through a connection of its own: the receipt follows the one its import made.
it("hands over the Run of its own connection, not of another corpus's on the same source", async () => {
  const [own] = started;
  if (own === undefined) throw new Error("no started import");
  const requests = own.connection.requests.map((request) => ({ ...request, thread: "thread-elsewhere" }));
  const other = { ...own, connection: { ...own.connection, connectionId: "another", corpusId: "another", requests } };
  vi.mocked(listSourceConnections).mockResolvedValue([other, own]);
  const onStarted = vi.fn();
  await renderWatching(onStarted);

  expect(onStarted.mock.calls).toEqual([["thread-1"]]);
});

// Spec: P-B: no way is offered before it is known to lead somewhere: the Run is linked once its check has answered.
it("links the Run of an older commit only once that Run was read", async () => {
  const [view] = started;
  if (view === undefined) throw new Error("no started import");
  vi.mocked(listSourceConnections).mockResolvedValue([
    { ...view, connection: { ...view.connection, upstream: "d".repeat(40) } },
  ]);
  let answer: (read: Awaited<ReturnType<typeof readUpdateRun>>) => void = () => undefined;
  vi.mocked(readUpdateRun).mockReturnValue(new Promise((resolve) => (answer = resolve)));
  await renderWatching(vi.fn(), "unanswered", "c".repeat(40));
  expect(host.textContent).toBe("Starting the import Run…");
  expect(host.querySelector("a")).toBeNull();

  answer({ threadId: "thread-1", thread: null, check: "failed" });
  await wait(0);
  expect(host.querySelector("a")?.getAttribute("href")).toBe("/threads/thread-1");
});
