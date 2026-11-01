import { expect, test } from "vitest";
import {
  createAnnotationLabelOptions,
  getAnnotationLabelOption,
  labelOptionIn,
} from "./annotationLabels";

test("getAnnotationLabelOption returns deterministic colors for a label", () => {
  expect(getAnnotationLabelOption("Person")).toEqual(getAnnotationLabelOption("Person"));
});

test("a label list's labels keep its order and each get a colour of their own", () => {
  // Spec: R0-07 (O-1 round 0): a list's labels never share a colour; hashed names put
  // "person" and "place" both in green.
  const options = createAnnotationLabelOptions(["person", "place", "Ort", "Patrozinium", "Pfründe"]);

  expect(options.map((option) => option.name)).toEqual(["person", "place", "Ort", "Patrozinium", "Pfründe"]);
  expect(new Set(options.map((option) => option.barColor)).size).toBe(options.length);
});

test("a label is coloured by its list where the list names it, else by its own name", () => {
  const options = createAnnotationLabelOptions(["person", "place"]);

  expect(labelOptionIn(options, "place")).toBe(options[1]);
  expect(labelOptionIn(options, "deprecated")).toEqual(getAnnotationLabelOption("deprecated"));
});
