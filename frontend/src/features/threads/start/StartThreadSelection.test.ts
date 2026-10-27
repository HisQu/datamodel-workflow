// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { startThread } from "../../../api/threads/threadsApi";
import StartThreadDialog, { type ThreadSubject } from "./StartThreadDialog";
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../sources/corpus/corpusSelectionContext", () => ({ useCorpusSelection: () => ({ selectedCorpus: { name: "Fictional", latestVersion: { collectionId: "corpus", commit: "commit" } } }) }));
vi.mock("../../../api/content/workflowsApi", () => ({
  listContentVersions: vi.fn().mockResolvedValue([{ commit: "model", committedAt: "2026-10-21T12:00:00Z", message: "Model" }]),
  listWorkflows: vi.fn().mockResolvedValue({ version: "project@model", workflows: [] }),
}));
vi.mock("../../../api/threads/threadsApi", () => ({ newClientKey: () => "request", startThread: vi.fn().mockResolvedValue({ threadId: "thread" }) }));
vi.mock("./EntriesSection", () => ({ default: ({ onChange }: { onChange: (entries: ThreadSubject[]) => void }) => createElement("button", { onClick: () => { onChange(["a", "b", "c"].map((id) => ({ document: { documentId: id, version: "v1" }, label: id }))); } }, "Pick three") }));
vi.mock("../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));
const workspaceOpen = vi.hoisted(() => vi.fn());
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ open: workspaceOpen }) }));

it("updates the subtitle and suggested title and starts all selected entries", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    await act(async () => { await Promise.resolve(); root.render(createElement(MemoryRouter, null, createElement(StartThreadDialog, { subject: { document: { documentId: "a", version: "v1" }, label: "Alpha" }, onClose: vi.fn() }))); });
    const pick = [...document.querySelectorAll("button")].find((button) => button.textContent === "Pick three");
    expect(pick).toBeDefined();
    await act(async () => { await Promise.resolve(); pick?.click(); });
    expect(document.body.textContent).toContain("On 3 entries");
    expect(document.querySelector("input[placeholder]")?.getAttribute("placeholder")).toBe("New Thread on 3 entries");
    const start = [...document.querySelectorAll("button")].find((button) => button.textContent === "Start");
    await act(async () => { await Promise.resolve(); start?.click(); });
    expect(startThread).toHaveBeenCalledWith(expect.objectContaining({ title: "New Thread on 3 entries", bindings: { content_version: "project@model", corpus_version: "corpus@commit", subject: "a@v1", selection: ["a@v1", "b@v1", "c@v1"] } }));
    // On a document, the new Thread opens beside it (F31, WA-10).
    expect(workspaceOpen).toHaveBeenCalledWith("/threads/thread", { placement: "beside" });
  } finally { await act(async () => { await Promise.resolve(); root.unmount(); }); host.remove(); }
});
