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

    expect(diff.parts.map(({ kind, key, fields }) => [kind, key, fields.map((change) => change.field)])).toEqual([
      ["added", "convent", ["key", "description"]],
      ["removed", "grange", ["key", "description"]],
      ["changed", "abbey", ["name", "description"]],
    ]);
    expect(diff.unchangedCount).toBe(1);
    // shows a new list as all added.
    expect(labelListDiff(null, after).parts.map((entry) => entry.kind)).toEqual(["added", "added", "added"]);
  });

  // Spec: CU-4 and P-21: whatever the list or a label says in any language, its review shows.
  const german = (names: Record<string, string>, guidelines: Record<string, string>, description = "Erfunden.") => ({
    de: { name: "Häuser", description, label_names: names, label_guidelines: guidelines },
  });
  const both = list(label("abbey", "Abbey"), label("priory", "Priory"));
  const changesBetween = (before: LabelListContent | null, after: LabelListContent | null) =>
    labelListDiff(before, after).parts.flatMap(({ kind, key, fields }) =>
      fields.map(({ field, language, before: was, after: is }) => [kind, key, field, language, was, is]),
    );

  it("shows a renamed key's texts in every language, on the label that went and the one that came", () => {
    const before = { ...both, translations: german({ priory: "Priorat" }, { priory: "Vorher." }) };
    const after = {
      ...list(label("abbey", "Abbey"), label("house", "Priory")),
      translations: german({ house: "Priorat" }, { house: "Nachher." }),
    };
    expect(changesBetween(before, after)).toEqual([
      ["added", "house", "key", null, null, "house"],
      ["added", "house", "description", null, null, "Priory."],
      ["added", "house", "name", "de", null, "Priorat"],
      ["added", "house", "guidelines", "de", null, "Nachher."],
      ["removed", "priory", "key", null, "priory", null],
      ["removed", "priory", "description", null, "Priory.", null],
      ["removed", "priory", "name", "de", "Priorat", null],
      ["removed", "priory", "guidelines", "de", "Vorher.", null],
    ]);
  });

  it.each<[string, LabelListContent, unknown[]]>([
    ["description", { ...both, description: "Of a register." }, ["description", null, null, "Of a register."]],
    ["name", { ...both, name: "Houses" }, ["name", null, "Fictional houses", "Houses"]],
    [
      "labels' order",
      { ...both, labels: [...both.labels].reverse() },
      ["order", null, ["Abbey", "Priory"], ["Priory", "Abbey"]],
    ],
  ])("shows the list's own %s where that alone changed", (_what, after, change) => {
    expect(changesBetween(both, after)).toEqual([["changed", null, ...change]]);
    expect(labelListDiff(both, after).unchangedCount).toBe(2);
  });

  it("names the keys in a changed order whose names read alike before and after", () => {
    const orderOf = (before: LabelListContent, after: LabelListContent) =>
      changesBetween(before, after).filter((change) => change[2] === "order");
    const [a, b] = [label("a", "Abbey"), label("b", "Abbey")];
    const order = ["changed", null, "order", null];
    expect(orderOf(list(a, b), list(b, a))).toEqual([
      [...order, ["Abbey (a)", "Abbey (b)"], ["Abbey (b)", "Abbey (a)"]],
    ]);
    // Moved and given each other's name.
    expect(orderOf(list(a, label("b", "Priory")), list(b, label("a", "Priory")))).toEqual([
      [...order, ["Abbey (a)", "Priory (b)"], ["Abbey (b)", "Priory (a)"]],
    ]);
  });

  it("shows a translation that came, was reworded or went, alone", () => {
    const translated = { ...both, translations: german({ abbey: "Abtei" }, {}) };
    const reworded = { ...both, translations: german({ abbey: "Kloster" }, {}, "Neu.") };
    expect(changesBetween(translated, reworded)).toEqual([
      ["changed", null, "description", "de", "Erfunden.", "Neu."],
      ["changed", "abbey", "name", "de", "Abtei", "Kloster"],
    ]);
    expect(changesBetween(translated, both)).toEqual([
      ["changed", null, "name", "de", "Häuser", null],
      ["changed", null, "description", "de", "Erfunden.", null],
      ["changed", "abbey", "name", "de", "Abtei", null],
    ]);
    expect(changesBetween(null, reworded)).toContainEqual(["added", "abbey", "name", "de", null, "Kloster"]);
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
