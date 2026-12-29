// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement, createRef } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it, vi } from "vitest";
import type { AccessDecisions } from "../../../api/access/decisions";
import { inChosenProject } from "../../../projects/projectContextFixture";
import { commitToChangeSet } from "../../changeSets/changeSetChoice";
import type ChangeSetPicker from "../../changeSets/ChangeSetPicker";
import AddToChangeSet from "./AddToChangeSet";
import { UiErrorException } from "../../../errors/uiError";
import { answeringStep, ChangeSetStepContext, type ChangeSetStep } from "./changeSetStep";
import type { DraftSaveHandle } from "./draftGuardContext";

type PickerProps = Parameters<typeof ChangeSetPicker>[0];
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../changeSets/ChangeSetPicker", () => ({
  default: ({ choice, onChange, disabled }: PickerProps) => {
    const onClick = onChange.bind(null, { kind: "existing", changeSetId: "another" });
    return createElement("button", { title: "changeSetId" in choice ? choice.changeSetId : "", disabled, onClick });
  },
}));
vi.mock("../../changeSets/changeSetChoice", () => ({
  commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "fictional-change-set" }),
}));
vi.mock("../../../api/content/reviewsApi", () => ({
  getReview: vi.fn().mockResolvedValue({ reviewSubject: { threadId: "thread-1" } }),
}));

const PROPOSING: AccessDecisions = new Map([
  ["propose_change", { refusal: null, concern: null, remedy: null, projectId: "fictional-project" }],
]);

// Spec: IM-PROJECTS 24 Nov and GS-8: opening a change set and committing to one need `propose_change`; refused, Add says
// what is missing and nothing is sent, the draft guard's save included.
it("sends nothing and locks Add with what it needs where the project refuses proposing", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(commitToChangeSet).mockClear();
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const refused: AccessDecisions = new Map([
    [
      "propose_change",
      {
        refusal: "missing_permission",
        concern: "viewer",
        remedy: { needs: "propose", holders: [], deciders: [], canRequest: false },
        projectId: "fictional-project",
      },
    ],
  ]);
  const router = createMemoryRouter([
    {
      path: "/",
      element: createElement(AddToChangeSet, {
        ref: saver,
        projectId: "fictional-project",
        defaultTitle: "Fictional draft",
        commits: () => [],
        blockedBy: null,
      }),
    },
  ]);
  try {
    await act(async () => {
      await Promise.resolve();
      root.render(
        inChosenProject(withWorkspace(createElement(RouterProvider, { router }), router), "fictional-project", refused),
      );
    });
    const add = [...container.querySelectorAll("button")].find(
      (button) => button.textContent === "authoring.changeSet.add",
    );
    expect(add?.getAttribute("aria-disabled")).toBe("true");
    await act(async () => {
      expect(await saver.current?.save()).toBe(false);
    });
    expect(commitToChangeSet).not.toHaveBeenCalled();
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
});

