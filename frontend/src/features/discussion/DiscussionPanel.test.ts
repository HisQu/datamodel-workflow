// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import DiscussionPanel from "./DiscussionPanel";

/** A discussion names its people as the server read them, members or not (W-08c). Fictional data only. */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: { name?: string }) => (values?.name === undefined ? key : `${key} ${values.name}`), i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../projects/projectContext", () => ({ useProjects: () => ({}), chosenProjectPermits: () => false }));
vi.mock("../threads/data/useMemberNames", () => ({
  useMemberNames: () => ({ members: [], currentUserId: "admin-1", nameOf: (userId: string) => (userId === "admin-1" ? "you" : `unknown ${userId}`) }),
}));
vi.mock("../../api/content/discussionsApi", () => ({
  getDiscussion: vi.fn().mockResolvedValue({
    comments: [],
    issues: [{ issueId: "issue-1", subject: { kind: "collection_version", value: "dmw@v1" }, title: "Start stays grey", state: "open", revision: 1, openedBy: "reporter-1", openedAt: "2026-10-29T01:00:00Z" }],
    names: new Map([["reporter-1", "Bo Fictional"]]),
  }),
  addComment: vi.fn(),
  changeIssue: vi.fn(),
  openIssue: vi.fn(),
}));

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

it("names a reporter who is no member of the project by the name the discussion carries", async () => {
  await act(async () => {
    root.render(createElement(DiscussionPanel, { projectId: "dmw-project", subject: { kind: "collection_version", value: "dmw@v1" } }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  expect(host.textContent).toContain("discussion.openedBy Bo Fictional");
  expect(host.textContent).not.toContain("unknown reporter-1");
});
