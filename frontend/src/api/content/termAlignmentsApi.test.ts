import { describe, expect, it } from "vitest";
import { readChangeSetAlignments } from "./termAlignmentsApi";

const card = (iri: string, definition: string | null, parents: string[]) => ({
  iri,
  kind: "class",
  labels: [{ text: iri.split("#")[1], language: "en" }],
  definitions: definition === null ? [] : [{ text: definition, language: "de" }],
  parents,
  domain: [],
  range: [],
  module: "01a15a00-0000-7000-8000-000000000001@0123456789abcdef0123456789abcdef01234567",
});

describe("readChangeSetAlignments", () => {
  it("reads a mapped pair with both definitions and a mapping to an unknown concept", () => {
    const alignments = readChangeSetAlignments({
      base: "aaaa",
      head: "bbbb",
      vocabularies: ["Fictional reference"],
      problems: [],
      alignments: [
        {
          term: card("https://fictional.example/model#Feast", "A day of celebration.", [
            "https://fictional.example/model#Event",
          ]),
          mappings: [
            {
              relation: "closeMatch",
              target: "https://fictional.example/reference#Fest",
              concept: {
                vocabulary: "Fictional reference",
                term: card("https://fictional.example/reference#Fest", "Ein Festtag.", []),
              },
            },
            { relation: "broadMatch", target: "https://fictional.example/reference#Unknown", concept: null },
          ],
          no_reference_match: null,
          parent_difference: "The model has no custom of its own.",
          triggers: [
            { property: "https://fictional.example/model#trigger", form: "fest.", language: "la", attested_in: [] },
          ],
        },
      ],
    });

    const [alignment] = alignments.alignments;
    expect(alignment?.mappings.map((mapping) => mapping.concept?.term.definitions[0]?.text ?? null)).toEqual([
      "Ein Festtag.",
      null,
    ]);
    expect(alignment?.parentDifference).toBe("The model has no custom of its own.");
    expect(alignment?.triggers[0]?.attestedIn).toEqual([]);
  });
});
