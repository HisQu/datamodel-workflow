import { expect, it } from "vitest";
import { documentDisplayName, segmentDisplayName } from "./documentNames";

it.each([
  ["head", "head"],
  ["petition.1", "petition 1"],
  ["subentry.2/sentence.1", "subentry 2, sentence 1"],
  ["curial_unit.3", "curial unit 3"],
])("names the segment path %s as %s", (path, name) => {
  expect(segmentDisplayName(path)).toBe(name);
});

it.each<[Readonly<Record<string, string>>, string]>([
  [{ title: " Fictional chapter " }, "Fictional chapter"],
  [{ title: "  " }, "V12/0003"],
  [{}, "V12/0003"],
])("names a document by its title, else its key: %j", (metadata, name) => {
  expect(documentDisplayName({ key: "V12/0003", metadata })).toBe(name);
});
