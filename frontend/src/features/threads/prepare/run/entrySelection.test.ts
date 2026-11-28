import { expect, it } from "vitest";
import { addEntry, entryBindings, segmentEntries, selectionError } from "./entrySelection";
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

it("starts on one regest with its head and no other regest, the regest as the subject", () => {
  // Spec: #104: a head and one subentry are the unit of work; the adjacent regest stays outside the Run.
  const paths = ["", "head", "subentry.1", "subentry.2", "subentry.2/sentence.1"];
  expect(segmentEntries(entry("a", "subentry.2"), paths).map((chosen) => chosen.segmentPath)).toEqual(["subentry.2", "head"]);
  expect(entryBindings(segmentEntries(entry("a", "subentry.2"), paths))).toEqual({ subject: "a@v1#subentry.2", selection: ["a@v1#subentry.2", "a@v1#head"] });
  // The head itself, a segment whose siblings have no head, a nested part without one and a whole document come alone.
  expect(segmentEntries(entry("a", "head"), paths).map((chosen) => chosen.segmentPath)).toEqual(["head"]);
  expect(segmentEntries(entry("a", "part.1"), ["", "part.1", "part.2"]).map((chosen) => chosen.segmentPath)).toEqual(["part.1"]);
  expect(segmentEntries(entry("a", "subentry.2/sentence.1"), paths).map((chosen) => chosen.segmentPath)).toEqual(["subentry.2/sentence.1"]);
  expect(segmentEntries(entry("a"), paths)).toEqual([entry("a")]);
});
