// @vitest-environment happy-dom
// Spec: IM-THREAD, a review says "what changes in readable terms"; found on 25 Nov (Sol r1 S1): an edit of a library
// step became the project's own copy (ADR-0037 D7), and its review said "new item" with nothing compared. The copy is
// read against the library version it changes: only the edited field shows, not the source it records.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { getItemVersionPair, type ItemVersion } from "../../../api/content/itemsApi";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import "../../../i18n";
import DefinitionDiff from "./DefinitionDiff";

vi.mock("../../../api/content/itemsApi", async (original) => ({ ...(await original()), getItemVersionPair: vi.fn() }));

const LIBRARY = "0192f0c6-0000-7000-8000-0000000000d1@1111111111111111111111111111111111111111";
const COPY = "0192f0c6-0000-7000-8000-0000000000d2@2222222222222222222222222222222222222222";
const step = (description: string, derived: readonly string[] | null) =>
  ({
    definition: {
      kind: "human",
      name: "Fictional step",
      description,
      ...(derived === null ? {} : { derived_from: derived }),
    },
  }) as unknown as ItemVersion;

it("reads a library copy against the library version it changes, without the source it records", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.mocked(getItemVersionPair).mockImplementation((before, after) =>
    Promise.resolve({
      before: before === LIBRARY ? step("A fictional old wording.", null) : null,
      after: after === COPY ? step("A fictional new wording.", [LIBRARY]) : null,
    }),
  );
  const item: ItemChange = {
    kind: "step",
    itemId: "copy",
    change: "added",
    name: "Fictional step",
    oldReference: null,
    newReference: COPY,
    triples: null,
    changedFields: ["description"],
    librarySource: LIBRARY,
  };
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(DefinitionDiff, { item })));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const text = host.textContent;
    expect(text).toContain("A fictional old wording.");
    expect(text).toContain("A fictional new wording.");
    expect(text).not.toContain("derived_from");
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
