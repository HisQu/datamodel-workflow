import { expect, it } from "vitest";
import i18n from "../../../i18n";

// Spec: V23 and H-22 (Johannes, 28 Oct, docs/sources/johannes-intent-2026-10-26.md:1050: "if the label is a
// standardized vocabulary then we use it"): the Data model page names OWL's term kinds by OWL's own labels, with
// the plain hint on hover; "Relation map" is DMW's own view. "Attributes" had come back (UI wording brief, item 7).
it("names the kinds of terms by OWL's own labels", () => {
  const english = i18n.getFixedT("en");
  const kinds = ["classes", "objectProperties", "dataProperties", "annotationProperties", "individuals"].map((kind) => english(`ontologyViewer.entityTypes.${kind}`));
  expect(kinds).toEqual(["Classes", "Object properties", "Data properties", "Annotation properties", "Named individuals"]);
  const term = ["class", "object_property", "datatype_property", "annotation_property", "individual"].map((kind) => english(`ontologyViewer.termKinds.${kind}`));
  expect(term).toEqual(["Class", "Object property", "Data property", "Annotation property", "Named individual"]);
});
