// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { getItemVersionPair, type ItemVersionPair } from "../../../api/content/itemsApi";
import { UiErrorException } from "../../../errors/uiError";
import { ShownReports, useShownReports, type ShownState } from "../../../shared/loading/shownToConfirm";
import { useItemVersionPair } from "./useItemVersionPair";

vi.mock("../../../api/content/itemsApi", async (original) => ({ ...(await original()), getItemVersionPair: vi.fn() }));

const seen: ShownState[] = [];

/** A change's diff where a step's answer would hold it, with a Try again as its view gives. */
function Diff() {
  const { reload } = useItemVersionPair({ oldReference: "fictional-skill@a", newReference: "fictional-skill@b" });
  return createElement("button", { type: "button", onClick: reload }, "Try again");
}
function Answer() {
  const { shown, report } = useShownReports();
  seen.push(shown);
  return createElement(ShownReports.Provider, { value: report }, createElement(Diff));
}

it("holds a step's Confirm while a change's two versions load, after their read fails, and lets it go once a retry reads them", async () => {
  // Spec: the orchestrator, 17 Nov, and Sol r10 P1: a change set's review loads each changed
  // item's versions on its own (text, definition and label diffs); Confirm waits for them too.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const pair: ItemVersionPair = { before: null, after: null };
  vi.mocked(getItemVersionPair)
    .mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }))
    .mockResolvedValue(pair);
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(createElement(Answer));
      await Promise.resolve();
    });
    expect(seen).toContain("loading");
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(seen.at(-1)).toBe("failed");
    await act(async () => {
      host.querySelector("button")?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(seen.at(-1)).toBe("shown");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
