import { formatAnnotationDownload, LegacyAnnotationDownloadPayload } from "./annotationDownload";

const payload: LegacyAnnotationDownloadPayload = {
  regest_id: "RG-1",
  annotation_version: "1.2",
  guideline_version: "v1.2",
  guideline_version_unverified: false,
  header_text: "Alice",
  subentry_texts: { "1": "Bob" },
  header_entities: [{ type: "Person", value: "Alice", start: 0, end: 5 }],
  subentry_entities: [{ subentry_index: 0, type: "Person", value: "Bob" }],
};
const display = {
  title: "Annotations", sourceLine: "Regest ID: RG-1",
  metadataLines: ["Annotation version: 1.2", "Guideline version: v1.2"],
  headerTitle: "Header entities", subentryTitle: "Subentry entities",
  noHeaderEntities: "No header entities", noSubentryEntities: "No subentry entities",
  spanLabel: "span", headerEntities: payload.header_entities,
  subentryEntities: payload.subentry_entities,
};

test("legacy JSON stays exact while its text and Markdown use the common formatter", () => {
  expect(JSON.parse(formatAnnotationDownload(payload, display, "json"))).toEqual(payload);
  expect(formatAnnotationDownload(payload, display, "txt")).toBe([
    "Annotations", "Regest ID: RG-1", "Annotation version: 1.2", "Guideline version: v1.2",
    "", "Header entities", "1. Person: Alice [span: 0-5]",
    "", "Subentry entities", "1. Person: Bob",
  ].join("\n"));
  expect(formatAnnotationDownload(payload, display, "md")).toBe([
    "# Annotations", "- Regest ID: RG-1", "- Annotation version: 1.2", "- Guideline version: v1.2",
    "", "## Header entities", "1. Person: Alice [span: 0-5]",
    "", "## Subentry entities", "1. Person: Bob",
  ].join("\n"));
});
