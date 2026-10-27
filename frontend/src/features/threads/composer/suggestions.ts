import { memberMentionText, type MemberCandidate } from "./mentions";

/**
 * What the composer suggests while a message is written (F21, F38; threads.md T-6, T-13): after
 * `@` the agent, members, documents, artifacts, tools and memories; after `/` skills and prompt
 * templates. A pick inserts exactly the text the server or the agent reads: the agent's
 * mention, `@<display name>`, `/<skill name>` (processes.md P-9, `reply_skills`), a memory's
 * ID as the turn's memory index lists it, and an item's `<item id>@<version>` otherwise.
 */

export type SuggestionTrigger = "@" | "/";

/** The `@word` or `/word` being typed right before the caret: what to complete. */
export interface SuggestionQuery {
  readonly trigger: SuggestionTrigger;
  /** Index of the trigger character. */
  readonly start: number;
  /** The text after the trigger up to the caret. */
  readonly query: string;
}

/** A suggestion read from the project's content: named for the list, inserted by `reference`. */
export interface NamedSuggestion {
  readonly kind: "document" | "artifact" | "tool" | "memory" | "skill" | "prompt";
  /** `<item id>@<version>`, or a memory's ID. */
  readonly reference: string;
  /** The document's key, the item's name or the memory's title; a skill's name is its `/` word. */
  readonly name: string;
}

export type Suggestion =
  | { readonly kind: "agent"; readonly mention: string }
  | { readonly kind: "member"; readonly member: MemberCandidate }
  | NamedSuggestion;

export type SuggestionKind = Suggestion["kind"];

export interface SuggestionSources {
  /** `[threads] agent_mention`; offered after `@` when it is an `@word` itself. */
  readonly agentMention: string;
  readonly members: readonly MemberCandidate[];
  /** Artifacts, tools, memories, skills and prompts, matched here by name. */
  readonly catalogue: readonly NamedSuggestion[];
  /** Documents the server already matched to the query (`listSourceDocuments`). */
  readonly documents: readonly NamedSuggestion[];
}

/** What each trigger offers, in list order. */
export const SUGGESTION_KINDS: Readonly<Record<SuggestionTrigger, readonly SuggestionKind[]>> = {
  "@": ["agent", "member", "document", "artifact", "tool", "memory"],
  "/": ["skill", "prompt"],
};

/** Suggestions of one kind in the list, so every kind stays visible. */
export const MAXIMUM_SUGGESTIONS_PER_KIND = 5;
const MAXIMUM_QUERY_LENGTH = 40;

/** The suggestion query at `caret`, if the caret ends an `@word` or `/word` that starts a word. */
export function suggestionQueryAt(text: string, caret: number): SuggestionQuery | null {
  const before = text.slice(0, caret);
  const start = Math.max(before.lastIndexOf("@"), before.lastIndexOf("/"));
  if (start === -1) {
    return null;
  }
  const query = before.slice(start + 1);
  const startsWord = start === 0 || /\s/.test(before.charAt(start - 1));
  if (!startsWord || /\s/.test(query) || query.length > MAXIMUM_QUERY_LENGTH) {
    return null;
  }
  return { trigger: before.charAt(start) === "@" ? "@" : "/", start, query };
}

/** The suggestions for `query`: names of which a word starts with it, at most a few per kind. */
export function matchSuggestions(query: SuggestionQuery, sources: SuggestionSources): Suggestion[] {
  const wanted = query.query.toLowerCase();
  const matches = (name: string) => name.toLowerCase().startsWith(wanted) || name.toLowerCase().split(/[\s_-]+/).some((word) => word.startsWith(wanted));
  const agentWord = sources.agentMention.startsWith("@") ? sources.agentMention.slice(1) : null;
  const byKind = (kind: SuggestionKind): Suggestion[] => {
    switch (kind) {
      case "agent":
        return agentWord !== null && agentWord.toLowerCase().startsWith(wanted) ? [{ kind, mention: sources.agentMention }] : [];
      case "member":
        return sources.members.filter((member) => matches(member.displayName)).map((member) => ({ kind, member }));
      case "document":
        return [...sources.documents];
      case "artifact":
      case "tool":
      case "memory":
      case "skill":
      case "prompt":
        return sources.catalogue.filter((item) => item.kind === kind && matches(item.name));
    }
  };
  return SUGGESTION_KINDS[query.trigger].flatMap((kind) => byKind(kind).slice(0, MAXIMUM_SUGGESTIONS_PER_KIND));
}

/** The text a pick inserts. */
export function suggestionText(suggestion: Suggestion): string {
  switch (suggestion.kind) {
    case "agent":
      return suggestion.mention;
    case "member":
      return memberMentionText(suggestion.member);
    case "skill":
      return `/${suggestion.name}`;
    case "document":
    case "artifact":
    case "tool":
    case "memory":
    case "prompt":
      return suggestion.reference;
  }
}

/** A stable key for the list. */
export function suggestionKey(suggestion: Suggestion): string {
  switch (suggestion.kind) {
    case "agent":
      return "agent";
    case "member":
      return `member:${suggestion.member.userId}`;
    case "document":
    case "artifact":
    case "tool":
    case "memory":
    case "skill":
    case "prompt":
      return `${suggestion.kind}:${suggestion.reference}`;
  }
}

/** Replace the query with the chosen suggestion and a space; returns the text and the caret. */
export function insertSuggestion(text: string, query: SuggestionQuery, caret: number, suggestion: Suggestion): { text: string; caret: number } {
  const inserted = `${suggestionText(suggestion)} `;
  return { text: text.slice(0, query.start) + inserted + text.slice(caret), caret: query.start + inserted.length };
}

/** Put `reference` at the caret as its own word, as a pick from the composer's picker does; returns the text and the caret. */
export function insertReferenceAt(text: string, caret: number, reference: string): { text: string; caret: number } {
  const before = text.slice(0, caret);
  const inserted = `${before === "" || /\s$/.test(before) ? "" : " "}${reference} `;
  return { text: before + inserted + text.slice(caret), caret: caret + inserted.length };
}
