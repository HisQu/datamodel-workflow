import { describe, expect, it } from "vitest";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { locatePassage, MAXIMUM_PASSAGE_CHARACTERS, quotableText } from "./passageQuote";

// Fictional text: the second sentence repeats a phrase of the first.
const ENTRY =
  "We model the petitioner as a role, not a subclass.\n\nA petitioner petitions once, so the petitioner is a **role** of a person.";

describe("locating a selected passage in the entry's own text", () => {
  it("quotes an exact selection, and counts which appearance it is", () => {
    expect(locatePassage(ENTRY, "the petitioner", 0)).toEqual({
      status: "found",
      passage: { quote: "the petitioner", occurrence: 1 },
    });
    expect(locatePassage(ENTRY, "the petitioner", 1)).toEqual({
      status: "found",
      passage: { quote: "the petitioner", occurrence: 2 },
    });
    // takes the last appearance when the hint is past the end, never a wrong one.
    expect(locatePassage(ENTRY, "petitioner", 99)).toEqual({
      status: "found",
      passage: { quote: "petitioner", occurrence: 3 },
    });
  });

  it("reads a selection drawn without Markdown marks back as the entry's text", () => {
    const found = locatePassage(ENTRY, "the petitioner is a role of a person", 0);
    expect(found).toEqual({
      status: "found",
      passage: { quote: "the petitioner is a **role** of a person", occurrence: 1 },
    });
  });

  it("reads a selection across wrapped lines and paragraphs", () => {
    const found = locatePassage(ENTRY, "not a subclass. A petitioner petitions once", 0);
    expect(found).toEqual({
      status: "found",
      passage: { quote: "not a subclass.\n\nA petitioner petitions once", occurrence: 1 },
    });
  });

  it("refuses text that is not in the entry, and spans past the server's limit", () => {
    expect(locatePassage(ENTRY, "Reply from the agent", 0)).toEqual({ status: "not_in_entry" });
    expect(locatePassage(ENTRY, "   ", 0)).toEqual({ status: "not_in_entry" });
    const long = "word ".repeat(MAXIMUM_PASSAGE_CHARACTERS);
    expect(locatePassage(long, long.trim(), 0)).toEqual({ status: "too_long" });
  });
});

function entryWith(payload: object): ThreadEntry {
  return {
    thread_id: "t",
    number: 1,
    at: "2026-10-21T10:00:00Z",
    author: { kind: "system" },
    payload,
  } as unknown as ThreadEntry;
}

describe("which entries a memory may quote", () => {
  it("offers messages, an agent's last answer and a human step's comment", () => {
    expect(quotableText(entryWith({ kind: "message", text: "A message." }))).toBe("A message.");
    expect(quotableText(entryWith({ kind: "turn_finished", agent_messages: ["First.", "Last."] }))).toBe("Last.");
    expect(quotableText(entryWith({ kind: "turn_finished", agent_messages: [] }))).toBeNull();
    expect(quotableText(entryWith({ kind: "human_input", comment: "Looks right." }))).toBe("Looks right.");
    expect(quotableText(entryWith({ kind: "human_input", comment: "" }))).toBeNull();
    // offers nothing from tool results and records of what happened.
    expect(quotableText(entryWith({ kind: "tool_call" }))).toBeNull();
    expect(quotableText(entryWith({ kind: "step_output" }))).toBeNull();
  });
});
