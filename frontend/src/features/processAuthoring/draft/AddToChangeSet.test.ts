// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement, createRef } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it, vi } from "vitest";
import { commitToChangeSet } from "../../changeSets/changeSetChoice";
import AddToChangeSet from "./AddToChangeSet";
import { answeringStep, ChangeSetStepContext } from "./changeSetStep";
import type { DraftSaveHandle } from "./draftGuardContext";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
vi.mock("../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "fictional-change-set" }) }));
vi.mock("../../../api/content/reviewsApi", () => ({ getReview: vi.fn().mockResolvedValue({ reviewSubject: { threadId: "thread-1" } }) }));

it("uses the same change set when a previously saved form is saved again", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const onAdded = vi.fn();
  const router = createMemoryRouter([{ path: "/", element: createElement(AddToChangeSet, {
    ref: saver, projectId: "fictional-project", defaultTitle: "Fictional draft", commits: () => [], blockedBy: null, onAdded,
  }) }]);
  try {
    await act(async () => { await Promise.resolve(); root.render(withWorkspace(createElement(RouterProvider, { router }), router)); });
    await act(async () => { expect(await saver.current?.save()).toBe(true); });
    await act(async () => { expect(await saver.current?.save()).toBe(true); });
    expect(vi.mocked(commitToChangeSet).mock.calls.map((call) => call[1])).toEqual([
      { kind: "new", title: "Fictional draft" },
      { kind: "existing", changeSetId: "fictional-change-set" },
    ]);
    expect(onAdded).toHaveBeenCalledTimes(2);
  } finally {
    await act(async () => { await Promise.resolve(); root.unmount(); });
    vi.unstubAllGlobals();
  }
});

// Spec: ADR-0031 D2: the second save must reach the step's refusal after reusing the saved change set.
it("answers the Thread step it is shown in with the change set it saved, and fails the save if the step refuses (ADR-0031 D2)", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(commitToChangeSet).mockClear();
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const answer = vi.fn().mockResolvedValueOnce("thread-1").mockRejectedValueOnce(new Error("refused"));
  const form = createElement(AddToChangeSet, { ref: saver, projectId: "fictional-project", defaultTitle: "Fictional edit", commits: () => [], blockedBy: null, onAdded: vi.fn() });
  const router = createMemoryRouter([{ path: "/", element: createElement(ChangeSetStepContext.Provider, { value: answeringStep(answer, "thread-1") }, form) }]);
  try {
    await act(async () => { await Promise.resolve(); root.render(withWorkspace(createElement(RouterProvider, { router }), router)); });
    await act(async () => { expect(await saver.current?.save()).toBe(true); });
    expect(answer).toHaveBeenCalledExactlyOnceWith("fictional-change-set");
    expect(container.textContent).toContain("authoring.changeSet.reviewedHere");
    await act(async () => { expect(await saver.current?.save()).toBe(false); });
    expect(answer.mock.calls).toEqual([["fictional-change-set"], ["fictional-change-set"]]);
    expect(vi.mocked(commitToChangeSet).mock.calls.map((call) => call[1])).toEqual([
      { kind: "new", title: "Fictional edit" },
      { kind: "existing", changeSetId: "fictional-change-set" },
    ]);
  } finally {
    await act(async () => { await Promise.resolve(); root.unmount(); });
    vi.unstubAllGlobals();
  }
});

it("says there was nothing to change and opens no change set when the draft matches the latest version", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(commitToChangeSet).mockClear();
  vi.mocked(commitToChangeSet).mockResolvedValueOnce({ kind: "nothingToChange" });
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const onSaved = vi.fn();
  const onAdded = vi.fn();
  const answer = vi.fn();
  const form = createElement(AddToChangeSet, { ref: saver, projectId: "fictional-project", defaultTitle: "Fictional edit", commits: () => [], blockedBy: null, onSaved, onAdded });
  const router = createMemoryRouter([{ path: "/", element: createElement(ChangeSetStepContext.Provider, { value: answeringStep(answer, null) }, form) }]);
  try {
    await act(async () => { await Promise.resolve(); root.render(withWorkspace(createElement(RouterProvider, { router }), router)); });
    await act(async () => { expect(await saver.current?.save()).toBe(true); });
    expect(container.textContent).toContain("authoring.changeSet.nothingToChange");
    expect(container.textContent).not.toContain("authoring.changeSet.added");
    // The draft is saved: what it holds is the latest version's, so it is no longer unsaved.
    expect(onSaved).toHaveBeenCalledTimes(1);
    expect(onAdded).not.toHaveBeenCalled();
    expect(answer).not.toHaveBeenCalled();
    // Nothing opened, so the next save still proposes a new change set.
    await act(async () => { expect(await saver.current?.save()).toBe(true); });
    expect(vi.mocked(commitToChangeSet).mock.calls.map((call) => call[1])).toEqual([
      { kind: "new", title: "Fictional edit" },
      { kind: "new", title: "Fictional edit" },
    ]);
  } finally {
    await act(async () => { await Promise.resolve(); root.unmount(); });
    vi.unstubAllGlobals();
  }
});
