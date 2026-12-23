import { beforeEach, describe, expect, it, vi } from "vitest";
import type * as ReactModule from "react";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import { workflowDraft } from "../model/workflowDraft";
import { carriedItem, useCarriedItem } from "./useCarriedItem";

// One editor's hook state: its effect runs at once, its ref lives as long as the editor.
const observed = vi.hoisted(() => ({ cleanup: undefined as (() => void) | undefined, ref: { current: null } }));
vi.mock("react", async (original) => ({
  ...(await original<typeof ReactModule>()),
  useEffect: (effect: () => (() => void) | undefined) => {
    observed.cleanup = effect();
  },
  useRef: () => observed.ref,
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", () => ({ readAuthoredItem: vi.fn() }));
const REFERENCE = `fictional-step@${"a".repeat(40)}`;
const BASE: WorkflowContent = {
  kind: "workflow",
  name: "Fictional process",
  description: "",
  structure: { kind: "sequence" },
  steps: [],
  exports: {},
  derived_from: null,
};
beforeEach(() => {
  vi.mocked(readAuthoredItem).mockReset();
  observed.cleanup = undefined;
  observed.ref = { current: null };
});
describe("workflow item handoff", () => {
  it.each(["step", "workflow"] as const)(
    "carries the exact %s version into the editor's existing add operation",
    async (kind) => {
      vi.mocked(readAuthoredItem).mockResolvedValue({
        kind,
        reference: REFERENCE,
        itemId: "fictional-step",
        name: "Find people",
        content: null,
        madeBy: null,
        labelTexts: null,
      });
      const signal = new AbortController().signal;
      const item = await carriedItem(REFERENCE, "target", signal);
      expect(readAuthoredItem).toHaveBeenCalledWith(REFERENCE, signal);
      if (item === null) throw new Error("Missing handoff");
      const draft = workflowDraft(BASE, {
        type: "add",
        use: { kind: item.kind, reference: item.reference },
        role: "main",
        name: item.name,
      });
      expect(draft.steps).toHaveLength(1);
      expect(draft.steps[0]).toMatchObject({ [kind === "step" ? "step" : "workflow"]: REFERENCE });
      expect(BASE.steps).toEqual([]);
    },
  );
  it("refuses floating references, self-nesting and unsupported item kinds", async () => {
    const signal = new AbortController().signal;
    expect(await carriedItem("floating-id", "target", signal)).toBeNull();
    expect(readAuthoredItem).not.toHaveBeenCalled();
    vi.mocked(readAuthoredItem).mockResolvedValue({
      kind: "workflow",
      reference: REFERENCE,
      itemId: "target",
      name: "Self",
      content: null,
      madeBy: null,
      labelTexts: null,
    });
    expect(await carriedItem(REFERENCE, "target", signal)).toBeNull();
    vi.mocked(readAuthoredItem).mockResolvedValue({
      kind: "artifact",
      reference: REFERENCE,
      itemId: "artifact",
      name: "Artifact",
      content: null,
      madeBy: null,
      labelTexts: null,
    });
    expect(await carriedItem(REFERENCE, "target", signal)).toBeNull();
  });

  it("adds the carried item to the draft once, also when the editor's callbacks change (Sol S4)", async () => {
    vi.mocked(readAuthoredItem).mockResolvedValue({
      kind: "step",
      reference: REFERENCE,
      itemId: "fictional-step",
      name: "Find people",
      content: null,
      madeBy: null,
      labelTexts: null,
    });
    const add = vi.fn();
    const invalid = vi.fn();
    useCarriedItem(REFERENCE, "target", add, invalid);
    await vi.waitFor(() => {
      expect(add).toHaveBeenCalledTimes(1);
    });
    expect(add).toHaveBeenCalledWith({ kind: "step", reference: REFERENCE, name: "Find people" }, "main");
    // A language change makes new callbacks, so the effect runs again with the same carry.
    const addAgain = vi.fn();
    useCarriedItem(REFERENCE, "target", addAgain, vi.fn());
    await new Promise<void>((resolve) => {
      setTimeout(resolve, 0);
    });
    expect(addAgain).not.toHaveBeenCalled();
    expect(readAuthoredItem).toHaveBeenCalledTimes(1);
    expect(invalid).not.toHaveBeenCalled();
  });

  it("does not mutate a draft after the editor unmounts", async () => {
    vi.mocked(readAuthoredItem).mockResolvedValue({
      kind: "step",
      reference: REFERENCE,
      itemId: "fictional-step",
      name: "Find people",
      content: null,
      madeBy: null,
      labelTexts: null,
    });
    const add = vi.fn();
    useCarriedItem(REFERENCE, "target", add, vi.fn());
    observed.cleanup?.();
    await new Promise<void>((resolve) => {
      setTimeout(resolve, 0);
    });
    expect(add).not.toHaveBeenCalled();
  });
});
