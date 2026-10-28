import { describe, expect, it } from "vitest";
import { insertReferenceAt, insertSuggestion, matchSuggestions, MAXIMUM_SUGGESTIONS_PER_KIND, suggestionQueryAt, suggestionText, type Suggestion, type SuggestionSources } from "./suggestions";

const VERSION = "0123456789abcdef0123456789abcdef01234567";
const DOCUMENT: Suggestion = { kind: "document", reference: `0192f0c6-2222-7000-8000-000000000001@${VERSION}`, name: "3/57" };
const ARTIFACT: Suggestion = { kind: "artifact", reference: `0192f0c6-7777-7000-8000-000000000001@${VERSION}`, name: "Abbey glossary" };
const TOOL: Suggestion = { kind: "tool", reference: `0192f0c6-3333-7000-8000-000000000001@${VERSION}`, name: "render_guideline" };
const MEMORY: Suggestion = { kind: "memory", reference: "0192f0c6-4444-7000-8000-000000000001", name: "Guideline names the register" };
const SKILL: Suggestion = { kind: "skill", reference: `0192f0c6-5555-7000-8000-000000000001@${VERSION}`, name: "annotate-segments" };
const PROMPT: Suggestion = { kind: "prompt", reference: `0192f0c6-6666-7000-8000-000000000001@${VERSION}`, name: "Annotate a document" };

const SOURCES: SuggestionSources = {
  catalogue: [ARTIFACT, TOOL, MEMORY, SKILL, PROMPT],
  documents: [DOCUMENT],
};

function suggestionsFor(text: string, sources: SuggestionSources = SOURCES) {
  const query = suggestionQueryAt(text, text.length);
  return query === null ? null : matchSuggestions(query, sources);
}

describe("composer suggestions", () => {
  it("finds the @ or / word being typed at the caret, only where a word starts", () => {
    expect(suggestionQueryAt("Hello @ad", 9)).toEqual({ trigger: "@", start: 6, query: "ad" });
    expect(suggestionQueryAt("/", 1)).toEqual({ trigger: "/", start: 0, query: "" });
    expect(suggestionQueryAt("please /ann", 11)).toEqual({ trigger: "/", start: 7, query: "ann" });
    expect(suggestionQueryAt("mail@example", 12)).toBeNull();
    expect(suggestionQueryAt("see https://example.org", 23)).toBeNull();
    expect(suggestionQueryAt("@ada said hi", 12)).toBeNull();
  });

  it("offers documents, artifacts, tools and memories after @, in that order, and never people (F70)", () => {
    expect(suggestionsFor("@")).toEqual([DOCUMENT, ARTIFACT, TOOL, MEMORY]);
  });

  it("offers skills and prompt templates after /", () => {
    expect(suggestionsFor("/")).toEqual([SKILL, PROMPT]);
    expect(suggestionsFor("/ann")).toEqual([SKILL, PROMPT]);
    expect(suggestionsFor("/seg")).toEqual([SKILL]);
  });

  it("narrows names by any of their words, and keeps the server's document matches", () => {
    expect(suggestionsFor("@guide")).toEqual([DOCUMENT, TOOL, MEMORY]);
    expect(suggestionsFor("@abbey")).toEqual([DOCUMENT, ARTIFACT]);
  });

  it("shows only a few of each kind, so every kind stays in view", () => {
    const tools = Array.from({ length: 9 }, (_, index): Suggestion => ({ ...TOOL, reference: `${TOOL.reference}${String(index)}` }));
    const listed = suggestionsFor("@render", { ...SOURCES, catalogue: tools, documents: [] }) ?? [];
    expect(listed).toHaveLength(MAXIMUM_SUGGESTIONS_PER_KIND);
  });

  it("inserts exactly the text the agent reads", () => {
    expect(suggestionText(SKILL)).toBe("/annotate-segments");
    expect(suggestionText(DOCUMENT)).toBe(DOCUMENT.reference);
    expect(suggestionText(TOOL)).toBe(TOOL.reference);
    expect(suggestionText(PROMPT)).toBe(PROMPT.reference);
    expect(suggestionText(MEMORY)).toBe(MEMORY.reference);
  });

  it("inserts a tool from @ as Add… inserts it: its reference, as its own word", () => {
    const text = "Run @rend on it";
    const query = suggestionQueryAt(text, 9);
    if (query === null) throw new Error("expected a query");
    const picked = insertSuggestion(text, query, 9, TOOL);
    const added = insertReferenceAt("Run  on it", 4, TOOL.reference);
    expect(picked).toEqual({ text: `Run ${TOOL.reference}  on it`, caret: 4 + TOOL.reference.length + 1 });
    expect(picked).toEqual(added);
  });

  it("replaces a / query with the skill's request word", () => {
    const text = "/an";
    const query = suggestionQueryAt(text, 3);
    if (query === null) throw new Error("expected a query");
    expect(insertSuggestion(text, query, 3, SKILL)).toEqual({ text: "/annotate-segments ", caret: 19 });
  });

  it("puts a reference picked with Add… at the caret as its own word", () => {
    expect(insertReferenceAt("Use  please", 4, ARTIFACT.reference)).toEqual({ text: `Use ${ARTIFACT.reference}  please`, caret: 4 + ARTIFACT.reference.length + 1 });
    expect(insertReferenceAt("Use", 3, ARTIFACT.reference)).toEqual({ text: `Use ${ARTIFACT.reference} `, caret: 3 + ARTIFACT.reference.length + 2 });
  });
});
