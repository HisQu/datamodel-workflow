import { describe, expect, it } from "vitest";
import type { Memory } from "../../api/threads/memoriesApi";
import { deferredToItsThread, memoryActions } from "./memoryActions";

const fictional: Memory = {
  memoryId: "01a15d66-5dbb-777c-925f-79bdd2ffe997",
  projectId: "fictional-project",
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
  mayDiscard: false,
  keptIn: null,
  attachedTo: null,
};

describe("a reference card's proposed memory (OW-07)", () => {
  it("is left to its own Thread; one without a Thread is decided on the card", () => {
    const thread = "01a15d66-5e00-7000-8000-000000000001";
    expect(deferredToItsThread({ ...fictional, state: "proposed", keptIn: thread })).toBe(true);
    expect(deferredToItsThread({ ...fictional, state: "proposed", keptIn: null })).toBe(false);
    expect(deferredToItsThread({ ...fictional, state: "active", keptIn: thread })).toBe(false);
  });
});

describe("memoryActions", () => {
  it("offers what the state allows and the caller may do", () => {
    expect(memoryActions(fictional)).toEqual(["retire"]);
    expect(memoryActions({ ...fictional, state: "stale" })).toEqual(["keep", "retire"]);
    expect(memoryActions({ ...fictional, state: "retired" })).toEqual(["restore"]);
    const proposed = { ...fictional, state: "proposed" } as const;
    expect(memoryActions({ ...proposed, mayConfirm: true, mayDiscard: true })).toEqual(["confirm", "discard"]);
    // Discard needs no passage, so it stays where Confirm waits for one.
    expect(memoryActions({ ...proposed, mayDiscard: true })).toEqual(["discard"]);
    expect(memoryActions({ ...fictional, state: "discarded" })).toEqual([]);
    // offers nothing to a reader without the right.
    expect(memoryActions({ ...fictional, mayChange: false })).toEqual([]);
    expect(memoryActions(proposed)).toEqual([]);
  });
});
