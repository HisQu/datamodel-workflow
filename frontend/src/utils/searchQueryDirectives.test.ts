import {
  parseSearchQueryDirectives,
  resolveAnnotationLabels,
} from "./searchQueryDirectives";

describe("parseSearchQueryDirectives", () => {
  it("extracts directives and leaves the full-text query", () => {
    expect(
      parseSearchQueryDirectives(
        'Henricus /type:annotated /scoring:Bm_25 /search_ontology /header_label:[Person, Place] /subentry_label:Date'
      )
    ).toEqual({
      query: "Henricus",
      regestType: "annotated",
      scoringOption: "Bm_25",
      searchOntologyBoxes: true,
      headerAnnotationLabels: ["Person", "Place"],
      subentryAnnotationLabels: ["Date"],
    });
  });

  it("uses the default for unsupported values", () => {
    expect(parseSearchQueryDirectives("/type:unknown /scoring:unknown")).toEqual({
      query: "",
      regestType: "all",
      scoringOption: "constant",
    });
  });

  it("parses specific header and subentry label values", () => {
    expect(
      parseSearchQueryDirectives(
        "Johannes /header_label:[Person=Johannes, Place=Bocholdia] /subentry_label:Event=Schlacht"
      )
    ).toEqual({
      query: "Johannes",
      headerAnnotationLabels: [],
      specificHeaderAnnotationLabels: ["Person", "Place"],
      specificHeaderAnnotationValues: ["Johannes", "Bocholdia"],
      subentryAnnotationLabels: [],
      specificSubentryAnnotationLabels: ["Event"],
      specificSubentryAnnotationValues: ["Schlacht"],
    });
  });

  it("preserves label-only filters alongside value-specific filters", () => {
    expect(
      parseSearchQueryDirectives(
        "/header_label:[Person, Place=Bocholdia]"
      )
    ).toEqual({
      query: "",
      headerAnnotationLabels: ["Person"],
      specificHeaderAnnotationLabels: ["Place"],
      specificHeaderAnnotationValues: ["Bocholdia"],
    });
  });

  it("recognizes /clear and removes it from the search query", () => {
    expect(parseSearchQueryDirectives(" /clear ")).toEqual({
      query: "",
      clear: true,
    });
  });

  it("rejects a value supplied to /clear", () => {
    expect(() => parseSearchQueryDirectives("/clear:true")).toThrow(
      "The /clear directive does not accept a value."
    );
  });

  it("rejects the previous equals syntax", () => {
    expect(() => parseSearchQueryDirectives("/type=raw")).toThrow(
      "Use ':' instead of '=' to assign search directive values."
    );
  });

  it("keeps short regest IDs containing a slash intact", () => {
    expect(parseSearchQueryDirectives("3/57").query).toBe("3/57");
  });

  it("rejects unknown directives", () => {
    expect(() => parseSearchQueryDirectives("term /unknown:value")).toThrow(
      "Unknown search directive: /unknown"
    );
  });
});

describe("resolveAnnotationLabels", () => {
  it("resolves available labels and defaults to no labels for unknown values", () => {
    expect(resolveAnnotationLabels(["Person", "Place"], ["Person", "Place"])).toEqual([
      "Person",
      "Place",
    ]);
    expect(resolveAnnotationLabels(["Missing"], ["Person", "Place"])).toEqual([]);
  });
});
