import { entityDisplayName } from "./types";

test("viewer names prefer German labels regardless of their order", () => {
  expect(entityDisplayName({
    iri: "https://hisqu.de/rgo#Diocesis",
    label: [
      { value: "Diocese", language: "en" },
      { value: "Diözese", language: "de" },
    ],
  })).toBe("Diözese");
  expect(entityDisplayName({
    iri: "https://hisqu.de/rgo#PetitionerVita",
    label: [
      { value: "Petentenvita", language: "de" },
      { value: "Petitioner Vita", language: "en" },
    ],
  })).toBe("Petentenvita");
});

test("viewer names fall back to the first available label, then the IRI", () => {
  expect(entityDisplayName({
    iri: "https://example.org/Place",
    label: [{ value: "" }, { value: "Place", language: "en" }],
  })).toBe("Place");
  expect(entityDisplayName({
    iri: "https://example.org/Place",
    label: [],
  })).toBe("Place");
  expect(entityDisplayName({
    iri: "https://example.org/Munich",
    label: [{ value: "Munich", language: "en" }, { value: "München", language: "de-DE" }],
  })).toBe("München");
});
