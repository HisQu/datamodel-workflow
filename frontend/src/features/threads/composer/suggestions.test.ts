import { describe, expect, it } from "vitest";
import { mentionsOf } from "./mentions";
import { insertReferenceAt, insertSuggestion, matchSuggestions, MAXIMUM_SUGGESTIONS_PER_KIND, suggestionQueryAt, suggestionText, type NamedSuggestion, type SuggestionSources } from "./suggestions";

const ADA = { userId: "0192f0c6-0000-7000-8000-0000000000a1", displayName: "Ada Fictional" };
const BORIS = { userId: "0192f0c6-0000-7000-8000-0000000000b2", displayName: "Boris Imaginary" };
const VERSION = "0123456789abcdef0123456789abcdef01234567";
const DOCUMENT: NamedSuggestion = { kind: "document", reference: `0192f0c6-2222-7000-8000-000000000001@${VERSION}`, name: "3/57" };
const ARTIFACT: NamedSuggestion = { kind: "artifact", reference: `0192f0c6-7777-7000-8000-000000000001@${VERSION}`, name: "Abbey glossary" };
const TOOL: NamedSuggestion = { kind: "tool", reference: `0192f0c6-3333-7000-8000-000000000001@${VERSION}`, name: "render_guideline" };
const MEMORY: NamedSuggestion = { kind: "memory", reference: "0192f0c6-4444-7000-8000-000000000001", name: "Guideline names the register" };
const SKILL: NamedSuggestion = { kind: "skill", reference: `0192f0c6-5555-7000-8000-000000000001@${VERSION}`, name: "annotate-segments" };
const PROMPT: NamedSuggestion = { kind: "prompt", reference: `0192f0c6-6666-7000-8000-000000000001@${VERSION}`, name: "Annotate a document" };

const SOURCES: SuggestionSources = {
  agentMention: "@agent",
  members: [ADA, BORIS],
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

  it("offers people, the agent, documents, artifacts, tools and memories after @, in that order", () => {
    expect(suggestionsFor("@")).toEqual([
      { kind: "agent", mention: "@agent" },
      { kind: "member", member: ADA },
      { kind: "member", member: BORIS },
      DOCUMENT,
      ARTIFACT,
      TOOL,
      MEMORY,
    ]);
  });

  it("offers skills and prompt templates after /", () => {
    expect(suggestionsFor("/")).toEqual([SKILL, PROMPT]);
    expect(suggestionsFor("/ann")).toEqual([SKILL, PROMPT]);
    expect(suggestionsFor("/seg")).toEqual([SKILL]);
  });

  it("narrows names by any of their words, and keeps the server's document matches", () => {
    expect(suggestionsFor("@imag")).toEqual([{ kind: "member", member: BORIS }, DOCUMENT]);
    expect(suggestionsFor("@guide")).toEqual([DOCUMENT, TOOL, MEMORY]);
    expect(suggestionsFor("@ag")).toEqual([{ kind: "agent", mention: "@agent" }, DOCUMENT]);
  });

  it("offers the agent only when its mention is an @word", () => {
    expect(suggestionsFor("@", { ...SOURCES, agentMention: "!bot", members: [], catalogue: [], documents: [] })).toEqual([]);
    expect(suggestionsFor("@k", { ...SOURCES, agentMention: "@ki" })).toContainEqual({ kind: "agent", mention: "@ki" });
  });

  it("shows only a few of each kind, so every kind stays in view", () => {
    const tools = Array.from({ length: 9 }, (_, index): NamedSuggestion => ({ ...TOOL, reference: `${TOOL.reference}${String(index)}` }));
    const listed = suggestionsFor("@render", { ...SOURCES, catalogue: tools, documents: [] }) ?? [];
    expect(listed).toHaveLength(MAXIMUM_SUGGESTIONS_PER_KIND);
  });

  it("inserts exactly the text the server or the agent reads", () => {
    expect(suggestionText({ kind: "agent", mention: "@agent" })).toBe("@agent");
    expect(suggestionText({ kind: "member", member: ADA })).toBe("@Ada Fictional");
    expect(suggestionText(SKILL)).toBe("/annotate-segments");
    expect(suggestionText(DOCUMENT)).toBe(DOCUMENT.reference);
    expect(suggestionText(TOOL)).toBe(TOOL.reference);
    expect(suggestionText(PROMPT)).toBe(PROMPT.reference);
    expect(suggestionText(MEMORY)).toBe(MEMORY.reference);
  });

  it("replaces the query with the pick, and a picked member is still mentioned when sent", () => {
    const text = "Ask @bo about it";
    const query = suggestionQueryAt(text, 7);
    expect(query).not.toBeNull();
    if (query === null) return;
    const inserted = insertSuggestion(text, query, 7, { kind: "member", member: BORIS });
    expect(inserted).toEqual({ text: "Ask @Boris Imaginary  about it", caret: 21 });
    expect(mentionsOf(inserted.text, [BORIS])).toEqual([{ kind: "agent" }, { kind: "user", user_id: BORIS.userId }]);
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
