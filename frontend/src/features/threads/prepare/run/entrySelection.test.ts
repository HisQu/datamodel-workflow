import { expect, it } from "vitest";
import { addEntry, entryBindings, selectionError, withContext } from "./entrySelection";
import type { ThreadSubject } from "../threadIntent";

const entry = (id: string, segmentPath?: string): ThreadSubject => ({
  document: { documentId: id, version: "v1" },
  label: id,
  ...(segmentPath === undefined ? {} : { segmentPath }),
});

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

// Spec: W-15 S-1 ("0 to 200 references"): the check counts what `entryBindings` sends, a shared context once; an untick
// makes room again. It doesn't depend on one Run or a batch, so switching back to one Run never sends more.
it("limits a selection to 200 bound references, contexts included", () => {
  const entries = Array.from({ length: 200 }, (_, index) => entry(String(index)));
  expect(selectionError(entries, entry("extra"))).toBe("limit");
  expect(addEntry(entries, entry("extra"))).toBe(entries);
  const part = (id: string, ordinal: number) => withContext(entry(id, `part.${ordinal}`), "head");
  const shared = Array.from({ length: 199 }, (_, index) => part("a", index + 1));
  expect(selectionError(shared.slice(1), part("a", 1))).toBeNull();
  expect(selectionError(shared, part("a", 200))).toBe("limit");
  const separate = Array.from({ length: 100 }, (_, index) => part(`d${index}`, 1));
  expect(selectionError(separate, part("new", 1))).toBe("limit");
  expect(selectionError(separate.slice(1), part("new", 1))).toBeNull();
});

it("keeps the order and makes the first entry the subject", () => {
  const entries = [entry("a"), entry("c", "part.1"), entry("b")];
  expect(entryBindings(entries)).toEqual({ subject: "a@v1", selection: ["a@v1", "c@v1#part.1", "b@v1"] });
  expect(entryBindings([entry("a")])).toEqual({ subject: "a@v1" });
});

// Spec: #104 with #258: a regest holds the head it is read with; a head two regests of one vita share is read once, and
// it stays while a regest it leads does (Sol r3: removing the first regest took the shared head along).
it("reads each entry with its context, a shared head once, and keeps the head while a regest it leads stays", () => {
  const first = withContext(entry("vita", "subentry.1"), "head");
  const second = withContext(entry("vita", "subentry.2"), "head");
  expect(entryBindings([first, second])).toEqual({
    subject: "vita@v1#subentry.1",
    selection: ["vita@v1#subentry.1", "vita@v1#head", "vita@v1#subentry.2"],
  });
  expect(entryBindings([first, second].filter((each) => each !== first))).toEqual({
    subject: "vita@v1#subentry.2",
    selection: ["vita@v1#subentry.2", "vita@v1#head"],
  });
  expect(withContext(entry("vita"), null)).toEqual(entry("vita"));
});
