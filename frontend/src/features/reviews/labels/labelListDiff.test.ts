import { describe, expect, it } from "vitest";
import type { LabelListContent } from "../../../api/content/authoring/processContentDecoders";
import type { ConflictFinding } from "../../../api/content/reviewDecoders";
import { brokenLinks, labelListDiff, relinkedDefinition } from "./labelListDiff";

const EX = "https://example.org/fictional#";

function label(key: string, name: string, terms: readonly string[] = []): LabelListContent["labels"][number] {
  return { key, name, description: `${name}.`, guidelines: "", examples: [], ontology_terms: [...terms] };
}

function list(...labels: LabelListContent["labels"]): LabelListContent {
  return { kind: "label_list", name: "Fictional houses", description: "", labels };
}

function finding(term: string, renamedTo: string | null): ConflictFinding {
  return {
    level: "conflict",
    kind: "term_used",
    item: { kind: "label_list", itemId: "list-1", name: "Fictional houses", reference: "list-1@b" },
    term,
    termChangeKinds: [renamedTo === null ? "removed" : "renamed"],
    renamedTo,
    via: null,
    checkId: null,
  };
}

describe("labelListDiff", () => {
  it("compares labels by key and names the changed fields", () => {
    const before = list(label("abbey", "Abbey"), label("priory", "Priory"), label("grange", "Grange"));
    const after = list(label("abbey", "Abbey house"), label("priory", "Priory"), label("convent", "Convent"));

    const diff = labelListDiff(before, after);

    expect(diff.added.map((entry) => entry.key)).toEqual(["convent"]);
    expect(diff.removed.map((entry) => entry.key)).toEqual(["grange"]);
    expect(diff.changed.map((entry) => [entry.after.key, entry.fields])).toEqual([["abbey", ["name", "description"]]]);
    expect(diff.unchangedCount).toBe(1);
  });

  it("shows a new list as all added", () => {
    expect(labelListDiff(null, list(label("abbey", "Abbey"))).added).toHaveLength(1);
  });
});

describe("broken links", () => {
  const after = list(label("abbey", "Abbey", [`${EX}Abbey`, `${EX}House`]), label("priory", "Priory", [`${EX}Priory`]));
  const findings = [finding(`${EX}Abbey`, `${EX}Monastery`), finding(`${EX}Priory`, null)];

  it("lists each link to a removed or renamed term, with the new term where known", () => {
    expect(brokenLinks(after, "list-1", findings)).toEqual([
      { labelKey: "abbey", labelName: "Abbey", term: `${EX}Abbey`, renamedTo: `${EX}Monastery` },
      { labelKey: "priory", labelName: "Priory", term: `${EX}Priory`, renamedTo: null },
    ]);
    expect(brokenLinks(after, "another-list", findings)).toEqual([]);
  });

  it("re-targets or drops one link and keeps the rest of the stored definition", () => {
    const stored = { ...after, lifecycle: { state: "active" } };
    const [abbey, priory] = brokenLinks(after, "list-1", findings);
    if (abbey === undefined || priory === undefined) {
      throw new Error("two links expected");
    }

    const retargeted = relinkedDefinition(stored, abbey, `${EX}Monastery`);
    const dropped = relinkedDefinition(stored, priory, null);

    expect(retargeted.labels[0]?.ontology_terms).toEqual([`${EX}Monastery`, `${EX}House`]);
    expect(retargeted.lifecycle).toEqual({ state: "active" });
    expect(dropped.labels[1]?.ontology_terms).toEqual([]);
  });
});
