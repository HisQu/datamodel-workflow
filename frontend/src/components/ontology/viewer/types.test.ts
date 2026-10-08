import { entityDisplayName } from "./types";

test("viewer names prefer German labels, including regional and uppercase language tags", () => {
  for (const language of ["de", "de-DE", "DE-at"]) {
    expect(entityDisplayName({ iri: "https://example.org/Person", label: [
      { value: "Person", language: "en" }, { value: "Mensch", language },
    ] })).toBe("Mensch");
  }
});

test("viewer names ignore blank labels and fall back to a label or compact IRI", () => {
  expect(entityDisplayName({ iri: "https://example.org/Person", label: [
    { value: " ", language: "de" }, { value: "Person", language: "en" },
  ] })).toBe("Person");
  expect(entityDisplayName({ iri: "https://example.org/Person", label: [{ value: " " }] })).toBe("Person");
  expect(entityDisplayName(null)).toBe("");
});
