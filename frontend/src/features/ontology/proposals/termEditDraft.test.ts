import { describe, expect, it } from "vitest";
import type { TermStatement } from "../../../api/content/ontologyApi";
import { readDraft } from "./termEditDraft";
import { RDFS_LABEL } from "./termPatches";

const EX = "http://example.invalid/fictional#";
const monk: TermStatement = { predicate: RDFS_LABEL, text: "Monk", language: "en", datatype: null, modules: ["m@1"] };

describe("readDraft", () => {
  it("refuses empty, unchanged and badly tagged texts", () => {
    expect(
      readDraft({ kind: "addLabel" }, { text: "  ", language: "en", iri: null }, `${EX}Monk`, new Set()).problem,
    ).toBe("empty");
    expect(
      readDraft(
        { kind: "renameLabel", statement: monk },
        { text: " Monk ", language: "en", iri: null },
        `${EX}Monk`,
        new Set(),
      ).problem,
    ).toBe("unchanged");
    expect(
      readDraft({ kind: "addLabel" }, { text: "Mönch", language: "de DE", iri: null }, `${EX}Monk`, new Set()).problem,
    ).toBe("language");
  });

  it("names a new class after its label until the user types an IRI, and refuses a taken one", () => {
    const taken = new Set([`${EX}Monk`, `${EX}Abbot`]);
    const suggested = readDraft(
      { kind: "addSubclass" },
      { text: "Prior", language: "", iri: null },
      `${EX}Monk`,
      taken,
    );
    const typedTaken = readDraft(
      { kind: "addSubclass" },
      { text: "Abbot", language: "en", iri: `${EX}Abbot` },
      `${EX}Monk`,
      taken,
    );
    const typedInvalid = readDraft(
      { kind: "addSubclass" },
      { text: "Abbot", language: "en", iri: "Abbot" },
      `${EX}Monk`,
      taken,
    );

    expect(suggested).toMatchObject({
      problem: null,
      subclassIri: `${EX}Prior`,
      edit: { kind: "addSubclass", label: "Prior", language: null },
    });
    expect(typedTaken.problem).toBe("iriTaken");
    expect(typedInvalid.problem).toBe("iri");
  });
});
