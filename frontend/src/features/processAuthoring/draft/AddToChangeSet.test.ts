// @vitest-environment happy-dom
import { act, createElement, createRef } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it, vi } from "vitest";
import { commitToChangeSet } from "../../changeSets/changeSetChoice";
import AddToChangeSet from "./AddToChangeSet";
import type { DraftSaveHandle } from "./draftGuardContext";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../changeSets/ChangeSetPicker", () => ({ default: () => null }));
vi.mock("../../changeSets/changeSetChoice", () => ({ commitToChangeSet: vi.fn().mockResolvedValue("fictional-change-set") }));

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
    await act(async () => { await Promise.resolve(); root.render(createElement(RouterProvider, { router })); });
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
