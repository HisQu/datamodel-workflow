// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getDiscussion } from "../../api/content/discussionsApi";
import DiscussionPanel from "./DiscussionPanel";

/** A discussion names its people as the server read them, members or not (W-08c). Fictional data only. */

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { name?: string }) => (values?.name === undefined ? key : `${key} ${values.name}`),
    i18n: { resolvedLanguage: "en" },
  }),
}));
const may = vi.hoisted(() => ({ comment: false }));
vi.mock("../../projects/projectContext", () => ({
  useProjects: () => ({}),
  chosenProjectDecision: () => ({
    refusal: may.comment ? null : "missing_permission",
    concern: may.comment ? null : "viewer",
    remedy: null,
    projectId: null,
  }),
}));
vi.mock("../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({
    members: [],
    currentUserId: "admin-1",
    nameOf: (userId: string) => (userId === "admin-1" ? "you" : `unknown ${userId}`),
  }),
}));
vi.mock("../../api/content/discussionsApi", () => ({
  getDiscussion: vi.fn().mockResolvedValue({
    comments: [],
    issues: [
      {
        issueId: "issue-1",
        subject: { kind: "collection_version", value: "dmw@v1" },
        title: "Start stays grey",
        state: "open",
        revision: 1,
        openedBy: "reporter-1",
        openedAt: "2026-10-29T01:00:00Z",
        images: ["image-1"],
      },
    ],
    names: new Map([["reporter-1", "Bo Fictional"]]),
  }),
  addComment: vi.fn(),
  changeIssue: vi.fn(),
  openIssue: vi.fn(),
  issueImageUrl: (issueId: string, imageId: string) => `/fictional/${issueId}/${imageId}`,
}));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  may.comment = false;
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
});

it("names a reporter who is no member of the project by the name the discussion carries", async () => {
  await act(async () => {
    root.render(
      createElement(DiscussionPanel, {
        projectId: "dmw-project",
        subject: { kind: "collection_version", value: "dmw@v1" },
      }),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  expect(host.textContent).toContain("discussion.openedBy Bo Fictional");
  expect(host.textContent).not.toContain("unknown reporter-1");
});

// Spec: F13, a problem report's pictures are seen by whoever reads the issue, small, and whole on request.
it("shows an issue's pictures, each opening at full size", async () => {
  await act(async () => {
    root.render(
      createElement(DiscussionPanel, {
        projectId: "dmw-project",
        subject: { kind: "collection_version", value: "dmw@v1" },
      }),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  const preview = host.querySelector<HTMLButtonElement>('button[aria-haspopup="dialog"]');
  expect(preview?.querySelector("img")?.getAttribute("src")).toBe("/fictional/issue-1/image-1");
  await act(async () => {
    preview?.click();
    await Promise.resolve();
  });
  expect(document.querySelector('[role="dialog"] img')?.getAttribute("src")).toBe("/fictional/issue-1/image-1");
});

async function showEmpty() {
  vi.mocked(getDiscussion).mockResolvedValueOnce({ comments: [], issues: [], names: new Map() });
  await act(async () => {
    root.render(
      createElement(DiscussionPanel, {
        projectId: "project",
        subject: { kind: "item", value: "item-1" },
        frame: (panel: unknown) =>
          createElement("section", null, createElement("h3", null, "frame title"), panel as never),
      }),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

it("hides an empty discussion, frame and all, from someone who can't comment (P-B, W-09d)", async () => {
  await showEmpty();
  expect(host.textContent).toBe("");
});

// Spec: F145 ("Empty sections go") and usability round 4 (P2, the review's Context panel): the way to comment, in its
// frame, without a "No comments yet." filler above it.
it("gives someone who may comment the way to comment, without a filler sentence", async () => {
  may.comment = true;
  await showEmpty();
  expect(host.textContent).toContain("frame title");
  expect(host.querySelector("textarea")).not.toBeNull();
  expect(host.textContent).not.toContain("discussion.empty");
});