it("uses the same change set when a previously saved form is saved again", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const onAdded = vi.fn();
  const router = createMemoryRouter([
    {
      path: "/",
      element: createElement(AddToChangeSet, {
        ref: saver,
        projectId: "fictional-project",
        defaultTitle: "Fictional draft",
        commits: () => [],
        blockedBy: null,
        onAdded,
      }),
    },
  ]);
  try {
    await act(async () => {
      await Promise.resolve();
      root.render(
        inChosenProject(
          withWorkspace(createElement(RouterProvider, { router }), router),
          "fictional-project",
          PROPOSING,
        ),
      );
    });
    await act(async () => {
      expect(await saver.current?.save()).toBe(true);
    });
    await act(async () => {
      expect(await saver.current?.save()).toBe(true);
    });
    expect(vi.mocked(commitToChangeSet).mock.calls.map((call) => call[1])).toEqual([
      { kind: "new", title: "Fictional draft" },
      { kind: "existing", changeSetId: "fictional-change-set" },
    ]);
    expect(onAdded).toHaveBeenCalledTimes(2);
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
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
  const form = createElement(AddToChangeSet, {
    ref: saver,
    projectId: "fictional-project",
    defaultTitle: "Fictional edit",
    commits: () => [],
    blockedBy: null,
    onAdded: vi.fn(),
  });
  const router = createMemoryRouter([
    {
      path: "/",
      element: createElement(ChangeSetStepContext.Provider, { value: answeringStep(answer, "thread-1") }, form),
    },
  ]);
  try {
    await act(async () => {
      await Promise.resolve();
      root.render(
        inChosenProject(
          withWorkspace(createElement(RouterProvider, { router }), router),
          "fictional-project",
          PROPOSING,
        ),
      );
    });
    await act(async () => {
      expect(await saver.current?.save()).toBe(true);
    });
    expect(answer).toHaveBeenCalledExactlyOnceWith("fictional-change-set");
    expect(container.textContent).toContain("authoring.changeSet.reviewedHere");
    await act(async () => {
      expect(await saver.current?.save()).toBe(false);
    });
    expect(answer.mock.calls).toEqual([["fictional-change-set"], ["fictional-change-set"]]);
    expect(vi.mocked(commitToChangeSet).mock.calls.map((call) => call[1])).toEqual([
      { kind: "new", title: "Fictional edit" },
      { kind: "existing", changeSetId: "fictional-change-set" },
    ]);
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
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
  const form = createElement(AddToChangeSet, {
    ref: saver,
    projectId: "fictional-project",
    defaultTitle: "Fictional edit",
    commits: () => [],
    blockedBy: null,
    onSaved,
    onAdded,
  });
  const router = createMemoryRouter([
    { path: "/", element: createElement(ChangeSetStepContext.Provider, { value: answeringStep(answer, null) }, form) },
  ]);
  try {
    await act(async () => {
      await Promise.resolve();
      root.render(
        inChosenProject(
          withWorkspace(createElement(RouterProvider, { router }), router),
          "fictional-project",
          PROPOSING,
        ),
      );
    });
    await act(async () => {
      expect(await saver.current?.save()).toBe(true);
    });
    expect(container.textContent).toContain("authoring.changeSet.nothingToChange");
    expect(container.textContent).not.toContain("authoring.changeSet.added");
    // The draft is saved: what it holds is the latest version's, so it is no longer unsaved.
    expect(onSaved).toHaveBeenCalledTimes(1);
    expect(onAdded).not.toHaveBeenCalled();
    expect(answer).not.toHaveBeenCalled();
    // Nothing opened, so the next save still proposes a new change set.
    await act(async () => {
      expect(await saver.current?.save()).toBe(true);
    });
    expect(vi.mocked(commitToChangeSet).mock.calls.map((call) => call[1])).toEqual([
      { kind: "new", title: "Fictional edit" },
      { kind: "new", title: "Fictional edit" },
    ]);
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
});

// Spec: content.md D-17: an editor opened on a change set's version saves into that change set, and a refused save
// leads to the version the change set holds, for the same change set: none is chosen while the save is being sent.
it("saves into the change set the edit was opened for, and leads on from a refusal there", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const details = { item_id: "item", based_on: "a", current_version: "item@b" };
  const problem = { code: "content_version_conflict", status: 409, title: "", detail: "", type: "", instance: "" };
  const refused = new UiErrorException({ kind: "problem", problem: { ...problem, requestId: "r", details } });
  let answer = (): void => undefined;
  const save = vi.fn<ChangeSetStep["save"]>((_project, _choice, _commits, own) => {
    if (own !== undefined) own.into = "change-set-1";
    if (save.mock.calls.length > 1) return Promise.reject(refused);
    return new Promise((_resolve, reject) => {
      answer = reject.bind(null, refused);
    });
  });
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const form = createElement(AddToChangeSet, {
    ref: saver,
    projectId: "fictional-project",
    defaultTitle: "Fictional edit",
    commits: () => [],
    blockedBy: null,
  });
  const step: ChangeSetStep = { shownIn: null, into: "change-set-1", save };
  const element = createElement(ChangeSetStepContext.Provider, { value: step }, form);
  const router = createMemoryRouter([{ path: "/", element }]);
  const page = withWorkspace(createElement(RouterProvider, { router }), router);
  await act(async () => {
    root.render(inChosenProject(page, "fictional-project", PROPOSING));
    await Promise.resolve();
  });
  let saved: Promise<boolean> | undefined;
  await act(async () => {
    saved = saver.current?.save();
    await Promise.resolve();
  });
  const picker = container.querySelector<HTMLButtonElement>("button[title]");
  expect(picker?.disabled).toBe(true);
  await act(async () => {
    answer();
    expect(await saved).toBe(false);
  });
  expect(picker?.disabled).toBe(false);
  expect(save.mock.calls[0]?.[1]).toEqual({ kind: "existing", changeSetId: "change-set-1" });
  expect(container.textContent).toContain("authoring.changeSet.held.open");
  // Another is chosen, and the step's own takes the save all the same: the picker names the one that refused.
  act(() => picker?.click());
  expect(picker?.title).toBe("another");
  await act(async () => {
    expect(await saver.current?.save()).toBe(false);
  });
  expect(picker?.title).toBe("change-set-1");
});

// Spec: ADR-0026 D3: an edit that joined a review is in its change set, whose review is the way on.
it("leads to the review a save joined, and tells the form its change set", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  const saver = createRef<DraftSaveHandle>();
  const onAdded = vi.fn();
  const props = {
    ref: saver,
    projectId: "fictional-project",
    defaultTitle: "Fictional edit",
    blockedBy: null,
    onAdded,
  };
  const form = createElement(AddToChangeSet, { ...props, commits: () => [] });
  const step: ChangeSetStep = { shownIn: null, save: () => Promise.resolve({ kind: "joined", changeSetId: "cs-a" }) };
  const element = createElement(ChangeSetStepContext.Provider, { value: step }, form);
  const router = createMemoryRouter([{ path: "/", element }]);
  const page = withWorkspace(createElement(RouterProvider, { router }), router);
  await act(async () => {
    root.render(inChosenProject(page, "fictional-project", PROPOSING));
    await Promise.resolve();
  });
  await act(async () => {
    expect(await saver.current?.save()).toBe(true);
  });
  expect(onAdded.mock.calls).toEqual([["cs-a"]]);
  expect([...container.querySelectorAll("a")].map((link) => link.getAttribute("href"))).toEqual(["/reviews/cs-a"]);
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});
