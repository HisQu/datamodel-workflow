// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listIssues } from "../../api/content/discussionsApi";
import ProjectIssuesPage from "./ProjectIssuesPage";

/** The chosen project's issues, each subject once in the one DiscussionPanel (W-08b). Fictional data only. */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "dmw-project" }) }));
vi.mock("../../api/content/discussionsApi", () => ({ listIssues: vi.fn() }));
vi.mock("./DiscussionPanel", () => ({
  default: ({ projectId, subject, onChanged }: { projectId: string; subject: { kind: string; value: string }; onChanged: () => void }) =>
    createElement("div", null,
      createElement("p", { "data-panel": "" }, `${projectId} ${subject.kind} ${subject.value}`),
      createElement("input", { "aria-label": `draft ${subject.value}` }),
      createElement("button", { type: "button", onClick: onChanged }, `change ${subject.value}`)),
}));

const issue = (issueId: string, version: string) => ({
  issueId, subject: { kind: "collection_version", value: version }, title: issueId, state: "open", revision: 1, openedBy: "u", openedAt: "2026-10-29T01:00:00Z", images: [],
});

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
});

async function show() {
  await act(async () => { root.render(createElement(ProjectIssuesPage)); await Promise.resolve(); });
  await act(async () => { await Promise.resolve(); });
}

it("opens each subject of the project's issues once, the newest first", async () => {
  vi.mocked(listIssues).mockResolvedValue([issue("first", "dmw@v1"), issue("second", "dmw@v2"), issue("third", "dmw@v2")] as never);
  await show();
  expect(listIssues).toHaveBeenCalledWith("dmw-project", expect.anything());
  expect([...host.querySelectorAll("[data-panel]")].map((panel) => panel.textContent)).toEqual([
    "dmw-project collection_version dmw@v2",
    "dmw-project collection_version dmw@v1",
  ]);
});

it("says when the project has no issues", async () => {
  vi.mocked(listIssues).mockResolvedValue([]);
  await show();
  expect(host.textContent).toContain("discussion.noIssues");
});

it("keeps a reply being written in one panel when an issue changes in another (Sol W-08b S1)", async () => {
  vi.mocked(listIssues).mockResolvedValue([issue("first", "dmw@v1"), issue("second", "dmw@v2")] as never);
  await show();
  const draft = host.querySelector<HTMLInputElement>('input[aria-label="draft dmw@v1"]');
  if (draft === null) throw new Error("no draft field");
  draft.value = "Unsent fictional reply";
  await act(async () => {
    [...host.querySelectorAll("button")].find((button) => button.textContent === "change dmw@v2")?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(host.querySelector<HTMLInputElement>('input[aria-label="draft dmw@v1"]')?.value).toBe("Unsent fictional reply");
  expect(listIssues).toHaveBeenCalledTimes(2);
});
