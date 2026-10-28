import { describe, expect, it } from "vitest";
import { decodeMemory, type Memory } from "../../api/threads/memoriesApi";
import { memoryActions, passagePreview, reviewedInItsThread } from "./memoryActions";

const fictional: Memory = {
  memoryId: "01a15d66-5dbb-777c-925f-79bdd2ffe997",
  scope: "project",
  ownerUserId: "01a15d66-5d7f-7623-9f99-748242d1036c",
  title: "Julian dates",
  note: null,
  reason: null,
  origin: "agent",
  state: "active",
  lastUsedAt: null,
  useCount: 0,
  sources: [],
  mayChange: true,
  mayConfirm: false,
  keptIn: null,
  attachedTo: null,
};

describe("a memory waiting in its own Thread's review step (OW-07)", () => {
  it("is decided there alone; a memory with no Thread of its own keeps its card's decision", () => {
    const thread = "01a15d66-5e00-7000-8000-000000000001";
    expect(reviewedInItsThread({ ...fictional, state: "proposed", keptIn: thread })).toBe(true);
    expect(reviewedInItsThread({ ...fictional, state: "proposed", keptIn: null })).toBe(false);
    expect(reviewedInItsThread({ ...fictional, state: "active", keptIn: thread })).toBe(false);
  });
});

describe("memoryActions", () => {
  it("offers what the state allows and the caller may do", () => {
    expect(memoryActions(fictional)).toEqual(["retire"]);
    expect(memoryActions({ ...fictional, state: "stale" })).toEqual(["keep", "retire"]);
    expect(memoryActions({ ...fictional, state: "retired" })).toEqual(["restore"]);
    expect(memoryActions({ ...fictional, state: "proposed", mayConfirm: true })).toEqual(["confirm", "discard"]);
    expect(memoryActions({ ...fictional, state: "discarded" })).toEqual([]);
  });

  it("offers nothing to a reader without the right", () => {
    expect(memoryActions({ ...fictional, mayChange: false })).toEqual([]);
    expect(memoryActions({ ...fictional, state: "proposed" })).toEqual([]);
  });
});

describe("passagePreview", () => {
  it("keeps short passages and cuts long ones", () => {
    expect(passagePreview("short")).toBe("short");
    expect(passagePreview("a".repeat(10), 5)).toBe("aaaa…");
  });
});

describe("decodeMemory", () => {
  it("reads the server's body and refuses an unknown state", () => {
    const body = {
      memory_id: fictional.memoryId,
      project_id: "01a15d66-5406-7437-914b-ace9379c6a02",
      scope: "personal",
      owner_user_id: fictional.ownerUserId,
      title: "My reminder",
      note: "Convert on export.",
      reason: null,
      origin: { kind: "person", user_id: fictional.ownerUserId, turn_id: null },
      state: "active",
      confirmed_by: null,
      replaces: null,
      created_at: "2026-10-21T10:00:00Z",
      updated_at: "2026-10-21T10:00:00Z",
      last_used_at: null,
      use_count: 2,
      stale_since: null,
      retired_at: null,
      sources: [{ entry: "thread#3", start: 0, end: 5, thread_title: "Fictional Thread", text: "Dates" }],
      may_change: true,
      may_confirm: false,
      kept_in: null,
      attached_to: null,
    };
    const memory = decodeMemory(body);
    expect([memory.scope, memory.origin, memory.useCount, memory.sources[0]?.text]).toEqual(["personal", "person", 2, "Dates"]);
    expect(() => decodeMemory({ ...body, state: "forgotten" })).toThrow();
  });
});
