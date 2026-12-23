import { describe, expect, it } from "vitest";
import type { ConflictFinding, DependentFinding } from "../../../api/content/reviewDecoders";
import { EX } from "../state/reviewFixtures";
import { conflictRows, specificChangeKinds } from "./conflictRows";

function uses(
  itemId: string,
  term: string,
  kinds: ConflictFinding["termChangeKinds"],
  overrides: Partial<ConflictFinding> = {},
): ConflictFinding {
  return {
    level: "conflict",
    kind: "term_used",
    item: { kind: "few_shot_example", itemId, name: `Example ${itemId}`, reference: `${itemId}@b` },
    term: `${EX}${term}`,
    termChangeKinds: kinds,
    renamedTo: null,
    via: null,
    checkId: null,
    ...overrides,
  };
}

describe("conflictRows", () => {
  it("merges the terms one item relies on into one row, in the order found", () => {
    const rows = conflictRows([
      uses("a", "Office", ["signature_changed"]),
      uses("b", "Event", ["signature_changed", "other_changed"]),
      uses("a", "Place", ["signature_changed", "other_changed"]),
      uses("a", "State", ["signature_changed", "hierarchy_changed"]),
      uses("b", "Place", ["signature_changed", "other_changed"]),
    ]);
    expect(rows).toHaveLength(2);
    const [first, second] = rows;
    expect(first?.kind === "item_relies_on" ? first.terms.map((term) => term.iri) : null).toEqual([
      `${EX}Office`,
      `${EX}Place`,
      `${EX}State`,
    ]);
    expect(first?.kind === "item_relies_on" ? first.changeKinds : null).toEqual([
      "signature_changed",
      "hierarchy_changed",
    ]);
    expect(second?.kind === "item_relies_on" ? second.item.itemId : null).toBe("b");
  });

  it("keeps an item apart per level, and lists a term once", () => {
    const rows = conflictRows([
      uses("a", "Place", ["removed"]),
      uses("a", "Place", ["removed"]),
      uses("a", "Event", ["label_changed"], { level: "check" }),
    ]);
    expect(rows.map((row) => row.level)).toEqual(["conflict", "check"]);
    expect(rows[0]?.kind === "item_relies_on" ? rows[0].terms : null).toEqual([{ iri: `${EX}Place`, renamedTo: null }]);
  });

  it("keeps renames and the items a connection runs through", () => {
    const rows = conflictRows([
      uses("a", "Monk", ["renamed"], { renamedTo: `${EX}Friar`, via: "w@1" }),
      uses("a", "Abbey", ["removed"], { via: "w@1" }),
    ]);
    expect(rows[0]?.kind === "item_relies_on" ? rows[0].terms[0] : null).toEqual({
      iri: `${EX}Monk`,
      renamedTo: `${EX}Friar`,
    });
    expect(rows[0]?.kind === "item_relies_on" ? rows[0].via : null).toEqual(["w@1"]);
  });

  it("leaves findings that are not about an item using a term as they are", () => {
    const duplicate: ConflictFinding = {
      ...uses("a", "Monk", []),
      kind: "possible_duplicate",
      message: "Looks like b",
    };
    const unused: ConflictFinding = {
      ...uses("a", "Monk", ["removed"]),
      kind: "unused_term_changed",
      item: null,
      level: "info",
    };
    const regressed: ConflictFinding = {
      ...uses("a", "Monk", []),
      kind: "check_regressed",
      term: null,
      checkId: "cq-1",
    };
    // ADR-0044: an artifact nobody keeps up to date, built from what the change changes.
    const derived: ConflictFinding = {
      ...uses("a", "Monk", []),
      kind: "derived_source_changed",
      term: null,
      level: "check",
    };
    expect(conflictRows([duplicate, unused, regressed, derived]).map((row) => row.kind)).toEqual([
      "single",
      "single",
      "single",
      "single",
    ]);
  });

  it("lists an accepted result after the items, one row naming every changed term it uses (#247)", () => {
    const result = (term: string): DependentFinding => ({
      level: "conflict",
      module: "data",
      kind: "result",
      identifier: "thread#7",
      document: "doc@1",
      term: `${EX}${term}`,
      termChangeKinds: ["renamed", "other_changed"],
      renamedTo: null,
    });
    const rows = conflictRows([uses("a", "Monk", ["removed"])], [result("Monk"), result("livesIn")]);
    expect(rows.map((row) => row.kind)).toEqual(["item_relies_on", "dependent_relies_on"]);
    const resultRow = rows[1];
    expect(
      resultRow?.kind === "dependent_relies_on"
        ? [resultRow.identifier, resultRow.terms.map((term) => term.iri), resultRow.changeKinds]
        : null,
    ).toEqual(["thread#7", [`${EX}Monk`, `${EX}livesIn`], ["renamed"]]);
  });
});

describe("specificChangeKinds", () => {
  it("drops other_changed when a more specific kind is listed", () => {
    expect(specificChangeKinds(["other_changed", "label_changed", "other_changed"])).toEqual(["label_changed"]);
    // keeps other_changed when it is all that is known.
    expect(specificChangeKinds(["other_changed", "other_changed"])).toEqual(["other_changed"]);
  });
});
