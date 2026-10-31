import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { PlannedInput } from "../../../api/content/stepPlans";
import PlannedInputsList from "./PlannedInputsList";

const asked = vi.hoisted(() => ({ references: [] as string[] }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: Record<string, unknown>) => (values === undefined ? key : `${key}${JSON.stringify(values)}`) }) }));
vi.mock("../../search", () => ({ LibraryPicker: () => null }));
// The item an input holds, as the card system reads it: only the default's guide is known.
vi.mock("../../workflows/inputCards/itemFacts", () => ({
  useItemFacts: (_project: string | undefined, references: readonly string[]) => {
    asked.references.push(...references);
    return new Map(references.map((reference) => [reference, { kind: "artifact", name: "Fictional default guide", reference, version: "1.0.0", origin: { kind: "hand" } }]));
  },
}));

const DEFAULT_GUIDE = `0192f0c6-8888-7000-8000-000000000001@${"d".repeat(40)}`;
const ITEM_VERSION = { type: "https://w3id.org/hisqu/dmw/process#ItemVersion", many: false, segmentType: null, holds: [] };

// Spec: WD-4 L-1b (Sol code review c1, C1-01): an input an earlier step's output fills shows what that
// step made, and never the default it would have taken otherwise: not its item, version or Edit target.
describe("an item input an earlier step filled", () => {
  it("shows that step's output, never its unused default's item", () => {
    asked.references = [];
    const wired: PlannedInput = {
      name: "guide", label: "Guide", description: "", accepts: [ITEM_VERSION], required: true, source: "wired_output",
      value: null, default: DEFAULT_GUIDE, wiredFrom: { stepKey: "draft", part: "result" }, made: { name: "result", kind: "item", entry: 7 },
      takesValue: true, takesItem: true, lineages: [], itemKinds: [], asksPerson: false, asksEntry: false,
    };
    const markup = renderToStaticMarkup(createElement(PlannedInputsList, { inputs: [wired], stepName: (key: string) => key, values: null, onChange: () => undefined, pickItemsIn: "fictional-project" }));
    expect(markup).toContain("threads.toolTurn.valueKinds.item");
    expect(markup).not.toContain("Fictional default guide");
    expect(asked.references).toEqual([]);
  });
});
