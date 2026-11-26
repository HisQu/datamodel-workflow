import { expect, it } from "vitest";
import { documentDisplayName, segmentDisplayName, segmentLabelIn } from "./documentNames";

it.each([
  ["head", "Head"],
  ["petition.1", "Petition 1"],
  ["subentry.2/sentence.1", "Subentry 2, sentence 1"],
  ["curial_unit.3", "Curial unit 3"],
])("names the segment path %s as %s", (path, name) => {
  expect(segmentDisplayName(path)).toBe(name);
});

// Johannes, 26 Nov 13:28: "head in german kopf and subentry being regest": the corpus's own names, never code's.
const RG_LIKE: Readonly<Record<string, Readonly<Record<string, string>>>> = { head: { de: "Kopf", en: "Head" }, subentry: { de: "Regest", en: "Regest" } };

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

it.each<[Readonly<Record<string, string>>, string]>([
  [{ title: " Fictional chapter " }, "Fictional chapter"],
  [{ title: "  " }, "V12/0003"],
  [{}, "V12/0003"],
])("names a document by its title, else its key: %j", (metadata, name) => {
  expect(documentDisplayName({ key: "V12/0003", metadata })).toBe(name);
});
