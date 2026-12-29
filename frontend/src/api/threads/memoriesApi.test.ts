import { describe, expect, it } from "vitest";
import { JsonContractError } from "../http/jsonDecoding";
import { decodeMemory } from "./memoriesApi";

const OWNER = "01a15d66-5d7f-7623-9f99-748242d1036c";
const WHOLE = { entry: "thread#3", start: 0, end: 5, thread_title: "Fictional Thread", text: "Dates" };
const MISSING = { entry: "thread#4", start: null, end: null, thread_title: null, text: null };
const body = {
  memory_id: "01a15d66-5dbb-777c-925f-79bdd2ffe997",
  project_id: "01a15d66-5406-7437-914b-ace9379c6a02",
  owner_user_id: OWNER,
  title: "My reminder",
  note: "Convert on export.",
  reason: null,
  origin: { kind: "person", user_id: OWNER, turn_id: null },
  state: "active",
  confirmed_by: null,
  replaces: null,
  created_at: "2026-10-21T10:00:00Z",
  updated_at: "2026-10-21T10:00:00Z",
  last_used_at: null,
  use_count: 2,
  stale_since: null,
  retired_at: null,
  sources: [WHOLE],
  may_change: true,
  may_confirm: false,
  kept_in: null,
  attached_to: null,
};

// Spec: memory.md, "Routes": a source gives its passage whole or not at all; Confirm and Discard are two rights.
describe("decodeMemory", () => {
  it("reads the server's body and refuses an unknown state", () => {
    const memory = decodeMemory(body);
    expect([memory.origin, memory.useCount]).toEqual(["person", 2]);
    expect(memory.sources).toEqual([
      { entry: "thread#3", passage: { threadTitle: "Fictional Thread", text: "Dates" } },
    ]);
    expect(() => decodeMemory({ ...body, state: "forgotten" })).toThrow();
  });

  it("reads a missing passage as none, in its place beside a whole one", () => {
    expect(decodeMemory({ ...body, sources: [MISSING, WHOLE] }).sources).toEqual([
      { entry: "thread#4", passage: null },
      { entry: "thread#3", passage: { threadTitle: "Fictional Thread", text: "Dates" } },
    ]);
  });

  it.each(["start", "end", "thread_title", "text"] as const)("refuses a passage given in part, by its %s", (member) => {
    expect(() => decodeMemory({ ...body, sources: [{ ...WHOLE, [member]: null }] })).toThrow(JsonContractError);
    expect(() => decodeMemory({ ...body, sources: [{ ...MISSING, [member]: WHOLE[member] }] })).toThrow(
      JsonContractError,
    );
  });

  it("reads the two rights apart, and one right for both from a server that sends one", () => {
    const rights = (served: object) => {
      const { mayConfirm, mayDiscard } = decodeMemory({ ...body, ...served });
      return { mayConfirm, mayDiscard };
    };
    expect(rights({ may_confirm: false, may_discard: true })).toEqual({ mayConfirm: false, mayDiscard: true });
    expect(rights({ may_confirm: true })).toEqual({ mayConfirm: true, mayDiscard: true });
    expect(rights({ may_confirm: false })).toEqual({ mayConfirm: false, mayDiscard: false });
    expect(() => rights({ may_discard: null })).toThrow(JsonContractError);
  });
});
