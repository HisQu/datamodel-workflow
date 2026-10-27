import { createElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it, vi } from "vitest";
import { openProjectContent } from "../../../api/content/workflowsApi";
import { startThread } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import StartThreadDialog from "./StartThreadDialog";

const state = vi.hoisted(() => ({
  loads: 0,
  submitButton: null as (() => void) | null,
  pending: null as Promise<void> | null,
  workflows: [] as { reference: string; name: string; description: string; stepCount: number }[],
  /** A new project: no model version, so no Workflow listing. */
  noContent: false,
}));
vi.mock("./EntriesSection", () => ({ default: ({ entries }: { entries: { label: string; segmentPath?: string }[] }) => createElement("div", null, entries.map((entry) => `${entry.label} ${entry.segmentPath ?? ""}`).join(", ")) }));
vi.mock("react-dom", () => ({ createPortal: (node: ReactNode) => node }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "project" }) }));
vi.mock("../../sources/corpus/corpusSelectionContext", () => ({ useCorpusSelection: () => ({ selectedCorpus: { name: "Plays", latestVersion: { collectionId: "corpus", commit: "commit" } } }) }));
vi.mock("../../../shared/loading/useLoad", () => ({ useLoad: () => ({
  state: { status: "loaded", value: state.loads++ === 0 ? (state.noContent ? [] : [{ commit: "content", committedAt: "2026-10-20T12:00:00Z", message: "Version" }]) : (state.noContent ? null : { version: "project@content", workflows: state.workflows }) },
}) }));
vi.mock("../../../api/content/workflowsApi", () => ({ openProjectContent: vi.fn().mockResolvedValue("project@first") }));
vi.mock("../../../shared/state/useSubmission", () => ({ useSubmission: () => ({ state: { status: "idle" }, submit: (action: () => Promise<void>) => { state.pending = action(); } }) }));
vi.mock("../../../api/threads/threadsApi", () => ({ newClientKey: () => "request", startThread: vi.fn().mockResolvedValue({ threadId: "thread" }) }));
vi.mock("../data/threadListEvents", () => ({ notifyThreadListChanged: vi.fn() }));
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ open: vi.fn() }) }));
// Versions without labels: the options keep their commit text (ADR-0033 labels are their own tests).
vi.mock("../../versions/labels/useVersionLabels", () => ({ useVersionLabels: () => ({ status: "loading" }), labelOf: () => null }));
vi.mock("../../../ui/buttons/AppButton", () => ({ default: ({ children, variant, onClick }: { children: ReactNode; variant: string; onClick: () => void }) => {
  if (variant === "primary") state.submitButton = onClick;
  return createElement("button", null, children);
} }));

beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("document", { body: {} });
  state.loads = 0;
  state.submitButton = null;
  state.pending = null;
  state.workflows = [];
  state.noContent = false;
  vi.clearAllMocks();
});

it.each([undefined, "act.1/scene.2"])("starts the dialog's pinned subject %s", async (segmentPath) => {
  const markup = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(StartThreadDialog, {
    subject: { document: { documentId: "play", version: "old-blob" }, label: "Hamlet", segmentPath },
    onClose: vi.fn(),
  })));
  expect(markup).toContain("Hamlet");
  if (segmentPath !== undefined) expect(markup).toContain(segmentPath);
  expect(state.submitButton).not.toBeNull();
  state.submitButton?.();
  await state.pending;
  expect(startThread).toHaveBeenCalledWith(expect.objectContaining({
    bindings: { content_version: "project@content", corpus_version: "corpus@commit", subject: `play@old-blob${segmentPath === undefined ? "" : `#${segmentPath}`}` },
  }));
});

const MODELLING = { reference: "workflow@listed", name: "Modelling mode", description: "", stepCount: 3 };

it.each([
  ["listed at the model version", "workflow@listed", "workflow@listed"],
  ["not listed there", "workflow@other", null],
])("preselects a Workflow %s, else starts a free Thread", async (_case, preset, started) => {
  state.workflows = [MODELLING];
  renderToStaticMarkup(createElement(MemoryRouter, null, createElement(StartThreadDialog, { subject: null, workflow: preset, onClose: vi.fn() })));
  state.submitButton?.();
  await state.pending;
  expect(startThread).toHaveBeenCalledWith(expect.objectContaining({
    workflow: started,
    title: started === null ? "New Thread" : "Modelling mode",
  }));
});

it("offers a free conversation in a new project, says how to get Workflows, and opens the content on start", async () => {
  state.noContent = true;
  const markup = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(StartThreadDialog, { subject: null, onClose: vi.fn() })));
  expect(markup).toContain("No Workflow");
  expect(markup).toContain("No Workflows yet");
  expect(markup).toContain('href="/workflows"');
  expect(markup).not.toContain("Not found");
  state.submitButton?.();
  await state.pending;
  expect(openProjectContent).toHaveBeenCalledWith("project");
  expect(startThread).toHaveBeenCalledWith(expect.objectContaining({ workflow: null, bindings: expect.objectContaining({ content_version: "project@first" }) as unknown }));
});
