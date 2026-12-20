import { describe, expect, it } from "vitest";
import { compareWithBaseline, rawIdentifiers } from "./visibleIds.mjs";

describe("raw identifiers in visible text (P-I)", () => {
  it("finds built-in and role keys instead of labels", () => {
    // Spec: QL-R9b-3 carries P-I's label requirement to prefixed keys.
    expect(rawIdentifiers("builtin:read_text role:curator").map(({ kind, match }) => [kind, match])).toEqual([
      ["prefixed-key", "builtin:read_text"],
      ["prefixed-key", "role:curator"],
    ]);
  });

  it("finds known leaked code keys while allowing user snake_case and role labels", () => {
    // Spec: orchestrator's QL-R9b decision detects known keys, never arbitrary snake_case.
    expect(rawIdentifiers("instance_data human_step_requested").map(({ kind, match }) => [kind, match])).toEqual([
      ["code-key", "instance_data"],
      ["code-key", "human_step_requested"],
    ]);
    expect(rawIdentifiers("my_research_notes Curator role instance_data_notes")).toEqual([]);
  });

  it("finds a code key only as a whole token, not inside a user's name", () => {
    // Spec: QL-R9b-3 Sol round 1; project names such as these are user content on /projects.
    expect(rawIdentifiers("notes-instance_data-archive notes.instance_data.archive éinstance_dataé")).toEqual([]);
    expect(rawIdentifiers("Kind: instance_data.").map(({ kind, match }) => [kind, match])).toEqual([
      ["code-key", "instance_data"],
    ]);
  });

  it("finds the IDs the regest page showed at its Technical level, each once", () => {
    // Spec: F94, his second screenshot: "we don't want all these random ids and hashes all over the plaster".
    const shown = "Conradus cler. Constant. dioc. urn:dmw:entry:01a18288-47b6-…@9f57cdd0…\nHead urn:dmw:segment:…#head";
    expect(rawIdentifiers(shown).map((found) => found.kind)).toEqual(["dmw-urn", "dmw-urn"]);
    expect(
      rawIdentifiers(
        "Repertorium Germanicum 01a18288-4765-71a2-9bb1-726088dfb1cf@e38c80493fa8306c6211364ffeae891628733e2e",
      ).map((found) => found.kind),
    ).toEqual(["uuid", "at-hash"]);
    expect(
      rawIdentifiers("Version 9f57cdd · result 0c8da6267dd9ea5ed42c · Version 4097318").map((found) => found.kind),
    ).toEqual(["long-hex", "short-hash", "short-hash"]);
    // Sol R1 S3: the Thread output's model version, `@` and six characters.
    expect(rawIdentifiers("Data model @9f57cd").map((found) => found.kind)).toEqual(["at-hash"]);
  });

  it("leaves labels, words and dates alone", () => {
    // Spec: P-I: labels are what the page should show.
    expect(
      rawIdentifiers("Petition · Ortwin Fabelmann · Subentry 1 · Oct 28, 2026, 4:12 PM · accepted · deadbeef"),
    ).toEqual([]);
  });

  it("finds sliced versions and a raw IRI rendered as a value (29 Oct walks)", () => {
    const found = rawIdentifiers(
      "Version abcdef · previous abc123 · model @beef · value https://example.invalid/model#Benefice",
    );
    expect(found.map(({ kind }) => kind)).toEqual(["raw-iri", "at-hash", "short-hash", "short-hash"]);
    expect(rawIdentifiers("Version 1.3.0 · mail@example.invalid · mail@beef.invalid · accepted · deadbeef")).toEqual(
      [],
    );
  });

  it("holds the baseline as a ratchet: more fails, fewer fails until the entry is lowered", () => {
    // Spec: AGENTS.md ratchet-baselines: the baseline only shrinks.
    const use = { kind: "uuid", match: "x", context: "x" };
    const baseline = { "document uuid": { count: 1, reason: "fictional" } };
    expect(compareWithBaseline(new Map([["document uuid", [use]]]), baseline)).toEqual([]);
    expect(compareWithBaseline(new Map([["document uuid", [use, use]]]), baseline)).toHaveLength(1);
    expect(compareWithBaseline(new Map(), baseline)).toHaveLength(1);
  });
});
