import { expect, test } from "vitest";
import type { TermChange } from "../../../api/content/conflictCheckDecoders";
import { moduleTermChanges } from "./moduleTermChanges";

const EX = "http://example.invalid/fictional#";
const change = (name: string, kinds: TermChange["kinds"]): TermChange => ({ iri: `${EX}${name}`, kinds, labels: [{ text: name, language: "en" }] });

test("a module's change is summed up by term, as the server judged each one", () => {
  const summary = moduleTermChanges([
    change("Hermit", ["added"]),
    change("Monk", ["signature_changed", "label_changed"]),
    change("Abbey", ["hierarchy_changed"]),
    change("Person", ["removed"]),
    change("Priory", ["removed", "renamed"]),
  ]);

  expect(summary.counts).toEqual({ added: 1, changed: 2, removed: 2 });
  expect(summary.statuses.get(`${EX}Monk`)).toBe("changed");
  expect(summary.removed.map((term) => term.iri)).toEqual([`${EX}Person`, `${EX}Priory`]);
});

test("a module whose statements changed no term has nothing to sum up", () => {
  expect(moduleTermChanges([]).counts).toEqual({ added: 0, changed: 0, removed: 0 });
});
