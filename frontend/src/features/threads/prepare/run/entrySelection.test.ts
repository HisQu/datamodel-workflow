import { expect, it } from "vitest";
import { addEntry, entryBindings, selectionError, withContext } from "./entrySelection";
import type { ThreadSubject } from "../threadIntent";

const entry = (id: string, segmentPath?: string): ThreadSubject => ({
  document: { documentId: id, version: "v1" },
  label: id,
  ...(segmentPath === undefined ? {} : { segmentPath }),
});

// Spec: WA-11 ("one document can be narrowed there to one of the units its corpus declares") with PRV-177: the newer
// tick wins. It replaces every entry it overlaps, at the place of the first, the rest keeping their order; a whole
// document takes the place of its parts; an entry that overlaps none is added at the end.
it("lets the newer tick replace what it overlaps, in either direction, at the first one's place", () => {
  const [a, b] = [entry("a"), entry("b")];
  expect(addEntry([a, b], entry("a", "part.1"))).toEqual([entry("a", "part.1"), b]);
  const parts = [entry("a", "part.1"), b, entry("a", "part.2"), entry("c")];
  expect(addEntry(parts, a)).toEqual([a, b, entry("c")]);
  expect(addEntry([entry("a", "part.1")], entry("a", "part.1/line.2"))).toEqual([entry("a", "part.1/line.2")]);
  expect(addEntry([entry("a", "part.1")], entry("a", "part.10"))).toEqual([
    entry("a", "part.1"),
    entry("a", "part.10"),
  ]);
  const full = Array.from({ length: 199 }, (_, index) => withContext(entry("a", `part.${index + 1}`), "head"));
  expect(selectionError(full, a)).toBeNull();
});

// Spec: W-15 S-1 ("No entry lies inside another") with PRV-177: the newer tick wins through a context too, in either
// order, at the first one's place; a head two parts share, or a head ticked beside its part, is bound once.
it("lets a tick replace an entry inside the context it brings, and the reverse, binding nothing twice", () => {
  const [note, line, other] = [entry("a", "head/note.1"), entry("a", "part.1/line.1"), entry("b")];
  const [part, second] = [withContext(entry("a", "part.1"), "head"), withContext(entry("a", "part.2"), "head")];
  const replaced = addEntry([other, note, line], part);
  expect(replaced).toEqual([other, part]);
  expect(entryBindings(replaced)).toEqual({ subject: "b@v1", selection: ["b@v1", "a@v1#part.1", "a@v1#head"] });
  expect(addEntry([part, other], note)).toEqual([note, other]);
  const shared = addEntry(addEntry([part], second), entry("a", "head"));
  expect(entryBindings(shared).selection).toEqual(["a@v1#part.1", "a@v1#head", "a@v1#part.2"]);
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
