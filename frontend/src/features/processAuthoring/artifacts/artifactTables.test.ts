import { describe, expect, it } from "vitest";
import { annotationSetContent } from "../../../api/content/documentAnnotationsApi";
import { MODELLING_ISSUE_SCHEMA, WORK_BOARD_SCHEMA } from "../../../api/content/workItemsApi";
import {
  annotationSetOf,
  checklistContent,
  checklistHints,
  checklistRows,
  csvRecords,
  editorOf,
  glossaryContent,
  glossaryFromCsv,
  glossaryHints,
  glossaryRows,
  wordingsOf,
} from "./artifactTables";

/** A fictional glossary term, as the seed's glossary writes them. */
const GOODWILL = {
  key: "goodwill",
  label: "goodwill",
  de: ["Geschäfts- oder Firmenwert", "Firmenwert"],
  en: ["goodwill"],
  note: "IFRS 3.32",
};

describe("artifact editors", () => {
  it("picks the table editor by schema and Markdown by media type", () => {
    expect(editorOf("application/json", "dmw-term-glossary/1")).toBe("glossary");
    expect(editorOf("application/json", "dmw-disclosure-checklist/1")).toBe("checklist");
    expect(editorOf("application/json", "fabelwerk-figures/1")).toBe("json");
    expect(editorOf("text/markdown", "markdown")).toBe("markdown");
    // A data model issue is edited in its fields; a board shows its cards (J-XD1, J-XD4).
    expect(editorOf("application/json", MODELLING_ISSUE_SCHEMA)).toBe("issue");
    expect(editorOf("application/json", WORK_BOARD_SCHEMA)).toBe("board");
  });
});

describe("glossary", () => {
  it("reads stored content into rows and writes the same content back", () => {
    const content = { terms: [GOODWILL] };
    const rows = glossaryRows(content);
    expect(rows).toEqual([GOODWILL]);
    expect(glossaryContent(rows ?? [])).toEqual(content);
    // is not read from content of another shape.
    expect(glossaryRows({ items: [] })).toBeNull();
    expect(glossaryRows({ terms: ["goodwill"] })).toBeNull();
  });

  it("hints at duplicate and empty keys, unknown labels and labels without a term", () => {
    const rows = [GOODWILL, { ...GOODWILL, label: "brands" }, { ...GOODWILL, key: "", label: "" }];
    expect(glossaryHints(rows, ["goodwill", "human_capital"])).toEqual([
      { kind: "duplicateKey", key: "goodwill" },
      { kind: "emptyKey", row: 3 },
      { kind: "unknownLabel", key: "goodwill", label: "brands" },
      { kind: "noLabel", key: "" },
      { kind: "labelsWithoutTerm", labels: ["human_capital"] },
    ]);
    expect(glossaryHints([GOODWILL], null)).toEqual([]);
  });

  it("imports CSV with quoted fields and synonyms separated by semicolons", () => {
    const csv =
      'note,key,label,de,en\r\n"IFRS 3.32",goodwill,goodwill,"Geschäfts- oder Firmenwert; Firmenwert",goodwill\n\n"IAS 38, 57",development_costs,development_costs,Entwicklungskosten,"development costs"\n';
    expect(glossaryFromCsv(csv)).toEqual([
      GOODWILL,
      {
        key: "development_costs",
        label: "development_costs",
        de: ["Entwicklungskosten"],
        en: ["development costs"],
        note: "IAS 38, 57",
      },
    ]);
    expect(glossaryFromCsv("label,de\nx,y")).toBeNull();
  });

  it("splits CSV records with doubled quotes and line breaks inside quotes", () => {
    expect(csvRecords('a,"b ""c""\nd"\ne,f')).toEqual([
      ["a", 'b "c"\nd'],
      ["e", "f"],
    ]);
    expect(wordingsOf(" Patente ;; Lizenzen ")).toEqual(["Patente", "Lizenzen"]);
  });
});

describe("checklist", () => {
  const item = {
    id: "IAS38-118a",
    requirement: "Useful lives per class.",
    reference: "IAS 38.118(a)",
    part_type: "notes",
    labels: ["accounting_policy"],
    xbrl_concept: "",
  };

  it("round-trips stored content", () => {
    expect(checklistContent(checklistRows({ items: [item] }) ?? [])).toEqual({ items: [item] });
  });

  it("hints at duplicate IDs and labels missing from the label list", () => {
    expect(checklistHints([item, item], ["figure"])).toEqual([
      { kind: "duplicateKey", key: "IAS38-118a" },
      { kind: "unknownLabel", key: "IAS38-118a", label: "accounting_policy" },
      { kind: "unknownLabel", key: "IAS38-118a", label: "accounting_policy" },
    ]);
  });
});

// Spec: W-15: a content annotation set is edited in the span view inside the artifact form, the
// "Edit an item" step's view; it saves the same content it was read from, and anything else that
// claims the schema falls back to JSON.
describe("the annotation set editor of the artifact form", () => {
  it("edits a dmw-annotation-set/1 artifact in the span view and saves the content it read", () => {
    const content = {
      document: `doc-1@${"d".repeat(40)}`,
      label_list: `labels-1@${"b".repeat(40)}`,
      annotations: [
        { segment: `doc-1@${"d".repeat(40)}#head`, start: 0, end: 4, quote: "Anna", label: "person", note: "" },
      ],
    };
    expect(editorOf("application/json", "dmw-annotation-set/1")).toBe("annotations");
    const set = annotationSetOf(content);
    expect(set?.output_kind).toBe("annotations");
    expect(set === null ? null : annotationSetContent(set)).toEqual(content);
    expect(annotationSetOf({ terms: [] })).toBeNull();
  });
});
