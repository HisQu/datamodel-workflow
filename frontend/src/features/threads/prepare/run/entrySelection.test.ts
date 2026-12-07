import { expect, it } from "vitest";
import { addEntry, entryBindings, removeEntry, selectionError, withContext } from "./entrySelection";
import type { ThreadSubject } from "../threadIntent";

const entry = (id: string, segmentPath?: string): ThreadSubject => ({ document: { documentId: id, version: "v1" }, label: id, ...(segmentPath === undefined ? {} : { segmentPath }) });

it("adds distinct entries and rejects duplicate, parent and child entries", () => {
  const first = entry("a", "part.1");
  const entries = addEntry([first], entry("b"));
  expect(entries).toHaveLength(2);
  expect(addEntry(entries, first)).toBe(entries);
  expect(selectionError(entries, entry("a", "part.1/line.2"))).toBe("overlap");
  expect(selectionError(entries, entry("a"))).toBe("overlap");
  expect(selectionError([entry("a")], first)).toBe("overlap");
  expect(selectionError(entries, entry("a", "part.10"))).toBeNull();
  expect(selectionError(entries, entry("a", "part.2"))).toBeNull();
});

it("limits a selection to 200 entries", () => {
  const entries = Array.from({ length: 200 }, (_, index) => entry(String(index)));
  expect(selectionError(entries, entry("extra"))).toBe("limit");
  expect(addEntry(entries, entry("extra"))).toBe(entries);
});

it("keeps the order and makes the first entry the subject", () => {
  const entries = [entry("a"), entry("c", "part.1"), entry("b")];
  expect(entryBindings(entries)).toEqual({ subject: "a@v1", selection: ["a@v1", "c@v1#part.1", "b@v1"] });
  expect(entryBindings([entry("a")])).toEqual({ subject: "a@v1" });
});

// Spec: #104 with #258: a regest is read with its head, so the head goes with it and can't be removed alone (image check).
it("keeps a unit's leading segment with it: removing the unit removes its head, another entry keeps it", () => {
  const [regest, head] = withContext(entry("vita", "subentry.2"), "head");
  expect(head).toEqual({ ...entry("vita", "head"), leads: true });
  const entries = [regest, head as ThreadSubject, entry("b")];
  expect(removeEntry(entries, 0)).toEqual([entry("b")]);
  expect(removeEntry(entries, 2)).toEqual([regest, head]);
});
