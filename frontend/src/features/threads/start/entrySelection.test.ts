import { expect, it } from "vitest";
import { addEntry, entryBindings, moveEntry, selectionError } from "./entrySelection";
import type { ThreadSubject } from "./StartThreadDialog";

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

it("preserves ordering and makes the first entry the subject", () => {
  const entries = [entry("a"), entry("b"), entry("c", "part.1")];
  const moved = moveEntry(entries, 2, -1);
  expect(entryBindings(moved)).toEqual({ subject: "a@v1", selection: ["a@v1", "c@v1#part.1", "b@v1"] });
  expect(entryBindings(moveEntry(moved, 1, -1)).subject).toBe("c@v1#part.1");
  expect(moveEntry(entries, 0, -1)).toBe(entries);
  expect(moveEntry(entries, 2, 1)).toBe(entries);
});

it("omits selection for a single entry and includes all three in order", () => {
  expect(JSON.stringify(entryBindings([entry("a")]))).toBe('{"subject":"a@v1"}');
  expect(entryBindings([entry("a"), entry("b"), entry("c")])).toEqual({ subject: "a@v1", selection: ["a@v1", "b@v1", "c@v1"] });
});
