import { expect, it } from "vitest";
import { segmentDisplayName, segmentLabelIn, segmentNamer } from "./segmentNames";

it.each([
  ["head", "Head"],
  ["petition.1", "Petition 1"],
  ["subentry.2/sentence.1", "Subentry 2, sentence 1"],
  ["curial_unit.3", "Curial unit 3"],
])("names the segment path %s as %s", (path, name) => {
  expect(segmentDisplayName(path)).toBe(name);
});

// Johannes, 26 Nov 13:28: "head in german kopf and subentry being regest": the corpus's own names, never code's.
const RG_LIKE: Readonly<Record<string, Readonly<Record<string, string>>>> = {
  head: { de: "Kopf", en: "Head" },
  subentry: { de: "Regest", en: "Regest" },
};

it.each([
  ["head", "de", "Kopf"],
  ["subentry.2", "de", "Regest 2"],
  ["subentry.2/sentence.1", "de", "Regest 2, sentence 1"],
  ["head", "de-AT", "Kopf"],
  ["head", "fr", "Head"],
  ["curial_unit.3", "de", "Curial unit 3"],
])("names %s in %s by the corpus's own names: %s", (path, language, name) => {
  expect(segmentDisplayName(path, (type) => segmentLabelIn(RG_LIKE[type], language))).toBe(name);
});

// Spec: useSegmentNamer: the first of the corpora that names the kind gives its name.
it("names a kind by the first corpus that names it", () => {
  const name = segmentNamer(
    [{ segmentLabels: {} }, { segmentLabels: RG_LIKE }, { segmentLabels: { head: { de: "Anfang" } } }],
    "de",
  );
  expect(name("head")).toBe("Kopf");
  expect(name("petition.1")).toBe("Petition 1");
});
