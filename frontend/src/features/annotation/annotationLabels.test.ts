import { expect, test } from "vitest";
import {
  createAnnotationLabelOptions,
  getAnnotationLabelOption,
} from "./annotationLabels";

test("getAnnotationLabelOption returns deterministic colors for a label", () => {
  expect(getAnnotationLabelOption("Person")).toEqual(getAnnotationLabelOption("Person"));
});

test("createAnnotationLabelOptions preserves label order", () => {
  const options = createAnnotationLabelOptions(["Person", "Ort", "Patrozinium"]);

  expect(options.map((option) => option.name)).toEqual(["Person", "Ort", "Patrozinium"]);
  expect(options[0]?.barColor).not.toEqual(options[1]?.barColor);
});
