// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import ImportRunStatus from "./ImportRunStatus";

// A Cloud source whose first fetch has not arrived: its branch has no commit yet.
vi.mock("../connections/sourceConnectionsApi", () => ({
  listSourceConnections: vi.fn(() => Promise.resolve([{
    connection: { connectionId: "connection", sourceId: "source", sourceName: "letters", sourceRemote: null, corpusId: "corpus", branch: "main", host: "user", policy: "automatic", upstream: null, upstreamAt: null, imported: null, importedAt: null, requests: [] },
    thread: null,
  }])),
}));

let host: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});

afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); vi.useRealTimers();
});

// Spec: a first fetch whose answer never arrived is watched for a stated time; then the form says so and gives no reason.
it("says when nothing arrived within the time it waits for a fetch", async () => {
  vi.useFakeTimers();
  await act(async () => { root.render(createElement(ImportRunStatus, { projectId: "project", sourceId: "source", commit: null, patienceMinutes: 15 })); await vi.advanceTimersByTimeAsync(0); });
  await act(async () => { await vi.advanceTimersByTimeAsync(14 * 60_000); });
  expect(host.textContent).toBe("Waiting for the repository to arrive…");

  await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });

  expect(host.textContent).toBe("Nothing has arrived within 15 minutes. Source connections show it once it does.");
});
